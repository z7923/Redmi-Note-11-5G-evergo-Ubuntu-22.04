# Ubuntu 22.04 真机启动失败复盘

## 1. BootOnly 混合 init 未回退 Android

- 第一次候选先等待 RNDIS 最多 20 秒，再扫描 40 秒，超过 Android 可接管窗口。
- 后续候选缩短为 3 秒，但又早于已证实可启动 diag 的约 20 秒时序。
- 扫描 `/dev/block/sd?*` 会包含整盘 `sdc` 和 70 个分区，范围错误。
- 已对齐 proven diag：系统 toybox 挂载，无 Ubuntu 标签时总等待约 20 秒再
  `exec /system/bin/init`。
- 第四次 BootOnly 已成功回退 Android，ADB 恢复。

## 2. 完整 Ubuntu userdata 启动循环

- sparse userdata 13/13 块全部刷写成功。
- 重启后 Redmi 循环，45 秒内没有 ADB/fastboot/RNDIS。
- 根因是 OEM 内核配置 `# CONFIG_DEVTMPFS is not set`。
- Android 原厂 `/init` 会启动 ueventd 创建节点；custom init 绕过了 ueventd，
  导致 `/dev/block/sdc58` 不存在。
- 因此 Ubuntu 标签无法被读取，init 回退 Android；但 userdata 已被 Ubuntu
  镜像替换，Android 无法启动，形成循环。

## 3. 修复

- 建立 tmpfs `/dev`、`/dev/pts`、`/dev/shm`、`/dev/block`。
- 创建 `/dev/console`、`/dev/null`、`/dev/kmsg`、随机数、ptmx 等基础节点。
- 从 `/sys/class/block/sd*/dev`、`mmcblk*/dev`、`vd*/dev` 动态读取 major:minor，
  执行 `mknod /dev/block/<name> b major minor`。
- 仅在 `blkid` 确认 `LABEL=evergo-ubuntu` 后挂载、e2fsck、resize、switch_root。
- 未确认标签时按约 20 秒时序回 Android。
- 新候选 boot SHA256：`8a99fd9db26e3229a903a4c050e2db3d6e365322aff65d6c0195cb341550cede`。

## 4. 已确认仍然存在的内核限制

- `CONFIG_DEVTMPFS` 未启用（已用 tmpfs + 动态 mknod 规避）。
- `CONFIG_FHANDLE`、`CONFIG_AUTOFS4_FS`、`CONFIG_CGROUP_DEVICE`、
  `CONFIG_CGROUP_PIDS` 未启用；可能影响 systemd udev/沙箱和部分服务，需在
  下一次真实启动后用 journal/console 证据判断，不能预先声称桌面正常。

## 5. 恢复状态

- Ubuntu 循环后已通过 `restore-stock.ps1 -Mode BootAndUserdata -Execute`
  刷回官方 boot 与官方 userdata。
- 基带、NVRAM、persist、TEE、preloader 未触碰。
- 恢复后手机暂时未重新枚举 ADB/fastboot，需要重新插 USB 或按键进入
  fastboot；钉钉已发送重连和错误通知。

## 6. 2026-12-29 pstore 与 Root 更新

- 手机已正常回到 HyperOS，ADB 已重新授权，槽位仍为 `_a`。
- Magisk 31.1 修改了授权方式：不再弹出首次交互请求；已在“超级用户 → 授予超级用户权限”显式勾选 `Shell`。
- `/debug_ramdisk/su -c id` 已返回 `uid=0(root)`。
- 已成功提取 `console-ramoops`（262,132 字节）和 `pmsg-ramoops-0`（340 字节），原始文件仅保存在本机 private 目录。
- 当前 pstore 内容为后续正常 Android 关机/重启日志，不含上一次 Ubuntu 启动失败记录，已被新 RAMOOPS 覆盖。
- 已新增并实测 `scripts/capture-pstore.py`，以后 Ubuntu 试启动失败回到 Android 后可在重启前自动保存 pstore。

## 7. 新内核编译进展

- 已在腾讯云 4C4G 服务器基于 `evergo-r-oss` 4.14.186 源码与原机 `.config` 增量编译 `Image`。
- 新配置启用：`DEVTMPFS`、`FHANDLE`、`AUTOFS4_FS`、`USER_NS`、`CGROUP_DEVICE`、`CGROUP_PIDS`；保持 `4.14.186-perf-g75f5627fcaea` vermagic。
- GCC 13 编译发现并修复多项原厂代码问题，包括越界 `memcpy`、字段编码误当位掩码、缺失打印参数、非法 `inline` 声明和变长数组初始化。
- 新内核尚未编译完成，不能声称可启动；下一步是先 BootOnly 验证，再试 Ubuntu userdata。
