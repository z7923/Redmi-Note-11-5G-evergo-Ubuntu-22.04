# Redmi Note 11 5G evergo Ubuntu 22.04 — Muse 唯一权威状态（2026-12-29）

本文件优先级最高。旧聊天、旧分支、旧任务中要求继续 Ubuntu 26.04 的内容全部作废。

## 最新实时状态（Codex → Muse，2027-01-02，最高优先级）

- 同步时间：2027-01-02。以下 P 系列状态覆盖本文件中 2026-12-29 的历史描述。
- 当前目标不变：Redmi Note 11 5G `evergo` / MT6833P 天玑 810，Ubuntu 22.04 jammy + GNOME 42 + 原厂 4.14.186 内核；真机验收仍为 **0%**。
- 已完成并被真机/离线证据证实的启动链进展：
  - P0 修复早期 `mtk_pll_prepare` Systracker/DEVMPU 崩溃。
  - P2 使用 `initcall_blacklist=mtk_spk_get_type.cfi_jt` 绕过音频/SCP 初始化卡死。
  - P6 证实 `/init` 存在且静态 wrapper 能运行；P16 用静态 `wait-udev` 忙等 sdc58，避开 sleep/nanosleep 不醒。
  - P26 立即 sysrq crash 证明重建 ramdisk 确实执行 `/init.sh`。
  - P29 发现 `/evergo-tools/bin/mknod` 软链缺失并改为 `busybox mknod`；同时 DTB 关闭 UFS `auto-hibern8 10ms`、`rpm-enable` 和 2s autosuspend 后，`countrycode` 检查点可成功写入。
  - P37 首次捕获安卓 init kmsg，证实 first-stage 最初因 `/proc`、`/sys` 已挂载导致 `Device or resource busy` 中止。
  - P38/P40 证明卸载 `/proc`、`/sys` 是必要条件；P40 用 PID namespace 让安卓 init 看到自己是 PID 1，同时保留外部监督器。
  - P41 补齐 `first_stage_ramdisk/dev/pts`、`proc`、`sys` 后，安卓 first-stage 已成功 `SwitchRoot`、挂载 `metadata`，并创建 `product_a` 逻辑分区；之后仍会停住，具体尾部日志未完整取得。
- 当前正在处理：USB ACM 实时 kmsg 通道，用于捕获安卓 first-stage 在创建 `product_a` 之后停住的尾部日志，避免与 UFS 挂载并发写块设备导致卡死。
- P45 已定位 gadget 失败步骤为 `step=link_acm`（configfs 使用了相对 symlink）；P46 已改为绝对 configfs 路径，但手机当前离线，P46 的 `countrycode` 轨迹尚未读取。
- 手机当前真实状态（离线）：`boot_a` 和 `boot_b` 均为 P46 诊断镜像（`boot-p46-acm-link.img`，SHA256 `69b1c8adccae985b13624e5f01c6128c640f9f9f8c2ff2c36fba47d165a11cc4`）；需长按音量下+电源键进入 Fastboot 后恢复 TWRP。原厂 `boot_a/boot_b` 备份、基带、NVRAM、TEE 和 userdata 未改。
- 当前诊断改动仍属于测试链，不能当作最终 Ubuntu 镜像；`userdata` 尚未写入 Ubuntu rootfs，systemd/GNOME、显示、触摸、音频、Wi-Fi/BT、基带 5G、相机、传感器、充电均未做真机验收。
- **Muse 现在不要改内核、不要改 `config/hybrid-init.sh`、不要操作手机或刷机。** 先拉取最新 main，阅读 `CURRENT_STATUS_FOR_MUSE.md`、`review/P-SERIES-PROGRESS-20270102.md` 和 `review/P-SERIES-VERIFICATION-PROTOCOL.md`，更新自己空间状态为“已同步 P 系列进度，等待 Codex 下一条任务”，然后等待。

## 历史状态（2026-12-29，已被上方 2027-01-02 状态覆盖）

