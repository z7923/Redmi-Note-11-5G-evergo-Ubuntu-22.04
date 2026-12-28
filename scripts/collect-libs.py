#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Copy an aarch64 binary and its shared-library closure into an initramfs."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

SEARCH_DIRS = ("lib", "usr/lib", "lib64", "usr/lib64")


def readelf(args: list[str], path: str) -> str:
    try:
        return subprocess.run(
            ["readelf", *args, path],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
    except FileNotFoundError as exc:
        raise SystemExit("readelf is required (binutils)") from exc


def needed(path: str) -> list[str]:
    result = []
    for line in readelf(["-d"], path).splitlines():
        if "(NEEDED)" in line and "[" in line:
            result.append(line.split("[", 1)[1].split("]", 1)[0].strip())
    return result


def interpreter(path: str) -> str | None:
    for line in readelf(["-l"], path).splitlines():
        if "Requesting program interpreter" in line:
            return line.split(":", 1)[1].strip().rstrip("]")
    return None


def find_in_rootfs(rootfs: str, name: str) -> str | None:
    basename = os.path.basename(name)
    for directory in SEARCH_DIRS:
        base = os.path.join(rootfs, directory)
        if not os.path.isdir(base):
            continue
        direct = os.path.join(directory, basename)
        if os.path.exists(os.path.join(rootfs, direct)):
            return direct
    for dirpath, _dirnames, filenames in os.walk(rootfs):
        if basename in filenames:
            return os.path.relpath(os.path.join(dirpath, basename), rootfs)
    return None


def copy_file(rootfs: str, rel: str, dest: str) -> None:
    source = os.path.join(rootfs, rel)
    target = os.path.join(dest, rel)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if not os.path.exists(target):
        shutil.copy2(os.path.realpath(source), target)
        os.chmod(target, 0o755 if os.access(source, os.X_OK) else 0o644)
        print(f"  copied {rel}")


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    rootfs, binary, dest = sys.argv[1], sys.argv[2], sys.argv[3]
    rel_binary = binary.lstrip("/")
    source = os.path.join(rootfs, rel_binary)
    if not os.path.isfile(source):
        raise SystemExit(f"not found in rootfs: {binary}")

    copy_file(rootfs, rel_binary, dest)
    queue: list[str] = []
    interp = interpreter(source)
    if interp:
        queue.append(interp)
    queue.extend(needed(source))

    seen: set[str] = set()
    missing: list[str] = []
    while queue:
        name = queue.pop(0)
        key = os.path.basename(name)
        if key in seen:
            continue
        seen.add(key)
        rel = find_in_rootfs(rootfs, name)
        if rel is None:
            missing.append(name)
            continue
        real = os.path.realpath(os.path.join(rootfs, rel))
        if not os.path.isfile(real):
            missing.append(name)
            continue
        copy_file(rootfs, rel, dest)
        for dependency in needed(real):
            if os.path.basename(dependency) not in seen:
                queue.append(dependency)

    if missing:
        raise SystemExit("missing dependencies: " + ", ".join(missing))
    print(f"  {len(seen)} libraries/interpreter entries copied")


if __name__ == "__main__":
    main()
