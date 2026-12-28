#!/system/bin/sh
# Read-only evergo Ubuntu 22.04 boot diagnostic over USB ACM serial.

PATH=/evergo-tools/bin:/usr/sbin:/usr/bin:/system/bin:/vendor/bin:/sbin:/bin
TOOLS=/evergo-tools/bin
ROOT_LABEL=evergo-ubuntu
ROOTDEV=

log() {
    echo "[evergo-diag] $*" > /dev/ttyGS0 2>/dev/null || true
    echo "[evergo-diag] $*" > /dev/console 2>/dev/null || true
}

delay() {
    "$TOOLS/sleep" "${1:-1}" 2>/dev/null || "$TOOLS/usleep" 1000000 2>/dev/null || true
}

make_node() {
    path=$1; kind=$2; major=$3; minor=$4
    [ -e "$path" ] || /system/bin/mknod "$path" "$kind" "$major" "$minor" 2>/dev/null || true
}

/system/bin/mkdir -p /dev /tmp /newroot /run
make_node /dev/console c 5 1
make_node /dev/null c 1 3
exec >/dev/console 2>&1
/system/bin/mount -t proc proc /proc 2>/dev/null || true
/system/bin/mount -t sysfs sysfs /sys 2>/dev/null || true
/system/bin/mount -t tmpfs -o mode=755,nosuid tmpfs /dev 2>/dev/null || true
/system/bin/mkdir -p /dev/pts /dev/shm /dev/block /tmp /newroot /run
/system/bin/mount -t devpts devpts /dev/pts 2>/dev/null || true
for spec in "console c 5 1" "null c 1 3" "zero c 1 5" "full c 1 7" "random c 1 8" "urandom c 1 9" "kmsg c 1 11" "tty c 5 0" "ptmx c 5 2"; do
    set -- $spec
    make_node "/dev/$1" "$2" "$3" "$4"
done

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

# shellcheck disable=SC1091
. /gadget-setup.sh
setup_usb_gadget || true
exec >/tmp/evergo-diag.txt 2>&1

echo "===EVERGO-DIAG-START==="
date 2>/dev/null || true
echo "UDC:"
ls -l /sys/class/udc 2>/dev/null || true
echo "BLOCK_DEVS:"
ls -l /dev/block/sdc58 /dev/block/by-name/userdata 2>/dev/null || true

for candidate in /dev/block/by-name/userdata /dev/block/sdc58; do
    [ -b "$candidate" ] || continue
    info=$("$TOOLS/blkid" "$candidate" 2>/dev/null)
    echo "blkid $candidate: $info"
    case "$info" in
        *LABEL="$ROOT_LABEL"*) ROOTDEV=$candidate; break ;;
    esac
done

if [ -z "$ROOTDEV" ]; then
    echo "ROOTDEV_NOT_FOUND"
    while :; do delay 60; done
fi
echo "ROOTDEV=$ROOTDEV"
if ! "$TOOLS/mount" -t ext4 -o ro,noatime "$ROOTDEV" /newroot; then
    echo "MOUNT_FAILED"
    while :; do delay 60; done
fi

echo "===EVERGO-INIT-LOG==="
"$TOOLS/cat" /newroot/var/log/evergo-init.log 2>&1 || true
echo "===KERNEL-DMESG-TAIL==="
/system/bin/dmesg 2>/dev/null | "$TOOLS/tail" -n 500 || true

echo "===SYSTEMD-JOURNAL==="
/system/bin/mkdir -p /newroot/proc /newroot/sys /newroot/dev
"$TOOLS/mount" --bind /proc /newroot/proc 2>/dev/null || true
"$TOOLS/mount" --bind /sys /newroot/sys 2>/dev/null || true
"$TOOLS/mount" --bind /dev /newroot/dev 2>/dev/null || true
if [ -x /newroot/usr/bin/journalctl ]; then
    "$TOOLS/chroot" /newroot /usr/bin/journalctl --no-pager --all -b -n 1000 2>&1 || true
else
    echo "JOURNALCTL_MISSING"
fi
echo "===EVERGO-DIAG-END==="
"$TOOLS/tail" -c 60000 /tmp/evergo-diag.txt > /dev/pmsg0 2>/dev/null || true
if [ -e /dev/ttyGS0 ]; then
    "$TOOLS/cat" /tmp/evergo-diag.txt > /dev/ttyGS0 2>/dev/null || true
fi
"$TOOLS/sync" 2>/dev/null || true
echo "REQUEST_REBOOT_BOOTLOADER"
/system/bin/reboot bootloader 2>&1 || true
while :; do delay 60; done
