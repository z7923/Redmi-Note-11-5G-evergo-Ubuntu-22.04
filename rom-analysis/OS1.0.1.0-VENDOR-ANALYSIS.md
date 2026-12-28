# evergo OS1.0.1.0.TGBCNXM super/vendor/基带分析

日期：2026-12-27

## 结论

官方线刷包中的 `super.img` 已通过 Android sparse 和 LP metadata 解析，当前 `_a` 槽的 `vendor_a`、`product_a`、`system_ext_a`、`mi_ext_a` 已选择性导出。厂商 HAL、固件和基带容器均已做离线核对。

本轮仍未连接 ADB 写入、提权、remount 或刷机，手机分区没有被修改。

## super.img 与动态分区

- Android sparse magic：`0xed26ff3a`
- sparse raw size：`9126805504` 字节
- block size：`4096`
- sparse chunk 数：`5706`
- LP metadata：`10.2`
- 分区表记录：10
- extent 记录：6
- group 数：3
- block device 数：1

当前 `_a` 槽相关逻辑分区：

| 分区 | 字节数 | 约 |
| --- | ---: | ---: |
| `vendor_a` | 777711616 | 742 MiB |
| `product_a` | 4680691712 | 4.36 GiB |
| `system_a` | 1277648896 | 1.19 GiB |
| `system_ext_a` | 631115776 | 588 MiB |
| `mi_ext_a` | 282624 | 276 KiB |

`_b` 槽中只有 `system_b` 记录为 128110592 字节；其余 `product_b/system_ext_b/vendor_b/mi_ext_b` 长度为 0。当前运行槽为 `_a`，本轮提取也只针对 `_a`。

分区元数据保存在 `super-metadata.json`，解析工具为 `lpunpack_sparse.py`。该工具直接随机读取 sparse 镜像，无需先生成 9.1 GB raw 中间文件。

## 文件系统与 AVB

- `vendor_a.img`：ext4，label `vendor`，SHA-256 `ae13b07daafe19911c2c207cc810f59c5a0e90d3b142b8ee2d1dd1a2947eb158`
- `product_a.img`：ext4，label `product`
- `system_ext_a.img`：ext4，label `system_ext`
- 三个分区末尾均有 `AVBf` footer，说明 AVB 元数据位于分区尾部；不能用普通 ext4 展开目录直接重建后冒充原分区
- 7-Zip 报告 ext4 镜像后有 tail data，对应 AVB footer 区域

## vendor build.prop 基线

- `ro.product.vendor.device=evergo`
- `ro.product.board=evergo`
- `ro.board.platform=mt6833`
- `V816.0.1.0.TGBCNXM`
- vendor security patch：`2024-02-01`
- `ro.vendor.build.version.release=12`
- `ro.vendor.build.version.sdk=31`
- `ro.hardware.egl=meow`
- `ro.hardware.hwcomposer=mtk_common`
- `ro.hardware.fingerprint` 能力由 Goodix side-cap 配置提供

vendor 是 Android 12/API 31 冻结厂商分区，而系统 runtime 是 Android 13/API 33；这是 Android 设备常见的 vendor/system 代际组合，不能仅因此判定为版本错误。

## VINTF/HAL

共解析 37 个 VINTF manifest 文件，全部 XML 解析成功：

- HAL 记录：101
- 唯一 HAL 名称：80
- 完整数据：`vendor-hal-summary.json`

关键 HAL：

- 基带：`android.hardware.radio@1.2`、`android.hardware.radio.config@1.3`、`vendor.mediatek.hardware.mtkradioex@3.0`、`vendor.mediatek.hardware.radio_op@3.0`、`vendor.mediatek.hardware.videotelephony@1.0`
- 双卡/IMS/RILD：`mtkfusionrild -l libmtk-ril.so`，VINTF 暴露 `slot1/slot2`、`imsAospSlot1/imsAospSlot2`、`se1/se2`、`em1/em2`
- 音频：`android.hardware.audio@7.0`、`audio.effect@7.0`、`bluetooth.audio@2.1`
- 相机：`android.hardware.camera.provider@2.6`、`camerahalserver`、`vendor.mediatek.hardware.camera.*`
- 显示：`android.hardware.graphics.allocator@4.0`、`composer@2.1`、`mapper@4.0`、`vendor.mediatek.hardware.composer_ext@1.0`、`vendor.xiaomi.hardware.displayfeature@1.0`
- 触摸/指纹：`vendor.xiaomi.hardware.touchfeature@1.0`、`android.hardware.biometrics.fingerprint@2.1`、`vendor.goodix.hardware.biometrics.fingerprint@2.1`
- 连接：Wi-Fi HIDL 1.0-1.5、hostapd 1.0-1.3、supplicant 1.0-1.4、Bluetooth HIDL 1.1、GNSS 1.1/2.1
- 传感器/电源/热管理/充电/USB：MediaTek sensors 2.0、power、thermal、micharge、USB HIDL
- DRM/媒体：Widevine、ClearKey、C2 1.1、OMX、MediaTek codec 与显示处理组件

