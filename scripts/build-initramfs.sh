#!/usr/bin/env bash
# Build an arm64 busybox initramfs from a prepared Ubuntu rootfs.
# Usage: build-initramfs.sh <rootfs-dir> <output.cpio.gz> <work-dir>
set -euo pipefail
ROOTFS="${1:?usage: build-initramfs.sh <rootfs-dir> <output.cpio.gz> <work-dir>}"
OUTPUT="${2:?usage: build-initramfs.sh <rootfs-dir> <output.cpio.gz> <work-dir>}"
WORK="${3:?usage: build-initramfs.sh <rootfs-dir> <output.cpio.gz> <work-dir>}"
[ "$(id -u)" -eq 0 ] || { echo "error: initramfs devices require root" >&2; exit 2; }
OUTPUT_DIR="$(cd "$(dirname "$OUTPUT")" && pwd)"
OUTPUT_ABS="$OUTPUT_DIR/$(basename "$OUTPUT")"
HERE="$(cd "$(dirname "$0")" && pwd)"
IR="$WORK/initramfs-tree"
rm -rf "$IR"
mkdir -p "$IR"/{bin,dev,proc,sys,tmp,run,newroot,usr/lib,usr/sbin,etc}
ln -sfn usr/lib "$IR/lib"
ln -sfn usr/lib "$IR/lib64"

BUSYBOX=
for candidate in "$ROOTFS/bin/busybox" "$ROOTFS/usr/bin/busybox"; do
  if [ -x "$candidate" ]; then BUSYBOX="$candidate"; break; fi
done
[ -n "$BUSYBOX" ] || { echo "error: busybox-static is missing from rootfs" >&2; exit 3; }
if readelf -l "$BUSYBOX" 2>/dev/null | grep "Requesting program interpreter" >/dev/null; then
  echo "error: rootfs busybox is dynamically linked" >&2
  exit 3
fi
cp "$BUSYBOX" "$IR/bin/busybox"
chmod 755 "$IR/bin/busybox"
for applet in sh mount umount cat gzip losetup switch_root sleep usleep echo ls mkdir ln sync \
  dd blockdev df head tail grep sed touch cut awk ps kill killall od tr printf rm rmdir \
  find ifconfig tc sysctl blkid chmod; do
  ln -sfn busybox "$IR/bin/$applet"
done
mknod "$IR/dev/console" c 5 1
mknod "$IR/dev/null" c 1 3
chmod 600 "$IR/dev/console"
chmod 666 "$IR/dev/null"

copy_tool() {
  tool="$1"
  for binary in "/usr/sbin/$tool" "/sbin/$tool"; do
    if [ -x "$ROOTFS$binary" ]; then
      python3 "$HERE/collect-libs.py" "$ROOTFS" "$binary" "$IR"
      break
    fi
  done
}
for tool in e2fsck resize2fs; do
  copy_tool "$tool"
  if [ -x "$IR/sbin/$tool" ] && [ ! -e "$IR/usr/sbin/$tool" ]; then
    ln -sfn "/sbin/$tool" "$IR/usr/sbin/$tool"
  fi
  [ -x "$IR/usr/sbin/$tool" ] || echo "warning: $tool missing; first-boot grow disabled" >&2
done

install -m 755 "$HERE/../config/initramfs-init.sh" "$IR/init"
install -m 644 "$HERE/../config/gadget-setup.sh" "$IR/gadget-setup.sh"
(
  cd "$IR"
  find . -print0 | cpio --null --format=newc -o --owner 0:0 2>/dev/null | gzip -9n > "$OUTPUT_ABS"
)
[ -s "$OUTPUT_ABS" ] || { echo "error: initramfs output is missing or empty: $OUTPUT_ABS" >&2; exit 4; }
echo "initramfs: $OUTPUT_ABS ($(stat -c%s "$OUTPUT_ABS") bytes)"
