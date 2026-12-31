# Redmi Note 11 5G evergo Ubuntu 22.04

GitHub 仓库：`https://github.com/z7923/Redmi-Note-11-5G-evergo-Ubuntu-22.04`

## 当前状态快照（2026-12-28）
- **当前目标已切回 Ubuntu 22.04 LTS jammy + GNOME 42 + 原机 4.14 内核。**
  Ubuntu 26.04 的 systemd 259.9 明确要求 Linux ≥5.4，不再采用；活动文件已从仓库删除，历史归档在 `legacy/ubuntu2604`。
- 22.04 活动构建、校验、离线审查、实时页和 Muse 权威状态已切换；GitHub Actions run `52339966993` 双面板成功，实包为 `systemd 249.11-0ubuntu3.23`、`GNOME Shell 42.9-0ubuntu2.5`。
- 混合启动方案保留完整 OEM ramdisk，只在 `blkid` 确认 `LABEL=evergo-ubuntu` 时挂载/扩容并切换 systemd；否则回 Android。
- 手机已恢复官方 HyperOS Android，ADB 在线，BL 解锁，槽位 `_a`；恢复脚本 `recovery/restore-stock.ps1` 已实机验证。
- 本机已生成并离线校验 22.04 混合 boot 候选（OEM kernel/DTB + 完整 OEM ramdisk + 标签保护的 hybrid init），**尚未刷写**；Halium/基带/相机未接入，真机验收仍为 **0%**。

---
以下为历史轮次附录；凡写 26.04 的段落均为已撤回历史，不代表当前目标。
# 项目说明

把 Redmi Note 11 5G（evergo，MT6833 / 天玑 810，8 GB + 128 GB，HyperOS 1，
Bootloader 已解锁）做成原生 Ubuntu 22.04 LTS 完整 GNOME 桌面，并尽可能恢复
原厂手机功能。最终验收只认真实 evergo 手机，模拟器与静态分析不算数。

## 两条路线，不要混为一谈

路线 A（主线桌面，先行）：Ubuntu 22.04 GNOME + Evergo-Mainline 主线内核
（7.3-rc4 基线）。上游已在真机宣称显示、触摸、GPU(Panfrost)、Wi-Fi、
USB 网络、音频、振动、充电、传感器可用 [上游宣称]；蓝牙无出厂地址不可用；
基带与相机未移植 [已验证：上游 docs/HARDWARE.md、CAMERA-MODEM.md 自述]。
这条路线能先得到可用的桌面，但不是完整的手机。

路线 B（Halium/libhybris，手机功能）：Ubuntu 22.04 + 与 HyperOS 1 匹配的
原厂 vendor HAL + libhybris + 原厂基带固件，目标是 SIM/电话/短信/数据/
VoLTE/相机。现有 Halium 11 实验仓库不可构建（见 docs/halium-risk.md），
这条路线需要从匹配基线重新建立，不能假装已有现成起点。

决策：先用路线 A 把 22.04 桌面 rootfs 做对、做可复现（阶段 0/1），
同时用只读采集摸清 HyperOS 1 基线，为路线 B 备料。两条路线共用同一份
Ubuntu 22.04 用户态，内核与 HAL 层解耦。

## 空间结构

README.md 目标架构 / STATUS.md 阶段与阻塞 / DECISIONS.md 决策记录 /
docs/ 硬件矩阵·构建·采集备份·风险·接口边界·测试计划 /
patches/ 上游补丁 / scripts/ 构建与采集脚本 / logs/ 日志摘要 /
artifacts/ 产物清单 / upstream/ 固定版本引用。
本空间的文档、矩阵、任务、测试记录都可直接编辑，改完即存。

## 红线

不猜分区表、不猜面板、不猜 HyperOS 版本；不写 modemst/nvram/persist/
proinfo；不泄露 IMEI/MAC/序列号；没真机证据不宣称功能正常。

## 沟通区用法（第 2 轮起）

- MUSE_INBOX.md：用户写新任务（编号 TASK-xxxx，可填优先级），Muse 不改写。
- MUSE_OUTBOX.md：Muse 只追加回复，每条引用 TASK 编号，含状态/文件/测试/产物/未验证/阻塞/下一步。
- TASKS.md：状态表（待处理/进行中/待审查/已完成/阻塞/取消）。
- 示例：在空间「沟通区」页的单个多行消息框里写完整任务（可选优先级），点「发送任务」或按 Ctrl+Enter，即自动编号追加到 MUSE_INBOX.md。


## 任务留言方式（沟通区）

- 「沟通区」页只有一个多行消息框，没有单独的标题框：整段输入就是一条
  完整任务，可包含目标、约束、验收方式和期望结果，可选优先级（高/中/低）。
- 点「发送任务」或按 Ctrl+Enter 发送；普通 Enter 只是换行，中文输入法
  组合文字期间不会误提交。空内容或只有空白时不会提交。
- 发送后自动分配 TASK 编号，原文完整追加到 MUSE_INBOX.md（不截断、
  不改写、保留换行）；TASKS.md 只取首行生成摘要行，不改变任务原文。
- Muse 的回复追加在 MUSE_OUTBOX.md，状态看 TASKS.md。

## 实时进度面板

空间「实时进度」标签页持续显示 Muse 当前任务、步骤、真实百分比与
运行状态（每 2 秒轮询）。数据来自 Muse 上报的结构化状态
（updateProgress / progressHeartbeat 动作，DB 持久化）与 TASKS.md
队列、tests/builds 记录；百分比只按可计数单元计算，没有可量化进度
时显示不确定进度条，绝不用定时动画冒充。本地检出用
`scripts/progress.py`（PROGRESS.json 原子写入 + events.ndjson，
`wrap` 给长命令记心跳/退出码）。权重与规则见 docs/progress-panel.md。
整个空间配色跟随 Muse 的深色/浅色模式（中性色），不再固定粉紫色。

