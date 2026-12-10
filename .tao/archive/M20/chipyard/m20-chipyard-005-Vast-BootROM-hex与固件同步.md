# m20-chipyard-005: Vast BootROM hex 与固件同步（重出 64 KiB hex 对齐 028 规范产物）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-testcases-028`（64 KiB BootROM 固件 + `build_step5_bootrom.py --hex-out` 规范产物，合入后派单）；`m20-chipyard-004`（已合入，64 KiB `bootrom.vast.hex` + RTL 多窗口装载基线）
**可并行分片**：否（同改 `bootrom.vast.hex.patch` + `build.sbt.patch` 解码 + changelog，单组件单写者；且依赖 028 产物，须串行）
**预估**：≤1 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（主控机私有树 `tools/infra/private_source.sh chipyard m20-chipyard-005`）

## 背景

`m20-chipyard-004` 已合入的 `components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.hex.patch`（build.sbt 构建期解码为 `bootrom.vast.img`）由该件自带的 `build_vast_rom_64k.py` 生成（Tiny `cfx_hmon_tiny.S` + 只读源 overlay），与 `m20-testcases-028` 的规范产物（`build_step5_bootrom.py --hex-out`，用 `hmon_vast.S`/`smon_vast.S`/`power_vast.S`）有**两处差异**：**power rbsp 立即数**（power 段 `set.rb rb1, SP` 的 SP 值不同）、**smon 链接地址**（smon ELF 链接/载荷源不同）。本件用 028 落定的 canonical 生成器重出 hex，使 chipyard 与 qemu/gem5 三平台 boot 同一份固件字节。

## 范围

1. `components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.hex.patch`：用 `tools/testcases/arch/build_step5_bootrom.py --hex-out` 重出 hex 正文。
2. 该 patch 的 `index <hash>..` 行（new-file blob hash）随新 hex 更新（`check-index-blobs` 校验；`--fix` 或现场重算）。
3. `components/chipyard/changelog.md`：追加/修正一条（BootROM hex 与 028 固件同步）。

## 接口规范

64 KiB BootROM 内部布局（照 028 与 `spec/Kaiwu §6.1`，**实现选择、待裁定**）：`power@0x0000`、`hmon@0x2800`、`smon@0x4420`、索引表 `@0xE000`。`build.sbt.patch` 解码尺寸 `64 * 1024` 不变；hex 稀疏格式（`@<offset>` + 字节行）与 `build_step5_bootrom.py --hex-out` 一致。

## 验收标准

