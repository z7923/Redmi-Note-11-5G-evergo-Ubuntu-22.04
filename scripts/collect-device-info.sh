#!/usr/bin/env bash
# Read-only evergo / HyperOS inventory over adb.
# Collects versions, slot, panel hints, partition NAMES, HAL and firmware
# file NAMES. Never reads partition contents, never flashes, never erases.
# Serial numbers are redacted; IMEI/MAC are never requested.
set -euo pipefail
OUT="${1:-evergo-collect-$(date +%Y%m%d-%H%M%S)}"
mkdir -p "$OUT"
command -v adb >/dev/null || { echo "adb not found" >&2; exit 1; }
adb get-state >/dev/null || { echo "no adb device; enable USB debugging first" >&2; exit 1; }

run() { echo "== $1"; adb shell "$2" > "$OUT/$1.txt" 2>&1 || echo "(unavailable)" >> "$OUT/$1.txt"; }

run getprop        'getprop | grep -v -iE "serial|imei|mac|meid"'
run versions       'getprop ro.product.device; getprop ro.build.fingerprint; getprop ro.build.version.release; getprop ro.build.version.sdk; getprop ro.build.version.security_patch; getprop ro.boot.slot_suffix; getprop ro.boot.verifiedbootstate'
run kernel         'uname -a; cat /proc/version'
run cmdline        'cat /proc/cmdline'
run partitions     'ls -l /dev/block/by-name/ 2>/dev/null; cat /proc/partitions'
run vendor-init    'ls /vendor/etc/init/ 2>/dev/null; ls /vendor/etc/vintf/manifest/ 2>/dev/null'
run hal-manifest   'cat /vendor/etc/vintf/manifest.xml 2>/dev/null | head -200'
run modules        'ls /vendor/lib/modules/ 2>/dev/null; lsmod 2>/dev/null | head -50'
run firmware-names 'ls -l /vendor/firmware/ 2>/dev/null'
run panel-hints    'cat /proc/cmdline | tr " " "\n" | grep -iE "lcm|panel|k16a" ; dmesg 2>/dev/null | grep -iE "k16a|panel|lcm" | head -20'

# Belt and braces: scrub anything that still looks like a serial.
grep -rl -iE 'ro.serialno|ro.boot.serialno' "$OUT" | while read -r f; do
  sed -i -E 's/(serialno[^:]*:).*/\1 [redacted]/I' "$f"
done

cat > "$OUT/README.txt" <<'EOF'
Panel: k16a_36_02_0a_vdo = Tianma, k16a_42_02_0b_vdo = CSOT.
If neither appears, the panel stays UNKNOWN - do not guess.
Fill the results into the space device page; do not upload raw
partition images or calibration partitions anywhere.
EOF
echo "collected into $OUT/ (read-only; nothing was written to the phone)"