# MUSE_INBOX — 用户任务入口

规则：本文件只由用户写入新任务，Muse 不删除、不改写、不重排已有内容。
每条任务用唯一编号（TASK-0001 起递增），可填优先级（高/中/低）。
Muse 每轮开始先读这里未处理的任务，回复追加到 MUSE_OUTBOX.md，状态同步 TASKS.md。
也可以在空间「沟通区」页用表单追加任务（自动编号，等同写在这里）。

## TASK-0001（优先级：高）

完成所有无需手机的部分：建立项目结构与沟通区，固定上游版本，审核
evergo-distro-builder / 主线内核 / Halium 11 / libhybris，适配 Ubuntu 22.04
Jammy 完整桌面构建（PANEL 显式、RAM_GIB=8、EDITION=desktop），双面板可复现
配置，内核配置审计，HyperOS 1 兼容层离线骨架，只读采集/备份预检/日志脚本
与合成自测，GitHub Actions 流程，离线交付文档。禁止刷机、禁止猜测面板/
分区表/HyperOS 版本，未真机验证一律标记。详细要求见本轮用户指令全文。

## TASK-0004（优先级：中）

优先级：高。先完成这个项目中所有无需连接手机就能完成的部分。不要因为缺少 HyperOS 1 具体版本、真实分区表、vendor HAL 清单或真机测试结果而停下来；先依靠公开源码、官方软件源、合成数据和可用的 Linux 构建环境，尽可能完成代码、构建、测试和交付文件，不要只给计划。

本轮需要实际完成：

1. 建立并维护 README.md、STATUS.md、DECISIONS.md，固定所有上游仓库与 commit。

2. 审核 evergo-distro-builder、evergo 主线内核、Halium 11 实验项目、libhybris 和 Xiaomi/Motorola 通用参考实现，确认许可证、实际支持范围、构建条件、硬件依赖及 README 中缺少代码或真机证据的声明。

3. 把 evergo-distro-builder 完整适配到 Ubuntu 22.04 Jammy：使用官方 Ubuntu Base 22.04 arm64 并校验 SHA256；使用 jammy 与 ubuntu-ports；安装完整 ubuntu-desktop/GNOME；处理 Snap、GDM、Wayland、中文字体和输入法；支持 RAM_GIB=8、EDITION=desktop；让用户态构建与内核构建解耦；修复硬编码版本、代号、路径和默认面板；产出可应用的 patch 或提交。

4. 在可用 Linux 环境中尽可能实际构建 Ubuntu 22.04 完整桌面根文件系统、稀疏 userdata 镜像、软件包清单、关键版本、SHA256 和构建清单，并做一次干净复现。若环境确实缺少 Linux、qemu-user、磁盘或权限，则交付可在 Ubuntu 24.04 构建机或 GitHub Actions 直接执行的完整工作流与脚本，明确标记“未在本机实际构建”，不得假称成功。

5. 分别为 Tianma 和 CSOT 准备可复现配置，不猜测用户使用哪一种，两个版本使用独立名称；能编译时分别生成 boot 产物和 DTB，不能编译时也必须有完整脚本、配置和预期产物说明。已确认的面板标识是 Tianma: k16a_36_02_0a_vdo,lcm；CSOT: k16a_42_02_0b_vdo,lcm，使用前仍需从源码再次核实。

6. 利用公开 evergo 内核源码完成无需真机和厂商目录的工作：检查 Linux、Halium、Binder/binderfs、ext4、squashfs、USB gadget、DRM、音频和电源配置；建立主线桌面实验配置与 Halium 目标配置的差异清单；准备可重复内核构建脚本、配置片段和补丁；不要编造原厂内核缺失的 Makefile、defconfig、设备树、模块或接口。

7. 为 HyperOS 1 原厂兼容层建立离线工程骨架：Ubuntu 22.04 用户态叠加层、Halium/libhybris 服务布局、vendor 挂载与精简 Android 环境设计、待真实固件填充的 manifest 和参数、oFono/RIL/IMS/相机/传感器/音频接口边界，并明确哪些内容必须等真实固件或设备属性确定。

8. 编写并检查不需要手机连接的脚本：只读设备信息采集、分区表解析、备份前检查、HyperOS 固件一致性检查、备份完整性与 SHA256 校验、恢复预检、构建产物验证、日志过滤与报告。使用 shellcheck、静态检查和合成数据测试；当前禁止包含猜测的设备路径、分区名、偏移或破坏性命令。

9. 设计 GitHub Actions 或独立 Ubuntu 构建流程，包括缓存、磁盘清理、构建矩阵、产物保存、SHA256 清单、失败日志摘要，以及所有无需手机即可运行的自动检查；未经授权不要推送到公开仓库。

10. 生成离线交付文档，明确已经可构建什么、哪些产物实际生成并验证、哪些只完成源码准备、接入手机后首先验证什么、缺少哪些真实数据、需要采集的最小信息，以及真机联调的停止条件和回退条件。

11. 对能够运行的项目做真实测试：Ubuntu rootfs/chroot、systemd/GDM/GNOME 依赖、镜像文件系统和 fsck、稀疏镜像展开、SHA256 复验、内核配置和 DTB 编译、脚本静态检查与模拟运行。不得把静态检查写成真机验证。

约束：本轮不得执行 fastboot flash、erase、format、lock 或覆盖任何手机分区；不得读写或公开 modemst、nvram、persist、proinfo 等含 IMEI、射频校准、MAC 或密钥的分区；不得伪造下载、构建、测试、命令输出或提交记录；未在真机验证的结果必须标记“待真机验证”。

完成标准：所有不依赖手机的功能都形成实际文件或构建产物；暂时无法完成的内容要有具体技术原因、所需输入和下一步命令；明确区分“已实际构建、已自动测试、静态检查通过、合成数据测试通过、仅设计、待真机验证、明确失败”；更新 MUSE_OUTBOX.md、TASKS.md 和 STATUS.md，汇报交付文件、执行命令、校验值和剩余阻塞。完成后等待审查，不要自行开始刷机。
