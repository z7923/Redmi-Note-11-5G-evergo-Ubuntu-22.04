# TASKS — 当前任务状态表（Muse 维护）

状态统一：待处理 / 进行中 / 待审查 / 已完成 / 阻塞 / 取消。

| 编号 | 任务摘要 | 优先级 | 状态 | 负责人 | 开始 | 完成 | 对应报告 | 阻塞原因 |
|---|---|---|---|---|---|---|---|---|
| TASK-0001 | 完成所有无需手机的离线工作（结构/审计/22.04 适配/脚本/CI/交付文档） | 高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0001 报告 | 完整 rootfs 未实际构建（本环境无 qemu-aarch64/交叉编译器）；真机项待设备 |
| TASK-0002 | 在 Linux/Actions 真实构建 22.04 desktop 并回填 SHA256 | 高 | 已完成 | Codex | 2026-12-28 | 2026-12-28 | Actions run 52339966993；artifacts/README.md | 真机启动仍待后续 |
| TASK-0003 | 真机只读采集：面板/HyperOS/槽位/分区表/HAL 清单 | 高 | 阻塞 | 用户+Muse | — | — | — | 阶段门禁：先完成 22.04 桌面启动全套闭环；冻结内核/基带/vendor 分析 |
| TASK-0004 | 优先级：高。先完成这个项目中所有无需连接手机就能完成的部分。不要因为缺少 HyperOS 1 具体版本、真实分区表、vendor HAL 清单或真机测试结果而停… | 中 | 待处理 | Muse | — | — | — | — |
| TASK-0005 | 实时任务进度面板（真实状态/心跳/事件） | 高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0005 报告 | — |
| TASK-0006 | 进度面板代码级细化（项目/文件/符号/代码片段）与残留文案清理 | 高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0006 报告 | — |
| TASK-0007 | 十个模块全部可用 + 设备自动发现/只读采集/命令规划与安全闸门 | 高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0007 报告 | — |
| TASK-0008 | 目标变更 Ubuntu 26.04 LTS/GNOME 50 全项目迁移 | 最高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0008 报告 | — |
| TASK-0009 | Codex 审查交接包（D:\\Redmi-Note-11-5G-evergo-Ubuntu-22.04 结构） | 高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0009 报告 | D 盘不可达，待用户同步 |
| TASK-0010 | 钉钉通知 + 审查包更新 | 高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0010 报告 | D 盘不可达，待同步 |
| TASK-0011 | 10 分钟进度通知 + 运行连续性 | 高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0011 报告 | 关机持续运行待实测 |
| TASK-0012 | 电脑在线状态 presence | 高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0012 报告 | 离线检测待真机实测 |
| TASK-0013 | Windows companion 同步记录 | 高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0013 报告 | companion 待用户运行 |
| TASK-0014 | 服务器钉钉通知迁移 | 最高 | 待审查 | Muse | 2026-12-27 | — | MUSE_OUTBOX.md TASK-0014 报告 | 令牌待环境变量注入；审查包 pending_sync |
| TASK-0015 | 撤回 26.04；准备并验证 Ubuntu 22.04 独立清单/混合 ramdisk 审查工具 | 中 | 进行中 | Muse | 2026-12-28 | — | review/TASK-0015-CODEX-REVIEW.md | b9e33988 自测 19/0、真实 fixture 通过；仅差完整 CPIO 矩阵、双目录与逐用例证据；不阻塞主线 |

- source/ UI/server 源码未交付，相关 TASK 降级为未交付/未完成，不列为待审查通过材料。
