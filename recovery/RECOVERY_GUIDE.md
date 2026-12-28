# evergo 实验启动恢复指南

## 当前临时启动测试

本轮只使用：

```
fastboot boot boot-ubuntu2604-desktop-8gib-tianma-*-avb-test.img
```

该命令只把镜像加载到 RAM，不写入 `boot_a`、`boot_b` 或 `userdata`。

如果手机停在黑屏或候选 initramfs：

1. 断开再连接 USB。
2. 长按电源 15～20 秒强制重启。
3. 正常应重新进入原 HyperOS。

## 如果未来已刷写实验 boot

进入 fastboot：

1. 关机。
2. 按住音量下键并连接 USB，或按住音量下键 + 电源。
3. 确认：

```powershell
fastboot getvar product
fastboot getvar current-slot
fastboot getvar unlocked
```

必须看到 `evergo`、`a`、`yes`。

仅恢复官方 boot，默认只打印命令：

```powershell
& D:\AndroidUbuntu26ReBuild\recovery\restore-stock.ps1 -Mode BootOnly
```

确认后执行：

```powershell
& D:\AndroidUbuntu26ReBuild\recovery\restore-stock.ps1 -Mode BootOnly -Execute
```

如果已经刷过实验 userdata，需要恢复 Android 初始 userdata：

```powershell
& D:\AndroidUbuntu26ReBuild\recovery\restore-stock.ps1 -Mode BootAndUserdata -Execute
```

注意：`BootAndUserdata` 会清空 Android 内部存储数据，但不会触碰
`nvdata/nvram/persist/lk/tee/md1img/preloader`。

## 官方恢复文件

恢复目录：

`D:\AndroidUbuntu26ReBuild\recovery\stock-OS1.0.1.0`

包含：

- boot.img
- dtbo.img
- vbmeta.img
- vbmeta_system.img
- vbmeta_vendor.img
- userdata.img
- SHA256SUMS

不要自行刷写：

- preloader
- lk_a/lk_b
- tee_a/tee_b
- md1img_a/md1img_b
- nvdata
- nvram
- persist

这些包含启动链、安全环境、基带和射频校准数据。当前实验不需要改它们。

## 更严重情况

如果快启动和正常恢复都不可用，再使用完整官方线刷包
`OS1.0.1.0.TGBCNXM` 的 SP Flash Tool/scatter 流程。该步骤必须
由人工确认后执行，不能自动运行。
