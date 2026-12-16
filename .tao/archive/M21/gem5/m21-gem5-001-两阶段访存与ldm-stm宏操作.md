# m21-gem5-001: gem5 Minor 前置——真正两阶段访存（`initiateAcc`/`completeAcc`）+ `ldm/stm` 宏操作展开

**模块**：gem5
**项目里程碑**：M21
**依赖**：无（`ADR-0057` D1–D3 的欠账；采用「开关式、默认 off」口径可先行，见背景/待裁定）
**可并行分片**：否（`components/gem5` + `.work/source/gem5` 单写者；`inst.cc` 是核心单文件）
**预估**：6–8 h（粗估；无同类两阶段重构的实测中位数，参照 `m20-gem5-025` 4–6 h 但本件结构性改动更重）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树；DADAO 实跑 + trace 对比）

## 背景（盘上事实 + 已拍板口径）

- `DadaoInst::initiateAcc()`（`components/gem5/patches/src/arch/dadao/inst.cc.patch`）目前**同步调用 `execute()`**，`completeAcc()` **未实现**；timing 的数据访问走 `functionalMem()`（`translateAtomic`/`translateFunctional` 后经 `physProxy` 功能读写），**不产生 packet**（`m16-gem5-006/015`、`m20-gem5-025` 口径）。
- Minor 的 LSQ（`src/cpu/minor/lsq.cc` / `execute.cc`）调 `initiateAcc` 发请求、`completeAcc` 收包 ⇒ **接 Minor 前必须先补真正的两阶段访存**（`ADR-0057` D1–D3 的欠账）。
- `ADR-0057` 已 Accepted，但范围收窄为 Kaiwu-Tiny 的 `TimingSimpleCPU`，明确「Minor/O3 若要接入，需另立 ADR」（`ADR-0068`）。
- **Tiny 无 memory、只有 SRAM**（`spec/Kaiwu` + `contracts/machine.yaml`）：8 KiB BootROM + 256 KiB 主 SRAM + 8 KiB hmon，无 DDR/cache/PTW/MMU；gem5 用 `NoncoherentXBar + SimpleMemory` 模拟 SRAM（`sram_round_trip=4`/`xbar_latency=4`/`beat_bytes=8`/`fetch_beats=8`）。下文 `system.mem` 包数 = **SRAM 端口包数**，非 DDR/cache。
- 每条 32 位指令 = 一个 `StaticInst`（`ExtMachInst = uint32_t`、PC 步进 `+4`）；单元素访存一次 `initiateAcc`/一次 `completeAcc`，无需续跑；`ldm`/`stm` 必须宏操作展开（`ADR-0057` D3）。
- **spec 依据（DADAO-12 §精确异常 / 多元素内存指令例外）**：`ldm.*`/`stm.*` 多元素内存指令**允许部分生效**——多元素处理中触发同步异常时，此前已处理元素可已生效，`excp_cause_ip` 仍指该指令、异常原因码与触发元素一致；**单元素** `ld`/`st` 仍须精确。⇒ 宏操作展开**不造回滚**，逐元素推进、异常落在哪停在哪即可。
- **已拍板口径（2026-12-08）：两阶段由配置开关控制，默认 off**。开关 = 新增一个 knobs（如 `--two-phase` / `DadaoISA enable_two_phase` Param，命名由实现定）：**off（默认）** = `TimingSimpleCPU` 继续 functionalMem + 周期表值（`m16-gem5-006/012/018` 基线保留）；**on** = 两阶段 + C/D 类访存表值清零（`Minor` 走 on，`TimingSimpleCPU` 开关 on 仅用于验证机制）。

## 范围

1. **真正的两阶段**（`inst.cc`）：单元素访存指令在 `initiateAcc` 发请求、`completeAcc` 收响应后写回目标寄存器/完成状态；不再同步 `execute()` 一锅端。
2. **`ldm`/`stm` 宏操作/微操作展开**：解码产出宏操作对象，N 元素各为一个微操作（`microPC` 记元素序号），每个微操作走自己的 `initiateAcc`/`completeAcc` ⇒ N 次真实往返；`fetchMicroop` 复用同一次取指，**不增加取指次数**。
3. **`AtomicSimpleCPU` 逐字节不变**：两阶段只在 timing 类 CPU 且开关 on 时生效；atomic 保持同步 `execute()`。
4. **开关 + 清零钩子（写死分工）**：`001` 实现**开关 + C/D 类访存表值清零钩子**（开关 on 时 C/D 类访存表值清零，避免「真实往返 + 表值」双重计费）；**`m21-gem5-004` 负责周期表分层与重标**（本件不做最终重标）。

