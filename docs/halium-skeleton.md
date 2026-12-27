# HyperOS 1 原厂兼容层离线骨架（仅设计，待真实固件填充）

状态：仅设计。本轮没有真实 vendor 分区、HAL 清单或属性，以下全部是
接口边界与待填充 manifest，不是已实现功能。

## 布局（目标形态）

Ubuntu 22.04 rootfs（systemd/GDM/GNOME）
├─ /usr/libexec/evergo-hal/        libhybris 桥与兼容服务（待基线）
├─ /vendor -> 只读挂载原厂 vendor（来源待真机确认，不猜分区名）
├─ /android/                       精简 Android 环境（init + HAL 服务）
│   ├─ system/  （最小 bionic 运行时，版本须与 HyperOS 1 匹配）
│   └─ vendor/  （原厂 .so 原样，不重写闭源库）
└─ binderfs 挂载点（需内核开 ANDROID_BINDER_IPC，见 kernel-config-audit）

## 待填充 manifest（真机采集后逐项填，禁止预填猜测值）

| 项 | 来源 | 状态 |
|---|---|---|
| HyperOS 精确版本 / fingerprint | getprop | 未知 |
| vendor HAL 清单（lshal / vintf manifest） | 真机只读采集 | 未知 |
| 内核版本与模块清单 | uname / lsmod | 未知 |
| RIL 库名与 oFono 插件对应关系 | vendor 清单 | 未知 |
| IMS 服务名与运营商配置 | vendor 清单 | 未知 |
| Camera HAL 版本与标定库位置 | vendor 清单 | 未知 |
| 传感器/音频 HAL 接口版本 | vintf | 未知 |

## 接口边界（谁复用、谁新写）

- 复用原厂二进制：相机、音频、传感器、RIL、IMS 的 .so 放精简 Android
  环境运行，经 libhybris/hwbinder 与 Ubuntu 交互，不强行重写。
- 需内核工作：binder/binderfs 配置、CCCI/mailbox/dpmaif（主线缺失）、
  modem 加载与 NV/校准解析——阶段 4 硬 blocker。
- 需 Ubuntu 侧新写：oFono 插件适配、相机桥（HAL→PipeWire/libcamera
  方向待评估）、传感器 iio 桥、蓝牙出厂地址读取方案。
- 基带固件继续跑在调制解调器上；modem 分区不是可加载到 Ubuntu
  进程的驱动，禁止写入/恢复/公开校准类分区。

## 依赖顺序

真机采集（TASK-0003）→ 定位匹配的原厂 GPL 内核源码 → 定 Halium 基线
（现有 Halium 11 实验仓库不可构建，见 docs/halium-risk.md）→ 逐 HAL 接入。
前一步未过，不宣称后一步完成。
