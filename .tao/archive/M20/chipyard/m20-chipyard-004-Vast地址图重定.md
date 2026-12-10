# m20-chipyard-004: Vast 地址图重定（PA RAM 1 GiB / BootROM 64 KiB / 10 SRAM / 删 8 MiB 窗口与 appEntry）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-spec-003`（Vast 地址空间重定——几何数值已由用户 2026-11-29 逐条裁定冻结；BootROM 64 KiB 内部布局 §6.1 与装载语义以 spec 定稿为准）。与 `m20-chipyard-002`/`m20-chipyard-003` 同改 `WumingParams.scala.patch`（gewu 参数），需串行
**可并行分片**：否（同改 `DadaoConfigs.scala.patch` + `WumingParams.scala.patch` + `WumingLoadMem.{scala,v,cc}` 三件 + bootrom 资源与 build.sbt 解码，单组件单写者）
**预估**：8–16 h（含 Vast/Tiny 两机 `make verilog` + 重建 + 验证）
**档位**：大改（几何 / 装载契约，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（主控机私有树 `tools/infra/private_source.sh chipyard m20-chipyard-004`）

## 背景

用户 2026-11-29 对 `Kaiwu-Vast` 地址空间作**几何级重定**（spec 侧落 `m20-spec-003`；本件落 RTL 侧）。核心变更：

- PA RAM `[0, 2 GiB)` → **`[0, 1 GiB)`**；BootROM 4 MiB @ `0xffff_ffc0_0000`（复位 = 末 64 KiB 起点）→ **64 KiB @ `0xffff_ffff_0000`（复位 = 起始）**。
- 为全部已实现 cfx 配置**核内 SRAM**（基址公式 `(cfxha<<42)|0x3FF_0000_0000`）：umon(0)/smon(2)/hmon(3) 各 **64 KiB**；ptw(4)/cache(5)/hart(15)/pmem(32)/uart(61)/time(62)/power(63) 各 **8 KiB**。
- **删除** Vast 现有的 core-internal **8 MiB** 装载窗口（`WumingVastAddressMap.sramBase/sramSize`，模型遗留、非 spec 口径）与 `appEntry = 0xffffff010100`（旧 Tiny 常量误搬，落 cfxha 63 段、非法）。
- 测试载体落点**按运行模式**：U → umon SRAM、S → smon SRAM、H → hmon SRAM。64 KiB mode SRAM 入口 = `base + 0x2000`、栈 16 KiB @ `+0xC000`（`SP = base + 0x10000`）；8 KiB cfx SRAM 向量入口 = `base + 0`。

本件**不改** `tests/**`（`tests/ee-vast/*.S` 固件源、`tests/arch/*.lds` 均属其它件，见「边界」），验证用**自建最小 ELF**。

## 范围（4 件 + 连带面）

1. `WumingVastAddressMap` + `WithDadaoVastAddressMap` + `WumingVastConfig`：按下表重写（10 SRAM + PA RAM 1 GiB + BootROM 64 KiB；删 8 MiB 内部窗口与 `appEntry`）。
2. `WumingLoadMem`（`WumingLoadMem.scala` + `WumingLoadMem.v` + `WumingLoadMem.cc`）的**固定入口校验**改为**多窗口 + 多入口**形态（见「接口规范」第 2 件）。
3. BootROM 资源：`build.sbt.patch` 的 `resourceGenerators` 解码尺寸 `4 * 1024 * 1024` → `64 * 1024`；`bootrom.vast.hex.patch` 重出 64 KiB 镜像（复位向量在**起始**，power flat 段落偏移 0）。
4. `components/chipyard/README.md` / `changelog.md` 同步；`+loadmem` 语义变化写清楚。

**连带面（同属本件，因「10 SRAM」落地必然触及）**：`WumingParams.scala.patch` —— `WumingCoreParams`/`WumingVastParams` 增补 10 个 SRAM 的 base/size 字段（无默认值，缺失即 elaboration 报错），`WumingGewuParams` 各 cfx 的 `vectorBase`/`spaceDesc`/`spaceSize` 按新几何改（umon 由「无内部空间」→ 64 KiB SRAM；ptw/cache/hart/uart/time 由「无 space/vector」→ 8 KiB SRAM；pmem 64 KiB → 8 KiB；power 由「vectorBase = BootROM」改为「8 KiB power SRAM」+ BootROM 单独描述，见「待裁定」第 2 条）。

