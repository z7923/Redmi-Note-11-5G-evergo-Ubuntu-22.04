#!/usr/bin/env python3
"""Synthetic tests for device-bridge.py parsers/redaction. Temp data only;
no device is contacted and nothing here is a real-device result."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "bridge", os.path.join(HERE, "device-bridge.py"))
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
passed = 0


def ok(name):
    global passed
    passed += 1
    print(f"ok {passed} - {name}")


# no device / unauthorized / offline / recovery / sideload / multiple
assert bridge.parse_adb_devices("List of devices attached\n\n") == []
ok("no device parses as empty")
devs = bridge.parse_adb_devices(
    "List of devices attached\nABC123\tunauthorized\nDEF456\toffline\n")
assert [d["state"] for d in devs] == ["unauthorized", "offline"]
assert all(d["serial_hash"].startswith("sha256:") for d in devs)
assert "ABC123" not in str(devs)
ok("unauthorized/offline states, serial hashed")
devs = bridge.parse_adb_devices(
    "List of devices attached\nS1\tdevice product:evergo model:2201116SG\n"
    "S2\trecovery\nS3\tsideload\n")
assert [d["state"] for d in devs] == ["device", "recovery", "sideload"]
assert len(devs) == 3
ok("adb/recovery/sideload + multiple devices")

# fastboot list + getvar (locked/unlocked, slot, sizes, serial hashed)
devs = bridge.parse_fastboot_devices("XYZ789\tfastboot\n")
assert devs[0]["state"] == "fastboot" and "XYZ789" not in str(devs)
gv = bridge.parse_getvar(
    "(bootloader) product: evergo\n(bootloader) current-slot: b\n"
    "(bootloader) unlocked: no\n(bootloader) partition-size:boot: 0x4000000\n"
    "(bootloader) serialno: XYZ789\nfinished. total time: 0.1s\n")
assert gv["product"] == "evergo" and gv["current-slot"] == "b"
assert gv["unlocked"] == "no" and "serialno" not in gv
gv2 = bridge.parse_getvar("(bootloader) unlocked: yes\n(bootloader) current-slot: a\n")
assert gv2["unlocked"] == "yes" and gv2["current-slot"] == "a"
ok("fastboot getvar locked/unlocked + A/B slot, serial hashed")

# getprop filtering: keep identity/build, drop sensitive + unknown noise
props = bridge.parse_getprop(
    "[ro.product.device]: [evergo]\n[ro.build.version.release]: [14]\n"
    "[ro.boot.slot_suffix]: [_b]\n[ro.serialno]: [SECRET1]\n"
    "[persist.radio.imei]: [123456789012345]\n[net.hostname]: [x]\n"
    "[ro.soc.model]: [MT6833]\n[unknown.prop]: [y]\n")
assert props["ro.product.device"] == "evergo"
assert props["ro.soc.model"] == "MT6833"
blob = str(props)
assert "SECRET1" not in blob and "123456789012345" not in blob
assert "unknown.prop" not in props
ok("getprop keeps identity, drops serial/IMEI/unknown")

# panel clue both ways + unknown stays unknown
assert bridge.panel_clue("... k16a_36_02_0a_vdo,lcm ...") == "tianma"
assert bridge.panel_clue("... k16a_42_02_0b_vdo,lcm ...") == "csot"
assert bridge.panel_clue("no clue here") == "unknown"
ok("panel clue tianma/csot/unknown")

# snapshot in this environment: honest none (no tools/device faked)
snap = bridge.snapshot()
assert snap["mode"] in ("none", "multiple", "adb", "fastboot",
                        "unauthorized", "offline", "recovery", "sideload")
if not snap["tools"]["adb"] and not snap["tools"]["fastboot"]:
    assert snap["mode"] == "none" and snap["devices"] == [] and snap["errors"]
ok("snapshot never fakes a device")

print(f"ALL DEVICE TESTS PASSED ({passed})")
