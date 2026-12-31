# evergo 实验启动恢复指南

## 当前恢复基线（Ubuntu 22.04 路线）

手机当前已刷回官方 HyperOS Android。`fastboot boot` 在 evergo 的 MTK LK
上已实测不可靠：官方原厂 boot 与测试 boot 都可能报
`Booting FAILED usb_read failed (31)`。因此不得把 `fastboot boot` 当作
22.04 的主验证路径；先保持官方 boot，完成离线审查和恢复预检。

将来获得明确批准的混合 boot 候选时，文件名应为
`boot-ubuntu2204-desktop-*-unsigned.img`。未获批准前不得执行刷写。

如果测试候选停在黑屏、Redmi 循环或候选 initramfs：

1. 断开再连接 USB。
2. 长按电源 15～20 秒强制重启。
3. 混合 init 的预期安全回退是自动执行 `/system/bin/init` 回 HyperOS；
   若未回退，再进入 fastboot 使用下面官方恢复链。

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
& D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\recovery\restore-stock.ps1 -Mode BootOnly
```

确认后执行：

```powershell
& D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\recovery\restore-stock.ps1 -Mode BootOnly -Execute
```

如果已经刷过实验 userdata，需要恢复 Android 初始 userdata：

```powershell
& D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\recovery\restore-stock.ps1 -Mode BootAndUserdata -Execute
```

注意：`BootAndUserdata` 会清空 Android 内部存储数据，但不会触碰
`nvdata/nvram/persist/lk/tee/md1img/preloader`。

## 官方恢复文件

恢复目录：

`D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\recovery\stock-OS1.0.1.0`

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
