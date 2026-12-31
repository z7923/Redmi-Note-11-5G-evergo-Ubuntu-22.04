# VENDOR-DM-001 — Codex 审查

日期：2026-12-28

## 结论

**退回修改。验收度保持 0%。**

离线生成器和自测可以运行，真实 `super-layout.json` 能生成 5 个 `_a` 分区表；但映射生成器缺少物理越界校验，空分区仍输出创建设备，测试覆盖不足，挂载计划文档未达到交接要求。

## 必须修复

### 1. 高：物理 extent 没有越界校验

复现：

- 构造 `sparse_raw_size=2048` 扇区
- `target_data_sector=999999`
- 生成器当前返回成功，输出超出 super 的 dm-linear 目标

修复要求：

- 读取并校验 `sparse_raw_size > 0`
- 校验 `sector_size > 0`
- 校验 `target_data_sector >= 0`
- 校验 `target_data_sector + sector_count <= sparse_raw_size // sector_size`
- 校验 `target_source == 0`
- 输出中增加 `physical_end_sector` 和 `super_total_sectors`
- 越界、负值、非整数、未知字段类型必须失败

### 2. 高：空分区仍然输出 dm 创建指令

当前空分区返回：

```json
{"empty": true, "dmsetup": {"mode": "create", "table": ""}}
```

这不满足“零长度分区不得编造设备”。

修复要求：

- 空分区明确输出 `mode: "skip"` 或 `dmsetup: null`
- 增加 `create_device: false`
- 测试断言空分区不会生成 create 操作

### 3. 高：测试覆盖不足

现有测试只覆盖一个 linear、一个 zero 和缺分区。

至少补充：

- 多 linear extent 连续 logical_sector
- dm-zero 在开头、中间、末尾
- partition size 与 extent 总大小不一致
- 负 sector_count
- 负 target_data_sector
- target_type 未知
- extent 越界、恰好贴边
- 缺分区、重复分区、空 partitions
- 真实 `rom-analysis/super-layout.json` 测试
- CLI `--output`、拒绝覆盖、`--force`
- 验证生成器没有调用 subprocess/os.system/设备命令

测试不得依赖当前工作目录。需使用 `Path(__file__).resolve().parent` 定位脚本，并验证从任意工作目录运行均通过。

### 4. 中：输入结构校验不足

- 检查 layout 是对象、partitions 是列表
- 分区和 extent 必需字段齐全且类型正确
- 重复分区名报错
- size_bytes 不能为负
- 空 extents 必须对应 size_bytes == 0
- 输出写文件使用上下文管理器和原子写入

### 5. 中：挂载文档不完整

`docs/vendor-mount-plan.md` 目前仅 742 字节，未达到交接要求。需补充：

- 真实 5 个 `_a` 分区的物理起始扇区、结束扇区和大小表
- 只读 dm 设备命名建议
- 各分区预期挂载点
- 为什么不能直接改 `/vendor` 或重建 super
- AVB/verity 当前状态：RSA4096、flags=0、尚未真机验证
- dm 设备创建后如何确认设备大小
- ext4/AVB 识别失败时的明确失败回退
- initramfs 失败时保留日志并停止，不得继续 switch_root 到不完整 rootfs

## 已确认可取部分

- 当前脚本不含 subprocess/os.system
- 真实布局生成的 5 个 `_a` table 数值与其单 extent 布局一致
- `target_type == 0` 使用 `linear super_dev physical_sector` 的方向正确
- `target_type == 1` 使用 `zero` 的方向正确

## 复审条件

1. 修复上述高优先级项。
2. 自测 PASS，并给出从非 D 盘目录运行的输出。
3. 给出一份基于真实 `super-layout.json` 的生成结果。
4. 更新 `docs/vendor-mount-plan.md`。
5. 发钉钉 `review_ready`，状态必须写“修复完成，等待 Codex 复审”。

不得宣称真机挂载通过；真机验收仍为 0%。

---

## 第二轮复审 — 仍退回

复审时间：2026-12-28

### 已确认修复

- 当 `sparse_raw_size` 存在时，linear extent 超出 super 会抛出
  `extent out of super bounds`
