# 第 12 轮摘要（TASK-0012，2026-12-27）电脑在线状态

- presence 心跳模型：30 秒心跳、120 秒阈值、在线/离线/未知，
  scripts/presence.py + test-presence.py 8/8。
- 服务端 reportPresence/getPresence（云端持久化判定），
  空间顶部电脑状态徽章（当前：未知，从未收到心跳）；
  设备状态单独显示未连接。
- 钉钉/快照字段 computer_status/last_heartbeat_at/
  local_sync_status/pending_sync_count/device_status 已定义；
  离线完成与同步就绪通知规则写入 docs/presence.md。
- 关机持续运行与离线检测待真机实测，未假称完成。