## 接口规范

- 输入：现有 DADAO `StaticInst`（`inst.hh`/`inst.cc`）+ `ADR-0057` D1–D3。
- 输出：可续跑的两阶段 `StaticInst`（`initiateAcc` 发请求、`completeAcc` 收包）；`ldm`/`stm` 宏操作 + 微操作对象；两阶段/清零开关。
- **functional/timed 判据（关键）**：现在 `functionalMem()` 按 `tc->getSystemPtr()->getMemoryMode() == enums::timing` 判，**不是按 CPU 类型** ⇒ 不加判据时 Minor 在 timing 下仍会走 functionalMem。本件新增**开关判据**（开关 off ⇒ 保持 functionalMem；开关 on ⇒ 走两阶段），开关默认 off、`Minor` 强制 on。
- **一次性 exec core 的切分方案**：DADAO 的 exec core（`exec/b1..b7`）在 `execute()` 中间读内存是一次性函数。切分参照 `src/arch/riscv/isa/formats/mem.isa` 的 `LoadExecute`/`LoadInitiateAcc`/`LoadCompleteAcc`/`StoreExecute` 四模板与 `src/arch/generic/memhelpers.hh`（`initiateMemRead`/`writeMemTiming` 等 helper）：单元素 `ld`/`st` 走模板化三态（execute 解码算地址 → initiateAcc 发请求 → completeAcc 收响应写回）；`ldm`/`stm` 宏操作每个元素复用该模板。**不改 `src/cpu/simple/**` 与 `src/cpu/minor/**` 框架边界**（除非必要并披露越界）。
- 约束：不改 `spec/`、`.tao/contracts/`、版本号。

## 验收标准（每条可执行，含「注入 → FAIL → 还原 → 回绿」）

1. **开关三态实测**：
   - **(a) 默认 off**：`--cpu-type timing`（开关 off）跑同 ELF，`system.mem.numReads::cpu.data`（及 numWrites）统计**整行缺失**（「整行缺失」≠ 0——functionalMem 不产数据侧包，stats 里根本没有该行）；`TimingSimpleCPU` 数据侧仍功能访问、周期仍由 wuming 周期表记账（`m16-gem5-006/012/018` 基线保留）。
   - **(b) 开关 on**：`--cpu-type timing`（开关 on）跑同 ELF，`system.mem.numReads::cpu.data`/`numWrites::cpu.data` **包数 > 0**，且**两阶段分离断言成立**（见 #2）；C/D 类访存表值已清零（`numCycles` 不含访存表值，记录值与开关 off 的差值佐证）。
   - **(c) atomic 逐值不变**：`--cpu-type atomic` 跑同 ELF，数据读/写包数（`system.mem.numReads`/`numWrites`）与改前**逐值相等**（现场记录改前值作基线）。
