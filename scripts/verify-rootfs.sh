#!/usr/bin/env bash
# Verify a built evergo Ubuntu 22.04 LTS (jammy) desktop rootfs directory.
# Usage: verify-rootfs.sh <rootfs-dir>
# shellcheck disable=SC2015 # ok/bad update FAIL and cannot mask the opposite branch.
set -u
R="${1:?usage: verify-rootfs.sh <rootfs-dir>}"
FAIL=0
ok()   { echo "OK   $1"; }
bad()  { echo "FAIL $1"; FAIL=1; }
pkgver() {
  dpkg-query --admindir="$R/var/lib/dpkg" -W -f='${Version}' "$1" 2>/dev/null || true
}

grep -q 'VERSION_ID="22.04"' "$R/usr/lib/os-release" 2>/dev/null \
  && ok "os-release is Ubuntu 22.04" || bad "os-release is Ubuntu 22.04"
grep -q 'jammy' "$R/etc/apt/sources.list.d/ubuntu.sources" 2>/dev/null \
  && ok "apt sources point at jammy" || bad "apt sources point at jammy"
grep -q 'resolute' "$R/etc/apt/sources.list.d/ubuntu.sources" 2>/dev/null \
  && bad "no resolute in apt sources" || ok "no resolute in apt sources"
for p in usr/bin/gnome-shell usr/sbin/gdm3 usr/bin/ibus usr/sbin/sshd \
         usr/sbin/e2fsck usr/sbin/resize2fs; do
  [ -e "$R/$p" ] && ok "/$p present" || bad "/$p present"
done

SYSTEMD_VERSION="$(pkgver systemd)"
case "$SYSTEMD_VERSION" in
  249.*) ok "systemd 249 present ($SYSTEMD_VERSION)" ;;
  *) bad "systemd 249 expected (got ${SYSTEMD_VERSION:-missing})" ;;
esac
GNOME_VERSION="$(pkgver gnome-shell)"
case "$GNOME_VERSION" in
  42.*|1:42.*) ok "GNOME Shell 42 present ($GNOME_VERSION)" ;;
  *) bad "GNOME Shell 42 expected (got ${GNOME_VERSION:-missing})" ;;
esac

BUSYBOX=""
for p in bin/busybox usr/bin/busybox; do
  if [ -x "$R/$p" ]; then BUSYBOX="$R/$p"; break; fi
done
if [ -n "$BUSYBOX" ] && ! readelf -l "$BUSYBOX" 2>/dev/null | grep -q 'Requesting program interpreter'; then
  ok "static busybox present"
else
  bad "static busybox present"
fi
grep -q '^LABEL=evergo-ubuntu / ext4 noatime' "$R/etc/fstab" 2>/dev/null \
  && ok "root fstab uses evergo-ubuntu label" || bad "root fstab uses evergo-ubuntu label"
grep -q 'zh_CN.UTF-8' "$R/etc/default/locale" 2>/dev/null \
  && ok "zh_CN locale default" || bad "zh_CN locale default"
[ -e "$R/usr/bin/qemu-aarch64-static" ] \
  && bad "qemu binary removed from image" || ok "qemu binary removed from image"
echo "systemd: ${SYSTEMD_VERSION:-unknown}"
echo "gnome-shell: ${GNOME_VERSION:-unknown}"
echo "size: $(du -sh "$R" 2>/dev/null | cut -f1)"
exit $FAIL
