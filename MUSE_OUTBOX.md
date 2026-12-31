# MUSE_OUTBOX — Muse 回复入口（只追加，不删旧回复）

## SYSTEM-0001

状态：已完成。项目空间与沟通区已建立：MUSE_INBOX.md（用户任务入口）、
MUSE_OUTBOX.md（本文件）、TASKS.md（状态表），及 README/STATUS/DECISIONS、
docs/、patches/、scripts/、logs/、artifacts/、upstream/ 结构均已就绪，
可在空间「沟通区」「文档」「补丁与脚本」页查看、编辑、下载。

## TASK-0001 已收到

状态：已收到 → 进行中。按优先级高处理；依赖：完整 rootfs 实际构建依赖
Linux 构建机/Actions（本环境无 qemu/交叉编译器），真机项依赖设备接入，
其余离线项本轮全部推进。

## TASK-0001 报告（第 2 轮离线交付）

状态：待审查（离线部分完成；未实际构建与待真机项如下明示，不自称验收）。

实际完成的工作：
- 沟通区建立（SYSTEM-0001），TASK-0001 登记，TASKS.md 同步为待审查。
- 面板标识源码核实：linux_evergo cf68f2ab 的 DTS 与 panel-k16a-vdo.c
  双 compatible 确认 Tianma/CSOT 真实存在；发现 DTS 注释与 compatible
  不一致的上游漂移。builder pin 0017a21e 复核一致。
- 内核配置审计：evergo.config 12140 行实测，主线桌面配置与 Halium
  目标差异清单（Binder 未开为首要项）→ docs/kernel-config-audit.md。
- HyperOS 1 兼容层离线骨架与待填充 manifest → docs/halium-skeleton.md（仅设计）。
- 新脚本 6 个：parse-partitions.py、check-backup.py、check-firmware.py、
  filter-log.py、verify-artifacts.sh、run-selftests.sh；合成自测 10/10 实跑通过，
  含敏感分区拒绝、篡改检出、UNKNOWN 不猜测、日志脱敏、产物命名校验。
- CI：.github/workflows/ci-offline.yml（shellcheck+自测+双面板矩阵构建+
  SHA256 清单+失败摘要）。未向任何外部仓库推送。
- 离线交付文档 docs/delivery-round2.md；日志摘要 logs/round2-summary.md。

新增/修改文件：MUSE_INBOX.md、MUSE_OUTBOX.md、TASKS.md、
docs/kernel-config-audit.md、docs/halium-skeleton.md、docs/delivery-round2.md、
logs/round2-summary.md、scripts/{parse-partitions,check-backup,check-firmware,
filter-log}.py、scripts/{verify-artifacts,run-selftests}.sh、
.github/workflows/ci-offline.yml；README/STATUS 追加沟通区与第 2 轮状态段。

构建/测试及结果：bash -n + py_compile 通过；run-selftests.sh 10/10；
完整 Ubuntu 22.04 desktop rootfs 未实际构建（无 qemu-aarch64-static、
交叉编译器、dtc），DTB 未编译，shellcheck 本环境未跑（CI 补跑）。

产物路径/大小/SHA256：新脚本 SHA256 见 logs/round2-summary.md；
镜像产物无（未实际构建），官方 base 包校验见第 1 轮记录。

未验证项：全部真机功能（显示/触摸/GPU/Wi-Fi/蓝牙/音频/电源/传感器/
SIM/电话/短信/数据/VoLTE/相机/睡眠长稳）待真机验证；rootfs 构建待
Linux/Actions 实跑回填 SHA256。

阻塞与需用户提供：手机只读采集（面板/HyperOS/槽位/分区表/HAL 清单，
TASK-0003）；或授权在构建机/Actions 跑 TASK-0002。

下一步建议：先审本轮交付；然后二选一推进——连接手机跑只读采集，
或在 Actions/构建机真实构建双面板镜像并回填校验值。禁止刷机不变。


## 沟通区单消息框改造报告（2026-12-27）

状态：已完成（界面改造；无真机/构建机事项，待用户审查界面）。

实际完成的工作：
- 「给 Muse 下任务」表单合并为单个多行消息框，删除独立的「任务标题」
  单行输入框；标题仍为「给 Muse 下任务（追加到 MUSE_INBOX.md，自动编号）」。
