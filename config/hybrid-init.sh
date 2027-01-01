#!/evergo-tools/bin/sh
# evergo hybrid init: keep the complete OEM ramdisk, boot Ubuntu 22.04 when a
# labelled userdata is present, otherwise continue into the stock Android init.

PATH=/evergo-tools/bin:/usr/sbin:/usr/bin:/system/bin:/vendor/bin:/sbin:/bin
TOOLS=/evergo-tools/bin
ROOT_LABEL=evergo-ubuntu
ROOTDEV=
MOUNTED=0
WDT_PID=
TRACE_MARKER=/evergo-countrycode-trace
TRACE_DEV=/dev/block/sdc2
# countrycode is a verified all-zero 2 MiB partition on this retail device.
# Use only its final 64 KiB during diagnostics; boot does not touch this region.
TRACE_SEEK_BLOCKS=496

append_trace() {
    [ -e "$TRACE_MARKER" ] || return 0
    [ -d /tmp ] || return 0
    echo "$*" >> /tmp/evergo-trace-body.txt 2>/dev/null || return 0
}

flush_trace() {
    [ -e "$TRACE_MARKER" ] || return 0
    [ -b "$TRACE_DEV" ] || return 0
    [ -r /tmp/evergo-trace-body.txt ] || return 0
    size=
    [ -r /sys/class/block/sdc2/size ] && read size < /sys/class/block/sdc2/size 2>/dev/null
    [ "$size" = 4096 ] || return 0
    {
        "$TOOLS/cat" /tmp/evergo-trace-body.txt 2>/dev/null
        echo "---EVERGO-TRACE-END---"
    } > /tmp/evergo-trace.bin 2>/dev/null || return 0
    "$TOOLS/dd" if=/tmp/evergo-trace.bin of="$TRACE_DEV" \
        bs=4096 seek="$TRACE_SEEK_BLOCKS" conv=notrunc 2>/dev/null || true
}

setup_usb_serial() {
    SERIAL_SETUP_FAIL=
    SERIAL_UDC=
    if [ ! -d /sys/kernel/config ]; then
        SERIAL_SETUP_FAIL=no_sys_config
        return 1
    fi
    "$TOOLS/mount" -t configfs none /sys/kernel/config 2>/dev/null || true
    if [ ! -d /sys/kernel/config/usb_gadget ]; then
        SERIAL_SETUP_FAIL=configfs_mount
        return 1
    fi
    if [ -x "$TOOLS/wait-udc" ]; then
        "$TOOLS/wait-udc" || true
    fi
    udc=
    for candidate in /sys/class/udc/*; do
        [ -e "$candidate" ] || continue
        udc=${candidate##*/}
        break
    done
    if [ -z "$udc" ]; then
        SERIAL_SETUP_FAIL=no_udc
        return 1
    fi
    SERIAL_UDC=$udc
    g=/sys/kernel/config/usb_gadget/evergo-serial
    "$TOOLS/mkdir" -p "$g" 2>/dev/null || { SERIAL_SETUP_FAIL=mkdir_gadget; return 1; }
    echo 0x1d6b > "$g/idVendor" 2>/dev/null || { SERIAL_SETUP_FAIL=id_vendor; return 1; }
    echo 0x0104 > "$g/idProduct" 2>/dev/null || { SERIAL_SETUP_FAIL=id_product; return 1; }
    echo 0x0200 > "$g/bcdUSB" 2>/dev/null || { SERIAL_SETUP_FAIL=bcd_usb; return 1; }
    echo 0x0100 > "$g/bcdDevice" 2>/dev/null || { SERIAL_SETUP_FAIL=bcd_device; return 1; }
    "$TOOLS/mkdir" -p "$g/strings/0x409" 2>/dev/null || { SERIAL_SETUP_FAIL=mkdir_strings; return 1; }
    echo evergo > "$g/strings/0x409/manufacturer"
    echo evergo-serial > "$g/strings/0x409/product"
    echo evergo-diag > "$g/strings/0x409/serialnumber"
    "$TOOLS/mkdir" -p "$g/configs/c.1/strings/0x409" 2>/dev/null || { SERIAL_SETUP_FAIL=mkdir_config; return 1; }
    echo "serial diagnostic" > "$g/configs/c.1/strings/0x409/configuration"
    "$TOOLS/mkdir" -p "$g/functions/acm.usb0" 2>/dev/null || { SERIAL_SETUP_FAIL=mkdir_acm; return 1; }
    "$TOOLS/ln" -sfn "$g/functions/acm.usb0" "$g/configs/c.1/acm.usb0" 2>/dev/null || { SERIAL_SETUP_FAIL=link_acm; return 1; }
    echo "$udc" > "$g/UDC" 2>/dev/null || { SERIAL_SETUP_FAIL=bind_udc; return 1; }
    if [ ! -e /dev/ttyGS0 ] && [ -r /sys/class/tty/ttyGS0/dev ]; then
        ttydev=
        read ttydev < /sys/class/tty/ttyGS0/dev 2>/dev/null || ttydev=
        if [ -n "$ttydev" ]; then
            ttymajor=${ttydev%%:*}
            ttyminor=${ttydev##*:}
            "$TOOLS/busybox" mknod /dev/ttyGS0 c "$ttymajor" "$ttyminor" 2>/dev/null || true
        fi
    fi
    if [ -e /dev/ttyGS0 ]; then
        return 0
    fi
    SERIAL_SETUP_FAIL=no_ttygs
    return 1
}

