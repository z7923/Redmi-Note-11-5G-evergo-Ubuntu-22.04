# DECISIONS

## D0 当前决策：撤回 Ubuntu 26.04，回到 Ubuntu 22.04（2026-12-28）
已实际生成的 26.04 userdata 内是 systemd 259.9；OEM 内核是
4.14.186-perf-g75f5627fcaea。systemd v259.9 README 给出的最低内核为
Linux 5.4，因此该组合不是“以后调一调”，而是官方明确不支持。Ubuntu
22.04 使用 systemd 249，官方最低内核 3.13，是现有 OEM 内核最稳妥的
用户态目标。26.04 文件移入 `legacy/ubuntu2604`；活动默认、CI、测试、
进度页及 Muse 状态全部切回 22.04。24.04 仅作构建机，不是设备目标。
本节优先于下方所有历史 26.04 决策。

## D0.1 阶段门禁：桌面未启动前冻结内核与基带（2026-12-28）
当前只完成 Ubuntu 22.04 完整桌面的启动闭环，包括真实构建产物、混合
boot、校验、恢复链和受控真机启动。在该门禁通过前，不读取、不分析、
不继续移植内核细节、vendor HAL、基带/RIL/CCCI、NVRAM、调制解调器或相机。
现有内核/基带历史分析仅作已归档资料，不进入本轮任务队列。先把能刷、
能启动、能回退的桌面链路修完整，再进入手机原功能阶段。

## D1 用户态与内核解耦
Ubuntu 22.04 rootfs 独立构建（官方 base + jammy 源 + ubuntu-desktop），
内核/boot.img 单独 pin。调 GNOME/软件包不重编内核；换内核不动 rootfs。
上游已有 BOOT_IMG 复用与 KERNEL_ONLY 机制，沿用并补命名。

## D2 22.04 映射必须显式且失败即停
UBUNTU_VERSION 只接受 22.04 / 26.04，映射 jammy / resolute，
未知版本 exit。理由：上游写死 resolute 的混源 bug 是静默的，
最危险。未采用：自动推导 codename（26.04 的 resolute 无法从版本号
可靠推导，写死映射表更可审查）。

## D3 PANEL 无默认值
上游默认 Tianma。evergo 两种面板选错表现为显示/触摸几何异常，
且本机面板未知。补丁去掉默认值，两种合法值之外全部拒绝，
产物名带 tianma/csot。未采用：双面板各出一份（阶段 1 先验证构建，
双份留给 CI matrix，脚本层仍强制显式）。

## D4 desktop 保留 recommends，snap 转换包 pin
完整 ubuntu-desktop 体验靠 recommends；firefox 在 jammy/resolute
都是 snap 转换包，chroot 里 snapd 不能装 snap，必须 pin 掉，
首启后用户可 snap install firefox。thunderbird 在 jammy 是真 .deb，
不 pin（上游无条件 pin 会在 jammy 静默丢掉邮件客户端）。
snapd 本体预装并 enable，且不再被后处理 mask。

## D5 GDM/Wayland 按 jammy 默认走，真机再调
jammy 的 gdm3 42 默认 Wayland 会话，Panfrost + mutter 42 的可用性
[待真机验证]；若 Wayland 不稳，回退 Xorg 会话是配置项不是重构。
desktop 版不预建账号，首启 gnome-initial-setup 建号（沿用上游）。

## D6 中文环境
zh_CN.UTF-8 locale + language-pack-zh-hans + language-pack-gnome-zh-hans
+ ibus-libpinyin + fonts-noto-cjk/emoji。jammy 包名与 resolute 一致
[已验证包存在]，无需版本分支。

## D7 基带/相机不走纯主线幻想
主线无 CCCI/dpmaif、无 seninf/camsys，短期补齐是月级驱动工程。
手机功能走路线 B：原厂 vendor HAL + libhybris/oFono/IMS，
基带固件留在 modem 上，CPU 侧做通信驱动与 RIL 适配。
未采用：把 modem 分区当普通驱动加载（概念错误）。

## D8 不向外部仓库推送
补丁与脚本只存本空间；上游 PR 需用户明确授权。
## 决策：目标系统变更为 Ubuntu 26.04 LTS（2026-12-27）

原因：Ubuntu 26.04 是当前 LTS，使用 GNOME 50，标准安全维护到
2031 年，更符合 8 GB 手机运行完整桌面；现有
evergo-distro-builder 也以该版本为主要目标（其 resolute 硬编码
正是早期审计发现的混源根源，现与目标一致）。设备硬件目标、
Halium/libhybris 路线、原厂 HAL 与基带策略保持不变；换版本不
宣称基带或相机已解决。22.04 Jammy 降为历史/兼容实验，旧产物
已弃用。官方 Base 与包版本核实见 docs/ubuntu2604-migration.md。
