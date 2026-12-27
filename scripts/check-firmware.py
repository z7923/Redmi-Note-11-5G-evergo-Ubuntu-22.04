#!/usr/bin/env python3
"""HyperOS firmware consistency check from read-only collected properties.

Input: key=value lines (getprop subset from collect-device-info.sh).
Verifies internal consistency only — device codename is evergo, the
fingerprint agrees with brand/product/release, slot suffix is sane,
panel identifier (if present) is one of the two known k16a panels.
Unknown/missing values are reported as UNKNOWN, never guessed.
Exit 1 only on a positive contradiction.
"""
import sys

PANELS = {"k16a_36_02_0a_vdo": "Tianma", "k16a_42_02_0b_vdo": "CSOT"}


def main(argv):
    if len(argv) != 2:
        print("usage: check-firmware.py <props.txt>", file=sys.stderr)
        return 2
    props = {}
    with open(argv[1], encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1)
                props[k.strip()] = v.strip()
    problems, notes = [], []

    device = props.get("ro.product.device", "")
    if device and device != "evergo":
        problems.append(f"ro.product.device={device!r}, expected 'evergo'")
    elif not device:
        notes.append("ro.product.device UNKNOWN (not collected)")

    fp = props.get("ro.build.fingerprint", "")
    if fp:
        # brand/product/device:release/id/incremental:type/tags
        head = fp.split(":", 1)[0].split("/")
        if len(head) == 3 and device and head[2] != device:
            problems.append(f"fingerprint device {head[2]!r} != {device!r}")
        rel = fp.split(":", 1)[1].split("/")[0] if ":" in fp else ""
        android = props.get("ro.build.version.release", "")
        if rel and android and rel != android:
            problems.append(f"fingerprint release {rel} != ro.build.version.release {android}")
    else:
        notes.append("ro.build.fingerprint UNKNOWN")

    slot = props.get("ro.boot.slot_suffix", "")
    if slot and slot not in ("_a", "_b"):
        problems.append(f"slot_suffix {slot!r} is not _a/_b")
    elif not slot:
        notes.append("slot UNKNOWN")

    panel = props.get("panel", "")
    if panel:
        key = panel.replace(",lcm", "")
        if key in PANELS:
            notes.append(f"panel={key} ({PANELS[key]})")
        else:
            problems.append(f"panel {panel!r} is not a known evergo k16a panel")
    else:
        notes.append("panel UNKNOWN (must confirm before choosing a build)")

    for n in notes:
        print("note:", n)
    if problems:
        print("FIRMWARE CHECK FAILED")
        for p in problems:
            print(" -", p)
        return 1
    print("FIRMWARE CHECK OK (no contradictions; UNKNOWNs above stay unknown)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
