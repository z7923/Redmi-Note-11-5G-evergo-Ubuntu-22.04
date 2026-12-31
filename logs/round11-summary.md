# 第 11 轮摘要（TASK-0011，2026-12-27）10 分钟进度通知 + 运行连续性

- scripts/progress-notify.py：开始立即通知、执行中每 10 分钟
  真实进度/心跳（无新结果明示）、完成/失败/阻塞/待审查立即
  通知并停止周期、无活动任务不发送；next_progress_due_at/
  last_progress_sent_at/scheduler_generation 持久化，幂等键
  防重启/多 worker 重复；标题固定 [Redmi-Note-11-5G-evergo-Ubuntu-22.04 · Muse]，
  每条含最新结果与截图段。
- 截图：用户已授权脱敏截图上传 Muse 文件存储生成 HTTPS
  链接嵌入钉钉（记录 id/时间/主题/URL/过期/脱敏/实际渲染）；
  未授权第三方图床禁止。本轮未实际上传/渲染，不假称通过；
  无 HTTPS 时消息明示截图保存在审查包。
- 加速时钟模拟 30 分钟：test-progress-notify.py 11/11
  （0/10/20/30 分钟、心跳、去重、完成停止、无任务不发）。
- docs/runtime-continuity.md：远程沙箱、关浏览器/电脑行为、
  定时器与通知位置、D 盘/USB 限制；关机后持续运行待实测。
- 当前任务待审查、无执行中任务，未启动真实 10 分钟发送；
  云端凭据未设置前无法实际发送钉钉进度。
