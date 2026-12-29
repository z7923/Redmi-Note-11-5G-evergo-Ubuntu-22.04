#!/usr/bin/env python3
"""Align exported-symbol CRCs in a Linux 4.14 vmlinux to OEM module values.

The 4.14 export mechanism stores one 4-byte CRC per exported symbol in
__kcrctab / __kcrctab_gpl, in the same sorted order as __ksymtab / __ksymtab_gpl.
This script patches only existing vmlinux exports and updates Module.symvers.
It fails if an expected OEM symbol is not exported by the rebuilt vmlinux.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import struct
import sys


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def read_crc_table(path: pathlib.Path) -> dict[str, int]:
    table: dict[str, int] = {}
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if fields[0].strip().lower() == "symbol":
            continue
        require(len(fields) >= 2, f"{path}:{lineno}: expected symbol<TAB>crc")
        symbol = fields[0].strip()
        crc_text = fields[1].strip()
        require(symbol != "", f"{path}:{lineno}: empty symbol")
        crc = int(crc_text, 0)
        require(0 <= crc <= 0xFFFFFFFF, f"{path}:{lineno}: CRC out of range")
        if symbol in table:
            require(table[symbol] == crc, f"{path}:{lineno}: conflicting duplicate {symbol}")
        table[symbol] = crc
    require(table, f"{path}: no CRC entries")
    return table


class Elf64:
    def __init__(self, data: bytes):
        self.data = data
        require(len(data) >= 64 and data[:4] == b"\x7fELF", "not an ELF file")
        require(data[4] == 2 and data[5] == 1, "only 64-bit little-endian ELF is supported")
        self.e_phoff = struct.unpack_from("<Q", data, 0x20)[0]
        self.e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
        self.e_phentsize, self.e_phnum, self.e_shentsize, self.e_shnum, self.e_shstrndx = (
            struct.unpack_from("<HHHHH", data, 0x36)
        )
        require(self.e_phentsize == 56, f"unexpected program header size {self.e_phentsize}")
        require(self.e_shentsize == 64, f"unexpected section header size {self.e_shentsize}")
        self.segments = self._read_segments()
        self.sections = self._read_sections()

    def _read_segments(self) -> list[dict[str, int]]:
        result = []
        for index in range(self.e_phnum):
            off = self.e_phoff + index * self.e_phentsize
            p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = (
                struct.unpack_from("<IIQQQQQQ", self.data, off)
            )
            result.append(
                {
                    "type": p_type,
                    "offset": p_offset,
                    "vaddr": p_vaddr,
                    "filesz": p_filesz,
                    "memsz": p_memsz,
                }
            )
        return result

    def _read_sections(self) -> dict[str, dict[str, int]]:
        raw_headers = []
        for index in range(self.e_shnum):
            off = self.e_shoff + index * self.e_shentsize
            values = struct.unpack_from("<IIQQQQIIQQ", self.data, off)
            raw_headers.append(
                {
                    "name_off": values[0],
                    "type": values[1],
                    "addr": values[3],
                    "offset": values[4],
                    "size": values[5],
                    "link": values[6],
                    "info": values[7],
                }
            )
        require(self.e_shstrndx < len(raw_headers), "bad section-name table index")
        shstr = raw_headers[self.e_shstrndx]
        names = self.data[shstr["offset"] : shstr["offset"] + shstr["size"]]
        result: dict[str, dict[str, int]] = {}
        for header in raw_headers:
            start = header["name_off"]
            end = names.find(b"\0", start)
            require(end >= 0, "unterminated section name")
            name = names[start:end].decode("ascii", errors="replace")
            if name:
                result[name] = header
        return result

    def vaddr_to_offset(self, address: int) -> int:
        for segment in self.segments:
            if segment["type"] != 1:  # PT_LOAD
                continue
            start = segment["vaddr"]
            end = start + segment["filesz"]
            if start <= address < end:
                return segment["offset"] + (address - start)
        raise SystemExit(f"virtual address 0x{address:x} is not in a PT_LOAD file segment")

    def cstring_at_vaddr(self, address: int) -> str:
        offset = self.vaddr_to_offset(address)
        end = self.data.find(b"\0", offset)
        require(end >= 0, f"unterminated string at 0x{address:x}")
        return self.data[offset:end].decode("ascii", errors="strict")


def align_vmlinux(
    vmlinux_path: pathlib.Path,
    symvers_path: pathlib.Path,
    crc_table: dict[str, int],
    report_path: pathlib.Path | None,
    verify_only: bool,
) -> dict:
    data = bytearray(vmlinux_path.read_bytes())
    elf = Elf64(bytes(data))
    lines = symvers_path.read_text(encoding="utf-8").splitlines()
    exports: dict[str, list[tuple[str, str]]] = {}
    output_lines: list[str] = []
    for line in lines:
        fields = line.split("\t")
        if len(fields) >= 4 and fields[2] == "vmlinux":
            export_type = fields[3].strip()
            exports.setdefault(export_type, []).append((fields[1].strip(), line))
        output_lines.append(line)

    section_map = {
        "EXPORT_SYMBOL": ("__ksymtab", "__kcrctab"),
        "EXPORT_SYMBOL_GPL": ("__ksymtab_gpl", "__kcrctab_gpl"),
        "EXPORT_SYMBOL_GPL_FUTURE": ("__ksymtab_gpl_future", "__kcrctab_gpl_future"),
        "EXPORT_UNUSED_SYMBOL": ("__ksymtab_unused", "__kcrctab_unused"),
        "EXPORT_UNUSED_SYMBOL_GPL": ("__ksymtab_unused_gpl", "__kcrctab_unused_gpl"),
    }
    found: set[str] = set()
    changed = 0
    already_matching = 0
    entries: list[dict] = []
    seen_names: set[str] = set()

    for export_type, (ksymtab_name, kcrctab_name) in section_map.items():
        exported = exports.get(export_type, [])
        # Module.symvers is the authoritative sorted input: the linker order is
        # SORT(___ksymtab+<symbol>) and SORT(___kcrctab+<symbol>), so sorting the
        # exported names here reproduces the exact table index.
        exported_sorted = sorted(exported, key=lambda item: item[0].encode("ascii"))
        if ksymtab_name not in elf.sections and not exported_sorted:
            continue
        require(ksymtab_name in elf.sections, f"missing section {ksymtab_name}")
        require(kcrctab_name in elf.sections, f"missing section {kcrctab_name}")
        ksymtab = elf.sections[ksymtab_name]
        kcrctab = elf.sections[kcrctab_name]
        require(ksymtab["size"] % 16 == 0, f"{ksymtab_name} size is not a multiple of 16")
        count = ksymtab["size"] // 16
        require(
            kcrctab["size"] % 4 == 0,
            f"{kcrctab_name} size {kcrctab['size']} is not a multiple of 4",
        )
        crc_count = kcrctab["size"] // 4
        require(
            crc_count == count == len(exported_sorted),
            f"{export_type}: ksymtab={count} kcrctab={crc_count} symvers={len(exported_sorted)}",
        )
        print(f"section {ksymtab_name}: {count} symbols; {kcrctab_name}: {kcrctab['size']} bytes")
        for index, (symbol, _original_line) in enumerate(exported_sorted):
            require(symbol not in seen_names, f"duplicate vmlinux export {symbol}")
            seen_names.add(symbol)
            if symbol not in crc_table:
                continue
            require(symbol not in found, f"duplicate exported symbol {symbol}")
            found.add(symbol)
            crc_off = kcrctab["offset"] + index * 4
            old_crc = struct.unpack_from("<I", data, crc_off)[0]
            new_crc = crc_table[symbol]
            entry = {
                "section": kcrctab_name,
                "symbol": symbol,
                "old_crc": f"0x{old_crc:08x}",
                "new_crc": f"0x{new_crc:08x}",
            }
            entries.append(entry)
            if old_crc != new_crc:
                changed += 1
                if not verify_only:
                    struct.pack_into("<I", data, crc_off, new_crc)
            else:
                already_matching += 1

    missing = sorted(set(crc_table) - found)
    require(not missing, f"expected symbols not exported by vmlinux ({len(missing)}): {missing[:10]}")
    if not verify_only and changed:
        vmlinux_path.write_bytes(data)

    symvers_updated = 0
    symvers_already_ok = 0
    symvers_found: set[str] = set()
    output_lines = []
    for line in symvers_path.read_text(encoding="utf-8").splitlines():
        fields = line.split("\t")
        if len(fields) >= 3 and fields[2] == "vmlinux" and fields[1] in crc_table:
            symbol = fields[1]
            symvers_found.add(symbol)
            wanted = f"0x{crc_table[symbol]:08x}"
            if fields[0] != wanted:
                if not verify_only:
                    fields[0] = wanted
                symvers_updated += 1
            else:
                symvers_already_ok += 1
        output_lines.append("\t".join(fields))
    symvers_missing = sorted(set(crc_table) - symvers_found)
    require(not symvers_missing, f"expected symbols missing from Module.symvers: {symvers_missing[:10]}")
    if not verify_only and symvers_updated:
        symvers_path.write_text("\n".join(output_lines) + "\n", encoding="utf-8")

    report = {
        "vmlinux": str(vmlinux_path),
        "symvers": str(symvers_path),
        "verify_only": verify_only,
        "expected_symbols": len(crc_table),
        "found_in_vmlinux": len(found),
        "found_in_symvers": len(symvers_found),
        "patched_vmlinux_entries": changed,
        "already_matching_vmlinux_entries": already_matching,
        "updated_symvers_entries": symvers_updated,
        "already_matching_symvers_entries": symvers_already_ok,
        "missing_from_vmlinux": missing,
        "missing_from_symvers": symvers_missing,
        "entries": entries,
    }
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vmlinux", required=True, type=pathlib.Path)
    parser.add_argument("--symvers", required=True, type=pathlib.Path)
    parser.add_argument("--crc-table", required=True, type=pathlib.Path)
    parser.add_argument("--report", type=pathlib.Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    table = read_crc_table(args.crc_table)
    report = align_vmlinux(args.vmlinux, args.symvers, table, args.report, args.verify_only)
    print(
        "CRC alignment: expected={expected_symbols} found_vmlinux={found_in_vmlinux} "
        "patched_vmlinux={patched_vmlinux_entries} updated_symvers={updated_symvers_entries}".format(
            **report
        )
    )
    if args.verify_only and (
        report["patched_vmlinux_entries"] != 0 or report["updated_symvers_entries"] != 0
    ):
        print("CRC verification failed: vmlinux or Module.symvers still differs", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
