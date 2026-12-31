# STATUS

## 当前状态快照（2026-12-28）
- 当前目标：Ubuntu 22.04 LTS jammy + GNOME 42 + OEM 4.14.186。
- 原因：已实装的 26.04 userdata 含 systemd 259.9，其官方最低内核为 Linux 5.4；4.14 明确不受支持。22.04 的 systemd 249 最低内核为 3.13。
- 活动 26 构建脚本、测试、workflow 已移出活动树；归档在 `legacy/ubuntu2604`。活动 22 构建、校验、混合 ramdisk 工具和测试已落地。
- 手机：官方 HyperOS Android，ADB 在线，`_a`，BL 解锁；未改 super/vendor、基带、NVRAM、TEE、LK、preloader。
- 已完成：Actions run `52339966993` 双面板成功；实包 `systemd 249.11-0ubuntu3.23`、`GNOME Shell 42.9-0ubuntu2.5`；GitHub 离线 CI `52339464081` success。
- 本机混合 boot 候选已生成并通过 OEM 条目保留、动态库闭包、boot 分段和 AVB NONE 摘要校验，位于 `artifacts/ubuntu2204-hybrid-local-52339966993/`；未刷写。
- 当前缺：22.04 混合 boot 真机启动、显示/触摸/GPU/Wi-Fi/音频、Halium、电话/5G/相机。真机验收 0%。

---
以下仅为历史轮次附录。
# STATUS — 第 1 轮（阶段 0 + 阶段 1）

更新：2026-12-27。真机状态：未连接，无 HyperOS 版本/槽位/分区表/面板信息。

## 已验证 [本轮真实执行]

- 上游 evergo-distro-builder HEAD 0017a21e（GPL-3.0）已克隆审计：
  Ubuntu 26.04/resolute 硬编码共 6 处，关键 bug 是 distro-common.sh
  把 SUITE=resolute 写死，与 UBUNTU_VERSION 脱钩——设 22.04 会下载
  jammy base 却用 resolute 源装包，静默混源。
- 官方 ubuntu-base-22.04.5-base-arm64.tar.gz 已真实下载
  （27,671,306 字节），SHA256 与官方 SHA256SUMS 一致：
  075d4abd2817a5023ab0a82f5cb314c5ec0aa64a9c0b40fd3154ca3bfdae979f。
  包内 os-release 为 Ubuntu 22.04.5 LTS jammy，sources.list 指向
  ports.ubuntu.com jammy。
- jammy arm64 仓库存在 ubuntu-desktop 1.481、gdm3/gnome-shell 42.0、
  snapd 2.55.3、ibus-libpinyin、language-pack-zh-hans。
- 补丁 0001 已在上游克隆上真实生成并验证：git apply --check 通过；
  bash -n 通过；无 PANEL/错 PANEL/错 UBUNTU_VERSION/错 RAM_GIB 均以
  exit 2 拒绝（真实运行输出见 logs/round1-summary.md）。
- Halium 11 仓库已核：仅 README + Raj.txt，所指 device/kernel/vendor
  三仓不存在，workflow 未放入 .github/workflows，lunch 通用目标。
  结论：占位仓库，不可构建，无真机证据。

## 未验证 / 未实际构建

- 完整 Ubuntu 22.04 desktop rootfs：未实际构建。本环境无
  qemu-aarch64-static（apt 无候选包）、无 aarch64 交叉编译器。
  已提供 scripts/build-ubuntu2204.sh 与 GitHub Actions workflow，
  在 Linux 构建机或 Actions 上可跑；产物大小/SHA 待那次构建回填。
- 上游宣称的显示/触摸/Wi-Fi/音频等真机状态：未独立复现 [待真机验证]。
- 面板是 Tianma 还是 CSOT：未知，构建强制显式 PANEL。
- HyperOS 1 精确版本、内核版本、槽位、分区表、HAL 清单：未知。

## 失败与矛盾记录

- 上游 build.sh pin 内核 9b8da3d2，但 docs/KERNEL.md 写 pin 865d67f3，
  文档漂移，以 build.sh 为准并记为审计项。
- 上游 common 预装并 enable snapd，build.sh 后处理又 mask
  snapd.service/socket，与其 README 的 Snap 可用宣称矛盾；补丁已修。