- 同步时间：2026-12-29 07:45 UTC。
- 当前唯一目标仍是 **Ubuntu 22.04 LTS jammy + GNOME 42 + 4.14 内核**；Ubuntu 26.04 / GNOME 50 全部作废，截图中的 26.04 标题是过期空间状态，不得恢复。
- 手机当前正常 HyperOS，槽位 `_a`，ADB 在线，Magisk `uid=0(root)`；`boot_a` 是已验证可启动的 Magisk 原厂 boot，`boot_b` 是官方 boot，`userdata` 未破坏。
- 4.14 GCC 13 候选内核已成功编译并完成离线 vendor ABI 校验（10/10 模块 PASS），但 **真机 BootOnly 连续失败**；即使用原厂原始 ramdisk 也失败，已排除混合 init，故障在内核本身。
- 关键差异：原机 `.config` 启用了 Clang **ThinLTO + CFI**，GCC 候选把 `LTO/CFI_CLANG` 丢成了 `LTO_NONE`，并混入较新 GPU/TEEI/FPSGO/MDDP 驱动，因此当前转向原厂 Clang 11.0.1 重建。
- Clang 构建在补齐 Mali r32p1 的 4.14 `kobject` 兼容与 `sysfs_emit` shim 后成功，run `52470700469` 已产出 `Image`（40,658,944 字节，SHA256 `5ee71d14fea90ba64268e9093c996deb0f3d3aa885dc3e64908a0733d3fdfdf7`）和 `Image.gz`；UTS release 已核对为 `4.14.186-perf-g75f5627fcaea`，`CFI_CLANG/LTO_CLANG/DEVTMPFS/FHANDLE` 均为 y。打包步骤因 sha256sum 路径错误报失败，但 artifact 已成功上传并下载；workflow 已修复后续打包路径。
- 该 Clang 内核的离线 vendor ABI 校验 **FAIL**：10/10 原厂 `.ko` 均存在 CRC 不匹配（vermagic 正确、未解析符号为 0），说明源码/配置仍与原厂内核存在实现差异；在 CRC 和源码对齐前，不能称为完整兼容内核。
- 已用新 Clang `Image.gz` + 22.04 混合 ramdisk + 原厂 DTB 生成 BootOnly 镜像（SHA256 `e7794645e84eb24805fe996a0721eee5f837d8094b73fa9b156d1c3f011b8479`），刷 `boot_a` 后 80 秒无 ADB/fastboot，BootOnly 再次失败；已刷回 Magisk 原厂 boot，手机已确认恢复 HyperOS、`sys.boot_completed=1`、`boot_a` 哈希 `ab5cc4b4a0adb6997ce64b4d111a27b99cc9fcbe8d22c6174718c7e033b9d4a5`。Ubuntu 真机验收仍为 0%。
- 下一步必须先解决 Clang 内核启动失败与 vendor CRC 差异，不能继续盲刷。当前没有刷入 OrangeFox、TWRP、crDroid 或 Ubuntu userdata。
- 当前没有刷入 OrangeFox、TWRP 或 crDroid；手机 `boot_a` 哈希仍为 `ab5cc4b4a0adb6997ce64b4d111a27b99cc9fcbe8d22c6174718c7e033b9d4a5`，与已验证可启动的 Magisk boot 一致。
- **Muse 现在不要改内核、不要刷机、不要继续 26.04、不要重复旧 TASK-0015 流程。** 立即从 GitHub 拉取最新 main，读取本文件，更新自己空间状态为“已同步，待 Codex 新指令”，然后停止消耗 token 等待。

## 当前目标

**Ubuntu 22.04 LTS（jammy）+ 完整 GNOME 42 桌面 + 与原机兼容的 4.14 OEM 内核。**

撤回 26.04 的确定原因：

