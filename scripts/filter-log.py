#!/usr/bin/env python3
"""Filter a build/device log into a shareable summary.

Counts lines by severity, extracts error/failure lines (capped), and
redacts identifiers that must never leave the device: IMEI-like digit
runs, MAC addresses, serial numbers after common labels. Input file or
stdin; summary to stdout. The full log stays in logs/ locally.
"""
import re
import sys

REDACTIONS = [
    (re.compile(r"\b\d{15}\b"), "<IMEI-REDACTED>"),
    (re.compile(r"\b(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b"), "<MAC-REDACTED>"),
    (re.compile(r"(?i)\b(serial|serialno|ro\.serialno)\b\s*[:=]\s*\S+"), r"\1=<REDACTED>"),
]
ERR = re.compile(r"(?i)\b(error|failed|failure|fatal|panic|oops|denied)\b")
WARN = re.compile(r"(?i)\b(warn|warning|deprecated)\b")


def redact(line):
    for pat, repl in REDACTIONS:
        line = pat.sub(repl, line)
    return line


def main(argv):
    src = open(argv[1], encoding="utf-8", errors="replace") if len(argv) > 1 else sys.stdin
    total = errors = warnings = 0
    samples = []
    for line in src:
        total += 1
        if ERR.search(line):
            errors += 1
            if len(samples) < 20:
                samples.append(redact(line.rstrip())[:200])
        elif WARN.search(line):
            warnings += 1
    print(f"lines={total} errors={errors} warnings={warnings}")
    for s in samples:
        print("ERR:", s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
