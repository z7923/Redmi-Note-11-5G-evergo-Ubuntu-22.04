# 电脑在线状态（presence）

- 本地 bridge 每 30 秒向云端 reportPresence 发送心跳：
  脱敏机器 ID、UTC 时间、bridge 版本、D 盘可写、最近同步、
  ADB/Fastboot 可用、USB 手机是否发现；不含序列号/敏感信息。
- 云端判定：最近心跳 ≤120 秒=在线；超过=离线（显示最后
  在线时间）；从未收到=未知，不假报。电脑状态只指本地
  bridge/D 盘/USB 宿主，不由浏览器、云端运行或手机推导。
- 离线通知由云端 watchdog 发送（本地关机无法发消息）；
  在线/离线变化且有执行中云端任务时立即通知。
- 所有钉钉消息固定含项目/任务/Muse 状态/电脑状态/设备
  状态；离线完成写“云端完成，尚未同步到
  D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04”，同步+SHA256 校验后才通知
  “等待 Codex 审查/审查包就绪”。
- 快照字段：computer_status、last_heartbeat_at、
  local_sync_status、pending_sync_count、device_status。
- 当前状态：从未收到心跳，电脑状态：未知；设备未连接；
  待同步为云端审查包全部文件。关机持续运行与离线检测
  待真机实测（关电脑后观察云端通知）。