- flash/flash.sh 与 README 刷机说明不一致（脚本刷 boot_b 并 set-active b，
  README 刷 boot_a+boot_b+userdata），且脚本注释仍写串口——刷机路径
  不可直接照抄，本项目本轮不刷机。

## 阻塞项

1. 无真机信息：面板、HyperOS 基线、分区表全缺（阶段 2 前必须补）。
2. 基带/相机在主线路线无驱动（CCCI/dpmaif、seninf/camsys 缺失），
   手机功能依赖路线 B 重建 Halium 基线，工作量月级。
3. 蓝牙无出厂地址，BlueZ 不可用，需从 vendor 侧取地址的方案。

## 下一轮最小可执行任务

在 GitHub Actions 或 Linux 构建机上跑 scripts/build-ubuntu2204.sh
（PANEL 先任选其一仅为验证构建，产物标注面板），回填产物大小与
SHA256；同时按 scripts/collect-device-info.sh 在真机 HyperOS 上做
只读采集，确定面板与基线。

## 第 2 轮（TASK-0001，2026-12-27）

- 已完成：沟通区（SYSTEM-0001）、面板标识源码核实、内核配置审计、
  Halium 离线骨架、6 个离线脚本与合成自测 10/10、CI 双面板矩阵、
  离线交付文档。详见 MUSE_OUTBOX.md TASK-0001 报告（待审查）。
- 未实际构建：完整 22.04 desktop rootfs / boot.img / DTB
  （本环境无 qemu-aarch64-static、交叉编译器、dtc）。
- 待真机验证：全部硬件与电话/相机功能；面板/HyperOS/分区表未知。
- 阻塞：TASK-0003 真机只读采集（无设备）；TASK-0002 待构建机/Actions。

## 第 4 轮（TASK-0004，2026-12-27）

- 新增「实时进度」面板：当前任务/进程/三级进度（步骤·阶段·项目）/
  ETA（数据不足显示暂无法估算）/任务队列/测试构建/最近事件/文件产物/
  异常与心跳超时/资源不可用明示；2 秒轮询，失败显示错误与最后成功
  读取时间；DB 持久化，刷新不归零。
- 新增 scripts/progress.py（原子写 PROGRESS.json + events.ndjson +
  长命令 wrapper）与 scripts/test-progress.py（合成自测 9/9 实跑）。
- 权重规则写入 docs/progress-panel.md；敏感字段写入前脱敏。
- 空间配色改为中性色并跟随 Muse 深色/浅色模式。
- 状态：待审查。未刷机；真机项仍全部待真机验证；完整 rootfs 仍未
  实际构建（TASK-0002），真机采集仍阻塞（TASK-0003）。

## 第 4 轮（TASK-0005，2026-12-27）

- 新增「实时进度」面板：当前任务/进程/三级进度（步骤·阶段·项目）/
  ETA（数据不足显示暂无法估算）/任务队列/测试构建/最近事件/文件产物/
  异常与心跳超时/资源不可用明示；2 秒轮询，失败显示错误与最后成功
  读取时间；DB 持久化，刷新不归零。
- 新增 scripts/progress.py（原子写 PROGRESS.json + events.ndjson +
  长命令 wrapper）与 scripts/test-progress.py（合成自测 9/9 实跑）。
- 权重规则写入 docs/progress-panel.md；敏感字段写入前脱敏。
- 空间配色改为中性色并跟随 Muse 深色/浅色模式。
- 状态：待审查。未刷机；真机项仍全部待真机验证；完整 rootfs 仍未
  实际构建（TASK-0002），真机采集仍阻塞（TASK-0003）。

## 第 5 轮（TASK-0005 修正，2026-12-27）

- 进度模型重做：唯一权威任务注册表，执行/验收分离，任务关联
  唯一阶段；阶段1 执行 80%（12/15）、阶段0 0%（0/12）、阶段2–5
  尚未规划、已规划权重 30/100、项目执行 16%、项目验收 0%。
  TASK-0001 与 TASK-0005 均待审查（执行 6/6、验收 0/6）。
- 一致性校验 checkProgress / progress.py check；异常时面板显示
  「进度数据异常」并列字段。合成自测 13/13 实跑。
- 全空间主题跟随 Muse 深浅色（SDK 无宿主主题 API，已核查；
  prefers-color-scheme + 宿主 class/data-theme 监听；原生标题栏
  为宿主权限边界）。