## 接口规范

### 第 1 件：地址图重写（`DadaoConfigs.scala.patch`）

新 `WumingVastAddressMap` 常量（基址公式 `(cfxha<<42)|0x3FF_0000_0000`，全部显式拼出、不继承 Tiny）：

| 常量 | 值 | 备注 |
|---|---|---|
| `bootROMBase` / `bootROMSize` | `0xffff_ffff_0000` / `0x10000`（64 KiB） | 复位 = 起始 = base；删 `bootROMReset`（或 = base） |
| `paRamBase` / `paRamSize` | `0` / `1L << 30`（1 GiB） | 原 `2L << 30` |
| `umonBase/Size` | `0x03ff_0000_0000` / `0x10000` | 64 KiB（新） |
| `smonBase/Size` | `0x0bff_0000_0000` / `0x10000` | 64 KiB（不变） |
| `hmonBase/Size` | `0x0fff_0000_0000` / `0x10000` | 64 KiB（不变） |
| `ptwBase/Size` | `0x13ff_0000_0000` / `0x2000` | 8 KiB（新） |
| `cacheBase/Size` | `0x17ff_0000_0000` / `0x2000` | 8 KiB（新） |
| `hartBase/Size` | `0x3fff_0000_0000` / `0x2000` | 8 KiB（新） |
| `pmemBase/Size` | `0x83ff_0000_0000` / `0x2000` | 8 KiB（容量 64 KiB → 8 KiB，基址不变） |
| `uartBase/Size` | `0xf7ff_0000_0000` / `0x2000` | 8 KiB（新） |
| `timeBase/Size` | `0xfbff_0000_0000` / `0x2000` | 8 KiB（新） |
| `powerBase/Size` | `0xffff_0000_0000` / `0x2000` | 8 KiB（新；与 BootROM 同 cfxha 63 但不同基址） |

- **删** `sramBase`（`0xffffff000000`）、`sramSize`（`8<<20`）、`appEntry`（`0xffffff010100`）。
- `WithDadaoVastAddressMap` 的 `BankedScratchpadKey`：改为 10 个 SRAM（umon/smon/hmon/ptw/cache/hart/pmem/uart/time/power，各自 `dtsEnabled` 与现行 hmon/smon/pmem 口径一致）+ PA RAM 1 GiB（`kaiwu-vast-pa-ram`，`dtsEnabled = false`）；**删** `kaiwu-vast-sram`（8 MiB 窗口）。
- `WumingVastConfig` 的 `WithBootROM`（address/size/hang 用新 BootROM 几何，hang = base = `0xffff_ffff_0000`）+ `WithNWumingTiles`（`WumingVastParams` 补 10 个 SRAM 字段，删 `loadMemEntry` 单值，见第 2 件）。

### 第 2 件：`WumingLoadMem` 固定入口校验 → 多窗口 + 多入口（本件核心设计）

**现状**：`WumingLoadMemParams(base, size, entry, bootromBase/Size, hmonBase/Size, paBase/Size)` 单窗口单入口；`WumingLoadMem.cc` 校验 `e_entry == load_entry`（错误信息写死 “Tiny”）、`PT_LOAD` 落 `[base,base+size)` 或 `[pa_base,pa_size)`、禁写 BootROM/hmon。

**目标形态**：

- 入参改为**可装载窗口表 + 只读窗口表**：
  - `windows: Seq[LoadWindow]`，`LoadWindow(base: BigInt, size: BigInt, entry: BigInt)` —— 每个窗口带**自己的**允许入口。
  - `readOnly: Seq[(base, size)]` —— 宿主 loader **不得写**的窗口（BootROM + 7 个 8 KiB SRAM；Tiny 侧 = BootROM + hmon，维持现口径）。
  - `paBase/paSize` 保留为独立可装载窗口（页表/映射目标，无固定入口）。
