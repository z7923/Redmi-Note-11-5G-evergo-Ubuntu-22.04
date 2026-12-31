# Codex 新会话交接（2026-12-29）

本文件用于让新会话不依赖旧聊天历史即可继续。开始前先执行：

1. 读取 GitHub z7923/Redmi-Note-11-5G-evergo-Ubuntu-22.04 最新 main。
2. 完整读取本文件、CURRENT_STATUS_FOR_MUSE.md、review/KERNEL-4.14-REBUILD-20261229.md。
3. 查看当前 GitHub Actions build-evergo-clang-kernel.yml 的最新 run。

## 固定目标与边界

- 目标设备：Redmi Note 11 5G，代号 evergo，天玑 810 / MT6833P，8+128 GiB，HyperOS OS1.0.1.0.TGBCNXM、Android 13、Bootloader 已解锁。
- 目标系统：**Ubuntu 22.04 LTS jammy + GNOME 42 + 兼容 OEM 的 Linux 4.14 内核**。
- Ubuntu 26.04 / GNOME 50 已作废；systemd 259 与 4.14 不兼容。不得恢复 26.04 主线。
- 允许刷写的只有 boot_a 和 Ubuntu 测试用 userdata。禁止刷写 super/vendor、modem、NVRAM、persist、TEE、preloader、lk。
- 用户已授权受控真机操作和自动恢复；若失败后手机不再枚举 ADB/fastboot，需要用户长按电源+音量下进入普通 FASTBOOT。
- 不得虚报：真机验收目前仍是 **0%**；没有 BootOnly 通过前不能说内核可用，没有 Ubuntu 启动前不能说可刷。

## 手机当前状态（交接时已验证）

- 正常 HyperOS，sys.boot_completed=1，槽位 _a。
- ADB 在线；/debug_ramdisk/su -c id 返回 uid=0(root)（Magisk 31.1）。
- boot_a：已验证可启动的 Magisk v31.1 algorithm-NONE 原厂 boot。
  - 文件：D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\tools\magisk-v31.1\magisk_patched_v31.1_alg0.img
  - SHA256：ab5cc4b4a0adb6997ce64b4d111a27b99cc9fcbe8d22c6174718c7e033b9d4a5
- boot_b：官方原厂 boot。
- userdata：官方 HyperOS userdata，最近测试没有破坏。
- 官方恢复：D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\recovery\restore-stock.ps1
  - -Mode BootOnly -Execute
  - -Mode BootAndUserdata -Execute
- 工具目录已永久加入用户 PATH：
  - E:\codex\2026-12-27\new-chat\work\platform-tools\adb.exe
  - E:\codex\2026-12-27\new-chat\work\platform-tools\fastboot.exe

## 已完成产物

- GitHub Actions run 52339966993 已双面板构建 Ubuntu 22.04：
  - systemd 249.11-0ubuntu3.23
  - GNOME Shell 42.9-0ubuntu2.5
- Tianma userdata：
  - D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\artifacts\ubuntu2204-runtime-bundle-52339966993\userdata-ubuntu2204-desktop-8gib-tianma.simg
  - 3,249,823,732 字节
  - SHA256 4ed670c2f83d2a22ad0f56586610583cf4ec31a27dae3a1434d31e30f17f7a65
- 混合 boot 打包、AVB NONE、分段校验工具与恢复链已具备。
- 10 个原厂 vendor 模块的本地只读副本在 private/vendor-modules-20261229/，不得上传。

## GCC 13 内核候选：已拒绝

- 源码：官方 evergo-r-oss commit e5c8a6a68fa0a90a7f4b748c7e6e6d2abf5ce47e，加本地兼容提交；已移植 Mali r32p1、TEEI 400、新版 FPSGO/perf_ioctl、真实 MDDP。
- GCC 13 内核离线编译成功，release 4.14.186-perf-g75f5627fcaea。
- 离线 vendor ABI 校验：10/10 模块 PASS，1133 个导入符号 CRC 匹配，0 未解析、0 vermagic 不匹配。
- **真机 BootOnly 连续失败，禁止直接把该候选当可刷包。**
  - 第一次：混合 ramdisk，boot_a 写入成功，重启后 120 秒无 ADB/fastboot。
  - 第二次：恢复为已证明的 tmpfs init 后仍 90 秒无 ADB。
  - 隔离测试：新内核 + 原厂原始 ramdisk 同样失败。
  - 结论：故障在内核本身，不在混合 init；但具体崩溃驱动尚未由 pstore 证实。
- GCC 候选关键风险：
  - 原机配置是 Clang 11 + ThinLTO + CFI；GCC olddefconfig 丢了 CFI/LTO 配置。
  - 从较新 4.14.357 移植了 Mali/TEEI/FPSGO/MDDP，并加了 GCC 兼容层。
  - 用 CRC 对齐和 __cfi_slowpath 空实现只是兼容措施，不是原厂 CFI 内核。
