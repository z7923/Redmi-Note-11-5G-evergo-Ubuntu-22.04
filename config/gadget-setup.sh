#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Bring up configfs USB RNDIS + ACM serial before switch_root for recovery access.
setup_usb_gadget() {
    mount -t configfs none /sys/kernel/config 2>/dev/null
    G=/sys/kernel/config/usb_gadget/evergo
    UDC=
    i=0
    while [ "$i" -lt 8 ]; do
        UDC=
        for candidate in /sys/class/udc/*; do
            [ -e "$candidate" ] || continue
            UDC=${candidate##*/}
            break
        done
        [ -n "$UDC" ] && break
        delay 1
        i=$((i + 1))
    done
    [ -z "$UDC" ] && { log "gadget: no UDC"; return 1; }

    if [ -d "$G" ]; then
        [ -e "$G/UDC" ] && echo "" > "$G/UDC" 2>/dev/null
        find "$G/configs" -type l -delete 2>/dev/null
        rm -rf "${G:?}/functions/"* "${G:?}/configs/"* "${G:?}/strings/"* 2>/dev/null
        rmdir "$G" 2>/dev/null
    fi
    mkdir -p "$G" || return 1
    cd "$G" || return 1

    echo 0x1d6b > idVendor
    echo 0x0104 > idProduct
    echo 0x0200 > bcdUSB
    echo 0x0100 > bcdDevice
    mkdir -p strings/0x409
    echo "evergo" > strings/0x409/manufacturer
    echo "evergo" > strings/0x409/product
    echo "evergo-initramfs" > strings/0x409/serialnumber
    mkdir -p configs/c.1/strings/0x409
    echo "evergo recovery network" > configs/c.1/strings/0x409/configuration
    echo 250 > configs/c.1/MaxPower

    mkdir -p functions/rndis.usb0 2>/dev/null || {
        log "gadget: rndis unsupported"
        return 1
    }
    echo "02:11:22:33:44:55" > functions/rndis.usb0/host_addr 2>/dev/null
    echo "02:11:22:33:44:56" > functions/rndis.usb0/dev_addr 2>/dev/null
    ln -sfn functions/rndis.usb0 configs/c.1/rndis.usb0 2>/dev/null
    mkdir -p functions/acm.usb0 2>/dev/null || log "gadget: acm unsupported"
    if [ -d functions/acm.usb0 ]; then
        ln -sfn functions/acm.usb0 configs/c.1/acm.usb0 2>/dev/null
    fi
    if echo "$UDC" > UDC 2>/dev/null; then
        log "gadget: rndis/acm bound to $UDC"
        i=0
        while [ "$i" -lt 8 ]; do
            if [ -e /sys/class/net/usb0 ] || [ -r /sys/class/tty/ttyGS0/dev ]; then
                if [ -r /sys/class/tty/ttyGS0/dev ]; then
                    devno=
                    read devno < /sys/class/tty/ttyGS0/dev || devno=
                    [ -n "$devno" ] && {
                        gmajor=${devno%%:*}
                        gminor=${devno##*:}
                        [ -e /dev/ttyGS0 ] || /system/bin/mknod /dev/ttyGS0 c "$gmajor" "$gminor" 2>/dev/null || true
                    }
                fi
                return 0
            fi
            delay 1
            i=$((i + 1))
        done
        log "gadget: neither rndis usb0 nor acm ttyGS0 appeared"
    else
        log "gadget: rndis UDC bind failed"
    fi
    echo "" > UDC 2>/dev/null
    rm -f configs/c.1/rndis.usb0 2>/dev/null
    rm -f configs/c.1/acm.usb0 2>/dev/null
    rm -rf functions/rndis.usb0 2>/dev/null
    rm -rf functions/acm.usb0 2>/dev/null
    return 1
}

cleanup_usb_gadget() {
    G=/sys/kernel/config/usb_gadget/evergo
    [ -d "$G" ] || return 0
    echo "" > "$G/UDC" 2>/dev/null || true
    rm -f "$G/configs/c.1/rndis.usb0" 2>/dev/null || true
    rm -f "$G/configs/c.1/acm.usb0" 2>/dev/null || true
    rmdir "$G/functions/rndis.usb0" 2>/dev/null || true
    rmdir "$G/functions/acm.usb0" 2>/dev/null || true
    rmdir "$G/configs/c.1/strings/0x409" "$G/configs/c.1" 2>/dev/null || true
    rmdir "$G/strings/0x409" "$G/functions" "$G/configs" "$G/strings" 2>/dev/null || true
    rmdir "$G" 2>/dev/null || true
}
