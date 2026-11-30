# m20-testcases-033: 清除残留的旧入口 `0xffffff010100`（Vast 探针与 harness）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-chipyard-004`（已删 `WumingVastAddressMap.appEntry`）、`m20-testcases-029`（arch 载体已按模式落位）、`m20-integ-005`（三方探针已迁 hmon 窗口）
**可并行分片**：否（同改 `tools/chipyard/**` 与 `tests/arch/**`）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 现象

`0xffffff010100` 是 M19 之前 Tiny 的**旧应用入口**，`m20-chipyard-004` 已从 RTL 删除（现入口按运行模式为 `umon/smon/hmon` 的 `base+0x2000`）。但全仓仍有 **15 个文件**引用它：

```
tools/testcases/lib/verify_harness_dump.py
tools/chipyard/cfx/{moderows-vast.lds,m20cfx.lds}
tools/chipyard/excp/{app.lds,prevcfx.lds,causeid.lds,app.S}
tools/chipyard/{icache/vasticache.lds,dcache/vastdcache.lds,swym/swym.lds}
tools/integ/cfx3/{run_probe.py,gen_probe.py}
tests/arch/{hart/check_hart_rtl.py,pmem/check_pmem_rtl.py}
tests/arch/ptw/ptw_sig.lds
```

它们要么把旧值当**链接入口**，要么把它当**期望值**——在新几何下都会失效：轻则 loader 拒绝（`is not a fixed entry of this machine`），重则探针按错地址读签名而**假绿/假红**。

## 目标

1. 逐文件判定用途（链接入口 / 默认参数 / 期望值 / 注释），替换为**当前几何**的量：
   - RTL Vast 载体入口 = 运行模式对应 SRAM 的 `base+0x2000`（H 态默认 hmon `0x0FFF_0000_2000`）；
   - 签名/退出块按该 SRAM 内部布局（`+0x1000` 签名、栈顶 `base+0x10000`）；
   - QEMU/gem5 的 PA 落点按 `machine.yaml`（1 GiB 内）。
2. **不得写死成第二份真源**：优先从 `tools/testcases/lib/machine_profile.py` / `sram.entry()` / `contracts/machine.yaml` 派生；保留字面量时必须注释「派生自 X」。
3. 注释里的历史提及（说明「旧值已废弃」）可保留，但**行为路径一律不留旧值**。

## 验收（逐条贴真实 rc）

1. `grep -rn "ffffff010100\|ffff_ff01_0100" tools/ tests/` 在**行为路径**（非注释）为 0；注释级残留逐条列出并说明；
2. `tools/chipyard/**` 每个用到入口的探针/载体至少跑一条端到端（Vast RTL）⇒ PASS；
3. `tests/arch` 的 `check_hart_rtl.py`/`check_pmem_rtl.py`/`ptw_sig.lds` 相关用例跑通（`run_arch --platforms chipyard` 代表集）；
4. 注入：把某处改回 `0xffffff010100` ⇒ 该探针/用例红（loader 拒绝或槽错位）；`cp`+md5 还原 ⇒ 回绿；
5. `run_arch --self-test`、`check-tests-index`、`check-knowledge-refs` rc=0；`gen_probe --self-check` rc=0；
6. 证据 `run.sh`。

## 约束

