import hashlib,pathlib,subprocess,sys,tempfile,json,gzip
passed=failed=0
def check(name,cond):
    global passed,failed
    print(("PASS " if cond else "FAIL ")+name); passed+=bool(cond); failed+=not cond
with tempfile.TemporaryDirectory() as d:
    d=pathlib.Path(d)/"dir with space"; d.mkdir()
    art=d/"rootfs.tar"; art.write_bytes(b"hello")
    sha=hashlib.sha256(b"hello").hexdigest()
    good=f"os_version=22.04\ncodename=jammy\nsystemd_version=249.11\ngnome_shell_version=42.9\nubuntu_base_sha256={'a'*64}\nboot_avb_signed=false\nboot_requires_unlocked_device=true\nartifact=rootfs.tar sha256={sha} size=5\n"
    (d/"manifest.txt").write_text(good)
    r=subprocess.run([sys.executable,"scripts/verify-ubuntu2204-manifest-muse.py",str(d)],capture_output=True,text=True)
    check("manifest-ok",r.returncode==0)
    (d/"manifest.txt").write_text(good.replace("22.04","26.04"))
    check("manifest-old-reject",subprocess.run([sys.executable,"scripts/verify-ubuntu2204-manifest-muse.py",str(d)]).returncode!=0)
    (d/"manifest.txt").write_text(good.replace(sha,"b"*64))
    check("manifest-hash-reject",subprocess.run([sys.executable,"scripts/verify-ubuntu2204-manifest-muse.py",str(d)]).returncode!=0)
def cpio(entries):
    out=b""
    for name,data in entries+[("TRAILER!!!",b"")]:
        nb=name.encode()+b"\0"; hdr=b"070701"+b"".join(f"{v:08x}".encode() for v in [1,0o100755,0,0,1,0,len(data),0,0,0,0,len(nb),0])
        out+=hdr+nb; out+=b"\0"*((4-len(out)%4)%4); out+=data; out+=b"\0"*((4-len(out)%4)%4)
    return gzip.compress(out)
with tempfile.TemporaryDirectory() as d:
    d=pathlib.Path(d); initsh=d/"hybrid-init.sh"; initsh.write_bytes(b"#!/bin/sh\n")
    stock=cpio([("init",b"OEMINIT"),("system/bin/init",b"INIT"),("system/bin/sh",b"SH")])
    hybrid=cpio([("init",b"#!/bin/sh\n"),("init.android",b"OEMINIT"),("system/bin/init",b"INIT"),("system/bin/sh",b"SH"),
      ("evergo-tools/bin/busybox",b"B"),("evergo-tools/bin/mount",b"M"),("evergo-tools/bin/switch_root",b"S"),("evergo-tools/bin/blkid",b"K"),
      ("usr/sbin/e2fsck",b"E"),("usr/sbin/resize2fs",b"R")])
    (d/"stock.gz").write_bytes(stock); (d/"hybrid.gz").write_bytes(hybrid)
    (d/"m.json").write_text(json.dumps({"output_size":len(hybrid),"output_sha256":hashlib.sha256(hybrid).hexdigest()}))
    r=subprocess.run([sys.executable,"scripts/verify-hybrid-ramdisk-muse.py",str(d/"stock.gz"),str(d/"hybrid.gz"),str(d/"m.json"),str(initsh)],capture_output=True,text=True)
    check("hybrid-ok",r.returncode==0)
    (d/"m.json").write_text(json.dumps({"output_size":1,"output_sha256":"b"*64}))
    check("hybrid-hash-reject",subprocess.run([sys.executable,"scripts/verify-hybrid-ramdisk-muse.py",str(d/"stock.gz"),str(d/"hybrid.gz"),str(d/"m.json"),str(initsh)]).returncode!=0)

# extra negative cases via manifest variants
import tempfile as _tf
for label,mut in [("notartifact",lambda g:g+"notartifact=x\n"),("trailing",lambda g:g.replace("size=5","size=5 junk")),("unknown",lambda g:g+"unknown_field=1\n"),("dup-artifact",lambda g:g+g.splitlines()[-1]+"\n")]:
    with _tf.TemporaryDirectory() as dd:
        dd=pathlib.Path(dd); (dd/"rootfs.tar").write_bytes(b"hello")
        sha2=hashlib.sha256(b"hello").hexdigest()
        good2=f"os_version=22.04\ncodename=jammy\nsystemd_version=249.11\ngnome_shell_version=42.9\nubuntu_base_sha256={'a'*64}\nboot_avb_signed=false\nboot_requires_unlocked_device=true\nartifact=rootfs.tar sha256={sha2} size=5\n"
        (dd/"manifest.txt").write_text(mut(good2))
        check(label+"-reject",subprocess.run([sys.executable,"scripts/verify-ubuntu2204-manifest-muse.py",str(dd)],capture_output=True).returncode!=0)