- **校验规则**（`parse_elf`）：
  1. `e_entry` **必须恰好等于**某 `LoadWindow.entry`（错误信息列出所有允许入口，**不写死 “Tiny”**）。
  2. 每条 `PT_LOAD` **整段**落在**一个** `window` 或 PA RAM 内（禁跨窗口）。
  3. 每条 `PT_LOAD` 不得与任何 `readOnly` 窗口重叠（BootROM ⇒ “不可覆盖固定固件”；8 KiB SRAM ⇒ “由 mode monitor 管理，宿主不得预置”）。
  4. `require`（elaboration 期）：`windows` 非空、各 `entry` 互异、窗口两两不重叠、`readOnly` 与 `windows`/PA 不重叠。
- **Vast 实参**：`windows = [(umonBase, 0x10000, umonBase+0x2000), (smonBase, 0x10000, smonBase+0x2000), (hmonBase, 0x10000, hmonBase+0x2000)]`；`readOnly = [BootROM, ptw, cache, hart, pmem, uart, time, power]`；`pa = (0, 1 GiB)`。
- **Tiny 实参**（回归面，数值不变）：`windows = [(sramBase, 0x40000, 0xffffff002000)]`；`readOnly = [BootROM, hmon]`；`pa = (0, 0)`。
- **编码边界**（Scala → Verilog → C++，工程师自选但须满足）：黑盒参数/D  PI-C 签名须把窗口表展平为**定长**（如 `N_LOAD` + 定长 `{base,size,entry}` 数组、`N_RO` + 定长 `{base,size}` 数组，上限 ≥ Vast 需要量），Verilator 合法、无默认窗口；`WumingLoadMem.scala` 的 `require` 不变式照搬。

### 第 3 件：BootROM 64 KiB 镜像

- `build.sbt.patch` `resourceGenerators`：`("bootrom.vast.hex", "bootrom.vast.img", 4 * 1024 * 1024)` → `… 64 * 1024`。
- `bootrom.vast.hex.patch`：重出 64 KiB 稀疏 hex，**复位向量在偏移 0**（power flat 段落 `@000000`），image index table + hmon/smon ELF 依 `spec/Kaiwu §6.1`（64 KiB 布局）落位；`reserved` 稀疏段只写非零区段（保持 `SparseTLROM`/`DadaoSparseBootROM` 路径——64 KiB 时上游 `TLROM` 展开 `wire[8191:0][63:0]` 仍可接受，但**保持**稀疏路径避免回归）。
- **镜像源**：参照 `m19-chipyard-004` 先例，由本件证据脚本从同一 `tests/ee-vast/` 固件源（只读）+ 新 spec 常量打包出 64 KiB hex；`hmon` 保存-跳转槽 `HMON_BASE+0xC18` 的目标由 `0xffffff010100` → 新 hmon 入口 `0x0fff_0000_2000`。**canonical 生成器** `tools/testcases/arch/build_step5_bootrom.py`（4 MiB → 64 KiB、`POWER_OFF = size-64KiB → 0`、复位在起始）与 `tests/ee-vast` 固件源、`Makefile` 的 `build-bootrom` 链**不在本件**，迁完后应以 `--hex-out` 重出并对账（字节应相同）——见「边界」。
- 改 hex 后**必须删 `.classpath_cache/chipyard.jar`**（资源变更不使缓存 jar 失效 ⇒ 假绿，`m19-chipyard-004` 先例）。

### 第 4 件：README/changelog 同步

- `README.md`：§35「Kaiwu-Vast 的 4 MiB BootROM」整段改为 64 KiB（复位 = 起始）；删 `appEntry`/8 MiB 窗口相关表述；`+loadmem` 段（§33、§135）改为多窗口/多入口语义并写明「测试载体按运行模式落 umon/smon/hmon SRAM、入口 = `base+0x2000`」；§52 回归面段落改新几何。
- `changelog.md`：追加一条（日期 2026-11-29，摘要：Vast 地址图重定——PA RAM 1 GiB、BootROM 64 KiB、umon/smon/hmon 64 KiB + 7 个 8 KiB SRAM、删 8 MiB 窗口与 `appEntry`、`+loadmem` 改多窗口多入口）。

