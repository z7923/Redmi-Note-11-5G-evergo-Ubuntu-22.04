# 设备自动发现、只读采集与命令规划（第 7 轮）

## 为什么需要 bridge

空间运行在 Muse 的浏览器/WebView iframe 内，页面无法直接访问
USB/ADB，也不能调用电脑上的 adb/fastboot。伪装已连接是禁止的。
实际可工作路径是本地 companion：`scripts/device-bridge.py` 在用户
电脑上轮询官方 Platform Tools，生成脱敏快照 JSON，导入空间
「设备采集」页后同步到总览、硬件矩阵（仅已确认项）、实时进度事件
与测试记录。浏览器支持 WebUSB 时，页面可做 USB 层发现（需用户
授权手势），但那不等于 ADB 已授权，只读采集仍走 bridge。

## 使用

1. 电脑安装官方 Platform Tools（adb/fastboot 在 PATH，或设
   PLATFORM_TOOLS 指向其目录）。
2. 「补丁与脚本」下载 scripts/device-bridge.py。
3. `python3 device-bridge.py --watch 5 --out snap.json` 轮询热插拔；
   终端打印 mode 变化（none/unauthorized/offline/adb/recovery/
   sideload/fastboot/multiple）。
4. 手机 USB 连接；未授权时在手机上允许 USB 调试。
5. 把 snap.json 粘贴或选文件导入「设备采集」页。导入后显示模式、
   代号、系统/补丁、内核、槽位、面板线索、解锁、SELinux、分区
   映射项数与上次快照差异；已确认事实同步设备登记。

## 只读边界与脱敏

bridge 只执行查询：adb devices、getprop（过滤 serial/IMEI/MAC 等
敏感键）、uname、/proc/cmdline（仅保留面板判定）、getenforce、
meminfo 头、df、wm size/density、ls /dev/block/by-name、fastboot
getvar all。禁止自动 adb root、remount、安装、重启、解锁、刷写、
擦除、格式化、改属性。序列号只以 sha256 前 8 位哈希出现；IMEI/
MAC/账号/私钥/校准数据不采集、不显示、不入日志。权限不足的项
如实标「不可读」，不推断、不绕过。

## 命令规划与安全闸门

规划器（服务端 planCommands）输入：连接模式、真实代号/槽位/解锁、
固件、分区表、备份/恢复校验状态（页面勾选确认）、构建产物与面板。
每条命令含平台、完整命令（一键复制）、用途、真实字段依据、前置
条件、预期输出、风险等级（只读/构建/本地测试/手机写操作）、停止
条件与回退。规则：

- 只读采集/诊断、本地构建与测试命令可复制；
- 身份、槽位、真实分区表、固件、备份、恢复包任一未确认时，刷机
  命令被安全闸门阻止，不渲染可执行命令，并列出尚缺前置；
- 不猜分区路径/偏移，不生成 dd/flash/erase 猜测命令；Fastboot
  模式不生成 ADB shell 命令，未授权/未解锁给对应恢复步骤；
- 高风险命令即使前置齐全也只生成、由用户明确确认后手动执行，
  空间永不自动触发。复制/执行记录进入命令历史（含依据与结果）。

## 测试

scripts/test-device.py 合成输出 7/7：未连接、未授权、离线、已授权
ADB、Recovery、Sideload、多设备、Fastboot 锁定/解锁、A/B 槽位、
getprop 过滤、面板判定、快照不伪造设备。模拟数据仅在测试环境；
正常页面无设备时显示「未连接」。真机 USB 端到端待设备连接，
已登记为待真机验证测试项。接入真实手机后第一步：跑 bridge
--watch，确认 mode 与手机状态一致，再导入快照核对代号/槽位/面板。
