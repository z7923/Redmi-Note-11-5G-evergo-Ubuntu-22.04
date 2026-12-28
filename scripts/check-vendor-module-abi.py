#!/usr/bin/env python3
"""Check vendor kernel-module vermagic and imported symbol CRCs against a rebuilt kernel."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import struct
import sys


MODVERSION_SIZE = 64
MODVERSION_NAME_SIZE = 56


def parse_elf_sections(data: bytes) -> dict[str, bytes]:
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise ValueError("not a 64-bit little-endian ELF")
    shoff = struct.unpack_from("<Q", data, 0x28)[0]
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 0x3A)
    if shentsize < 64 or not shnum or shstrndx >= shnum:
        raise ValueError("invalid ELF section table")
    raw_sections = []
    for index in range(shnum):
        off = shoff + index * shentsize
        name_off, sh_type = struct.unpack_from("<II", data, off)
        sh_offset, sh_size = struct.unpack_from("<QQ", data, off + 24)
        raw_sections.append((name_off, sh_type, sh_offset, sh_size))
    str_off, str_size = raw_sections[shstrndx][2:4]
    names = data[str_off : str_off + str_size]
    result: dict[str, bytes] = {}
    for name_off, _sh_type, sh_offset, sh_size in raw_sections:
        end = names.find(b"\0", name_off)
        name = names[name_off:end].decode("ascii", errors="replace")
        result[name] = data[sh_offset : sh_offset + sh_size]
    return result


def module_info(sections: dict[str, bytes]) -> dict[str, str]:
    info: dict[str, str] = {}
    for item in sections.get(".modinfo", b"").split(b"\0"):
        if b"=" in item:
            key, value = item.split(b"=", 1)
            info[key.decode("ascii", errors="replace")] = value.decode("utf-8", errors="replace")
    return info


def module_versions(sections: dict[str, bytes]) -> dict[str, int]:
    raw = sections.get("__versions", b"")
    if not raw:
        return {}
    if len(raw) % MODVERSION_SIZE:
        raise ValueError(f"__versions size {len(raw)} is not divisible by {MODVERSION_SIZE}")
    versions: dict[str, int] = {}
    for off in range(0, len(raw), MODVERSION_SIZE):
        crc = struct.unpack_from("<Q", raw, off)[0] & 0xFFFFFFFF
        name = raw[off + 8 : off + 8 + MODVERSION_NAME_SIZE].split(b"\0", 1)[0]
        if not name:
            continue
        versions[name.decode("ascii", errors="replace")] = crc
    return versions


def module_exported_symbols(sections: dict[str, bytes]) -> set[str]:
    """Return symbol-like names stored in the module's kallsyms string table."""
    exported: set[str] = set()
    for raw in sections.get("__ksymtab_strings", b"").split(b"\0"):
        if raw and all(48 <= byte <= 57 or 65 <= byte <= 90 or 97 <= byte <= 122 or byte == 95 for byte in raw):
            exported.add(raw.decode("ascii"))
    return exported


def parse_symvers(path: pathlib.Path) -> dict[str, int]:
    exports: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        try:
            exports[parts[1]] = int(parts[0], 16) & 0xFFFFFFFF
        except ValueError:
            continue
    return exports


