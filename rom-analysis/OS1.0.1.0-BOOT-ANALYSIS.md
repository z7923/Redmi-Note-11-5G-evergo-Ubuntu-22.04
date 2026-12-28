# evergo OS1.0.1.0.TGBCNXM 官方线刷包启动链分析

日期：2026-12-27

## 结论

已下载的官方线刷包与真机 HyperOS 1 基线一致。包内 `boot.img` 的 OEM 内核版本和构建时间与手机一致，可作为后续 Ubuntu 启动镜像的不可替换内核基线进行离线设计。

本轮只做下载校验、ADB 只读核对和离线解包分析。未调用 root/su、remount，未写入或擦除任何手机分区。

## 线刷包

- 文件名：`evergo_images_OS1.0.1.0.TGBCNXM_20240206.0000.00_13.0_cn_869f7220f4.tgz`
- 字节数：`5225251879`
- SHA-256：`FE52A0BEB196C97F4DB19E66FCDFCBA78FD8B09CAFCEE2ED6ACCA595C893D915`
- gzip/tar 完整性检查：通过，47 个条目

## 真机实时只读核对

- ADB 设备：`evergo` / `21091116AC`
- HyperOS：`OS1.0`
- 构建：`V816.0.1.0.TGBCNXM`
- Android：13，fingerprint 为 `Redmi/evergo/evergo:13/TP1A.220624.014/V816.0.1.0.TGBCNXM:user/release-keys`
- 当前槽位：`_a`
- Bootloader：已解锁（`ro.boot.flash.locked=0`）
- Verified Boot：`orange`
- 启动完成：`sys.boot_completed=1`
- ADB shell：普通 `uid=2000`，未提权
- SELinux 实时状态：`Enforcing`
- 面板属性：`vendor.panel.display=XINLI`

注意：官方 `boot.img` 的旧式 cmdline 写有 `androidboot.selinux=permissive`，但真机实时状态为 `Enforcing`。项目不得把构造镜像中的 cmdline 当作放宽真机 SELinux 的依据。

## boot.img

- 格式：Android boot image header v2
- Header size：`1660`
- Page size：`2048`
- OS version raw：`0x18000182`
- cmdline：`bootopt=64S3,32N2,64N2 androidboot.selinux=permissive buildvariant=user`
- Kernel 地址：`0x40080000`
- Ramdisk 地址：`0x51100000`
- Tags/DTB 地址：`0x47c80000`
- kernel：`15733062` 字节，gzip，SHA-256 `3a26eed5733c4c2223c7b2da75d838f9d8596a210b711f571aa27846c3d002fe`
- ramdisk：`21636384` 字节，gzip，SHA-256 `257c5c3971f4423711fcf2cec6e6962f74c17275c5a4099ba248006de3dc6635`
- DTB wrapper：`169925` 字节；内部 offset 64 为标准 FDT，大小 `169861` 字节
- DTB section SHA-256：`48a5ec371760b5490ae0643ae12a0902b8e02a4dce47c76baa33b9e41bc15db3`

解压后的内核：

- 格式：ARM64 Linux Image，gzip 解压后 `43225088` 字节
- 版本：`4.14.186-perf-g75f5627fcaea`
- 编译器：Android clang 11.0.1 / LLD 11.0.1
- 构建时间：`Tue Feb 6 13:55:14 CST 2024`
- 与真机当前内核版本精确一致

Ramdisk：

- gzip 解压后：`43382528` 字节
- 格式：newc CPIO
- 条目：992
- 含 `first_stage_ramdisk/fstab.emmc` 与 `first_stage_ramdisk/fstab.mt6833`

## 设备树与面板

`dtbo.img` 使用 MediaTek DT table 封装：

- Header magic：`0xd7b7ab1e`
- table version：0
- page size：`0x800`
- FDT entry 数：1
- FDT 大小：`102661` 字节

DTBO 中实际存在：

- `panel1@0`：`k16a_36_02_0a_vdo,lcm`，源码映射为 **Tianma**
- `panel2@0`：`k16a_42_02_0b_vdo,lcm`，源码映射为 **CSOT**
- `panel3@0`：`virtual,default,vdo`
- 触摸：`novatek,NVT-ts-spi`
- Novatek 节点同时引用 `panel1` 和 `panel2`
- 指纹 GPIO 配置指向 Goodix

真机属性 `vendor.panel.display=XINLI` 仍不能可靠映射到 Tianma 或 CSOT。当前结论仍是 **面板 UNKNOWN**；只能继续维护 Tianma/CSOT 两个显式变体，禁止默认猜测。

## 分区与启动链

scatter 文件确认：

- `boot_a` size：`0x8000000`（128 MiB），提供 `boot.img`
- `vendor_boot_a` size：`0x4000000`（64 MiB），但 `file_name: NONE`、`is_download: false`、`operation_type: INVISIBLE`
- `dtbo_a` size：`0x800000`（8 MiB），提供 `dtbo.img`
- `super` size：`0x220000000`（8.5 GiB），提供 `super.img`
- `userdata` size：`0x280000000`（10 GiB），提供占位 `userdata.img`

官方包没有独立 `vendor_boot.img`。当前启动链以 `boot.img + dtbo.img + vbmeta*.img` 为主；不能在未核对设备现有 `vendor_boot_a` 内容前假设该分区为空或可省略。

## 下一步

1. 离线提取并解析 `super.img`，确认其中 `vendor/system/product/system_ext/odm` 的逻辑分区布局。
2. 从厂商分区核对 HAL 配置、固件、init 服务以及 `vendor.panel.display` 的来源。
3. 以官方内核、DTB 和设备树为精确基线设计 Ubuntu 26.04 initramfs/boot 布局。
4. 生成并审查 rootfs、boot、userdata 产物，补齐哈希、回滚与恢复方案后，才进入真机刷写阶段。
