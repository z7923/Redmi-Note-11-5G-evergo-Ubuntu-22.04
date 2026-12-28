# Muse 唯一权威状态（2026-12-28）

本文件优先级最高。旧聊天、旧分支、旧任务中要求继续 Ubuntu 26.04 的内容全部作废。

## 当前目标

**Ubuntu 22.04 LTS（jammy）+ 完整 GNOME 42 桌面 + 原机 4.14 OEM 内核。**

撤回 26.04 的确定原因：

- 真机内核：`4.14.186-perf-g75f5627fcaea`。
- 已构建的 26.04 userdata 含 `systemd 259.9-0ubuntu0.1`；systemd v259.9 官方 README 的最低支持基线是 Linux 5.4，4.14 明确不在支持范围内。
- 22.04 使用 systemd 249；systemd v249 最低内核 3.13，是现有 OEM 内核最稳妥目标。
- 24.04/26.04 均不再作为主线；24.04 只用于 GitHub Actions 构建机。

## 当前唯一工作顺序（冻结项）

1. **先完成 Ubuntu 22.04 桌面启动全套闭环**：构建产物、混合 boot、严格校验工具、恢复链、受控安装和真机启动。
2. 在桌面完整启动并稳定前，冻结内核配置分析、内核移植、vendor HAL、基带、RIL/CCCI、NVRAM、相机等后续工作。
3. 不再读取或扩展 `rom-analysis/vendor-romfs`、`vendor-kernel.config`、`md1img`、modem/基带资料；已有历史结论只保留，不继续推进。
4. Muse 当前仍只返修 TASK-0015，为 22.04 启动链提供严格验证；不得以手机功能/基带为由跳过本阶段。

## 手机当前状态

- Redmi Note 11 5G，代号 `evergo`，MT6833P / 天玑 810，8+128 GiB。
- HyperOS Android 已恢复并可启动；ADB 最近实测在线。
- 槽位 `_a`，Bootloader 已解锁，Verified Boot `orange`。
- `boot_a` 与 `userdata` 已刷回官方文件；敏感分区 `super/vendor`、modem、IMEI/NVRAM/persist、TEE、LK、preloader 未改。
- 用户态没有发现 `/dev/watchdog`；混合 init 仍保留 `[ -e /dev/watchdog ]` 条件保护。
- 官方恢复入口：`recovery/restore-stock.ps1`，支持 `BootOnly` 与 `BootAndUserdata`，已在本机验证。

## 已完成的活动切换

- 活动 26.04 构建脚本、测试与 workflow 已从 `scripts/`、`.github/workflows/` 删除；历史归档在 `legacy/ubuntu2604/`。
- 活动 22.04 文件：
  - `scripts/build-ubuntu2204.sh`
  - `scripts/verify-rootfs.sh`（只接受 22.04/jammy/systemd 249/GNOME 42）
  - `scripts/test-2204.py`
  - `.github/workflows/build-ubuntu2204.yml`
  - `scripts/build-hybrid-ramdisk.py`
  - `config/hybrid-init.sh`
  - `scripts/build-hybrid-boot.sh`
  - `scripts/apply-avb-unsigned.py`
- userdata 仅使用 4.14 可接受的保守 ext4 特性；不启用 64bit、metadata_csum、orphan_file。
- 混合 init 只会在 `blkid` 明确读到 `LABEL="evergo-ubuntu"` 后挂载、fsck、resize、切换；失败自动 `exec /system/bin/init` 回 Android。严禁把原 Android userdata 当作 Ubuntu 根扩容。
- 混合 ramdisk 保留完整 OEM ramdisk 与 `/system/bin/init`，OEM `/init` 保留为 `/init.android`；只替换 `/init` 并注入 22.04 的静态 busybox、e2fsck、resize2fs 及依赖库。
- AVB 候选只允许 algorithm NONE，并明确标记 `avb_signed=false`、`unlocked_device_only=true`；不得称为正式签名镜像。

## 尚未完成/严禁虚报