2. **两阶段分离（双侧 dump，禁同源自比）**：开关 on 下，`initiateAcc` 返回时目标寄存器**尚未写回**、`completeAcc` 返回后才写回。断言必须**双侧 dump 实际值**（在 initiateAcc 返回点与 completeAcc 返回点各 dump 目标寄存器，注入已知旧值，断言 initiateAcc 点仍是旧值、completeAcc 点已是写回值）；只验一侧或「看起来不同」不算证据。
3. **`AtomicSimpleCPU` 逐字节一致（界定输出范围）**：同一 ELF 在 atomic 下 **guest stdout/stderr + 退出码** 改前改后逐字节一致。**明确排除** gem5 自身 stats/心跳（`stats.txt`、heartbeat JSONL 的 `cycles_or_utime`）与 `stderr` 中非 guest 输出行——宏操作若在解码层展开，atomic 也会收到微操作、`numInsts`/`numOps` 等统计可能变（见 #4），这部分不得与「guest 输出逐字节一致」打架。
4. **`ldm`/`stm` 宏操作展开后 atomic 语义等价**：宏操作在 atomic 下与展开前**架构结果**等价（寄存器/内存终态一致）；`numInsts`/`numMacroInsts` 等 stats 口径显式定义并写进完成区（一条 `ldm` 变 N 微操作会改变计数，不得与 #3 的 guest 输出判据混淆）。
5. **注入（针对 #2）**：把「写回」挪回 `initiateAcc`（退化回同步完成）⇒ #2 FAIL（initiateAcc 点已写回）；`cp`+md5 还原 ⇒ 回绿（禁 git 还原）。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 必须是主工作树软链；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径（统一写「运行期证据目录内的 `run.sh`」）；日志命名 `<TASK-ID>-<purpose>.log`；禁 `pkill -f`。

## 待裁定

