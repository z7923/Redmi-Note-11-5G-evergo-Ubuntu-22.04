# TASK-0015 Codex 独立复审

审查对象：`muse/TASK-0015-ubuntu2204` @ `c9061bc6e1e28a7a770b6a54d98277fa99ff65b7`

基线：`15a4dd93ff65ddc71d69f1fd4419eb78cdc4610e`（merge-base 一致）

## 结论

**未通过，退回修改。** 分支范围正确，只新增 6 个文件，没有改 main 或
Codex 主线程文件，也没有虚假宣称刷机。Muse 原测试可从仓库根复现
`5 PASS / 0 FAIL`，5 个文件在 Git blob 中的 SHA256 与 `HASHES.txt` 一致。

但两个工具尚不能验证真实产物，多个严重错误输入会被判为通过，证据也不满足
TASK-0015 的失败矩阵与双目录运行要求。

## 严重问题

### 1. 混合 ramdisk 校验器与真实 manifest 字段不兼容

- `scripts/verify-hybrid-ramdisk-muse.py:26` 读取 `size` 与 `sha256`。
- 权威生成器 `scripts/build-hybrid-ramdisk.py:355-356` 写的是
  `output_size` 与 `output_sha256`。
- 用真实 run `52339966993` 生成的 stock ramdisk、hybrid ramdisk、manifest
  和 `config/hybrid-init.sh` 独立运行，结果为：
  `FAIL hybrid mismatch`，退出码 1。
- 必须按真实 schema 校验 `output_size` / `output_sha256`，并让合成 fixture
  使用真实生成器同形字段。不能用自造 JSON 形状让测试通过。

### 2. manifest 校验器会静默忽略损坏或缺失的 artifact 记录

`scripts/verify-ubuntu2204-manifest-muse.py:7,13` 对字段和 artifact 行都做
非严格解析。独立负向复验结果：

| 输入 | 当前退出码 | 结果 |
|---|---:|---|
| 只有必需字段，完全没有 artifact | 0 | 错误通过 |
| `artifact=garbage` | 0 | 错误通过 |
| 开头 `os_version=26.04`，后文再写 `os_version=22.04` | 0 | 错误通过 |
| `systemd_version=249.junk`、`gnome_shell_version=42.junk` | 0 | 错误通过 |

必须逐行严格解析；重复键、重复/矛盾 artifact、未知或畸形 artifact 行、
空 artifact 列表全部失败；版本至少接受 `249.<digit>...` 与 `42.<digit>...`。

### 3. CPIO 解析器接受不完整归档和规范化后的重复路径

`scripts/verify-hybrid-ramdisk-muse.py:6-16,20-24` 存在三处漏洞：

1. 没有要求读到 `TRAILER!!!`，循环遇到坏 magic 或末尾不足 110 字节就静默返回。
2. 没有验证声明 filesize 是否超出剩余字节，截断数据也会切出短 bytes。
3. 重复检查发生在 `lstrip('/')` 之前，随后 dict 推导会静默覆盖规范化后的重名路径。
4. 没有先断言 stock 中必需的 `init`、`system/bin/init`、`system/bin/sh` 存在；
   两边同时缺字段时 `None == None` 也会通过。

独立负向复验中，“完全没有 TRAILER”与“同时出现 `system/bin/init` 和
`/system/bin/init`”均错误返回 0。必须完整严格解析、验证 trailer/边界/截断，
规范化后再检查重复，并先验证 stock 必需条目存在。

## 测试与证据问题

`review/TASK-0015/test-synthetic.py` 只有 5 个 check，未覆盖：

- systemd 非 249、GNOME 非 42、必需字段缺失、非法 SHA/flag；
- artifact 缺失、畸形、路径越界、空列表、文件大小错误、重复键/矛盾键；
- stock 必需条目缺失、hybrid 工具缺失、init 内容错误、init.android 错误；
- CPIO 无 trailer、截断、边界越界、规范化重复路径；
- 真实 `output_size` / `output_sha256` manifest 形状；
- 每个工具在仓库根和 `/tmp` 第二目录各运行一次的完整证据。

