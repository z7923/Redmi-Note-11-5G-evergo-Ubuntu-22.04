# DSH evergo root 采集结果复审

对象：`E:\demo\evergo-root-20261229\`

## 结论

结果可用。安全分区的哈希和大小与 Codex 真机 root-safe 报告完全一致；DSH
没有读取 `nvdata/nvram/persist/protect*/sec1/seccfg` 的原始内容，只采集了
节点、设备号和大小。

## 已核对一致

- 获取身份：`uid=0(root)`，Magisk context。
- `boot_a`：Magisk v31.1 + algorithm NONE 候选，哈希 `ab5cc4b4…d4a5`。
- `boot_b`：官方 OS1.0.1.0 boot，哈希 `cfa33691…9b64`。
- `md1img_a == md1img_b`，整分区哈希 `b145a825…9f48`，大小
  209,715,200 字节。
- `vendor_boot_a == vendor_boot_b`，整分区哈希 `3b6a07d0…1351`，大小
  67,108,864 字节。
- `md1img_a/b` 的前 68,194,768 字节与官方 `md1img.img` 一致，SHA256
  `60f51251…c61d`。DSH 最初只抽查尾部两段 1 MiB；Codex 追加完整读取
  剩余 141,520,432 字节，SHA256 为
  `f117bd66b71e1ed85e1d4f4939d8751d0c11dbb9be4d96c97cf82dde7be3a499`，
  与同长度全零数据完全一致，现已确认整个剩余区域全零。

## modem/CCCI 新证据

- modem FSM 实际从 state 2 → 3 → 4，并出现 `ccci_md1: ready`。
- `ccci_mdinit`、`ccci_rpcd`、`nvram_daemon`、`ccci_fsm1` 正常运行。
- `gsm0710muxd` 打开 `ttyC0`，`mtk_agpsd` 打开 C2K AGPS CCCI 端口。
- RILD 的 `RILD MCL Dispatcher` 打开 `ccci_vts`，`Ril Proxy Main` 打开
  `ccci_wifi_proxy` 并映射共享内存。
- 音频 HAL 线程打开 `ccci_aud` / `ccci_raw_audio`；`emdlogger` 打开 modem
  日志 CCB 通道。
- 该项证明在 OEM 4.14 Android 环境中完整 modem 数据链存在；尚不等于该
  链路已在 Ubuntu 22.04 用户态启动。

## 必须修正的问题

1. DSH 最终回复宣称存在 `summary` / `summary.md`，实际目录只有
   `collect.sh`、`report.txt`、`report.redacted.txt`、`sha256-result.txt`，
   `summary` 不存在。
2. `report.txt` 虽未导出敏感分区原文，但含 `androidboot.uniqueno`、
   `cpuid` 和 `lcm_tp_lockdowninfo`，只能留在本机私有目录，禁止上传、提交
   或贴进聊天。项目仅收录 `report.redacted.txt`。
3. `collect.sh` 最初只脱敏 `serial|serialno|imei|meid`，因此原始报告仍含
   `uniqueno/cpuid/lcm_tp_lockdowninfo`；后续版本应在写盘前直接脱敏，不应
   先生成未脱敏中间文件。

## 安全收录

项目目录：`device-capture/dsh-root-20261229/`，仅收录：

- `collect.sh`
- `report.redacted.txt`
- `sha256-result.txt`

未复制原始 `report.txt`。