1. 重出的 hex 解码后与 028 的 `bootrom_step5.bin`（`make build-bootrom` 产出）**逐字节一致**（或给出可解释差异并修正到一致，贴 `build_step5_bootrom.py --check-hex` rc）。
2. Vast sim 用重出 hex 重 elaborate（**删 `.classpath_cache/chipyard.jar`** 防假绿）+ 最小 ELF（`e_entry` = mode SRAM `base+0x2000`）跑通，贴 rc + 签名/readback 证据。
3. 门控 rc=0：`check-index-blobs`、私有 `check-patch-tree` chipyard 段 0 problem、`check-component-changelog`。
4. **注入**（可达 FAIL + 还原回绿）：换回旧 hex（`build_vast_rom_64k.py` 产物）⇒ 「hex 解码 vs 028 `bootrom_step5.bin` 逐字节一致」断言红 / sim 探针红；`cp`+md5 还原 ⇒ 回绿（贴三态 md5）。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-chipyard-005`）；不提交 git；只动 `components/chipyard/**`（上述 3 项）；组件补丁按 `docs/Process-01`（私有树改补丁 → 删源树 → fetch → apply_series → 重建 → `install-host`）；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **64 KiB BootROM 内部布局**（power@0/hmon@0x2800/smon@0x4420/表@0xE000）为实现选择、待 `spec/Kaiwu §6.1` 裁定（与 028/004 同源），本件照此重出并登记。
2. **若 `--hex-out` 产物与 028 `bootrom_step5.bin` 仍有差异**（根因在固件侧未收敛，如 power rbsp 立即数 / smon 链接地址），差异归口到 028 修正还是本件就地对齐，需用户裁定，不自行改 028 产物。

## 完成区

**测试结果**：证据脚本默认段（A static + B build + C sim）18/18 PASS、rc=0；`--inject` 段 9/9 PASS、rc=0（旧 hex 红 / 还原绿）；逐项打印检查名、期望/实际与退出码。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.hex.patch`（私有树重导，new-file blob `06bc067…`）、`components/chipyard/changelog.md`（M20 追加一条）、本任务书。
**验收结果**：
- 生成链：`build_step5_bootrom.py --hex-out`（RTL 腿 = `power_vast.S -defsym POWER_RTL_BODY=1` + `cfx_hmon_tiny.S` + `smon_vast.S`）⇒ 64 KiB image md5 `a3efa02a…`；入库 patch 正文解码逐字节相同、`--check-hex` rc=0；旧打包器产物解码 md5 `865cca2c…` 可复现为注入源。
- 与 028 产物对账：canonical `--hex-out` 的 RTL 腿与入库 hex 逐字节一致；`bootrom_step5.bin` 是 QEMU/gem5 变体，差异逐项为 **power 段**（RTL body 载 smon 并跳 hmon mode-SRAM 入口）与 **hmon 载荷**（Tiny 7192 B vs `hmon_vast` 5768 B），**smon 载荷/表项逐字节相同**（`0x4420`，`0x1938` B）；RTL 腿若换成 step5，`+loadmem` 测试体不会被移交，故按 004/028 已定的 RTL 腿对齐并登记（见「新发现/坑」①）。
- 构建/仿真：删 `.classpath_cache/chipyard.jar` 后 Vast/Tiny `make verilog`+`make` rc=0、`%Error`=0；classpath `bootrom.vast.img` md5 = canonical `a3efa02a…`；Vast 最小 ELF（`e_entry=0x0fff00002000`）⇒ `verify: 57/57 word(s) byte-identical`、`SYS_EXIT(0x18) … code=0x0 -> host exit status 0`、console `hmon mode-SRAM probe OK`；Tiny 探针 `host exit status 0`。
- 门控：`check-index-blobs` rc=0（359 new-file OK）、私有 `check-patch-tree` rc=0（466 patches，chipyard 段 0 problem）、`check-component-changelog` rc=0。
- 注入三态：私有源 hex `c7160eea…` → 旧 hex `05800b9f…`（源树确实变脏）⇒ 静态一致性断言 rc≠0、重 elaborate 后探针红 `SYS_EXIT code=0xb9`（rc=185）；`cp`+md5 还原 `c7160eea…`、重建 ⇒ 探针 `code=0x0` 回绿、私有树 `git status` 空。
**新发现/坑**：① 验收第 1 条写 `bootrom_step5.bin`，但 chipyard RTL 必须用 `--hex-out` 的 RTL 腿（power `POWER_RTL_BODY=1` + Tiny hmon）；step5 的 power 只跳 PA RAM，无法移交 `+loadmem` 的 hmon mode-SRAM 测试体，故对账对象是 `bootrom_vast.bin`/`bootrom.vast.hex`，差异如上逐项说明。② 旧 hex 仍能 boot（Tiny hmon 不用 SP、smon 不执行），仅静态字节断言不够；探针新增 BootROM `@0` 字与 smon `e_entry@0x4438` 回读，旧 hex 才真正探针红。③ 私有树首建时 sbt/ivy 缓存为空会从 Maven 拉取（慢），以共享树种子后正常。④ 改 BootROM 资源必须删 `.classpath_cache/chipyard.jar` 与 `generated-src`，否则缓存 jar 假绿。
**遗留问题**：待裁定 1（64 KiB 内部布局）与待裁定 2（差异归口）仍挂起；本件未改 028 的 `bootrom_step5.bin`。`bootrom_step5.bin` 与 RTL 腿的 power/hmon 差异是**设计差异**（非固件未收敛），逐项证据见证据脚本 A 段；无其它未完成项。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 验收 #1 写 `bootrom_step5.bin`，但 RTL 腿必须用 `--hex-out` 的另一变体；二者 hmon/power 不同 | ✅已修 | 采用 canonical RTL 腿为对账对象；证据 A 段新增 step5 vs RTL 腿组件级断言（smon 相同、power/hmon 设计差异） | A 段 `step5 vs RTL-leg delta …` PASS；日志打印 smon `0x4420/0x1938` 相同 |
| 旧 hex 仍能 boot（SP 未被 Tiny hmon 使用），sim 注入原先不一定红 | ✅已修 | 探针新增 BootROM `@0` 字（`4e053fff…`）与 smon ELF `e_entry@0x4438` 回读 | 注入段 `sim probe is red` PASS，`code=0xb9` rc=185 |
| `run.sh` 的 `SYS_EXIT` 实际在 stderr；`cat|grep` 在 pipefail 下会假失败 | ✅已修 | 改为 `grep -q … out err` 多文件、去掉管道 | C/D 段 Vast 全绿、注入红均按预期 |
| 默认执行 D 段会额外重建两次模拟器 | ✅已修 | D 段仅在 `ONLY`/`--inject` 时运行；探针缺失时自建 | 默认 18/18、`--inject` 9/9 |
| 私有树 sbt/ivy 缓存为空时从 Maven 重拉 | ✅已处理 | 从共享树种子缓存后重建 | Vast/Tiny 两次构建均 rc=0、`%Error`=0 |
| 补丁不得手工编辑；index 行须为新 blob | ✅已修 | 私有树写入新 hex → 收敛 base+1 → `make_patch.py` 重导；index 由 git 生成 | `check-index-blobs` rc=0；`apply_series` base+1 幂等；patch 解码==canonical |

#### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`，以下均为 reviewer 本人终端输出/退出码）
1. 默认段 `bash …/run.sh` ⇒ `run.sh: PASS (18 passed, 0 failed)`、`EXIT=0`（两次独立重跑均 18/18）；Vast `verify: 57/57 word(s) byte-identical`、`SYS_EXIT(0x18) … code=0x0 -> host exit status 0`、console `hmon mode-SRAM probe OK`；Tiny `verify: 39/39`、`code=0x0`；classpath `bootrom.vast.img` md5 = canonical `a3efa02a9ca1…`。
2. 独立注入①（改被测 `bootrom.vast.hex.patch` 首数据字节 `3f ff→3f fe`）：`ONLY=static` ⇒ `FAIL (6 passed, 4 failed)`、`EXIT=1`（`checked-in patch hex == canonical … actual=1`、`check-index-blobs rc=1`、`check-patch-tree rc=1 / chipyard problems=1`）；`cp` 还原 md5 `7fedb658a034…` 与注入前相等 ⇒ `PASS (10 passed, 0 failed)`、`EXIT=0`。
3. 注入② `run.sh --inject`（旧 hex `05800b9f…` → 私有源 `c7160eea…`）：`inject: sim probe is red … code=0xb9 (rc=185)`、`restore: source hex md5`、`restore: private tree clean` 均 PASS；首跑 `restore: re-elaboration + Verilator rc=1`（日志 `make: *** […] Terminated`，同机另一会话在共享源树并发跑 sim，判环境干扰）⇒ 第 1/3 次重试 `PASS (9 passed, 0 failed)`、`EXIT=0`。
4. 独立静态核对（reviewer 自写解码器）：入库 hex 解码 `0x10000`、md5 `a3efa02a9ca1…`，与 028 的 `bootrom.vast.hex`/`bootrom_vast.bin` 逐字节相同、`git hash-object` = index `06bc067…`；旧 hex 解码 `865cca2c…` 与新镜像差 1037 B = power `0x0002`(1 B) + smon 载荷 `0x4420–0x5d58`，**hmon/表 0 差异**；vs `bootrom_step5.bin`：smon 载荷与表项字节相同（md5 `cd9405a2…`）、hmon 7192 vs 5768 B、power 区 111 B 差 —— 与 `power_vast.S` 的 `POWER_RTL_BODY`（m16-chipyard-025 起既有设计）及 028 任务书「step5 5768 / RTL tiny 7192」一致，双变体非本件新造。
5. 门控（本人重跑 rc）：`check-index-blobs` `359 new-file patch(es) OK` rc=0；私有 `check-patch-tree` `12 patch set(s), 466 patches OK`、`problem` 计数 0、rc=0；`check-component-changelog` `PASS` rc=0。
6. 约束核验：`git status --porcelain -uall` 注入前后均恰 3 项（patch/changelog/任务书），三文件 md5 与验收起始快照逐行相等、无 `.preinject` 残留；完成区 12 行 ≤30、全文无运行期路径；未提交 git；术语无「银行」；证据脚本 18+9 条断言逐条可达 FAIL（非恒真、两支写不同结果），并经上述独立注入证伪。

**判决：Accepted** —— 验收 1–5 在 reviewer 重跑下全部通过；与 028 的差异属**设计双变体**（披露成立、非固件未收敛），engineer 未改 028 产物；待裁定 1/2 仍挂起，交 architect 终审。
