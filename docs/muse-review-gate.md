# Muse 审查前最新提交门禁

任何 Muse 分支审查前必须执行，不能用聊天里报告的 commit 代替远端核对：

```powershell
python D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\scripts\check-muse-latest.py `
  --branch muse/BRANCH `
  --since <上次已审 commit> `
  --expected <待审 commit> `
  --clone E:\codex\2026-12-27\new-chat\work\review-clone `
  --checkout
```

门禁必须同时满足：

1. GitHub 上该分支的真实 HEAD 等于用户/Muse 报告的 commit；
2. 重新 `git fetch` 得到的 `FETCH_HEAD` 等于 GitHub HEAD；
3. 本地 clone 工作树干净；
4. 本地检出的 `HEAD` 等于该远端 commit。
5. `since..HEAD` 至少有一个真实文件差异；空提交或只移动 commit 号但树内容不变必须停止审查。

任一项不满足即停止审查，先报告 `remote_head`、`expected`、`since_head`、
`local_head`、`changed_files` 和 `dirty`，不允许审旧提交、无实际修改的空提交、
带未提交修改的副本或仅凭聊天哈希下结论。
