# Ubuntu 22.04 撤回重建验证记录

日期：2026-12-28（UTC）

## 结论

项目活动目标已从 Ubuntu 26.04 撤回至 **Ubuntu 22.04 LTS jammy / GNOME 42 /
OEM 4.14.186 内核**。GitHub Actions 双面板真实构建成功；实包版本与用户态
最低内核要求匹配。22.04 混合 boot 候选已在本机生成并完成离线闭环校验，
**尚未刷入手机，真机验收 0%**。

## 目标切换依据

- 26.04 实验 userdata 内为 systemd 259.9；其官方 README 最低内核为 Linux 5.4。
- 真机 OEM 内核为 4.14.186-perf-g75f5627fcaea，因此 26.04 组合明确不受支持。
- 22.04 实包为 systemd 249.11；systemd 249 官方最低内核为 3.13。
- 活动 26 脚本、测试、workflow 已删除，本地归档于 `legacy/ubuntu2604/`。

## GitHub Actions 实际结果

- 离线 CI：run `52339464081`，head `a9869f7363290b5838cf41673a6d763ca58be849`，
  conclusion `success`。
- 22.04 双面板构建：run `52339966993`，同 head，Tianma 与 CSOT 均 `success`。
- 两个 job 的 rootfs 校验均输出：
  - `systemd 249 present (249.11-0ubuntu3.23)`
  - `GNOME Shell 42 present (42.9-0ubuntu2.5)`
  - os-release 22.04、jammy 源、无 resolute、GDM/ibus/sshd、静态 busybox、
    e2fsck/resize2fs、中文 locale 与 qemu 清理均通过。

完整产物 SHA256 与大小见 `artifacts/README.md`。

## 本机混合 boot 闭环

目录：`artifacts/ubuntu2204-hybrid-local-52339966993/`。

- 输入：官方恢复 `boot.img`（SHA256 `cfa33691…9b64`）、官方 
  `ports.ubuntu.com` jammy ARM64 busybox-static/e2fsprogs/依赖库。
- OEM ramdisk：991 个 CPIO 条目；混合 ramdisk：1043 个条目。
- 校验结果：
  - 990 个非 init OEM 条目全部逐字节保留；
  - `/system/bin/init` 未变，OEM `/init` 保留为 `/init.android`；
  - 新 `/init` 与 `config/hybrid-init.sh` 完全一致；
  - 重复路径 0；
  - 静态 busybox 无解释器，e2fsck/resize2fs 的解释器与全部 NEEDED 库在 ramdisk 内；
  - boot v2 的 kernel/DTB 与官方一致，ramdisk 与混合产物一致；
  - 128 MiB 分区末尾 AVBf 为 algorithm NONE，摘要复算一致。
- 混合 ramdisk SHA256：`e89572eb…a55f`。
- 未签名 boot 候选 SHA256：`606db1d9…2c19`。
- 该候选只适用于已解锁设备；不是正式签名镜像，未刷写。

## 离线测试

- `test-2204.py`：8/8
- `test-hybrid-tools.py`：4/4
- `test-device.py`：7/7
- `test-presence.py`：8/8
- `test-progress.py`：24/24
- `test-progress-notify.py`：11/11
- `test-report-progress.py`：22/22
- Windows Codex 审查入口：12/12
- CI 中 ShellCheck、Python 编译、run-selftests、run-codex-review.sh 全部通过。

## 尚未完成

- 混合 boot 未刷写，22.04 systemd/GNOME 未在真机启动。
- 显示、触摸、GPU、Wi-Fi、蓝牙、音频、传感器、充电未验证。
- Halium/libhybris、vendor HAL、RIL/CCCI/NVRAM、电话、短信、移动数据、
  VoLTE/5G、相机未接入。
- 手机已恢复官方 HyperOS Android；恢复链保持 `BootOnly` 与
  `BootAndUserdata`。