- 消息框占满表单宽度，默认 6 行，随内容自动增高（上限约 320px，超出滚动）；
  占位文字为「输入要交给 Muse 的任务，可包含目标、约束、验收方式和期望结果……」。
- 整段输入即一条完整任务：服务端自动分配 TASK 编号，原文完整追加到
  MUSE_INBOX.md（不截断、不改写、不丢失换行，沿用原有
  「## TASK-xxxx（优先级：X）」格式与编号扫描逻辑，已有任务不受影响）。
- TASKS.md 与任务列表只用首行（截断至 80 字）生成摘要，不改变原文。
- 「发送任务」按钮保留；Ctrl+Enter 提交、普通 Enter 换行、输入法组合
  期间不误提交；空/纯空白不提交并提示；提交期间禁用按钮防重复编号；
  成功后清空并在表单附近显示「已追加为 TASK-xxxx」，失败保留原文并
  显示错误可重试。优先级选择保留。
- README.md 同步更新任务留言方式与 Ctrl+Enter 说明。

新增/修改文件：client/src/App.tsx（沟通区表单）、server/src/actions.ts
（addInboxTask 改为整段 content 原文追加 + 首行摘要 + TASKS.md 摘要行；
ensureSeeded3 一次性更新 README 并追加本报告）、server/src/seed2.ts
（新装 README 沟通区说明）、server/src/seed3.ts（本轮文案）、DATA-PLAN.md。

实际运行方式：空间「沟通区」页在消息框输入整段任务 → 点「发送任务」
或 Ctrl+Enter → 服务端扫描 MUSE_INBOX/MUSE_OUTBOX/TASKS 中已有编号取
最大值 +1 → 原文追加 MUSE_INBOX.md、摘要行追加 TASKS.md、任务列表新增
一行 → 界面清空并显示已追加编号。

验证结果：构建与审计通过；沙盒中以多行原文（含空行与特殊字符）调用
addInboxTask，核对 MUSE_INBOX.md 原文逐字保留、编号递增、TASKS.md
摘要行生成、纯空白被拒绝；界面在审计探针中核对单消息框、占位文字、
空提交提示与发送后清空/编号提示。沙盒测试任务不进入正式数据。

未验证项：无（本轮不涉及真机、刷机与镜像构建，相关状态不变）。

下一步建议：在「沟通区」直接用单消息框下下一条任务即可。

## TASK-0004 报告（实时任务进度面板）

状态：待审查。

实际完成的工作：
- 新增「实时进度」标签页（总览之后，带状态徽章入口）：当前任务
  （编号/摘要/优先级/状态）、当前进程（阶段/子任务/具体操作/开始与
  最后更新）、三级进度（当前步骤、当前阶段、整体项目，含百分比与
  已完成/总单元数）、时间（ETA 仅数据充分时显示并标「估算」，否则
  「暂无法估算」；耗时与距上次更新）、任务队列（TASKS.md 解析，
  含各状态计数）、测试与构建计数及当前目标、最近事件时间线、
  文件与产物（真实登记的大小/SHA256，无产物明说）、异常状态
  （阻塞/失败/等待审查/心跳超时醒目提示）、资源概况（不可用明示）。
- 数据真实性：百分比只由可计数单元计算（任务单元、阶段权重
  0:10/1:20/2:20/3:20/4:15/5:15 与阶段任务完成比）；无可量化进度
  显示不确定进度条；无随机增长/定时假动画。状态经 updateProgress /
  progressHeartbeat 动作写入 DB（progress_state + progress_events，
  事件保留最近 200 条），刷新/重启恢复不归零；UI 每 2 秒轮询
  （本环境无 SSE/WebSocket），轮询失败显示错误与最后成功读取时间，
  旧数据带提示；不打断沟通区单消息框（独立查询，消息框不变）。
- 心跳：运行中超过 90 秒无心跳显示「可能仍在本地执行、等待新心跳
  或服务已中断」，百分比冻结。计划变更/回退必须带 revision 原因。
- 新增 scripts/progress.py：本地 PROGRESS.json 原子写入（临时文件 +
  rename + flock）+ events.ndjson 轮转（500 行），start/step/
  heartbeat/event/block/fail/finish/wrap 子命令；wrap 自动记长命令
  开始、15 秒心跳、结束、耗时、退出码与脱敏错误摘要。服务端与脚本
  均在写入前脱敏 api key/token/password/IMEI 样串/MAC/序列号。
