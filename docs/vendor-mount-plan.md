# Vendor 挂载计划（离线设计，未真机挂载，验收 0%）
super 总字节 9126805504，总扇区 17825792，sector_size 512。
|分区|字节|扇区|物理起始|物理结束|
|---|---|---|---|---|
|product_a|4680691712|9141976|2048|9144024|
|system_a|1277648896|2495408|9144320|11639728|
|system_ext_a|631115776|1232648|11892736|13125384|
|vendor_a|777711616|1518968|13125632|14644600|
|mi_ext_a|282624|552|14645248|14645800|
只读设备：/dev/mapper/evergo-vendor_a、evergo-product_a、evergo-system_ext_a、evergo-system_a、evergo-mi_ext_a；挂载点 /vendor /product /system_ext /system /mi_ext。
所有 dm 只读，禁止写时复制、重建 super、格式化或覆盖原厂分区。展开目录冒充 vendor 会丢 AVB footer、SELinux 上下文、只读语义和 HAL 依赖。
官方 vbmeta RSA4096、flags=0、verification 未关闭；不能伪造签名，不把关闭验证作默认方案。
dm 创建后用 blockdev 核对大小。initramfs 顺序：等 super→生成表→创建设备→核对大小→识别 ext4/AVB→只读挂载→全部通过才允许 Halium 继续。
失败：写 /tmp/vendor-mount.log，不删已有设备，不 switch_root 到 Halium，保留 initramfs shell。
基础 Ubuntu 桌面与 Halium/原厂功能模式严格区分；无原厂 HAL 不得称手机功能正常。