- GitHub Actions run `52339966993` 已双面板 success，生成 22.04 rootfs/userdata/initramfs；完整 SHA256 在 `artifacts/README.md`。
- 两个实包均已复核：`systemd 249.11-0ubuntu3.23`、`GNOME Shell 42.9-0ubuntu2.5`。
- 本机已生成 22.04 混合 boot 候选并离线通过 OEM 条目保留、e2fsck/resize2fs 动态库闭包、boot 分段哈希与 AVB NONE 摘要；文件在 `artifacts/ubuntu2204-hybrid-local-52339966993/`。
- 该混合 boot **尚未刷写**，尚未做 4.14 + systemd 249 真机启动。
- 显示、触摸、GPU、Wi-Fi、蓝牙、音频、传感器、充电均未验证。
- Halium/libhybris、vendor HAL、RILD/CCCI/NVRAM、电话、短信、移动数据、VoLTE/5G、相机均未接入。
- **真机验收仍为 0%。**

## VENDOR-MOUNT-002 处理

- 分支 `muse/VENDOR-MOUNT-002-final` 仍未通过 Codex 复审，不得合并 main，不得改称已完成。
- 当前先暂停该项，优先完成 Ubuntu 22.04 迁移；只有 TASK-0015 完成后才继续处理上一轮失败矩阵。

## TASK-0015 最新复审

- `muse/TASK-0015-ubuntu2204` @ `b9e339886952d8a6134a3ac0c0c5418116c721b3` **第六轮复审判定代码通过**：19/19 自测、真实 fixture、HASHES 均通过；仅差完整 CPIO 矩阵、双目录与逐用例完整证据。该任务降为辅助优先级，不阻塞 22.04 主线。
- 复审报告：`review/TASK-0015-CODEX-REVIEW.md`。
- 已验证：manifest 全套行为、CPIO 已有行为、真实 fixture、16/16 自测和 Git blob 哈希均通过。
- 仍阻断：新增测试全是 manifest；CPIO 只保留 2 项；缺完整 CPIO 失败矩阵、双目录完整输出和 REPORT 明细。
- 必须扩充每项失败用例，保存完整命令/退出码/stdout/stderr，并从仓库根与临时第二目录各跑一遍后再推同一 `muse/TASK-0015-ubuntu2204` 分支。

## 审查前最新提交/真实修改门禁

- Codex 每次审查前运行 `scripts/check-muse-latest.py --since <上次已审commit> --expected <报告commit> --clone <clone> --checkout`。
- 只有 GitHub HEAD、fetch 结果、本地 HEAD 全部匹配且 `since..HEAD` 有真实文件差异才允许审查。
- 只有提交号变化但树内容不变、空提交、未 fetch 的旧 clone 或脏工作树一律停止审查。

## 当前主线优先级（2026-12-29）

- **Ubuntu 22.04 运行包与受控启动优先于 TASK-0015 证据补齐。** Muse 审查仍保留门禁，但不能阻止桌面启动主线推进。
- 正在下载成功 run `52339966993` 的 Tianma artifact，随后用 `prepare-ubuntu2204-runtime.py` 提取并核验 `userdata.simg`。
- 受控工具：`recovery/flash-ubuntu2204.ps1`，默认 dry-run，只允许 `boot_a` 和 `userdata`，不触碰敏感分区。
- 当前先做 BootOnly 回退试验，再做包含 Ubuntu userdata 的桌面启动。

## 给 Muse 的硬规则

1. 先公开仓库 `git fetch` 最新 main；记录 `git status --short` 与 `git rev-parse HEAD` 后才允许修改。Codex 每次审查 Muse 前必须运行 `scripts/check-muse-latest.py --since <上次已审 commit>`；GitHub 真实 HEAD、Muse 报告 commit、fetch 结果、本地 HEAD 不一致，或 `since..HEAD` 没有真实文件差异时，禁止开始审查。
2. 不得恢复、编辑或建议活动 26.04 文件；只可阅读历史并明确标注已撤回。
3. 不得覆盖 Codex 主线程文件：`scripts/build-ubuntu2204.sh`、`scripts/verify-rootfs.sh`、`scripts/build-initramfs.sh`、`scripts/build-hybrid-ramdisk.py`、`scripts/build-hybrid-boot.sh`、`scripts/apply-avb-unsigned.py`、`scripts/mkbootimg_v2.py`、`config/*.sh`、`recovery/*`、`.github/workflows/build-ubuntu2204.yml`。
4. 只推 `muse/*` 分支，不推 main。
5. 所有 PASS 必须是当前 checkout 真实运行所得，动态计数，附命令、退出码、SHA256、日志；任何未运行项写“未运行”。
6. 不得宣称可刷、Ubuntu 已启动、电话/5G/相机正常或真机验收通过。
7. 不得读取、输出、提交任何 token、钉钉密签、IMEI、序列号或私有恢复文件。
