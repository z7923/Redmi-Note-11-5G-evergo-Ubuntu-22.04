#!/usr/bin/env python3
"""Capture evergo pstore RAMOOPS through the explicit Magisk Shell grant."""

from __future__ import annotations

import argparse
import hashlib
import pathlib
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone


DEFAULT_ADB = shutil.which("adb") or "adb"
TEMP_FILES = {
    "console-ramoops": "/data/local/tmp/evergo-console-ramoops",
    "pmsg-ramoops-0": "/data/local/tmp/evergo-pmsg-ramoops",
}


def run(command: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, capture_output=True, check=check)


def wait_for_adb(adb: str, timeout: int) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = run([adb, "get-state"], check=False)
        if state.returncode == 0 and state.stdout.strip() == "device":
            boot = run([adb, "shell", "getprop", "sys.boot_completed"], check=False)
            if boot.returncode == 0 and boot.stdout.strip() == "1":
                return
        time.sleep(2)
    raise RuntimeError(f"ADB did not become ready within {timeout}s")


def shell(adb: str, command: str) -> subprocess.CompletedProcess[str]:
    return run([adb, "shell", command])


def root_id(adb: str) -> str:
    result = shell(adb, '/debug_ramdisk/su -c "id"')
    output = result.stdout.strip()
    if not output.startswith("uid=0(root)"):
        raise RuntimeError(f"Magisk Shell root grant is missing: {output!r}")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default=str(DEFAULT_ADB))
    parser.add_argument("--out", type=pathlib.Path)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()

    adb = args.adb
    if not pathlib.Path(adb).exists() and shutil.which(adb) is None:
        raise RuntimeError(f"adb executable not found: {adb}")
    wait_for_adb(adb, args.timeout)
    identity = root_id(adb)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = args.out or (pathlib.Path(__file__).resolve().parents[1] / "private" / f"pstore-{stamp}")
    out.mkdir(parents=True, exist_ok=True)

    copied: list[str] = []
    try:
        for name, remote in TEMP_FILES.items():
            shell(
                adb,
                f'/debug_ramdisk/su -c "cat /sys/fs/pstore/{name} > {remote}"',
            )
            copied.append(remote)
        shell(adb, '/debug_ramdisk/su -c "chown shell:shell ' + " ".join(copied) + '"')
        shell(adb, '/debug_ramdisk/su -c "chmod 600 ' + " ".join(copied) + '"')
        for name, remote in TEMP_FILES.items():
            destination = out / name
            run([adb, "pull", remote, str(destination)])
    finally:
        if copied:
            shell(adb, '/debug_ramdisk/su -c "rm -f ' + " ".join(copied) + '"')

    report = [f"root={identity}", f"captured_at={stamp}"]
    for name in TEMP_FILES:
        path = out / name
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        report.append(f"{name}: size={len(data)} sha256={digest}")
    report_path = out / "SHA256SUMS.txt"
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))
    print(f"saved={out}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