# Earliest possible userspace marker. Use only shell builtins first so a
# broken/hanging toybox binary cannot hide whether /init started at all.
echo "<6>[evergo-init] shell alive pid=$$" > /dev/kmsg || true
echo "[evergo-init] shell alive" > /dev/console || true
[ -e /dev/null ] || "$TOOLS/busybox" mknod /dev/null c 1 3 || true
[ -e /dev/kmsg ] || "$TOOLS/busybox" mknod /dev/kmsg c 1 11 || true
[ -e /dev/console ] || "$TOOLS/busybox" mknod /dev/console c 5 1 || true
[ -d /tmp ] || /evergo-tools/bin/mkdir -p /tmp || true
echo "<6>[evergo-init] script entered pid=$$" > /dev/kmsg || true
echo "[evergo-init] script entered" > /dev/console || true

log() {
    msg="[evergo-init] $*"
    if [ -e /dev/kmsg ]; then
        echo "<6>$msg" > /dev/kmsg 2>/dev/null || true
    fi
    echo "$msg" > /dev/console 2>/dev/null
    echo "$msg" >> /tmp/evergo-init.log 2>/dev/null
    [ -e /dev/pmsg0 ] && echo "$msg" > /dev/pmsg0 2>/dev/null || true
    if [ -d /newroot/var/log ]; then
        echo "$msg" >> /newroot/var/log/evergo-init.log 2>/dev/null
    fi
    append_trace "$msg"
}

make_node() {
    path=$1; kind=$2; major=$3; minor=$4
    [ -e "$path" ] || "$TOOLS/busybox" mknod "$path" "$kind" "$major" "$minor" 2>/dev/null || true
}

