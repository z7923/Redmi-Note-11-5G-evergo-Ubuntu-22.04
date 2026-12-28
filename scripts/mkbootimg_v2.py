#!/usr/bin/env python3
"""Pack an MTK-compatible Android boot image header v2.

The boot image ID follows the AOSP mkbootimg v2 algorithm: every section that
belongs to v2 is represented by its bytes followed by a little-endian uint32
size, including empty second/recovery_dtbo sections. Missing those empty size
fields still produces a bootable image on some loaders, but no longer matches
the OEM image format byte-for-byte.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

BOOT_MAGIC = b"ANDROID!"
HEADER_V2_SIZE = 1660


def align(value: int, page_size: int) -> int:
    return (value + page_size - 1) // page_size * page_size


def read_optional(path: Path | None) -> bytes:
    return path.read_bytes() if path is not None else b""


def update_sha(hasher, data: bytes) -> None:
    hasher.update(data)
    hasher.update(struct.pack("<I", len(data)))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kernel", required=True, type=Path)
    parser.add_argument("--ramdisk", required=True, type=Path)
    parser.add_argument("--dtb", required=True, type=Path)
    parser.add_argument("--second", type=Path)
    parser.add_argument("--recovery-dtbo", type=Path)
    parser.add_argument("--cmdline", default="")
    parser.add_argument("--name", default="")
    parser.add_argument("--pagesize", type=int, default=2048)
    parser.add_argument("--base", type=lambda value: int(value, 0), default=0x40000000)
    parser.add_argument("--kernel-offset", type=lambda value: int(value, 0), default=0x00080000)
    parser.add_argument("--ramdisk-offset", type=lambda value: int(value, 0), default=0x11100000)
    parser.add_argument("--second-offset", type=lambda value: int(value, 0), default=0x00F00000)
    parser.add_argument("--tags-offset", type=lambda value: int(value, 0), default=0x07C80000)
    parser.add_argument("--dtb-offset", type=lambda value: int(value, 0), default=0x07C80000)
    parser.add_argument("--os-version", type=lambda value: int(value, 0), default=0)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    if args.pagesize <= 0 or args.pagesize & (args.pagesize - 1):
        raise SystemExit("page size must be a positive power of two")
    if len(args.cmdline.encode()) > 512:
        raise SystemExit("cmdline exceeds 512 bytes")
    if len(args.name.encode()) > 15:
        raise SystemExit("name exceeds 15 bytes")

    kernel = args.kernel.read_bytes()
    ramdisk = args.ramdisk.read_bytes()
    dtb = args.dtb.read_bytes()
    second = read_optional(args.second)
    recovery_dtbo = read_optional(args.recovery_dtbo)
    if not kernel or not ramdisk or not dtb:
        raise SystemExit("kernel, ramdisk, and dtb must be non-empty")

    kernel_addr = args.base + args.kernel_offset
    ramdisk_addr = args.base + args.ramdisk_offset
    second_addr = args.base + args.second_offset if second else 0
    tags_addr = args.base + args.tags_offset
    dtb_addr = args.base + args.dtb_offset

    hasher = hashlib.sha1()
    update_sha(hasher, kernel)
    update_sha(hasher, ramdisk)
    update_sha(hasher, second)
    update_sha(hasher, recovery_dtbo)
    update_sha(hasher, dtb)
    image_id = hasher.digest() + b"\0" * 12

    page = args.pagesize
    recovery_dtbo_offset = 0
    if recovery_dtbo:
        recovery_dtbo_offset = (
            page
            + align(len(kernel), page)
            + align(len(ramdisk), page)
            + align(len(second), page)
        )

    header = bytearray()
    header += struct.pack(
        "<8s10I",
        BOOT_MAGIC,
        len(kernel),
        kernel_addr,
        len(ramdisk),
        ramdisk_addr,
        len(second),
        second_addr,
        tags_addr,
        page,
        2,
        args.os_version,
    )
    assert len(header) == 48
    header += args.name.encode()[:15].ljust(16, b"\0")
    header += args.cmdline.encode()[:511].ljust(512, b"\0")
    header += image_id
    header += b"\0" * 1024
    header += struct.pack(
        "<IQI", len(recovery_dtbo), recovery_dtbo_offset, HEADER_V2_SIZE
    )
    header += struct.pack("<IQ", len(dtb), dtb_addr)
    assert len(header) == HEADER_V2_SIZE

    def padded(data: bytes) -> bytes:
        return data + b"\0" * (align(len(data), page) - len(data))

    output = b"".join(
        [
            padded(bytes(header)),
            padded(kernel),
            padded(ramdisk),
            padded(second),
            padded(recovery_dtbo),
            padded(dtb),
        ]
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(output)

    result = {
        "output": str(args.output),
        "bytes": len(output),
        "sha256": hashlib.sha256(output).hexdigest(),
        "header_version": 2,
        "header_size": HEADER_V2_SIZE,
        "page_size": page,
        "sections": {
            "kernel": len(kernel),
            "ramdisk": len(ramdisk),
            "second": len(second),
            "recovery_dtbo": len(recovery_dtbo),
            "dtb": len(dtb),
        },
        "addresses": {
            "kernel": f"0x{kernel_addr:08x}",
            "ramdisk": f"0x{ramdisk_addr:08x}",
            "tags": f"0x{tags_addr:08x}",
            "dtb": f"0x{dtb_addr:08x}",
        },
        "id": hasher.hexdigest(),
        "os_version": f"0x{args.os_version:08x}",
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