这些 HIDL/AIDL 接口需要 Android Binder/hwbinder 运行环境和兼容的 vendor 服务。Ubuntu 原生直接启动厂商 ELF 不能自然满足其 Binder/SELinux/init 依赖，因此目标路线仍为 Halium/libhybris 或等价 Android vendor 兼容层。

## 固件与基带

vendor 文件中确认存在：

- Novatek 触摸：
  - `novatek_ts_fw.bin`
  - `novatek_ts_ct_fw.bin`
  - `novatek_ts_mp.bin`
  - `novatek_ts_ct_mp.bin`
- MediaTek Wi-Fi/蓝牙：
  - `WIFI_RAM_CODE_soc2_2_1_1.bin`
  - `WIFI_RAM_CODE_soc2_2_1a_1.bin`
  - `soc2_2_ram_bt_1_1_hdr.bin`
  - `soc2_2_ram_bt_1a_1_hdr.bin`
  - `soc2_2_ram_wifi_1_1_hdr.bin`
  - `soc2_2_ram_wifi_1a_1_hdr.bin`
- 相机 EEPROM、NFC、音频 DSP、GNSS 与 Multimedia/Display 配置

`md1img.img`：

- 大小：68194768 字节
- magic：`88 16 88 58 c0 e0 08 02`
- 容器标识：`md1rom`
- SHA-256：`60f512514ac65ff5577558a91a7db2a4a28103453aa81cd7d36ccf7a4a9ec61d`
- 内含 modem 标识：`XIAOMI_S0MP1_K6833V1_64_MDBIN_PCB01_MT6833_S00.MOLY_NR15_R3_MP_V29_5_P118.bin`

结论：基带不是可由 Ubuntu rootfs 重写的一段普通驱动。应保留原厂 `md1img_a`、`lk_a`、`tee_a`、`vendor_a`、`nvdata/nvram/persist` 数据及校准信息，并让兼容层启动原厂 RILD/CCCI/NVRAM 服务。任何完整重刷前必须另行设计并验证这些持久分区的备份与恢复。

## 面板属性来源

已确认：

- `vendor/build.prop`、`product/etc/build.prop`、`system_ext/etc/build.prop` 均没有静态 `vendor.panel.display=XINLI`
- `vendor` 的 `libdisplayfeaturecontrol.so` 含有：
  - `vendor.panel.display`
  - `XINLI`
  - `TIANMA_1`
  - `TIANMA_2`
  - `readNodeLcm`
  - `/sys/class/wingtech/interface/hw_info/lcm`
- 因此可以确认 `XINLI/TIANMA_1/TIANMA_2` 是 Xiaomi displayfeature 使用的面板/色彩校准标识
- `XINLI` 仍不能直接等同于 Tianma 或 CSOT 的 kernel driver compatible

Bootloader `lk.img` 中的明确字符串：

- `k16a_36_02_0a_vdo`：注释为 `tianma nt36672c`
- `k16a_42_02_0b_vdo`：注释为 `csot nt36672c`

真机 `/sys/class/drm/card0-DSI-1/lcm_info` 节点存在，但普通 ADB shell 读取返回 `Permission denied`。在未提权、未绕过权限的前提下，当前面板仍须保持 **UNKNOWN**，继续分别构建 Tianma 和 CSOT 两个显式变体。

## 下一阶段

1. 基于官方 `boot.img` 的精确内核和 DTB 设计 Ubuntu initramfs/boot 镜像。
2. 明确 rootfs、vendor 兼容层、分区挂载与 verity/AVB 处理方案。
3. 设计可回滚的 `userdata` 镜像和首次启动数据迁移。
4. 在真实构建日志和哈希齐全前，不产生“可刷写”结论。
