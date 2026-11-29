# m20-testcases-027: 【作废】arch lds 入口迁移（目标地址 0xffffff010100 已被否定）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无硬前置（`m20-testcases-022` 已迁 `ptw/ptw_sig.lds`，为本件参照）；与
`m20-testcases-024/025/026`（S1/S2/S3）同改 `tests/arch/` 目录，串行，建议本件前置（见「依赖关系」）
**可并行分片**：否（同改 `tests/arch/{cache,hart,pmem,power,ptw,time,umon}/` 的 .lds/.S/生成器/README，
可能改 `run_arch.py`；与 S1/S2/S3 同目录、共享写者）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：作废
**作废说明（2026-11-29）**：本件把 `.lds` 入口迁到 `0xffffff010100`，该地址已被用户否定（`addr[47:42]=0x3F` 落 cfxha 63、Vast 无此空间），且 Vast 地址空间已重定（PA RAM 1 GiB、BootROM 64 KiB、umon/smon/hmon 各 64 KiB SRAM）。本件**不派单**，由 `m20-testcases-029`（按运行模式落位到 umon/smon/hmon 的 `base+0x2000`）取代；`ISS-m20-036` 的根因也改为 RTL loader 的旧常量化（见 `m20-chipyard-004`）。
**执行环境**：本地

## 背景

`ISS-m20-036`：chipyard 的 `WumingLoadMem` loader 要求 ELF `e_entry` **等于**固定应用入口
`0xffffff010100`（= `WumingVastAddressMap.appEntry` = `WumingVastConfig.loadMemEntry`，见
`.work/source/chipyard/.../DadaoConfigs.scala` 与 `WumingLoadMem.scala` 的 `ENTRY` 参数）。当前
`tests/arch/*/*.lds` 里除 `ptw/ptw_sig.lds`（`m20-testcases-022` 已迁）外，入口仍是
`0xffffff002000`（Tiny 的 `MAIN_SRAM_BASE+0x2000`），导致 `run_arch --platforms chipyard` 全腿
报 `[WumingLoadMem] ERROR: ELF e_entry 0xffffff002000 is not the fixed Tiny entry 0xffffff010100`
（rc=1）⇒ **arch 的 RTL（chipyard）腿整体基线红**。

入口值有**三套**，勿混（本件只动「Vast RTL」这一条）：

- Tiny RTL / `tests/inst` / `tests/ee-tiny`：`ENTRY = 0xffffff002000`（`tests/shared/asm/machine-tiny.inc`）
- **Vast RTL（chipyard `WumingVastConfig`）**：`appEntry = 0xffffff010100`（`DadaoConfigs.scala`，无 .inc 文件，值只在 Scala 源里）
- Vast QEMU/gem5：`ENTRY = 0x100000`（`tests/shared/asm/machine-vast.inc`，`-kernel` flat bin）

`SIGNATURE`（`MAIN_SRAM_BASE+0x1000`）与 `EXIT_BLOCK`（`+0x0030`）两套几何对 Tiny/Vast 相同，**不动**。

## 盘点（现场 grep 派生，不写死）

命令（现场跑、记真实输出）：
```
grep -nE '\. = 0xffffff|ENTRY\(_start\)|\.equ[[:space:]]+ENTRY' tests/arch --include='*.lds' --include='*.S'
grep -rln '\.lds' tests/arch/*/check_*_rtl.py
```
loader 期望值 = `0xffffff010100`。每份 `.lds` 记：当前入口值 + 是否被 RTL 驱动（`check_<cfx_dir>_rtl.py`，经
`common/platform.py:_rtl_driver` 发现）以 `+loadmem=<elf>` 装载。预期分类（需现场复核，据实修正）：