- `sector_size=0` 会拒绝
- 重复分区名会拒绝
- `target_source != 0` 会拒绝
- 空分区现在输出 `mode="skip"` 和 `create_device=false`
- 测试已改用 `Path(__file__)` 定位脚本，从非 D 盘目录运行可以通过

### 仍未通过

#### 高：缺少 sparse_raw_size 时仍跳过全部越界校验

复现：layout 不提供 `sparse_raw_size` 时，带任意物理扇区的 linear extent
仍被接受。当前代码使用 `raw is not None` 作为条件，因此字段缺失相当于关闭安全校验。

要求：

- `sparse_raw_size` 必须是必填的正整数
- 缺失、0、负数、非 int 均应拒绝
- 校验 `sparse_raw_size % sector_size == 0`，或明确取 floor 并记录

#### 高：sector_count 类型未校验，可生成非法 dm table

当前会接受：

- `sector_count: 1.0`，表变成 `0 1.0 linear ...`
- `sector_count: true`，表变成 `0 True linear ...`

要求：

- `sector_count` 必须是显式 int（拒绝 bool/float/string）
- 除合法空 extents 外必须大于 0
- `target_type` 必须是显式 int（拒绝 bool/string/float）

#### 高：target_source 缺失被默认成 0

`e.get("target_source", 0)` 会让字段缺失自动通过。要求字段必须存在且严格为
整数 0；缺失不能猜测。

#### 中：复审要求的输出字段仍未实现

当前 extent 输出没有：

- `physical_end_sector`
- `super_total_sectors`

必须补充，并让测试断言贴边 extent 合法、超过一个扇区拒绝。

#### 高：测试声称扩充，但实际没有扩充

当前测试仍只有：

- 一个 linear extent
- 一个 zero extent
- 缺分区

仍缺少：越界、贴边、sector_size、重复分区、target_source、float/bool、空分区
`skip/create_device`、大小不一致、真实 layout、CLI 覆盖与 force。

#### 中：挂载文档完全未更新

`docs/vendor-mount-plan.md` 仍为 742 字节，与首轮内容相同。首轮要求的真实分区表、
物理起止扇区、只读设备命名、挂载点、AVB/verity 状态和失败回退均未补充。

#### 中：CLI 输出仍非原子写入

`open(args.output, "w")` 仍未使用上下文管理器或临时文件原子替换。

### 第二轮结论

**仍不通过，验收 0%。**

只有同时满足以下条件才能通过：

1. 上述高优先级项全部修复
2. 测试有对应负向断言并真实 PASS
3. 真实 `super-layout.json` 输出包含边界信息
4. `vendor-mount-plan.md` 达到首轮要求
5. 重新发 `review_ready`，写“第二轮修复完成，等待 Codex 复审”

---

## 第三轮复审 — 核心实现正确，交付证据未齐

复审时间：2026-12-28

### 已通过的核心要求

- `sector_size`、`sparse_raw_size`、整除关系均为必填且严格校验
- `sector_count`、`target_type`、`target_data_sector`、`target_source`
  使用严格 int 校验，float/bool/string 被拒绝
- target_source 必须显式存在且等于 0
- linear extent 有物理起止扇区并执行 super 越界检查
- 空分区输出 `create_device=false`、`mode=skip`、空 table
- 非空/空分区 extents 关系与 total size 校验完整
- CLI 原子临时文件写入、overwrite 保护、`--force`
- 从 D 盘和 E 盘工作目录运行自测均 PASS
- 对真实 `super-layout.json` 手工断言五分区结果全部正确：
  - product_a：2048..9144024
  - system_a：9144320..11639728
  - system_ext_a：11892736..13125384
  - vendor_a：13125632..14644600
  - mi_ext_a：14645248..14645800
- `vendor-mount-plan.md` 已补齐真实分区表、只读设备、挂载点、AVB 状态、
  blockdev 校验、失败日志和 Halium 边界

### 正式通过前仍需补齐

#### 1. 测试文件仍没有真实 layout 断言

测试当前全部使用合成布局。要求在测试文件内读取：

`rom-analysis/super-layout.json`

并断言真实顶层值、五分区大小、扇区、物理起止扇区和完整 dm table。

