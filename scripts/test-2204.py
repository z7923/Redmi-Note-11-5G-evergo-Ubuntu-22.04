#!/usr/bin/env python3
"""Assertions that the active target is Ubuntu 22.04/jammy/GNOME 42.

These are static contract checks only. They do not claim that an image was
built, booted, or validated on a phone.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
script = open(os.path.join(HERE, "build-ubuntu2204.sh"), encoding="utf-8").read()
verify = open(os.path.join(HERE, "verify-rootfs.sh"), encoding="utf-8").read()
passed = 0


def ok(name):
    global passed
    passed += 1
    print(f"ok {passed} - {name}")


assert 'UBUNTU_VERSION="${UBUNTU_VERSION:-22.04}"' in script
assert 'CODENAME="${CODENAME:-jammy}"' in script
assert 'EDITION="${EDITION:-desktop}"' in script
assert 'RAM_GIB="${RAM_GIB:-8}"' in script
assert 'BASE_POINT="${BASE_POINT:-22.04.5}"' in script
ok("defaults resolve to Ubuntu 22.04.5/jammy/desktop/8GiB")

assert "cdimage.ubuntu.com/ubuntu-base/releases/" in script
assert "ports.ubuntu.com/ubuntu-ports" in script
assert "SHA256SUMS" in script and "sha256sum -c" in script
ok("official Ubuntu Base and jammy ports sources with checksum verification")

assert "ubuntu-desktop" in script and "gdm3" in script and "gnome-shell" in script
assert "pipewire" in script and "ibus-libpinyin" in script
assert "fonts-noto-cjk" in script and "language-pack-zh-hans" in script
ok("complete GNOME 42 desktop package set")

assert "k16a_36_02_0a_vdo,lcm" in script and "k16a_42_02_0b_vdo,lcm" in script
assert 'PANEL="${PANEL:-}"' in script
ok("panel is explicit (Tianma/CSOT), with no guessed default")

assert "rootfs-ubuntu2204-desktop-" in script
assert "userdata-ubuntu2204-desktop-" in script
assert "initramfs-ubuntu2204-desktop-" in script
assert "boot-ubuntu2204-desktop-" in script
assert "os_version=22.04" in script and "codename=jammy" in script
assert "systemd_version=" in script
assert "gnome_shell_version=" in script and "ubuntu_base_sha256=" in script
assert "boot_avb_signed=false" in script
ok("artifact names and manifest target 22.04/jammy and record key versions")

assert 'USERDATA_LABEL="evergo-ubuntu"' in script
assert "mke2fs -t ext4" in script and "img2simg" in script
assert "none,ext_attr,resize_inode,dir_index,filetype,extent" in script
assert "orphan_file" in script
assert 'verify-rootfs.sh' in script
ok("userdata uses conservative 4.14-compatible ext4 features")

assert 'VERSION_ID="22.04"' in verify and "systemd 249" in verify
assert "gnome-shell 42" in verify.lower() or "GNOME Shell 42" in verify
assert "jammy" in verify and "resolute" in verify
ok("rootfs verifier rejects wrong distro/systemd/GNOME versions")

for bad in ("resolute", "ubuntu2604", "26.04"):
    for line in script.splitlines():
        if bad.lower() in line.lower():
            assert "legacy" in line.lower() or "error" in line.lower(), line
ok("no Ubuntu 26.04 default or recommended active path remains")

print(f"ALL 2204 TESTS PASSED ({passed})")
