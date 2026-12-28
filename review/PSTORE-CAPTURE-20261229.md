# pstore 提取与结论（2026-12-29）

## 结论

- Magisk 31.1 已正常运行，但该版本移除了首次请求时的交互授权弹窗。
- 已在 Magisk“超级用户 → 授予超级用户权限”中显式勾选 `Shell`。
- 实测 `/debug_ramdisk/su -c id` 返回 `uid=0(root)`。
- 随后成功从设备的 `/sys/fs/pstore` 提取到两个文件。

## 原始文件

原始文件仅保存在本机 private 目录，不进入 GitHub：

- `private/pstore-20261229/console-ramoops`，262,132 字节
  - SHA256: `207694DCF80C7C72F223FB712150706EB6AC5FB30001E5F6B9C3F6061859D00C`
- `private/pstore-20261229/pmsg-ramoops-0`，340 字节
  - SHA256: `CF52813A5D3896CE3286BB961891BAABC3704F5C1C66A54F75AF23A6E76E3622`

## 内容判断

`console-ramoops` 当前保存的是 Android/HyperOS 正常关机前的末尾内核日志，而非 Ubuntu 启动失败日志。关键证据：

- 日志包含 Android 的 Wi-Fi、Magisk、SurfaceFlinger、vold、apexd 等进程。
- 末尾为 Android init 的正常关机、卸载 `/data` 和重启流程。
- 未出现 `evergo-init.log`、systemd 或 Ubuntu rootfs 标记。
- 这是 Magisk“修复运行环境”后自动重启时新产生的 RAMOOPS，覆盖了更早的 Ubuntu 失败记录。

## 后续规则

1. 每次 Ubuntu 试启动失败并回到 Android 后，立即读取并本地保存 pstore。
2. 在读取并落盘前，不执行任何会重启 Android 或再次触发 Magisk 修复的操作。
3. 原始 pstore 仅存本机 private；审查包只保留 SHA256 和脱敏结论。

## 自动化提取

- 已新增 `scripts/capture-pstore.py`。
- 本机 smoke test 实测输出 `root=uid=0(root)`，两个文件大小与 SHA256 和上表完全一致。
