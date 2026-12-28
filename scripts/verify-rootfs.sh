#!/usr/bin/env bash
# Verify a built evergo Ubuntu 26.04 desktop rootfs directory.
# Usage: verify-rootfs.sh <rootfs-dir>
# shellcheck disable=SC2015 # ok/bad update FAIL and cannot mask the opposite branch.
set -u
R="${1:?usage: verify-rootfs.sh <rootfs-dir>}"
FAIL=0
ok()   { echo "OK   $1"; }
bad()  { echo "FAIL $1"; FAIL=1; }

grep -q 'VERSION_ID="26.04"' "$R/usr/lib/os-release" 2>/dev/null \
  && ok "os-release is Ubuntu 26.04" || bad "os-release is Ubuntu 26.04"
grep -q 'resolute' "$R/etc/apt/sources.list.d/ubuntu.sources" 2>/dev/null \
  && ok "apt sources point at resolute" || bad "apt sources point at resolute"
grep -q 'jammy' "$R/etc/apt/sources.list.d/ubuntu.sources" 2>/dev/null \
  && bad "no jammy in apt sources" || ok "no jammy in apt sources"
for p in usr/bin/gnome-shell usr/sbin/gdm3 usr/bin/ibus usr/sbin/sshd; do
  [ -e "$R/$p" ] && ok "/$p present" || bad "/$p present"
done
if [ -x "$R/bin/busybox" ] || [ -x "$R/usr/bin/busybox" ]; then
  ok "static busybox present"
else
  bad "static busybox present"
fi
grep -q '^LABEL=evergo-ubuntu / ext4 noatime' "$R/etc/fstab" 2>/dev/null \
  && ok "root fstab uses evergo-ubuntu label" || bad "root fstab uses evergo-ubuntu label"
if [ -f "$R/usr/lib/snapd/snapd" ] || [ -f "$R/usr/sbin/snapd" ] || [ -f "$R/usr/bin/snapd" ]; then
  ok "snapd daemon present"
else
  bad "snapd daemon present"
fi
if [ "$(readlink "$R/etc/systemd/system/snapd.service" 2>/dev/null)" = /dev/null ]; then
  bad "snapd.service not masked"
else
  ok "snapd.service not masked"
fi
grep -q 'zh_CN.UTF-8' "$R/etc/default/locale" 2>/dev/null \
  && ok "zh_CN locale default" || bad "zh_CN locale default"
[ -e "$R/usr/bin/qemu-aarch64-static" ] \
  && bad "qemu binary removed from image" || ok "qemu binary removed from image"
echo "size: $(du -sh "$R" 2>/dev/null | cut -f1)"
exit $FAIL
