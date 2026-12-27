# Round 1 log summary

环境：Ubuntu 24.04.5 x86_64，root，磁盘可用约 148 GB；
无 qemu-aarch64-static（apt-cache 候选为空）、无 aarch64 交叉编译器、
有 git/curl/python3/debootstrap/mke2fs。

关键命令与结果：
- git ls-remote 四个参考仓：builder 0017a21e / linux-evergo 7c0388f5 /
  halium11 0c3b2cc9 / libhybris 7079712a，全部可达。
- rnkr344 的 device/kernel/vendor 三仓 ls-remote 均要求认证（404），
  判定不存在。错误数：3（预期内的证伪）。
- curl 官方 SHA256SUMS：22.04.5 arm64 条目存在；
  下载 27,671,306 字节，sha256sum 与官方一致。
- jammy Packages 索引核包：ubuntu-desktop/gdm3/gnome-shell/snapd/
  ibus-libpinyin/language-pack-zh-hans 全部存在。
- 补丁生成后：bash -n 三脚本通过；git apply --check 对 pristine
  克隆通过；参数校验四例（无 PANEL、错 PANEL、UBUNTU_VERSION=24.04、
  RAM_GIB=12）全部 exit 2 并给出明确提示。

未执行：完整 rootfs 构建（缺 qemu 与交叉编译器）、内核编译、
任何刷机/分区写入、真机采集（无设备连接）。
完整日志不入聊天；本摘要即证据索引。