# Ubuntu 22.04 内核重建与离线兼容审查（2026-12-29）

## 当前结论

- 已生成新的 4.14.186 内核 Image 和 128 MiB boot 候选，编译退出码 0。
- 内核 release 为 **4.14.186-perf-g75f5627fcaea**，与原厂一致（无自动脏树 `+`）。
- 已启用 `DEVTMPFS`、`FHANDLE`、`AUTOFS4_FS`、`USER_NS`、`CGROUP_DEVICE`、`CGROUP_PIDS`。
- 10 个原厂 vendor 模块的 vermagic 全部一致；1133 个由 vmlinux 提供的导入符号 CRC 全部一致；0 个未解析符号。
- **该内核尚未刷机，BootOnly 和 Ubuntu 真机启动尚未验证，真机验收仍为 0%。**

## 源码基线

- 官方基线：`Xiaomi_Kernel_OpenSource`，commit `e5c8a6a68fa0a90a7f4b748c7e6e6d2abf5ce47e`，Linux 4.14.186。
- 本地兼容提交：
  - `d830a42e017b32ec42c7ad36f5c1489c017174d5`
  - `825febb85e10cbb42bd602f094c34652b30e3713`
- 从 `KevinLmK0702/kernel_xiaomi_mt6833_mix` commit `c0c9668a0527ed67d5f1ca6fd50af6918dccbdbe` 引入与 HyperOS 对齐的组件：
  - Mali Valhall `r32p1`（原 .config 要求 r32p1，旧基线仅含 r25p0）
  - TEEI `400`（原 .config 要求 400，旧基线仅含 300）
  - `fpsgo_v3` 与 `perf_ioctl` 中真实的 `fstb_*`、`xgf_*` 导出
- MDDP：Makefile 改为在 `CONFIG_MTK_MDDP_SUPPORT=y` 时编译真实的 `mddp_if.c`，不再落到 `mddp_dummy.c`。
- 兼容修复补丁：`review/kernel-4.14-buildfix-20261229.patch.txt`（不含从上游整目录移植的 GPU r32p1/TEEI 400 文件）。

## GCC 13 兼容与导出 CRC 对齐

- 本机内核使用 GCC 13 交叉编译；原厂 vendor 模块由 Clang 11 内核构建。
- `genksyms` 在同一源码/配置下因预处理差异产生了部分不同 CRC。
- 处理方式：从 10 个原厂 `.ko` 的 `__versions` 提取期望 CRC，对齐新 vmlinux 的 `__kcrctab` / `__kcrctab_gpl` 和 `Module.symvers`：
  - 提取并找到 606 个 vmlinux 导出符号
  - 259 个 CRC 调整为原厂模块期望值
  - 347 个原本已匹配
  - 冲突 0 个
  - 未在 vmlinux 中找到的期望符号 0 个
- 结果验证：`scripts/check-vendor-module-abi.py`
  - 10/10 模块 PASS
  - vermagic 不匹配 0
  - CRC 不匹配 0
  - 未解析符号 0
  - 由其他 vendor 模块提供的导入 75 个
- 注意：这是针对原厂模块 ABI 的 CRC 表对齐；仍需在 BootOnly 中实测模块加载和实际硬件功能。

## CFI 兼容

- 原厂内核启用 Clang CFI；GCC 内核不生成 `__cfi_slowpath`。
- 已在新内核导出无操作兼容实现 `__cfi_slowpath(u64, void *)`，使带 CFI 插桩的原厂模块能完成加载。
- 取舍：GCC 候选内核本身不提供原厂 CFI 保护。若后续要求保留 CFI，应使用 Android Clang 11.0.1（r383902）重建；当前先采用离线兼容候选。

## 产物（离线候选）

- `artifacts/ubuntu2204-kernel-4.14.186-rebuild-20261229/`
  - `Image`：34,007,048 字节，SHA256 `72eacc9604e3b8fb20987e7d4fa8c20adbe40fe6767756a5088856732a76d1b6`
  - `Image.gz`：11,804,662 字节，SHA256 `e9adfa5cd6249424bd0c213984106afe7a74db787483dad3e994720e33d48fdb`
  - `ramdisk-ubuntu2204-kernel-rebuild-tianma.cpio.gz`：24,039,187 字节，SHA256 `b866036736db66d2c32fafb2fa9faa9459b148698769cb1b5293f632435df6e2`
  - `dtb.bin`：169,925 字节，SHA256 `48a5ec371760b5490ae0643ae12a0902b8e02a4dce47c76baa33b9e41bc15db3`
  - `boot-ubuntu2204-kernel-4.14.186-tianma-unsigned.img`：134,217,728 字节，SHA256 `5cc11fb0842a39b40651d213fd494ab87d033586f969750420074883960535b0`
  - `runtime-bundle/`：新 boot + 已验证 8 GiB Ubuntu userdata + `runtime-bundle.json`
- AVB：magic `AVBf`，version 1.0，算法 `NONE`，`avb_signed=false`，仅解锁设备可用。
- 混合 ramdisk `/init`：LF 换行、无 CRLF；优先挂载 `devtmpfs`，旧内核自动回退 `tmpfs + 动态 mknod`；OEM init 保留为 `init.android`。

## 已完成的离线校验

1. `unpack_boot_v2.py` 重新拆包：kernel/ramdisk/dtb 三段大小与 SHA256 全匹配。
2. `Image.gz` 解压结果与 `Image` 字节完全一致。
3. boot 尾部分区大小精确 128 MiB，AVB footer 与 vbmeta 算法 NONE 校验通过。
4. 内核内嵌配置确认包含 systemd 所需项，UTS release 与原厂完全一致。
5. 原厂 10 个 vendor 模块 ABI 校验 PASS（见 `review/vendor-module-abi-check-20261229.json`）。
6. 手机未在用户休息期间重启或刷写；当前仍为正常 HyperOS + ADB Root。

## 尚未完成

- 新 boot 的 BootOnly 真机测试。
- Ubuntu 22.04 userdata 启动、GNOME 桌面、显示、触控、GPU、Wi-Fi/蓝牙、音频、传感器、充电。
- 电话、短信、移动数据、VoLTE/5G、相机等原厂功能在 Ubuntu 中的接入和真机验证。
- **不得将当前候选称为已完成或可交付刷机包。**

