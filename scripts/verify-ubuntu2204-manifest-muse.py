#!/usr/bin/env python3
import hashlib,pathlib,re,sys
def main():
    p=pathlib.Path(sys.argv[1]); base=p if p.is_dir() else p.parent
    mf=p/"manifest.txt" if p.is_dir() else p
    text=mf.read_text()
    kv=dict(re.findall(r'^(\w+)=(.+)$',text,re.M))
    checks=[kv.get("os_version")=="22.04",kv.get("codename")=="jammy",
      bool(re.match(r'249\.\d',kv.get("systemd_version",""))),bool(re.match(r'42\.\d',kv.get("gnome_shell_version",""))),
      bool(re.fullmatch(r'[0-9a-f]{64}',kv.get("ubuntu_base_sha256",""))),
      kv.get("boot_avb_signed")=="false",kv.get("boot_requires_unlocked_device")=="true"]
    if not all(checks): print("FAIL fields",kv); return 1
    arts=re.findall(r'artifact=(\S+) sha256=([0-9a-f]{64}) size=(\d+)',text)
    if not arts: print("FAIL no artifacts"); return 1
    if any("artifact=" in l and not l.startswith("artifact=") for l in text.splitlines()) or text.count("artifact=")!=len(arts): print("FAIL malformed artifact"); return 1
    keys=[k for k in re.findall(r'^(\w+)=',text,re.M) if k!="artifact"]
    _x=[k for k in re.findall(r'^(\w+)=',text,re.M)]
    if len(keys)!=len(set(keys)): print("FAIL duplicate keys"); return 1
    allowed={"os_version","codename","systemd_version","gnome_shell_version","ubuntu_base_sha256","boot_avb_signed","boot_requires_unlocked_device"}
    for line in text.splitlines():
        if line.startswith("artifact="):
            if not re.fullmatch(r'artifact=\S+ sha256=[0-9a-f]{64} size=\d+',line): print("FAIL artifact line",line); return 1
        elif "=" in line:
            if line.split("=",1)[0] not in allowed: print("FAIL unknown field",line); return 1
    _paths=[a[0] for a in arts]
    if len(_paths)!=len(set(_paths)): print("FAIL duplicate artifact"); return 1
    for name,sha,size in arts:
        f=(base/name).resolve()
        if base.resolve() not in f.parents: print("FAIL path escape",name); return 1
        if not f.exists() or f.stat().st_size!=int(size) or hashlib.sha256(f.read_bytes()).hexdigest()!=sha:
            print("FAIL artifact",name); return 1
    print("OK manifest verified"); return 0
if __name__=="__main__": raise SystemExit(main())
