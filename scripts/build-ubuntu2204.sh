#!/usr/bin/env bash
# evergo Ubuntu 22.04 LTS (jammy) + GNOME 42 desktop build.
# Current target: Ubuntu 22.04 LTS. Ubuntu 26.04 is archived under legacy/ubuntu2604.
# Requires: Ubuntu 24.04+ build host or GitHub Actions; native aarch64, or
# qemu-aarch64-static on x86_64. Needs network to cdimage/ports.ubuntu.com.
# PANEL is mandatory (no default): Tianma k16a_36_02_0a_vdo,lcm or
# CSOT k16a_42_02_0b_vdo,lcm. This script never flashes a phone.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "error: need root/sudo for chroot mounts" >&2; exit 2; }
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# 构建脚本待 Linux 实跑验证；产物 rootfs tar 为 non-flashable，boot=NONE 除非 BOOT_SRC 校验通过

UBUNTU_VERSION="${UBUNTU_VERSION:-22.04}"
CODENAME="${CODENAME:-jammy}"
EDITION="${EDITION:-desktop}"
RAM_GIB="${RAM_GIB:-8}"
ROOTFS_IMG_MB="${ROOTFS_IMG_MB:-8192}"
USERDATA_LABEL="evergo-ubuntu"
PANEL="${PANEL:-}"
BASE_POINT="${BASE_POINT:-22.04.5}"
BASE_URL="https://cdimage.ubuntu.com/ubuntu-base/releases/${UBUNTU_VERSION}/release"
BASE_FILE="ubuntu-base-${BASE_POINT}-base-arm64.tar.gz"
# The minimal base rootfs does not yet contain a CA bundle. Bootstrap over
# official HTTP; APT still verifies signed repository metadata, then installs
# ca-certificates as part of the desktop dependency set.
PORTS_URL="http://ports.ubuntu.com/ubuntu-ports"

if [ "$UBUNTU_VERSION" != "22.04" ] || [ "$CODENAME" != "jammy" ]; then
  echo "error: current target is Ubuntu 22.04/jammy only (got $UBUNTU_VERSION/$CODENAME)" >&2
  echo "Ubuntu 26.04 is archived under legacy/ubuntu2604" >&2
  exit 2
fi
case "$PANEL" in
  "k16a_36_02_0a_vdo,lcm") PANEL_NAME=tianma ;;
  "k16a_42_02_0b_vdo,lcm") PANEL_NAME=csot ;;
  *) echo "error: PANEL must be explicitly k16a_36_02_0a_vdo,lcm (Tianma) or k16a_42_02_0b_vdo,lcm (CSOT)" >&2; exit 2 ;;
esac
for tool in curl sha256sum mke2fs e2fsck resize2fs img2simg cpio readelf; do
  command -v "$tool" >/dev/null || { echo "error: missing $tool (install qemu-user-static etc.)" >&2; exit 3; }
done
HOST_ARCH="$(uname -m)"
case "$HOST_ARCH" in
  aarch64|arm64) NEED_QEMU=0 ;;
  x86_64) NEED_QEMU=1; command -v qemu-aarch64-static >/dev/null || { echo "error: x86_64 host needs qemu-aarch64-static" >&2; exit 3; } ;;
  *) echo "error: unsupported build host architecture $HOST_ARCH" >&2; exit 3 ;;
esac

WORK="${WORK:-$PWD/build-ubuntu2204-$PANEL_NAME}"
if [ -n "${STOCK_BOOT_IMG:-}" ]; then
  [ -f "$STOCK_BOOT_IMG" ] || { echo "error: STOCK_BOOT_IMG not found: $STOCK_BOOT_IMG" >&2; exit 3; }
  STOCK_BOOT_IMG="$(cd "$(dirname "$STOCK_BOOT_IMG")" && pwd)/$(basename "$STOCK_BOOT_IMG")"
fi
mkdir -p "$WORK" artifacts logs
WORK="$(cd "$WORK" && pwd)"
cd "$WORK"
BUILD_ROOT="$WORK/rootfs"
cleanup() {
  for m in dev/pts dev proc sys run; do
    if mountpoint -q "$BUILD_ROOT/$m" 2>/dev/null; then umount -l "$BUILD_ROOT/$m" || true; fi
  done
}
trap cleanup EXIT