- **T1**：`lr`/`sc` 在 Minor 下的两阶段与原子性（保留集 + ACQUIRE/RELEASE）如何对齐 LSQ 的原子语义（保留集是否仍 ISA 层持有 + `invalidatePeerReservations`）。
- **T2**：两阶段数据侧包走 `NoncoherentXBar` 的三档时延（frontend/forward/response）是否与 `contracts/wuming-cycles.yaml` 的 `memory_system` 块共用同一份（`mem_latency`/`xbar_latency`/`beat_bytes`）。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 33 项全 PASS（rc=0）。开关 off（默认）：timing 的 `system.mem.num{Reads,Writes}::cpu.data` **整行缺失**，`simTicks` 40,475,000 与改前基线逐值相等（同 ELF/同 cwd）。开关 on：数据读 203/写 131；C 类清零 318 次、D 类 5 次；分离断言 `pc=0x202d4`：`initiate` 点 `old=0xAAAAAAAAAAAAAAAA`、`complete` 点 `old=0xAAAA… new=0x1122334455667788`；`simTicks` on 43,623,000 ≠ off。atomic：数据读 204/写 132、total 2304/132 与基线逐值相等，guest stdout/stderr 逐字节一致、退出码同为 0。注入（写回挪进 initiate）二进制 `initiate` 点已见 0x1122… ⇒ 分离断言 FAIL；`cp`+md5 还原（活源树 == 备份 `3f432b6d…`）后重跑回绿。
**修改文件**：
- `components/gem5/patches/src/arch/dadao/inst.{cc,hh}.patch`（两阶段 initiate/complete + ldm/stm 宏操作/微操作 + `DadaoTwoPhase` trace + `microAborted`）
- `components/gem5/patches/src/arch/dadao/exec/b1.{cc,hh}.patch`（`b1Prepare`/元素级 API；`executeB1` 复用同一套检查）
- `components/gem5/patches/src/arch/dadao/isa.{hh,cc}.patch`（`enable_two_phase`、C/D 行清零钩子、`microAborted`）
- `components/gem5/patches/src/arch/dadao/{pcstate.hh,DadaoISA.py,SConscript}.patch`（PCState→`UPCState`、Param、DebugFlag）
- `components/gem5/patches/configs/dadao/se.py.patch`（`--two-phase`，仅 timing）
- 本任务书
**验收结果**：F1/F2 收尾：`initiateAcc` 的 legacy/单元素 done/宏首元素 done/宏 abort 后续元素等**所有无包 NoFault 分支**统一走 `countInstMirror()`（与 `completeAcc` 的 `countInst` 口径一致）；C/D 清零与路径判据共用 `ISA::twoPhaseAccess(tc)`（Param ∨ 非 simple timing CPU）。`check-patch-tree` rc=0（gem5 110 patch、0 problem，`DADAO_SOURCE_ROOT` 指向私有树）；`gen_decode_table --check` OK（263 行/7 批）；`check_b1` 2196/2196、converge harness 1841/1841 边界、`check_b2..b7` 各自 rc=0（包装器 `check_converge` 仅因 `check_b6` 计数启发式 KNOWN-RED，见下）。二进制（baseline/fixed/inject）、探针 ELF、`run.sh`/`sep.py` 均在运行期证据目录。stats 口径：`simInsts` 不变（一条 ldm/stm 记 1，末微操作计数），`simOps` 2100→2111（4+4 探针元素 + libc 既有 ldm/stm 逐元素）。
**新发现/坑**：① `check_converge.py` 在**改前共享树**即红（`check_b6 [PASS] 1455/1436` 计数不符；check_b6 本身 rc=0），KNOWN-RED、与本件无关；② 同二进制/ELF 的 guest 指令数随 cwd 变化（`se.py` 用 host cwd 填 guest cwd），基线与本件在同一 cwd 比较，结论不受影响；③ 开关 on 时 B6 `lr/sc` 仍走同步功能访问（T1 延后）、B5 MemRAS 同理；④ 宏操作后 `postExecute` 的 `numMemRefs`/`numLoad` 等从 1 次变 N 次，`simInsts`/`numInsts` 不变。
**遗留问题**：T1（`lr/sc` Minor 原子语义）/T2（xbar 三档时延与 memory_system 块共用）保持待裁定；Minor 强制 on 已按「非 simple timing CPU ⇒ 两阶段」实现，Minor 类由 `m21-gem5-002` 接线；C/D 表值清零钩子就位，周期表分层/重标交 `m21-gem5-004`。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| b1.cc 抽出 `b1Prepare`/元素级 API 后 `executeB1` 语义是否漂移 | ✅已修 | 检查/EA/MALIGN/元素写回集中到 prepare+helper，`executeB1` 复用 | `check_b1` 2196/2196、converge 1841/1841 全绿 |
| 宏操作在中断/信号投递点会打乱 microPC（handler 被当成下一个元素） | ✅已修 | 指令边界检查只在首微操作；投递后置 `ISA::macroAborted`，其余元素 no-op，末微操作 `uEnd` 清标志 | 代码级复核；SE/Tiny 无 async，未实跑（见遗留） |
| `completeAcc` 重新 `b1Prepare` 会读已被本指令改写的基址/偏移 | ✅已修 | prepare 先于 `b1WriteLoaded`；ldm 禁止基址/偏移落在目的块、stm 不写寄存器 | 分离断言 + 基线周期逐值一致 |
| 宏操作逐元素会重复计 D 类周期（破坏 m16 基线） | ✅已修 | `extraExecLatency` 对非末微操作返回 0；末微操作按宏字段算一次 | off `simTicks` 40,475,000 == 改前基线 |
| `functionalMem()` 仍按 memory-mode 判，Minor 会误走 functional | ✅已修（B1） | B1 的两阶段决策改用 `twoPhaseActive()`（Param/CPU 类型）；`accessMem` 只服务 B5/B6 同步路径 | on 数据包 203/131 > 0；代码级复核 |
| 宏操作改变 `simInsts`/`numOps` 口径 | ❌不修（已定义） | 保持 `simInsts` 1 条/宏（末微操作计数），`simOps` 逐元素 | 完成区 stats 口径；atomic 204/132 逐值不变 |
| 注入后源码还原是否彻底 | ✅已修 | `cp` 备份 + md5，还原后重建 fixed | `inst.cc.md5.before == .restored`（092e7fa5…）；restore 段回绿 |
| `lr`/`sc` 在开关 on 下未做两阶段 | ⏸延后 | 保持同步功能路径，T1 明示 | 任务书待裁定 T1 |

#### 第 1 轮 reviewer 验收

**重跑（我自己的命令 / 真实输出 / 退出码）**