`REPORT.md` 仅 5 行，`TEST-RESULT.txt` 仅 9 行；没有每个用例的完整命令、
退出码与 stdout/stderr。`TEST-RESULT.txt` 还把预期失败子进程的 `FAIL` 原样
输出到结果文件，容易与最终测试判定混淆。

## 复审要求

1. 修复上述三个工具问题，不以当前 5 个案例为完成线。
2. 每个要求至少一个通过用例和一个拒绝用例；计数继续动态统计。
3. 从仓库根和复制到临时第二目录各完整运行一遍。
4. 保存每个用例命令、退出码、stdout、stderr，以及工具/证据 SHA256。
5. 用真实 run `52339966993` 的 manifest 字段做 fixture 回归。
6. 更新 `review/TASK-0015/REPORT.md`，列出已实际运行项和未运行项。
7. 只更新 `muse/TASK-0015-ubuntu2204`，再次提交后等待 Codex 复审。

本轮真机验收仍为 0%，未刷写，未改变手机状态。

---

# 第二轮复审：f18033350edcebf1a9aecc7d3b0d241d8f4f5b00

## 结论

**仍未通过，继续退回修改。** merge-base 仍为 `15a4dd93`，改动范围仅 4 个
Muse 文件。以下修复已经确认：

- 真实 `output_size/output_sha256` schema 已兼容；使用 LF 的权威
  `config/hybrid-init.sh` 和 run `52339966993` 混合产物运行，返回
  `OK hybrid verified`，退出码 0。
- 完全没有 artifact、普通畸形 `artifact=garbage`、重复必需字段、
  `249.junk` / `42.junk` 已非零拒绝。
- 同时出现 `system/bin/init` 与 `/system/bin/init` 已非零拒绝。

但仍存在以下阻断项。

## 第二轮阻断项

### 1. CPIO 完整性与 stock 前置条件仍未修复

`scripts/verify-hybrid-ramdisk-muse.py:6-17,23-25` 仍会错误通过：

- 完全没有 `TRAILER!!!` 的归档：退出码 0；
- 最后条目声明数据大于实际数据（截断归档）：退出码 0；
- stock 缺少 `system/bin/sh`：`None == None`，退出码 0；
- 只处理了前导 `/`，`./foo` 与 `foo` 等语义重复仍未规范化。

必须严格检查 trailer、边界、声明长度、完整剩余数据、stock 必需条目；
规范化应覆盖前导 `./`、重复 `/` 与路径段，不应静默接受。

### 2. manifest 严格解析仍不完整

`scripts/verify-ubuntu2204-manifest-muse.py:13-18` 的正则未锚定且继续忽略
未知键。独立复验中以下输入均错误返回 0：

- `notartifact=rootfs.tar sha256=... size=...`；
- 正常 artifact 行后追加 `EXTRA`；
- 同一合法 artifact 行重复两次。

`text.count("artifact=")` 还会统计其他键名中的子串；`_x` 变量未使用。
必须逐行全匹配允许的字段/artifact 语法，拒绝未知或尾随内容、重复 artifact
路径和矛盾记录。

### 3. 测试矩阵与证据没有按复审要求扩充

`test-synthetic.py` 仍只有原来的 5 个 check；`TEST-RESULT.txt` 仍是原来的
9 行，`REPORT.md` 仍是原来的 5 行。没有加入：

- CPIO 无 trailer、截断、缺失 stock 必需条目、各路径规范化重复；
- manifest 前缀伪造、尾随垃圾、重复 artifact、未知行；
- 每个要求的完整负向矩阵、仓库根与临时第二目录双跑证据；
- 每个用例的命令、退出码、stdout、stderr。

因此报告中的“5 PASS / 0 FAIL”没有证明上一轮复审要求已经满足。

### 4. HASHES.txt 自引用哈希错误

`HASHES.txt` 第 3 行写入 `HASHES.txt` 自身的 SHA256：

- 文件记录：`67229a737284dfdfcbe9e3e31a4d09deac7a6726842940a7c941c48a537e43cd`
- Git blob 实际：`05642b1753fc05e4d3f23a4b7121f9dcbc9da1cf7091d127d02cde960b64f9d2`

文件不能稳定包含自身内容哈希。`HASHES.txt` 应只列其他文件，自身 SHA256 在
`REPORT.md` 或单独 manifest 中记录。

