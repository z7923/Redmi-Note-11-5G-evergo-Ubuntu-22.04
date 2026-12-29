#!/system/bin/sh
# Rescue init: preserve the previous boot's pstore into metadata before Android
# starts and can overwrite the ramoops console record.

PATH=/evergo-tools/bin:/system/bin:/vendor/bin:/sbin:/bin
TOOLS=/evergo-tools/bin
METADEV=
MOUNTED=0

log() {
    echo "[evergo-rescue] $*" > /dev/console 2>/dev/null
    echo "[evergo-rescue] $*" >> /dev/pmsg0 2>/dev/null || true
}

make_node() {
    path=$1; kind=$2; major=$3; minor=$4
    [ -e "$path" ] || /system/bin/mknod "$path" "$kind" "$major" "$minor" 2>/dev/null || true
}

prepare_dev_nodes() {
    /system/bin/mkdir -p /dev /tmp /rescue-meta
    make_node /dev/console c 5 1
    make_node /dev/null c 1 3
    exec >/dev/console 2>&1
    /system/bin/mount -t proc proc /proc 2>/dev/null || true
    /system/bin/mount -t sysfs sysfs /sys 2>/dev/null || true
    if ! /system/bin/mount -t devtmpfs -o mode=755,nosuid devtmpfs /dev 2>/dev/null; then
        /system/bin/mount -t tmpfs -o mode=755,nosuid tmpfs /dev 2>/dev/null || true
    fi
    /system/bin/mkdir -p /dev/pts /dev/shm /dev/block /tmp /rescue-meta
    make_node /dev/console c 5 1
    make_node /dev/null c 1 3
    make_node /dev/zero c 1 5
    make_node /dev/random c 1 8
    make_node /dev/urandom c 1 9
    make_node /dev/kmsg c 1 11
    for sysdev in /sys/class/block/sd* /sys/class/block/mmcblk* /sys/class/block/vd*; do
        [ -r "$sysdev/dev" ] || continue
        devno=
        read devno < "$sysdev/dev" 2>/dev/null || continue
        [ -n "$devno" ] || continue
        major=${devno%%:*}
        minor=${devno##*:}
        make_node "/dev/block/${sysdev##*/}" b "$major" "$minor"
    done
    for pmsg in /sys/class/misc/pmsg*/dev; do
        [ -r "$pmsg" ] || continue
        devno=
        read devno < "$pmsg" 2>/dev/null || continue
        [ -n "$devno" ] || continue
        make_node /dev/pmsg0 c "${devno%%:*}" "${devno##*:}"
        break
    done
}

prepare_dev_nodes
log "start; saving /sys/fs/pstore to metadata"

META_UUID='2cb31f9d-4f59-4969-9400-e8e9e8b4c82f'
tries=0
while [ "$MOUNTED" != 1 ] && [ "$tries" -lt 20 ]; do
    for candidate in /dev/block/sd*[0-9]* /dev/block/mmcblk*p*; do
        [ -b "$candidate" ] || continue
        info=$("$TOOLS/blkid" "$candidate" 2>/dev/null) || continue
        case "$info" in
            *UUID="$META_UUID"*) ;;
            *) continue ;;
        esac
        if /system/bin/mount -t ext4 -o rw "$candidate" /rescue-meta; then
            METADEV=$candidate
            MOUNTED=1
            break
        fi
    done
    [ "$MOUNTED" = 1 ] && break
    tries=$((tries + 1))
    [ "$tries" -lt 20 ] && "$TOOLS/sleep" 1
done
if [ "$MOUNTED" = 1 ]; then
    "$TOOLS/mkdir" -p /rescue-meta/evergo-pstore 2>/dev/null || true
    if [ -d /rescue-meta/evergo-pstore ]; then
        for f in /sys/fs/pstore/*; do
            [ -f "$f" ] || continue
            name=${f##*/}
            "$TOOLS/cat" "$f" > "/rescue-meta/evergo-pstore/$name" 2>/dev/null || true
            "$TOOLS/chmod" 0644 "/rescue-meta/evergo-pstore/$name" 2>/dev/null || true
        done
        {
            echo "captured_by=evergo-rescue-init"
            echo "metadata_device=$METADEV"
            echo "kernel_version=$(cat /proc/version 2>/dev/null)"
            echo "cmdline=$(cat /proc/cmdline 2>/dev/null)"
        } > /rescue-meta/evergo-pstore/RESCUE-INFO.txt 2>/dev/null || true
        "$TOOLS/chmod" 0644 /rescue-meta/evergo-pstore/RESCUE-INFO.txt 2>/dev/null || true
        "$TOOLS/sync"
        log "pstore copied to $METADEV:/evergo-pstore"
    else
        log "metadata mounted but rescue directory creation failed"
    fi
    "$TOOLS/umount" /rescue-meta 2>/dev/null || log "metadata unmount failed"
else
    log "metadata mount failed; continuing to Android"
fi

export PATH=/system/bin:/vendor/bin:/sbin:/bin
exec /system/bin/init

