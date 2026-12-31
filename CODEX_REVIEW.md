# CODEX_REVIEW — Redmi-Note-11-5G-evergo-Ubuntu-22.04 审查入口

## 当前状态快照（2026-12-29）
- 当前目标：Ubuntu 22.04 LTS jammy + GNOME 42；26.04 因 systemd 259.9 与 OEM 4.14 硬性不兼容而撤回，归档在 `legacy/ubuntu2604`。
- Actions run `52339966993` 已双面板生成 22.04 rootfs/userdata/initramfs；实包确认 systemd `249.11-0ubuntu3.23`、GNOME Shell `42.9-0ubuntu2.5`。
- 已根据原机配置重建 4.14.186 内核并修复 GCC 13 兼容问题，release 为 `4.14.186-perf-g75f5627fcaea`；启用 DEVTMPFS/FHANDLE/AUTOFS4_FS/USER_NS/CGROUP_DEVICE/CGROUP_PIDS。
- 已对齐 Mali Valhall r32p1、TEEI 400、FPSGO/perf_ioctl、真实 MDDP，并按原厂 .ko __versions 对齐导出 CRC；10/10 vendor 模块离线 ABI 校验 PASS，未解析 0，CRC 冲突 0。
- 已离线生成 128 MiB boot 候选，SHA256 `5cc11fb0842a39b40651d213fd494ab87d033586f969750420074883960535b0`；尚未刷机，BootOnly 与 Ubuntu 启动未验证。
- 手机保持正常 HyperOS + ADB Root，用户休息期间未重启/刷写；真机验收 0%，不得把离线校验写成可刷或功能正常。
---
# CODEX_REVIEW — Redmi-Note-11-5G-evergo-Ubuntu-22.04 审查入口

> 本文件是唯一权威审查入口。review/CODEX_REVIEW.md 指向本文件。
> 目标目录 D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04（WSL /mnt/d/Redmi-Note-11-5G-evergo-Ubuntu-22.04）。
> Muse 运行在远程 Linux 沙箱，实测无 /mnt/d，无法直接写入用户 D 盘；
> 本包在空间内生成同结构目录与压缩包，等待用户同步到目标目录后
> Codex 才能从该目录审查。不得把沙箱目录误认为已写入真实 D 盘。

## Muse 审查前硬门禁

每次审查 Muse 分支前先运行 `scripts/check-muse-latest.py --since <上次已审
commit>`，重新读取 GitHub 分支 HEAD、执行 `git fetch` 并核对待审 commit、
本地 HEAD 及 `since..HEAD` 的真实文件 diff。任一不一致、diff 为空或工作树
不干净立即停止审查；细则见 `docs/muse-review-gate.md`。不得只凭聊天中报告
的 commit 或空提交开始审查。

## 项目与状态

- 设备：Redmi Note 11 5G / evergo / MT6833 / 8GB+128GB / HyperOS 1 / BL 已解锁。
- 当前目标：Ubuntu 22.04 LTS / jammy / 完整 GNOME 42 desktop，
  RAM_GIB=8，PANEL 显式 Tianma/CSOT。26.04 因 systemd 259.9 与 OEM
  4.14 内核硬性不兼容而撤回，归档在 `legacy/ubuntu2604`。
- 整体状态：22.04 活动构建链已切换，ARM64 实际产物待本轮 Actions；
  手机已恢复官方 Android 且 ADB 在线；真机功能全部待真机验证，验收 0%。
- 基线 commit：evergo-distro-builder 0017a21e、linux_evergo cf68f2ab、
  libhybris 7079712a。当前空间源码无 git 仓库，无 git bundle；
  完整工作树在 source/，功能 diff 摘要在 review/diffs/。
  未提交改动=全部工作树（MANIFEST.sha256 逐文件校验）。

## 当前代码切换（2026-12-28）

- 活动脚本改为 `build-ubuntu2204.sh`、`test-2204.py`、
  `verify-rootfs.sh`（只接受 systemd 249/GNOME 42）与 22 workflow。
- 新增完整 OEM ramdisk 混合注入器、带标签保护的 `/init`、未签名 AVB
  模板与离线测试；任何失败回 Android，不扩容原 Android userdata。
- `CURRENT_STATUS_FOR_MUSE.md` 与实时页已同步到 22.04。

## 历史记录（2026-12-27，26.04 已撤回）

- 代码级进度 code_activities + reportCodeActivity + progress.py v3；
  残留界面文字从注册表数据源删除。
- 十模块功能化、device-bridge 只读快照、命令规划安全闸门、ThemeAdapter。
- 26.04 迁移：官方 Base 下载校验、resolute 包版本、构建脚本/CI/
  产物命名/manifest、旧产物 legacy 归档。
- 本审查包结构、复验脚本、MANIFEST。

## 2026-12-27 历史执行记录（不得当作当前目标）

- 已实际构建/下载：ubuntu-base-26.04.1-base-arm64.tar.gz
  35,092,106 bytes，SHA256 5a190679...219fd 与官方一致（artifacts/
  只放校验记录，tarball 本身为可重下缓存，未打包）。
- 自动/合成测试：test-progress 24/24、test-device 7/7、test-2604 6/6、
  空间静态检查 20/20（logs/ 与 review/test-results/）。
- 静态检查：构建脚本 bash -n、无 PANEL rc=2、页面审计通过。
- 仅设计：Halium/libhybris 骨架、备份/恢复流程、命令规划高风险段。
- 明确失败/未构建：完整 26.04 rootfs/boot/DTB 未在本环境生成
  （无 qemu-aarch64-static/交叉编译器），artifacts 中镜像=NONE。
- 待真机验证：全部硬件、面板、槽位、分区表、刷机与启动。
- 废弃：22.04 脚本/补丁/产物（legacy 标记）。

## 如何复现检查

Windows: powershell -ExecutionPolicy Bypass -File scripts\run-codex-review.ps1
Linux/WSL: bash scripts/run-codex-review.sh
结果写入 review/test-results/codex-review-result.json，失败非零退出。
脚本只做本地安全检查，不访问/修改真实手机，无刷写擦除解锁。

## 最需要 Codex 判断

1. 22.04 构建方案是否真实可复现（Base/源/GNOME 42/systemd 249/双面板/8GB）。
2. OEM 4.14 内核、混合 initramfs、DTB、rootfs/userdata 一致性。
3. Halium/libhybris 与原厂 HAL 方案技术错误。
4. 设备采集是否严格只读、命令生成器与安全闸门是否可靠。
5. 进度百分比/执行验收是否矛盾；主题是否真正跟随 Muse。
6. 文档/测试/代码/产物有无虚假完成声明。

## 建议审查顺序

README.md -> STATUS.md -> 本文件 -> review/VALIDATION_REPORT.md ->
review/REVIEW_MATRIX.csv -> scripts/build-ubuntu2204.sh ->
deliverables/scripts/device-bridge.py -> source/client/src/App.tsx ->
source/server/src/actions.ts -> logs/ -> MANIFEST.sha256 复算。

- source/ UI/server 源码未交付，相关 TASK 降级为未交付/未完成，不列为待审查通过材料。
