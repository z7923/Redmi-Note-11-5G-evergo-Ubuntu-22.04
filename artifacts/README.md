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

## 当前最佳离线候选（尚未刷机）

目录：`artifacts/ubuntu2204-kernel-4.14.186-rebuild-20261229/`

- 内核 release：`4.14.186-perf-g75f5627fcaea`，与原厂一致。
- 内核能力：已启用 `DEVTMPFS`、`FHANDLE`、`AUTOFS4_FS`、`USER_NS`、`CGROUP_DEVICE`、`CGROUP_PIDS`。
- `Image`：34,007,048 字节，SHA256 `72eacc9604e3b8fb20987e7d4fa8c20adbe40fe6767756a5088856732a76d1b6`
- `Image.gz`：11,804,662 字节，SHA256 `e9adfa5cd6249424bd0c213984106afe7a74db787483dad3e994720e33d48fdb`
- `ramdisk-ubuntu2204-kernel-rebuild-tianma.cpio.gz`：24,039,187 字节，SHA256 `b866036736db66d2c32fafb2fa9faa9459b148698769cb1b5293f632435df6e2`
- `boot-ubuntu2204-kernel-4.14.186-tianma-unsigned.img`：134,217,728 字节，SHA256 `5cc11fb0842a39b40651d213fd494ab87d033586f969750420074883960535b0`
- `runtime-bundle/`：新 boot + 已验证 8 GiB Ubuntu userdata + `runtime-bundle.json`。
- AVB：algorithm NONE，`avb_signed=false`，仅解锁设备可用。
- 原厂 10 个 vendor 模块离线 ABI 校验：vermagic 全匹配，1133 个 vmlinux 导入符号 CRC 全匹配，0 未解析符号。
- 完整报告：`review/KERNEL-4.14-REBUILD-20261229.md`。

历史目录 `artifacts/ubuntu2204-hybrid-local-52339966993/` 与 `ubuntu2204-runtime-bundle-52339966993/` 仅作历史对照；其中的旧内核在完整 Ubuntu 启动测试中发生过循环，不能作为当前可刷候选。

## 状态口径

- 22.04 rootfs/userdata/initramfs：GitHub 上已有真实产物。
- 新内核与 boot：已离线生成并完成哈希、配置、AVB 和 vendor 模块 ABI 校验；**未刷写，未做 BootOnly，真机验收 0%**。
- 完整 Ubuntu 桌面启动、显示/触摸/GPU/Wi-Fi/音频、Halium/基带/相机：均未验证。

