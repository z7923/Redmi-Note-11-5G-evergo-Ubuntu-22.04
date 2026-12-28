#!/system/bin/sh
# Root-only, read-only metadata collection. Sensitive partition contents are
# never read; only block-device metadata and firmware/partition hashes are used.

echo "=== IDENTITY ==="
id

echo "=== CMDLINE_REDACTED ==="
cat /proc/cmdline | sed -E \
  -e 's/(androidboot\.(serialno|uniqueno|cpuid)=)[^ ]+/\1REDACTED/g' \
  -e 's/(serialno|imei|meid)=[^ ]+/\1=REDACTED/ig'

echo "=== SAFE_PARTITION_HASHES ==="
for p in boot_a boot_b md1img_a md1img_b vendor_boot_a vendor_boot_b; do
  sha256sum "/dev/block/by-name/$p" 2>&1 | sed "s#  /dev/block/by-name/#  $p=#"
done

echo "=== SAFE_PARTITION_SIZES ==="
for p in boot_a boot_b md1img_a md1img_b vendor_boot_a vendor_boot_b nvdata nvram persist proinfo; do
  printf '%s=' "$p"
  blockdev --getsize64 "/dev/block/by-name/$p" 2>&1
done

echo "=== SENSITIVE_METADATA_ONLY ==="
ls -l \
  /dev/block/by-name/nvdata \
  /dev/block/by-name/nvram \
  /dev/block/by-name/persist \
  /dev/block/by-name/proinfo \
  /dev/block/by-name/protect1 \
  /dev/block/by-name/protect2 \
  /dev/block/by-name/seccfg \
  /dev/block/by-name/sec1 2>&1

echo "=== CCCI_NODES ==="
ls -l /dev/ccci* /dev/ttyC* 2>/dev/null | sed -n '1,160p'

echo "=== CCCI_SYSFS ==="
find /sys/kernel/ccci -maxdepth 3 -type f -print 2>/dev/null | sed -n '1,160p'

echo "=== CCCI_DMESG_FILTERED ==="
dmesg 2>/dev/null | grep -Ei 'ccci|md1|md2|md3|modem|nvram' | tail -n 500 \
  | sed -E -e 's/[0-9]{15}/IMEI_REDACTED/g' -e 's/[A-F0-9]{16,}/HEX_REDACTED/ig'

echo "=== DONE ==="
