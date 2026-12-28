#!/usr/bin/env python3
import gzip,hashlib,json,pathlib,sys
def parse(data):
    if data[:2]==b'\x1f\x8b': data=gzip.decompress(data)
    out={}; i=0
    while i+110<=len(data):
        h=data[i:i+110]
        if h[:6]!=b'070701': break
        namesize=int(h[94:102],16); filesize=int(h[54:62],16)
        name=data[i+110:i+110+namesize-1].decode()
        start=i+110+namesize; start=(start+3)&~3
        
        if ".." in name.split("/"): raise ValueError("dotdot")
        name="/".join(x for x in name.split("/") if x not in ("","."));
        if name in out: raise ValueError("duplicate "+name)
        out[name]=data[start:start+filesize]
        i=start+filesize; i=(i+3)&~3
        if name=="TRAILER!!!": return out
    raise ValueError("no trailer")
def main():
    stock,hybrid,manifest,initsh=[pathlib.Path(x) for x in sys.argv[1:5]]
    s=parse(stock.read_bytes()); h=parse(hybrid.read_bytes()); m=json.loads(manifest.read_text())
    def norm(d): return {k.lstrip('/'):v for k,v in d.items()}
    s,h=norm(s),norm(h)
    ok=all(k in s for k in ["init","system/bin/init","system/bin/sh"]) and h.get("system/bin/init")==s.get("system/bin/init") and h.get("system/bin/sh")==s.get("system/bin/sh")
    ok=ok and h.get("init.android")==s.get("init") and h.get("init")==initsh.read_bytes()
    ok=ok and all(k in h for k in ["evergo-tools/bin/busybox","evergo-tools/bin/mount","evergo-tools/bin/switch_root","evergo-tools/bin/blkid","usr/sbin/e2fsck","usr/sbin/resize2fs"])
    data=hybrid.read_bytes()
    ok=ok and m.get("output_size")==len(data) and m.get("output_sha256")==hashlib.sha256(data).hexdigest()
    print("OK hybrid verified" if ok else "FAIL hybrid mismatch")
    return 0 if ok else 1
if __name__=="__main__": raise SystemExit(main())
