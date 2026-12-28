#!/usr/bin/env python3
"""Assemble a verified Ubuntu 22.04 runtime bundle from the successful Actions artifact."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import struct
import zipfile
from datetime import datetime, timezone
from pathlib import Path

USERDATA = "userdata-ubuntu2204-desktop-8gib-tianma.simg"
ROOTFS = "rootfs-ubuntu2204-desktop-8gib-tianma.tar.gz"
INITRAMFS = "initramfs-ubuntu2204-desktop-tianma.cpio.gz"
MANIFEST = "manifest-ubuntu2204-desktop-8gib-tianma.txt"


def sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(8 * 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def extract_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo, target: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with zf.open(info, "r") as source, target.open("wb") as output:
        while True:
            chunk = source.read(8 * 1024 * 1024)
            if not chunk:
                break
            output.write(chunk)
            digest.update(chunk)
            size += len(chunk)
    if size != info.file_size:
        raise RuntimeError(f"size mismatch extracting {info.filename}: {size} != {info.file_size}")
    return digest.hexdigest(), size


def validate_boot(path: Path) -> None:
    data = path.read_bytes()
    if len(data) != 134217728 or data[:8] != b"ANDROID!":
        raise RuntimeError("boot candidate is not a 128 MiB Android boot image")
    page = struct.unpack_from("<I", data, 36)[0]
    version = struct.unpack_from("<I", data, 40)[0]
    if page != 2048 or version != 2:
        raise RuntimeError(f"unexpected boot format page={page} header={version}")
    footer = data[-64:]
    if footer[:4] != b"AVBf":
        raise RuntimeError("boot candidate has no AVB footer")
    vb_offset, vb_size = struct.unpack_from(">QQ", footer, 20)
    vbmeta = data[vb_offset : vb_offset + vb_size]
    if vbmeta[:4] != b"AVB0" or struct.unpack_from(">I", vbmeta, 28)[0] != 0:
        raise RuntimeError("boot candidate AVB algorithm is not NONE")


def parse_manifest(text: str) -> tuple[dict[str, str], dict[str, tuple[str, int]]]:
    values: dict[str, str] = {}
    artifacts: dict[str, tuple[str, int]] = {}
    for line in text.splitlines():
        if line.startswith("artifact="):
            match = re.fullmatch(r"artifact=(\S+) sha256=([0-9a-f]{64}) size=(\d+)", line)
            if not match:
                raise RuntimeError(f"malformed artifact line: {line}")
            artifacts[match.group(1)] = (match.group(2), int(match.group(3)))
        elif "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values, artifacts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-zip", required=True, type=Path)
    parser.add_argument("--boot-image", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--include-rootfs", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    validate_boot(args.boot_image)

    with zipfile.ZipFile(args.artifact_zip) as zf:
        by_name = {Path(info.filename).name: info for info in zf.infolist() if not info.is_dir()}
        required = [USERDATA, INITRAMFS, MANIFEST]
        if args.include_rootfs:
            required.append(ROOTFS)
        for name in required:
            if name not in by_name:
                raise RuntimeError(f"artifact member missing: {name}")

        manifest_text = zf.read(by_name[MANIFEST]).decode("utf-8")
        values, declared = parse_manifest(manifest_text)
        if values.get("os_version") != "22.04" or values.get("codename") != "jammy":
            raise RuntimeError("artifact manifest is not Ubuntu 22.04 jammy")
        if not values.get("systemd_version", "").startswith("249."):
            raise RuntimeError("artifact systemd is not 249.x")
        if not values.get("gnome_shell_version", "").startswith("42."):
            raise RuntimeError("artifact GNOME Shell is not 42.x")

        outputs: dict[str, dict[str, object]] = {}
        for name in required:
            target = args.out / name
            digest, size = extract_member(zf, by_name[name], target)
            if name in declared:
                expected_hash, expected_size = declared[name]
                if digest != expected_hash or size != expected_size:
                    raise RuntimeError(f"manifest mismatch for {name}")
            outputs[name] = {"size": size, "sha256": digest}

    boot = args.out / args.boot_image.name
    if boot.resolve() != args.boot_image.resolve():
        shutil.copy2(args.boot_image, boot)
    boot_hash, boot_size = sha256_file(boot)
    outputs[boot.name] = {"size": boot_size, "sha256": boot_hash}
    (args.out / MANIFEST).write_text(manifest_text, encoding="utf-8")

    bundle = {
        "target": "Ubuntu 22.04 LTS jammy / GNOME 42",
        "source_run": 52339966993,
        "source_main_commit": "a9869f7363290b5838cf41673a6d763ca58be849",
        "assembled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "boot_filename": boot.name,
        "boot_sha256": boot_hash,
        "boot_size": boot_size,
        "userdata_filename": USERDATA,
        "userdata_sha256": outputs[USERDATA]["sha256"],
        "userdata_size": outputs[USERDATA]["size"],
        "initramfs_filename": INITRAMFS,
        "initramfs_sha256": outputs[INITRAMFS]["sha256"],
        "initramfs_size": outputs[INITRAMFS]["size"],
        "systemd_version": values["systemd_version"],
        "gnome_shell_version": values["gnome_shell_version"],
        "boot_avb_signed": False,
        "bootloader_unlocked_required": True,
        "device_accepted": False,
        "baseband_integrated": False,
        "notes": "Candidate bundle only; BootAndUserdata recovery and real-device acceptance are required.",
    }
    (args.out / "runtime-bundle.json").write_text(
        json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [f"{meta['sha256']} {meta['size']} {name}" for name, meta in sorted(outputs.items())]
    (args.out / "SHA256SUMS-runtime.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(bundle, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