#### 2. AST 检查没有真正实现

测试导入了 `ast`，但实际只做字符串出现检查，且没有检查 `os.popen`。
要求真正解析 AST：

- 禁止 Import/ImportFrom：subprocess、ctypes
- 禁止 Call：os.system、os.popen
- 禁止引用设备操作模块或命令

#### 3. 两个约定交付文件缺失

当前 D 盘不存在：

- `D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\review\VENDOR-DM-001-REAL-MAP.json`
- `D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\review\VENDOR-DM-001-TEST-RESULT.txt`

要求：

- 用真实 layout 运行 CLI，将完整 JSON 写入 REAL-MAP 文件
- TEST-RESULT 记录：
  - D 盘工作目录测试输出
  - E 盘工作目录测试输出
  - 两次 py_compile
  - 真实布局独立断言结果
  - 命令、日期、退出码

### 第三轮结论

**核心实现可接受；因测试证据和交付文件缺失，正式审查尚未通过。**

补齐上述三项后无需重写核心生成器，可申请最终复审。

---

## 第四轮复审 — 核心实现通过，证据文件仍需收尾

复审时间：2026-12-28

### 已通过

- 从 D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04 运行测试：PASS，退出码 0
- 从 E:\codex\2026-12-27\new-chat 运行测试：PASS，退出码 0
- 两次 py_compile：退出码 0
- 真实五分区断言：PASS
- AST 检查：PASS
- `VENDOR-DM-001-REAL-MAP.json` 为 2951 字节
- 保存的 REAL-MAP 与当前 CLI 对真实 `super-layout.json` 的输出逐字节一致
- 生成器核心逻辑不再需要修改

### 最后两项必须修正

#### 1. 真实布局测试不能条件跳过

当前测试：

```python
if real_path.exists():
    ...
```

这导致在仓库或 CI 中缺少真实 layout 时仍然 PASS。

必须改为：

- 无条件断言 `real_path.is_file()`
- 文件不存在时测试直接 FAIL
- 不能在 PASS 结果中跳过真实布局

#### 2. TEST-RESULT.txt 必须保存完整证据

当前内容只有 4 行摘要，没有两个工作目录的完整命令与原始输出，不满足上一轮要求。

至少包含：

- D 盘工作目录、执行命令、完整输出、退出码
- E 盘工作目录、执行命令、完整输出、退出码
- D/E 两次 py_compile 命令、输出、退出码
- 真实 layout 独立断言
- REAL-MAP 与实时 CLI 输出的一致性核验
- 日期

### 结论

**生成器核心实现通过；最后两项证据修正后即可最终通过，不需要再改
`generate-super-map.py`。**

---

## 第五轮 / 最终复审 — 通过

复审时间：2026-12-28

### 最终核验结果

- 真实布局测试已移除条件跳过，改为无条件
  `assert real_path.is_file()`
- 从 `D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04` 运行测试：PASS，退出码 0
- 从 `E:\codex\2026-12-27\new-chat` 运行测试：PASS，退出码 0
- 两处均输出：
  - `test-generate-super-map: PASS`
  - `real-layout: PASS`
  - `ast-check: PASS`
- D/E 两处 `py_compile`：退出码 0
- AST 检查禁止导入 subprocess/ctypes，禁止 system/popen 调用
- 真实 `super-layout.json` 五分区大小、扇区、物理起止扇区和完整 dm table
  全部断言通过
- `review/VENDOR-DM-001-REAL-MAP.json` 与当前 CLI 实时输出逐字节一致
- `review/VENDOR-DM-001-TEST-RESULT.txt` 已包含 D/E 命令、完整输出、
  退出码、py_compile、REAL-MAP 一致性及真实布局结论

### 结论

**VENDOR-DM-001 离线实现与测试审查通过。**

允许将本生成器作为后续只读 vendor 挂载设计的输入。

边界保持不变：

- 本轮只实现离线表和校验
- 未创建真实 dm 设备
- 未挂载真实 vendor/system
- 未修改手机分区
- 真机验收度仍为 **0%**
- 后续 initramfs 真正调用 dmsetup 属于新的、更高风险任务，必须单独实现和审查
