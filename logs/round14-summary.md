# 第 14 轮摘要（TASK-0014，2026-12-27）服务器钉钉通知迁移

- 通道迁移：Muse 不再直连钉钉；有实质新内容立即 POST 云端
  服务器（ubuntuservice.site/evergo-agent/api/muse/progress），
  服务器负责加签/限流/去重/发送。旧直发脚本、旧凭据引用已从
  源码、配置示例、日志与审查包移除。
- 令牌只从 EVERGO_MUSE_TOKEN 环境变量读取；空间后端无 Secret
  管理器，STATUS 标记未安全配置、仅环境变量注入，未注入时事件
  入持久队列不假称发送。审查包只写服务器认证通知已配置与脱敏
  投递结果。
- 实现：空间服务端 notify_queue 持久队列 + reportProgressEvent /
  flushNotifyQueue / getNotifyStatus，updateProgress 与
  reportCodeActivity 生命周期自动上报（心跳不上报）；
  scripts/report-progress.py 同协议本地客户端；10 分钟调度降为
  无新内容兜底且经服务器上报。退避 2/5/10/30/60 秒，401/400
  终态，duplicate 不重发，截图 <=5MiB 校验。
- 真实测试（主代理）：连接测试带截图 HTTP 200 ok=true 返回
  screenshot_url；相同 event_id duplicate=true；错误令牌 401
  未泄漏；started/progress/review_ready/completed 均 200。
  网络失败队列补发为模拟测试 22/22（mock，非真实断网）。
- 审查包 pending_sync：仍待用户同步到 D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04，
  未声称已写入 D 盘。Muse 自测不代表 Codex 审查通过。
