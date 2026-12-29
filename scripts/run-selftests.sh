#!/usr/bin/env bash
# Offline self-tests for the evergo project tooling, synthetic data only.
# No device, no partitions, no network. Exit non-zero on first failure.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
pass=0
ok() { pass=$((pass+1)); echo "ok $pass - $1"; }

# 1. partition parser: slots, sizes, sensitive flag
cat > "$tmp/parts.txt" <<'EOF'
[proc-partitions]
major minor  #blocks  name
 259        0   125829120 sda
 259       12     1048576 sda12
 259       20    83886080 sda20
[by-name]
lrwxrwxrwx 1 root root 21 2026-01-01 00:00 boot_a -> /dev/block/sda12
lrwxrwxrwx 1 root root 21 2026-01-01 00:00 userdata -> /dev/block/sda20
lrwxrwxrwx 1 root root 21 2026-01-01 00:00 nvram -> /dev/block/sda9
EOF
python3 "$here/parse-partitions.py" "$tmp/parts.txt" > "$tmp/parts.json"
python3 - "$tmp/parts.json" <<'PY'
import json, sys
rows = {r["name"]: r for r in json.load(open(sys.argv[1]))}
assert rows["boot_a"]["slot"] == "_a" and rows["boot_a"]["size_bytes"] == 1048576 * 1024
assert rows["nvram"]["sensitive"] is True and rows["userdata"]["sensitive"] is False
PY
ok "parse-partitions slots/sizes/sensitive"

# 2. backup check: good manifest passes, tamper fails, sensitive refused
mkdir "$tmp/backup"
printf 'boot-bytes' > "$tmp/backup/boot_a.img"
printf 'meta-bytes' > "$tmp/backup/super_empty.img"
(cd "$tmp/backup" && for f in *.img; do
  printf '%s  %s  %s\n' "$(sha256sum "$f" | cut -d' ' -f1)" "$(stat -c%s "$f")" "$f"
done) > "$tmp/manifest.txt"
python3 "$here/check-backup.py" "$tmp/backup" "$tmp/manifest.txt" >/dev/null
ok "check-backup accepts intact backup"
printf 'x' >> "$tmp/backup/boot_a.img"
if python3 "$here/check-backup.py" "$tmp/backup" "$tmp/manifest.txt" >/dev/null 2>&1; then
  echo "FAIL: tampered backup passed"; exit 1
fi
ok "check-backup rejects tampered file"
printf '%s  3  nvram.img\n' "$(printf abc | sha256sum | cut -d' ' -f1)" >> "$tmp/manifest.txt"
printf 'abc' > "$tmp/backup/nvram.img"
if python3 "$here/check-backup.py" "$tmp/backup" "$tmp/manifest.txt" >/dev/null 2>&1; then
  echo "FAIL: sensitive partition accepted"; exit 1
fi
ok "check-backup refuses sensitive partition"

# 3. firmware consistency: consistent passes, contradiction fails, unknown stays unknown
cat > "$tmp/props.txt" <<'EOF'
ro.product.device=evergo
ro.build.fingerprint=Redmi/evergo/evergo:13/TP1A.220624.014/V14:user/release-keys
ro.build.version.release=13
ro.boot.slot_suffix=_a
panel=k16a_42_02_0b_vdo,lcm
EOF
python3 "$here/check-firmware.py" "$tmp/props.txt" | grep -q "CSOT"
ok "check-firmware consistent props + CSOT panel"
sed 's/ro.product.device=evergo/ro.product.device=other/' "$tmp/props.txt" > "$tmp/bad.txt"
if python3 "$here/check-firmware.py" "$tmp/bad.txt" >/dev/null 2>&1; then
  echo "FAIL: wrong device passed"; exit 1
fi
ok "check-firmware rejects wrong device"
printf 'ro.product.device=evergo\n' > "$tmp/min.txt"
python3 "$here/check-firmware.py" "$tmp/min.txt" | grep -q "panel UNKNOWN"
ok "check-firmware reports UNKNOWN instead of guessing"

