# 实时进度面板：权威状态源、执行/验收口径、代码级进度与主题机制（第 6 轮修正）

## 唯一权威状态源

- 空间内：DB 中的结构化任务注册表（progress_state.tasks，每个 TASK
  一行：所属阶段、状态、total/executed/accepted 单元、验收记录、
  blocker）+ code_activities 代码活动 + progress_events 事件表。
  页面、任务队列、阶段进度、项目百分比、状态计数全部由注册表
  派生；TASKS.md 是派生视图，不再各自维护进度。更新经
  updateProgress / reportCodeActivity / progressHeartbeat 动作原子
  写入；checkProgress 动作做一致性校验。
- 本地检出：scripts/progress.py 写 PROGRESS.json（临时文件 + 原子
  rename + flock，schema_version=3，含同一注册表与 code_activities）
  与 events.ndjson（轮转 500 行）；`progress.py check` 是本地一致性
  检查命令，`code` 上报代码活动，`wrap` 给长命令记开始/15 秒心跳/
  结束/耗时/退出码，带 --file/--operation 时自动生成代码活动。
- UI 每 2 秒轮询 getProgress（本环境无 SSE/WebSocket）；刷新/重启
  从持久化状态恢复，不归零；轮询失败显示错误与最后成功读取时间。

## 执行进度 vs 验收进度

- 执行进度：已完成并提交的真实工作单元（executed_units）。
- 验收进度：用户审查并接受的单元（accepted_units），必须有
  acceptance_record；无记录时验收数强制为 0，状态不得为已完成。
- 待审查任务可显示执行 100%，同时明确「待审查 / 尚未验收」，
  当前执行步骤显示「等待用户审查提交结果」，无动态不确定进度条。
  只有用户明确审查通过（accept 记录）后验收才上升、任务才完成；
  打回（reject）回到进行中，已执行工作保留。
- 阻塞保留真实已完成单元，仍有 blocker 时执行不得为 100%；
  失败保留已完成数量与失败位置，不回退 0%、不显示完成。
- 没有进行中任务时面板明示「当前无执行中的任务」，旧任务不冒充
  正在执行。

## 阶段与项目计算

- 每个任务必须且只能属于一个阶段（stage 0–5，新任务上报必须带
  stage_num；移动阶段必须带 revision_reason）。
- 阶段执行进度 = 该阶段全部任务 executed 之和 / total 之和；
  阶段验收同理。阶段无已规划单元时显示「尚未规划」，不是算出的 0%。
- 项目执行/验收 = 阶段权重（0:10、1:20、2:20、3:20、4:15、5:15）
  × 各阶段比例，面板同时显示已规划权重（如 30/100），未规划阶段
  不冒充已完成也不无故拉低已规划部分的解释口径。
- 六级标签分开显示：当前步骤 / 当前任务执行 / 当前任务验收 /
  当前阶段执行 / 整体项目执行 / 整体项目验收。步骤 100% 不等于
  任务或项目完成。
- 当前真实数（2026-12-27 第 6 轮后）：TASK-0001（阶段1，执行 6/6、
  验收 0/6，待审查）、TASK-0005（阶段1，6/6、0/6，待审查）、
  TASK-0006（阶段1，6/6、0/6，待审查）、TASK-0002（阶段1，0/3
  待处理）、TASK-0003（阶段0，0/1 阻塞）、TASK-0004（阶段0，0/11
  待处理）。阶段1 执行 = 18/21 ≈ 86%；阶段0 执行 = 0/12 = 0%
  （有已规划单元且确实未执行）；阶段2–5 尚未规划。
  项目执行 = 20×18/21 ≈ 17%，项目验收 = 0%。
  此前「任务 100% / 阶段 0% / 项目 0%」的矛盾来自旧口径按任务表
  done 数算阶段，现已根除。

## 一致性校验（checkProgress / progress.py check）

验收数 ≤ 执行数；待审查验收 >0 必须有批准记录；已完成必须有验收
记录且验收数 = 总数；阻塞 + blocker 时执行 <100%；子步骤在
0–100%；每任务唯一阶段；当前任务在注册表内且状态一致；阶段权重
和 =100。发现冲突面板显示「进度数据异常」并列出具体字段，
updateProgress 拒绝写入不一致状态。

## ETA 与心跳

ETA 仅在当前任务至少两次真实单元推进记录后按平均每单元耗时
估算并标注采样依据；样本不足显示「暂无法估算」，不外推步骤
百分比。运行中心跳超 90 秒显示「可能仍在本地执行、等待新心跳
或服务已中断」，百分比冻结。

## 安全

写入前脱敏 api key/token/password/secret、Bearer、15 位 IMEI 样
串、MAC、序列号。资源占用（CPU/内存/磁盘）不可靠取得，显示
「不可用」。

## 主题：整个空间跟随 Muse 深浅色

