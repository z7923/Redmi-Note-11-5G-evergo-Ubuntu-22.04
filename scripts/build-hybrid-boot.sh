#!/usr/bin/env bash
# Build an unlocked-device Ubuntu 22.04 hybrid boot candidate from the stock
# evergo OS1.0.1.0 boot image and a prepared Ubuntu 22.04 rootfs.
# Usage: build-hybrid-boot.sh <rootfs-dir> <stock-boot.img> <output-dir> <work-dir>
set -euo pipefail
ROOTFS="${1:?usage: build-hybrid-boot.sh <rootfs-dir> <stock-boot.img> <output-dir> <work-dir>}"
STOCK_BOOT="${2:?}"
OUTDIR="${3:?}"
WORK="${4:?}"
HERE="$(cd "$(dirname "$0")" && pwd)"
PROJECT="$(cd "$HERE/.." && pwd)"
PANEL_NAME="${PANEL_NAME:?PANEL_NAME must be tianma or csot}"
RAM_GIB="${RAM_GIB:-8}"
mkdir -p "$OUTDIR" "$WORK/boot-unpacked"
[ -f "$STOCK_BOOT" ] || { echo "error: stock boot image not found: $STOCK_BOOT" >&2; exit 2; }

python3 "$PROJECT/rom-analysis/unpack_boot_v2.py" "$STOCK_BOOT" "$WORK/boot-unpacked" >/dev/null
python3 - "$WORK/boot-unpacked/boot-manifest.json" <<'PY'
import json, sys
m = json.load(open(sys.argv[1], encoding="utf-8"))
assert m["header_version"] == 2 and m["page_size"] == 2048, m
assert m["cmdline"] == "bootopt=64S3,32N2,64N2 androidboot.selinux=permissive buildvariant=user", m
assert m["os_version_raw"] == "0x18000182", m
assert m["addresses"]["kernel"] == "0x40080000", m
assert m["addresses"]["ramdisk"] == "0x51100000", m
assert m["addresses"]["tags"] == "0x47c80000", m
assert int(m["addresses"]["dtb"], 16) == 0x47c80000, m
assert m["declared_sizes"]["second"] == 0 and m["declared_sizes"]["recovery_dtbo"] == 0, m
PY

RAMDISK="$OUTDIR/ramdisk-ubuntu2204-hybrid-${PANEL_NAME}.cpio.gz"
NOFOOTER="$OUTDIR/boot-ubuntu2204-desktop-${RAM_GIB}gib-${PANEL_NAME}-unsigned-nofooter.img"
BOOT_IMG="$OUTDIR/boot-ubuntu2204-desktop-${RAM_GIB}gib-${PANEL_NAME}-unsigned.img"

python3 "$HERE/build-hybrid-ramdisk.py" \
  --rootfs "$ROOTFS" \
  --stock-ramdisk "$WORK/boot-unpacked/ramdisk.bin" \
  --output "$RAMDISK" \
  --manifest "$OUTDIR/ramdisk-ubuntu2204-hybrid-${PANEL_NAME}.json"

python3 "$HERE/mkbootimg_v2.py" \
  --kernel "$WORK/boot-unpacked/kernel.bin" \
  --ramdisk "$RAMDISK" \
  --dtb "$WORK/boot-unpacked/dtb.bin" \
  --cmdline "bootopt=64S3,32N2,64N2 androidboot.selinux=permissive buildvariant=user" \
  --name "" --pagesize 2048 \
  --base 0x40000000 --kernel-offset 0x80000 --ramdisk-offset 0x11100000 \
  --tags-offset 0x07c80000 --dtb-offset 0x07c80000 \
  --os-version 0x18000182 --output "$NOFOOTER" >/dev/null

python3 "$HERE/apply-avb-unsigned.py" \
  --image "$NOFOOTER" \
  --template "$PROJECT/config/avb-unsigned-template.json" \
  --output "$BOOT_IMG" \
  --manifest "$OUTDIR/boot-ubuntu2204-hybrid-${PANEL_NAME}.json" >/dev/null

echo "hybrid_ramdisk=$RAMDISK"
echo "boot_nofooter=$NOFOOTER"
echo "boot_unsigned_avb=$BOOT_IMG"