# 4. log filter: counts + redaction
cat > "$tmp/log.txt" <<'EOF'
boot ok
WARNING: slow io
ERROR: mount failed imei 123456789012345 mac aa:bb:cc:dd:ee:ff serial: XYZ123
done
EOF
out="$(python3 "$here/filter-log.py" "$tmp/log.txt")"
echo "$out" | grep -q "lines=4 errors=1 warnings=1"
echo "$out" | grep -q "IMEI-REDACTED" && echo "$out" | grep -q "MAC-REDACTED"
if echo "$out" | grep -q "123456789012345"; then echo "FAIL: IMEI leaked"; exit 1; fi
ok "filter-log counts and redacts identifiers"

# 5. artifact naming + sha256
mkdir "$tmp/art"
printf 'img' > "$tmp/art/rootfs-ubuntu2204-desktop-8gib-tianma.tar.gz"
printf 'simg' > "$tmp/art/userdata-ubuntu2204-desktop-8gib-tianma.simg"
printf 'init' > "$tmp/art/initramfs-ubuntu2204-desktop-tianma.cpio.gz"
printf 'boot' > "$tmp/art/boot-ubuntu2204-desktop-8gib-tianma-unsigned.img"
(cd "$tmp/art" && sha256sum rootfs-*.tar.gz userdata-*.simg initramfs-*.cpio.gz boot-*-unsigned.img > SHA256SUMS)
bash "$here/verify-artifacts.sh" "$tmp/art" >/dev/null
ok "verify-artifacts accepts rootfs/userdata/initramfs/unsigned-boot artifacts"
printf 'img' > "$tmp/art/evergo-boot.img"
if bash "$here/verify-artifacts.sh" "$tmp/art" >/dev/null 2>&1; then
  echo "FAIL: badly named artifact passed"; exit 1
fi
ok "verify-artifacts rejects unnamed-panel artifact"

# 6. boot v2 packer: exact AOSP ID inputs, including empty v2 sections
printf 'kernel-bytes' > "$tmp/kernel"
printf 'ramdisk-bytes' > "$tmp/ramdisk"
printf 'dtb-bytes' > "$tmp/dtb"
python3 "$here/mkbootimg_v2.py" \
  --kernel "$tmp/kernel" \
  --ramdisk "$tmp/ramdisk" \
  --dtb "$tmp/dtb" \
  --cmdline "test=1" \
  --output "$tmp/boot.img" >/dev/null
python3 - "$tmp/boot.img" "$tmp/kernel" "$tmp/ramdisk" "$tmp/dtb" <<'PY'
import hashlib, struct, sys
img, kernel_path, ramdisk_path, dtb_path = sys.argv[1:]
data = open(img, "rb").read()
magic, kernel_size, _, ramdisk_size, _, second_size, _, tags_addr, page, version, _ = \
    struct.unpack_from("<8s10I", data, 0)
assert magic == b"ANDROID!" and version == 2 and page == 2048
assert second_size == 0 and tags_addr == 0x47C80000
kernel = open(kernel_path, "rb").read()
ramdisk = open(ramdisk_path, "rb").read()
dtb = open(dtb_path, "rb").read()
assert kernel_size == len(kernel) and ramdisk_size == len(ramdisk)
assert struct.unpack_from("<I", data, 1644)[0] == 1660
assert struct.unpack_from("<I", data, 1648)[0] == len(dtb)
h = hashlib.sha1()
for section in (kernel, ramdisk, b"", b"", dtb):
    h.update(section)
    h.update(struct.pack("<I", len(section)))
assert data[576:608] == h.digest() + b"\0" * 12
PY
ok "mkbootimg_v2 uses exact AOSP v2 ID inputs"

# 7. vendor CRC alignment: patch vmlinux kcrctab and Module.symvers
python3 "$here/test-align-vendor-crc.py" >/dev/null
ok "align-vendor-crc patches vmlinux CRC table and Module.symvers"

echo "ALL SELFTESTS PASSED ($pass)"
