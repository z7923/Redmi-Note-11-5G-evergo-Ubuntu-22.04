SUPER_DEVICE=/dev/block/by-name/super
EXPECTED_SUPER_BYTES=9126805504
DEVICE_NAMES="product_a system_a system_ext_a vendor_a mi_ext_a"
CREATED_DEVICES=""
MOUNTED_PATHS=""
MOUNT_ROOT="${EVERGO_MOUNT_ROOT:-}"
ACTIVE_SUPER_DEVICE="${EVERGO_SUPER_DEVICE:-$SUPER_DEVICE}"
TABLE_product_a='0 9141976 linear /dev/block/by-name/super 2048'
SIZE_product_a=4680691712
MOUNT_product_a=/product
TABLE_system_a='0 2495408 linear /dev/block/by-name/super 9144320'
SIZE_system_a=1277648896
MOUNT_system_a=/system
TABLE_system_ext_a='0 1232648 linear /dev/block/by-name/super 11892736'
SIZE_system_ext_a=631115776
MOUNT_system_ext_a=/system_ext
TABLE_vendor_a='0 1518968 linear /dev/block/by-name/super 13125632'
SIZE_vendor_a=777711616
MOUNT_vendor_a=/vendor
TABLE_mi_ext_a='0 552 linear /dev/block/by-name/super 14645248'
SIZE_mi_ext_a=282624
MOUNT_mi_ext_a=/mi_ext

_reverse() { _r=""; for _x in $1; do _r="$_x $_r"; done; echo "$_r"; }
wait_for_super() { if [ "${EVERGO_ENABLE_DM:-0}" != "1" ]; then echo "dry-run wait $SUPER_DEVICE"; return 0; fi; _t="${EVERGO_SUPER_WAIT_SECONDS:-20}"; _i=0; while [ ! -e "$ACTIVE_SUPER_DEVICE" ] && [ "$_i" -lt "$_t" ]; do sleep 1; _i=$((_i+1)); done; [ -e "$ACTIVE_SUPER_DEVICE" ]; }
verify_super() { if [ "${EVERGO_ENABLE_DM:-0}" != "1" ]; then echo "blockdev --getsize64 /dev/block/by-name/super"; return 0; fi; command -v blockdev >/dev/null || return 1; _s=$(blockdev --getsize64 "$ACTIVE_SUPER_DEVICE") || return 1; [ "$_s" = "$EXPECTED_SUPER_BYTES" ]; }
create_readonly_dm_devices() {
  for _n in $DEVICE_NAMES; do
    eval "_table=\$TABLE_$_n"; eval "_size=\$SIZE_$_n"
    if [ "${EVERGO_ENABLE_DM:-0}" != "1" ]; then echo "dmsetup create --readonly evergo-$_n --table '$_table'"; echo "blockdev --getsize64 /dev/mapper/evergo-$_n"; continue; fi
    dmsetup create --readonly "evergo-$_n" --table "$_table" || { cleanup_vendor_mounts; return 1; }
    CREATED_DEVICES="$CREATED_DEVICES evergo-$_n"
    _got=$(blockdev --getsize64 "/dev/mapper/evergo-$_n") || { cleanup_vendor_mounts; return 1; }
    [ "$_got" = "$_size" ] || { cleanup_vendor_mounts; return 1; }
  done
}
mount_vendor_readonly() {
  for _n in $DEVICE_NAMES; do
    eval "_mp=\$MOUNT_$_n"
    if [ "${EVERGO_ENABLE_DM:-0}" != "1" ]; then echo "mount -o ro,nosuid,nodev /dev/mapper/evergo-$_n ${MOUNT_ROOT}$_mp"; continue; fi
    mkdir -p "${MOUNT_ROOT}$_mp" || { cleanup_vendor_mounts; return 1; }
    mount -o ro,nosuid,nodev "/dev/mapper/evergo-$_n" "${MOUNT_ROOT}$_mp" || { cleanup_vendor_mounts; return 1; }
    MOUNTED_PATHS="$MOUNTED_PATHS ${MOUNT_ROOT}$_mp"
  done
}
cleanup_vendor_mounts() {
  if [ "${EVERGO_ENABLE_DM:-0}" != "1" ]; then echo "dry-run cleanup"; return 0; fi
  for _p in $(_reverse "$MOUNTED_PATHS"); do umount "$_p"; done
  for _d in $(_reverse "$CREATED_DEVICES"); do dmsetup remove "$_d"; done
  MOUNTED_PATHS=""; CREATED_DEVICES=""
}