## 验收标准

1. Vast/Tiny 两机 `make verilog` + `make` 重建 rc=0、`%Error=0`（贴真实输出）。
2. **自建最小 ELF**（`e_entry` = 新 mode SRAM 入口，如 hmon `0x0fff_0000_2000`，`PT_LOAD` 落该 SRAM）在 Vast 上**跑通并签名正确**（贴 rc=0 + 签名/readback 证据）。
3. **旧入口显式拒绝**：`0xffffff002000`（Tiny 入口）与 `0xffffff010100`（旧 appEntry）各自被 `WumingLoadMem` 拒绝，贴各自 rc（≠0）与报错行；报错信息**不得含 “Tiny”**。
4. 门控真实 rc=0：`check-index-blobs`、私有 `check-patch-tree` chipyard 段 0 problem、`check-component-changelog`。
5. 注入验证（可达 FAIL + 还原回绿）：把 Vast 的 8 MiB 窗口加回（`sramBase/sramSize` 复活）⇒ 校验/探针红；`cp` + md5 还原 ⇒ 回绿（贴三态 md5 与真实输出）。
6. 证据落运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述。

## 约束

- 独立 worktree（分支 = `m20-chipyard-004`）；不提交 git；组件补丁按 `docs/Process-01`（私有树改补丁 → 删源树 → fetch → apply_series → 重建 → `install-host`）。
- **不改** `spec/`、`.tao/contracts/`、`contracts/`、qemu/gem5/linux/LLVM、`tests/**`（含 `tests/ee-vast/*.S` 固件源与 `tests/arch/*.lds`）、`tools/testcases/arch/build_step5_bootrom.py`、根 `Makefile`。
- 术语 `bank` = 寄存器组；版本号 `Kaiwu` 不动（spec 侧 `m20-spec-003` 管）。
- 还原纪律：禁 `git checkout`/`restore`/`stash`；一律 `cp` + md5 对账。

## 待裁定