- **需迁（RTL 载体，走 WumingLoadMem）**——6 份 lds：
  - `cache/cache_rtl.lds`（`check_cache_rtl.py`）
  - `hart/cfx15.lds`（`check_hart_rtl.py` / `check_escape_rtl.py`）
  - `pmem/pmem_dma.lds`（`check_pmem_rtl.py`）
  - `time/time_rtl.lds`（`check_time_rtl.py`）
  - `power/power_rtl.lds`（`gen_power_rtl.py` 生成 → `check_power_rtl.py`）
  - `umon/fence_rtl.lds`（`gen_fence_rtl.py` 生成 → `check_fence_rtl.py`）
  - 对应源：`cache_rtl.S` / `cfx15.S` / `pmem_dma.S` / `time_rtl.S` 的 `.equ ENTRY`（部分 `.ifndef` 包裹）与两个生成器。
- **不适用（qemu/gem5-only 载体，非 WumingLoadMem）**——3 份：
  - `hart/cfx15_qemu.lds`、`pmem/pmem_dma_qemu.lds`（`0x00100000` flat bin，`-kernel`）
  - `common/env.lds`（`. = ENTRY`，`--defsym ENTRY=` 现场传入，mode env）
- **需现场裁定（legacy/未接线，RTL 风格入口但无活动 RTL 驱动加载）**——8 份：
  - `cache/cfx5_maint.lds`、`cache/cfx5_regs.lds`、`pmem/pmem.lds`、
    `ptw/ptw_regs.lds`、`ptw/ptw_tlb.lds`、`ptw/ptw_walk.lds`、
    `umon/cfx02_regs.lds`、`umon/mode_entry.lds`
  - 逐份判断：若无 `check_*_rtl.py` 或任何 harness 经 `+loadmem` 装载它 ⇒ 不触发 loader ⇒ **不迁**，仅记录判断依据（驱动名/是否进 `tests/arch.yaml` 索引）；若发现确有装载路径 ⇒ 归入「需迁」。
  - **主会话裁定（2026-11-29）**：这 8 份按**最小改动**处理——只盘点记录，不迁；仅当工程师发现确有 `+loadmem` 装载路径时才归入「需迁」。不为了"风格一致"批量改。

产出盘点表（文件 → 当前入口 → 分类 → 依据），写进完成区。

## 迁移方式（与 ptw_sig 一致）

对每份「需迁」载体（参照 `ptw/ptw_sig.lds`：`.text` 起 `0xffffff010100`，页表段按 `p_paddr` 预置不变，`.S` 无 `ENTRY` 绝对引用）：

1. **lds**：`. = 0xffffff002000` → `. = 0xffffff010100`；入口相对段（`.data`/`.faultpad` 等 `ENTRY+0x…`）同步平移 **`+0xE100`**（= 0xffffff010100 − 0xffffff002000，现场核对）；`SIGNATURE`/`EXIT_BLOCK` 绝对地址不动；页表段 `p_paddr` 不动；末尾 `ASSERT` 的绝对地址常量同步改。
2. **.S**：`.equ ENTRY, 0xffffff002000` → `0xffffff010100`。`.ifndef ENTRY` 包裹的（`cfx15.S`/`pmem_dma.S`）只改默认值，`--defsym ENTRY=` 覆盖路径（qemu/gem5）原样不动；无条件 `.equ`（`cache_rtl.S`，RTL-only）直接改。逐文件核是否有对 `0xffffff002000`/`ENTRY+偏移` 的**运行期绝对引用**需同步（参照 ptw_sig「无 ENTRY 绝对引用」的判断）。
3. **生成器**：power/fence 的 `ENTRY` 来自 `inst_test.inc` → `machine-tiny.inc`（Tiny 几何），**不得改 `machine-tiny.inc`**（`tests/inst`/`ee-tiny` 共用）。在 `gen_power_rtl.py` / `gen_fence_rtl.py` 生成物里按 Vast RTL 入口覆盖（或经 `--defsym ENTRY=0xffffff010100` 传入，先核生成器的汇编命令是否接受 defsym），并同步对应 lds 的 `ASSERT`。现场核生成脚本的 `ENTRY` 来源与覆盖点。
4. **README**：写死 `0xffff_ff00_2000` / `0xffff_ff01_0100` 的表述随迁（`hart/README.md`、`pmem/README.md`、`umon/README.md`、`cache/README.md`、`tests/arch/vast-arch-inventory.md` 相应行）。

## 装载/校验逻辑（必要时）