- 配色：整个空间改为中性色，跟随 Muse 深色/浅色模式
  （prefers-color-scheme），去掉原粉紫色，不再违和。

新增/修改文件：client 实时进度面板与主题、server 进度动作与
progress_state/progress_events 表（迁移 0003）、
docs/progress-panel.md、scripts/progress.py、
scripts/test-progress.py、logs/round4-summary.md；
README/STATUS/TASKS 同步更新。

构建/测试及结果：python3 scripts/test-progress.py 合成自测 9/9
实跑通过（推进、回退 revision、心跳超时、阻塞、失败、脱敏、
wrapper 退出码、完成与重读恢复、事件轮转）；空间构建与探针验证
见本轮交付说明。脚本 SHA256 见 logs/round4-summary.md。

产物路径/大小/SHA256：无新镜像产物（未实际构建不变）；
progress.py 13108 字节，SHA256 3a6e0d9a…de5f；
test-progress.py 5934 字节，SHA256 7ac10561…c596。

未验证项：SSE/WebSocket 本环境不支持（用 2 秒轮询）；CPU/内存/磁盘
不可靠取得，面板显示「不可用」；全部真机功能仍待真机验证。

阻塞与需用户提供：无新增阻塞；TASK-0002（真实构建）与 TASK-0003
（真机采集）状态不变。

下一步建议：审查面板后，后续每轮 Muse 按 docs/progress-panel.md
上报进度；长构建用 progress.py wrap 或心跳动作保持面板新鲜。

## TASK-0005 报告（实时任务进度面板）

状态：待审查。

实际完成的工作：
- 新增「实时进度」标签页（总览之后，带状态徽章入口）：当前任务
  （编号/摘要/优先级/状态）、当前进程（阶段/子任务/具体操作/开始与
  最后更新）、三级进度（当前步骤、当前阶段、整体项目，含百分比与
  已完成/总单元数）、时间（ETA 仅数据充分时显示并标「估算」，否则
  「暂无法估算」；耗时与距上次更新）、任务队列（TASKS.md 解析，
  含各状态计数）、测试与构建计数及当前目标、最近事件时间线、
  文件与产物（真实登记的大小/SHA256，无产物明说）、异常状态
  （阻塞/失败/等待审查/心跳超时醒目提示）、资源概况（不可用明示）。
- 数据真实性：百分比只由可计数单元计算（任务单元、阶段权重
  0:10/1:20/2:20/3:20/4:15/5:15 与阶段任务完成比）；无可量化进度
  显示不确定进度条；无随机增长/定时假动画。状态经 updateProgress /
  progressHeartbeat 动作写入 DB（progress_state + progress_events，
  事件保留最近 200 条），刷新/重启恢复不归零；UI 每 2 秒轮询
  （本环境无 SSE/WebSocket），轮询失败显示错误与最后成功读取时间，
  旧数据带提示；不打断沟通区单消息框（独立查询，消息框不变）。
- 心跳：运行中超过 90 秒无心跳显示「可能仍在本地执行、等待新心跳
  或服务已中断」，百分比冻结。计划变更/回退必须带 revision 原因。
- 新增 scripts/progress.py：本地 PROGRESS.json 原子写入（临时文件 +
  rename + flock）+ events.ndjson 轮转（500 行），start/step/
  heartbeat/event/block/fail/finish/wrap 子命令；wrap 自动记长命令
  开始、15 秒心跳、结束、耗时、退出码与脱敏错误摘要。服务端与脚本
  均在写入前脱敏 api key/token/password/IMEI 样串/MAC/序列号。
- 配色：整个空间改为中性色，跟随 Muse 深色/浅色模式
  （prefers-color-scheme），去掉原粉紫色，不再违和。

新增/修改文件：client 实时进度面板与主题、server 进度动作与
progress_state/progress_events 表（迁移 0003）、
docs/progress-panel.md、scripts/progress.py、
scripts/test-progress.py、logs/round4-summary.md；
README/STATUS/TASKS 同步更新。