1. **hmon 可写性语义反转**：现 loader「宿主不得写 hmon SRAM」（power stub 复制）与「H 态测试载体经 `+loadmem` 落 hmon SRAM `+0x2000`」存在张力。本件按 spec 口径把 hmon 列为**可装载窗口**（monitor 代码由 power stub 落 `+0x0000`、测试载体由 `+loadmem` 落 `+0x2000`，二者共存），但 64 KiB mode SRAM 的 `+0x0000..+0x1FFF` 头区（VERSION/MAILBOX/DUMP/SIGNATURE）是否要对 `+loadmem` 设下限（禁 `PT_LOAD` 覆盖）待 spec `§6.2.1`/装载语义定稿后确认。**若 spec 未明，按「整段 64 KiB 可装载、入口 `+0x2000`、头区由测试经 semihosting 写」执行并登记**。
2. **cfx_power 双区域**：power 现有 `vectorBase = bootromBase`（exists|ROM）。新几何下 power 有 8 KiB SRAM（`0xffff_0000_0000`，向量入口）+ BootROM（64 KiB，复位源）。`WumingGewuParams` 里 cfx_power 的 `cg6`/`cg7` 空间块如何描述两者（复位向量仍取 BootROM 起始、`excp_vector` 取 8 KiB SRAM 起始？）以 `DADAO-12 §2.1/§3.4` spec 定稿为准；若 spec 未展开，登记并由用户裁定。
3. **BootROM 64 KiB 内部布局**：§6.1 的 Vast 索引表/ELF/power 段偏移（复位在起始 ⇒ power 段落 0，索引表与 hmon/smon ELF 后移）依赖 `m20-spec-003` 定稿；本件按 spec 执行，spec 未定时沿用 Tiny 式布局类推并登记。
4. **umon SRAM 基址与内存窗口重叠（2026-11-29 用户告知，主会话协调中）**：`cfx0 umon` 的 `0x03ff_0000_0000` 其 `addr[47:42] = 0`，落在内存窗口内（PTW 关闭时按 `CFXMEM`，开启时按 VA 翻译），与「核内 SRAM 直接访问」口径冲突。本件**按任务书数值实现**（10 SRAM 常量、地址图、loader read-only 均按 `0x03ff…`），不自行改值；若裁定改基址，只需改 `WumingVastAddressMap.umonBase` 与 `WumingGewuParams` 的 umon 项。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 全绿 **52/52**（static 20 / build 9 / sim 7 / inject 16）；`run.sh --inject` 单跑 16/16。
**修改文件**：`components/chipyard/{README.md,changelog.md}`、`components/chipyard/patches/{build.sbt,DadaoConfigs,WumingParams,WumingLoadMem.scala,WumingLoadMem.v,WumingLoadMem.cc,WumingTile,WumingCore,bootrom.vast.hex}.patch`、本任务书。
**验收结果**：
- 重建：Vast `make verilog`+`make` rc=0、`%Error`=0（315 s），Tiny 同（96 s）；sim md5 `98cb01af…`/`4ab0e208…`（JOB=16）。
- Vast 地址图：PA `0–40000000 RWXC`、10 SRAM（`03ff/0bff/0fff` 各 64K，`13ff/17ff/3fff/83ff/f7ff/fbff/ffff` 各 8K）、ROM `ffffffff0000–1000000000000 R X`；无 `ffffff000000`。
- loader 表：`N_LOAD=3`（三 mode SRAM，entry=`base+0x2000`）、`N_RO=8`（BootROM+7×8K）、PA `(0,1GiB)`；未用槽为 0。
- 镜像：fresh 64 KiB md5 `865cca2c…`（power@0 9912 B、hmon@0x2800 7192 B、smon@0x4420 6456 B、表@0xE000；**此 64 KiB ROM 内部布局为实现选择、待 `spec/Kaiwu §6.1` 裁定**）；入库 hex 解码逐字节相同；classpath 资源同 md5。
- 探针（Vast）：自建 ELF `e_entry=0x0fff00002000`、PT_LOAD 382 B ⇒ loader 回读 48/48 字一致、`SYS_EXIT code=0x0 -> host exit status 0`、console `hmon mode-SRAM probe OK`；Tiny 同（306 B、39/39、exit 0）。
- 拒绝（rc=1）：`0xffffff002000`/`0xffffff010100` 报「not a fixed entry（列出 3 个允许入口、不含机型名）」；PT_LOAD 落 ptw SRAM / BootROM 报 read-only 窗口。
- 注入：A 复活 8 MiB 窗口（`sramBase/sramSize`+第 11 个 scratchpad，源 md5 `0793e137→d626c3f5`）⇒ 地址图断言红，`cp`+md5 还原（`0793e137`）重 elaborate 回绿；B mode 入口 `0x2000→0x1000`（`07eb2a4a→740a3886`）⇒ loader 断言红，还原（`07eb2a4a`）回绿；注入后 `git status` 空、树=补丁集。
- 门控：`check-index-blobs`、私有 `check-patch-tree`（0 problem）、`check-component-changelog` rc=0；`make_patch` 二次 0 written/32 unchanged。
**新发现/坑**：① `make_patch.py` 的 ROOT = 运行它的仓库：在私有树导出必须从本任务 worktree 执行（首轮误在主仓写了 9 份补丁，已用 `git diff` 反向应用归零，主仓 `status` 空）；② 证据脚本一度把解码临时文件写在补丁旁，被 `check-patch-tree` 判「非补丁文件」，改为内存解码；③ 64 KiB 后 `SparseTLROM` 仍按资源名走（不回退 `TLROM`）；④ `tests/ee-vast` 固件仍编码旧表基址/旧跳转目标，本件用只读源 + overlay 打包，testcases 迁完后须以 `--hex-out` 对账。
**遗留问题**：待裁定 1–3 照旧挂起（hmon 头区可写性、cfx_power 双区域 `cg6` 描述、64 KiB 索引表/段偏移以 spec 定稿为准）；待裁定 4（umon 基址 `addr[47:42]=0` 与内存窗口重叠）已按任务书数值实现、等主会话口径，未自选。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 编辑 Vast 的 `BankedScratchpadKey` 时首个 `case` 命中 Tiny 段，Tiny 的 SRAM/hmon 从 Seq 被换掉 | ✅已修 | 按原补丁逐行恢复 Tiny 段（256 KiB SRAM `dtsEnabled=true` + 8 KiB hmon `false`），Vast 段按 10 SRAM+PA 重写 | Vast/Tiny elab+Verilator rc=0；Tiny 探针 `SYS_EXIT 0` |
| 从私有树导出补丁时工具 ROOT 落在主仓，误写主仓 `components/chipyard/patches/` 9 份 | ✅已修 | `git diff` 反向应用归零（1915 行），再从本 worktree 重导 | 主仓 `git status` 空；本 worktree 9 份补丁为唯一改动面 |
| `checks.py` 把解码结果写 `*.patch.decoded.tmp` 到补丁目录，`check-patch-tree` 判非补丁文件 rc=2 | ✅已修 | 改为在内存中解码补丁正文（`decode_hex(lines)`），不再落盘 | `check-patch-tree` rc=0、0 problem |
| `checks.py` 的 hex 解码按字符步进、未去空格 ⇒ 每行错位（offset 1 起全错） | ✅已修 | 先 `"".join(line.split())` 再去每 2 字符 | `patch-hex` 断言 PASS（逐字节 64 KiB） |
| `run.sh` 的 `ONLY=static` 与段名 `A` 不匹配 ⇒ 0 项检查也报 PASS | ✅已修 | `run_section` 同时接受字母与段名，空 `ONLY` 才跑全部 | `ONLY=static` 20/20；默认 52/52 |
| `chipyard_make` 的 `make ""` 空目标与 `if` 并列导致语法错误；`elab_vast` 用 `echo $?` 丢状态 | ✅已修 | 函数内改为显式 `if/else` + `return`，调用处取函数退出码 | `bash -n` 通过；B/D 段真实 rc=0 |
| `+loadmem` 改为多窗口后，`WumingSemi` 仍是单窗口，Vast 三个 mode SRAM 无法共用一个范围 | ⏸延后 | 取可装载窗口的**包围区间**作为 semihosting 读取范围（实际可达性由 TileLink 图判定），未改 semi 的 DPI 签名 | 探针 console/SYS_EXIT 块均在 hmon SRAM 内、读取成功；README 已注明 |
| 64 KiB 布局下固件 `rom_validate_table` 仍从 ROM 基址读索引表，而 power 必须位于偏移 0 | ✅已修 | 证据脚本在只读源的**临时副本**上把表基址改 `BOOTROM_BASE+0xE000`、把 RTL 跳转目标改 `0x0fff_0000_2000`；源文件不改 | 启动链跑通（power→hmon→探针）、表校验通过；README/changelog 记录迁移待办 |
| Vast 的 hmon/smon 载荷位于 0x2800/0x4420、表在 0xE000，`build_step5_bootrom.py`（4 MiB）尚不能产出该布局 | ✅已修 | 证据脚本自带 64 KiB 打包器（`build_vast_rom_64k.py`）并从同一固件源重出 hex | fresh 镜像与入库 hex 逐字节相同；`rom-layout` 断言 PASS |
| `WumingVastAddressMap` 删除 `sramBase/sramSize/appEntry` 后，`WumingCore`/`WumingTile` 仍引用旧字段 | ✅已修 | `WumingCore` 的 CFXMEM 窗口表改由 10 SRAM+loadWindows+BootROM 构造；`WumingTile` 用 `loadWindows/loadReadOnly` 构造 loader 与 semi 范围 | Vast/Tiny 均 elab+编译；地址图与 loader 表断言 PASS |

