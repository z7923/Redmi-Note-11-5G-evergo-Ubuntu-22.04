# Muse 必须采用的最新权威状态

更新时间：2026-12-28

## 最高优先级：以本文件为准

Muse 的旧上下文已经落后。后续任务不得继续把“尚无真实镜像”“boot 未构建”“只能纸上分析”当作当前状态。

## 已验证产物

### Ubuntu 26.04 rootfs / userdata

- GitHub Actions run：52313574897，success
- 离线 CI：52313566272，success
- Tianma rootfs：
  - rootfs-ubuntu2604-desktop-8gib-tianma.tar.gz
  - 1,325,782,736 字节
  - SHA-256 3e8b681985845afbf824d78c5440eac3f1eabc73becb622ce7f96445b52c135e
- Tianma userdata：
  - userdata-ubuntu2604-desktop-8gib-tianma.simg
  - 3,731,079,520 字节
  - SHA-256 f5b645560d28c6a1a97810b8ca350cc1c2093c7e630e51295104cd0c9f1ed57a
  - Android sparse raw size = 8,589,934,592（8 GiB）
  - ext4 label = evergo-ubuntu
  - ext4 4096、524,288 inodes
  - 未启用 64bit、metadata_csum、orphan_file
- initramfs：
  - initramfs-ubuntu2604-desktop-tianma.cpio.gz
  - 2,481,476 字节
  - SHA-256 4a991e1db19a6a7b38abb0c5966e97194ef693e08c5ce6ea29819b7f1bf4d334
  - 68 个 CPIO 条目，gzip 完整性通过
  - 静态 ARM64 busybox、e2fsck、resize2fs、/init、/dev/console、/dev/null 均存在

## boot / AVB / 真机实验结论

- 官方 boot header v2、kernel、DTB 已精确解析
- 官方内核：4.14.186-perf-g75f5627fcaea
- 官方 boot DTB：d7b7ab1e 封装，内部 FDT
- 官方嵌入式 vbmeta：RSA4096、algorithm=1、flags=0
- mkbootimg_v2 用官方 kernel/ramdisk/DTB 反向重建：
  - 37,543,936 字节
  - 与官方原始前缀逐字节一致
  - SHA-256 f2558eaa1af02956d77f845e980e3c901afd742b201d468a716e7947ce9db291
- unsigned algorithm-0 AVB footer 的隔离测试：
  - boot-stock-payload-unsigned-alg0-avb-test.img
  - 成功启动回 HyperOS
  - 证明当前解锁 LK 接受该 footer
- fastboot boot（仅 RAM 临时启动）在此 LK 上不可靠：
  - 候选镜像和官方原始 boot 都会在 Booting 后 USB 断开
  - 不能再用 fastboot boot 作为主要验证方式
- 官方 ramdisk 增加 marker 后解析、重写、重压、重新打包：
  - 最终也能启动回 Android
  - 证明 CPIO 重写、gzip 重压、boot 打包链和 AVB footer 均可工作
- 最小 busybox 自定义 initramfs：
  - 写入 boot_a 后未枚举 USB/ADB
  - 已恢复官方 boot
- 混合诊断 boot：
  - 保留完整官方 ramdisk 文件
  - 临时替换 /init 为使用 /system/bin/sh 的诊断脚本
  - 脚本等待 UDC、尝试 RNDIS，20 秒后 exec /system/bin/init
  - 真机最终自动回到 Android，ADB 恢复
  - 说明“完整官方 ramdisk + 替换 init + 自动回 Android”的混合方案可行
- 当前手机：
  - 官方签名 stock boot_a 已再次刷回
  - 恢复后曾重新检测到 ADB，槽位 _a；随后 USB 再次消失，需重新插拔确认 sys.boot_completed
  - super、userdata、persist、基带、TEE、LK、preloader 均未修改

## 尚未完成

- 尚未刷入 Ubuntu userdata
- 尚未真机启动 Ubuntu systemd/GNOME
- 尚未验证显示、触摸、GPU、Wi-Fi、蓝牙、音频
- 尚未接入 Halium/libhybris、RILD、CCCI、NVRAM、电话、短信、移动数据、VoLTE/5G
- 尚未接入相机
- 真机验收度仍为 0%

## 当前正确技术路线

下一版启动镜像应采用混合 initramfs：

1. 基于完整官方 ramdisk，不采用最小 busybox CPIO 作为唯一根。
2. /init 使用官方 /system/bin/sh。
3. 增加 busybox、e2fsck、resize2fs 及其库到官方 ramdisk。
4. 找 LABEL=evergo-ubuntu 的 userdata：
   - 找到：挂载 ext4、首次 resize2fs、switch_root 到 Ubuntu systemd
   - 找不到：exec /system/bin/init 回到 Android
5. 保留 UDC 等待和失败日志。
6. vendor/system/product/system_ext 按 VENDOR-DM-001 静态表只读创建和挂载，未通过则停止 Halium 模式。

## Muse 当前任务边界

- 继续 VENDOR-MOUNT-002 时必须使用当前源码重新生成证据
- 当前 scripts/test-vendor-mount-bundle.py 旧版曾直接报 AttributeError
- 必须提供 18 项 fakebin 行为测试、双目录 PASS、两次生成 SHA-256 一致
- 不要修改 Codex 正在处理的：
  - config/initramfs-init.sh
  - config/gadget-setup.sh
  - scripts/build-initramfs.sh
  - boot 候选文件与 recovery
- 不得宣称可刷机、Ubuntu 已启动、真机功能正常
