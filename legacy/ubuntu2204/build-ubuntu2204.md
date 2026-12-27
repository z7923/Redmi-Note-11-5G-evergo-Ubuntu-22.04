# 构建 Ubuntu 22.04 desktop（evergo, 8 GiB）

## 前提
Ubuntu 24.04 x86_64 构建机或 GitHub Actions ubuntu-24.04 runner，
原生 ext4 工作目录（Windows 挂载目录不行），root 或 sudo，
磁盘预留 40 GB（内核树 + desktop rootfs 12 GiB + 镜像）。

依赖：
sudo apt-get install -y build-essential gcc-aarch64-linux-gnu \
  binutils-aarch64-linux-gnu ccache bc bison flex libssl-dev libelf-dev \
  libncurses-dev cpio gzip xz-utils zstd p7zip-full python3 \
  device-tree-compiler patch debootstrap e2fsprogs qemu-user-static \
  android-sdk-libsparse-utils

## 一条命令
PANEL 必须显式二选一（面板未确认前，选哪个都只是验证构建，
产物名会标注，禁止拿去刷未确认面板的真机）：

PANEL=k16a_36_02_0a_vdo,lcm bash scripts/build-ubuntu2204.sh
# 或 CSOT：
PANEL=k16a_42_02_0b_vdo,lcm bash scripts/build-ubuntu2204.sh

脚本做的事：克隆 evergo-distro-builder 并 checkout 固定 commit
0017a21e → git apply 补丁 0001 → 以 DISTRO=ubuntu EDITION=desktop
RAM_GIB=8 UBUNTU_VERSION=22.04 调用 build.sh → 校验产物与
SHA256SUMS → 把日志留在 logs/，只回显错误统计。

只想迭代桌面、跳过内核编译：先有 boot.img 后
BOOT_IMG=out/boot.img PANEL=... bash scripts/build-ubuntu2204.sh
（PANEL 仍必填，用于产物命名与防错）。

## 预期产物
out/evergo-ubuntu22.04-desktop-8gib-<tianma|csot>-boot.img
out/evergo-ubuntu22.04-desktop-8gib-<tianma|csot>-userdata.simg
out/evergo-ubuntu22.04-desktop-8gib-<tianma|csot>-userdata.img.gz
out/SHA256SUMS
desktop userdata 稀疏镜像超过 2 GiB，GitHub Release 放不下，
只进 Actions artifacts（沿用上游结论）。

## 22.04 与 26.04 的差异处理
- 源：jammy / jammy-updates / jammy-security，ports.ubuntu.com
  （镜像为清华 ubuntu-ports）；base 包走 cdimage 官方 SHA256SUMS 校验。
- 包：ubuntu-desktop 1.481、GNOME 42、snapd 2.55.3；phosh 相关包
  本轮不用（desktop 路线），xfce/phosh 在 jammy 的包名未逐一核。
- Snap：预装 snapd 并 enable；firefox pin 掉，首启后 snap 装；
  thunderbird jammy 是 .deb，保留。
- GDM：42 版，Wayland 默认 [待真机验证]，Xorg 回退见 DECISIONS D5。
- 字体/输入法：noto-cjk + ibus-libpinyin，包名两版一致。

## 本轮构建状态
未实际构建（本环境无 qemu-aarch64-static 与交叉编译器）。
已验证：官方 base 包下载与 SHA256、补丁静态检查、jammy 包存在性。
真实构建后把产物大小与 SHA256 回填到构建记录与 artifacts/。