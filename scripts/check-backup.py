#!/usr/bin/env python3
"""Verify a partition-backup directory against its SHA256 manifest.

Manifest format (one per line):  <sha256>  <size_bytes>  <filename>
Checks: every manifest entry exists with matching size+hash; no extra
files; sensitive calibration partitions (modemst/nvram/persist/proinfo…)
must NOT be present at all. Read-only; prints a summary, exit 1 on any
mismatch. This is the restore preflight: a backup that fails here must
not be used for recovery.
"""
import hashlib
import os
import sys

SENSITIVE = ("modemst", "nvram", "nvdata", "nvcfg", "persist", "proinfo",
             "protect1", "protect2", "seccfg")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv):
    if len(argv) != 3:
        print("usage: check-backup.py <backup-dir> <manifest>", file=sys.stderr)
        return 2
    root, manifest = argv[1], argv[2]
    errors = []
    listed = set()
    with open(manifest, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 3:
                errors.append(f"manifest:{lineno}: malformed line")
                continue
            want_hash, want_size, name = parts
            listed.add(name)
            if any(name.lower().startswith(s) for s in SENSITIVE):
                errors.append(f"{name}: sensitive partition must not be backed up/shared")
                continue
            path = os.path.join(root, name)
            if not os.path.isfile(path):
                errors.append(f"{name}: missing")
                continue
            size = os.path.getsize(path)
            if size != int(want_size):
                errors.append(f"{name}: size {size} != manifest {want_size}")
            elif sha256(path) != want_hash:
                errors.append(f"{name}: sha256 mismatch")
    for name in sorted(os.listdir(root)):
        if name not in listed and os.path.isfile(os.path.join(root, name)):
            errors.append(f"{name}: present but not in manifest")
    if errors:
        print("BACKUP CHECK FAILED")
        for e in errors:
            print(" -", e)
        return 1
    print(f"BACKUP CHECK OK: {len(listed)} files verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