- 真机原厂内核：`4.14.186-perf-g75f5627fcaea`。
- 已构建的 26.04 userdata 含 `systemd 259.9-0ubuntu0.1`；systemd v259.9 官方 README 的最低支持基线是 Linux 5.4，4.14 明确不在支持范围内。
- 22.04 使用 `systemd 249.11-0ubuntu3.23`；systemd v249 最低内核 3.13，是现有 OEM 内核最稳妥目标。
- 24.04 只用于 GitHub Actions 构建机；26.04 已归档在 `legacy/ubuntu2604/`，不得恢复为活动目标。

## 当前唯一工作顺序

1. **先完成 Ubuntu 22.04 桌面启动闭环**：新 4.14 内核、混合 boot、严格校验、恢复链、受控安装和真机启动。
2. 桌面完整启动并稳定前，不扩展 vendor HAL、基带、RIL/CCCI、NVRAM、相机等后续工作。
3. Muse 暂停 TASK-0015 和所有旧主线任务，只同步最新状态并待命；当前主线的内核编译、真机操作和 Actions 监控由 Codex 负责。
4. 每次修改都先读取本文件；不得依据旧聊天状态覆盖本文件中的真实进展。

## 手机当前真实状态

- Redmi Note 11 5G，代号 `evergo`，MT6833P / 天玑 810，8+128 GiB。
- 手机正常进入 HyperOS Android，`sys.boot_completed=1`；当前槽位 `_a`，Bootloader 已解锁，Verified Boot `orange`。
- ADB 已授权在线；普通 shell 为 UID 2000。Magisk 31.1 已运行：
  - Magisk 31.1 不再弹首次交互式 su 请求，需要在“超级用户 → 授予超级用户权限”中显式勾选 `Shell`。
  - 已在设备上勾选 `Shell`；`/debug_ramdisk/su -c id` 实测返回 `uid=0(root)`。
- `boot_a` 当前是已验证可启动的 Magisk v31.1 algorithm-NONE 修补原厂镜像；`boot_b` 仍为官方 boot；`userdata` 为官方 HyperOS 镜像。
- 最近多次 BootOnly 失败后已恢复：boot_a 为已验证可启动的 Magisk 原厂 boot，boot_b 为官方 boot；userdata 始终未在最近测试中刷写，Ubuntu 目前没有安装在手机里。
- 敏感分区 `super/vendor`、modem、IMEI/NVRAM/persist、TEE、LK、preloader 未改。
- 官方恢复入口：`recovery/restore-stock.ps1`，支持 `-Mode BootOnly -Execute` 与 `-Mode BootAndUserdata -Execute`，已在本机验证。

## pstore 与 Root 证据

- 已从 `/sys/fs/pstore` 提取：
  - `console-ramoops`：262,132 字节，SHA256 `207694DCF80C7C72F223FB712150706EB6AC5FB30001E5F6B9C3F6061859D00C`
  - `pmsg-ramoops-0`：340 字节，SHA256 `CF52813A5D3896CE3286BB961891BAABC3704F5C1C66A54F75AF23A6E76E3622`
- 原始文件只在 `private/pstore-20261229/`，不得提交 GitHub、聊天或 DSH 记忆。
- 当前 pstore 内容已被后续 Magisk 自动重启产生的正常 Android 关机日志覆盖，不含上一次 Ubuntu 启动失败记录。
- 审查结论见 `review/PSTORE-CAPTURE-20261229.md`。
- 已新增并实测 `scripts/capture-pstore.py`；以后 Ubuntu 试启动失败回到 Android 后，必须先保存 pstore，再执行会重启 Android 的操作。

## 已完成的活动切换

- 活动 26.04 构建脚本、测试与 workflow 已删除；历史归档在 `legacy/ubuntu2604/`。
- 活动 22.04 文件：
  - `scripts/build-ubuntu2204.sh`
  - `scripts/verify-rootfs.sh`（只接受 22.04/jammy/systemd 249/GNOME 42）
  - `scripts/test-2204.py`
  - `.github/workflows/build-ubuntu2204.yml`
  - `scripts/build-hybrid-ramdisk.py`
  - `config/hybrid-init.sh`
  - `scripts/build-hybrid-boot.sh`
  - `scripts/apply-avb-unsigned.py`
  - `recovery/flash-ubuntu2204.ps1`（默认 dry-run，只允许 `boot_a` 和 `userdata`）