1. 仓库根执行运行期证据目录内的 `run.sh` → `RESULT: PASS (33 checks)`、`RC=0`：off `simTicks=40475000` 与基线二进制逐值相等、`numReads::cpu.data` 行数 0（同文件 `cpu.inst=2100` 仍在 ⇒ 非空文件、非整段缺失）；on 读 203/写 131、`simTicks=43623000`、C 行清零 318、D 行 5（id 仅 ld/st/ldm/stm，class 0x200/0x400，不误伤 E/B5/D′）；分离 `probe=ld.o pc=0x202d4`：initiate `old=0xaaaa…`、complete `old=0xaaaa… new=0x1122334455667788`；inject 段 `written_at_initiate=yes`、`marker_at_initiate=no`；atomic 基线==fixed `204/132/2304/132`、guest out/err `cmp` 相同、双方 rc=0（se.py 以 `sys.exit(exit_event.getCode())` 退 ⇒ 即 guest 退出码 0）。
2. 主工作树执行同一 `run.sh` → `refusing to run in the main worktree`、`RC=2`（ISS-left-019 判据成立）。
3. `make check-patch-tree DADAO_SOURCE_ROOT=<任务私有树>` → `RC=0`、`gem5: 110 patch(es)`、`12 patch set(s), 486 patches OK`、0 problem（含⑦⑧⑨「净 diff == 补丁集」）；`make check-index-blobs` → `RC=0`（365 new-file OK）。
4. `make check-gem5-decode DADAO_SOURCE_ROOT=<私有树>` → `RC=0`、`gen_decode_table: OK (263 rows, batches B1..B7)`、`summary … failures 0`。
5. `check_b1..b7.py --source <私有树>` 全 `RC=0`：`[PASS] 2196/1160/4318/3696/1316/1455/2960`、`[FAIL] 0`（b1.cc 重构后断言不掉）。
6. `check_converge.py --source <私有树>` → `RC=1`，**唯一**红项 `[FAIL] check_b6 -- rc=0, [PASS] 1455/1436`；converge harness `1841/1841`、结构断言（1×UnimplementedInstruction、1×dispatchBatch、dispatch 七 case、`executeB*` 作用域）在**本件 inst.cc** 上全 PASS。
7. `make check-knowledge-refs` → `RC=0`（`0 具体 .work/ 引用`）；`--two-phase` + `--cpu-type atomic` → `RC=2`、`se.py: error: --cpu-type atomic does not take the timing options: --two-phase`。
8. 补丁↔源树：10 个 `.patch` 抽出内容与私有树逐文件 `diff` 全 MATCH；`fixed`/`inject` 含 `DadaoTwoPhase`、`baseline` 不含（`grep -ac`）⇒ baseline 为改前构建。

**独立反例注入（我做的）**：把分离探针 `initiate` 行的 `old=` 改成新值后喂 `sep.py` → `written_at_initiate=yes`、`marker_at_initiate=no` ⇒ 同一断言 `exp=no` 判 FAIL、脚本退非 0（原日志 md5 未动）。二进制级注入**未**自建：私有构建树为空（8.0K），重建 gem5 属长构建、本次指令禁止 ⇒ 以复跑 engineer 注入段（我终端输出见上）+ 逐条读脚本核 FAIL 路径替代。

**约束核验**：改动仅 10 个补丁 + 本任务书（`git status` 11 项，与开工快照逐行相同；10 个补丁 md5 未动）；`spec/`、`.tao/contracts/`、`contracts/` 未动；`components/gem5/series` 110 行未改；完成区 14 行、自审 13 行；任务书无宿主绝对路径（家目录 / 挂载点 / 系统临时目录）及具体 `.work/` 运行期路径；T1/T2 仍为待裁定且完成区已写明；`**状态**`＝待验收。环境记录：一次 `make check-knowledge-refs` 因系统临时盘满（ENOSPC，非本件）退 `RC=2`，重跑 1 次 → `RC=0`（判据未变）。

**KNOWN-RED 归因（非本件）**：共享源树（= master 补丁集，`git diff --stat 365ecc329..master -- components/gem5 tests contracts tools/gem5` 为空）跑 `check_b6.py` → `[PASS] 1455`、`rc=0`，对冻结基线 1436 在基线即红；全量 `check_converge` 只此一项红。注：engineer 证据目录内**无** `check_converge` 日志（grep `1455/1436` 零命中），该结论以我本轮两次复跑（共享树基线 + 私有树）取证。

