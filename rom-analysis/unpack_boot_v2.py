#!/usr/bin/env python3
"""Extract an Android boot image header v0-v2 without external tools."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path


def align(value: int, page_size: int) -> int:
    return (value + page_size - 1) // page_size * page_size


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("boot_img", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()

    raw = args.boot_img.read_bytes()
    if len(raw) < 2048 or raw[:8] != b"ANDROID!":
        raise SystemExit("not an Android boot image")

    fields = struct.unpack_from("<8s10I", raw, 0)
    (
        magic,
        kernel_size,
        kernel_addr,
        ramdisk_size,
        ramdisk_addr,
        second_size,
        second_addr,
        tags_addr,
        page_size,
        header_version,
        os_version,
    ) = fields
    if header_version > 2:
        raise SystemExit(f"unsupported header version: {header_version}")

    name = raw[48:64].split(b"\0", 1)[0].decode("ascii", "replace")
    cmdline = raw[64:576].split(b"\0", 1)[0].decode("utf-8", "replace")
    recovery_dtbo_size = recovery_dtbo_offset = header_size = dtb_size = dtb_addr = 0
    if header_version >= 1:
        recovery_dtbo_size, recovery_dtbo_offset = struct.unpack_from("<IQ", raw, 1632)
    if header_version >= 2:
        header_size, dtb_size, dtb_addr = struct.unpack_from("<IIQ", raw, 1644)

    sections: dict[str, bytes] = {}
    cursor = page_size
    sections["kernel"] = raw[cursor : cursor + kernel_size]
    cursor += align(kernel_size, page_size)
    sections["ramdisk"] = raw[cursor : cursor + ramdisk_size]
    cursor += align(ramdisk_size, page_size)
    if second_size:
        sections["second"] = raw[cursor : cursor + second_size]
        cursor += align(second_size, page_size)
    if recovery_dtbo_size and recovery_dtbo_offset:
        sections["recovery_dtbo"] = raw[
            recovery_dtbo_offset : recovery_dtbo_offset + recovery_dtbo_size
        ]
    if dtb_size:
        sections["dtb"] = raw[cursor : cursor + dtb_size]

    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, object] = {
        "source": str(args.boot_img.resolve()),
        "magic": magic.decode("ascii"),
        "header_version": header_version,
        "header_size": header_size,
        "page_size": page_size,
        "os_version_raw": f"0x{os_version:08x}",
        "name": name,
        "cmdline": cmdline,
        "addresses": {
            "kernel": f"0x{kernel_addr:08x}",
            "ramdisk": f"0x{ramdisk_addr:08x}",
            "second": f"0x{second_addr:08x}",
            "tags": f"0x{tags_addr:08x}",
            "dtb": f"0x{dtb_addr:016x}",
        },
        "declared_sizes": {
            "kernel": kernel_size,
            "ramdisk": ramdisk_size,
            "second": second_size,
            "recovery_dtbo": recovery_dtbo_size,
            "dtb": dtb_size,
        },
        "sections": {},
    }
    for section, data in sections.items():
        target = args.output_dir / f"{section}.bin"
        target.write_bytes(data)
        manifest["sections"][section] = {
            "path": str(target.resolve()),
            "size": len(data),
            "sha256": sha256(data),
            "magic_hex": data[:16].hex(),
        }

    manifest_path = args.output_dir / "boot-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