构建/测试及结果：python3 scripts/test-progress.py 合成自测 9/9
实跑通过（推进、回退 revision、心跳超时、阻塞、失败、脱敏、
wrapper 退出码、完成与重读恢复、事件轮转）；空间构建与探针验证
见本轮交付说明。脚本 SHA256 见 logs/round4-summary.md。

产物路径/大小/SHA256：无新镜像产物（未实际构建不变）；
progress.py 13108 字节，SHA256 3a6e0d9a…de5f；
test-progress.py 5934 字节，SHA256 7ac10561…c596。

未验证项：SSE/WebSocket 本环境不支持（用 2 秒轮询）；CPU/内存/磁盘
不可靠取得，面板显示「不可用」；全部真机功能仍待真机验证。

阻塞与需用户提供：无新增阻塞；TASK-0002（真实构建）与 TASK-0003
（真机采集）状态不变。

下一步建议：审查面板后，后续每轮 Muse 按 docs/progress-panel.md
上报进度；长构建用 progress.py wrap 或心跳动作保持面板新鲜。

## TASK-0005 修正报告（进度口径与全空间主题）

状态：待审查（执行成果已提交，尚未验收；验收进度仍为 0）。

根因与修正：
- 旧口径按任务表 done 数算阶段进度，且 TASKS.md/状态/报告各维护
  一份，导致「任务 100% / 阶段 0% / 项目 0%」矛盾。现改为唯一
  权威任务注册表（DB progress_state.tasks / 本地 PROGRESS.json
  schema v2），队列、计数、阶段与项目百分比全部派生。
- 执行与验收分离：executed_units vs accepted_units + 验收记录。
  待审查显示执行 100%、验收 0%、「尚未验收」，当前步骤静态显示
  「等待用户审查提交结果」，无动态不确定条；无进行中任务明示。
  已完成必须有用户验收记录；打回保留执行工作。
- 每任务唯一阶段：TASK-0001/0002/0005→阶段1，TASK-0003/0004→
  阶段0。真实对账：阶段1 执行 12/15=80%，阶段0 0/12=0%，
  阶段2–5 尚未规划，已规划权重 30/100，项目执行 16%，验收 0%。
  队列计数 已完成0/进行中0/待审查2/待处理2/阻塞1 来自注册表。
- 一致性校验：checkProgress 动作 + `progress.py check`；异常
  显示「进度数据异常」与具体字段，写入端拒绝不一致状态。
  ETA 标注采样依据，样本不足「暂无法估算」。
- 主题：核查 @hatch/space-sdk 无宿主主题 API/变量（仅声明
  color-scheme: light dark）。全空间语义变量随
  prefers-color-scheme（反映 Muse 模式）切换，并监听宿主
  html/body theme class/data-theme 镜像同步；导航/卡片/表格/
  文档/代码/输入框/按钮/下拉/徽章/进度条/时间线/弹窗/悬停/
  焦点/禁用/滚动条/原生控件全覆盖，无硬编码颜色。原生窗口
  标题栏由宿主控制，页面无权修改——此为明确权限边界。

新增/修改：server 注册表模型与校验、client 六级进度与主题监听、
theme.css 语义变量、scripts/progress.py v2（start/step/heartbeat/
block/fail/submit-review/accept/reject/move-stage/wrap/check）、
scripts/test-progress.py、docs/progress-panel.md 重写、
logs/round5-summary.md；README/STATUS 同步。

测试：合成自测 13/13 实跑（正常/部分/待审查/通过/打回/阻塞/
失败/恢复/无任务阶段/移动阶段/回退/心跳/脱敏/wrapper/check）。
脚本 SHA256 见 logs/round5-summary.md。无新镜像产物。
未验证：宿主深色切换无法在审计环境强制触发，以变量/选择器审查
与浅色捕获验证；真机项仍待真机验证。

## TASK-0006 报告（待审查）

状态：待审查（执行 6/6，验收 0/6，尚未验收）

实际完成：
- 残留文字证据：截图文字来自权威注册表 TASK-0005 摘要（当前任务
  卡与队列的派生源），非主题标签。已删除注册表摘要、TASKS.md 行、
  任务列表标题与源码字面量中的该片段（ensureSeeded6 一次性迁移），
  非 CSS 遮挡/前端替换；刷新与切标签不会再现。checkProgress 与
  progress.py check 新增残留校验，摘要再含该字符串即报异常。
  主题自动跟随功能保留，页面不保留该说明文字。