- 状态：待审查。未刷机；真机项待真机验证；rootfs 未实际构建。

## 第 6 轮（TASK-0006，2026-12-27）

- 残留界面文字已从数据源删除：它来自权威注册表 TASK-0005 摘要，
  注册表/TASKS.md/任务列表/源码字面量四处清理，check 新增残留
  校验；主题自动跟随保留，页面无该说明文字。
- 代码级进度上线：code_activities（schema v3）、reportCodeActivity、
  progress.py code/wrap 自动上报、面板仓库分组与片段 diff。
  TASK-0006 执行 6/6、验收 0/6，待审查；阶段1 执行 18/21≈86%，
  项目执行 ≈17%，验收 0%。合成自测 24/24。
- 完整 rootfs/boot/DTB 仍未实际构建；真机项待真机验证。

## 第 7 轮（TASK-0007，2026-12-27）

- 十模块全部可用（见 README 第 7 轮与 logs/round7-summary.md）；
  设备 bridge 快照导入、命令规划与安全闸门上线，本环境无
  adb/真机，实跑 mode=none，页面显示未连接，不载入模拟设备。
- ThemeAdapter 监听 postMessage/DOM/matchMedia/storage 并显示
  检测信号；双模式自动化模拟与真实 Muse 切换分开记录，真实
  切换待用户人工确认。原生标题栏为宿主所有，页面不控制。
- TASK-0007 执行 8/8、验收 0/8，待审查；阶段1 执行 26/29≈90%，
  项目执行 ≈18%，验收 0%。合成自测 31/31。
- 真机端到端、完整 rootfs 构建待设备/构建机。

## 第 8 轮（TASK-0008，2026-12-27）目标变更 26.04

- 展示名 Redmi-Note-11-5G-evergo-Ubuntu-22.04；目标 Ubuntu 26.04 LTS resolute /
  GNOME 50，硬件/Halium/基带策略不变，不宣称基带相机已解决。
- 官方 Base 26.04.1 arm64 真实下载校验一致；resolute 包版本
  实测（gnome-shell 50.1 等）。构建脚本/CI/命令规划器/产物命名
  全面 26.04，旧 22.04 标 legacy 已废弃。
- TASK-0008 执行 8/8、验收 0/8，待审查；阶段1 执行 34/37≈92%，
  项目执行 ≈18%，验收 0%。测试 2604 6/6 + 进度 24/24 + 设备 7/7。
- 完整 26.04 rootfs 未在本环境实际生成（无 qemu/交叉编译器）；
  真机项待真机验证。

## 第 9 轮（TASK-0009，2026-12-27）Codex 审查包

- 实测无 /mnt/d，无法直接写 D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04，未假称同步。
- 同结构审查包已生成：85 文件、1583124 bytes，zip
  SHA256 27a187542158a78aafe75ea66b6006e6e466cf506ed4cadf5830d2fe260ef36d；复验脚本 rc=0。
- TASK-0009 执行 6/6、验收 0/6，待审查；阶段1 执行 40/43≈93%，
  项目执行 ≈19%，验收 0%。等待用户同步审查包到 D 盘后 Codex 复审。

## 第 10 轮（TASK-0010，2026-12-27）钉钉通知

- 旧直发脚本（已移除） + 统一入口 + 文档 + .env.example/.gitignore；
  合成测试 8/8。连接测试主代理已送达（HTTP 200、errcode=0、
  重试 1）；本沙箱未设环境变量，脚本明确未发送。
- 审查包 95 文件/1602137 bytes，zip SHA256 d279cafd662ef80b1f2d358de215207ff268a6b492ae841c8e008252113af659；
  仍待同步 D 盘。TASK-0010 执行 6/6、验收 0/6 待审查；
  阶段1 执行 46/49≈94%，项目执行 ≈20%，验收 0%。
- 总览下一步任务计数与列表同源，TASK-0001 行状态已修正。

## 第 11 轮（TASK-0011，2026-12-27）10 分钟进度通知

- progress-notify.py 调度/幂等/心跳/截图段，加速模拟 11/11。
- 截图 HTTPS 授权已记录（Muse 文件存储，脱敏+过期记录）；
  本轮未实际上传/钉钉渲染，不假称通过。
