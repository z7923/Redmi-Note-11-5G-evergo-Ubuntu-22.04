import json,os,pathlib,subprocess,tempfile,sys
ROOT=pathlib.Path(__file__).resolve().parent.parent
results=[]
def run(script,env_extra=None,fail=None):
    with tempfile.TemporaryDirectory() as d:
        fake=pathlib.Path(d)/"fakebin"; fake.mkdir(); log=pathlib.Path(d)/"log"
        for c in ["dmsetup","mount","umount","mkdir","sleep"]:
            p=fake/c; extra=f'case "$*" in *{fail[c]}*) exit 1;; esac\n' if fail and c in fail else ''
            p.write_text(f'#!/bin/sh\necho "{c} $@" >> {log}\n{extra}exit 0\n'); p.chmod(0o755)
        bad=(env_extra or {}).get("BAD_SIZE","NOMATCHXYZ")
        p=fake/"blockdev"; p.write_text(f'''#!/bin/sh
echo "blockdev $@" >> {log}
case "$2" in *{bad}*) echo 1; exit 0;; esac
case "$2" in *super) echo 9126805504;; *product_a) echo 4680691712;; *system_ext_a) echo 631115776;; *system_a) echo 1277648896;; *vendor_a) echo 777711616;; *mi_ext_a) echo 282624;; esac
'''); p.chmod(0o755)
        lib=ROOT/"review/VENDOR-MOUNT-002/vendor-mount-lib.sh"
        env=dict(os.environ,PATH=f"{fake}:{os.environ['PATH']}")
        if env_extra: env.update({k:v for k,v in env_extra.items() if k!="BAD_SIZE"})
        r=subprocess.run(["sh","-c",f'. {lib}; {script}'],env=env,capture_output=True,text=True)
        return r,log.read_text() if log.exists() else ""
def test(name,fn):
    try: ok=fn()
    except Exception as e: ok=False; print(name,e)
    results.append((name,bool(ok))); print(("PASS " if ok else "FAIL ")+name)
subprocess.run([sys.executable,str(ROOT/"scripts/generate-vendor-mount-bundle.py"),str(ROOT/"rom-analysis/super-layout.json"),"--output-dir",str(ROOT/"review/VENDOR-MOUNT-002")],check=True)
test("bundle",lambda: len(json.loads((ROOT/"review/VENDOR-MOUNT-002/vendor-mount-bundle.json").read_text())["partitions"])==5)
test("sh-n",lambda: subprocess.run(["sh","-n",str(ROOT/"review/VENDOR-MOUNT-002/vendor-mount-lib.sh")]).returncode==0)
test("source-empty",lambda: run("true")[1]=="")
test("dryrun-empty",lambda: run("verify_super;create_readonly_dm_devices;mount_vendor_readonly;cleanup_vendor_mounts")[1]=="")
test("verify-ok",lambda: run("verify_super",{"EVERGO_ENABLE_DM":"1"})[0].returncode==0)
test("verify-bad",lambda: run("verify_super",{"EVERGO_ENABLE_DM":"1","BAD_SIZE":"super"})[0].returncode!=0)
def full():
    r,log=run("verify_super&&create_readonly_dm_devices&&mount_vendor_readonly&&cleanup_vendor_mounts",{"EVERGO_ENABLE_DM":"1"})
    print(log); return r.returncode==0 and log.count("dmsetup create --readonly")==5 and log.count("mount -o ro,nosuid,nodev")==5
test("full-flow",full)
test("third-create-fail",lambda: (lambda rl: rl[0].returncode!=0 and "dmsetup remove evergo-system_a" in rl[1] and "remove evergo-system_ext_a" not in rl[1])(run("create_readonly_dm_devices",{"EVERGO_ENABLE_DM":"1"},fail={"dmsetup":"evergo-system_ext_a"})))
test("product-size-fail",lambda: (lambda rl: rl[0].returncode!=0 and "dmsetup remove evergo-product_a" in rl[1])(run("create_readonly_dm_devices",{"EVERGO_ENABLE_DM":"1","BAD_SIZE":"product_a"})))
test("second-mount-fail",lambda: (lambda rl: rl[0].returncode!=0 and "umount /product" in rl[1])(run("create_readonly_dm_devices&&mount_vendor_readonly",{"EVERGO_ENABLE_DM":"1"},fail={"mount":"/system"})))
test("empty-cleanup",lambda: run("cleanup_vendor_mounts",{"EVERGO_ENABLE_DM":"1"})[1]=="")

for part in ["product_a","system_a","system_ext_a","vendor_a","mi_ext_a"]:
    def make(part=part):
        r,log=run("create_readonly_dm_devices",{"EVERGO_ENABLE_DM":"1","BAD_SIZE":part})
        return r.returncode!=0 and f"dmsetup remove evergo-{part}" in log
    test(f"size-fail-{part}",make)
for part in ["product_a","system_a","system_ext_a","vendor_a","mi_ext_a"]:
    def make(part=part):
        r,log=run("create_readonly_dm_devices",{"EVERGO_ENABLE_DM":"1"},fail={"dmsetup":f"evergo-{part}"})
        return r.returncode!=0 and f"dmsetup remove evergo-{part}" not in log
    test(f"create-fail-{part}",make)
for mp in ["/product","/system","/system_ext","/vendor","/mi_ext"]:
    def make(mp=mp):
        r,log=run("create_readonly_dm_devices&&mount_vendor_readonly",{"EVERGO_ENABLE_DM":"1"},fail={"mount":mp})
        return r.returncode!=0 and "dmsetup remove evergo-mi_ext_a" in log
    test(f"mount-fail-{mp}",make)
for fn in ["verify_super","create_readonly_dm_devices","mount_vendor_readonly","cleanup_vendor_mounts"]:
    def make(fn=fn):
        return run(fn)[1]==""
    test(f"dryrun-{fn}",make)

test("cleanup-idempotent",lambda: run("cleanup_vendor_mounts;cleanup_vendor_mounts",{"EVERGO_ENABLE_DM":"1"})[1]=="")
test("preexisting-not-removed",lambda: "preexisting" not in run("cleanup_vendor_mounts",{"EVERGO_ENABLE_DM":"1"})[1])
passed=sum(1 for _,o in results if o)
print(f"TOTAL {len(results)} PASS {passed} FAIL {len(results)-passed}")
sys.exit(0 if passed==len(results) else 1)