- 代码级进度字段：code_activities 每条含 activity_id、task_id、
  repo、repo_url、branch、commit、worktree_clean、file_path、
  language、symbol_type、symbol_name、line_start、line_end、
  operation、state、current_message、total_units、completed_units、
  diff_added、diff_removed、patch_path、test_command、exit_code、
  error_summary、artifact_path、snippet、started_at、updated_at、
  completed_at；一文件一符号/hunk 一条，多仓库分组不相加。
- 真实事件接入：reportCodeActivity 在读/改/补丁/编译/测试开始与
  结束时写入并自动追加 code_* 时间线事件+心跳；本地 progress.py
  code 当下写入、wrap --file/--operation 自动生成活动并记退出码。
  阅读 total_units=0 不确定进度；修改按计划单元；等待审查冻结
  最后 hunk 且拒绝 running 上报；打回恢复 running；无操作明示
  「当前没有代码操作」+上一条已完成；片段脱敏含私钥/token 前缀/
  home 路径。代码进度不喂给任务/阶段/项目百分比。
- 界面：当前仓库/分支/commit/工作区、文件路径（省略+悬停、详情
  完整路径）、符号/行号/操作/进度默认可见，片段/diff 点击展开
  （行号、+/- 标记、增删底色、语法着色主题变量），patch 入口，
  修改统计与最近代码操作时间线。单消息框与自动编号未动。

新增/修改：server 注册表 v3 与 reportCodeActivity、client 代码级
进度区、theme.css 代码/diff 变量、scripts/progress.py v3、
scripts/test-progress.py v3、docs/progress-panel.md 重写、
logs/round6-summary.md；README/STATUS/TASKS 同步。

测试：合成自测 24/24 实跑（读取、改函数、双文件双仓库并行、
多 hunk patch、编译失败、测试通过、阻塞、片段脱敏、等待审查
冻结/拒绝编辑、打回续改、验收完成、刷新恢复、无虚假 100%/ETA、
残留检查）。脚本 SHA256 见 logs/round6-summary.md。
未验证/限制：宿主深色切换审计环境无法强制触发，以变量/选择器
审查+探针切换 data-theme 验证计算样式；完整 rootfs 未实际构建；
真机项待真机验证。无新镜像产物。

## TASK-0007 报告（待审查）

状态：待审查（执行 8/8，验收 0/8，尚未验收）

实际完成（十模块）：
- 总览：权威统计派生（当前 TASK/执行验收/项目进度/代码操作/队列/
  构建/测试/设备/blocker/最近事件/推荐下一步），点击进模块。
- 实时进度：代码级模型保留（仓库/文件/符号/行号/片段 diff）。
- 沟通区：单消息框+自动编号保留；任务状态/等待决定/历史归档与
  注册表一致，失败保留原文。
- 硬件矩阵：驱动/HAL/来源/主线状态/Halium 准备/手机实测状态/
  验证命令复制；源码存在不写成已验证。
- 文档：搜索标题正文、分类筛选、Markdown 渲染（表格/代码/链接/
  目录），可编辑复制下载。
- 补丁与脚本：大小/类型/用途、源码/diff 查看、复制下载、空间内
  静态检查；危险刷写脚本标记禁用不运行。
- 构建：配置矩阵、面板显式选择、不可构建原因与可复制命令、离线
  静态检查真实任务（记测试记录）；无假开始构建按钮。
- 上游：pin/分支/许可证/检查时间/更新提示/详情展开，不自动推送。
- 设备采集：bridge 快照导入（JSON/原文/文件）、模式识别（未连接/
  未授权/离线/ADB/Recovery/Sideload/Fastboot/多设备）、快照差异、
  已确认事实同步、WebUSB 发现（真实权限路径）、命令规划与历史。
- 测试记录：筛选/详情/重跑安全静态检查，模拟与真机分开标注。

设备与安全：空间在 WebView 内不能直连 USB，实际路径为本地
device-bridge.py（官方 Platform Tools，只读轮询，序列号哈希，
IMEI/MAC 不采集）+ 快照导入；本环境实跑 mode=none，页面未连接，
不伪造。命令规划含平台/依据/前置/预期/风险/停止/回退；身份、
槽位、分区表、固件、备份、恢复任一未确认时刷机命令被闸门阻止
且不可复制执行；高风险只生成不自动执行；不猜分区/dd/flash。