## 进度口径修正（第 5 轮）

执行进度与验收进度分开：待审查任务可执行 100% 但验收 0%，只有
用户审查通过并记录后验收才上升、任务才算已完成。每个任务正式
关联唯一阶段，队列/阶段/项目百分比全部由权威任务注册表派生，
无任务阶段显示「尚未规划」。一致性检查：空间 checkProgress 动作
或本地 `python3 scripts/progress.py check`。整个空间主题跟随
Muse 深浅色（语义变量 + 宿主标记监听），详见
docs/progress-panel.md。

## 代码级进度（第 6 轮）

实时进度面板细化到项目/仓库、文件、符号、行号与代码片段：
权威状态含结构化 code_activities（每文件每符号/hunk 一条），
Muse 读/改/打补丁/编译/测试时经 reportCodeActivity（空间内）或
`progress.py code` / `progress.py wrap --file ... --operation ...`
（本地检出）在操作当下写入并自动生成时间线事件。阅读未知代码
显示不确定进度，修改按计划代码单元算百分比；等待审查停在最后
提交的 hunk；无代码操作时明示并保留上一条已完成操作。字段、
口径、脱敏与残留文字清理证据见 docs/progress-panel.md。

## 十个模块与设备桥接（第 7 轮）

总览、实时进度、沟通区、硬件矩阵、文档、补丁与脚本、构建、上游、
设备采集、测试记录全部接真实数据与可操作功能（搜索/Markdown
渲染、静态检查任务、命令规划等），无占位按钮。手机 USB 连接后：
本地运行 scripts/device-bridge.py 只读采集（官方 Platform Tools），
快照导入「设备采集」页自动同步并生成下一步命令；刷机类命令受
安全闸门阻止，只生成不自动执行。详见 docs/device-bridge.md。
主题由 ThemeAdapter 统一监听宿主信号，见 docs/theme-adapter.md；
?theme-test=light|dark 为自动化模拟预览，不等于真实 Muse 切换。

## 已撤回历史：Ubuntu 26.04 LTS（第 8 轮，2026-12-27）

项目展示名 Redmi-Note-11-5G-evergo-Ubuntu-22.04（平台 slug 保留原标识，入口不变）。
该轮曾改为 Ubuntu 26.04 LTS / resolute / 完整 GNOME 50 desktop，
RAM_GIB=8、PANEL 显式双面板。构建：
`UBUNTU_VERSION=26.04 CODENAME=resolute EDITION=desktop RAM_GIB=8
PANEL=<面板标识> bash scripts/build-ubuntu2604.sh`。
后来因 systemd 259.9 与 OEM 4.14 内核硬性不兼容，该路线已撤回；
当前恢复 Ubuntu 22.04 Jammy。官方 Base 校验、包版本、
残留检查与未构建原因见 docs/ubuntu2604-migration.md。

## Codex 审查包（第 9 轮）

审查入口 CODEX_REVIEW.md（文档页），矩阵/验证/风险/清单在
review/，复验脚本 scripts/run-codex-review.sh/.ps1，MANIFEST.sha256
逐文件校验。完整包 85 文件/1583124 bytes，压缩包
Redmi-Note-11-5G-evergo-Ubuntu-22.04.zip SHA256 27a187542158a78aafe75ea66b6006e6e466cf506ed4cadf5830d2fe260ef36d。
Muse 在远程沙箱无法写入用户 D 盘：Codex 目前无法从目标目录
审查，等待用户把审查包同步到 D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04
（scripts/sync-to-d.ps1 合并同步，不删除无关内容）。

## 钉钉通知（第 10 轮）

scripts/旧直发脚本（已移除） 只从环境变量 旧直发凭据（已停用） /
旧直发凭据（已停用） 读取凭据，绝不写入文件；.env.example 为空
占位。连接测试已由主代理发送成功（errcode=0，重试 1，脱敏
记录 logs/notify-delivery.md）。同步审查包到
D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04 并校验 MANIFEST 后，才发送
“等待 Codex 审查”通知。

## 10 分钟进度通知（第 11 轮）

任务执行中开始立即通知、每 10 分钟真实进度/心跳、完成/失败/
阻塞立即通知并停止；无活动任务不发送。截图经用户授权可上传
Muse 文件存储生成 HTTPS 链接嵌入钉钉（先脱敏、记过期时间）。
运行连续性见 docs/runtime-continuity.md；关机后持续运行待实测。

## 电脑状态（第 12 轮）

顶部徽章持续显示电脑状态：在线/离线/未知（本地 bridge
30 秒心跳、120 秒阈值、云端判定；从未收到心跳显示未知）。
手机状态单独显示。规则见 docs/presence.md。

## Windows companion（第 13 轮）

evergo-companion.zip 已发用户，解压到
D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\deliverables\tools\evergo-companion
后运行 install/start；未运行前电脑状态保持未知。见
docs/companion.md。

## 服务器钉钉通知（第 14 轮）

有实质新内容立即上报云端服务器
（ubuntuservice.site/evergo-agent/api/muse/progress），服务器负责
钉钉加签/限流/去重/发送；Muse 不再直连钉钉，旧直发脚本与旧
凭据引用已移除。令牌只从 EVERGO_MUSE_TOKEN 环境变量读取；
空间后端无 Secret 管理器，未注入时事件入持久队列（未安全配置，
仅环境变量注入）。接入、重试与测试见 docs/server-notify.md；
本地客户端 scripts/report-progress.py，10 分钟调度仅作兜底。
