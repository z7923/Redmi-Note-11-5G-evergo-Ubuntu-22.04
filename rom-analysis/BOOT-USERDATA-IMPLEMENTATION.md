# evergo Ubuntu 26.04 boot/userdata 实现记录

日期：2026-12-27

## 当前状态

本地 Git 提交已建立：

- commit：`478138b Add Ubuntu userdata and initramfs build chain`
- 分支：`main`
- 仓库：`https://github.com/z7923/Redmi-Note-11-5G-evergo-Ubuntu-22.04`
- 推送状态：**尚未推送**。HTTPS push 被连接重置，SSH 无可用公钥；`gh auth status` 显示本地 keyring token 已失效（401）

本轮没有刷机、写入分区、root、remount 或修改手机。

## 已完成实现

### boot v2 打包器

新增 `scripts/mkbootimg_v2.py`。

官方 boot 反向验证结果：

- kernel：15733062 字节
- ramdisk：21636384 字节
- DTB：169925 字节
- header_size：1660
- page_size：2048
- 官方 kernel 地址：`0x40080000`
- 官方 ramdisk 地址：`0x51100000`
- tags/DTB 地址：`0x47c80000`
- os_version：`0x18000182`
- 反向打包大小：37543936 字节
- 与官方 boot 原始镜像区域：**逐字节一致**
- SHA-256：`f2558eaa1af02956d77f845e980e3c901afd742b201d468a716e7947ce9db291`

该验证同时确认 Android boot v2 ID 必须按 AOSP 顺序加入 kernel/ramdisk/second/recovery_dtbo/dtb 的字节和各段长度，包括空的 second/recovery_dtbo 长度字段。

### userdata 生成

`scripts/build-ubuntu2604.sh` 已增加：

- `ROOTFS_IMG_MB=8192`
- ext4 label：`evergo-ubuntu`
- 以 rootfs 目录直接执行 `mke2fs -d`
- 只启用 OEM 4.14 内核支持的保守 ext4 特性
- 明确关闭 64bit、metadata_csum、orphan_file 等新特性
- `e2fsck` 检查
- `img2simg` 生成 Android sparse `userdata-ubuntu2604-desktop-8gib-<panel>.simg`

当前 Ubuntu 26.04 GNOME rootfs 解包统计：

- tar members：107437
- regular files：72393
- directories：10339
- links：24705
- regular file bytes：3626920001（3.378 GiB）

因此 8 GiB 初始 ext4 有足够余量，首次启动再根据真实 userdata 分区大小扩容。

### initramfs

新增：

- `scripts/build-initramfs.sh`
- `scripts/collect-libs.py`
- `config/initramfs-init.sh`
- `config/gadget-setup.sh`

initramfs 行为：

1. 挂载 proc/sys/devtmpfs
2. 尝试创建 USB RNDIS 恢复网络
3. 打开 watchdog 并后台喂狗
4. 优先查找 by-name userdata，找不到时用 BusyBox blkid 扫描 `LABEL="evergo-ubuntu"`
5. ext4 以 `rw,noatime` 挂载
6. 首次启动执行 `e2fsck -fp` 和 `resize2fs`
7. 创建 `.evergo-grown` 标记
8. 关闭并移交 watchdog
9. 移交 dev/proc/sys 并 `switch_root` 到 Ubuntu systemd

失败时停留在 initramfs shell，日志写入 `/tmp/init.log` 和 `/tmp/grow.log`。

## 测试

本机 Windows 环境已通过：

- `test-2604.py`：7/7
- `test-device.py`：7/7
- `test-presence.py`：8/8
- `test-progress-notify.py`：11/11
- `test-progress.py`：24/24
- `test-report-progress.py`：22/22
- Python `py_compile`
- `MANIFEST.sha256`：86 项，全部 hash 验证通过
- `git diff --check`

尚未在 CI 执行：

- ShellCheck
- `bash -n`
- 真实 ARM64 Ubuntu 26.04 build
- mke2fs、img2simg、initramfs CPIO 和 userdata 大文件构建

## 关键启动限制

### AVB

官方 boot 内嵌 vbmeta：

- magic：`AVB0`
- algorithm_type：1（RSA4096）
- signature_size：256
- flags：0
- verification disabled：false

主 vbmeta algorithm 同样为 1，verification 未关闭。上游 distro-builder 的 unsigned AVB 脚本不能直接用于本机真实 HyperOS 包。

当前项目只会在明确提供 `KERNEL_IMG/DTB_IMG` 时生成文件名带 `-unsigned` 的候选 boot，不把它标记为已签名或可刷写。

### 原厂 4.14 内核能力

从 OEM 内核提取的 config 已保存到 `vendor-kernel.config`。

支持：

- ext4、F2FS、overlayfs
- initramfs gzip
- loop、device-mapper、dm-verity
- cgroups、memcg、cpusets
- UTS/PID/NET namespace
- Binder/Android BinderFS
- SELinux
- USB configfs/RNDIS
- watchdog
- MediaTek DRM、Tianma/CSOT 两个 K16A 面板驱动
- Novatek NT36672C 触摸
- MediaTek GPU 驱动编译项

关闭：

- USER_NS
- MOUNT_NS
- CGROUP_PIDS
- CGROUP_DEVICE
- POSIX_MQUEUE
- FHANDLE
- FANOTIFY

影响：

- Snap/Flatpak 所需 user namespace 沙箱不可用或严重受限
- systemd 的部分挂载/沙箱强化能力可能失败或降级
- 必须通过真机启动日志验证 Ubuntu 26.04 systemd/GNOME，不能提前宣称完全正常

## 推送恢复条件

当前 `gh` 本地 keyring 令牌失效。需要重新登录 GitHub：

```powershell
gh auth login -h github.com -p https -w
```

登录完成后即可继续：

1. `git push origin main`
2. 触发 `ci-offline`
3. 触发 `build-ubuntu2604`
4. 下载两个面板的 `userdata.simg` 和 `initramfs.cpio.gz`
5. 在 ARM64 构建日志中实测 mke2fs 兼容特性和全部 ShellCheck/bash 检查
