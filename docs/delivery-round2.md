# 离线交付说明（TASK-0001，第 2 轮）

## 现在能构建什么

- Ubuntu 22.04 Jammy desktop rootfs + 双面板 boot/userdata 镜像：
  脚本与补丁齐备（scripts/build-ubuntu2204.sh + patches/0001），在
  Ubuntu 24.04 构建机或 GitHub Actions 一条命令构建，PANEL 显式二选一，
  产物名 evergo-ubuntu22.04-desktop-8gib-<tianma|csot>-{boot.img,userdata.simg}。
- 离线工具链（分区解析/备份校验/固件一致性/日志过滤/产物校验）：
  已在本环境用合成数据自测通过（scripts/run-selftests.sh，10/10）。

## 已实际生成并验证

- 官方 ubuntu-base-22.04.5 arm64 真实下载，SHA256 与官方一致（第 1 轮）。
- 补丁 0001 干净套用 + 静态检查（第 1 轮）；面板标识在内核 DTS 与
  panel-k16a-vdo.c 驱动源码核实（第 2 轮，cf68f2ab）。
- 内核配置审计：evergo.config 12140 行实测，Binder 未开是路线 B 首要差异。
- 6 个新脚本 py_compile/bash -n 通过，合成自测 10/10（第 2 轮实跑）。

## 仅源码准备 / 未实际构建

- 完整 desktop rootfs 与 boot.img：未实际构建（本环境无
  qemu-aarch64-static、无 aarch64 交叉编译器、无 dtc；apt 无候选）。
  不假称成功；CI workflow 已备好矩阵构建与 SHA256 清单。
- Halium 兼容层：仅骨架与待填充 manifest（docs/halium-skeleton.md）。
- shellcheck 未在本环境运行（未安装）；ci-offline.yml 在 CI 中跑。

## 接入手机后最小信息集（只读采集）

面板标识、HyperOS 版本/fingerprint、安全补丁、内核版本、当前槽位、
分区表（by-name + /proc/partitions）、HAL 清单、模块清单。
跑 scripts/collect-device-info.sh 后用 parse-partitions.py /
check-firmware.py 分析；不采集 IMEI/MAC/序列号。

## 首次真机验证顺序（阶段 2 前置）

1. 采集并确认面板 → 选对应面板产物，禁止试错刷入。
2. 备份设计确认（check-backup.py 预检通过）→ 才讨论任何写入。
3. 显示/触摸/USB 网络/日志通道 → 恢复路径演练 → 再进硬件逐项。

## 停止与回退条件

- 面板未确认、备份预检失败、产物 SHA 不符：立即停止，不刷入。
- 刷入后无显示且 USB 网络不通：按恢复方案回原厂槽位（方案待分区表
  确认后细化，本轮不猜命令）。
- 任何涉及 modemst/nvram/persist/proinfo 的操作：永久禁止。
