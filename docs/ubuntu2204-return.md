# 当前路线：Ubuntu 22.04 LTS（2026-12-28）

## 结论

活动目标恢复为 **Ubuntu 22.04 LTS（jammy）+ 完整桌面（GNOME 42）+ 原机
4.14.186 OEM 内核**。Ubuntu 26.04 不是暂缓，而是撤回：已实际安装到
26.04 userdata 的 systemd 259.9 明确不支持下述 OEM 内核，继续调 init
不能消除用户态 PID 1 的版本硬门槛。

## 已确认证据

- 手机：Redmi Note 11 5G / `evergo` / MT6833P / 天玑 810 / 8+128 GiB。
- HyperOS 版本名 `OS1.0`，当前槽位 `_a`，Bootloader 已解锁，Verified Boot
  为 orange；ADB 实测在线。
- OEM 内核：`4.14.186-perf-g75f5627fcaea`。
- 失败实验的 26.04 userdata 内 systemd 为 `259.9-0ubuntu0.1`；systemd v259.9
  README 写明最低支持 Linux 5.4，低于基线完全不受支持：
  <https://github.com/systemd/systemd/blob/v259.9/README>。
- Ubuntu 22.04 jammy 的 systemd 为 249 系列；systemd v249 README 的最低
  内核为 3.13：<https://github.com/systemd/systemd/blob/v249/README> 与
  <https://packages.ubuntu.com/jammy/systemd>。
- Ubuntu 24.04 的 systemd 255 最低内核为 3.15，并未优于 22.04 的现有
  4.14 基线，且会引入更多 4.14 缺少的用户态依赖；因此不选 24.04。

## 当前活动构建链

- `scripts/build-ubuntu2204.sh`：官方 Ubuntu Base 22.04.5 arm64、jammy/ports
  软件源、完整 `ubuntu-desktop`/GNOME 42、GDM、PipeWire、中文输入法、SSH；
  生成保守 ext4 userdata（不启用 64bit/metadata_csum/orphan_file）和独立
  initramfs，可选接入库存 boot 生成混合启动候选。
- `scripts/verify-rootfs.sh`：要求 os-release 22.04、jammy 源、systemd 249、
  GNOME Shell 42、GDM/ibus/sshd、静态 busybox、e2fsck/resize2fs 与中文 locale。
- `scripts/build-hybrid-ramdisk.py`：保留完整 OEM ramdisk 和
  `/system/bin/init`，只把 `/init` 换成分流器，并注入静态 busybox、
  e2fsck、resize2fs 与动态库；OEM `/init` 保留为 `/init.android`。
- `config/hybrid-init.sh`：只有在 `blkid` 明确读到
  `LABEL="evergo-ubuntu"` 时才挂载、fsck、resize 和 `switch_root`；任何失败
  回 `/system/bin/init` 到 Android。Android 原 userdata 不会被扩容量。
- `scripts/mkbootimg_v2.py` + `scripts/apply-avb-unsigned.py`：用 OEM kernel、
  DTB、cmdline 与地址重打包；仅生成解锁设备可测试的 AVB algorithm NONE
  候选，不能冒充签名镜像。
- `.github/workflows/build-ubuntu2204.yml`：原生 `ubuntu-24.04-arm` 双面板
  构建，上传 rootfs、userdata、initramfs、manifest 与可选混合 boot。

## 归档与删除

- 本地历史：`legacy/ubuntu2604/`。
- GitHub main 删除活动入口：`build-ubuntu2604.yml`、`build-ubuntu2604.sh`、
  `test-2604.py` 及相关旧脚本名。公开仓库名仍是
  `z7923/Redmi-Note-11-5G-evergo-Ubuntu-22.04`，仅为兼容既有地址，不代表当前目标。
- `CURRENT_STATUS_FOR_MUSE.md` 是 Muse 唯一状态入口。任何仍要求继续
  26.04 的旧消息都作废。

## 恢复与未完成

- 手机当前已恢复官方 HyperOS Android；恢复工具是
  `recovery/restore-stock.ps1`，官方 boot/userdata 文件已校验。
- 禁止改动 `super/vendor`、modem、NVRAM、persist、TEE、LK、preloader。
- **已完成**：Actions run `52339966993` 双面板构建成功，实包确认
  `systemd 249.11-0ubuntu3.23` 与 `GNOME Shell 42.9-0ubuntu2.5`；本机混合
  boot 候选已生成并通过 OEM 文件、动态库、boot 与 AVB 离线校验。
- **尚未完成**：混合 boot 未刷写、未真机启动；显示/触摸/GPU/Wi-Fi/音频、
  Halium/libhybris、电话、短信、移动数据、5G、相机未验证。真机验收仍为 0%。