独立 worktree（分支 = `m20-testcases-033`）；不提交 git；不改 spec/契约/RTL/引擎；不改 `tests/arch` 的期望值语义（只改载体地址/默认参数）；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：运行期证据目录 `run.sh` 全绿 **29/29**，rc=0（前提 5 / 静态 1 / 探针 2+5+5 / m20cfx 1 / run_arch 3 / 注入 3 / 门控 4）。`check_m20cfx` 端到端 26/27：唯 `time_space0_desc` 期望 0、实际 0x3（新几何 cfx_time 8 KiB SRAM ⇒ exists|SRAM），与旧入口无关。第 2 轮 R1–R4 收尾后复跑 `run.sh` **29/29、rc=0**：`check_moderows` 81/81、`check_vasticache` 12 records、`check_vastdcache` 35 records 均 PASS，注入「红→cp+md5 还原→回绿」3 项、门控 4 项全 PASS。
**修改文件**：任务书列 15 文件中的 13 个（cfx3 两文件见遗留）+ 必要连带 4 个 `.S`（`cfx/{m20cfx,moderows}.S`、`{icache/dcache}/*.S`）+ `excp/check_log.py`、`inst_sweep.py`（大写旧值）+ 本任务书；第 2 轮收尾追加 3 个（R1 `icache/gen_vasticache_tables.py`、R2 `fetch_probe/gen_probe.py`、R3 `tests/arch/pmem/README.md`）。
**验收结果**：
- 行为路径旧入口残留 0；注释级 3 条（`app.S` 历史说明、`verify_harness_dump.py` 历史说明、`inst_test.inc` 迁移记录）；cfx3 3 行按派单保留（R5，见审阅记录）。
- R2 语义核验：旧 `0xFFFF_FF01_8100` = 旧 `ENTRY(0xFFFF_FF01_0100)+0x8000` = 旧 `BUF`（结果缓冲区，`BUF=ENTRY+0x8000` 为 `inst_sweep.py` 定义）；`S.BUF` = 新 `ENTRY(0xFFFF_FF00_2000)+0x8000` = 新结果缓冲区，**语义等价，非巧合**（store 写垃圾制造 stall、无人读）。
- Vast RTL：`check_moderows` 81/81 PASS、`check_vasticache` 12 records PASS、`check_vastdcache` 35 records PASS，三者 `SYS_EXIT` host status 0。
- `arch-ptw-002` chipyard rc=0；`arch-hart-001`（driver 超时）/`arch-pmem-001`（槽 31–47 async 多源捕获）rc=1，与 master 同红（`m20-testcases-029` 记录）。
- 注入 `moderows-vast.lds` 入口→`0xffffff010100` ⇒ loader 报 `e_entry ... is not a fixed entry`、sim rc=1；`cp`+md5 还原 `033f909a…` ⇒ 81/81 回绿。
- `run_arch --self-test`、`check-tests-index`、`check-knowledge-refs`、`gen_probe --self-check` 均 rc=0。
**新发现/坑**：① 仅改 `.lds` 不够：`.S` 仍写 Tiny 头区（`SIG_BUF=0xffffff000800`）与 `inst_test.inc` 的 `TEST_BUF/FAULTTAB`，必须按 hmon 头区/入口覆盖，否则探针写飞（dcache 曾以 `SYS_EXIT(0x21)` 暴露）。② `check_m20cfx` 的 `time_space0_desc` 是 `m20-chipyard-004` 后的陈旧期望，非入口问题，建议另立册。③ `app.S`/`prevcfx.S` 仍用旧 `escape cfx, [..]` 语法，当前工具链无法汇编（既有问题，与本件无关）。
**遗留问题**：`tools/integ/cfx3/{run_probe.py,gen_probe.py}` 按派单要求未改（并行单写者 `m20-integ-005` 已在其分支把 `vast-rtl` 入口改为 `0x0fff00002000`）；本分支行为路径仍各留 1 条旧值，合并顺序由 architect 处理。`check_m20cfx` 1 槽、hart/pmem RTL 红见上，均非本件引入。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 任务书只列 `.lds`，但 Vast 探针的 `.S` 固定地址仍是 Tiny 旧窗口 | ✅已修 | 4 个 `.S` 用 `HMON_BASE + {0x1000,0x30,0x2000...}` 或 `.set` 覆盖；`moderows.S` 按 `MACHINE_TINY` 分支 | 三探针端到端 PASS |
| F2 dcache 首次运行 `SYS_EXIT(0x21)`：`FAULTTAB` 未随入口迁移 | ✅已修 | 补 `.set FAULTTAB, PROBE_ENTRY+0x4300` | 35 records PASS |
| F3 大小写不敏感才发现 `check_log.py`/`inst_sweep.py` 的大写旧值 | ✅已修 | 两处改为 `0xFFFF_FF00_2000` / `kernel_base` | fetch_probe 生成 ELF entry=0xffffff002000 |
| F4 `app.S`/`prevcfx.S` 旧 `escape` 语法无法汇编 | ⏸延后 | 未动语法（超出入口范围） | 既有失败，已在完成区登记 |
| F5 cfx3 两文件按派单未改 | ⏸延后 | 单写者 `m20-integ-005` 负责 | 其工作树已改 `0x0fff00002000` |

