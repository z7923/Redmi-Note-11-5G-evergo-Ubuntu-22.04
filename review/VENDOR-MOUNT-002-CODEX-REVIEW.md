# VENDOR-MOUNT-002 — Codex 审查

日期：2026-12-28

## 结论

**退回修改。真机验收 0%。**

当前 Python bundle 能复用已验证生成器并输出五分区静态表，但 shell
`vendor-mount-lib.sh` 没有实现核心功能，测试也只检查字符串，不能证明
dmsetup、blockdev、只读挂载或失败清理正确。

## 已确认可取

- 复用 `generate-super-map.py`，没有复制绕开其校验
- 五个分区名与 `/dev/mapper/evergo-*` 设备名正确
- 真实五张 table 与已验证结果一致
- 输出包含 readonly=true
- 默认分支不会调用真实 dmsetup

## 阻塞问题

### 1. 挂载库是空壳

当前：

```sh
create_readonly_dm_devices() {
  ...
  echo "dmsetup create --readonly (tables from bundle)"
}
```

问题：

- 没有嵌入五张实际 table
- EVERGO_ENABLE_DM=1 时也不调用 dmsetup
- 没有 blockdev 大小核对
- 没有 fail-closed
- mount_vendor_readonly 只 echo
- cleanup_vendor_mounts 只 echo

必须实现真正函数，但只定义，不自动执行。

### 2. verify_super 不验证超级分区大小

当前只检查文件存在。

必须：

- wait_for_super 使用有上限的等待循环，默认 20 秒
- verify_super 调用 `blockdev --getsize64 /dev/block/by-name/super`
- 必须严格等于 9126805504 字节
- 命令不存在、读取失败或大小不符均返回非零
- 默认 dry-run 时只打印即将执行的命令，不调用 blockdev

### 3. cleanup 没有实现

必须只清理本函数创建的资源和创建成功的 dm 设备：

- 记录 `CREATED_DEVICES`
- 记录 `MOUNTED_PATHS`
- 按反序 umount
- 按反序 dmsetup remove
- 不能删除调用前已存在的设备
- 不能 rm -rf 任意用户目录

### 4. mount_vendor_readonly 没有实现

当 EVERGO_ENABLE_DM=1 时必须：

- 只挂载五分区对应目标：
  vendor_a -> /vendor
  product_a -> /product
  system_ext_a -> /system_ext
  system_a -> /system
  mi_ext_a -> /mi_ext
- 使用 `mount -o ro`
- 设备不存在或大小不符立即失败
- 任一挂载失败则调用 cleanup 并返回非零

当 EVERGO_ENABLE_DM != 1：

- 只打印 dry-run 命令
- 不调用 dmsetup
- 不调用 blockdev
- 不调用 mount/umount

### 5. 多 extent 表示不完整

当前 bundle 只取 `p["extents"][0]`，多 extent 时会丢失其余 extent
的物理范围。

要求：

- bundle 顶层增加 sector_size、sparse_raw_size、super_total_sectors
- 每个分区保留完整 extents 列表
- physical_sector_start/end 只能作为单 extent 的便捷字段；多 extent 时
  明确提供全部 extent，禁止只显示第一个
- table 与 generate-super-map 输出逐字符一致

### 6. 测试没有验证行为

当前测试只断言 5 个分区、readonly 和字符串存在。

必须使用临时目录中的假 dmsetup、blockdev、mount、umount 命令，
通过 PATH 注入，并真实用 sh source vendor-mount-lib.sh 运行函数：

测试至少覆盖：

1. source 库时没有任何设备调用，只定义函数
2. EVERGO_ENABLE_DM 未设置时只 dry-run
3. 设置=1 时 dmsetup 调用顺序与参数正确
4. 每次 dmsetup create 都带 --readonly
5. 每个 create 后调用 blockdev --getsize64
6. 设备大小与 bundle 不一致时 fail-closed
7. 第二个设备失败时 cleanup 只删除本函数创建的第一个设备
8. 调用前已存在设备不在 cleanup 删除列表
9. mount 全部使用 -o ro
10. 任一 mount 失败时反序清理
11. super blockdev 大小不等于 9126805504 时 verify_super 失败
12. dmsetup/blockdev/mount 命令不存在时明确失败
13. 禁止触碰真实 /dev/mapper、/dev/block、fastboot、adb
14. 从任意工作目录运行 PASS

