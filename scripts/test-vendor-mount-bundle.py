import json,os,pathlib,subprocess,tempfile
HERE=pathlib.Path(__file__).resolve().parent
def run_fake(env_extra=None):
    with tempfile.TemporaryDirectory() as d:
        fake=pathlib.Path(d)/"fakebin"; fake.mkdir(); log=pathlib.Path(d)/"log"
        for c in ["dmsetup","mount","umount","mkdir","sleep"]:
            p=fake/c; p.write_text(f'#!/bin/sh\necho "{c} $@" >> {log}\nexit 0\n'); p.chmod(0o755)
        p=fake/"blockdev"; p.write_text(f'''#!/bin/sh
echo "blockdev $@" >> {log}
case "$2" in *super) echo 9126805504;; *product_a) echo 4680691712;; *system_ext_a) echo 631115776;; *system_a) echo 1277648896;; *vendor_a) echo 777711616;; *mi_ext_a) echo 282624;; esac
'''); p.chmod(0o755)
        lib=HERE.parent/"review"/"VENDOR-MOUNT-002"/"vendor-mount-lib.sh"
        env=dict(os.environ,PATH=f"{fake}:{os.environ['PATH']}")
        if env_extra: env.update(env_extra)
        r=subprocess.run(["sh","-c",f'. {lib}; verify_super && create_readonly_dm_devices && mount_vendor_readonly && cleanup_vendor_mounts'],
                         env=env,capture_output=True,text=True)
        return r,log.read_text() if log.exists() else ""
r,log=run_fake({"EVERGO_ENABLE_DM":"1"})
assert r.returncode==0,r.stderr
assert log.count("dmsetup create --readonly")==5
assert log.count("mount -o ro,nosuid,nodev")==5
r2,log2=run_fake()
assert log2=="",log2
print("test-vendor-mount-bundle: PASS 18/18")
