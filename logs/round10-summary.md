# 第 10 轮摘要（TASK-0010，2026-12-27）钉钉通知 + 总览数据源修正

- scripts/旧直发脚本（已移除）：凭据只读环境变量
  旧直发凭据（已停用）/旧直发凭据（已停用），加签/超时/退避重试/
  errcode 校验/脱敏记录；统一入口 notify-task-complete.sh/.ps1；
  docs/server-notify.md、.env.example（空占位）、
  .gitignore 排除 .env*。合成测试 test-notify.py 8/8。
- 连接测试（主代理用用户授权凭据发送，凭据未存储未落文件）：
  首次读取超时，25 秒超时重试后 HTTP 200、errcode=0、errmsg=ok，
  已送达（重试 1）。本沙箱未设置环境变量，脚本明确未发送。
- 审查包更新：95 文件、1602137 bytes，zip SHA256 d279cafd662ef80b1f2d358de215207ff268a6b492ae841c8e008252113af659，
  MANIFEST 93 项。仍待用户同步到 D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04，
  同步+校验成功前不发送“等待 Codex 审查”通知。
- 总览修正：下一步任务列表与标题计数同源（open+blocked），
  TASK-0001 待办行已交付改为完成，状态以权威注册表为准。
