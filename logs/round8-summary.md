# 第 8 轮摘要（TASK-0008，2026-12-27）

- 目标变更：Ubuntu 22.04 Jammy -> 26.04 LTS resolute / GNOME 50；
  展示名 Redmi-Note-11-5G-evergo-Ubuntu-22.04，slug 保留；DECISIONS 记录原因。
- 官方核实：Base 26.04.1 arm64 真实下载 35,092,106 bytes，
  SHA256 5a190679...219fd 与官方一致；resolute 包 gnome-shell
  50.1、gdm3 50.0、ubuntu-desktop 1.570 等实测。
- 构建脚本/CI/产物命名/manifest/命令规划器全部 26.04；旧 22.04
  脚本补丁产物标 legacy 已废弃，不入发布/可刷写列表。
- 测试：test-2604 6/6 + 进度 24/24 + 设备 7/7；脚本无面板 rc=2。
  SHA256 build-ubuntu2604.sh ff0ac76f6b9a9391d2fca5d98b4fb6116fa2079b8873e69b6fb34b4bea520f3f；
  test-2604.py 22902d725ff9337c1f78a1742595b6adcd026097e0f4a07f3001cee5cceebe95。
- 完整 26.04 rootfs 未在本环境实际生成（无 qemu/交叉编译器），
  已给 Linux runner 命令；真机项待真机验证。
