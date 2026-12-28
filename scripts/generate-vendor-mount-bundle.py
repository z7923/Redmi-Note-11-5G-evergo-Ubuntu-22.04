#!/usr/bin/env python3
import argparse,importlib.util,json,pathlib
HERE=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("gsm",str(HERE/"generate-super-map.py"))
gsm=importlib.util.module_from_spec(spec); spec.loader.exec_module(gsm)
MOUNTS={"product_a":"/product","system_a":"/system","system_ext_a":"/system_ext","vendor_a":"/vendor","mi_ext_a":"/mi_ext"}
def bundle(layout):
    r=gsm.generate(layout)
    return {"schema":1,"sector_size":r["sector_size"],"sparse_raw_size":r["sparse_raw_size"],
      "super_total_sectors":r["super_total_sectors"],"super_device":r["super_device"],
      "expected_super_bytes":r["sparse_raw_size"],"dry_run_default":True,
      "partitions":[{"name":p["name"],"device":f"/dev/mapper/evergo-{p['name']}","mountpoint":MOUNTS[p["name"]],
        "size_bytes":p["size_bytes"],"sectors":p["sectors"],"create_device":p["create_device"],"readonly":True,
        "extents":p["extents"],"table":p["dmsetup"]["table"]} for p in r["partitions"]]}
def make_lib(b):
    lines=['SUPER_DEVICE=/dev/block/by-name/super','EXPECTED_SUPER_BYTES=9126805504',
    'DEVICE_NAMES="product_a system_a system_ext_a vendor_a mi_ext_a"','CREATED_DEVICES=""','MOUNTED_PATHS=""',
    'MOUNT_ROOT="${EVERGO_MOUNT_ROOT:-}"','ACTIVE_SUPER_DEVICE="${EVERGO_SUPER_DEVICE:-$SUPER_DEVICE}"']
    for p in b['partitions']:
        lines.append(f"TABLE_{p['name']}='{p['table']}'")
        lines.append(f"SIZE_{p['name']}={p['size_bytes']}")
        lines.append(f"MOUNT_{p['name']}={p['mountpoint']}")
    lines.append(r"""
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
""")
    return chr(10).join(lines)+chr(10)
def main():
    a=argparse.ArgumentParser(); a.add_argument("layout"); a.add_argument("--output-dir",required=True); args=a.parse_args()
    layout=json.loads(pathlib.Path(args.layout).read_text(encoding="utf-8"))
    out=pathlib.Path(args.output_dir); out.mkdir(parents=True,exist_ok=True)
    (out/"vendor-mount-bundle.json").write_text(json.dumps(bundle(layout),ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (out/"vendor-mount-lib.sh").write_text(make_lib(bundle(layout)),encoding="utf-8")
    return 0
if __name__=="__main__": raise SystemExit(main())
