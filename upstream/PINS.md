# Upstream pins（2026-12-27 核对）

- evergo-distro-builder: 0017a21e5951afabd482cdc1af6d1ef393f6adb5
  main, GPL-3.0。构建脚本 pin 此 commit 后打补丁 0001。
  其 build.sh 内 pin 内核 9b8da3d23e5b5a2f718b48b58085b71e3a54d325。
- Evergo-Mainline/linux_evergo: master cf68f2ab65f7（另有 camera-*
  实验分支，未评估）。注意 builder 文档写的 pin 与 build.sh 不一致。
- KevinLmK0702/linux-evergo: master 7c0388f54e91，
  即 builder 文档所述 LK mblock 修复提交；仓库约 6.4 GB，未克隆深核。
- rnkr344 Halium 11 仓库: 0c3b2cc9cfbd，占位仓库，不可用（见风险文档）。
- libhybris: master 7079712a42ea。Halium 文档: docs.halium.org。
- Ubuntu base: ubuntu-base-22.04.5-base-arm64.tar.gz，
  SHA256 075d4abd...e979f（官方 SHA256SUMS 已核）。
- jammy 源: ports.ubuntu.com/ubuntu-ports jammy
  （构建时经清华 ubuntu-ports 镜像，包签名仍由 apt 校验）。

上游页可一键刷新 HEAD，对比 pin 是否落后；落后不等于要跟，
跟进前先看提交内容与真机验证证据。