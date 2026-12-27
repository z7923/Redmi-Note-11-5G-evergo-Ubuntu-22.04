#!/usr/bin/env bash
# evergo Ubuntu 22.04 desktop build wrapper.
# Runs on an Ubuntu 24.04 x86_64 host or GitHub Actions runner.
# PANEL is mandatory: k16a_36_02_0a_vdo,lcm (Tianma) or
# k16a_42_02_0b_vdo,lcm (CSOT). No default, on purpose.
set -euo pipefail

BUILDER_REPO="${BUILDER_REPO:-https://github.com/Evergo-Mainline/evergo-distro-builder.git}"
BUILDER_COMMIT="${BUILDER_COMMIT:-0017a21e5951afabd482cdc1af6d1ef393f6adb5}"
PATCH_FILE="${PATCH_FILE:-$PWD/patches/0001-ubuntu2204-jammy-panel-explicit.patch}"
WORK_DIR="${WORK_DIR:-$PWD/work}"
LOG_DIR="${LOG_DIR:-$PWD/logs}"
mkdir -p "$WORK_DIR" "$LOG_DIR"
LOG="$LOG_DIR/build-$(date +%Y%m%d-%H%M%S).log"

case "${PANEL:-}" in
  k16a_36_02_0a_vdo,lcm) PANEL_NAME=tianma ;;
  k16a_42_02_0b_vdo,lcm) PANEL_NAME=csot ;;
  *) echo "PANEL is required (Tianma k16a_36_02_0a_vdo,lcm / CSOT k16a_42_02_0b_vdo,lcm)" >&2; exit 2 ;;
esac

for tool in git curl python3 qemu-aarch64-static aarch64-linux-gnu-gcc mke2fs img2simg; do
  command -v "$tool" >/dev/null || { echo "missing dependency: $tool (see docs/build-ubuntu2204.md)" >&2; exit 1; }
done
[ -f "$PATCH_FILE" ] || { echo "patch not found: $PATCH_FILE" >&2; exit 1; }

SRC="$WORK_DIR/evergo-distro-builder"
if [ ! -d "$SRC/.git" ]; then
  git clone "$BUILDER_REPO" "$SRC"
fi
git -C "$SRC" fetch --depth 1 origin "$BUILDER_COMMIT"
git -C "$SRC" checkout --detach "$BUILDER_COMMIT"
git -C "$SRC" checkout -- .   # drop any previous patch application
git -C "$SRC" apply --check "$PATCH_FILE"
git -C "$SRC" apply "$PATCH_FILE"
echo "builder pinned at $BUILDER_COMMIT + patch 0001 (panel=$PANEL_NAME)"

cd "$SRC"
set +e
DISTRO=ubuntu EDITION=desktop RAM_GIB=8 UBUNTU_VERSION=22.04 \
  PANEL="$PANEL" BOOT_IMG="${BOOT_IMG:-}" \
  ./build.sh 2>&1 | tee "$LOG"
rc=${PIPESTATUS[0]}
set -e
echo "---- error summary (full log: $LOG) ----"
grep -c -iE 'error|failed|!!' "$LOG" | xargs echo "error-ish lines:"
grep -iE 'error|failed|!!' "$LOG" | head -20 || true
[ "$rc" = 0 ] || { echo "BUILD FAILED rc=$rc" >&2; exit "$rc"; }

PREFIX="evergo-ubuntu22.04-desktop-8gib-$PANEL_NAME"
for f in "out/$PREFIX-boot.img" "out/$PREFIX-userdata.simg" out/SHA256SUMS; do
  [ -f "$f" ] || { echo "expected artifact missing: $f" >&2; exit 1; }
  ls -l "$f"
done
( cd out && sha256sum -c SHA256SUMS )
echo "OK: $PREFIX (record sizes + SHA256 in the space build log)"