def read_config(path: pathlib.Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("CONFIG_") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
        elif line.startswith("# CONFIG_") and line.endswith(" is not set"):
            values[line[2 : -11]] = "n"
    return values


def read_uts_release(path: pathlib.Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    start = text.find('"')
    end = text.find('"', start + 1)
    if start < 0 or end < 0:
        raise ValueError("UTS_RELEASE string not found")
    return text[start + 1 : end]


def expected_vermagic(config_path: pathlib.Path, uts_path: pathlib.Path) -> str:
    config = read_config(config_path)
    parts = [read_uts_release(uts_path)]
    if config.get("CONFIG_SMP") == "y":
        parts.append("SMP")
    if config.get("CONFIG_PREEMPT") == "y":
        parts.append("preempt")
    elif config.get("CONFIG_PREEMPT_RT") == "y":
        parts.append("preempt_rt")
    if config.get("CONFIG_MODULE_UNLOAD") == "y":
        parts.append("mod_unload")
    if config.get("CONFIG_MODVERSIONS") == "y":
        parts.append("modversions")
    if config.get("CONFIG_ARM64") == "y":
        parts.append("aarch64")
    return " ".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modules-dir", type=pathlib.Path, required=True)
    parser.add_argument("--symvers", type=pathlib.Path, required=True)
    parser.add_argument("--config", type=pathlib.Path, required=True)
    parser.add_argument("--utsrelease", type=pathlib.Path, required=True)
    parser.add_argument("--expected-vermagic", default="")
    parser.add_argument("--json-out", type=pathlib.Path)
    args = parser.parse_args()

    expected = args.expected_vermagic or expected_vermagic(args.config, args.utsrelease)
    exports = parse_symvers(args.symvers)
    module_files = sorted(args.modules_dir.glob("*.ko"), key=lambda p: p.name.lower())
    if not module_files:
        raise SystemExit(f"no .ko modules found under {args.modules_dir}")

    module_results = []
    vendor_exports: set[str] = set()
    all_checked = 0
    all_external = 0
    for path in module_files:
        data = path.read_bytes()
        sections = parse_elf_sections(data)
        vendor_exports.update(module_exported_symbols(sections))
        info = module_info(sections)
        versions = module_versions(sections)
        verified: list[dict[str, object]] = []
        mismatches: list[dict[str, object]] = []
        external: list[str] = []
        for symbol, crc in sorted(versions.items()):
            if symbol not in exports:
                external.append(symbol)
                continue
            all_checked += 1
            wanted = exports[symbol]
            entry = {"symbol": symbol, "module_crc": f"0x{crc:08x}", "kernel_crc": f"0x{wanted:08x}"}
            if crc == wanted:
                verified.append(entry)
            else:
                mismatches.append(entry)
        all_external += len(external)
        module_results.append(
            {
                "module": path.name,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "vermagic": info.get("vermagic", ""),
                "vermagic_ok": info.get("vermagic", "") == expected,
                "imports_total": len(versions),
                "imports_checked_against_vmlinux": len(verified) + len(mismatches),
                "imports_external_to_vendor": len(external),
                "crc_mismatches": mismatches,
            }
        )

    # Classify imports absent from our vmlinux. They are only acceptable if
    # another loaded vendor module exports that exact symbol; otherwise the
    # module will fail with an unresolved symbol at modprobe time.
    unresolved_total = 0
    for path, item in zip(module_files, module_results):
        sections = parse_elf_sections(path.read_bytes())
        versions = module_versions(sections)
        unresolved = sorted(sym for sym in versions if sym not in exports and sym not in vendor_exports)
        item["unresolved_imports"] = unresolved
        unresolved_total += len(unresolved)

    failed = [
        m["module"]
        for m in module_results
        if not m["vermagic_ok"] or m["crc_mismatches"] or m["unresolved_imports"]
    ]
    report = {
        "expected_vermagic": expected,
        "modules_total": len(module_results),
        "modules_failed": failed,
        "imports_checked_against_vmlinux": all_checked,
        "imports_external_to_vendor": all_external,
        "imports_unresolved": unresolved_total,
        "modules": module_results,
    }
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for item in module_results:
        status = "PASS" if not item["crc_mismatches"] and item["vermagic_ok"] and not item["unresolved_imports"] else "FAIL"
        print(
            f"{status} {item['module']}: checked={item['imports_checked_against_vmlinux']} "
            f"external={item['imports_external_to_vendor']} unresolved={len(item['unresolved_imports'])} "
            f"mismatches={len(item['crc_mismatches'])}"
        )
        if not item["vermagic_ok"]:
            print(f"  vermagic expected: {expected}")
            print(f"  vermagic actual:   {item['vermagic']}")
        for mismatch in item["crc_mismatches"][:20]:
            print(
                f"  CRC {mismatch['symbol']}: module={mismatch['module_crc']} "
                f"kernel={mismatch['kernel_crc']}"
            )
        for symbol in item["unresolved_imports"][:20]:
            print(f"  UNRESOLVED {symbol}")
    print(
        f"summary modules={len(module_results)} failed={len(failed)} "
        f"checked_imports={all_checked} external_imports={all_external} unresolved_imports={unresolved_total}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
