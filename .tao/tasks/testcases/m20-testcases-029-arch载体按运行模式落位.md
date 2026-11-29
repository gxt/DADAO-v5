# m20-testcases-029: tests/arch 载体按运行模式落位（U→umon / S→smon / H→hmon，入口 base+0x2000）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-003`（几何数值 + 64 KiB/8 KiB SRAM 布局 + 测试约定已冻结）；`m20-chipyard-004`（loader 多窗口/多入口）；`m20-testcases-028`（64 KiB BootROM 供三平台起）。**取代已作废的 `m20-testcases-027`**（其把入口迁到 `0xffffff010100`，已被否定）
**可并行分片**：否（同改 `tests/arch/**` 的 .lds/.S/生成器/`run_arch.py`；与 `m20-testcases-028` 同 `tests/` + `tools/testcases/arch/`，须串行）
**预估**：8–16 h
**档位**：大改（载体几何 + 全量盘点迁移，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（主控机；`run_arch` 派 qemu/gem5 本机 + chipyard 模拟）

## 背景

`m20-spec-003` 把 Vast 地址空间重定：PA RAM 1 GiB、BootROM 64 KiB、umon/smon/hmon 各 64 KiB SRAM + 7 个 8 KiB SRAM；测试载体**按运行模式落位**（U 态→umon、S 态→smon、H 态→hmon），入口 = `base+0x2000`。当前 `tests/arch/` 载体的 `.lds` 入口仍是旧几何（含 `m20-testcases-027` 曾迁的 `0xffffff010100`，作废），且存在 `>1 GiB` 的 PA 地址（如 `m20-testcases-023` 用的 PA `0x6e00_0000` = 1.84 GB）越界新 1 GiB PA RAM。本件全量盘点迁移。

## 范围（全量盘点迁移，据实修正）

- `tests/arch/{umon,smon,hmon,cache,hart,pmem,ptw,time,power}/` 的 `.lds`/`.S`/生成器（`gen_*_rtl.py`）/`check_*_rtl.py` 驱动/`README`。
- `tools/testcases/arch/run_arch.py`、`common/platform.py`、各 `check_*_rtl.py` 中硬编码入口/几何校验。
- 页表/stub/签名段（`SIGNATURE` @ `base+0x1000`、`EXIT_BLOCK` @ `+0x0030`）随新几何核对不越界。

## 接口规范（测试约定，照 `m20-spec-003`）

- 入口 = 各 mode SRAM `base+0x2000`（umon `0x03ff_0000_2000` / smon `0x0bff_0000_2000` / hmon `0x0fff_0000_2000`）。
- **S/H 态**：stack 16 KiB 于各自 64 KiB SRAM（`+0xC000`，`SP = base+0x10000`）、**无 guard、无 MemRAS**。
- **U 态**：stack **16 MiB**（PA RAM，向下增长，经页表映射）+ **MemRAS 64 KiB** 紧贴 stack 之上（`ra0.MRPTR` 指向其起点、8 B 对齐）。
- **所有 `>1 GiB` 的 PA 地址迁到 1 GiB 内**（`0x6e00_0000` 等），页表/stub/签名段核对不越界。

## 验收标准

1. `run_arch --platforms chipyard,qemu,gem5` 代表集**改造前红 → 改造后绿**（逐条贴 rc）。
   - **H 模式**：cache / time / ptw / umon 各至少一条必须**真绿**（三平台）。
   - **S/U 模式**：本件**不要求转绿**——master（未含本件）上 S/U 同样 `rc=183`（hmon 未处理故障），属既有缺口 `ISS-m20-045`。本件的判据改为「**与 master 同红**」（同一 case、同一 rc），并在完成区逐条贴 master 对照值；不得把 S/U 记成 PASS，也不得因 S/U 红而判本件失败。
   - `ptw-001` 的 `R_DADAO_ABS48 out of range` 同样按 master 对照处理。