#### 第 1 轮 reviewer 验收

**重跑（均本 reviewer 亲跑，不采信完成区）**
- 仓库根执行运行期证据目录内 `run.sh` ⇒ `SUMMARY: PASS=29 FAIL=0`、`RC=0`：`check_moderows PASS (vast, 81 slots)`、`check_vasticache 12 records`、`check_vastdcache 35 records`、`check_m20cfx rc=1 FAIL槽=time_space0_desc`、`arch-ptw-002 rc=0`、注入 3 项 PASS、`run_arch --self-test`/`check-tests-index`/`check-knowledge-refs`/`gen_probe --self-check` 均 rc=0。
- 追加：`check_moderows --machine tiny`（Tiny 仿真器）⇒ rc=0 `PASS (tiny, 81 slots)`，`moderows.S` Tiny 头区改 `RAM_BASE+0x1000` 亦真跑通（验收未要求）。
- 静态：`grep -rniE "ff01[_]?0100|ff010100" tools/ tests/` ⇒ 行为路径（cfx3 除外）0 条；注释/文档 4 条逐条读原文，确认为 `@@` 注释 2、`#` 注释 1、README 表行 1；`git diff -- tools/integ/cfx3` 与该目录 `git status` 均为空（未动）。
- 独立注入（非 `run.sh` 内那段）：`cp`+md5(`033f909a…`) → `sed` 将 `moderows-vast.lds` 入口改回 `0xffffff010100` → 汇编/链接 rc=0、仿真 **rc=1**，日志 `ELF e_entry 0xffffff010100 is not a fixed entry of this machine (allowed: … entry 0x3ff00002000 / 0xbff00002000 / 0xfff00002000)`（命中 1 次）；`cp` 还原 md5 相等 ⇒ `check_moderows` rc=0、81 PASS / 0 FAIL。
- 快照对账：验收前后 `git status --porcelain -uall` 逐行相同（20 文件），`moderows-vast.lds` md5 还原一致；本 reviewer 未提交、未改 spec/契约/RTL/引擎。

