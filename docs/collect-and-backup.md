# 只读采集与备份设计（阶段 0）

原则：只读、不猜、不碰校准分区。采集脚本 scripts/collect-device-info.sh
只跑 getprop / uname / ls / cat 只读命令，输出自动打码序列号，
不含 IMEI/MAC/账号。拿到真实分区表之前，不写任何 dd/flash/erase 命令。

## 要采集什么
- 身份与版本：ro.product.device（应为 evergo）、ro.build.fingerprint、
  ro.build.version.release / sdk、ro.build.version.security_patch、
  HyperOS 版本属性（ro.mi.os.version.* 一类，以实机输出为准）
- 内核：uname -a、/proc/version、/proc/cmdline（注意打码）
- 槽位：ro.boot.slot_suffix、getprop ro.boot.verifiedbootstate
- 面板：/proc/cmdline 中的 lcm 相关参数、dmesg 中 panel/lcm 行
  （需要权限时只记录拿不到，不提权硬闯）
- 分区表：ls -l /dev/block/by-name/（只列名字与指向，不读内容）、
  /proc/partitions
- vendor：ls /vendor/etc/init/ 与 HAL 清单文件名、
  getprop 中 vendor 相关属性、lsmod / /vendor/lib/modules 文件名
- 固件：/vendor/firmware 文件名清单（只名字与大小，不拷内容）

## 面板判定
cmdline 或 dmesg 出现 k16a_36_02_0a_vdo → Tianma；
k16a_42_02_0b_vdo → CSOT。两者都拿不到时，保持未知，
构建双面板产物、刷机前再判，禁止默认。

## 备份设计（拿到分区表后才细化）
- 先验证设备、槽位、HyperOS 版本三者匹配，再谈备份。
- 可备份：boot / dtbo / vbmeta / super 等系统分区镜像（只读拉取），
  每份记 SHA256 与来源版本，存本机不上传公开仓库。
- 永不写入/恢复/公开：modemst、nvram、persist、proinfo 等含 IMEI、
  射频校准、MAC、设备密钥的分区；不用其他手机的校准数据恢复本机。
- 恢复路径先演练再刷机：fastboot 能进、原厂 boot 能回、
  userdata  repurpose 后 Android 需格式化数据——这些都要在
  动手前写进测试记录并经用户确认。

## 本轮状态
设计完成，脚本就绪，未执行（无真机连接）。