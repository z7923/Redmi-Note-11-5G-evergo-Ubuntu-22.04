# 第 2 轮日志摘要（2026-12-27，离线环境实跑）

环境：x86_64 Linux，4 核，磁盘充足；无 qemu-aarch64-static（apt 无候选）、
无 aarch64 交叉编译器、无 dtc、无 shellcheck。完整 rootfs 因此未实际构建。

实跑命令与结果：
- git clone evergo-distro-builder → HEAD 0017a21e（与 pin 一致）
- git clone --filter=blob:none --sparse linux_evergo → cf68f2ab；
  grep 面板 compatible：DTS + panel-k16a-vdo.c 双标识核实；
  发现 DTS 注释（CSOT）与 compatible（Tianma）不一致
- grep config/evergo.config：12140 行，3420 个 =y；
  ANDROID_BINDER_IPC not set；USB_CONFIGFS_NCM/RNDIS/ECM=y；
  EXT4/SQUASHFS/F2FS/EROFS=y；DRM_MEDIATEK=y；SND_SOC_MT6833_MT6359=y
- bash -n scripts/*.sh + python3 -m py_compile scripts/*.py → 通过
- bash scripts/run-selftests.sh → 10/10 通过（合成数据）

新脚本 SHA256（交付时版本）：
- check-backup.py ab66127dbd9eb89028025aa8f4a3cbc4a9c7f4c806e2e50e40628daa9b4e6fce
- check-firmware.py 08ce5f9abe430f75c1afdb2d73a75fcb496ec883f081fb638979aa225ddbc47b
- filter-log.py 8c414ca552d1d2fd00e6aaa314d63ec6dbdb1784bec5142c1bd3c2d05ff75247
- parse-partitions.py c39f04229bd09c6d3b32518f38e4a2728e8c3548f893f02b7d347e18c764089b
- run-selftests.sh d90eb94f9455a345515ea056602fbcb5ecf0509625b818314d7c494a369dee0b
- verify-artifacts.sh 66835bc04b0c80348879543d2ac4bf7589e8c7bbb71b68f3c90acfdb7cb44fcb

失败/未做：rootfs 实际构建、DTB 编译、shellcheck（均因工具缺失，CI 补跑）。
真机验证：无（无设备），全部待真机验证。