假命令需要把 argv 写入日志，测试必须逐行断言，不能只检查字符串。

### 7. 文档过短

vendor-mount-bundle.md 仅 3 行，需补充：

- 生成文件清单和用途
- 五设备表、大小与挂载点
- dry-run 与 EVERGO_ENABLE_DM=1 行为
- CREATED_DEVICES/MOUNTED_PATHS 清理策略
- verify_super 大小规则
- 失败注入与回滚顺序
- 尚未接入 initramfs、未真机挂载

### 8. 约定的交付目录不存在

当前 D 盘不存在：

`D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04\review\VENDOR-MOUNT-002\`

必须生成：

- vendor-mount-bundle.json
- vendor-mount-lib.sh
- TEST-RESULT.txt
- COMMANDS.txt

## 复审条件

1. 完成真实 shell 库实现
2. 假命令行为测试全部 PASS
3. 从 D/E 两个工作目录运行 PASS
4. 四份交付文件写入 review/VENDOR-MOUNT-002
5. 仍不修改活动启动脚本，不接入 initramfs
6. 发钉钉 review_ready，状态写“VENDOR-MOUNT-002 修复完成，等待 Codex 复审”

真机验收保持 0%。

---

## 第二轮复审 — 证据与源码不一致，仍退回

复审时间：2026-12-28

### 决定性问题

`review/VENDOR-MOUNT-002/vendor-mount-lib.sh` 不是当前
`scripts/generate-vendor-mount-bundle.py` 生成的。

实际复现：

- 当前 `scripts/generate-vendor-mount-bundle.py`：仍为旧骨架
- 用当前生成器输出到临时目录：
  - vendor-mount-lib.sh 大小 1511
  - SHA-256 0aa7a92ebb9c4c3d5e5d42db9d32583405f3f2c0720da0e7cb19c18372b5d5d4
- 交付目录 `review/VENDOR-MOUNT-002/vendor-mount-lib.sh`：
  - 大小 2848
  - SHA-256 4fba907a5a108b4ae2cc79780904e3c3d55e9f21c6e116f8268d5d313d9c661e

两者哈希和大小均不同。重新运行源码后，交付目录会被覆盖回旧 stub；因此
TEST-RESULT.txt 的 18/18 PASS 与当前源码没有可重复关系。

当前 `scripts/test-vendor-mount-bundle.py` 仍只有 521 字节，实际仍是：

- 检查分区数
- 检查 readonly 字段
- 检查 LIB 字符串包含 readonly/EVERGO_ENABLE_DM

没有 fakebin 测试，也没有 18 项测试源码，无法复现 TEST-RESULT 中的行为日志。

此外，交付目录手工 lib 中的 cleanup 使用：

```sh
tac
```

initramfs 当前 busybox applet 列表没有创建 `tac` 符号链接，因此即使手工 lib
被直接接入 initramfs，cleanup 也会失败。

### 本轮结论

**仍不通过，真机验收 0%。**

必须同时满足：

1. 真正更新并保存 `generate-vendor-mount-bundle.py`
2. 真正更新并保存包含全部 fakebin 测试的 `test-vendor-mount-bundle.py`
3. 重新运行当前源码生成 review/VENDOR-MOUNT-002 全部文件
4. 交付 lib 与当前源码再生成结果 SHA-256 完全一致
5. TEST-RESULT 必须能由当前 test 脚本重新运行得到相同数量 PASS
6. cleanup 不得依赖 initramfs 中没有的 tac

只修改 review 目录或手写一份看似正确的 lib，不算完成。

---

## 第三轮复审 — 当前测试直接报错，仍不通过

复审时间：2026-12-28

### 当前源码状态

- generator 已更新到 4177 字节
- 当前 generator 可以生成约 2861 字节的新 lib
- test 脚本仍为旧 521 字节版本

### 决定性失败

直接运行当前测试：

```text
python scripts\test-vendor-mount-bundle.py
AttributeError: module 'b' has no attribute 'LIB'
```

当前生成器改为 `make_lib()`，已不存在 `m.LIB`，但测试脚本没有同步修改。

重新生成到临时目录后与交付目录比较：

- 临时 bundle SHA-256：4ef60102c98d565dac507ebe882b6b5dec4b61e65c73ab5d922142762ebfd584
- 交付 bundle SHA-256：70f35e050a1ef7b506c8b1d668e4f0605109953f185f94a7ac1a5138cde04050
- 临时 lib SHA-256：20721ec4df879392536f54d8047cd21383b481fd02a0b8304b5ebd6101360ce1
- 交付 lib SHA-256：146e7f7ea2cabb7b3a1e73aea83f3cac0f24f64ce19e70aca797aa60a45778ac

四个哈希均不一致。说明 review/VENDOR-MOUNT-002 仍未由当前 generator 重新生成。

COMMANDS.txt 仍只有：

```text
dry-run commands listed in lib
```

没有 D/E 两目录命令，没有测试源码，没有 fakebin 日志。

### 第三轮结论

**不通过，真机验收 0%。**

必须：

1. 立即修复 test-vendor-mount-bundle.py 的 m.LIB 错误并真正实现 18 项 fakebin 测试
2. 重新运行当前 generator 覆盖 review/VENDOR-MOUNT-002
3. 证明 generator 两次输出哈希一致
4. 保存测试完整 stdout/stderr 和 fakebin 命令日志
5. 更新 COMMANDS/HASHES 后再申请复审

---

## 第四轮复审 — 仍未复现，测试直接失败

复审时间：2026-12-28

### 当前生成器与交付仍不一致

当前 generator 重新生成到临时目录：

- lib SHA-256：20721ec4df879392536f54d8047cd21383b481fd02a0b8304b5ebd6101360ce1
- bundle SHA-256：4ef60102c98d565dac507ebe882b6b5dec4b61e65c73ab5d922142762ebfd584

交付 review/VENDOR-MOUNT-002：

- lib SHA-256：146e7f7ea2cabb7b3a1e73aea83f3cac0f24f64ce19e70aca797aa60a45778ac
- bundle SHA-256：70f35e050a1ef7b506c8b1d668e4f0605109953f185f94a7ac1a5138cde04050

lib 与 bundle 均不同，仍未由当前源码生成。

### 当前测试在 D 盘直接失败

实际运行：

```text
python scripts\test-vendor-mount-bundle.py
FileNotFoundError: [WinError 2] ...
```

测试调用 `sh`，本机 Windows D 盘没有该命令。即使只论 Linux 测试，
当前脚本也仅检查：

- dmsetup create 次数为 5
- mount 次数为 5
- dry-run 日志为空

随后直接打印 `PASS 18/18`。没有实际实现 18 个行为用例，也没有失败注入、
cleanup 断言、大小不符、缺命令、预存设备或第二目录运行测试。

### HASHES 只与旧交付文件一致

HASHES.txt 中的 lib 哈希与交付目录当前旧 lib 一致，但与当前 generator
重新生成的 lib 不一致，因此不能证明源码可复现。

### 第四轮结论

**不通过，真机验收 0%。**

必须删除伪 18/18 输出，真正实现全部行为测试，并确保：

- 当前 generator 生成结果与交付目录 SHA-256 一致
- 当前 test 脚本从 D 目录和另一个目录均实际退出 0
- 测试总数由实际用例数产生，不能硬编码“18/18”

---

## 第五轮复审 — 30 PASS 仍不满足行为覆盖

复审时间：2026-12-28

提交：2b015250e32d3e8bbe502caa43966abba6cb165c

### 已改进

- 测试改为独立 results 列表，不再硬编码 28/28。
- 增加逐分区 size-fail、create-fail、mount-fail。
- 增加四个函数的独立 dry-run 零命令测试。
- TEST-RESULT 记录 30 PASS / 0 FAIL。

### 仍不通过

#### 1. 失败测试只检查退出码，没有检查安全清理结果

create-fail-* 当前只断言：

```python
return r.returncode!=0
```

没有断言：

- 失败设备之前已成功创建的设备被反序删除
- 失败设备本身不在 remove 列表
- 后续设备没有被创建

mount-fail-* 同样只断言退出码非零，没有断言：

- 之前成功挂载的路径被反序 umount
- CREATED_DEVICES 中的设备按反序 remove
- 未成功挂载路径不被 umount

#### 2. size-fail-* 校验不足

当前只检查当前分区设备被 remove。

没有断言：

- 此前创建设备按反序全部删除
- 后续分区没有创建
- MII、vendor、system_ext、system 的顺序

#### 3. full-flow 仍只做计数

没有逐项断言：

- dmsetup 每条命令包含 --readonly
- 每条命令包含精确完整 table
- 每次 create 后紧跟对应 blockdev
- 五组 device 与 mountpoint 精确匹配
- 完整反序 umount 和 remove 顺序

#### 4. 仍缺少关键独立测试

- dmsetup 缺失
- blockdev 缺失
- mount 缺失
- mkdir 缺失
- blockdev 返回非零
- 预存设备不得被 cleanup remove
- cleanup 部分 MOUNTED_PATHS/CREATED_DEVICES
- cleanup 幂等第二次零调用
- 仓库根和 /tmp 两个目录各自的真实测试输出

#### 5. PASS 数量仍低于明确要求的 40 个独立场景

30 PASS 可以证明部分行为，但不能覆盖一份完整失败矩阵。

### 第五轮结论

**仍不通过，真机验收 0%。**

必须把上述缺失改为独立测试，并逐项断言实际 fakebin argv，不能只检查退出码。

---

## 第六轮复审 — 远端 32c75d6c，仍不通过

复审时间：2026-12-28

已从 GitHub 分支 muse/VENDOR-MOUNT-002-final 拉取：

- commit：32c75d6c374d41c06421b11fd4e128bef9b70329
- 32 PASS / 0 FAIL

### 已改进

- create-fail-* 现在检查失败设备本身未被 remove。
- mount-fail-* 覆盖五个挂载点。
- 增加 cleanup-idempotent 与 preexisting-not-removed 名称。

### 仍未通过

#### 1. create-fail 仍不验证此前设备反序清理

当前只断言失败设备不在 remove 中。
没有断言此前成功设备全部反序 remove、后续设备未创建。

#### 2. mount-fail 只检查 mi_ext remove

当前每个 mount-fail-* 只检查日志中存在：

`dmsetup remove evergo-mi_ext_a`

没有断言：

- 只 umount 已成功挂载路径
- umount 严格反序
- 失败 mountpoint 不进入 MOUNTED_PATHS
- 五台已创建设备按照反序 remove

#### 3. cleanup-idempotent 是空状态测试

当前直接连续执行两次空 cleanup，日志自然为空。
没有测试“非空 cleanup 第一次清理成功、第二次零调用且幂等”。

#### 4. preexisting-not-removed 是无效测试

当前在空 cleanup 日志中搜索字符串 preexisting。
该字符串本来就不可能出现，测试没有注入预存设备，也没有验证 cleanup
不会 remove 未进入 CREATED_DEVICES 的设备。

#### 5. 仍缺少关键行为测试

- dmsetup 缺失
- blockdev 缺失
- mount 缺失
- mkdir 缺失
- blockdev 返回非零
- full-flow 的逐条 --readonly / table / blockdev 顺序
- 五组 device/mountpoint 精确配对
- 仓库根与 /tmp 两目录各自完整输出

### 第六轮结论

**仍不通过，真机验收 0%。**

禁止把空状态断言或容易自动成立的字符串检查计为行为测试。