#### 第 1 轮 reviewer 验收

**重跑**（仓库根执行运行期证据目录内的 `run.sh`，2026-11-30，以下全为 reviewer 本人终端输出）：
- 全量（A–D 四段）：`======== run.sh: PASS (52 passed, 0 failed)`，退出码 0；分段 20/9/7/16 与完成区一致。
- `ONLY=static` 基线 `PASS (20 passed, 0 failed)` rc=0；两次注入还原后复跑同为 20/20 rc=0。
- 重建：`build WumingVastConfig: 330 s (make verilog rc=0, make rc=0)`、`build WumingTinyConfig: 94 s (…rc=0)`；四份 elab+sim 日志 `^%Error` 计数**均 0**（不只查 elab）；sim md5 `98cb01af4a8d00bf…`/`4ab0e20831b71fc5…` 与完成区前缀一致。
- 门控（本人直跑）：`check-index-blobs` rc=0（359 new-file OK）、`check-component-changelog` rc=0（11 文件×4 断言=44 项 PASS）、`check-patch-tree`（私有源根）rc=0 且 problem=0；`make check-module COMPONENT=chipyard` rc=2 —— `module_gates.toml` 明写 chipyard `gates=[]` 拒绝空跑，非静默绿。
- 探针（读原始输出）：Vast `verify: 48/48 word(s) byte-identical (382 B)` + `SYS_EXIT … -> host exit status 0` + console `hmon mode-SRAM probe OK`；Tiny `39/39 (306 B)` + `Tiny main-SRAM probe OK`。
- 拒绝四条（本人重跑）均 rc=1：`0xffffff002000`/`0xffffff010100` 报 not a fixed entry 并列出 3 个允许入口；PT_LOAD 落 ptw SRAM / BootROM 报 read-only 窗口；四份输出 `grep -l Tiny` 全部无命中（报错不含机型名）。
- **本人自造跨窗口反例**：把探针 PT_LOAD 改成 `0x0fff00002000+0x20000`（越 64 KiB hmon 窗）、`0x03ff00008000+0x10000`（越 umon 窗）各跑一次 ⇒ 均 rc=1，报 `is not inside any loadable window (…)`。
- **本人独立注入 2 次（`cp`+md5，均真红）**：① 改交付补丁 `DadaoConfigs.scala.patch` 的 `bootROMSize 0x10000→0x20000` ⇒ rc=1（`check-index-blobs` rc=1、`check-patch-tree` rc=2 / 3 problem）；② 改私有源树同名常量 ⇒ rc=1（`WumingVastAddressMap BootROM = 64 KiB expected=1 actual=0`）。
- 还原：md5 回 `94b48fae220ff14b…`/`0793e137266a83a3…`，私有树 `git status` 空，`ONLY=static` 复跑 20/20 rc=0；工作树前后两次 `git status -uall` 快照逐行相同。