**约束核验**：分支 `m20-testcases-033` 未提交；改动仅 `tools/chipyard/**`、`tests/arch/{hart,pmem,ptw}`、`tools/testcases/lib/`、任务书；`check_hart_rtl.py`/`check_pmem_rtl.py` 只改 docstring、`ptw_sig.lds` 只改头注释（`. =` 地址未动）⇒ 未碰 `tests/arch` 期望值语义；完成区 13 行 ≤30、任务书全文无运行期路径。
**语义核验（读代码，非看它说）**：Tiny 载体 6 处 `0xffffff002000` = `spec/Kaiwu §6.2`；Vast 5 处 `0x0fff00002000` = `§1.1` mode-SRAM（ENTRY `+0x2000`/SIGNATURE `+0x1000`/EXIT `+0x30`）；4 个 `.S` 的 `+0x4000/+0x5800/+0x4300` 与各自 `.lds` 的 `.faultpad/.testdata/.stubdata` 段地址逐一对齐，且 `.set` 覆盖位于 `inst_test.inc` 之后；`ptw_sig.lds` 页表 PA 与 `gen_ptw_sig_tables.py` 一致。
**两处例外**：① `time_space0_desc` 期望 0/实际 0x3 —— `contract-see §3` 写明 Vast `time` SRAM `size=0x2000`，desc 位 bit0=exists、bit1=SRAM ⇒ 0x3 正确；槽值来自 cg6 寄存器读、与入口无关 ⇒ **真期望漂移，「另立册」成立**。② `app.S`/`prevcfx.S` 汇编 rc=1（`escape takes no second operand`），出错行与 `HEAD` 逐字相同 ⇒ 既有问题、非本件引入。
**发现（非阻断，交 architect）**：R1 `tools/chipyard/icache/gen_vasticache_tables.py:72 SRAM_LINE = 0xFF01_0100`（旧入口低 32 位）仍在行为路径，仅作 self-test 注入且判据只与 `line >= 0x8000_0000` 比较故行为等价，建议改 `0x0fff00002000`；R2 `tools/chipyard/fetch_probe/gen_probe.py:75 0xFFFF_FF01_8100`（旧 raw base+0x8100）仍写进生成的程序，落在新 256 KiB SRAM 内、当前门控不跑；R3 `tests/arch/pmem/README.md:16` 仍称 `+loadmem` 到旧入口（文档级）；R4 `run.sh` 行为路径计数整文件豁免 `pmem/README.md`、`inst_test.inc`（后者本只有一条 `@@` 注释）略宽；R5 cfx3 `gen_probe.py:476` 行为路径旧值按派单保留，合并顺序由 architect 保证；R6 `check_m20cfx` 1 槽已知红被写死进 `run.sh` 期望值，须随 R1 的漂移另立册。
**判决：Accepted** —— 验收 1/2/3/5/6 在本 reviewer 重跑下全绿（`run.sh` 29/29、rc=0），验收 4 由本 reviewer 独立注入「红 → cp+md5 还原 → 回绿」实测；约束逐条无违反；两处例外与 hart/pmem 既有红均核实为非本件引入。

#### 第 2 轮 architect 收尾（R1–R6 处置）

reviewer 第 1 轮「发现」的 R1–R6 逐条处置（本件 = 旧入口残留收尾）：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 `gen_vasticache_tables.py:72 SRAM_LINE=0xFF01_0100`（旧入口低 32 位） | ✅已修 | `SRAM_LINE = 0x0FFF_0000_2000`（hmon mode-SRAM 入口完整行地址，非低 32 位片段；注释同步） | `check_vasticache --self-test` 14/14 0 surprise rc=0，「core-internal line cached」注入 `line=0xfff00002000` 仍命中 |
| R2 `fetch_probe/gen_probe.py:75 0xFFFF_FF01_8100` | ✅已修 | `S.load_rb(19, S.BUF)`（旧值 = 旧 `ENTRY+0x8000` = 旧 `BUF` 结果缓冲区；`S.BUF` = 新 `ENTRY+0x8000`，**语义等价，非巧合**）；**仅生成器、无门控消费** | `gen_probe.py <tmp>` 三镜像 rc=0，`timing.S` 无旧值 |
| R3 `tests/arch/pmem/README.md:16` 仍称 `+loadmem` 到旧入口 | ✅已修 | 改为「`+loadmem` 同一 ELF 到 H 态 hmon 入口 `0x0fff_0000_2000`」（与 `check_pmem_rtl.py` docstring 一致） | `grep` 后该行消失 |
| R4 `run.sh` 行为路径计数整文件豁免 `pmem/README.md`、`inst_test.inc` | ✅已收窄 | 移除 `inst_test.inc` 整文件豁免（其 `@@` 注释由注释过滤行覆盖）；保留 `pmem/README.md` 豁免 | 复跑静态段 `行为路径旧入口残留数=0` |
| R5 cfx3 两文件（`run_probe.py:46`/`gen_probe.py:464/476`） | ⏸不动 | 已由 `m20-integ-005` 改 `0x0fff00002000` 并合入 master；本分支保留 | — |
| R6 `check_m20cfx` 1 槽已知红写死进 `run.sh` 期望值 | ⏸不动 | 已在 master 登记 `ISS-m20-056`，本件不改 | — |

复跑 `<证据目录>/run.sh` 的 rc 与项数、三探针各自 rc 见完成区「测试结果」。
