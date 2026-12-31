# 手机可访问的实时监控页

地址：https://www.ubuntuservice.site/monitor/

## 架构

- 服务器：`192.144.228.249` 上运行 `evergo-monitor.service`，监听
  `127.0.0.1:8650`，Nginx 只增加 `/monitor/` location。
- 本机：`deliverables/tools/remote-monitor/publish-dashboard.py` 每 2 秒读取
  `http://127.0.0.1:8787/api/state` 并推送到 `https://www.ubuntuservice.site/monitor/api/publish`。
- 发布接口使用随机 Bearer 令牌；令牌只在服务器 600 权限文件和本机 private。
- 页面为只读状态，不包含发布令牌、IMEI、序列号或敏感分区原文。

## 离线行为

- 服务器保存最后一次快照；连续 20 秒未收到本机推送即把
  `computer_status` 改为“离线”，`bridge.online=false`。
- 电脑开机后 publisher 自动恢复，状态回到在线。

## 本机持续性

- 启动项：`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\EvergoMonitorPublisher.vbs`
- 日志：`D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\logs\monitor-publisher.log`
- 本地页面：http://127.0.0.1:8787/

## 服务器维护

- systemd：`evergo-monitor.service`
- 程序：`/opt/evergo-monitor/server.py` 与 `index.html`
- 状态：`/var/lib/evergo-monitor/state.json`
- 配置：`/etc/evergo-monitor/bridge-token`（权限 600）
- Nginx 配置备份在 `/etc/nginx/evergo-monitor-backups/`，不得在
  `sites-enabled/` 留存 `.bak` 文件。
