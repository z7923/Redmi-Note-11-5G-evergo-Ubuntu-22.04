# Windows companion（电脑在线检测）

主代理已实际编写并打包 Windows companion，直接发给用户：
evergo-companion.zip，SHA256
d51bf0810f7e085a18392786163c9fa2fbc8e3750fc223d6aa6a51672dee2d08。
用户解压到：
D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\deliverables\tools\evergo-companion
（用户 D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04 此前仍为空，审查包同步
仍 pending。）

文件：install.ps1 / start.ps1 / stop.ps1 / status.ps1 /
uninstall.ps1、heartbeat.ps1（每 30 秒只读心跳）、
config.example.json、README。

心跳内容：脱敏机器 ID、UTC 时间、bridge 版本、D 盘可写、
最近同步、ADB/Fastboot 可用、USB 手机是否发现；不含
序列号/敏感信息。云端 reportPresence 接收，getPresence
以 120 秒阈值判定在线/离线，从未收到为未知。

如实状态：
- companion 未在用户电脑实际运行（待用户解压安装启动）；
- 云端 watchdog 真实部署位置：空间服务端 getPresence
  判定逻辑；独立云端定时 watchdog 进程未部署，离线通知
  实际发送待凭据入云端环境 + 调度实测；
- 离线检测待实测（关电脑后观察云端通知），不得标已完成；
- 当前电脑状态：未知（从未收到心跳），设备未连接。