- runtime-continuity：远程沙箱，D 盘/USB 关机不可用，
  关机后持续运行待实测。审查包 101 文件/1624492 bytes，
  zip SHA256 3070abbf3d5da82ccda83279f196a4178d2d1fe53c0385e0650a8000773dde99。TASK-0011 执行 6/6、验收 0/6；
  阶段1 执行 52/55≈95%，项目执行 ≈20%，验收 0%。

## 第 12 轮（TASK-0012，2026-12-27）电脑在线状态

- presence 心跳/阈值/未知判定 + 服务端 reportPresence/
  getPresence + 顶部徽章；当前电脑状态：未知（从未收到
  心跳），设备未连接，待同步为云端审查包。
- 合成测试 8/8；关机持续运行与离线检测待真机实测。
- 审查包 107 文件/1634970 bytes，zip SHA256 67ed645057ad795ff41153d63b4851227ac793f3c38b4874f72a385042dc979f。
  TASK-0012 执行 6/6、验收 0/6；阶段1 执行 58/61≈95%，
  项目执行 ≈20%，验收 0%。

## 第 13 轮（TASK-0013，2026-12-27）companion 同步

- evergo-companion.zip（SHA256 d51bf081…2d08）已由主代理
  发用户；未在用户电脑实际运行，离线检测待实测。
- 云端 watchdog 判定在空间服务端；独立定时进程/离线通知
  未部署。审查包 109 文件/1636952 bytes，zip SHA256
  f9ec3e1284538018558943546894d9333d8a225131d124f31e3aa9cd09f827bb。TASK-0013 执行 6/6、验收 0/6 待审查。

## 第 14 轮（TASK-0014，2026-12-27）服务器钉钉通知迁移

- 服务器认证通知已配置：主代理真实测试连接（带截图）HTTP 200
  ok=true 返回 screenshot_url、相同 event_id duplicate=true、
  错误令牌 401 未泄漏、started/progress/review_ready/completed
  均 HTTP 200。网络失败队列补发为模拟测试 22/22（mock）。
- 令牌安全状态：未安全配置，仅环境变量注入。当前环境无 Secret
  管理器供空间后端保存 EVERGO_MUSE_TOKEN；令牌未写入源码/
  README/TASK/日志/截图/审查包。环境变量未注入时空间事件入
  notify_queue 持久队列等待补发，不假称已发送。
- 旧直发通道已停用：旧脚本、配置示例、日志与审查包中的旧
  凭据引用已移除，避免重复通知。
- 审查包 pending_sync，仍待同步 D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04；
  未声称已写入 D 盘。TASK-0014 执行 6/6、验收 0/6 待审查。

- source/ UI/server 源码未交付，相关 TASK 降级为未交付/未完成，不列为待审查通过材料。

## 真机与构建状态（2026-12-27 Codex 交接）
- 设备 evergo 21091116AC CN，MT6833P，8GB，HyperOS OS1.0/V816.0.1.0.TGBCNXM，Android 13/API33，补丁 2024-02-01
- OEM 内核 4.14.186-perf-g75f5627fcaea；槽位 _a；VB orange，BL 已解锁；SELinux Enforcing；ADB uid2000 非 root
- 面板 UNKNOWN（vendor.panel.display=XINLI，不映射 Tianma/CSOT）；双面板 boot/DTB 分别生成后真机判定
- rootfs 真实构建已验证：Actions run 52076879736，Tianma 1325753251B sha256 c875cc32…，CSOT 1325741725B sha256 64f22c11…，GNOME Shell 50.1
- boot/DTB/initramfs=NONE，userdata=NONE，可刷写未完成，真机验证未开始。验收 0%
- 下一步：匹配 V816.0.1.0 的 Xiaomi GPL 内核源码/defconfig，OEM boot 包静态生成，ext4/sparse userdata 设计，root/备份方案待审查

## GPL 内核审计（2026-12-27）
- MiCode evergo-r-oss e5c8a6a6：Android R/2022，4.14.186，有 evergo_defconfig/evergo.dts/双面板驱动，缺 evergo/cust.dtsi，树不完整
- 与真机 HyperOS V816.0.1.0 / 内核 g75f5627fcaea 不匹配，仅参考，不作最终 OEM 基线
- boot/DTB/initramfs=NONE，userdata=NONE，可刷写未完成，真机未验证，面板 UNKNOWN，验收 0%
- 等待 V816.0.1.0.TGBCNXM 官方完整 Fastboot 包（D:\BaiduNetdiskDownload）离线解包分析