已核查 @hatch/space-sdk：它声明 color-scheme: light dark，不提供
宿主主题 API 或主题 CSS 变量。因此机制为：Muse webview 的
prefers-color-scheme 反映应用明暗模式，语义变量（背景/一二级
表面/正文/次要与弱化文字/边框/分隔线/焦点环/成功/警告/危险/
进度轨道/代码背景）随媒体查询切换；同时监听宿主 html/body 的
theme class 与 data-theme 属性变化（MutationObserver）并镜像到
<html data-theme> 与 color-scheme，宿主若打标则立即同步、无需
刷新。导航、标签页、卡片、表格、硬件矩阵、文档/Markdown、代码块、
任务队列、消息输入框、按钮、下拉框、徽章、进度条、事件时间线、
弹窗、提示、悬停/焦点/禁用、滚动条与原生控件全部走同一组变量，
无硬编码暗色背景或白色文字。权限边界：Muse 应用最外层原生窗口
标题栏由宿主程序控制，页面无权修改；页面可控的内容区域全部
跟随。主题切换不重置布局与进度数据（仅 CSS 变量变化）。

## 代码级进度（第 6 轮，schema v3）

权威状态新增结构化 `code_activities`，每条记录一个文件内的一个
符号/hunk：activity_id、task_id、repo、repo_url、branch、commit、
worktree_clean、file_path（仓库相对完整路径）、language、
symbol_type（function/class/struct/dts_node/config/make_target/hunk
等）、symbol_name、line_start、line_end、operation（locate/read/
edit/apply_patch/generate/compile/static_check/test/rollback）、
state（pending/running/blocked/failed/waiting_review/done）、
current_message、total_units、completed_units、diff_added、
diff_removed、patch_path、test_command、exit_code、error_summary、
artifact_path、snippet（真实代码片段或 unified diff）、started_at、
updated_at、completed_at。一个操作涉及多个文件/符号时分别记录；
多仓库并行按仓库分组显示，不相加成一个百分比。

真实事件接入（不靠事后回忆）：

- 空间内：Muse 在开始读/改/打补丁/编译/测试时调用
  `reportCodeActivity`（state=running），结束时同 activity_id 再报
  done/failed/blocked；每次上报自动追加 `code_<operation>` 时间线
  事件并刷新心跳。任务等待审查时上报 running 被拒绝，必须先打回。
- 本地检出：`progress.py code --activity-id ... --operation read
  --file build.sh --lines 120-280` 在操作当下原子写入；
  `progress.py wrap --label 编译 --operation compile --file Makefile
  -- <命令>` 自动记录开始/心跳/结束/退出码/错误摘要并生成活动。

计算口径：单纯阅读/分析未知问题 total_units=0，显示「正在读取
build.sh 第 120–280 行」+ 不确定进度，不给阅读百分比；修改任务
按计划代码单元（函数/hunk/步骤）算百分比。代码级进度只是当前
步骤细节，永不喂给任务/阶段/项目百分比。任务进入等待审查时
running/blocked 活动冻结为 waiting_review，面板停在最后提交的
hunk 并明示「等待审查」，无编辑动画；阻塞/失败冻结 running 活动
并保留已完成单元；打回后 waiting_review 活动恢复 running 可继续
修改；验收完成活动转 done。没有运行中代码时显示「当前没有代码
操作」并保留上一条已完成操作及时间。修改统计（文件数/符号数/
hunk 数/+/- 行/已完成与待修改单元）由当前任务活动派生。

界面：默认突出当前仓库/分支/commit/工作区、文件路径（长路径省略
+ 悬停完整）、符号、行号、操作与进度；点击文件/符号展开片段，
unified diff 带行号、+/- 变更标记与增删底色，未修改读取内容与
增删行分开，语法着色走主题变量（--code-kw/str/num/com、
--diff-add/del-*），明暗两种模式都清晰；等待审查保留 patch 入口。

安全：snippet/message/命令写入前脱敏 api key/token/password/
secret、Bearer、私钥块、常见 token 前缀、15 位 IMEI 样串、MAC、
序列号与 home 绝对路径。

## 残留界面文字清理（第 6 轮）

截图中的残留文字来自权威任务注册表里 TASK-0005 的摘要（当前任务
卡与任务队列都由它派生），不是主题标签。已修正数据源：注册表
摘要、TASKS.md 行与任务列表标题中的该片段被删除（ensureSeeded6
一次性迁移 + 源码字面量修正），不是 CSS 遮挡或前端替换；刷新、
切标签、重新载入不会再出现。checkProgress 与 `progress.py check`
新增校验：任一任务摘要再含该残留字符串即报「进度数据异常」。
整个空间自动跟随 Muse 明暗主题的功能保留，页面上不保留该说明
文字。主题自动切换的验证：语义变量随 prefers-color-scheme 与
宿主 class/data-theme 监听切换（见上节），审计探针实测切换
data-theme 后计算样式随之变化且页面文本不含残留字符串。