echo "== download official Ubuntu Base $BASE_POINT arm64 =="
curl -fLO "$BASE_URL/$BASE_FILE"
curl -fsSL "$BASE_URL/SHA256SUMS" -o SHA256SUMS
grep " \*$BASE_FILE\$" SHA256SUMS | sha256sum -c -
BASE_SHA256="$(sha256sum "$BASE_FILE" | cut -d' ' -f1)"

echo "== unpack rootfs =="
mkdir -p rootfs
tar -xzf "$BASE_FILE" -C rootfs
if [ "$NEED_QEMU" = 1 ]; then cp /usr/bin/qemu-aarch64-static rootfs/usr/bin/; fi
mkdir -p "$BUILD_ROOT/dev" "$BUILD_ROOT/dev/pts" "$BUILD_ROOT/proc" "$BUILD_ROOT/sys" "$BUILD_ROOT/run"
mount --bind /dev "$BUILD_ROOT/dev"
mount --bind /dev/pts "$BUILD_ROOT/dev/pts"
mount -t proc proc "$BUILD_ROOT/proc"
mount --bind /sys "$BUILD_ROOT/sys"
mount --bind /run "$BUILD_ROOT/run"
rm -f "$BUILD_ROOT/etc/resolv.conf"
cp --remove-destination /etc/resolv.conf "$BUILD_ROOT/etc/resolv.conf" 2>/dev/null || printf 'nameserver 1.1.1.1\nnameserver 8.8.8.8\n' > "$BUILD_ROOT/etc/resolv.conf"
chroot "$BUILD_ROOT" /bin/true || { echo "error: ARM64 binfmt/QEMU not executable; install qemu-user-static and register binfmt" >&2; exit 3; }
cat > rootfs/etc/apt/sources.list.d/ubuntu.sources <<EOF
Types: deb
URIs: $PORTS_URL
Suites: $CODENAME $CODENAME-updates $CODENAME-security
Components: main restricted universe multiverse
Architectures: arm64
EOF

echo "== install complete GNOME desktop (22.04 packages) =="
# Package set resolved from Ubuntu 22.04 jammy arm64 repositories:
# ubuntu-desktop, GNOME 42, gdm3, pipewire, snapd, ibus-libpinyin,
# language-pack-zh-hans from jammy/jammy-updates/jammy-security.
chroot rootfs /bin/bash -euo pipefail <<'CHROOT'
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y  \
  ubuntu-desktop gdm3 gnome-shell pipewire wireplumber \
  locales language-pack-zh-hans fonts-noto-cjk ibus-libpinyin \
  network-manager openssh-server sudo busybox-static e2fsprogs
systemctl enable gdm NetworkManager ssh || true
locale-gen zh_CN.UTF-8 >/dev/null
printf 'LANG=zh_CN.UTF-8\nLC_ALL=zh_CN.UTF-8\n' > /etc/default/locale
cat > /etc/fstab <<'FSTAB'
LABEL=evergo-ubuntu / ext4 noatime,errors=remount-ro 0 1
FSTAB
apt-get clean
CHROOT
# shellcheck disable=SC2016 # ${Version} is dpkg-query's format, not shell expansion.
GNOME_VERSION="$(chroot rootfs dpkg-query -W -f='${Version}' gnome-shell 2>/dev/null || echo unknown)"
# shellcheck disable=SC2016 # dpkg-query format string is intentionally literal.
SYSTEMD_VERSION="$(chroot rootfs dpkg-query -W -f='${Version}' systemd 2>/dev/null || echo unknown)"

BOOT_IMG="boot-ubuntu2204-desktop-${RAM_GIB}gib-${PANEL_NAME}-unsigned.img"
USERDATA_IMG="userdata-ubuntu2204-desktop-${RAM_GIB}gib-${PANEL_NAME}.simg"
INITRAMFS_GZ="initramfs-ubuntu2204-desktop-${PANEL_NAME}.cpio.gz"
ROOTFS_ARCHIVE="rootfs-ubuntu2204-desktop-${RAM_GIB}gib-${PANEL_NAME}.tar.gz"
rm -f "$BUILD_ROOT/usr/bin/qemu-aarch64-static" "$BUILD_ROOT/etc/resolv.conf"
# Never package mounted host pseudo-filesystems. Unmount before verification
# and tar; the EXIT trap remains as a failure-path safety net.
cleanup
trap - EXIT
bash "$SCRIPT_DIR/verify-rootfs.sh" "$BUILD_ROOT"
echo "== pack rootfs (non-flashable tar.gz) =="
tar -C rootfs -czf "$ROOTFS_ARCHIVE" .

