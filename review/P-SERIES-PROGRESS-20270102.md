# P-series boot-chain progress (2027-01-02)

Target: Redmi Note 11 5G `evergo` (MT6833P / Dimensity 810), Ubuntu 22.04
jammy + GNOME 42 + OEM 4.14.186 kernel. Real-device acceptance remains 0%.

## Verified hardware findings

- P0 fixed the early `mtk_pll_prepare` Systracker/DEVMPU crash.
- Kernel command line currently blacklists `mtk_spk_get_type.cfi_jt` and
  `VowDrv_mod_init` as diagnostic bypasses. Audio/SCP restore is still pending.
- P16 introduced a static `wait-udev` busy loop for `/sys/class/block/sdc58`,
  avoiding the non-waking sleep path.
- P26 (immediate sysrq crash at `/init.sh` entry) proved the rebuilt initramfs
  actually executes userspace init.
- P29 proved the old ramdisk had no `/evergo-tools/bin/mknod` symlink. Creating
  nodes through `busybox mknod` fixed the silent failures.
- The stock DTB `/ufshci@11270000` node enables:
  - `mediatek,auto-hibern8-timer = 10 ms`
  - `mediatek,rpm-enable = 1`
  - `mediatek,rpm-autosuspend-delay = 2000 ms`
  Disabling these three settings in the diagnostic DTB made raw writes to the
  verified all-zero `countrycode` partition reproducible.

## Android fallback chain

- P37 captured Android init kmsg and showed first-stage originally aborted
  because `/proc` and `/sys` were already mounted (`Device or resource busy`).
- P38 unmounted `/proc` and `/sys` before launching init.
- P40 used `unshare(CLONE_NEWPID)` so Android init sees itself as PID 1 while
  the supervisor remains alive outside that namespace.
- P41 added `first_stage_ramdisk/dev/pts`, `first_stage_ramdisk/proc`, and
  `first_stage_ramdisk/sys`. Android first-stage then completed:
  - `init first stage started!`
  - `Switching root to '/first_stage_ramdisk'`
  - mounted `/metadata`
  - created logical partition `product_a` on `/dev/block/dm-0`
  - skipped zero-length `product_b`
- The fallback still stops shortly after logical-partition creation; the tail
  of the failure log has not yet been captured.

## Current diagnostic channel

- P44 added a USB ACM gadget (`/dev/ttyGS0`) so the supervisor can stream
  `/dev/kmsg` to the PC without writing UFS while Android init is mounting.
- P45 localized gadget setup failure to `step=link_acm`; the relative configfs
  symlink target was resolved from `/` instead of the gadget directory.
- P46 changes the target to the absolute configfs path. The image was built and
  flashed, but the phone went offline before its `countrycode` trace was read.
- Current diagnostic boot image SHA256:
  `69b1c8adccae985b13624e5f01c6128c640f9f9f8c2ff2c36fba47d165a11cc4`

## Current phone state

- `boot_a` and `boot_b` contain the P46 diagnostic image.
- Stock boot backups are intact; userdata, modem, NVRAM, TEE and partition maps
  were not modified by the P-series diagnostics.
- Recovery image remains available at
  `D:\AndroidUbuntu26ReBuild\release\twrp-evergo-3.7.1_12-rainbow-20261231\twrp-evergo-3.7.1_12-rainbow-boot.img`.

## Not completed

- Android fallback stability.
- Ubuntu rootfs deployment to userdata, `switch_root`, systemd and GNOME boot.
- Display, touch, audio, Wi-Fi/BT, 5G/RIL, camera, sensors, TEE and charging.
- Removal of diagnostic blacklists, DTB workarounds, tracing hooks and USB ACM
  code from the final image.
