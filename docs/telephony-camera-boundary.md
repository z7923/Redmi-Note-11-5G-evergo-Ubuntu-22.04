# 接口边界：什么复用、什么重写

## 基带与电话（阶段 4/5）
- 原厂复用：modem 固件（md1img，跑在天玑调制解调器上）、
  射频校准与 NV 数据（只留在原分区，永不搬运）、vendor RIL/IMS 闭源件。
- 内核补丁/新驱动：CPU 侧 CCCI/mailbox 通信驱动、dpmaif 数据面、
  modem 固件加载与电源域。主线目前全缺 [上游自述]，
  同 SoC 的 A22x 项目 modem 只到 HS2 早期阶段。
- libhybris/兼容服务：vendor RIL 通过 Halium 容器或兼容服务暴露给
  oFono；IMS/VoLTE 依赖厂商 IMS 服务与运营商配置，是最脆的一环。
- 重写：oFono 插件侧的 AT/厂商协议适配、ModemManager 插件二选一，
  在基线确定后评估。SIM/短信/数据先于 VoLTE，5G 最后。

## 相机（阶段 5）
- 现状：主线有 s5kjn1/ov8856/imx355/ov02 sensor 驱动，
  但无 MT6833 seninf（CSI-2 RX）与 camsys/imgsys ISP 平台驱动，
  有 sensor 也取不了流 [上游 CAMERA-MODEM.md]。
- 路线 B 复用：Camera HAL + vendor 标定库在精简 Android 环境运行，
  经 libhybris/相机服务桥给 Ubuntu 侧（PipeWire/libcamera 桥）。
- 路线 A 重写：seninf + camsys 驱动 + libcamera MTK pipeline + 3A，
  月级工程，标定数据格式未公开。短期不做，先桥后原生。

## 音频/传感器/蓝牙（阶段 3 的尾巴）
- 主线已宣称音频（MT6833 AFE + MT6359 + AW8697）、振动、
  ALS/加速度可用；陀螺/磁力计依赖 SCP sensor hub，未通。
- 蓝牙核可上电但无出厂地址：地址在 vendor 侧，
  需从原厂环境读出并喂给 BlueZ 的方案，禁止编造地址。

## 判定标准
每项功能以真机测试记录为准：SIM 注册、短信收发、通话音频、
移动数据、VoLTE 通话、前后摄取景与拍照。没记录 = 未完成。