#!/usr/bin/env python3
"""Assertions that the project default target stays Ubuntu 26.04/resolute
/GNOME 50 and never regresses to Jammy defaults. Reads the build script
next to this file; synthetic/static only, not a build or device result."""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
script = open(os.path.join(HERE, "build-ubuntu2604.sh"), encoding="utf-8").read()
passed = 0


def ok(name):
    global passed
    passed += 1
    print(f"ok {passed} - {name}")


assert 'UBUNTU_VERSION="${UBUNTU_VERSION:-26.04}"' in script
assert 'CODENAME="${CODENAME:-resolute}"' in script
assert 'EDITION="${EDITION:-desktop}"' in script
assert 'RAM_GIB="${RAM_GIB:-8}"' in script
ok("defaults resolve to 26.04/resolute/desktop/8GiB")

assert "cdimage.ubuntu.com/ubuntu-base/releases/" in script
assert "ports.ubuntu.com/ubuntu-ports" in script
assert "SHA256SUMS" in script and "sha256sum -c" in script
ok("official 26.04 base + ports sources with checksum verification")

assert "ubuntu-desktop" in script and "gdm3" in script
assert "pipewire" in script and "ibus-libpinyin" in script
assert "fonts-noto-cjk" in script
ok("complete GNOME desktop package set for 26.04")

assert "k16a_36_02_0a_vdo,lcm" in script and "k16a_42_02_0b_vdo,lcm" in script
assert 'PANEL="${PANEL:-}"' in script  # explicit, no guessed default
ok("panel explicit Tianma/CSOT, no default")

assert "boot-ubuntu2604-desktop-" in script
assert "rootfs-ubuntu2604-desktop-" in script
assert "userdata-ubuntu2604-desktop-" in script
assert "initramfs-ubuntu2604-desktop-" in script
assert "boot_avb_signed=false" in script
assert "-unsigned.img" in script
assert "os_version=26.04" in script and "codename=resolute" in script
assert "gnome_shell_version=" in script and "ubuntu_base_sha256=" in script
ok("artifact names and manifest carry rootfs/userdata/initramfs/unsigned boot")

assert 'USERDATA_LABEL="evergo-ubuntu"' in script
assert "mke2fs -t ext4" in script and "img2simg" in script
assert "none,ext_attr,resize_inode,dir_index,filetype,extent" in script
assert "orphan_file" in script
assert 'build-initramfs.sh' in script and '[ -s "$INITRAMFS_GZ" ]' in script
ok("userdata uses 4.14-compatible conservative ext4 features")

# Jammy must not be a default/recommended path in the current script.
for bad in ("jammy", "22.04", "ubuntu2204"):
    for line in script.splitlines():
        if bad in line.lower():
            assert "legacy" in line.lower() or "error" in line.lower(), line
ok("no Jammy/22.04 default or recommended path (legacy mentions only)")

print(f"ALL 2604 TESTS PASSED ({passed})")