**约束核验**：变更面 12 项 = 完成区声明（README + changelog + 9 份补丁 + 本任务书），逐行对账一致；未触 `spec/`、`contracts/`、`tests/**`、`tools/testcases/**`、根 `Makefile`；无新 commit（HEAD 仍为派单提交）；完成区 15 行 ≤30，任务书全文无运行期路径（构建树/临时目录/家目录）；术语无「银行」；`check-knowledge-refs` rc=0（0 具体运行期引用）。
**几何逐条**：PA `0–40000000`、ROM `ffffffff0000 + 0x10000`（复位=起始）、10 SRAM 基址/尺寸全对（`03ff/0bff/0fff` 各 64 KiB，`13ff/17ff/3fff/83ff/f7ff/fbff/ffff` 各 8 KiB）；`WumingVastAddressMap` 内 `sramBase/sramSize/appEntry` grep=0，全仓无 `kaiwu-vast-sram` 活代码（仅注释/README/changelog 历史提及）。
**loader 多窗口**：`N_LOAD=3`、`N_RO=8`、`PA (0,1GiB)`、未用槽为 0；四条规则（入口必等 / 整段落一窗 / 禁碰只读 / elaboration require）各有可达 FAIL，上列反例逐条证实。Tiny 窗口与入口仍 `ffffff000000 + 0x40000 entry ffffff002000`（回归面数值不变）。
**BootROM 64 KiB 内部布局**：① 只落在 hex 补丁/打包脚本与 README/changelog，`spec/` 本任务零变更；② 完成区在「遗留问题」引待裁定 3（索引表/段偏移以 spec 定稿为准）；③ 与 `m20-testcases-028` 自洽——028「接口规范」的 mode SRAM 布局（入口 `+0x2000`、栈 `+0xC000`、`SP=base+0x10000`、签名 `+0x1000`）与本件探针一致，028「待裁定 1」与本件同源，可被 028 复用。

