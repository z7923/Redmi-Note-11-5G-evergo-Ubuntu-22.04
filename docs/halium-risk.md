# Halium 11 vs HyperOS 1 兼容风险

## 现有实验仓库的真实状态 [已验证]
rnkr344/Ubuntu-Touch-Halium-11-Build-for-Redmi-Note-11T-5G
HEAD 0c3b2cc9，仓库只有 README.md 与 Raj.txt 两文件；
workflow 文本躺在 Raj.txt 里，没放进 .github/workflows，
GitHub 根本不会跑它；它引用的 android_device_xiaomi_evergo、
android_kernel_xiaomi_evergo、android_vendor_xiaomi_evergo
三个仓库均不存在；workflow 里 lunch 的是 aosp_arm64 通用目标，
没有检出 evergo 设备树。无 license，无构建产物，无真机证据。
结论：占位/草稿仓库，不能作为阶段 2 起点，README 的刷机步骤
不要执行。

## 就算 Halium 11 能构建，与 HyperOS 1 的代差风险
- Android 基线：Halium 11 = Android 11 vendor 接口；HyperOS 1
  基于更新的 Android（上游主线项目分析的 stock 是 V14/Android 13，
  本机精确版本待采集）。vendor HAL 接口版本（HIDL/AIDL）、
  VNDK、SELinux 策略、init rc 语法都可能对不上。
- 内核：Halium 需要带 binder/ashmem 等 Android 补丁的 vendor 内核；
  HyperOS 1 的原厂内核版本未知，模块签名与 vendor 模块加载方式
  （vendor_dlkm 等）需实机确认。
- 固件：基带 md1img、CONNSYS、SCP/SSPM/MCUPM 固件与 vendor
  分区版本绑定，跨版本混搭是射频与传感器故障的常见来源。
- 相机/音频/传感器 .so 与 framework 版本强绑定，抽出来单跑
  需要精简 Android 环境整体对齐，不是拷几个 .so 就行。

## 确定匹配基线的方法
1. 先采集本机 HyperOS 精确版本与 fingerprint（阶段 0 脚本）。
2. 找与该版本同源的原厂线刷包或 vendor 镜像，只做离线分析，
   核对 HAL 清单、init rc、内核版本、固件版本四件套。
3. 以该基线决定 Halium 版本（大概率不是 11），再评估
   device/kernel/vendor 树从哪来：原厂 GPL 内核源码重编 +
   vendor 闭源件原样复用。
4. 基线未定之前，阶段 4/5 的电话与相机只做接口边界设计，
   不承诺时间表。