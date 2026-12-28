#!/bin/sh
# Mount the Ubuntu userdata filesystem, grow it once, and hand over to systemd.
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
ROOT_LABEL=evergo-ubuntu

_now() { awk '{printf "%d", $1}' /proc/uptime 2>/dev/null || echo 0; }

HAVE_SLEEP=0
HAVE_USLEEP=0
if sleep 0.05 >/dev/null 2>&1; then HAVE_SLEEP=1; fi
if usleep 1000 >/dev/null 2>&1; then HAVE_USLEEP=1; fi

delay() {
    _n=${1:-1}
    if [ "$HAVE_SLEEP" = 1 ]; then
        sleep "$_n" 2>/dev/null && return 0
    fi
    if [ "$HAVE_USLEEP" = 1 ]; then
        usleep $((_n * 1000000)) 2>/dev/null && return 0
    fi
    _end=$(( $(_now) + _n ))
    _guard=0
    while [ "$(_now)" -lt "$_end" ]; do
        _guard=$((_guard + 1))
        [ "$_guard" -gt 200000 ] && break
    done
}

log() {
    echo "[init] $*" >> /tmp/init.log 2>/dev/null
    [ -d /newroot/var/log ] && echo "[init] $*" >> /newroot/var/log/evergo-init.log 2>/dev/null
    echo "[init] $*" > /dev/console 2>/dev/null
}

mount -t proc none /proc 2>/dev/null
mount -t sysfs none /sys 2>/dev/null
mount -t devtmpfs none /dev 2>/dev/null
mkdir -p /newroot /tmp

log "init start"
# Runtime-only file assembled into the CPIO archive.
# shellcheck disable=SC1091
. /gadget-setup.sh
setup_usb_gadget
if ifconfig usb0 >/dev/null 2>&1; then
    ifconfig usb0 169.254.42.1 netmask 255.255.0.0 up 2>/dev/null
    log "usb0 configured for recovery access"
fi

WDT_PID=
if [ -e /dev/watchdog ]; then
    exec 3>/dev/watchdog
    ( while : ; do echo . >&3; delay 8; done ) &
    WDT_PID=$!
    log "watchdog fed (pid $WDT_PID)"
fi

ROOTDEV=
i=0
while [ "$i" -lt 40 ]; do
    for candidate in /dev/block/by-name/userdata /dev/disk/by-partlabel/userdata; do
        [ -b "$candidate" ] || continue
        info=$(blkid "$candidate" 2>/dev/null)
        if echo "$info" | grep -q "LABEL=\"$ROOT_LABEL\""; then
            ROOTDEV=$candidate
            break
        fi
    done
    [ -n "$ROOTDEV" ] && break

    for candidate in /dev/mmcblk*p* /dev/sd?* /dev/vd?*; do
        [ -b "$candidate" ] || continue
        info=$(blkid "$candidate" 2>/dev/null)
        if echo "$info" | grep -q "LABEL=\"$ROOT_LABEL\""; then
            ROOTDEV=$candidate
            break
        fi
    done
    [ -n "$ROOTDEV" ] && break
    delay 1
    i=$((i + 1))
done

if [ -n "$ROOTDEV" ]; then
    log "root device: $ROOTDEV ($(blockdev --getsize64 "$ROOTDEV" 2>/dev/null))"
    mount -t ext4 -o rw,noatime "$ROOTDEV" /newroot 2>/dev/null
    MOUNT_RC=$?
    log "mount rc=$MOUNT_RC"
    if [ "$MOUNT_RC" = 0 ] && [ ! -e /newroot/.evergo-grown ]; then
        log "growing filesystem to partition size"
        umount /newroot 2>/dev/null
        GREW=0
        if [ -x /usr/sbin/e2fsck ] && [ -x /usr/sbin/resize2fs ]; then
            /usr/sbin/e2fsck -fp "$ROOTDEV" >> /tmp/grow.log 2>&1
            FSCK_RC=$?
            log "e2fsck rc=$FSCK_RC"
            if [ "$FSCK_RC" -le 1 ] && /usr/sbin/resize2fs "$ROOTDEV" >> /tmp/grow.log 2>&1; then
                GREW=1
                log "resize2fs ok"
            else
                log "resize2fs failed"
            fi
        else
            log "e2fs tools missing"
        fi
        mount -t ext4 -o rw,noatime "$ROOTDEV" /newroot 2>/dev/null
        MOUNT_RC=$?
        log "remount rc=$MOUNT_RC"
        if [ "$GREW" = 1 ] && [ "$MOUNT_RC" = 0 ]; then
            touch /newroot/.evergo-grown 2>/dev/null
        fi
    elif [ -e /newroot/.evergo-grown ]; then
        log "filesystem already grown"
    fi
else
    log "userdata filesystem with label $ROOT_LABEL was not found"
fi

INITBIN=
if [ -x /newroot/usr/lib/systemd/systemd ]; then
    if [ ! -e /newroot/sbin/init ]; then
        ln -sfn ../lib/systemd/systemd /newroot/sbin/init 2>/dev/null
    fi
    INITBIN=/usr/lib/systemd/systemd
fi
[ -z "$INITBIN" ] && [ -x /newroot/sbin/init ] && INITBIN=/sbin/init
[ -z "$INITBIN" ] && [ -x /newroot/usr/sbin/init ] && INITBIN=/usr/sbin/init
[ -z "$INITBIN" ] && [ -x /newroot/init ] && INITBIN=/init

if [ -n "$INITBIN" ]; then
    log "switch_root -> $INITBIN"
    if [ -e /dev/watchdog ]; then
        echo V >&3 2>/dev/null
        [ -n "$WDT_PID" ] && kill "$WDT_PID" 2>/dev/null
        [ -n "$WDT_PID" ] && wait "$WDT_PID" 2>/dev/null
        exec 3>&- 2>/dev/null
        log "watchdog handed over"
    fi
    mkdir -p /newroot/dev /newroot/proc /newroot/sys /newroot/run
    mount --move /dev /newroot/dev 2>/dev/null
    mount --move /proc /newroot/proc 2>/dev/null
    mount --move /sys /newroot/sys 2>/dev/null
    exec switch_root /newroot "$INITBIN"
fi

if [ -x /system/bin/init ]; then
    log "no bootable Ubuntu rootfs; returning to Android"
    cleanup_usb_gadget
    if [ -e /dev/watchdog ]; then
        echo V >&3 2>/dev/null
        if [ -n "$WDT_PID" ]; then
            kill "$WDT_PID" 2>/dev/null
            wait "$WDT_PID" 2>/dev/null
        fi
        exec 3>&- 2>/dev/null
    fi
    exec /system/bin/init
fi

# This fallback is only reachable in a standalone initramfs test, never in the
# production hybrid ramdisk where /system/bin/init is the Android fallback.
log "no bootable rootfs; dropping to shell"
while : ; do
    /bin/sh
    delay 1
done