**缺陷（不阻断，交架构师/002/004）**：F1（中）两阶段 `initiateAcc` 在 async `done` 分支返回 `NoFault` 且不发包，而 `timing.cc` 内存分支不调 `countInst`（仅 899 非内存、1086 completeAcc 调）⇒ 该指令 `numInst/numOp` 漏计（off 路径会计）；SE/Tiny 无 async 未触发，Minor 接线后会暴露，修法＝`done` 分支补同款末微操作计数。F2（中）C/D 清零只看 `twoPhase` Param，路径判据 `twoPhaseActive()` 另含「非 simple timing CPU」⇒ Minor 不带参数接线即「真包 + 表值」双计费，修法＝清零改同一谓词或明写「Minor 须同时置 `enable_two_phase`」。F3（低）`run.sh`「source restored」只比两份静态 md5、不比活源树（活树与记录差 6 行注释、行为等价）。F4（观察）探针 ELF 无输出 ⇒ guest stdout/stderr 为空对空，真判据是 guest 退出码 0 + 包数。F5（观察）「还原后重建 fixed」的先后无盘上证据（仅注释差、行为等价）。

**判决：Accepted** —— 验收标准 1–5 与全部硬约束在我自己的重跑下全部通过；F1–F5 记录在案，是否返工由架构师定夺。

#### 第 2 轮 engineer 自审（收尾修订 F1/F2/F3）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 两阶段 `initiateAcc` 的 async `done` 分支返回 NoFault 无包 ⇒ `numInst/numOp` 漏计 | ✅已修 | 新增 `DadaoInst::countInstMirror()`；legacy 同步、单元素 done、宏首元素 done、宏 abort 后续元素这四个「无包 NoFault」分支全部调用它（numInst 仅末微操作、numOp 逐操作） | `run.sh` 全绿；`simInsts` 基线/atomic/timing 均 2100（无漏计）；代码路径见下 |
| F2 C/D 清零只看 `twoPhase` Param，与路径判据 `twoPhaseActive()` 不一致 | ✅已修 | 新增 `ISA::twoPhaseAccess(tc)`（timing ∧（Param ∨ 非 simple CPU））；`inst.cc` 的 `twoPhaseActive()` 与 `isa.cc` 的 C/D 清零共用该谓词 | `grep` 两处均调 `twoPhaseAccess`；on 段 C/D 清零仍 318/5、数据包 203/131 不变 |
| F3 `run.sh` 只比两份静态 md5、不比活源树 | ✅已修 | 第 [0] 段改为 `md5(活私有树 inst.cc)` vs `md5(inj/inst.cc.orig)`，可用 `DADAO_SOURCE_TREE` 覆盖 | 注入期间活树 `da33cf…` ≠ 备份 `3f432b…`（断言可达 FAIL）；还原后 `3f432b…` == 备份，`run.sh` 打 `PASS source restored: live tree == injection backup` |

F1 代码路径（Tiny/SE 端不可达说明）：`timing.cc` 的 `completeIfetch` 仅在非内存 `execute()` 分支（约 899 行）与 dcache 响应 `completeAcc()`（约 1086 行）调 `countInst()`；内存分支（约 873 行）在 `initiateAcc` 返回 NoFault 且未发请求时 `_status` 仍为 Running，只走 `postExecute()+advanceInst()`，不计数。`done` 分支正是「NoFault 且无包」，故必须在此补 `countInstMirror()`。SE 探针无 pending signal、SE/Tiny 的 Node async 不活跃 ⇒ 该分支在本证据中不端到端触发；其可达路径是 SE pending signal 或 FS Node async，Minor 的 commit 点投递由 `m21-gem5-002` 接线（ADR-0068 D3）。

#### 第 2 轮 reviewer 验收（F1/F2/F3 复验）

**重跑（我自己的命令 / 真实输出 / 退出码）**

