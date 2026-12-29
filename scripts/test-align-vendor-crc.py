#!/usr/bin/env python3
"""Synthetic ELF test for scripts/align-vendor-crc.py."""

from __future__ import annotations

import importlib.util
import pathlib
import struct
import tempfile


HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("align_vendor_crc", HERE / "align-vendor-crc.py")
mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mod)


def make_test_elf() -> tuple[bytes, dict[str, int]]:
    base = 0xFFFFFF8008080000
    phoff = 64
    str_off = 0x10000
    ksym_off = 0x11000
    kcrc_off = 0x12000
    ksym_gpl_off = 0x13000
    kcrc_gpl_off = 0x14000
    shstr_off = 0x15000
    shoff = 0x16000

    image = bytearray(0x17000)
    image[:16] = b"\x7fELF\x02\x01\x01" + b"\0" * 9
    struct.pack_into("<Q", image, 0x20, phoff)
    struct.pack_into("<Q", image, 0x28, shoff)
    struct.pack_into("<H", image, 0x34, 64)  # e_ehsize
    struct.pack_into("<HHHHH", image, 0x36, 56, 1, 64, 6, 1)
    # one PT_LOAD covering string + tables
    struct.pack_into("<IIQQQQQQ", image, phoff, 1, 4, 0x10000, base + 0x10000, base + 0x10000, 0x6000, 0x6000, 0x1000)

    names = b"alpha\0beta\0gamma\0"
    image[str_off : str_off + len(names)] = names
    name_addr = {"alpha": base + str_off, "beta": base + str_off + 6, "gamma": base + str_off + 11}
    for index, symbol in enumerate(("alpha", "beta")):
        struct.pack_into("<QQ", image, ksym_off + index * 16, base, name_addr[symbol])
    struct.pack_into("<QQ", image, ksym_gpl_off, base, name_addr["gamma"])
    for index, value in enumerate((0x11111111, 0x22222222)):
        struct.pack_into("<I", image, kcrc_off + index * 4, value)
    struct.pack_into("<I", image, kcrc_gpl_off, 0x33333333)

    shstr = b"\0.shstrtab\0__ksymtab\0__kcrctab\0__ksymtab_gpl\0__kcrctab_gpl\0"
    image[shstr_off : shstr_off + len(shstr)] = shstr

    def section_header(name_off: int, sh_type: int, addr: int, offset: int, size: int, link: int = 0) -> bytes:
        return struct.pack("<IIQQQQIIQQ", name_off, sh_type, 0, addr, offset, size, link, 0, 1, 0)

    headers = b"\0" * 64
    headers += section_header(1, 3, base + shstr_off, shstr_off, len(shstr), 0)
    headers += section_header(11, 1, base + ksym_off, ksym_off, 32)
    headers += section_header(21, 1, base + kcrc_off, kcrc_off, 8)
    headers += section_header(31, 1, base + ksym_gpl_off, ksym_gpl_off, 16)
    headers += section_header(45, 1, base + kcrc_gpl_off, kcrc_gpl_off, 4)
    image[shoff : shoff + len(headers)] = headers
    return bytes(image), {
        "alpha": 0xAAAAAAAA,
        "beta": 0xBBBBBBBB,
        "gamma": 0xCCCCCCCC,
    }


def main() -> int:
    data, table = make_test_elf()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        vmlinux = tmp_path / "vmlinux"
        symvers = tmp_path / "Module.symvers"
        report = tmp_path / "report.json"
        table_path = tmp_path / "crc.tsv"
        vmlinux.write_bytes(data)
        symvers.write_text(
            "0x11111111\talpha\tvmlinux\tEXPORT_SYMBOL\n"
            "0x22222222\tbeta\tvmlinux\tEXPORT_SYMBOL\n"
            "0x33333333\tgamma\tvmlinux\tEXPORT_SYMBOL_GPL\n",
            encoding="utf-8",
        )
        table_path.write_text(
            "symbol\tfactory_crc\n" + "".join(f"{k}\t0x{v:08x}\n" for k, v in table.items()),
            encoding="utf-8",
        )
        result = mod.align_vmlinux(vmlinux, symvers, table, report, verify_only=False)
        assert result["patched_vmlinux_entries"] == 3, result
        assert result["updated_symvers_entries"] == 3, result
        patched = vmlinux.read_bytes()
        assert struct.unpack_from("<I", patched, 0x12000)[0] == table["alpha"]
        assert struct.unpack_from("<I", patched, 0x12004)[0] == table["beta"]
        assert struct.unpack_from("<I", patched, 0x14000)[0] == table["gamma"]
        verify = mod.align_vmlinux(vmlinux, symvers, table, None, verify_only=True)
        assert verify["patched_vmlinux_entries"] == 0, verify
        assert verify["already_matching_vmlinux_entries"] == 3, verify
        assert report.exists()
    print("align-vendor-crc synthetic self-test: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
