#!/usr/bin/env python3
"""Offline dm table generator. No device commands."""
import argparse,json,sys,os,tempfile
WANT=["product_a","system_a","system_ext_a","vendor_a","mi_ext_a"]
def exact_int(v): return type(v) is int
def generate(layout,super_dev="/dev/block/by-name/super"):
    if not isinstance(layout,dict): raise ValueError("layout must be dict")
    ss=layout.get("sector_size")
    if not exact_int(ss) or ss<=0: raise ValueError("bad sector_size")
    raw=layout.get("sparse_raw_size")
    if not exact_int(raw) or raw<=0: raise ValueError("bad sparse_raw_size")
    if raw%ss: raise ValueError("sparse_raw_size not divisible")
    total=raw//ss
    parts_list=layout.get("partitions")
    if not isinstance(parts_list,list): raise ValueError("partitions must be list")
    parts={}
    for p in parts_list:
        if not isinstance(p,dict): raise ValueError("partition must be dict")
        name=p.get("name")
        if not isinstance(name,str) or not name: raise ValueError("bad name")
        if name in parts: raise ValueError("duplicate partition")
        if not exact_int(p.get("size_bytes")) or p["size_bytes"]<0: raise ValueError("bad size_bytes")
        if not isinstance(p.get("extents"),list): raise ValueError("extents must be list")
        parts[name]=p
    out=[]
    for name in WANT:
        if name not in parts: raise ValueError(f"missing {name}")
        p=parts[name]; size=p["size_bytes"]
        if size==0 and p["extents"]: raise ValueError("empty partition with extents")
        if size>0 and not p["extents"]: raise ValueError("nonempty partition no extents")
        exts=[]; logical=0; lines=[]
        for e in p["extents"]:
            if not isinstance(e,dict): raise ValueError("extent dict")
            for f in ("target_type","sector_count","target_data_sector","target_source"):
                if f not in e: raise ValueError(f"missing {f}")
            tt,sc,phys,src=e["target_type"],e["sector_count"],e["target_data_sector"],e["target_source"]
            if not exact_int(tt) or tt not in (0,1): raise ValueError("bad target_type")
            if not exact_int(sc) or sc<=0: raise ValueError("bad sector_count")
            if not exact_int(src) or src!=0: raise ValueError("bad target_source")
            if not exact_int(phys) or phys<0: raise ValueError("bad target_data_sector")
            if tt==0:
                if phys+sc>total: raise ValueError("extent out of bounds")
                lines.append(f"{logical} {sc} linear {super_dev} {phys}")
                exts.append({"logical_sector":logical,"sector_count":sc,"size_bytes":sc*ss,"target_type":0,"type":"linear","physical_sector_start":phys,"physical_end_sector":phys+sc})
            else:
                lines.append(f"{logical} {sc} zero")
                exts.append({"logical_sector":logical,"sector_count":sc,"size_bytes":sc*ss,"target_type":1,"type":"zero","physical_sector_start":None,"physical_end_sector":None})
            logical+=sc
        if logical*ss!=size: raise ValueError("size mismatch")
        out.append({"name":name,"size_bytes":size,"sectors":logical,"empty":size==0,"create_device":size>0,"extents":exts,
                    "dmsetup":{"mode":"create" if size>0 else "skip","table":"\n".join(lines)}})
    return {"sector_size":ss,"sparse_raw_size":raw,"super_total_sectors":total,"super_device":super_dev,"partitions":out}
def main(argv=None):
    a=argparse.ArgumentParser(); a.add_argument("layout"); a.add_argument("--output"); a.add_argument("--force",action="store_true"); a.add_argument("--super-device",default="/dev/block/by-name/super")
    args=a.parse_args(argv)
    try:
        with open(args.layout,encoding="utf-8") as f: layout=json.load(f)
        text=json.dumps(generate(layout,args.super_device),ensure_ascii=False,indent=2)+"\n"
        if not args.output: sys.stdout.write(text); return 0
        if os.path.exists(args.output) and not args.force:
            print("refusing overwrite without --force",file=sys.stderr); return 2
        d=os.path.dirname(os.path.abspath(args.output))
        fd,tmp=tempfile.mkstemp(dir=d)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f: f.write(text); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,args.output)
        except BaseException:
            if os.path.exists(tmp): os.unlink(tmp)
            raise
        return 0
    except (ValueError,KeyError,TypeError,OSError) as e:
        print(f"error: {e}",file=sys.stderr); return 1
if __name__=="__main__": raise SystemExit(main())
