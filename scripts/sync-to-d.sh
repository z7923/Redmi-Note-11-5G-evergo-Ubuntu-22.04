#!/usr/bin/env bash
# Merge this review package into /mnt/d/AndroidUbuntu26ReBuild (WSL).
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DST="/mnt/d/AndroidUbuntu26ReBuild"
mkdir -p "$DST"
cp -a "$SRC"/. "$DST"/
echo "Synced review package to $DST (merge only, nothing deleted)."
echo "Then run: bash $DST/scripts/run-codex-review.sh"