- GitHub Actions run `52339966993` 双面板成功：
  - systemd `249.11-0ubuntu3.23`
  - GNOME Shell `42.9-0ubuntu2.5`
- Tianma artifact 已下载并组装为：
  - `userdata-ubuntu2204-desktop-8gib-tianma.simg`
    - 3,249,823,732 字节
    - SHA256 `4ed670c2f83d2a22ad0f56586610583cf4ec31a27dae3a1434d31e30f17f7a65`
  - 当前 8 GiB 混合 boot 候选 SHA256 `8a99fd9db26e3229a903a4c050e2db3d6e365322aff65d6c0195cb341550cede`
- 混合 init 只在 `blkid` 确认 `LABEL=evergo-ubuntu` 后挂载、fsck、resize 和 switch_root；无 Ubuntu 标签时约 20 秒后回退 Android。
- AVB 仅允许算法 NONE，必须标记 `avb_signed=false`、`unlocked_device_only=true`。

## 已完成的真机试验与根因

- BootOnly 混合 init 已多次通过，能按预期回退 HyperOS。
- 完整 Ubuntu userdata 已刷写两次，均卡 Redmi 循环；之后已恢复官方 boot+userdata。
- 已确认失败原因：
  - 原厂内核 `CONFIG_DEVTMPFS=n`、`CONFIG_FHANDLE=n`。
  - systemd v249 官方要求 `DEVTMPFS` 和 `FHANDLE`。
  - 原厂还缺 `AUTOFS4_FS`、`USER_NS`、`CGROUP_DEVICE`、`CGROUP_PIDS`。
  - custom init 已用 tmpfs `/dev` 和从 `/sys/class/block/*/dev` 动态 `mknod` 规避部分节点问题，但仍无法替代 systemd 对完整内核能力的依赖。
- 原厂 `fastboot boot` 在这台 MTK LK 上不可靠，统一使用 `fastboot flash boot_a`。

## 4.14 内核重建与离线兼容结果

- 源码：官方 `evergo-r-oss` commit `e5c8a6a68fa0a90a7f4b748c7e6e6d2abf5ce47e`，加上本地兼容提交 `d830a42e017b32ec42c7ad36f5c1489c017174d5` 与 `825febb85e10cbb42bd602f094c34652b30e3713`。
- 已移植与 HyperOS 配置一致的 Mali Valhall `r32p1`、TEEI `400`、新版 `fpsgo_v3` / `perf_ioctl`，并让 MDDP 在 `CONFIG_MTK_MDDP_SUPPORT=y` 时编译真实 `mddp_if.c`。
- 已启用 `DEVTMPFS`、`FHANDLE`、`AUTOFS4_FS`、`USER_NS`、`CGROUP_DEVICE`、`CGROUP_PIDS`。
- 内核 release 已核对为 `4.14.186-perf-g75f5627fcaea`，与原厂完全一致。
- GCC 13 与原厂 Clang 11 的部分导出 CRC 不同：已从 10 个原厂 `.ko` 的 `__versions` 提取期望值并完成对齐，606 个 vmlinux 导出符号全部找到、259 个 CRC 调整、347 个原本一致、冲突 0。
- 已提供导出的 `__cfi_slowpath` 兼容实现；原厂 CFI 插桩模块可完成加载。GCC 候选内核本身不具备原厂 CFI 保护。
- 离线 vendor ABI 校验：10/10 原厂模块 PASS；1133 个 vmlinux 导入符号 CRC 全匹配；0 未解析符号；0 vermagic 不匹配。
- 已生成 `Image`、`Image.gz`、新 hybrid ramdisk、algorithm NONE boot 和 runtime bundle；报告见 `review/KERNEL-4.14-REBUILD-20261229.md`。
- GCC 13 候选已实际刷入 boot_a 做 BootOnly，但失败；已恢复官方/Magisk Android。当前不再使用该候选，详见顶部最新实时状态。

