# Codex Independent Review — 2026-12-27

## Verdict

**REQUEST_CHANGES — NOT ACCEPTED.** The delivered package is incomplete and internally inconsistent. Muse's self-test summaries cannot be accepted as review evidence.

## Executed checks

- `scripts/run-codex-review.ps1`: exit 1. Build script and three tests not found at `deliverables/scripts/`; manifest check failed.
- Direct Python tests from actual root `scripts/`:
  - `test-2604.py`: 6 passed.
  - `test-device.py`: 7 passed.
  - `test-presence.py`: 8 passed.
  - `test-progress-notify.py`: 11 passed.
  - `test-progress.py`: failed on Windows because `progress.py` imports Unix-only `fcntl`.
  - `test-report-progress.py`: failed on Windows because a source file is read without explicit UTF-8.
- Bash syntax of all root `.sh` files: 9 passed using Git Bash. Syntax passing does not establish functional correctness.
- Manifest audit: 107 entries, 105 unique paths; `scripts/report-progress.py` appears three times. 71 listed files are missing, 14 existing entries have wrong size/hash, and 70 actual files are unlisted.
- Server/local artifact check: 86 uploaded artifacts have local acknowledgements. The missing files were never uploaded, not lost by synchronization.

## Blocking findings

1. **Review entry cannot run.** It assumes `deliverables/scripts/`, while actual scripts are in `scripts/`. `MANIFEST.sha256` mixes both layouts.
2. **Source and review evidence absent.** No `source/`, `review/diffs/`, `review/screenshots/`, or `review/snapshots/` exists locally or in server artifacts, despite review documents and manifest listing them.
3. **MANIFEST is not trustworthy.** It has duplicate rows, 71 missing files, 14 size/hash mismatches, and 70 unlisted actual files.
4. **No flashable build artifact exists.** `build-ubuntu2604.sh` creates a rootfs tar.gz and optionally copies an externally supplied boot image. It does not produce ext4/raw userdata or boot/DTB/initramfs. A `.img.gz` tar archive is not a flashable userdata image.
5. **Build flow is incomplete/unverified.** It does not mount proc/dev/sys for chroot, does not establish ARM64 binfmt execution in a portable way, does not verify package versions, uses `--no-install-recommends` for the complete desktop, and has never run end-to-end.
6. **Windows local tools are broken.** `progress.py` imports `fcntl` and still declares project `evergo-ubuntu2204`; `report-progress.py` relies on default Windows GBK decoding.
7. **Legacy 22.04 paths remain active.** Root README begins with evergo-ubuntu2204; verify-rootfs checks 22.04/jammy; verify-artifacts requires ubuntu22.04 names; static-check checks jammy mapping; run-selftests and ci-offline still exercise 22.04.
8. **Review/status documents are stale and contradictory.** They say D: is unreachable and companion never ran, while D: is populated and the companion is running. README/STATUS are historical append-only narratives rather than a reliable current state.
9. **Device privacy needs stronger allowlisting.** `device-bridge.py` stores all `fastboot getvar all` keys except serial-name matching. Use an explicit allowlist and redact IMEI/MEID/MAC/device-unique fields.
10. **CI is inconsistent.** `build-ubuntu2604.yml` uploads only rootfs archive, no boot/DTB; `ci-offline.yml` still builds Ubuntu 22.04. 

## Required before re-review

- Rebuild one coherent final tree and generate a fresh manifest from it.
- Restore/upload all source, diffs, screenshots, snapshots and a real git bundle or commit record.
- Fix Windows/Linux portability and all 26.04 naming/checks.
- Make the build produce and verify real artifacts, or honestly limit current status to non-flashable rootfs prototype and remove claims of userdata/boot readiness.
- Make `scripts/run-codex-review.ps1` and `.sh` pass from a clean copy of the delivered tree.
- Update review documents to reflect actual local/server state and remove stale claims.

Do not mark any TASK accepted until these items are corrected and independently re-run.