- 当前 GCC 产物目录：
  - D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\artifacts\ubuntu2204-kernel-4.14.186-rebuild-20261229\
  - 当前其中的 runtime bundle 只用于审查，不是可用刷机包。

## pstore 证据现状

- 失败启动的 pstore 被之后正常 Android 启动覆盖。
- 已做 rescue-pstore boot，但 /metadata/evergo-pstore 始终没有出现，无法确认是否成功挂载/落盘。
- 当前 /sys/fs/pstore 为空。
- 当前 /proc/last_kmsg 只有 MTK ram console header，没有失败内容。
- 下次 BootOnly 失败后，建议直接刷 Magisk 原厂 boot 回 Android，拿到 Root 后第一时间读取 /proc/last_kmsg 和 /sys/fs/pstore，不要先刷 rescue boot 覆盖上一轮日志。

## 当前正在做：Clang 11 + ThinLTO/CFI 重建

- 工作流：.github/workflows/build-evergo-clang-kernel.yml
- 首轮 run 52459598476：源码、补丁、工具链全部成功，仅在编译阶段因 Clang 11 的 ld.lld 不支持 --threads=1 立即失败。
- 已删除 --threads=1 并同步 main。
- 修复后 run：52460095280
  - 交接时状态：**queued（等待 GitHub runner）**
  - 地址：https://github.com/z7923/Redmi-Note-11-5G-evergo-Ubuntu-22.04/actions/runs/52460095280
- 如果长时间仍 queued，可以取消后重跑；不要改回 GCC。
- 工具链 URL 在 workflow env 中，GitHub Actions 可以正常下载，本机腾讯云直连 googlesource 失败。

### Actions 完成后第一步

1. 下载 artifact evergo-kernel-clang-r383902。
2. 检查 build.log 的真实退出码和错误。
3. 检查 utsrelease.h 必须精确为 4.14.186-perf-g75f5627fcaea。
4. 检查最终 .config 仍包含：
   - CONFIG_LTO_CLANG=y
   - CONFIG_CFI_CLANG=y
   - CONFIG_DEVTMPFS=y
   - CONFIG_FHANDLE=y
   - CONFIG_AUTOFS4_FS=y
   - CONFIG_USER_NS=y
   - CONFIG_CGROUP_DEVICE=y
   - CONFIG_CGROUP_PIDS=y
5. 将 artifact 的 Image/Image.gz 与原厂 DTB、已建 hybrid ramdisk 重打包 boot；用 apply-avb-unsigned.py（algorithm NONE）生成 128 MiB boot。
6. 用 scripts/check-vendor-module-abi.py 校验 10 个原厂 vendor 模块；Clang 版本应优先要求原生 CRC/vermagic 全匹配。
7. 先做 **BootOnly**，不要直接刷 Ubuntu userdata。

## 真机测试与失败恢复顺序

1. 手机在 Android：adb reboot bootloader，等待 fastboot devices 出现设备。
2. 仅刷 boot_a，然后 fastboot reboot。
3. 等待最多 120 秒；成功标准是 Android 重新出现 ADB 且 sys.boot_completed=1。
4. 失败且无枚举：让用户长按电源+音量下进入普通 FASTBOOT。
5. 立即刷回：

    fastboot flash boot_a D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\tools\magisk-v31.1\magisk_patched_v31.1_alg0.img
    fastboot reboot

6. Android 启动并取得 Root 后，第一时间执行：

    adb shell "/debug_ramdisk/su -c 'ls -la /proc/last_kmsg /sys/fs/pstore'"
    adb shell "/debug_ramdisk/su -c 'cat /proc/last_kmsg > /data/local/tmp/last_kmsg'"
    adb pull /data/local/tmp/last_kmsg D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\private\last_kmsg

7. 如果 BootOnly 成功，再做 Ubuntu userdata 完整启动；任何失败先保存日志再重启。

## 下一步任务清单

1. 等待/触发 Clang 11 内核构建成功。
2. 下载 artifact，校验 kernel release、ThinLTO/CFI 配置、Image/DTB/ramdisk/boot/AVB。
3. 重新跑 vendor ABI 校验，确认 Clang 版本不需要 GCC CRC 补丁表。
4. 只刷 boot_a 做 BootOnly；失败时用 /proc/last_kmsg + pstore 拿真实崩溃位置。
5. BootOnly 通过后，刷 Ubuntu 22.04 userdata，验证 systemd/GNOME 启动。
6. 桌面启动后才继续显示、触控、GPU、Wi-Fi/蓝牙、音频、电源；基带/电话/相机另行处理。
7. 更新 CURRENT_STATUS_FOR_MUSE.md、dashboard/android-thread.json、审查报告并同步 GitHub。

## 禁止事项

- 不把未通过 BootOnly 的 GCC 内核称为可刷。
- 不把 26.04 恢复为活动目标。
- 不刷 vendor/super/modem/NVRAM/persist/TEE/preloader/lk。
- 不打印或提交 token、钉钉密签、IMEI、序列号、raw 私有分区。
- 未真机验证一律写“真机验收 0%”。