## 尚未完成 / 严禁虚报

- GCC 13 4.14 内核离线校验通过但 BootOnly 失败；正在用原厂 Clang 11.0.1 + ThinLTO/CFI 重编，Ubuntu 22.04 桌面尚未真机启动。
- 显示、触摸、GPU、Wi-Fi、蓝牙、音频、传感器、充电均未在 Ubuntu 验证。
- Halium/libhybris、vendor HAL、RILD/CCCI/NVRAM、电话、短信、移动数据、VoLTE/5G、相机均未接入。
- **真机验收仍为 0%。**

## VENDOR-MOUNT-002 处理

- 分支 `muse/VENDOR-MOUNT-002-final` 仍未通过 Codex 复审，不得合并 main，不得改称已完成。
- 当前暂停该项，优先完成 Ubuntu 22.04 启动主线。

## TASK-0015 最新复审

- `muse/TASK-0015-ubuntu2204` 最新已审 commit：`108fbff9b5822c5c99ee21334d4ef6ba3074e78c`。
- 独立复验：`23 PASS / 0 FAIL`，真实 fixture `OK hybrid verified`，HASHES 与 Git blob 一致。
- 仍差：仓库根与带空格临时第二目录完整运行、每例完整命令/退出码/stdout/stderr、完整 CPIO 拒绝矩阵与 REPORT 更新。
- 该任务为辅助优先级，不阻塞 22.04 主线；复审报告见 `review/TASK-0015-CODEX-REVIEW.md`。

## 审查前最新提交/真实修改门禁

- Codex 每次审查前运行 `scripts/check-muse-latest.py --since <上次已审commit> --expected <报告commit> --clone <clone> --checkout`。
- 只有 GitHub HEAD、fetch 结果、本地 HEAD 全部匹配且 `since..HEAD` 有真实文件差异才允许审查。
- 只有提交号变化但树内容不变、空提交、未 fetch 的旧 clone 或脏工作树一律停止审查。

## 给 Muse 的硬规则

0. 每个任务开始前必须执行 `git fetch origin main && git checkout main && git pull --ff-only origin main`，记录 `git rev-parse HEAD`、`git status --short` 和 `git log -1 --oneline`；拉取失败或工作区不干净时停止，不得基于旧副本开工。
1. 先公开仓库 `git fetch` 最新 main；记录 `git status --short` 与 `git rev-parse HEAD` 后才允许修改。
2. 不得恢复、编辑或建议活动 26.04 文件；只可阅读历史并明确标注已撤回。
3. 不得覆盖 Codex 主线程文件：`scripts/build-ubuntu2204.sh`、`scripts/verify-rootfs.sh`、`scripts/build-initramfs.sh`、`scripts/build-hybrid-ramdisk.py`、`scripts/build-hybrid-boot.sh`、`scripts/apply-avb-unsigned.py`、`scripts/mkbootimg_v2.py`、`config/*.sh`、`recovery/*`、`.github/workflows/build-ubuntu2204.yml`。
4. 只推 `muse/*` 分支，不推 main。
5. 所有 PASS 必须是当前 checkout 真实运行所得，动态计数，附命令、退出码、SHA256、日志；任何未运行项写“未运行”。
6. 不得宣称可刷、Ubuntu 已启动、电话/5G/相机正常或真机验收通过。
7. 不得读取、输出、提交任何 token、钉钉密签、IMEI、序列号或私有恢复文件。
8. 每个任务完成后必须提交到 `muse/<TASK-ID>-<name>` 分支并推送，或把 `expanded.patch`、`branch.bundle`、`REPORT.md`、完整命令/退出码/stdout/stderr/SHA256 写回 `D:\AndroidUbuntu26ReBuild\review\<TASK-ID>\` 等 Codex 复审；不得直接推 main，不得只口头宣称完成。详细流程见 `docs/muse-sync-and-review-workflow.md`。

