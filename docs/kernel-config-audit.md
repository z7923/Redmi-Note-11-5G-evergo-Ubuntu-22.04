# 内核配置审计：主线桌面实验 vs Halium 目标（第 2 轮实测）

审计对象：builder pin 0017a21e 的 config/evergo.config（12140 行，3420 个 =y），
内核树 Evergo-Mainline/linux_evergo master cf68f2ab（sparse 检出 DTS + panel 驱动）。

## 面板标识核实（源码级，已验证）

- drivers/gpu/drm/panel/panel-k16a-vdo.c：compatible 表同时含
  "k16a_36_02_0a_vdo,lcm"（Tianma）与 "k16a_42_02_0b_vdo,lcm"（CSOT），
  两者均为 Novatek NT36672C，各有 60/90Hz mode 与独立 init 序列。
- arch/arm64/boot/dts/mediatek/mt6833-xiaomi-evergo.dts panel@0 默认
  compatible = Tianma；注释却写该开发机是 CSOT（LK 报告 k16a_42…），
  注释与 compatible 不一致——上游文档漂移的又一例。builder build.sh 用
  python 按 PANEL 改写 DTS，所以构建时 PANEL 决定最终 compatible；
  本项目补丁 0001 已把 PANEL 改为显式必填，不默认任何一种。
- 结论：两个标识真实存在且与触摸固件绑定（Tianma→novatek_ts_fw.bin，
  CSOT→novatek_ts_ct_fw.bin）。本机是哪一种仍未知，待真机采集。

## 配置现状（主线桌面路线）

已开：DRM_MEDIATEK、SND_SOC_MT6833_MT6359、USB_GADGET+CONFIGFS
（NCM/RNDIS/ECM）、EXT4/SQUASHFS/F2FS/EROFS、OVERLAY_FS=m、
POWER_SUPPLY、MTK_THERMAL/LVTS、DMABUF_HEAPS、CGROUPS/NAMESPACES/SECCOMP。
未开：CONFIG_ANDROID_BINDER_IPC（明确 not set）、ASHMEM 无此项。

## Halium 目标差异清单（路线 B 需要补的）

1. CONFIG_ANDROID_BINDER_IPC=y + binderfs（CONFIG_ANDROID_BINDERFS）：
   libhybris/HAL 服务通信前提，主线配置当前完全没有。
2. Android 兼容的 dmabuf/ION 行为、sync_file、sw_sync 评估。
3. vendor 模块加载路径（.ko 与主线 vermagic 不兼容是预期，路线 B 应以
   原厂 GPL 内核或兼容内核为基线，而非往主线树硬塞 vendor 模块）。
4. SELinux 策略与 Android init 共存方式（精简 Android 环境在容器/
   chroot 中跑 HAL，Ubuntu 侧经 binder/hwbinder 通信）。
5. CCCI/mailbox/dpmaif：主线全缺，基带数据面是阶段 4 的硬 blocker，
   配置层面无可开选项，必须新写或移植驱动。

## 未做（诚实标注）

- DTB 未实际编译：本环境无 dtc 与 aarch64 交叉编译器。CI workflow
  ci-offline.yml 含内核配置检查步骤，DTB 编译列入 Actions 构建矩阵。
- 未编造原厂 defconfig/DTS：原厂 GPL 源码与本机 HyperOS 1 的对应关系
  要等真机 fingerprint 后才能定位。
