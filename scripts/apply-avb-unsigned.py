#!/usr/bin/env python3
"""Append an AVB algorithm-NONE footer to an unlocked evergo boot image.

The vbmeta/footer templates contain no signing key. This output is only for a
bootloader that is already unlocked (ro.boot.flash.locked=0); it is never a
production signed image.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--template", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()

    raw = args.image.read_bytes()
    template = json.loads(args.template.read_text(encoding="utf-8"))
    footer_template = base64.b64decode(template["footer_b64"], validate=True)
    vbmeta = bytearray(base64.b64decode(template["vbmeta_b64"], validate=True))
    partition_size = int(template["partition_size"])
    if len(footer_template) != 64 or footer_template[:4] != b"AVBf":
        raise SystemExit("invalid AVB footer template")
    if vbmeta[:4] != b"AVB0" or len(vbmeta) != 704:
        raise SystemExit("invalid AVB vbmeta template")
    if struct.unpack_from(">I", vbmeta, 28)[0] != 0:
        raise SystemExit("template algorithm is not AVB_ALGORITHM_TYPE_NONE")

    # Patch the algorithm-NONE boot hash descriptor copied from the known-good
    # unsigned test image. Offsets follow the AVB 1.2 descriptor layout.
    descriptor = 256
    tag, _descriptor_size = struct.unpack_from(">2Q", vbmeta, descriptor)
    if tag != 2:
        raise SystemExit("first vbmeta descriptor is not an AVB hash descriptor")
    image_size_offset = descriptor + 16
    lengths_offset = image_size_offset + 8 + 32
    partition_len, salt_len, digest_len, _flags = struct.unpack_from(">4I", vbmeta, lengths_offset)
    body = lengths_offset + 16 + 60
    if partition_len != len(b"boot") or salt_len != 32 or digest_len != 32:
        raise SystemExit("unexpected AVB hash descriptor sizes")
    salt = bytes(vbmeta[body + partition_len : body + partition_len + salt_len])
    digest_offset = body + partition_len + salt_len
    struct.pack_into(">Q", vbmeta, image_size_offset, len(raw))
    vbmeta[digest_offset : digest_offset + digest_len] = hashlib.sha256(salt + raw).digest()

    vbmeta_offset = len(raw)
    footer_offset = partition_size - 64
    output = bytearray(raw) + vbmeta
    if len(output) > footer_offset:
        raise SystemExit(f"image too large: {len(output)} > {footer_offset}")
    output += b"\0" * (footer_offset - len(output))

    footer = bytearray(footer_template)
    footer[0:4] = b"AVBf"
    struct.pack_into(">2I", footer, 4, 1, 0)
    struct.pack_into(">Q", footer, 12, len(raw))
    struct.pack_into(">Q", footer, 20, vbmeta_offset)
    struct.pack_into(">Q", footer, 28, len(vbmeta))
    output += footer
    if len(output) != partition_size:
        raise SystemExit("internal error: final partition size mismatch")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(output)
    result = {
        "input": str(args.image.resolve()),
        "input_size": len(raw),
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "output": str(args.output.resolve()),
        "output_size": len(output),
        "output_sha256": hashlib.sha256(output).hexdigest(),
        "partition_size": partition_size,
        "avb_algorithm": "NONE",
        "avb_signed": False,
        "bootloader_locked_required": False,
        "unlocked_device_only": True,
        "vbmeta_offset": vbmeta_offset,
        "vbmeta_size": len(vbmeta),
        "vbmeta_sha256": hashlib.sha256(vbmeta).hexdigest(),
    }
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
