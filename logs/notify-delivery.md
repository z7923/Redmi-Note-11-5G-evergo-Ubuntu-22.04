# 服务器通知投递记录（脱敏）

| 时间 | 事件 | 结果 |
|---|---|---|
| 2026-12-27 | MUSE-NOTIFY-CONNECT-TEST 连接测试（带脱敏截图，主代理发送） | HTTP 200 ok=true，返回 screenshot_url |
| 2026-12-27 | 相同 event_id 重发 | duplicate=true，未重复通知 |
| 2026-12-27 | 错误令牌测试 | HTTP 401，日志未输出正确 token |
| 2026-12-27 | TASK-NOTIFY-MIGRATION started/progress/review_ready/completed | 均 HTTP 200 ok=true |
| 2026-12-27 | 网络失败队列补发 | 模拟测试 22/22（mock，非真实断网） |
| 2026-12-27 | 本沙箱无 EVERGO_MUSE_TOKEN 环境变量 | 事件入持久队列，未发送（未安全配置，仅环境变量注入） |

不记录令牌、Authorization、Cookie 或截图内容。服务器认证通知已配置
（主代理真实测试通过）；空间后端令牌待环境变量注入。
