#!/system/bin/sh
# evergo hybrid init: keep the complete OEM ramdisk, boot Ubuntu 22.04 when a
# labelled userdata is present, otherwise continue into the stock Android init.

PATH=/evergo-tools/bin:/usr/sbin:/usr/bin:/system/bin:/vendor/bin:/sbin:/bin
TOOLS=/evergo-tools/bin
ROOT_LABEL=evergo-ubuntu
ROOTDEV=
MOUNTED=0
WDT_PID=

log() {
    echo "[evergo-init] $*" > /dev/console 2>/dev/null
    echo "[evergo-init] $*" >> /tmp/evergo-init.log 2>/dev/null
    [ -e /dev/pmsg0 ] && echo "[evergo-init] $*" > /dev/pmsg0 2>/dev/null || true
    if [ -d /newroot/var/log ]; then
        echo "[evergo-init] $*" >> /newroot/var/log/evergo-init.log 2>/dev/null
    fi
}

make_node() {
    path=$1; kind=$2; major=$3; minor=$4
    [ -e "$path" ] || /system/bin/mknod "$path" "$kind" "$major" "$minor" 2>/dev/null || true
}

prepare_dev_nodes() {
    /system/bin/mkdir -p /dev /dev/pts /dev/shm /dev/block /tmp /newroot /run
    make_node /dev/console c 5 1
    make_node /dev/null c 1 3
    # Preserve early kernel messages and console after /dev is replaced by tmpfs.
    exec >/dev/console 2>&1
    /system/bin/mount -t proc proc /proc 2>/dev/null || true
    /system/bin/mount -t sysfs sysfs /sys 2>/dev/null || true
    # Use kernel devtmpfs when supported; otherwise populate tmpfs explicitly
    # explicitly from sysfs, as Android's ueventd normally would.
    if ! /system/bin/mount -t devtmpfs -o mode=755,nosuid devtmpfs /dev 2>/dev/null; then
        /system/bin/mount -t tmpfs -o mode=755,nosuid tmpfs /dev 2>/dev/null || true
    fi
    /system/bin/mkdir -p /dev/pts /dev/shm /dev/block /tmp /newroot /run
    /system/bin/mount -t devpts devpts /dev/pts 2>/dev/null || true
    make_node /dev/console c 5 1
    make_node /dev/null c 1 3
    make_node /dev/zero c 1 5
    make_node /dev/full c 1 7
    make_node /dev/random c 1 8
    make_node /dev/urandom c 1 9
    make_node /dev/kmsg c 1 11
    make_node /dev/tty c 5 0
    make_node /dev/ptmx c 5 2
    for sysdev in /sys/class/block/sd* /sys/class/block/mmcblk* /sys/class/block/vd*; do
        [ -r "$sysdev/dev" ] || continue
        devno=
        read devno < "$sysdev/dev" 2>/dev/null || continue
        [ -n "$devno" ] || continue
        major=${devno%%:*}
        minor=${devno##*:}
        name=${sysdev##*/}
        make_node "/dev/block/$name" b "$major" "$minor"
    done
    for pmsg in /sys/class/misc/pmsg*/dev; do
        [ -r "$pmsg" ] || continue
        devno=
        read devno < "$pmsg" 2>/dev/null || continue
        [ -n "$devno" ] || continue
        major=${devno%%:*}
        minor=${devno##*:}
        make_node /dev/pmsg0 c "$major" "$minor"
        break
    done
}

delay() {
    "$TOOLS/sleep" "${1:-1}" 2>/dev/null || "$TOOLS/usleep" 1000000 2>/dev/null || true
}

has_ubuntu_label() {
    info=$("$TOOLS/blkid" "$1" 2>/dev/null)
    case "$info" in
        *LABEL="$ROOT_LABEL"*) return 0 ;;
        *) return 1 ;;
    esac
}

disarm_watchdog() {
    [ -e /dev/watchdog ] || return 0
    echo V >&3 2>/dev/null || true
    if [ -n "$WDT_PID" ]; then
        kill "$WDT_PID" 2>/dev/null || true
        wait "$WDT_PID" 2>/dev/null || true
    fi
    WDT_PID=
    exec 3>&- 2>/dev/null || true
}

fallback_android() {
    log "$1; returning to Android"
    cleanup_usb_gadget
    if [ "$MOUNTED" = 1 ]; then
        "$TOOLS/umount" /newroot 2>/dev/null || true
    fi
    disarm_watchdog
    # The proven diagnostic ramdisk waited about 20 seconds before handing
    # PID 1 back to Android. Keep that timing window on the no-OS fallback.
    if [ "${2:-0}" -gt 0 ] 2>/dev/null && [ -x /system/bin/sleep ]; then
        /system/bin/sleep "$2"
    fi
    export PATH=/system/bin:/vendor/bin:/sbin:/bin
    exec /system/bin/init
}

prepare_dev_nodes
/system/bin/mkdir -p /newroot/var/log

log "start; waiting for a filesystem labelled $ROOT_LABEL"
# shellcheck disable=SC1091
. /gadget-setup.sh

i=0
while [ -z "$ROOTDEV" ] && [ "$i" -lt 3 ]; do
    # evergo OS1.0.1.0 maps userdata to /dev/block/sdc58. Check that exact
    # gadget node before ueventd has created /dev/block/by-name symlinks.
    for candidate in /dev/block/by-name/userdata /dev/disk/by-partlabel/userdata /dev/block/sdc58; do
        [ -b "$candidate" ] || continue
        if has_ubuntu_label "$candidate"; then
            ROOTDEV=$candidate
            break
        fi
    done
    [ -n "$ROOTDEV" ] && break
    delay 1
    i=$((i + 1))
done

[ -n "$ROOTDEV" ] || fallback_android "Ubuntu-labelled userdata was not found" 17
log "Ubuntu userdata: $ROOTDEV"

# Start recovery networking and watchdog only after Ubuntu is confirmed. This
# keeps the Android fallback path below the bootloader retry window.
setup_usb_gadget || log "RNDIS recovery gadget unavailable"
if "$TOOLS/ifconfig" usb0 >/dev/null 2>&1; then
    "$TOOLS/ifconfig" usb0 169.254.42.1 netmask 255.255.0.0 up 2>/dev/null || true
    log "usb0 configured at 169.254.42.1/16"
fi

if [ -e /dev/watchdog ]; then
    exec 3>/dev/watchdog
    ( while : ; do echo . >&3; delay 8; done ) &
    WDT_PID=$!
    log "watchdog feeder started (pid $WDT_PID)"
fi

if ! "$TOOLS/mount" -t ext4 -o rw,noatime "$ROOTDEV" /newroot; then
    fallback_android "failed to mount Ubuntu userdata"
fi
MOUNTED=1

if [ ! -e /newroot/.evergo-grown ]; then
    log "first Ubuntu boot: checking and growing the filesystem"
    "$TOOLS/umount" /newroot 2>/dev/null || fallback_android "cannot unmount before fsck"
    MOUNTED=0
    FSCK_OK=0
    if [ -x /usr/sbin/e2fsck ] && [ -x /usr/sbin/resize2fs ]; then
        /usr/sbin/e2fsck -fp "$ROOTDEV" >> /tmp/grow.log 2>&1
        FSCK_RC=$?
        log "e2fsck rc=$FSCK_RC"
        if [ "$FSCK_RC" -le 1 ] && /usr/sbin/resize2fs "$ROOTDEV" >> /tmp/grow.log 2>&1; then
            FSCK_OK=1
            log "resize2fs succeeded"
        else
            log "resize2fs failed; continuing without resize"
        fi
    else
        log "e2fsck or resize2fs missing; continuing without resize"
    fi
    if ! "$TOOLS/mount" -t ext4 -o rw,noatime "$ROOTDEV" /newroot; then
        fallback_android "failed to remount Ubuntu userdata"
    fi
    MOUNTED=1
    if [ "$FSCK_OK" = 1 ]; then
        "$TOOLS/touch" /newroot/.evergo-grown 2>/dev/null || true
    fi
fi

SYSTEMD=/newroot/usr/lib/systemd/systemd
if [ ! -x "$SYSTEMD" ]; then
    fallback_android "Ubuntu systemd is missing"
fi

log "switching to Ubuntu 22.04 systemd"
"$TOOLS/mount" --move /dev /newroot/dev 2>/dev/null || log "could not move /dev"
"$TOOLS/mount" --move /proc /newroot/proc 2>/dev/null || log "could not move /proc"
"$TOOLS/mount" --move /sys /newroot/sys 2>/dev/null || log "could not move /sys"
disarm_watchdog
"$TOOLS/switch_root" /newroot /usr/lib/systemd/systemd

# switch_root only returns when it fails. The mounts may already have moved, so
# preserve the diagnostic and continue into the Android binary as a last resort.
echo "[evergo-init] switch_root failed" > /newroot/dev/console 2>/dev/null || true
export PATH=/system/bin:/vendor/bin:/sbin:/bin
exec /system/bin/init
