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
