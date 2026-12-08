# m21-gem5-001: gem5 Minor 前置——真正两阶段访存（`initiateAcc`/`completeAcc`）+ `ldm/stm` 宏操作展开

**模块**：gem5
**项目里程碑**：M21
**依赖**：无（`ADR-0057` D1–D3 的欠账；采用「开关式、默认 off」口径可先行，见背景/待裁定）
**可并行分片**：否（`components/gem5` + `.work/source/gem5` 单写者；`inst.cc` 是核心单文件）
**预估**：6–8 h（粗估；无同类两阶段重构的实测中位数，参照 `m20-gem5-025` 4–6 h 但本件结构性改动更重）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