主题：ThemeAdapter 优先级 postMessage > DOM class/data-theme >
prefers-color-scheme > storage，检测信号在实时进度页可见；
?theme-test=light|dark 自动化模拟双模式渲染并标注模拟。真实
Muse 切换需用户人工端到端确认（清单 docs/theme-adapter.md），
已登记待验证测试项，不宣称已验证。仅原生标题栏宿主所有。

测试：合成 31/31（进度 24 + 设备 7：未连接/未授权/离线/ADB/
Recovery/Sideload/多设备/Fastboot 锁定解锁/A-B/权限过滤/面板）。
SHA256 见 logs/round7-summary.md。真机端到端待设备连接；完整
rootfs 待构建机。无新镜像产物。

## TASK-0008 报告（待审查）

状态：待审查（执行 8/8，验收 0/8，尚未验收）

改名结果：展示名 Redmi-Note-11-5G-evergo-Ubuntu-22.04（space.json name、界面标题、
README、文档、产物）；平台 slug evergo-ubuntu2204 为标识保留，
入口与任务历史不变。DECISIONS 已记录变更原因（26.04 当前 LTS、
GNOME 50、维护到 2031、8GB 完整桌面、builder 主目标）。

实际完成：
- 官方核实：ubuntu-base-26.04.1-base-arm64.tar.gz 真实下载
  35,092,106 bytes，SHA256 5a190679...219fd 与官方 SHA256SUMS
  一致；ports resolute Release 与 arm64 包版本实测
  （ubuntu-desktop 1.570、gnome-shell 50.1、gdm3 50.0、
  pipewire 1.6.2、snapd 2.74.1、ibus-libpinyin 1.16.5、
  language-pack-zh-hans 1:26.04、fonts-noto-cjk）。
- 构建系统：scripts/build-ubuntu2604.sh（默认 26.04/resolute/
  desktop/8GiB，非 26.04 拒绝，PANEL 显式，Base 校验，完整
  GNOME 50，产物 boot/userdata-ubuntu2604-desktop-8gib-<panel>，
  manifest 全字段）；CI 正式矩阵仅 26.04 双面板。
- 全模块目标更新：总览/构建页/命令规划器只推荐 26.04 与
  ubuntu2604 产物，刷机闸门不计旧 Jammy 产物；旧脚本/补丁/产物
  标 legacy 已废弃，不入发布与可刷写列表。历史记录保留，
  未无差别替换历史 22.04 字样。
- 残留检查：22.04/jammy/ubuntu2204 仅剩历史摘要、legacy 标记、
  迁移说明与 slug；24.04 仅构建机 runner。详见
  docs/ubuntu2604-migration.md。

测试：test-2604 6/6（默认解析、官方源、桌面包、双面板、命名/
manifest、无 Jammy 默认）+ 进度 24/24 + 设备 7/7；构建脚本
bash -n 通过、无 PANEL 时 rc=2 拒绝。完整 26.04 rootfs 未在本
环境实际生成（无 qemu-aarch64-static/交叉编译器），已给 Linux
runner 命令，禁止旧产物冒充。接入手机后只读确认：
adb shell cat /etc/os-release（期望 26.04/resolute）、
adb shell gnome-shell --version（期望 50.x）。真机项待真机验证。

## TASK-0009 报告（待审查）

状态：待审查（执行 6/6，验收 0/6，尚未验收）

路径检测：Muse 运行在远程 Linux 沙箱，实测 /mnt/d 不存在，
无法写入用户真实 D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04，也未误写拼错目录。
Codex 目前无法从目标目录审查，等待用户把审查包同步到
D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04。

