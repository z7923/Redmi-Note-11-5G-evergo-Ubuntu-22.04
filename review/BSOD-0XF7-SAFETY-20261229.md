# 2026-12-29 0xF7 蓝屏与转存安全记录

## 事件

- 01:58:09 系统发生 BugCheck `0x000000F7`，转储报告位于 `D:\MEMORY.DMP`。
- 崩溃前 01:58:00、01:58:02 连续出现 `nvlddmkm` Event ID 14 错误；
  01:58:05 Parsec Virtual Display Device attached。
- 崩溃前正是全分区读取开始读取 `super.img` 的时刻；此前 67 个分区已写完。
- 当前用户令牌无权限读取内核 dump，不能做最终 faulting-module 符号确认；
  现有事件证据高度指向 NVIDIA 显示驱动栈，但不能排除虚拟显示/USB 驱动组合。

## 安全处置

- 不重试 9.1 GB `super.img` raw 读取，避免重复触发同一组合；官方 ROM 已包含
  system/vendor/product 等恢复素材。
- `cust.img` 首次受崩溃中断后 SHA256 不匹配；已改为 32 MiB 分块、每块
  落盘与暂停，重读后设备/本地 SHA256 均为
  `ff8cb9b419797ae5ab24b5cef2a9e893097b6014252625323d3e8eb49a775af3`。
- 当前已验证分区文件 67 个；`super.img` 标记为因 0xF7 跳过，未伪装成功。
- 敏感 raw 仅在 `private/evergo-full-dump-20261229/`，禁止进入 GitHub、
  聊天或 DSH 记忆。
- 后续不在当前 NVIDIA 驱动状态下连续进行 GB 级 ADB 转存；如需读 `super`，
  应先重启到无虚拟显示驱动/稳定 GPU 驱动的环境或使用官方 ROM 重建。
