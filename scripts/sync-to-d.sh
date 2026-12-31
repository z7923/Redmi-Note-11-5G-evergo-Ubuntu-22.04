#!/usr/bin/env bash
# Merge this review package into /mnt/d/Redmi-Note-11-5G-evergo-Ubuntu-22.04 (WSL).
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DST="/mnt/d/Redmi-Note-11-5G-evergo-Ubuntu-22.04"
mkdir -p "$DST"
cp -a "$SRC"/. "$DST"/
echo "Synced review package to $DST (merge only, nothing deleted)."
echo "Then run: bash $DST/scripts/run-codex-review.sh"
