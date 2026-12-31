# 服务器钉钉通知通道（Redmi-Note-11-5G-evergo-Ubuntu-22.04）

云端服务器负责钉钉加签、限流、去重和发送；Muse 不再直连钉钉，
旧直发脚本与旧凭据引用已移除，避免重复通知。

## 配置

- 上报地址：https://ubuntuservice.site/evergo-agent/api/muse/progress
- 方法：POST，Content-Type: application/json
- Authorization: Bearer <EVERGO_MUSE_TOKEN>
- 令牌只从环境变量 EVERGO_MUSE_TOKEN 读取（Secret 管理器/用户环境
  变量注入）；不得写入源码、README、TASK、日志、截图、Git bundle、
  审查包或聊天正文。.env.example 只有空占位。
- 当前空间后端无 Secret 管理器可保存该令牌：STATUS.md 标记
  「未安全配置，仅环境变量注入」；环境变量未注入时事件进入持久
  队列等待补发，不假称已发送。

## 什么时候上报

有实质新内容立即 POST，不等 10 分钟：任务真正开始、计划/新子阶段、
完成工作单元、代码/配置/文档 diff、构建/测试/静态检查新结果、
关键截图、阻塞/错误/需用户决定、审查包就绪、完成/失败/取消。
逐 token 输出、内部思考、重复轮询、无新内容心跳不上报；相同内容
靠 event_id 幂等去重。每条 POST = 用户在钉钉收到一条真实通知。
旧 10 分钟调度（progress-notify.py）只作无新内容兜底，且同样经
服务器上报，不直连钉钉。

## 请求 JSON

必需：event_id（task_id+内容版本+状态+内容哈希，全局唯一可幂等）、
project（固定 Redmi-Note-11-5G-evergo-Ubuntu-22.04）、task_id、status（started /
progress / review_ready / completed / blocked / failed）、title。
推荐：progress {overall_percent, current_percent, current}、message、
result、tests {passed, failed, unverified}、blocker、next_step、
screenshot {mime_type, data_base64}。
review_ready 只表示 Codex 审查材料就绪，自测不写成 Codex 已通过；
未同步 D 盘必须说明 pending_sync。

## 截图

重要结果尽量带一张最新脱敏截图：png/jpeg/webp/gif，解码后
<=5 MiB，过大先缩小/转 JPEG/WebP。不得含 token/Cookie/
Authorization/IMEI/完整序列号/MAC/私人路径。无截图省略并说明
原因，不提交空 Base64。服务器返回 screenshot_url 并自动嵌入
钉钉 Markdown；不自行上传公开图床。相同截图只发一次。

## 投递与重试

- HTTP 200 且 ok=true 才标记已提交；duplicate=true 已处理，
  不生成新 event_id 重发。
- 网络错误/5xx 进持久队列（空间 DB notify_queue / 本地
  report-progress.py 队列文件），2/5/10/30/60 秒退避。
- 401 停止重试并报告配置问题，错误消息不含令牌。
- 400 记录安全错误摘要，不无限重试。
- 重启恢复未提交队列；已成功不重复。发送不阻塞构建/Agent
  （短超时、先入队）。

## 接入点

- 空间服务端：reportProgressEvent（显式事件，含截图）、
  flushNotifyQueue（补发到期队列）、getNotifyStatus（配置/队列/
  最近投递，脱敏）；updateProgress 状态变化/单元推进与
  reportCodeActivity 完成/失败/阻塞自动生成事件，数据与实时
  进度面板同一权威注册表。心跳不上报。
- 本地/Agent：scripts/report-progress.py（同协议、同退避、
  持久队列文件）；progress-notify.py --report 为 10 分钟兜底。

## 真实测试（主代理实际执行，脱敏记录）

1. 连接测试 MUSE-NOTIFY-CONNECT-TEST 带脱敏截图：HTTP 200、
   ok=true、返回 screenshot_url。
2. 相同 event_id 重发：duplicate=true。
3. 错误令牌：401，日志未输出正确 token。
4. started/progress/review_ready/completed 四种真实事件
   （TASK-NOTIFY-MIGRATION）：均 HTTP 200 ok=true。
5. 网络失败持久队列补发：模拟测试验证（test-report-progress.py
   22/22，mock 服务器），标记模拟而非真实断网。
审查包只写「服务器认证通知已配置」与脱敏投递结果，不含令牌值。