echo "== build Ubuntu userdata ext4 and Android sparse image =="
USERDATA_RAW="$WORK/userdata.ext4"
rm -f "$USERDATA_RAW" "$USERDATA_IMG"
truncate -s "${ROOTFS_IMG_MB}M" "$USERDATA_RAW"
# Use only features supported by the OEM 4.14 kernel. In particular, do not
# inherit orphan_file/metadata_csum/64bit defaults from a newer e2fsprogs.
mke2fs -t ext4 -F -L "$USERDATA_LABEL" -m 1 -q \
  -O none,ext_attr,resize_inode,dir_index,filetype,extent,sparse_super,large_file,huge_file,dir_nlink,extra_isize,flex_bg \
  -d "$BUILD_ROOT" "$USERDATA_RAW"
E2FS_RC=0
e2fsck -fp "$USERDATA_RAW" >/dev/null 2>&1 || E2FS_RC=$?
[ "$E2FS_RC" -le 1 ] || { echo "error: e2fsck failed with $E2FS_RC" >&2; exit 4; }
img2simg "$USERDATA_RAW" "$USERDATA_IMG"
rm -f "$USERDATA_RAW"

echo "== build Ubuntu initramfs =="
bash "$SCRIPT_DIR/build-initramfs.sh" "$BUILD_ROOT" "$INITRAMFS_GZ" "$WORK"
[ -s "$INITRAMFS_GZ" ] || { echo "error: initramfs artifact missing: $INITRAMFS_GZ" >&2; exit 4; }

HYBRID_RAMDISK="ramdisk-ubuntu2204-hybrid-${PANEL_NAME}.cpio.gz"
if [ -n "${STOCK_BOOT_IMG:-}" ] && [ -f "$STOCK_BOOT_IMG" ]; then
  echo "== build complete-OEM-ramdisk hybrid boot candidate =="
  PANEL_NAME="$PANEL_NAME" RAM_GIB="$RAM_GIB" \
    bash "$SCRIPT_DIR/build-hybrid-boot.sh" "$BUILD_ROOT" "$STOCK_BOOT_IMG" "$PWD" "$WORK/hybrid-boot"
else
  echo "note: STOCK_BOOT_IMG not provided; hybrid boot candidate not generated" >&2
fi

echo "== manifest =="
{
  echo "os_version=22.04"
  echo "codename=jammy"
  echo "edition=$EDITION"
  echo "desktop_environment=GNOME"
  echo "gnome_shell_version=$GNOME_VERSION"
  echo "systemd_version=$SYSTEMD_VERSION"
  echo "ubuntu_base_file=$BASE_FILE"
  echo "ubuntu_base_sha256=$BASE_SHA256"
  echo "kernel_commit=${KERNEL_COMMIT:-unknown}"
  echo "panel=$PANEL"
  echo "panel_name=$PANEL_NAME"
  echo "ram_gib=$RAM_GIB"
  echo "rootfs_image_mb=$ROOTFS_IMG_MB"
  echo "userdata_label=$USERDATA_LABEL"
  echo "boot_avb_signed=false"
  echo "boot_requires_unlocked_device=true"
  [ -n "${STOCK_BOOT_IMG:-}" ] && [ -f "$STOCK_BOOT_IMG" ] && echo "stock_boot_sha256=$(sha256sum "$STOCK_BOOT_IMG" | cut -d' ' -f1)"
  for f in "$BOOT_IMG" "$HYBRID_RAMDISK" "$INITRAMFS_GZ" "$ROOTFS_ARCHIVE" "$USERDATA_IMG"; do
    [ -f "$f" ] && echo "artifact=$f sha256=$(sha256sum "$f" | cut -d' ' -f1) size=$(stat -c%s "$f")"
  done
} | tee "manifest-ubuntu2204-desktop-${RAM_GIB}gib-${PANEL_NAME}.txt"
echo "done: $ROOTFS_ARCHIVE (flashing is a separate, gated, manual step)"