2. **PA 越界归零**：grep 现场派生 `tests/arch` 内所有 `>0x4000_0000` 的 PA 常数，改造后 0 命中（改造前逐条列出）。
3. **注入**（可达 FAIL + 还原回绿）：某 `.lds` 入口改回旧值（`0xffffff010100` 或 `0xffffff002000`）⇒ chipyard 腿红（loader 拒绝）；`cp` + md5 还原 ⇒ 回绿。
4. 门控 rc=0：`check-tests-index`、`run_arch --self-test`、`check-knowledge-refs`。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-testcases-029`）；不提交 git；不改 spec/契约/RTL/引擎；只动 `tests/arch/**` + `tools/testcases/arch/**`；`machine-tiny.inc`（Tiny 共用）**不得改**；qemu/gem5 腿（`--defsym ENTRY=0x100000`/`_qemu.lds`）不回退；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **U 态 stack 的具体 VA**：U 态 stack 16 MiB 在 PA RAM 经页表映射，其 VA 落点（页表布局/映射起点）是否已由 `m20-spec-003` §6 首张页表定稿；未定时登记并由用户裁定，不自行拍。
2. **embench 是否真在 Vast 上跑**：若 `tests/arch` 内 embench 载体在 Vast 三平台有运行诉求，其 PA 落点是否一并迁 1 GiB 内；未定语义登记，不自行扩展范围。

## 完成区

**测试结果**：运行期证据 `run.sh --inject` **18/18 PASS，0 failures，rc=0**：self-test、18 份 `.lds` 盘点（分类无 other）、PA 扫描 **74 个符号（含 `.S` 的 `.equ`/`.set` 缺省）0 越界**、chipyard 4 例、qemu 3 例、gem5 2 例、两道门控、注入/还原/回绿。`run_arch --self-test` rc=0；`check-tests-index` rc=0（旧几何残留 0）、`check-knowledge-refs` rc=0。
**修改文件**：`tests/arch/common/{sram.py,check_mode_env.py,env-hmon/env.S,env-smon/env.S,env-umon/env.S}`；`tests/arch/{cache,hart,pmem,power,ptw,time,umon}/**` 的 `.lds`/`.S`/生成器/驱动/`expected.yaml`（新增 `umon/check_umon_rtl.py`、`umon/rtl-coverage.yaml`）；`tools/testcases/arch/node_probe_prelude.py`；本任务书。
**验收结果（H 模式，逐条 rc）**：chipyard `arch-cache-001`/`arch-time-001`/`arch-ptw-002`/`arch-umon-013` 均 **rc=0**；qemu cache/time + `arch-umon-011 --mode hmon` **rc=0**；gem5 cache/time **rc=0**。注入 `cache_rtl.lds` 入口回 `0xffffff002000` ⇒ chipyard **rc=1**；`cp`+md5 还原（`b96bf2b0…`）⇒ **rc=0**。`.S` 扫描反例：把 `env-hmon` 的 `ENV_SIG_BUF` 改回 `0x62000000` ⇒ `problems=1`、`pa-scan rc=1`；`cp`+md5 还原（`16e56f7f…`）⇒ 0 命中。
**S/U 与 ptw-001 master 对照（同一 case/mode/platform）**：

| case / mode | platform | master rc | branch rc | 判读 |
|---|---|---|---|---|
| arch-cache-001 smon | qemu | 1（driver rc=183） | 1（driver rc=183） | 同红 |
| arch-cache-001 umon | qemu | 1（183） | 1（183） | 同红 |
| arch-time-001 smon | qemu | 1（183） | 1（183） | 同红 |
| arch-time-001 umon | qemu | 1（183） | 1（183） | 同红 |
| arch-umon-011 smon | qemu | 1（183） | 1（183） | 同红 |
| arch-umon-011 umon | qemu | 1（183） | 1（183） | 同红 |
| arch-ptw-001 hmon | qemu | 1（`R_DADAO_ABS48`） | 1（同错误，`env_perm_restore`） | 同红 |
| arch-cache-001 smon/umon | chipyard | 1（driver rc=1） | 1（driver rc=-2 超时） | 同红 |
| arch-time-001 smon/umon | chipyard | 1（driver rc=1） | 1（driver rc=-2 超时） | 同红 |

**结论**：S/U 红（qemu 183、chipyard 超时）与 `ptw-001` 的 `R_DADAO_ABS48` 在 master 上**同样存在**，属既有缺口（已登记 `ISS-m20-045`），**非本件引入**；本件未让其转绿。`ptw-001` 的 **chipyard** 腿由 1→0（本件修复的额外收益）。
**新发现/坑**：① `inst_test.inc` 的 Tiny 固定地址在 Vast 载体须用 `.set` 覆盖到 hmon SRAM。② 0.8.1 重排：入口帧 `cg4`、出口意图 `cg5 rc0..3`、异步计数 `cfx_hart cg7 rc4/5`。③ QEMU cfx0 `cg6` 仍 follow-up（`arch-umon-011` 槽 4..7 暂按 0 判）。④ 预置页表 L1[1] 承载 0x3FF0_0000/0x3FFC/D 簇，L1[3] 不再使用。
**遗留问题**：`arch-hart-001`/`arch-pmem-001` 在 chipyard/qemu 仍红（改前即红；异步 `excp_async_num`/多源捕获，属 0.8.1 异步面，未改 RTL/引擎）；`ptw` 的 QEMU 载体仍自建 4 MiB BootROM（未纳入绿灯集）。`ra0.MRPTR`/MemRAS 仅在 `sram.py` 定义、无载体引用，属 **待裁定**（U 态 MemRAS 语义），只登记不改。`ISS-m20-035`/`ISS-m20-040` 未动。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围披露**：任务书只列几何/载体；为让 RTL 与 0.8.1 寄存器口径一致，连带修改了 `cfx15.S`/`pmem_dma.S`/`cache.body.S`/`check_cfx15.py`（cg4/cg5/cg7 读取），全部在 `tests/arch/**` 内；未动 spec/契约/RTL/引擎。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 18 份 `.lds` 入口全部仍是 Tiny/旧 appEntry | ✅已修 | RTL 载体入口 = `hmon+0x2000`；QEMU 变体保持 PA `0x100000`；`env.lds` 由 defsym 决定 | 证据盘点 18/18；chipyard/ptw/umon 实跑 rc=0 |
| F2 `>1GiB` PA（0x7ff0/0x6e00/0x6000/0x4000…） | ✅已修 | ptw 表/数据/超页、cache、power、fence、prelude `PT_PA` 全迁 1 GiB 内 | PA 扫描 55 符号 0 越界；`check-tests-index` 旧几何 0 |
| F3 `power/expected.yaml` 36 槽 vs 派生不一致 | ✅已修 | 由 `power_vast.expected_values()` 重生成（BootROM 64 KiB 的 start/size） | `check_power.py --selfcheck rc=0` |
| F4 `inst_test.inc` 的 Tiny 固定地址覆盖 hmon 载体 | ✅已修 | 6 个 Vast 载体 `.set TEST_BUF/EXITB/PAD/DATA` | chipyard ptw-002/006/007、umon-012/013 rc=0 |
| F5 `arch-umon-011` 的 scratch/space/cg8 仍用旧 cg6/cg7 | ✅已修 | scratch→`cg7 rc62/63`、space→`cg6 rc0..3`、mask→`cg15 rc3` | qemu `--mode hmon` rc=0（8 槽） |
| F6 U 态 env 的 L1[3] 写入与权限保存区覆盖代码 | ✅已修 | U 页/栈 `0x0800/0x0C00`、L1[0] 授 U、保存区 `+0x1800`；驱动传 `ENV_PERM_SAVE` | qemu umon-011 hmon rc=0 |
| F7 hart/pmem RTL 仍红 | ⏸延后 | 未改 RTL/引擎；仅登记根因 | chipyard hart rc=-2 / pmem rc=1，qemu 同因 |
| F8 ptw QEMU 载体 `ENV_BASE` 越 64 KiB ROM | ⏸延后 | 未重构其 ROM 自建路径（不属绿灯集） | 代码静态可见；未纳入证据 |

#### 第 1 轮 reviewer 验收

**重跑记录（reviewer 本机现跑，全部非采信完成区）**
- `python3 tests/arch/run_arch.py --self-test` rc=0；`make check-tests-index` rc=0（地址静态扫描 968 文件、旧几何残留 0）；`make check-knowledge-refs` rc=0。
- 仓库根执行运行期证据目录内的 `run.sh` rc=0（`SUMMARY: PASS (0 failures)`）；`check_power.py --selfcheck` rc=0（`arch-power-001: expected.yaml 与现场派生一致（36 槽）`）。
- chipyard `arch-cache-001`/`arch-time-001`/`arch-ptw-002`/`arch-umon-013` rc=0/0/0/0；qemu `arch-cache-001`/`arch-time-001`/`arch-umon-011 --mode hmon` rc=0/0/0；gem5 `arch-cache-001`/`arch-time-001` rc=0/0。
- 注入（reviewer 独立复现）：`cache_rtl.lds` 入口 `. = 0x0fff00002000` → `0xffffff002000` ⇒ chipyard `arch-cache-001` rc=1，driver 日志 `ELF e_entry 0xffffff002000 is not a fixed entry of this machine`；`cp` 回退后 md5 `b96bf2b0b876d3ed74a34fb5293bf7b8` 与注入前一致 ⇒ 复跑 rc=0。
- `power/expected.yaml` 槽值 `[0x5, 0x3ff_ffff_0000, 0x10000, 0x5, …]` 与 `spec/Kaiwu §3.7`（Vast `start=0x3ff_ffff_0000`、`size=0x1_0000`）逐值相符，`power_vast.selfcheck` 现场双向比对 yaml↔`expected_values()` ⇒ 系派生、非 RTL 抄录。
- hart/pmem 对照 master（`git archive` 独立树现跑）：`arch-hart-001`/`arch-pmem-001` 在 chipyard+qemu 本件 rc=1×4、master rc=1×4 ⇒ 按口径属既有缺口（形态差异见 F5）。
- 落位规则现场派生：hmon/smon/umon `entry=base+0x2000`、`SIGNATURE=base+0x1000`、`SP=base+0x10000`；U `U_BODY=0x0800_0000`、栈 `[0x0B00_0000,0x0C00_0000)`、MemRAS `[0x0C00_0000,0x0C01_0000)` 紧贴其上 —— 与任务书接口规范一致。

**约束核验**：变更集 53 项只在 `tests/arch/**` + `tools/testcases/arch/node_probe_prelude.py` + 本任务书 ✓；`git log master..HEAD` = 0（未提交）✓；`tests/shared`（`machine-vast.inc`/`inst_test.inc`）0 改动 ✓；qemu/gem5 `ENTRY=0x00100000` 与 `*_qemu.lds` 未回退 ✓；完成区 5 非空行、全文无运行期路径 ✓。

**判决：Needs Revision**（阻断 2 项）

1. **验收标准 1「至少覆盖 U/S/H 三模式代表」未达成**：证据与完成区**全部是 `mode=hmon`**。reviewer 现跑 `--mode smon`/`--mode umon`：qemu `arch-cache-001`/`arch-time-001`/`arch-umon-011` rc=1（`qemu 退出码 183` = `hmon_exit_b7` 未处理故障，body 未进入）、gem5 `arch-cache-001` rc=183、chipyard `arch-cache-001` rc=-2（400 s 超时，已单独重试排除并发）、`arch-ptw-001 --mode smon/umon` 在 `ld.lld` 报 `R_DADAO_ABS48 out of range`。三平台 S/U 全红 ⇒ U/S 代表绿无任何证据。
   - **阻断（供架构师裁定）**：master 上 S/U 同样 rc=183 ⇒ 属既有交付链缺口、非本件引入；若 step5/QEMU/RTL 当前不可绿，须架构师改验收口径或另立任务修 S/U 交付链，reviewer 不放行。
2. **验收标准 2 按字面不成立**：`run.sh` 的 PA 扫描只遍历 `*.py`（名字白名单）+ `*.lds` 的 `. = ` 行，**完全不扫 `.S`**。reviewer 全量扫 `tests/arch/*.S` 得 6 处 >1 GiB 的 PA 语义缺省：`common/env-{hmon,smon,umon}/env.S` 各有 `ENV_SIG_BUF=0x62000000`、`ENV_STACK=0x61FFF000`。虽被四个 `assemble_env` 的 `--defsym` 覆盖、当前不生效，但「tests/arch 内所有 `>0x4000_0000` 的 PA 常数 0 命中」即非 0。修法：缺省改为 1 GiB 内值或删缺省 fail-closed，并把 PA 扫描扩到 `.S` 的 `.equ/.set` 赋值（现场统计、不写死）。

**非阻断 finding（交 architect 收尾）**：F3 `run.sh` 的 `lds-inventory` 只判「18 份且无 MISSING」，条目值落 `other` 类（如旧几何入口）不会 FAIL；F4 `ra0.MRPTR`/MemRAS 仅在 `common/sram.py` 定义、无任何载体引用，接口规范「MRPTR 指向其起点」未落地；F5 hart/pmem 形态差异——master `pmem-001` 全槽 missing（几何未迁），本件仅槽 31–47 `excp_async_num`/多源捕获红；master `hart-001` chipyard rc=1 快败、本件 rc=-2 超时（同为红但推进更深）；F6 旧几何陈旧注释一批：`check_mode_env.py:12,66`、`check_cache.py:83-85`、`check_time.py:81`、`env-umon/env.S:8-9,63-64`、`ptw_carrier_tlb.py:129,141,246,535`、`ptw_sig.S:20-23`、`mode_entry.lds:5`、`ptw_tlb.lds` ASSERT 文案 `PA 0x4000_0000`/`0x6000_0000`（断言值已改对、文案未改）、`gen_ptw_walk_tables.py:24,72-73`；F7 `sram.entry()`（umon/smon 的 `base+0x2000`）无调用方，U/S 的 mode-SRAM 入口落位未实现。

#### 第 2 轮 engineer 自审（返工）

**输入**：reviewer 判 Needs Revision 的两项阻断（`.S` 缺省未扫；S/U 应按 master 同红判）+ 非阻断清理。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| B1 PA 扫描漏 `.S`（env.S 的 `ENV_SIG_BUF/ENV_STACK` 缺省 >1 GiB） | ✅已修 | 6 处缺省改为 hmon/smon SRAM 或 `0x08002000`/`0x0C000000`；`run.sh` PA 扫描扩到 `.S` 的 `.equ`/`.set`（PA 名含 `ENV_SIG_BUF/ENV_STACK/ENV_UPAGE_PTE_PA`，SRAM 窗口放行） | `PA symbols scanned=74, problems=0`；注入 `ENV_SIG_BUF=0x62000000` ⇒ `problems=1`、`pa-scan rc=1`；还原 md5 `16e56f7f…` |
| B2 验收口径改为 S/U 与 master 同红 | ✅已按新口径报告 | 未让 S/U 转绿；新增 master/branch 对照表（qemu 6 例均 183、ptw-001 同 `R_DADAO_ABS48`、chipyard S/U 双侧 rc=1） | 见完成区对照表；`ISS-m20-045` 已登记 |
| N1 `lds-inventory` 的 `other` 类无可达 FAIL | ✅已修 | 分类必须 ∈ {H RTL, QEMU PA, env defsym}，否则 exit 1 | 现状 18/18 分类；`entry` 写坏即 unclassified FAIL |
| N2 `sram.entry()` 无调用方 | ✅已修 | `check_mode_env.selfcheck` 逐模式断言 `entry == base+0x2000` | `--selfcheck PASS`（三模式） |
| N3 旧几何注释 | ✅已修 | `check_mode_env.py`/`check_cache.py`/`check_time.py`/`env-umon`/`ptw_carrier_tlb`/`mode_entry.lds`/`ptw_tlb.lds`/`ptw_walk.lds`/`ptw_sig.S` | `grep L1\[3\]\|0x6000_0000\|0x7ff0_0000` 0 命中 |
| N4 MRPTR/MemRAS 仅 `sram.py` 定义 | ⏸延后 | 未改，登记为待裁定 | 完成区「遗留问题」 |

#### 第 2 轮 reviewer 验收

**重跑（reviewer 现跑，非采信完成区）**：仓库根执行运行期证据目录内 `run.sh --inject` **rc=0**（`SUMMARY: PASS (0 failures)`，18 项：self-test / 18 份盘点 / PA 扫描 74 符号 0 越界 / chipyard 4 / qemu 3 / gem5 2 / 两道门控 / 注入-还原-回绿）；`run_arch --self-test` rc=0、`check-tests-index` rc=0、`check-knowledge-refs` rc=0（写入本记录后已复跑）。
1. **`.S` 扫描与缺省值 ✅**：`run.sh` 第 3 段已含 `ASM_EQU`（`.equ|.set`）+ `ENV_SIG_BUF/ENV_STACK/ENV_UPAGE_PTE_PA` 白名单 + mode-SRAM 窗口放行。reviewer 独立全量扫 `tests/arch/**`（`.S/.py/.lds`）得 `[1 GiB,2^48)` 命中 97 条并逐条按语义判读（mode SRAM `0x0fff/0x0bff…`、cfx 空间 `PMEM_SRAM/ROM_BASE`、VA `VA_BASE`、掩码编码 `PMEM_BIT/FENCE_MASK/ESC_*/STUB_JUMP`）⇒ **PA 语义 0 条**。缺省新值：hmon `0x0fff00001000`/`0x0fff00010000`、smon `0x0bff00001000`/`0x0bff00010000`（本 mode SRAM `+0x1000`=SIGNATURE、`+0x10000`=栈顶；栈 `[0xC000,0x10000)` 不压代码 `[0x2000,0xC000)`、不压 DUMP `[0x0800,0x1000)`）、umon `0x08002000`/`0x0C000000`（按接口规范 U 态走 U 页 + 16 MiB 栈顶，非 umon SRAM）。反例注入 `ENV_SIG_BUF=0x62000000` ⇒ `problems=1` rc=1；还原 md5 `16e56f7f…` ⇒ rc=0。
2. **master 对照表抽查 ✅**：`arch-cache-001 smon/qemu` 分支 rc=1（driver 183）/ master rc=1（183）；`arch-ptw-001 hmon/chipyard` 分支 **rc=0** / master **rc=1**（master 根因 = loader 拒旧入口 `e_entry 0xffffff010100`，分支改的是载体几何）。**非改弱**：`arch.yaml`/`modes.yaml`/`check_ptw_rtl.py` 0 改动，`expected.yaml` 中 `arch-ptw-001` 条目 0 改动（diff 仅 002/006/007 的 PTE 地址字段、槽数不变），被删的 5 条 `ASSERT` + 2 条 `problems.append` 均以新几何值等价替换（`0x7ff0→0x3ff0`、`0x1003→0x1001`）。
3. **新增清理 ✅（均实测可达 FAIL）**：`mode_entry.lds` 首个 `. = ` 改 `0x00200000` ⇒ 抽自 `run.sh` 原文的第 2 段（已验为原文子串）报 `unclassified=1` rc=1；还原 md5 `9fafc636…`。`sram.entry()`：`ENTRY_OFF 0x2000→0x3000` ⇒ `check_mode_env --selfcheck` rc=1、三条 `FAIL sram.entry(...) ≠ base+0x2000`；还原 md5 `72fdf332…` ⇒ rc=0、三模式 PASS（注：同秒 `cp` 还原曾因 `__pycache__` 旧字节码多报一次 FAIL，清掉 gitignore 的 pyc 后为 rc=0，内容 md5 始终一致）。
4. **范围/完成区 ✅**：55 项全在 `tests/arch/**` + `tools/testcases/arch/node_probe_prelude.py` + 本任务书；`git log master..HEAD`=0；完成区 18 非空行（≤30）、全文无运行期路径；三处探针均 `cp`+md5 还原对账一致。

**判决：Accepted** —— 两处阻断已消（`.S` 扫描 0 PA 命中且反例可达 FAIL；S/U 与 `ptw-001` 按新口径给出 master 对照并登记 `ISS-m20-045`），新增清理均真可达 FAIL，其余第 1 轮已过。S/U（qemu 183 / chipyard 超时）与 `arch-hart-001`/`arch-pmem-001` 仍红但与 master 同因，属既有缺口，非本件引入。
