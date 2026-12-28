#!/usr/bin/env bash
# Verify build artifacts in a directory against SHA256SUMS and naming rules.
# Read-only. Usage: verify-artifacts.sh <dir>
set -euo pipefail
dir="${1:?usage: verify-artifacts.sh <dir>}"
cd "$dir"
fail=0
shopt -s nullglob
for f in rootfs-*.tar.gz userdata-*.simg initramfs-*.cpio.gz ramdisk-*.cpio.gz boot-*.img evergo-*.img; do
  if [[ ! "$f" =~ ^(rootfs-ubuntu2204-desktop-8gib-(tianma|csot)\.tar\.gz|userdata-ubuntu2204-desktop-8gib-(tianma|csot)\.simg|initramfs-ubuntu2204-desktop-(tianma|csot)\.cpio\.gz|ramdisk-ubuntu2204-hybrid-(tianma|csot)\.cpio\.gz|boot-ubuntu2204-desktop-8gib-(tianma|csot)-unsigned(-nofooter)?\.img)$ ]]; then
    echo "BAD NAME: $f (must carry version/edition/RAM/panel)"; fail=1
  fi
  [ -s "$f" ] || { echo "EMPTY: $f"; fail=1; }
done
if [ -f SHA256SUMS ]; then
  sha256sum -c SHA256SUMS || fail=1
else
  echo "MISSING: SHA256SUMS"; fail=1
fi
[ "$fail" -eq 0 ] && echo "ARTIFACTS OK in $dir"
exit "$fail"
