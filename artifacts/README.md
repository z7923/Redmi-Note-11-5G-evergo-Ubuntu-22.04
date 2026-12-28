# artifacts

当前目标：**Ubuntu 22.04 LTS jammy / GNOME 42**。

## GitHub Actions 真实产物（run 52339966993，双面板 success）

- Tianma：
  - `rootfs-ubuntu2204-desktop-8gib-tianma.tar.gz`，1,083,790,565 字节，SHA256 `7ea32c7246c72582442e7c97930974e74961ee212974184e212d18b91654213d`
  - `userdata-ubuntu2204-desktop-8gib-tianma.simg`，3,249,823,732 字节，SHA256 `4ed670c2f83d2a22ad0f56586610583cf4ec31a27dae3a1434d31e30f17f7a65`
  - `initramfs-ubuntu2204-desktop-tianma.cpio.gz`，2,355,361 字节，SHA256 `e657f772c3e425b6c3fdba7db00413fb6fa8c32cfb3ea9d9a52c7f71bc81821a`
- CSOT：
  - `rootfs-ubuntu2204-desktop-8gib-csot.tar.gz`，1,083,775,958 字节，SHA256 `d361ac316f1281891bb38e67e356dfc7f9b11066271cd964894d0b6f5dcad48f`
  - `userdata-ubuntu2204-desktop-8gib-csot.simg`，3,249,827,828 字节，SHA256 `c02fc8728dbdb8305ce7afb9cde996c42f988a53f3618e4d185580789b1e14c9`
  - `initramfs-ubuntu2204-desktop-csot.cpio.gz`，2,355,352 字节，SHA256 `fda4ad942d69dc52554de5b82d1d724d1472858d7405c50ce04ec8cdfafcdcb7`
- 两个 job 的 rootfs 校验均为 `systemd 249.11-0ubuntu3.23`、`GNOME Shell 42.9-0ubuntu2.5`。

## 本机已生成的混合 boot 候选（未刷写）

目录：`artifacts/ubuntu2204-hybrid-local-52339966993/`。

- `ramdisk-ubuntu2204-hybrid-tianma.cpio.gz`：24,038,123 字节，SHA256 `e89572ebee03d010bd36affd492de5b8ddd410b70865b9bba25a9d52003aa55f`。
- `boot-ubuntu2204-desktop-8gib-tianma-unsigned.img`：134,217,728 字节，SHA256 `606db1d9734d34797129b73d6ea8880761e51848dd7a0e1db3588a611bae2c19`。
- `VERIFY-RESULT.json`：OEM ramdisk 990 个非 init 条目全部保留、`/system/bin/init` 不变、OEM init 保留为 `/init.android`、e2fsck/resize2fs 动态库闭包完整、AVB NONE 摘要通过。
- 这是 **解锁设备的未签名实验候选**，仅可作为后续受控真机验证输入；尚未写入手机，真机验收 0%。

## 状态口径

- 22.04 rootfs/userdata/initramfs：GitHub 上已有真实产物。
- 混合 boot 候选：本机已生成并离线校验，未刷写。
- 完整 Ubuntu 桌面启动、显示/触摸/GPU/Wi-Fi/音频、Halium/基带/相机：均未验证。