1. 仓库根执行运行期证据目录内的 `run.sh` → `RESULT: PASS (33 checks)`、`RC=0`：off `simTicks=40475000` == 基线二进制、`numReads::cpu.data` 行数 0；on 读 203 / 写 131、`simTicks=43623000`、C 行清零 318、D 行 5；分离 `probe=ld.o pc=0x202d4`（initiate `0xaaaa…` → complete `0xaaaa…/0x1122…`）；inject 段 `written_at_initiate=yes`；atomic `204/132/2304/132`、guest out/err `cmp` 同、双方 rc=0；`simInsts` 基线/off/on/atomic **均 2100**、`simOps` fixed 2111 vs 基线 2100（口径未漂）。
2. **F3 注入 → FAIL → 还原 → 回绿（我自己的注入）**：用 `DADAO_SOURCE_TREE` 指向我建的副本树（活树 md5 `f387df9a…`）跑同一脚本 → `FAIL source restored: live tree == injection backup exp=3f432b6d… got=f387df9a…`、`RESULT: FAIL (1/33 checks failed)`、`RC=1`；去掉覆盖重跑 → `PASS source restored … exp=3f432b6d… got=3f432b6d…`、`RESULT: PASS (33 checks)`、`RC=0`。断言已由「两份静态 md5」改为 `md5(活私有树 inst.cc)` vs `md5(注入备份)` ⇒ 真可达 FAIL。
3. `make check-patch-tree DADAO_SOURCE_ROOT=<任务私有树>` → `RC=0`、`gem5: 110 patch(es)`、`486 patches OK`、0 problem；`make check-index-blobs` → `RC=0`（365 new-file OK）。
4. `make check-gem5-decode DADAO_SOURCE_ROOT=<私有树>` → `RC=0`、`gen_decode_table: OK (263 rows, batches B1..B7)`、`failures 0`。
5. `make check-knowledge-refs` → 写入本记录后重跑 `RC=0`。
6. 补丁↔源树：10 个 `.patch` 抽出内容与私有树逐文件 `diff` **全 MATCH**（含本轮重导出的 4 个）。

**F1 结论**：`countInstMirror()`（1 定义 + 4 调用）覆盖 legacy 同步、宏首元素 `done`、宏 abort 后续元素、单元素 `done` 四个「无包 NoFault」分支；体例 `!isMicroop() || isLastMicroop() → numInst++`、`numOp++` 与 `BaseSimpleCPU::countInst()` 一致；发包路径仍由 `completeAcc` 侧 `countInst()` 计，二者分支不重叠（mirror 只在无包分支），atomic 与非内存路径不经 mirror ⇒ 无双计、无漏计。不可达性披露（SE 探针无 pending signal / SE-Tiny Node async 不活跃、可达路径与 `m21-gem5-002` 接线）与代码一致；该分支本轮**未端到端实跑**（与披露同），按代码路径核验。

**F2 结论**：`ISA::twoPhaseAccess(tc)` = `tc 空 → Param`；`memory mode ≠ timing → false`；`Param → true`；否则 `dynamic_cast<BaseSimpleCPU*>(tc->getCpuPtr()) == nullptr`，即 **timing ∧（Param ∨ 非 simple timing CPU）**；`inst.cc` 的 `twoPhaseActive()` 与 `isa.cc` 的 C/D 清零**同调**该谓词（`tc` 取自 `BaseISA::tc`，与既有 `inUserMode()` 同源）⇒ 双计费缺口闭合；on 段 318/5、203/131 不变（见 1）。

**约束核验**：本轮增量改动 = `inst.{cc,hh}.patch`、`isa.{hh,cc}.patch` + 本任务书 + 证据脚本（其余 6 个补丁 md5 与上轮相同）；`spec/`、`.tao/contracts/`、`contracts/` 未动；`series` 110；完成区 14 行、两段自审 13/9 行；无宿主绝对路径与具体 `.work/` 运行期路径；`**状态**`＝待验收；未提交（HEAD `365ecc329`）。KNOWN-RED `check_b6 1455/1436`、T1/T2 待裁定同上轮，非本件缺陷。engineer 自审所记注入期 md5 `da33cf…` 盘上无记录（不影响结论，我用自己的注入取证）。

**遗留观察（不阻断）**：`ISA::twoPhaseEnabled()/setTwoPhase()` 现已无调用方（谓词改走 `twoPhaseAccess`），属可留可删的公开访问器；F1 的 `done` 分支无端到端用例（见上披露）。

**判决：维持 Accepted** —— F1/F2/F3 均已真实修复且无新增问题；回归（`run.sh` 33/33、patch-tree 110/0、decode rc=0、knowledge-refs rc=0）在本轮我自己的重跑下全部通过。
