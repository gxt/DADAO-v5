# m20-chipyard-004: Vast 地址图重定（PA RAM 1 GiB / BootROM 64 KiB / 10 SRAM / 删 8 MiB 窗口与 appEntry）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-spec-003`（Vast 地址空间重定——几何数值已由用户 2026-11-29 逐条裁定冻结；BootROM 64 KiB 内部布局 §6.1 与装载语义以 spec 定稿为准）。与 `m20-chipyard-002`/`m20-chipyard-003` 同改 `WumingParams.scala.patch`（gewu 参数），需串行
**可并行分片**：否（同改 `DadaoConfigs.scala.patch` + `WumingParams.scala.patch` + `WumingLoadMem.{scala,v,cc}` 三件 + bootrom 资源与 build.sbt 解码，单组件单写者）
**预估**：8–16 h（含 Vast/Tiny 两机 `make verilog` + 重建 + 验证）
**档位**：大改（几何 / 装载契约，复核 ≤60 min）
**状态**：待开始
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

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