## 第三轮复审要求

1. 完成上述 CPIO 与 manifest 严格解析。
2. 将本轮独立复验列出的每个错误样例改成自动测试，并至少增加
   成功用例、每项拒绝用例、仓库根与临时第二目录运行。
3. 每个测试记录真实命令、退出码、stdout、stderr，预期失败不要伪装成
   最终 `FAIL` 计数。
4. 删除 `HASHES.txt` 自引用，重新生成并验证全部哈希。
5. 更新 REPORT，注明实际运行项/未运行项后推原分支等待第三轮复审。

---

# 第三轮复审：72d8d8f22552214d72799a2af7ffa0513f4962b4

## 最新提交门禁

审查前运行 `scripts/check-muse-latest.py --since f1803335 --expected 72d8d8f2`：

- GitHub HEAD、fetch 结果、本地 checkout 均为 `72d8d8f2`；
- 工作树干净；
- 相对上次审查点真实修改文件：
  - `review/TASK-0015/HASHES.txt`
  - `scripts/verify-hybrid-ramdisk-muse.py`
  - `scripts/verify-ubuntu2204-manifest-muse.py`

所以本轮确实有新修改，可以审查；不是空提交。

## 已确认修复

- CPIO 无 `TRAILER!!!` 现在非零退出。
- stock 缺少 `system/bin/sh` 现在非零退出。
- `./system/bin/init` 与 `system/bin/init` 已能按规范化路径识别重复。
- `HASHES.txt` 已删除自引用，其余 5 个文件在 Git blob 中逐项匹配。
- 真实 run `52339966993` 的 hybrid manifest 仍能通过，退出码 0。

## 第三轮仍阻断项

### 1. manifest 仍未做到严格逐行解析

以下输入仍错误返回 0：

- 正常 artifact 行后追加垃圾：`artifact=rootfs.tar ... size=5 EXTRA`；
- 同一个合法 artifact 行重复两次；
- 未知字段 `unknown=value`。

`re.findall(r'artifact=...')` 仍未锚定到整行，重复 artifact 路径也没有检查。
必须逐行全匹配：普通字段全匹配、artifact 行全匹配；未知行、额外尾随内容、
重复或矛盾的 artifact 记录全部非零退出。

### 2. CPIO 路径规范化没有处理 `..`

当前实现删除空路径段和 `.`，但保留 `..`。独立复验中同时加入
`a/../system/bin/init` 与 `system/bin/init`，仍返回 0。

安全解析应直接拒绝包含 `..` 的 CPIO 名称，或完整规范化后再判断重复；
绝不能把可越界路径带入比较或后续提取。

### 3. 测试与证据仍未扩充

`test-synthetic.py`、`REPORT.md`、`TEST-RESULT.txt` 内容仍与第一轮相同，
仍只有 5 个动态 check 和 9 行结果。没有加入本轮及上轮指出的失败矩阵，
没有仓库根与临时第二目录的完整运行记录，没有每个用例的命令、退出码、
stdout、stderr。

## 第四轮复审要求

1. 修复 manifest 整行严格解析、未知字段和重复 artifact。
2. CPIO 明确拒绝 `..`，补充重复/越界路径测试。
3. 扩充自助测试，不得继续保留原来的 5 项最小测试。
4. 保存双目录完整证据并更新 REPORT。
5. 再次推送原 `muse/TASK-0015-ubuntu2204` 分支；Codex 下次审查前将重新
   运行 `--since 72d8d8f2` 检查是否确有修改。

---

# 第四轮复审：13acf7609baa50b93f7a01f17a538d4adf6bb97d

## 最新提交门禁

`scripts/check-muse-latest.py --since 72d8d8f2 --expected 13acf760 --clone ...
--checkout` 返回 `all_match` 且工作树干净。相对上次审查真实改动文件：

- `review/TASK-0015/HASHES.txt`
- `review/TASK-0015/TEST-RESULT.txt`
- `review/TASK-0015/test-synthetic.py`
- `scripts/verify-hybrid-ramdisk-muse.py`
- `scripts/verify-ubuntu2204-manifest-muse.py`

## 已通过的行为复验