**findings（非阻断，交 architect 收尾）**：
1. `run.sh` 的 `private tree equals the patch set` 断言 `grep -o … | head -1` 命中的是子模块 `chipyard/generators/testchipip` 那一行，顶层 `chipyard` 脏时该断言仍 PASS（注入②实测：`apply-series` 已打印 `worktree is dirty; refusing` 而该条仍绿）；同段 `check-patch-tree` ⑥/⑨ 兜底故整体仍红。建议改断言 `apply_series.py` 退出码 + 顶层 label 行。
2. 完成区「注入 B」md5 与实测不符：记 `94069251→a45a4d63`，实测 `07eb2a4a→740a3886`（注入 A 三态 `0793e137→d626c3f5→0793e137` 完全一致，红/绿行为均复现）。
3. README「地址图（Vast 物理半边）」段仍写 PA RAM `[0, 2 GiB)`，与新几何 1 GiB 矛盾。
4. 64 KiB ROM 布局建议在完成区「验收结果·镜像」行就地标注「实现选择、待 `spec/Kaiwu §6.1` 裁定」；`m20-testcases-028` 执行时须产出同偏移（power@0 / hmon@0x2800 / smon@0x4420 / 表@0xE000），否则「迁完后 `--hex-out` 对账字节相同」会失败。
5. `WumingSemi` 仍单窗口（取三 mode SRAM 包围区间 `[0x03ff_0000_0000, 0x0fff_0001_0000)`），engineer 已自审登记「延后」并写入 README —— 按现口径放行，待 spec 装载语义定稿。
**未独立复跑（采信）**：完成区「`make_patch` 二次 0 written/32 unchanged」——复跑会重写交付补丁，风险大于收益。
**判决：Accepted** —— 52/52 全量重跑通过、几何/多窗口/只读/入口逐条核验、两机重建 rc=0 且 `%Error`=0、三门控 rc=0、本人两次注入真红且还原回绿、变更面与声明一致；5 条 finding 均为文档/脚本健壮性问题，不构成阻断。

#### architect 收尾（F1–F5 处置 + 文件集审核 + 提交）

- 档位：正常提交（reviewer 判决 Accepted，非阻断 finding 全部就地处置）。
- F1：`run.sh`「private tree equals the patch set」断言由 `grep -o … | head -1`（误命中子模块 testchipip 行）改为「`apply_series.py` 退出码 + 顶层 `chipyard` label 行」；自测（私有树）——顶层脏 ⇒ rc=1 且 label 行缺（红），`cp`+md5 还原 ⇒ rc=0 且 label 行现（绿）。`run.sh` 属运行期证据（不提交）。
- F2：完成区「注入 B」md5 按实测改 `07eb2a4a→740a3886`（原误记 `94069251→a45a4d63`）。
- F3：README「地址图（Vast 物理半边）」PA RAM `[0, 2 GiB)` → `[0, 1 GiB)`（两处）；其余 2 GiB/4 MiB 仅「4 MiB BootROM（历史）」段与「`4*1024*1024 → 64*1024`」变更描述，非残留，保留。
- F4：完成区「验收结果·镜像」行就地标「**此 64 KiB ROM 内部布局为实现选择、待 `spec/Kaiwu §6.1` 裁定**」。
- F5：README「核内窗口判定」段补明 `WumingSemi` 单窗口包围区间为「**延后**」（未按三 mode SRAM 拆多窗口 DPI），不改实现。
- 文件集对账：变更面 12 项 = 9 补丁 + README + changelog + 本任务书，与完成区「修改文件」声明逐项一致；未触 `spec/`、`contracts/`、`tests/**`、`tools/testcases/**`、根 `Makefile`。门控复跑 rc：`check-index-blobs`=0、`check-component-changelog`=0、私有 `check-patch-tree`=0（466 patches OK）、`check-knowledge-refs`=0。