prepare_dev_nodes() {
    log "prepare: begin"
    /evergo-tools/bin/mkdir -p /dev /dev/pts /dev/shm /dev/block /tmp /newroot /run
    log "prepare: dirs created"
    make_node /dev/console c 5 1
    make_node /dev/null c 1 3
    log "prepare: console and null ready"
    # Preserve early kernel messages and console after /dev is replaced by tmpfs.
    exec >/dev/console 2>&1
    log "prepare: console redirected"
    /evergo-tools/bin/mount -t proc proc /proc 2>/dev/null || true
    log "prepare: proc mounted"
    /evergo-tools/bin/mount -t sysfs sysfs /sys 2>/dev/null || true
    log "prepare: sysfs mounted"
    # The kernel already mounts devtmpfs at /dev (verified by /dev/kmsg).
    # Do not overmount it with tmpfs; that hangs busybox mount on this kernel.
    /evergo-tools/bin/mkdir -p /dev/pts /dev/shm /dev/block /tmp /newroot /run
    make_node /dev/null c 1 3
    make_node /dev/kmsg c 1 11
    make_node /dev/console c 5 1
    log "prepare: devtmpfs ready"
    /evergo-tools/bin/mount -t devpts devpts /dev/pts 2>/dev/null || true
    log "prepare: devpts mounted"
    make_node /dev/console c 5 1
    make_node /dev/null c 1 3
    make_node /dev/zero c 1 5
    make_node /dev/full c 1 7
    make_node /dev/random c 1 8
    make_node /dev/urandom c 1 9
    make_node /dev/kmsg c 1 11
    make_node /dev/tty c 5 0
    make_node /dev/ptmx c 5 2
    log "prepare: base nodes ready"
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
    log "prepare: block nodes done"
    # CONFIG_PSTORE_PMSG creates /sys/class/pmsg/pmsg0, not a misc device.
    # Check both locations so early userspace markers persist across a failed boot.
    for pmsg in /sys/class/pmsg/pmsg0/dev /sys/class/pmsg/*/dev /sys/class/misc/pmsg*/dev; do
        [ -r "$pmsg" ] || continue
        devno=
        read devno < "$pmsg" 2>/dev/null || continue
        [ -n "$devno" ] || continue
        major=${devno%%:*}
        minor=${devno##*:}
        make_node /dev/pmsg0 c "$major" "$minor"
        break
    done
    log "prepare: pmsg nodes done"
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
    export PATH=/system/bin:/vendor/bin:/sbin:/bin
    log "fallback: exec /system/bin/init"
    flush_trace
    exec /system/bin/init
}

prepare_dev_nodes
/system/bin/mkdir -p /newroot/var/log

log "prepare_dev_nodes complete; pid=$$"
log "start; waiting for a filesystem labelled $ROOT_LABEL"
log "probing Android dynamic shell after mounts"
(
    /system/bin/sh -c "echo '<6>[evergo-post] system-sh-ok' > /dev/kmsg"
    rc=$?
    echo "<6>[evergo-post] system-sh rc=$rc" > /dev/kmsg
) >> /dev/kmsg 2>&1 &
# shellcheck disable=SC1091
log "sourcing gadget-setup.sh"
. /gadget-setup.sh
log "gadget-setup.sh sourced"

log "waiting for UFS block devices with busy wait (no sleep)"
if [ -x "$TOOLS/wait-udev" ]; then
    "$TOOLS/wait-udev"
    wait_rc=$?
    log "wait-udev rc=$wait_rc"
else
    log "wait-udev helper missing"
fi

# Diagnostic-only hook used by test ramdisks. Production ramdisks do not carry
# this marker, so normal Ubuntu probing and Android fallback remain unchanged.
if [ -e /evergo-direct-android-fallback ]; then
    trace_devno=
    if [ -r /sys/class/block/sdc2/dev ]; then
        read trace_devno < /sys/class/block/sdc2/dev 2>/dev/null || trace_devno=
    fi
    if [ -n "$trace_devno" ] && [ ! -e /evergo-cc ]; then
        trace_major=${trace_devno%%:*}
        trace_minor=${trace_devno##*:}
        "$TOOLS/busybox" mknod /evergo-cc b "$trace_major" "$trace_minor" 2>/dev/null || true
    fi
    if [ -b /evergo-cc ]; then
        log "diagnostic trace block node /evergo-cc ready"
    else
        log "diagnostic trace block node /evergo-cc missing"
    fi
    log "diagnostic direct Android fallback requested; returning to Android"
    export PATH=/system/bin:/vendor/bin:/sbin:/bin
    if [ -x "$TOOLS/ns-supervisor" ]; then
        if setup_usb_serial; then
            log "diagnostic USB ACM serial gadget ready udc=$SERIAL_UDC tty=/dev/ttyGS0"
        else
            log "diagnostic USB ACM serial gadget unavailable step=$SERIAL_SETUP_FAIL udc=$SERIAL_UDC"
        fi
        log "fallback: unmount proc/sys and launch nested PID 1 supervisor"
        flush_trace
        "$TOOLS/umount" /sys 2>/dev/null || "$TOOLS/umount" -l /sys 2>/dev/null || true
        "$TOOLS/umount" /proc 2>/dev/null || "$TOOLS/umount" -l /proc 2>/dev/null || true
        exec "$TOOLS/ns-supervisor"
    fi
    if [ -x "$TOOLS/kmsg-capture" ]; then
        log "fallback: unmount proc/sys and launch /system/bin/init as child"
        flush_trace
        "$TOOLS/umount" /sys 2>/dev/null || "$TOOLS/umount" -l /sys 2>/dev/null || true
        "$TOOLS/umount" /proc 2>/dev/null || "$TOOLS/umount" -l /proc 2>/dev/null || true
        /system/bin/init >/dev/console 2>&1 &
        exec "$TOOLS/kmsg-capture"
    fi
    log "fallback: exec /system/bin/init"
    flush_trace
    "$TOOLS/umount" /sys 2>/dev/null || "$TOOLS/umount" -l /sys 2>/dev/null || true
    "$TOOLS/umount" /proc 2>/dev/null || "$TOOLS/umount" -l /proc 2>/dev/null || true
    exec /system/bin/init
fi

# TWRP/stock dmesg confirm the evergo userdata mapping is sdc58. Create the
# /dev/block alias from sysfs and test its filesystem label directly.
if [ -r /sys/class/block/sdc58/dev ]; then
    read devno < /sys/class/block/sdc58/dev 2>/dev/null || devno=
    if [ -n "$devno" ]; then
        major=${devno%%:*}
        minor=${devno##*:}
        make_node /dev/block/sdc58 b "$major" "$minor"
    fi
fi

for candidate in /dev/block/sdc58 /dev/sdc58 /dev/block/by-name/userdata /dev/block/platform/bootdevice/by-name/userdata; do
    [ -b "$candidate" ] || continue
    log "checking userdata candidate $candidate"
    if has_ubuntu_label "$candidate"; then
        ROOTDEV=$candidate
        break
    fi
done

[ -n "$ROOTDEV" ] || fallback_android "Ubuntu-labelled userdata was not found"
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
if [ -e /dev/kmsg ]; then
    echo "<3>[evergo-init] switch_root failed" > /dev/kmsg 2>/dev/null || true
fi
export PATH=/system/bin:/vendor/bin:/sbin:/bin
exec /system/bin/init