- manifest：空 artifact、普通畸形行、重复字段、`249.junk/42.junk`、
  `notartifact=`、artifact 行尾随垃圾、未知字段、重复 artifact 均非零拒绝。
- CPIO：无 `TRAILER!!!`、`a/../system/bin/init` 语义重复、stock 缺
  `system/bin/sh` 均非零拒绝。
- 真实 run `52339966993` 混合产物返回 `OK hybrid verified`，退出码 0。
- Muse 自测当前输出 `9 PASS / 0 FAIL`；`HASHES.txt` 中 5 个 Git blob 哈希
  全部匹配。

## 仍未通过的原因

代码行为已基本达到要求，但 TASK-0015 明确要求的交付证据仍未完成：

- 测试只有 9 个 check，仍缺 systemd 非 249、GNOME 非 42、必需字段缺失、
  非法 SHA/flag、错误文件大小、路径越界、CPIO 截断、缺少注入工具、错误
  init/init.android、路径含空格等要求用例；
- 没有从仓库根与临时第二目录各完整运行的真实记录；
- 没有逐用例保存命令、退出码、stdout、stderr；
- `REPORT.md` 仍是原来的 5 行，未列出各测试、真实 fixture、已运行项和
  未运行项；`TEST-RESULT.txt` 仍只有若干最终行，不是完整证据。

本轮因此仍不能按 TASK-0015 的完成标准通过。只需补齐测试与完整证据，
不再需要改已验证通过的解析逻辑；推回原分支后即可进入最终复审。

---

# 第五轮复审：78e850ad64394def7ff3e710e65d5b0cea7c798c

## 最新提交与真实修改门禁

- GitHub 分支 HEAD 与本地 checkout 均为 `78e850ad`，相对 `13acf760`。
- 中间一次 fetch 遇到 GitHub 连接重置；重试后 origin 引用真实从 `13acf76`
  更新到 `78e850a`，commit 对象存在，工作树干净。
- 真实修改 4 个文件：
  - `review/TASK-0015/HASHES.txt`
  - `review/TASK-0015/REPORT.md`
  - `review/TASK-0015/TEST-RESULT.txt`
  - `review/TASK-0015/test-synthetic.py`

## 已通过

- Muse 自测可复现 `16 PASS / 0 FAIL`。
- 真实 run `52339966993` 混合产物继续返回 `OK hybrid verified`。
- 5 个文件的 Git blob SHA256 与 `HASHES.txt` 一致。
- manifest 的行为逻辑和此前已验证的 CPIO 解析逻辑无需再修改。

## 仍不能按 TASK-0015 通过的原因

本轮新增的 7 个测试全部是 manifest 变体；CPIO 仍只有 `hybrid-ok` 与
`hybrid-hash-reject` 两项。仍缺：

- 仓库根与临时第二目录各完整运行一遍的证据；
- 每用例真实命令、退出码、stdout、stderr 与输入/输出 SHA256；
- CPIO 无 trailer、截断、stock 缺失、缺少注入工具、错误 init/init.android、
  路径含空格、前导 `./`、重复 `/`、`..` 与规范化重复等测试；
- `REPORT.md` 对实际测试列表、逐项结果、运行环境、双目录路径和未运行项的完整说明。

结论：**代码可接受，交付证据仍不完整；只补测试与证据，不再改工具逻辑。**

---

# 第六轮复审：b9e339886952d8a6134a3ac0c0c5418116c721b3

- GitHub 分支与本地 checkout 均为 `b9e33988`，相对 `78e850ad` 真实修改
  3 个文件：`HASHES.txt`、`TEST-RESULT.txt`、`test-synthetic.py`。
- 独立运行自测：`19 PASS / 0 FAIL`；真实 run `52339966993` fixture：
  `OK hybrid verified`。
- 新增 CPIO 用例为 no-trailer、missing-busybox、missing-e2fsck，行为均正确。
- 仍未修改 `REPORT.md`；仍缺仓库根/临时第二目录完整双跑、逐用例命令与
  stdout/stderr/退出码证据，也仍缺多数 CPIO 必需负向用例。

**结论不变：解析代码已通过，TASK-0015 仅差完整测试矩阵与证据；该任务不再
阻塞 Ubuntu 22.04 主线。**
