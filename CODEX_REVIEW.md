# CODEX_REVIEW — evergo-ubuntu2604 审查入口

## 当前状态快照（2026-12-27）
- 目标 Ubuntu 26.04 LTS resolute GNOME 50；Codex 独立审查退回修改，验收 0%。
- 服务器已上传 85 文件，本机已同步确认；D 盘可达，companion 在线（本地运行组件，Muse 不覆盖）。
- 无可刷写产物；rootfs tar 非 userdata 镜像，boot 未构建。
- 历史轮次见下文附录。

---
# CODEX_REVIEW — evergo-ubuntu2604 审查入口

> 本文件是唯一权威审查入口。review/CODEX_REVIEW.md 指向本文件。
> 目标目录 D:\AndroidUbuntu26ReBuild（WSL /mnt/d/AndroidUbuntu26ReBuild）。
> Muse 运行在远程 Linux 沙箱，实测无 /mnt/d，无法直接写入用户 D 盘；
> 本包在空间内生成同结构目录与压缩包，等待用户同步到目标目录后
> Codex 才能从该目录审查。不得把沙箱目录误认为已写入真实 D 盘。

## 项目与状态

- 设备：Redmi Note 11 5G / evergo / MT6833 / 8GB+128GB / HyperOS 1 / BL 已解锁。
- 当前目标：Ubuntu 26.04 LTS / resolute / 完整 GNOME 50 desktop，
  RAM_GIB=8，PANEL 显式 Tianma/CSOT。22.04 Jammy 为 legacy 历史实验。
- 整体状态：TASK-0001/0005/0006/0007/0008/0009 待审查（执行完成、
  验收 0）；TASK-0003 阻塞（手机未连接）；真机功能全部待真机验证。
- 基线 commit：evergo-distro-builder 0017a21e、linux_evergo cf68f2ab、
  libhybris 7079712a。当前空间源码无 git 仓库，无 git bundle；
  完整工作树在 source/，功能 diff 摘要在 review/diffs/。
  未提交改动=全部工作树（MANIFEST.sha256 逐文件校验）。

## 本轮实际改了什么（TASK-0006–0009）

- 代码级进度 code_activities + reportCodeActivity + progress.py v3；
  残留界面文字从注册表数据源删除。
- 十模块功能化、device-bridge 只读快照、命令规划安全闸门、ThemeAdapter。
- 26.04 迁移：官方 Base 下载校验、resolute 包版本、构建脚本/CI/
  产物命名/manifest、旧产物 legacy 归档。
- 本审查包结构、复验脚本、MANIFEST。

## 已实际执行 vs 仅设计/失败/待验证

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

1. 26.04 构建方案是否真实可复现（Base/源/GNOME 50 包/双面板/8GB）。
2. 内核/initramfs/DTB/rootfs/userdata 一致性（当前 NONE，是否同意未构建结论）。
3. Halium/libhybris 与原厂 HAL 方案技术错误。
4. 设备采集是否严格只读、命令生成器与安全闸门是否可靠。
5. 进度百分比/执行验收是否矛盾；主题是否真正跟随 Muse。
6. 文档/测试/代码/产物有无虚假完成声明。

## 建议审查顺序

README.md -> STATUS.md -> 本文件 -> review/VALIDATION_REPORT.md ->
review/REVIEW_MATRIX.csv -> deliverables/scripts/build-ubuntu2604.sh ->
deliverables/scripts/device-bridge.py -> source/client/src/App.tsx ->
source/server/src/actions.ts -> logs/ -> MANIFEST.sha256 复算。

- source/ UI/server 源码未交付，相关 TASK 降级为未交付/未完成，不列为待审查通过材料。
