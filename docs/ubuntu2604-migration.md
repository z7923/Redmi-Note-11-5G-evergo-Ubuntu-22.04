# Ubuntu 26.04 LTS 迁移记录（2026-12-27，TASK-0008）

> **已撤回历史记录（2026-12-28）**：26.04 的 systemd 259.9 与 OEM
> 4.14.186 内核硬性不兼容。当前目标已恢复 Ubuntu 22.04 LTS，见
> `docs/ubuntu2204-return.md`。本文件仅保留决策历史，不得据此继续构建或刷写。

## 当前目标 vs 历史实验

- 当前目标：Ubuntu 26.04 LTS / resolute / 完整 GNOME 50 desktop，
  EDITION=desktop、RAM_GIB=8、PANEL 显式 Tianma/CSOT。
  项目展示名 Redmi-Note-11-5G-evergo-Ubuntu-22.04（平台 slug evergo-ubuntu2204 为
  标识保留，入口与任务历史不变）。
- 历史实验：Ubuntu 22.04 Jammy（第 1–7 轮）。旧构建脚本、补丁、
  workflow 与产物保留为 legacy，标记「已废弃，不是当前目标」，
  不进入发布矩阵、默认配置、推荐命令与可刷写列表。
- 24.04/noble 仅作为构建机系统版本出现（Ubuntu 24.04 runner），
  不是目标系统，不进入默认构建。

## 官方来源核实（2026-12-27 实测）

- Ubuntu Base：https://cdimage.ubuntu.com/ubuntu-base/releases/26.04/release/
  文件 ubuntu-base-26.04.1-base-arm64.tar.gz 已真实下载，
  大小 35,092,106 bytes，SHA256
  5a1906794ced63a71a8119c3f211ef5f0bbe0a243001b4bbd41fdf80c5b219fd，
  与官方 SHA256SUMS 一致（首次下载曾校验不一致，重下后一致）。
- 软件源：https://ports.ubuntu.com/ubuntu-ports/dists/resolute/Release
  Suite=resolute、Version=26.04、含 arm64 与 main/restricted/
  universe/multiverse。
- resolute arm64 main 包版本实测：ubuntu-desktop 1.570、
  gnome-shell 50.1-0ubuntu1、gdm3 50.0-0ubuntu1、
  pipewire 1.6.2-1ubuntu1、snapd 2.74.1+ubuntu26.04.4、
  ibus-libpinyin 1.16.5-2、language-pack-zh-hans 1:26.04+20260417、
  fonts-noto-cjk 1:20240730+repack1-1build1、xwayland 2:24.1.10-1。
  GNOME 50 与用户目标一致；GDM/Wayland/PipeWire/Snap/中文/输入法
  均有 26.04 官方包，显示缩放与真机表现待真机验证，不照搬 22.04
  结论。

## 构建系统

- scripts/build-ubuntu2604.sh：默认 UBUNTU_VERSION=26.04、
  CODENAME=resolute、EDITION=desktop、RAM_GIB=8；非 26.04 直接
  拒绝；PANEL 无默认、双面板显式；下载官方 Base 并 sha256sum -c；
  resolute 源安装完整 ubuntu-desktop/GNOME 50；产物
  boot-ubuntu2604-desktop-8gib-<panel>.img、
  rootfs-ubuntu2604-desktop-8gib-<panel>.tar.gz；manifest 记录
  os_version/codename/desktop_environment/GNOME 版本/Base SHA256/
  内核 commit/面板/RAM/产物 SHA256。
- .github/workflows/build-ubuntu2604.yml：正式矩阵仅 26.04 ×
  双面板，ubuntu-24.04 runner。
- 命令规划器只推荐 26.04 构建与 ubuntu2604 产物；刷机闸门的
  boot 产物判定要求 label 含 ubuntu2604，旧 Jammy 产物不计入
  可刷写列表。
- scripts/test-2604.py 断言默认 26.04/resolute、官方源、桌面包、
  双面板、产物/manifest 命名、无 Jammy 默认路径，防回归。

## 构建状态

26.04 构建配置已更新但未在本环境实际生成完整 rootfs：本环境无
qemu-aarch64-static/交叉编译器（同前）。已真实完成：官方 Base
下载+SHA256 校验、resolute 包版本核实、脚本语法与无面板拒绝
（rc=2）、test-2604 6/6。在 Linux runner 执行：
UBUNTU_VERSION=26.04 CODENAME=resolute EDITION=desktop RAM_GIB=8
PANEL=<tianma 或 csot 标识> bash scripts/build-ubuntu2604.sh
禁止用旧 22.04 产物冒充 26.04。

## 残留检查（逐项）

搜索 22.04/jammy/ubuntu2204/24.04/noble：当前界面标题、总览、
构建页、命令规划器、默认脚本与 CI 均为 26.04；剩余旧字样仅在
历史任务摘要（TASK-0001 等）、legacy 标记的旧脚本/补丁/产物、
迁移说明与平台 slug 中，均已标注历史/已废弃。24.04 仅构建机。

## 接入手机后 26.04 确认命令（只读）

adb shell cat /etc/os-release   # 期望 VERSION_ID="26.04"、VERSION_CODENAME=resolute
adb shell gnome-shell --version # 期望 GNOME Shell 50.x
adb shell getprop ro.product.device
