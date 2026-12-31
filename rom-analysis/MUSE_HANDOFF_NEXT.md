# Muse 下一阶段交接：VENDOR-DM-001

## 当前权威状态

- 远端主分支：`078c7a042bb094ea20f5c30ba0fbf83ca58c41d4`
- 该提交文件树与本地 `a7f42b1` 相同
- 提交内容：修复 initramfs 输出到 `$IR` 内部的问题，并强制检查 initramfs 文件存在且非空
- 新离线 CI：run `52313566272`
- 新 ARM64 构建：run `52313574897`
- 旧构建 `52310408360` 虽然 GitHub 结论为 success，但其日志证明 **initramfs 实际缺失**，旧 artifact 不得作为完整启动链交付
- 新 ARM64 构建完成并核对 initramfs 非空之前，不得宣称产物完整

## 不要触碰的并行文件

为避免与新构建和 Codex 审查冲突，Muse 本轮不要修改：

- `scripts/build-ubuntu2604.sh`
- `scripts/build-initramfs.sh`
- `scripts/progress-dashboard.py`
- `config/initramfs-init.sh`
- `.github/workflows/*`

发现问题只写审查记录，不直接覆盖这些文件。

## 任务：实现动态分区映射生成器

输入文件：

- `D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\rom-analysis\super-layout.json`
- `D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\rom-analysis\super-metadata.json`
- `D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\rom-analysis\lpunpack_sparse.py`

输出：

1. 新增 `scripts/generate-super-map.py`
2. 新增对应离线测试
3. 新增 `docs/vendor-mount-plan.md`

功能要求：

- 读取 `super-layout.json`
- 只处理 Android LP extent，不复制或重新打包 `super`
- 支持：
  - `target_type == 0`：dm-linear，物理起始扇区为 `target_data_sector`
  - `target_type == 1`：dm-zero
- 为 `product_a/system_a/system_ext_a/vendor_a/mi_ext_a` 生成确定性的 device-mapper table
- 对零长度分区分明标注 empty，不编造设备
- 结构化 JSON 输出至少包含：
  - partition name
  - image size bytes
  - sectors
  - extent 列表
  - 目标类型
  - physical sector start
  - 可直接供后续 `dmsetup` 使用的 mode/table
- 默认只输出到 stdout 或指定 `--output` 文件
- 不执行 `dmsetup`、fastboot、adb、su、remount，也不写任何设备
- 输出路径不得覆盖旧文件，除非显式 `--force`

`vendor-mount-plan.md` 必须包含：

- `super` 物理分区、LP extent 到 dm 设备的映射关系
- 为什么不能用 ext4 展开目录冒充原厂 vendor 分区
- AVB/verity 边界：不得绕过或关闭校验作为默认方案
- initramfs 将来的调用顺序：
  1. 等待 super block device
  2. 生成/核验 dm table
  3. 创建只读 dm 设备
  4. 验证 ext4/AVB 标识或明确标注未验证
  5. 挂载 vendor/product/system_ext
  6. 记录失败日志并留在 initramfs shell
- 明确当前代码只做离线生成，不宣称真机挂载已通过

测试要求：

- 使用合成的多 extent 与 zero extent fixture
- 断言扇区、字节、表格顺序、目标和负向输入错误
- 断言默认模式不调用任何设备命令
- 至少运行 Python 编译和新增测试

## 交付

- 将完整文件与测试结果写入 `D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04`
- 钉钉通知状态写：
  - 项目：`VENDOR-DM-001`
  - 状态：`review_ready`
  - 说明“等待 Codex 审查”
- 不写“已刷机”“真机通过”“保持原功能”
- 验收度仍为 0%，直到真机证据出现