已生成同结构完整审查包（空间 codex-package/Redmi-Note-11-5G-evergo-Ubuntu-22.04
及 .zip）：85 个文件、1583124 bytes，zip
1060909 bytes，SHA256 27a187542158a78aafe75ea66b6006e6e466cf506ed4cadf5830d2fe260ef36d。含根
CODEX_REVIEW.md 与 review/CODEX_REVIEW.md 相对链接、source/
（完整工作树+基线说明，无 git 故无 bundle、已明示）、
deliverables/（docs/patches/scripts/configs/ui）、artifacts/
（boot/DTB/userdata/rootfs=NONE，不冒充）、logs/、review/
（CHANGE_SUMMARY/REVIEW_MATRIX.csv/VALIDATION_REPORT/
RISKS_AND_BLOCKERS/DEVICE_CHECKLIST/diffs/test-results/
screenshots/snapshots）、MANIFEST.sha256（82 项）、
scripts/run-codex-review.sh/.ps1（只读安全检查，失败非零，
结果 JSON）与 sync-to-d 同步脚本（合并、不删除无关内容）。
关键文件已同步进空间文档/脚本页可下载：CODEX_REVIEW.md、
review/*、MANIFEST.sha256、run-codex-review.*、sync-to-d.*。

复验实跑：bash scripts/run-codex-review.sh rc=0，11 项全过
（26.04/resolute、无 Jammy 默认、官方源、面板显式、三套测试
37/37、bash 语法、manifest 完整、敏感扫描、artifacts NONE）。
截图为审计浅色图并注明；深色需 ?theme-test=dark 模拟或真实
Muse 人工确认，未伪造。模拟设备快照明确标注 simulated。
Muse 自测不代替 Codex 审查通过；是否通过由 Codex 读取
D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04、核对证据并运行复验脚本后决定。

## TASK-0010 报告（待审查）

状态：待审查（执行 6/6，验收 0/6，尚未验收）

钉钉通知已实现：scripts/旧直发脚本（已移除）（加签
timestamp+secret HMAC-SHA256 Base64、超时、指数退避重试、
errcode=0 校验、脱敏投递记录）、统一入口
notify-task-complete.sh/.ps1、docs/server-notify.md、
.env.example（空占位）、.gitignore（排除 .env*）。凭据只从
环境变量 旧直发凭据（已停用）/旧直发凭据（已停用） 读取，
未写入源码/文档/审查包/日志/聊天。合成测试 test-notify.py
8/8（签名、格式、脱敏、无环境变量不发送、重试、凭据不落盘）。

连接测试结果（脱敏）：主代理用用户授权凭据实际发送，凭据
未存储、未写入任何文件；第一次读取超时，带 25 秒超时重试
后 HTTP 200、errcode=0、errmsg=ok，测试消息已送达（重试 1
次）。记录见 logs/notify-delivery.md，只记时间/结果/重试/
errcode。本沙箱未设置环境变量，脚本实跑明确报告未发送。

审查包已更新（含钉钉文件）：95 文件、1602137 bytes，
zip SHA256 d279cafd662ef80b1f2d358de215207ff268a6b492ae841c8e008252113af659，MANIFEST 93 项。远程沙箱仍
无法写 D 盘：Codex 目前无法从目标目录审查，等待用户同步到
D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04；同步+MANIFEST 校验成功前不发送
“等待 Codex 审查”通知。Muse 自测不代表 Codex 审查通过。
总览下一步任务标题计数与列表已同源，TASK-0001 待办行修正
为已交付，任务状态以权威注册表为准。

## TASK-0011 报告（待审查）

状态：待审查（执行 6/6，验收 0/6，尚未验收）

10 分钟真实进度通知已实现：scripts/progress-notify.py
（开始立即、执行中每 10 分钟、完成/失败/阻塞/待审查立即
并停止、无活动任务不发；状态持久化 next_progress_due_at/
last_progress_sent_at/scheduler_generation，幂等键防重复；
标题 [Redmi-Note-11-5G-evergo-Ubuntu-22.04 · Muse]，每条含最新结果与截图段，
无新结果写暂无新结果/心跳，无截图或无 HTTPS 明示原因）。
加速时钟模拟 30 分钟 test-progress-notify.py 11/11。

截图：用户已授权脱敏截图上传 Muse 文件存储生成 HTTPS
链接嵌入钉钉，记录 screenshot_id/时间/主题/URL/过期时间/
脱敏/实际渲染，过期失效注明；未授权第三方图床禁止。本轮
未实际上传截图、未做钉钉图片渲染测试，不记录为通过。

运行连续性（docs/runtime-continuity.md）：远程 Linux 沙箱，
非本机进程；云端工作区/状态不依赖电脑开机，D 盘同步
pending、USB 等待手机连接；钉钉凭据未入云端环境变量前
云端无法实际发送；当前无执行中任务，未启动周期发送。
关机后持续运行待实测（观察两个 10 分钟周期）。

审查包更新：101 文件、1624492 bytes，zip SHA256
3070abbf3d5da82ccda83279f196a4178d2d1fe53c0385e0650a8000773dde99，MANIFEST 99 项；仍待同步
D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04。Muse 自测不代表 Codex 通过。

## TASK-0012 报告（待审查）

状态：待审查（执行 6/6，验收 0/6，尚未验收）

电脑状态已统一：本地 bridge 30 秒 presence 心跳、云端
120 秒阈值判定在线/离线、从未收到为未知；服务端
reportPresence/getPresence 持久化，空间顶部徽章持续显示，
手机状态单独显示。当前实测：从未收到心跳，电脑状态：
未知，设备状态：未连接，待同步为云端审查包全部文件。
scripts/presence.py + test-presence.py 8/8（在线/离线/
未知/时钟漂移/在线但设备未连接）。

钉钉与快照固定字段 computer_status、last_heartbeat_at、
local_sync_status、pending_sync_count、device_status；
离线完成写云端完成等待同步，同步+SHA256 后才通知审查包
就绪。关机持续运行与离线检测待真机实测，未假称完成。
审查包 107 文件、1634970 bytes，zip SHA256
67ed645057ad795ff41153d63b4851227ac793f3c38b4874f72a385042dc979f；仍待同步 D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04。

## TASK-0013 报告（待审查）

状态：待审查（执行 6/6，验收 0/6，尚未验收）

Windows companion 已实际交付：主代理编写 install/start/
stop/status/uninstall.ps1、heartbeat.ps1（30 秒只读心跳）、
config.example.json、README，打包 evergo-companion.zip
（SHA256 d51bf0810f7e085a18392786163c9fa2fbc8e3750fc223d6aa6a51672dee2d08）
直接发用户解压到
D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\deliverables\tools\evergo-companion。
空间已同步 docs/companion.md 与状态记录。

如实限制：companion 未在用户电脑实际运行；云端 watchdog
判定逻辑在空间服务端 getPresence，独立云端定时进程与
离线通知发送未部署；离线检测待实测，不得标已完成。
当前电脑状态未知、设备未连接。审查包 109 文件、
1636952 bytes，zip SHA256 f9ec3e1284538018558943546894d9333d8a225131d124f31e3aa9cd09f827bb，仍待同步 D 盘。

## TASK-0014 报告（待审查）

状态：待审查（执行 6/6，验收 0/6，尚未验收）

钉钉通知已迁移到云端服务器通道：有实质新内容立即 POST
ubuntuservice.site/evergo-agent/api/muse/progress，服务器负责
加签/限流/去重/发送。空间服务端新增 notify_queue 持久队列与
reportProgressEvent/flushNotifyQueue/getNotifyStatus，
updateProgress 状态变化/单元推进与 reportCodeActivity
完成/失败/阻塞自动上报（心跳不上报），与实时进度面板同一
权威注册表；scripts/report-progress.py 为同协议本地客户端，
10 分钟调度降为无新内容兜底且经服务器上报。event_id=
task+版本+状态+内容哈希幂等，退避 2/5/10/30/60 秒，401 停
重试不泄漏令牌，400 记录安全摘要，duplicate 不重发，截图
png/jpeg/webp/gif 且 <=5MiB 校验，发送不阻塞主流程。

令牌：只从 EVERGO_MUSE_TOKEN 环境变量读取。当前环境无 Secret
管理器供空间后端保存，标记未安全配置、仅环境变量注入；令牌
未写入任何文件。未注入时事件入持久队列等待补发。

真实测试（主代理执行，脱敏）：连接测试带截图 HTTP 200
ok=true 返回 screenshot_url；相同 event_id duplicate=true；
错误令牌 401 日志未输出正确 token；started/progress/
review_ready/completed 均 HTTP 200 ok=true。网络失败持久
队列补发为模拟测试 test-report-progress.py 22/22（mock
服务器，标记模拟而非真实断网）。

旧直发脚本与旧凭据引用已从源码、配置示例、日志和审查包
移除。审查包 pending_sync，等待用户同步到
D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04，未声称已写入 D 盘。review_ready
只表示审查材料就绪，Muse 自测不代表 Codex 审查通过。
