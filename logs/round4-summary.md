# 第 4 轮日志摘要（2026-12-27，实时进度面板）

实跑（本环境，合成数据，临时目录，不触碰项目状态）：
- python3 -m py_compile scripts/progress.py scripts/test-progress.py → 通过
- python3 scripts/test-progress.py → 9/9 通过：单元推进 3/4=75% 且 ETA
  仅在有真实推进历史后出现；无理由回退被拒、带 revision 原因可回退；
  心跳超时可检出且 heartbeat 可刷新；阻塞/失败状态与原因；敏感字段
  （token/password/IMEI 样串/MAC）写入前脱敏；wrapper 记录开始/结束/
  耗时/退出码（失败命令退出码 3 被如实记录）；finish 等待审查后重读
  恢复不归零；events.ndjson 合法且轮转封顶。

新脚本 SHA256（交付时版本）：
- progress.py 3a6e0d9a0ef85d83a5cb3eb91a2677d9d5258a9bf740559eed5e147f1881de5f（13108 字节）
- test-progress.py 7ac1056131836bea3591bba9d771adde450945bceac10a4c9e8b056efc85c596（5934 字节）

已知限制：
- 空间内无 SSE/WebSocket 通道，面板用 2 秒轮询；轮询失败时显示错误与
  最后成功读取时间，旧数据带明确提示，不冒充实时。
- CPU/内存/磁盘在空间动作内不可靠取得，面板显示「不可用」。
- 心跳依赖 Muse 主动上报（动作或 progress.py）；Muse 忙碌且未上报时
  面板会如实进入「等待新心跳」状态，而不是假装推进。
- 未刷机、未连接真机；真机项仍全部待真机验证。
