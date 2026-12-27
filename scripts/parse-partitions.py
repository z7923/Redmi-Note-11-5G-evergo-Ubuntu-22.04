#!/usr/bin/env python3
"""Parse read-only partition listings collected from the device.

Input: a text file with two sections produced by collect-device-info.sh:
  [proc-partitions]   output of: cat /proc/partitions
  [by-name]           output of: ls -l /dev/block/by-name/   (or bootdevice/by-name)
Output: JSON table {name, device, size_bytes|null, sensitive, slot}.
Read-only analysis: never opens block devices, never guesses partitions
that are not in the input. Sensitive calibration partitions are flagged
so backup tooling refuses to copy/share them.
"""
import json
import re
import sys

SENSITIVE = {"modemst1", "modemst2", "nvram", "nvdata", "nvcfg", "persist",
             "proinfo", "protect1", "protect2", "seccfg", "frp", "misc"}


def parse(text):
    section = None
    sizes = {}   # device basename -> bytes
    links = {}   # partition name -> device basename
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        if section == "proc-partitions":
            m = re.match(r"^\d+\s+\d+\s+(\d+)\s+(\S+)$", line)
            if m:
                sizes[m.group(2)] = int(m.group(1)) * 1024
        elif section == "by-name":
            m = re.search(r"\s(\S+)\s+->\s+\S*/(\S+)$", line)
            if m:
                links[m.group(1)] = m.group(2)
    rows = []
    for name in sorted(links):
        dev = links[name]
        base = re.sub(r"_[ab]$", "", name)
        rows.append({
            "name": name,
            "device": dev,
            "size_bytes": sizes.get(dev),
            "sensitive": base in SENSITIVE,
            "slot": name[-2:] if name.endswith(("_a", "_b")) else None,
        })
    return rows


def main(argv):
    if len(argv) != 2:
        print("usage: parse-partitions.py <collected.txt>", file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8", errors="replace") as fh:
        rows = parse(fh.read())
    if not rows:
        print("error: no by-name entries found; input incomplete", file=sys.stderr)
        return 1
    json.dump(rows, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
