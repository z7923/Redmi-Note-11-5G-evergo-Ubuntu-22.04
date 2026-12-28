# Vendor mount bundle
静态 dm table bundle，复用 generate-super-map 已验证输出。默认 dry-run，仅 EVERGO_ENABLE_DM=1 时库函数才可调用 dmsetup --readonly，创建后 blockdev 核对字节数，不一致 fail-closed。
尚未接入 initramfs，未真机挂载，真机验收 0%。
