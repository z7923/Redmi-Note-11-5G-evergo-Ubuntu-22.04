#!/usr/bin/env python3
FASTBOOT_ALLOW={"product","current-slot","unlocked","verified","partition-size","slot-count","has-slot"}
"""Read-only evergo device bridge (companion, runs on the user's computer).

The space runs in a browser/webview and cannot access USB directly, so
this companion polls the official platform-tools (adb/fastboot) locally,
collects READ-ONLY facts, redacts identifiers, and writes a snapshot JSON
that the user imports into the space's 设备采集 page (paste or file).
It never runs root/remount/install/reboot/unlock/flash/erase/format or
property writes. Serial numbers are hashed (sha256, first 8 hex) before
anything is printed or saved; IMEI/MAC are never collected.

Usage:
  python3 device-bridge.py                 # one snapshot -> stdout JSON
  python3 device-bridge.py --out snap.json
  python3 device-bridge.py --watch 5 --out snap.json   # hot-plug polling
Tools: uses adb/fastboot from PATH or $PLATFORM_TOOLS dir.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

# Read-only property prefixes worth collecting.
PROP_PREFIXES = ("ro.product.", "ro.build.", "ro.boot.", "ro.soc.",
                 "ro.hardware", "ro.mediatek.", "ro.miui.", "ro.vendor.",
                 "persist.sys.timezone")
SENSITIVE_KEYS = ("serial", "imei", "meid", "mac", "bluetooth", "wifi",
                  "android_id", "gsm.", "ril.")


def tool(name):
    base = os.environ.get("PLATFORM_TOOLS")
    if base:
        cand = os.path.join(base, name + (".exe" if os.name == "nt" else ""))
        if os.path.exists(cand):
            return cand
    return shutil.which(name)


def run(argv, timeout=15):
    try:
        r = subprocess.run(argv, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, str(e)


def hash_serial(serial):
    if not serial:
        return ""
    return "sha256:" + hashlib.sha256(serial.encode()).hexdigest()[:8]


def parse_adb_devices(text):
    devices = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            devices.append({"serial_hash": hash_serial(parts[0]),
                            "state": parts[1],
                            "detail": " ".join(parts[2:])})
    return devices


def parse_fastboot_devices(text):
    devices = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "fastboot":
            devices.append({"serial_hash": hash_serial(parts[0]),
                            "state": "fastboot", "detail": ""})
    return devices


def parse_getprop(text):
    props = {}
    for line in text.splitlines():
        m = re.match(r"\[(.+?)\]: \[(.*)\]\s*$", line.strip())
        if not m:
            continue
        key, value = m.group(1), m.group(2)
        if any(s in key.lower() for s in SENSITIVE_KEYS):
            continue
        if key.startswith(PROP_PREFIXES):
            props[key] = value
    return props


def parse_getvar(text):
    out = {}
    for line in text.splitlines():
        m = re.match(r"(?:\(bootloader\)\s*)?([\w\-]+):\s*(.*)$", line.strip())
        if m and m.group(1) not in ("finished",):
            key, value = m.group(1), m.group(2).strip()
            if key in FASTBOOT_ALLOW or key.startswith("partition-size:"):
                out[key] = value
    return out


def panel_clue(text):
    if "k16a_36_02_0a_vdo" in text:
        return "tianma"
    if "k16a_42_02_0b_vdo" in text:
        return "csot"
    return "unknown"


def snapshot():
    snap = {"schema": "evergo-device-snapshot/1",
            "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": "device-bridge.py", "mode": "none", "devices": [],
            "props": {}, "getvar": {}, "extra": {}, "errors": []}
    adb, fastboot = tool("adb"), tool("fastboot")
    snap["tools"] = {"adb": bool(adb), "fastboot": bool(fastboot)}
    if not adb and not fastboot:
        snap["errors"].append("未找到 adb/fastboot：安装官方 Platform Tools 或设置 PLATFORM_TOOLS")
        return snap
    devices = []
    if adb:
        rc, out = run([adb, "devices", "-l"])
        if rc == 0:
            devices += parse_adb_devices(out)
        else:
            snap["errors"].append(f"adb devices 失败 rc={rc}")
    if fastboot:
        rc, out = run([fastboot, "devices"])
        if rc == 0:
            devices += parse_fastboot_devices(out)
    snap["devices"] = devices
    if not devices:
        snap["mode"] = "none"
        return snap
    if len(devices) > 1:
        snap["mode"] = "multiple"
        return snap
    state = devices[0]["state"]
    snap["mode"] = {"device": "adb", "unauthorized": "unauthorized",
                    "offline": "offline", "recovery": "recovery",
                    "sideload": "sideload", "fastboot": "fastboot"}.get(state, state)
    if snap["mode"] == "adb" and adb:
        # Read-only collection only; each command is a plain query.
        _, out = run([adb, "shell", "getprop"])
        snap["props"] = parse_getprop(out)
        for key, cmd in {
            "kernel": [adb, "shell", "uname", "-a"],
            "cmdline_panel_clue": [adb, "shell", "cat", "/proc/cmdline"],
            "selinux": [adb, "shell", "getenforce"],
            "meminfo_head": [adb, "shell", "head", "-3", "/proc/meminfo"],
            "storage_df": [adb, "shell", "df", "-h", "/data"],
            "display": [adb, "shell", "wm", "size"],
            "density": [adb, "shell", "wm", "density"],
            "partitions_by_name": [adb, "shell", "ls", "/dev/block/by-name"],
            "slot_suffix": [adb, "shell", "getprop", "ro.boot.slot_suffix"],
            "verified_boot_state": [adb, "shell", "getprop", "ro.boot.verifiedbootstate"],
            "flash_locked": [adb, "shell", "getprop", "ro.boot.flash.locked"],
        }.items():
            rc, out = run(cmd)
            if rc == 0:
                value = out.strip()[:2000]
                if key == "cmdline_panel_clue":
                    snap["extra"]["panel"] = panel_clue(value)
                    value = "(cmdline 已脱敏，仅保留面板判定)"
                snap["extra"][key] = value
            else:
                snap["extra"][key] = f"(不可读 rc={rc})"
    if snap["mode"] == "fastboot" and fastboot:
        _, out = run([fastboot, "getvar", "all"])
        snap["getvar"] = parse_getvar(out)
    return snap


def main(argv):
    ap = argparse.ArgumentParser(description="evergo read-only device bridge")
    ap.add_argument("--out", default="")
    ap.add_argument("--watch", type=int, default=0, help="poll seconds (hot-plug)")
    args = ap.parse_args(argv)
    last = None
    while True:
        snap = snapshot()
        text = json.dumps(snap, ensure_ascii=False, indent=2)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
        signature = (snap["mode"], tuple(d["serial_hash"] for d in snap["devices"]))
        if signature != last:
            print(f"[{snap['captured_at']}] mode={snap['mode']} "
                  f"devices={len(snap['devices'])}", file=sys.stderr)
            last = signature
        if not args.watch:
            if not args.out:
                print(text)
            return 0
        time.sleep(max(2, args.watch))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
