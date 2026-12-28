#!/usr/bin/env python3
"""Offline tests for the hybrid ramdisk injector and unsigned AVB footer."""

from __future__ import annotations

import base64
import gzip
import hashlib
import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent


def load_cpio_module():
    path = HERE / "build-hybrid-ramdisk.py"
    spec = importlib.util.spec_from_file_location("hybrid_ramdisk", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def minimal_aarch64_elf() -> bytes:
    data = bytearray(64)
    data[:4] = b"\x7fELF"
    data[4] = 2
    data[5] = 1
    data[6] = 1
    struct.pack_into("<H", data, 18, 183)
    struct.pack_into("<Q", data, 32, 64)
    struct.pack_into("<HH", data, 54, 56, 0)
    return bytes(data)


def main() -> None:
    cpio = load_cpio_module()
    passed = 0

    def ok(name: str) -> None:
        nonlocal passed
        passed += 1
        print(f"ok {passed} - {name}")

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        rootfs = root / "rootfs"
        for relative in ("bin/busybox", "usr/sbin/e2fsck", "usr/sbin/resize2fs"):
            target = rootfs / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(minimal_aarch64_elf())

        stock_entries = [
            cpio.Entry("dev", 1, 0o040755, 0, 0, 2, 0, b""),
            cpio.Entry("system/bin/init", 2, 0o100755, 0, 0, 1, 0, b"ANDROID-INIT"),
            cpio.Entry("system/bin/sh", 3, 0o100755, 0, 0, 1, 0, b"SHELL"),
            cpio.Entry("init", 4, 0o120777, 0, 0, 1, 0, b"/system/bin/init"),
        ]
        stock_ramdisk = root / "stock.cpio.gz"
        stock_ramdisk.write_bytes(gzip.compress(cpio.write_newc(stock_entries), mtime=0))
        output_one = root / "hybrid-one.cpio.gz"
        output_two = root / "hybrid-two.cpio.gz"
        manifest = root / "hybrid.json"
        for output in (output_one, output_two):
            subprocess.run(
                [
                    sys.executable,
                    str(HERE / "build-hybrid-ramdisk.py"),
                    "--rootfs",
                    str(rootfs),
                    "--stock-ramdisk",
                    str(stock_ramdisk),
                    "--output",
                    str(output),
                    "--manifest",
                    str(manifest),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        assert output_one.read_bytes() == output_two.read_bytes()
        ok("hybrid ramdisk generation is byte-for-byte reproducible")

        rewritten = {entry.name: entry for entry in cpio.parse_newc(gzip.decompress(output_one.read_bytes()))}
        assert rewritten["system/bin/init"].data == b"ANDROID-INIT"
        assert rewritten["init.android"].data == b"/system/bin/init"
        assert rewritten["init"].data == (PROJECT / "config/hybrid-init.sh").read_bytes()
        for injected in (
            "evergo-tools/bin/busybox",
            "evergo-tools/bin/mount",
            "evergo-tools/bin/switch_root",
            "usr/sbin/e2fsck",
            "usr/sbin/resize2fs",
        ):
            assert injected in rewritten, injected
        ok("hybrid ramdisk keeps OEM init and injects tools plus /init")

        metadata = json.loads(manifest.read_text(encoding="utf-8"))
        assert metadata["output_sha256"] == hashlib.sha256(output_one.read_bytes()).hexdigest()
        assert metadata["oem_init_preserved_as"] == "init.android"
        ok("hybrid manifest hashes the exact output and records OEM fallback")

        template = json.loads((PROJECT / "config/avb-unsigned-template.json").read_text(encoding="utf-8"))
        template["partition_size"] = 8192
        small_template = root / "small-avb.json"
        small_template.write_text(json.dumps(template), encoding="utf-8")
        raw = root / "raw.img"
        raw.write_bytes(b"TEST-BOOT-PAYLOAD" * 128)
        avb = root / "avb.img"
        avb_manifest = root / "avb.json"
        subprocess.run(
            [
                sys.executable,
                str(HERE / "apply-avb-unsigned.py"),
                "--image",
                str(raw),
                "--template",
                str(small_template),
                "--output",
                str(avb),
                "--manifest",
                str(avb_manifest),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        final = avb.read_bytes()
        assert len(final) == 8192 and final[-64:-60] == b"AVBf"
        info = json.loads(avb_manifest.read_text(encoding="utf-8"))
        assert info["avb_algorithm"] == "NONE" and info["avb_signed"] is False
        assert info["unlocked_device_only"] is True
        footer = final[-64:]
        vbmeta_offset, vbmeta_size = struct.unpack_from(">QQ", footer, 20)
        vbmeta = final[vbmeta_offset : vbmeta_offset + vbmeta_size]
        assert vbmeta[:4] == b"AVB0" and struct.unpack_from(">I", vbmeta, 28)[0] == 0
        ok("unsigned AVB footer pads to partition size and carries algorithm NONE")

    print(f"ALL HYBRID TOOL TESTS PASSED ({passed})")


if __name__ == "__main__":
    main()