若 `run_arch.py` / `common/platform.py` / 各 `check_*_rtl.py` 有对入口的硬编码校验需同步才改；否则不动。
实测迁移后若报新错误再据实修，**不预改**。

## 约束

- 不改 spec / 契约 / 引擎 / RTL / Makefile / `tests/arch.yaml` 用例清单（本件不增删 case）。
- 不破坏 qemu/gem5 两腿（它们经 `--defsym ENTRY=0x100000` / `_qemu.lds` 独立装载）。
- 还原纪律：注入/还原一律 `cp` 备份 + md5 对账，禁 `git checkout`/`restore`/`stash`。

## 验收

1. 盘点表齐全（每份 lds 现场入口值 + 分类 + 依据），「需迁」集合与 loader 期望值 `0xffffff010100` 对齐。
2. `run_arch --platforms chipyard` 代表集从 rc=1 转绿：至少覆盖 cache（`arch-cache-001`）、hart（`arch-hart-001`）、
   pmem（`arch-pmem-001`）、umon（fence 承载）各一条；贴改造前后 rc（改造前为 `[WumingLoadMem] ERROR … rc=1`）。
   - 注意：umon 的 RTL 承载文件名是 `check_fence_rtl.py`（非 `check_umon_rtl.py`）；若 `run_arch --cfx 0 --platforms chipyard`
     因缺 `check_umon_rtl.py` 报 PlatformError，则直调 `check_fence_rtl.py --only <case> --sim <WumingVastConfig sim>` 作代表，并在完成区说明。
3. `run_arch --platforms qemu,gem5` 同代表集不回退（rc 不升；改造前后对照）。
4. 门控 rc=0：`check-tests-index`、`run_arch --self-test`、`check-knowledge-refs`。
5. 注入验证（可达 FAIL + 还原回绿）：把某「需迁」lds 入口改回 `0xffffff002000` ⇒ chipyard 腿红（同 `[WumingLoadMem] ERROR`）；
   `cp`+md5 还原 ⇒ 回绿。贴注入/还原三态 md5 与真实输出。
6. 证据：运行期证据目录内固定名 `run.sh`，逐条断言真实命令 + 退出码，禁转述。

## 已知阻塞（绕行）

`ISS-m20-035`（ptw smon/umon 腿 TIMEOUT）不属本件。若回归命中 ptw 的 smon/umon TIMEOUT，绕行并记录；
ptw 入口正确性用 hmon 腿证明即可（`ptw_sig.lds` 已迁，无需再动）。

## 依赖关系（与 S1/S2/S3 的次序）

建议 **本件在 `m20-testcases-024/025/026` 之前跑**（前置串行），理由：
- 本件修的是 arch RTL 腿的**基线红**（`ISS-m20-036`）。024/025/026 新增的 S1/S2/S3 用例若要在 chipyard 上验证，
  必须等入口迁对，否则它们的 chipyard 腿同样 rc=1（loader 拒绝，先于任何签名判据）。
- 文件集重叠：本件改 `tests/arch/{cache,hart,pmem,power,ptw,time,umon}/` 的 .lds/.S/README，024/025/026 改
  `tests/arch.yaml` + `tests/arch/{umon,ptw,hart,pmem}/`，同目录（README 等）写者互斥，须串行；几何迁移先于用例增补是自然顺序。
- 非硬依赖：若某 S 任务只验证 qemu/gem5 腿（不碰 chipyard），内容上与本件无直接冲突，可并行；但因共享 `tests/arch/` 目录，仍须串行，故统一按「本件前置」排期最省返工。

## 历史记录：入口地址前提被否定（工程师 2026-11-29 停止时记）

- `0xffffff010100` 的 `addr[47:42] = 0x3F` 落在 cfxha 63（`cfx_power`）段，而 Vast 的 `power` 分区不设 SRAM（`spec/Kaiwu §1.1`）；该地址仅在 RTL `WumingVastAddressMap` 的非 spec 8 MiB 回归装载窗口内可跑，**不是合法地址**。入口新口径 = 按运行模式落 umon/smon/hmon 的 `base+0x2000`（见 `m20-testcases-029`）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
