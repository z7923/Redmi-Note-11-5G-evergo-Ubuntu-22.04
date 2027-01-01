# Muse 每任务同步与复审流程

此流程对 Muse 的每一个任务强制生效。目标是确保 Muse 永远基于最新
`main` 工作，并把完整证据交回 Codex 复审，而不是直接改主线或只发口头结论。

## 1. 任务开始前：强制同步

在任务工作区执行：

```bash
cd <仓库目录>
git status --short
git fetch origin main
git checkout main
git pull --ff-only origin main
BASE=$(git rev-parse HEAD)
echo "BASE=$BASE"
git log -1 --oneline
```

规则：

- 必须先记录 `BASE`、`git status --short` 和 `git log -1 --oneline`。
- 工作区有未提交改动时不得强拉、覆盖或 `reset --hard`；先保存 patch 并停止报告。
- `git pull --ff-only` 失败时立即停止，不得基于旧副本继续。
- 开始任务前读取 `CURRENT_STATUS_FOR_MUSE.md`，其优先级高于旧聊天和旧分支。

## 2. 创建任务分支

```bash
git checkout -b muse/<TASK-ID>-<short-name>
```

- 禁止直接在 `main` 上提交。
- 只改任务授权范围内的文件。
- 不改手机、不刷机、不读取或输出任何 token、密签、IMEI、序列号。

## 3. 完成后：真实测试与证据

必须实际运行授权范围内的静态检查和测试，并记录：

- 完整命令
- 退出码
- stdout/stderr
- 测试动态计数 PASS/FAIL
- 产物路径、字节数、SHA256
- 修改文件列表与 `git diff --stat`
- 未运行项明确写“未运行”

## 4. 提交并回传

```bash
git add <修改文件>
git commit -m "<TASK-ID>: <准确说明>"
git format-patch origin/main..HEAD --stdout > review/<TASK-ID>/expanded.patch
git bundle create review/<TASK-ID>/branch.bundle origin/main..muse/<TASK-ID>-<short-name>
```

优先推送任务分支供 Codex 复审：

```bash
git push -u origin muse/<TASK-ID>-<short-name>
```

如果 GitHub 无写权限或网络失败，不得谎称已推送。必须把以下内容写回
`D:\AndroidUbuntu26ReBuild\review\<TASK-ID>\`：

- `expanded.patch`
- `branch.bundle`
- `REPORT.md`（commit、动态测试数、命令、退出码、SHA256、未运行项）
- 真实 stdout/stderr 和产物哈希

## 5. 审查门禁

- Muse 只推 `muse/*` 分支，不推 `main`。
- Codex 审查前会核对 GitHub HEAD、实际文件差异、commit 与证据；只有真实变化并通过复验才合并。
- 提交号变化但树内容不变、空提交、旧 clone、脏工作树或无证据报告一律退回。
- 完成后发送 `review_ready` 通知，内容必须含任务名、分支、commit、测试计数、产物与阻塞；未通过复核前不得声称完成或真机验收通过。
