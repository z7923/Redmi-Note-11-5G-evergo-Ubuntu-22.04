#!/usr/bin/env python3
"""Inject evergo's Ubuntu 22.04 hybrid init into the complete OEM ramdisk.

The OEM Android ramdisk is parsed and rewritten as CPIO newc without extracting
device nodes or requiring root. The original /init symlink is retained as
/init.android, /system/bin/init remains untouched, and all OEM files are kept.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import struct
from dataclasses import dataclass
from pathlib import Path

S_IFMT = 0o170000
S_IFREG = 0o100000
S_IFDIR = 0o040000
S_IFLNK = 0o120000
PT_INTERP = 3
PT_DYNAMIC = 2
DT_NULL = 0
DT_NEEDED = 1
DT_STRTAB = 5


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class Entry:
    name: str
    ino: int
    mode: int
    uid: int
    gid: int
    nlink: int
    mtime: int
    data: bytes
    devmajor: int = 0
    devminor: int = 0
    rdevmajor: int = 0
    rdevminor: int = 0

    @property
    def kind(self) -> int:
        return self.mode & S_IFMT


def align4(value: int) -> int:
    return (value + 3) & ~3


def parse_newc(raw: bytes) -> list[Entry]:
    entries: list[Entry] = []
    offset = 0
    while offset + 110 <= len(raw):
        offset = align4(offset)
        if raw[offset : offset + 6] not in (b"070701", b"070702"):
            if raw[offset:].strip(b"\0"):
                raise ValueError(f"invalid CPIO magic at offset {offset}")
            break
        fields = [int(raw[offset + 6 + i * 8 : offset + 14 + i * 8], 16) for i in range(13)]
        ino, mode, uid, gid, nlink, mtime, filesize = fields[:7]
        devmajor, devminor, rdevmajor, rdevminor, namesize, _check = fields[7:13]
        name_start = offset + 110
        name_end = name_start + namesize
        name = raw[name_start : name_end - 1].decode("utf-8", "surrogateescape")
        data_start = align4(name_end)
        data_end = data_start + filesize
        data = raw[data_start:data_end]
        if len(data) != filesize:
            raise ValueError(f"truncated CPIO entry {name!r}")
        offset = align4(data_end)
        if name == "TRAILER!!!":
            break
        normalized = name[2:] if name.startswith("./") else name
        entries.append(
            Entry(
                name=normalized.lstrip("/"),
                ino=ino,
                mode=mode,
                uid=uid,
                gid=gid,
                nlink=nlink,
                mtime=mtime,
                data=data,
                devmajor=devmajor,
                devminor=devminor,
                rdevmajor=rdevmajor,
                rdevminor=rdevminor,
            )
        )
    if not entries:
        raise ValueError("CPIO archive has no entries")
    return entries


def write_newc(entries: list[Entry]) -> bytes:
    out = bytearray()
    for entry in entries + [
        Entry("TRAILER!!!", 0, 0, 0, 0, 1, 0, b"")
    ]:
        name = entry.name.encode("utf-8", "surrogateescape") + b"\0"
        fields = (
            entry.ino,
            entry.mode,
            entry.uid,
            entry.gid,
            entry.nlink,
            entry.mtime,
            len(entry.data),
            entry.devmajor,
            entry.devminor,
            entry.rdevmajor,
            entry.rdevminor,
            len(name),
            0,
        )
        out += b"070701" + b"".join(f"{value:08x}".encode() for value in fields)
        out += name
        out += b"\0" * (align4(len(out)) - len(out))
        out += entry.data
        out += b"\0" * (align4(len(out)) - len(out))
    return bytes(out) + b"\0" * ((512 - len(out) % 512) % 512)


def elf_info(data: bytes) -> tuple[str | None, list[str]]:
    if data[:4] != b"\x7fELF" or len(data) < 64:
        raise ValueError("ELF file is truncated or invalid")
    if data[4] != 2 or data[5] != 1:
        raise ValueError("only little-endian ELF64 is supported")
    machine = struct.unpack_from("<H", data, 18)[0]
    if machine != 183:
        raise ValueError(f"expected AArch64 ELF, machine={machine}")
    phoff = struct.unpack_from("<Q", data, 32)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 54)
    if phentsize < 56:
        raise ValueError("invalid ELF program header size")

    interpreter = None
    dynamic: tuple[int, int] | None = None
    loads: list[tuple[int, int, int]] = []
    for index in range(phnum):
        offset = phoff + index * phentsize
        p_type, _flags, p_offset, _vaddr, _paddr, p_filesz = struct.unpack_from(
            "<IIQQQQ", data, offset
        )
        if p_type == PT_INTERP:
            interpreter = data[p_offset : p_offset + p_filesz].split(b"\0", 1)[0].decode()
        elif p_type == PT_DYNAMIC:
            dynamic = (p_offset, p_filesz)
        elif p_type == 1:
            p_vaddr, _paddr = struct.unpack_from("<QQ", data, offset + 16)
            loads.append((p_vaddr, p_offset, p_filesz))

    needed_offsets: list[int] = []
    string_table = None
    if dynamic:
        start, size = dynamic
        for offset in range(start, start + size, 16):
            if offset + 16 > len(data):
                break
            tag, value = struct.unpack_from("<qQ", data, offset)
            if tag == DT_NULL:
                break
            if tag == DT_NEEDED:
                needed_offsets.append(value)
            elif tag == DT_STRTAB:
                string_table = value

    def va_to_offset(address: int) -> int:
        for virtual, file_offset, file_size in loads:
            if virtual <= address < virtual + file_size:
                return file_offset + address - virtual
        return address

    started_strings = va_to_offset(string_table) if string_table is not None else 0
    needed: list[str] = []
    for value in needed_offsets:
        start = started_strings + value
        end = data.find(b"\0", start)
        if end < 0:
            raise ValueError("unterminated DT_NEEDED string")
        needed.append(data[start:end].decode())
    return interpreter, needed


class RootfsReader:
    def __init__(self, root: Path) -> None:
        self.root = root

    def find(self, requested: str) -> Path | None:
        normalized = requested.lstrip("/")
        candidates = [normalized]
        if "/" not in normalized:
            candidates.extend(
                f"{directory}/{normalized}"
                for directory in ("lib/aarch64-linux-gnu", "usr/lib/aarch64-linux-gnu", "lib", "usr/lib")
            )
        for relative in candidates:
            path = self.root / relative
            if path.exists():
                return path.resolve()
        return None

    def read(self, requested: str) -> tuple[str, bytes]:
        path = self.find(requested)
        if path is None:
            raise FileNotFoundError(requested)
        relative = path.relative_to(self.root.resolve()).as_posix()
        return "/" + relative, path.read_bytes()


def file_entry(name: str, data: bytes, ino: int, mode: int = 0o100755) -> Entry:
    return Entry(name.lstrip("/"), ino, mode, 0, 0, 1, 0, data)


def symlink_entry(name: str, target: str, ino: int) -> Entry:
    return Entry(name.lstrip("/"), ino, 0o120777, 0, 0, 1, 0, target.encode())


def directory_entry(name: str, ino: int, mode: int = 0o040755) -> Entry:
    return Entry(name.lstrip("/"), ino, mode, 0, 0, 2, 0, b"")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rootfs", required=True, type=Path)
    parser.add_argument("--stock-ramdisk", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--init-script", type=Path, help="override the /init script")
    args = parser.parse_args()

    here = Path(__file__).resolve().parent
    project = here.parent
    stock_compressed = args.stock_ramdisk.read_bytes()
    stock_cpio = gzip.decompress(stock_compressed)
    entries = parse_newc(stock_cpio)
    by_name = {entry.name: entry for entry in entries}
    if "system/bin/init" not in by_name or "system/bin/sh" not in by_name:
        raise SystemExit("stock ramdisk lacks /system/bin/init or /system/bin/sh")
    if "init" not in by_name:
        raise SystemExit("stock ramdisk lacks its original /init entry")

    # Keep the OEM /init as an audit copy and replace only /init with the
    # hybrid selector. /system/bin/init remains byte-for-byte untouched.
    old_init = by_name["init"]
    entries = [entry for entry in entries if entry.name not in {"init", "init.android"}]
    entries.append(Entry("init.android", old_init.ino, old_init.mode, 0, 0, 1, 0, old_init.data))
    next_ino = max((entry.ino for entry in entries), default=0) + 1
    init_script = args.init_script.resolve() if args.init_script else project / "config/hybrid-init.sh"
    entries.append(file_entry("init", init_script.read_bytes(), next_ino))
    next_ino += 1
    entries.append(
        file_entry("gadget-setup.sh", (project / "config/gadget-setup.sh").read_bytes(), next_ino, 0o100644)
    )
    next_ino += 1

    injected: list[str] = []
    present = {entry.name for entry in entries}

    def add_dir(name: str) -> None:
        nonlocal next_ino
        clean = name.strip("/")
        if not clean:
            return
        parent = clean.rsplit("/", 1)[0] if "/" in clean else ""
        if parent:
            add_dir(parent)
        if clean not in present:
            entries.append(directory_entry(clean, next_ino))
            present.add(clean)
            injected.append(f"{clean}/")
            next_ino += 1

    def add_file(name: str, data: bytes, mode: int = 0o100755) -> None:
        nonlocal next_ino
        clean = name.lstrip("/")
        if clean in present:
            return
        parent = clean.rsplit("/", 1)[0] if "/" in clean else ""
        if parent:
            add_dir(parent)
        entries.append(file_entry(clean, data, next_ino, mode))
        present.add(clean)
        injected.append("/" + clean)
        next_ino += 1

    reader = RootfsReader(args.rootfs)
    busybox_candidates = ("bin/busybox", "usr/bin/busybox")
    busybox_path = next((args.rootfs / value for value in busybox_candidates if (args.rootfs / value).exists()), None)
    if busybox_path is None:
        raise SystemExit("static busybox is missing from rootfs")
    busybox = busybox_path.resolve().read_bytes()
    interp, _needed = elf_info(busybox)
    if interp:
        raise SystemExit(f"busybox must be static, interpreter found: {interp}")
    add_dir("evergo-tools")
    add_dir("evergo-tools/bin")
    add_file("evergo-tools/bin/busybox", busybox)
    applets = "blkid cat chmod chroot cp dd df echo find grep head ifconfig kill ln ls mkdir mount mountpoint od printf ps pwd rm rmdir sed sh sleep stat switch_root sync tail touch tr umount usleep".split()
    for applet in applets:
        name = f"evergo-tools/bin/{applet}"
        if name not in present:
            entries.append(symlink_entry(name, "busybox", next_ino))
            present.add(name)
            injected.append("/" + name)
            next_ino += 1

    copied_libraries: dict[str, str] = {}
    for tool in ("usr/sbin/e2fsck", "usr/sbin/resize2fs"):
        source = reader.find(tool)
        if source is None:
            raise SystemExit(f"required initramfs tool missing from rootfs: /{tool}")
        add_file(tool, source.read_bytes())

    def collect_elf(requested: str, seen: set[str]) -> None:
        archive_path, data = reader.read(requested)
        key = archive_path
        if key in seen:
            return
        seen.add(key)
        interpreter, needed = elf_info(data)
        add_file(archive_path, data)
        copied_libraries[archive_path] = sha256(data)
        if interpreter:
            interp_archive, interp_data = reader.read(interpreter)
            add_file(interpreter, interp_data)
            copied_libraries[interpreter] = sha256(interp_data)
            collect_elf(interp_archive, seen)
        for library in needed:
            collect_elf(library, seen)

    for tool in ("usr/sbin/e2fsck", "usr/sbin/resize2fs"):
        collect_elf("/" + tool, set())

    cpio = write_newc(entries)
    output = gzip.compress(cpio, compresslevel=9, mtime=0)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(output)

    manifest = {
        "stock_ramdisk": str(args.stock_ramdisk.resolve()),
        "stock_ramdisk_sha256": sha256(stock_compressed),
        "stock_cpio_sha256": sha256(stock_cpio),
        "stock_entries": len(parse_newc(stock_cpio)),
        "output": str(args.output.resolve()),
        "output_sha256": sha256(output),
        "output_size": len(output),
        "cpio_sha256": sha256(cpio),
        "output_entries": len(parse_newc(cpio)),
        "hybrid_init_sha256": sha256(init_script.read_bytes()),
        "init_script": str(init_script.resolve()),
        "gadget_setup_sha256": sha256((project / "config/gadget-setup.sh").read_bytes()),
        "oem_init_preserved_as": "init.android",
        "oem_system_bin_init_sha256": sha256(by_name["system/bin/init"].data),
        "injected_paths": sorted(injected),
        "library_sha256": dict(sorted(copied_libraries.items())),
    }
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