for label,mut in [("systemd-bad",lambda g:g.replace("249.11","259.1")),("gnome-bad",lambda g:g.replace("42.9","50.1")),("missing-field",lambda g:g.replace("codename=jammy\n","")),("bad-sha",lambda g:g.replace("a"*64,"xyz")),("bad-flag",lambda g:g.replace("boot_avb_signed=false","boot_avb_signed=true")),("empty-artifact",lambda g:"\n".join(g.splitlines()[:-1])+"\n"),("path-escape",lambda g:g.replace("artifact=rootfs.tar","artifact=../rootfs.tar"))]:
    with _tf.TemporaryDirectory() as dd:
        dd=pathlib.Path(dd); (dd/"rootfs.tar").write_bytes(b"hello")
        sha2=hashlib.sha256(b"hello").hexdigest()
        good2=f"os_version=22.04\ncodename=jammy\nsystemd_version=249.11\ngnome_shell_version=42.9\nubuntu_base_sha256={'a'*64}\nboot_avb_signed=false\nboot_requires_unlocked_device=true\nartifact=rootfs.tar sha256={sha2} size=5\n"
        (dd/"manifest.txt").write_text(mut(good2))
        check(label+"-reject",subprocess.run([sys.executable,"scripts/verify-ubuntu2204-manifest-muse.py",str(dd)],capture_output=True).returncode!=0)

# CPIO negative cases
for label,entries in [("no-trailer",None),("missing-busybox","evergo-tools/bin/busybox"),("missing-e2fsck","usr/sbin/e2fsck")]:
    with _tf.TemporaryDirectory() as dd:
        dd=pathlib.Path(dd); initsh=dd/"hybrid-init.sh"; initsh.write_bytes(b"#!/bin/sh\n")
        stock=cpio([("init",b"OEMINIT"),("system/bin/init",b"INIT"),("system/bin/sh",b"SH")])
        ents=[("init",b"#!/bin/sh\n"),("init.android",b"OEMINIT"),("system/bin/init",b"INIT"),("system/bin/sh",b"SH"),
          ("evergo-tools/bin/busybox",b"B"),("evergo-tools/bin/mount",b"M"),("evergo-tools/bin/switch_root",b"S"),("evergo-tools/bin/blkid",b"K"),
          ("usr/sbin/e2fsck",b"E"),("usr/sbin/resize2fs",b"R")]
        if entries: ents=[e for e in ents if e[0]!=entries]
        hybrid=cpio(ents)
        if label=="no-trailer": hybrid=hybrid[:-50]
        (dd/"stock.gz").write_bytes(stock); (dd/"hybrid.gz").write_bytes(hybrid)
        (dd/"m.json").write_text(json.dumps({"output_size":len(hybrid),"output_sha256":hashlib.sha256(hybrid).hexdigest()}))
        check(label+"-reject EXPECTED_REJECT",subprocess.run([sys.executable,"scripts/verify-hybrid-ramdisk-muse.py",str(dd/"stock.gz"),str(dd/"hybrid.gz"),str(dd/"m.json"),str(initsh)],capture_output=True).returncode!=0)

for label,drop in [("missing-mount","evergo-tools/bin/mount"),("missing-switch_root","evergo-tools/bin/switch_root"),("missing-blkid","evergo-tools/bin/blkid"),("missing-resize2fs","usr/sbin/resize2fs")]:
    with _tf.TemporaryDirectory() as dd:
        dd=pathlib.Path(dd); initsh=dd/"hybrid-init.sh"; initsh.write_bytes(b"#!/bin/sh\n")
        stock=cpio([("init",b"OEMINIT"),("system/bin/init",b"INIT"),("system/bin/sh",b"SH")])
        ents=[e for e in [("init",b"#!/bin/sh\n"),("init.android",b"OEMINIT"),("system/bin/init",b"INIT"),("system/bin/sh",b"SH"),("evergo-tools/bin/busybox",b"B"),("evergo-tools/bin/mount",b"M"),("evergo-tools/bin/switch_root",b"S"),("evergo-tools/bin/blkid",b"K"),("usr/sbin/e2fsck",b"E"),("usr/sbin/resize2fs",b"R")] if e[0]!=drop]
        hybrid=cpio(ents)
        (dd/"stock.gz").write_bytes(stock); (dd/"hybrid.gz").write_bytes(hybrid)
        (dd/"m.json").write_text(json.dumps({"output_size":len(hybrid),"output_sha256":hashlib.sha256(hybrid).hexdigest()}))
        check(label+"-reject EXPECTED_REJECT",subprocess.run([sys.executable,"scripts/verify-hybrid-ramdisk-muse.py",str(dd/"stock.gz"),str(dd/"hybrid.gz"),str(dd/"m.json"),str(initsh)],capture_output=True).returncode!=0)
print(f"TOTAL {passed+failed} PASS {passed} FAIL {failed}")
sys.exit(1 if failed else 0)
