# ADR-0068: gem5 Minor 接入的流水线结构边界与周期表口径

**状态**：Proposed（逐条 decision 待用户确认；**不自行标 Accepted**）
**日期**：2026-12-08
**关联**：`ADR-0057`（两阶段访存，范围收窄为 Kaiwu-Tiny 的 `TimingSimpleCPU`）；`docs/core-implementation-tiers.md §2`（`wuqing` 顺序流水线 / `wuming` 多周期 FSM）；`docs/core-wuming-cycle-model.md`（264 行周期表）；`components/gem5/gem5-diff-vs-other-isas.md`（D07/D16/D17/D21）；`idl/docs/trace-format.md`（逐指令 trace）；任务 `m21-gem5-001..004`、`m21-testcases-001`。
**范围**：M21 流水线里程碑的 **gem5 Minor 线**；`rtl-wuqing` 线另行规划（wuqing 首期只面向 Tiny，无 cache/MMU——用户 2026-12-08 裁定，不属于本 ADR）。

## Context（背景）

M21 定位为「gem5 Minor + rtl-wuqing 两条线」，`golden = wuming RTL`，Minor 与 wuqing 各自先对齐再对比。盘上事实（2026-12-08 核实，可直接引用）：

- gem5 现状只有 `DadaoAtomicSimpleCPU`（`src/arch/dadao/DadaoCPU.py`）与 `DadaoTimingSimpleCPU`（写在 `configs/dadao/se.py` 里），`se.py`/`fs.py` 的 `--cpu-type` 只有 `atomic/timing`（D07）。
- `DadaoInst::initiateAcc()` 目前**同步调用 `execute()`**，`completeAcc()` 未实现；timing 的数据访问走 `functionalMem()`（`translateAtomic`/`translateFunctional` 后经 `physProxy` 功能读写），**不产生 packet**（`m16-gem5-006/015`、`m20-gem5-025` 口径）。
- Minor 的 LSQ（`src/cpu/minor/lsq.cc`/`execute.cc`）调 `initiateAcc` 发请求、`completeAcc` 收包 ⇒ **接 Minor 前必须先补真正的两阶段访存**（`ADR-0057` D1–D3 的欠账；该 ADR 已 Accepted 但明确「Minor/O3 若要接入，需另立 ADR」）。
- 逐指令 trace 格式已存在（`idl/docs/trace-format.md`），字段 `pc/insn/id/dst/val/exc`（`cycle` 只报告不参与功能比对）；**生产者只有 IDL（`idl_exec_trace.py`）与 QEMU（`idl_qemu_trace.py`）**，gem5 侧只有 `--trace-cpu` 的 PC/MODE 观测、RTL 侧只有 `WumingCore` 的 `printf exec ip/inst/cycle`，**两侧均无 `dst/val/exc` 字段级 trace**。
- 周期表 `docs/core-wuming-cycle-model.md` 264 行绑定 `TimingSimpleCPU` + wuming SRAM（functionalMem 数据侧 + 表值记账），不能直接搬到 Minor/wuqing（用户裁定：周期表必须重新标定）。
- 频率目标：保 50 MHz、冲 100 MHz（M19 资源基线 LUT 68551 / FF 37858；50 MHz WNS +3.165、100 MHz −1.569）。gem5 是功能 + 结构时序模型，不直接承载 FPGA WNS。

## Decision（决策）

- **D1 流水线结构边界（fetch/decode/execute/lsq/commit 与 DADAO 的对应）**：**不新写流水线结构**，复用 gem5 `MinorCPU` 内建的五段（fetch2/decode/execute/lsq/commit）。DADAO 侧只需提供两件事：① `StaticInst` 的两阶段接口（`initiateAcc` 发请求 / `completeAcc` 收包，见 D2）；② 分类接口（`isControl`/`isMemRef`/`isUncondCtrl`/`isDirectCtrl`/`isIndirectCtrl` 等）供 Minor 前端与分支预测使用——当前只设了 `IsLoad/IsStore/IsAtomic/IsInteger/IsFloating/IsInvalid/IsNonSpeculative`（D21 相关），需核对补齐。**待用户确认**：Minor 是否带分支预测器（`fetch2` 的 BP 参数）；建议初版关 BP、只验功能与结构时序。
- **D2 两阶段访存 + `ldm/stm` 宏操作在 Minor 下的语义**：单元素 `ld`/`st`（各宽度）与 `lr`/`sc` 的访存部分，每条指令一次 `initiateAcc` 发请求、一次 `completeAcc` 收响应后写回/完成；**不需要续跑机制**（单元素天然一次往返）。`ldm`/`stm` 按 `ADR-0057` D3 做**宏操作展开**：解码产出宏操作对象，N 元素各为一个微操作（`microPC` 记元素序号），每个微操作走自己的 `initiateAcc`/`completeAcc` ⇒ N 次真实往返；`fetchMicroop` 复用同一次取指，**不增加取指次数**。**stats 口径必须显式定义**（`numInsts`/`numMacroInsts`：一条 `ldm` 展开为 N 个微操作会改变计数），不得让同一指标前后不可比。**待用户确认**：`lr`/`sc` 的保留集与 ACQUIRE/RELEASE 如何在 LSQ 原子语义下对齐（LSQ 是否承接 reservation 失效，还是保持 ISA 层保留集 + `invalidatePeerReservations`）。
- **D3 精确异常 / 中断入口**：Minor 的 **commit 点**是精确异常边界。DADAO 的异步进入当前在 `execute()` 里做指令边界投递（`nodeDeliverAsync`、`hasPendingSignal`），这是 `TimingSimpleCPU`/`AtomicSimpleCPU` 的粒度；Minor 下必须**对齐到 commit 阶段**（`MinorCPU` 的 commit 在指令退休时），否则中断会投递在错误边界（`m20-gem5-020` 已证明 timing 的取指节奏会放大边界误差）。**待用户确认**：中断投递点是否从 `execute()` 迁到 Minor 的 commit 语义，还是保留在 `execute()` 但接受 Minor 的流水级偏差（仅结构时序、不承诺精确）。
- **D4 SE/FS 复用边界**：SE 与 FS **复用同一 `DadaoMinorCPU` 类**，MMU/TLB 复用现有 `DadaoMMU`（SE）/`DadaoFsMMU`（Tiny FS）/`DadaoNodeMMU`（Vast FS），**不新建第二套配置**。两阶段访存在 SE 走 `SETranslatingPortProxy` 的 timed 翻译，FS 走 `FsTlb`/`NodeTlb` 的 `translateTiming`。**待用户确认**：① Vast×Minor 是否本期支持（`D17` 的「PTW 有语义、0 周期时序」折衷是否随 Minor 一并解决，还是首期只 Tiny——用户裁定 wuqing 首期只 Tiny，但 gem5 Minor 的 SE/FS 复用是独立裁定 4）；② 两阶段访存数据侧走 `NoncoherentXBar` 的三档时延（frontend/forward/response）是否与 `contracts/wuming-cycles.yaml` 的 `memory_system` 块共用同一份。
- **D5 周期表口径（哪些行保留、哪些交给 Minor）**：把 264 行表**按「核型号 × 指令族」分层**（`wuming` / `minor` / `wuqing`）。Minor 只保留**非访存**表值（访存交给 LSQ + 内存系统真实计时，避免与流水/内存系统双重计费）；非访存指令的表值在 Minor 流水线下是否仍以 `extraExecLatency` 形态记账、还是退化为「只用于比值报告」，见 `m21-gem5-004`。**待用户确认**：① `TimingSimpleCPU`（wuming 对齐）的周期表是否随 001 的两阶段一并切换到「访存类清零」（`ADR-0057` D4 口径）——若切，`m16-gem5-006/012/018` 的既有实测数字全部作废需重标；若不切，则两阶段仅 Minor 使用、`TimingSimpleCPU` 保持 functionalMem + 表值现状（`m21-gem5-001` 待裁定 T1 与此联动）；② 非访存指令表值在 Minor 下的最小口径（建议：只保留访存清零，非访存仍用 `extraExecLatency`，输出比值报告不设阈值——`ADR-0057` D6 的延续）。
- **D6 频率/时序口径**：gem5 Minor 只提供**功能 + 结构时序**参考（比值报告，不设阈值）；50/100 MHz 的 FPGA WNS 目标由 **rtl-wuqing 侧**承担，本 ADR 不把 gem5 数字当 FPGA 频率判据。

## Rationale（理由）

- **为什么复用 MinorCPU 结构而非自写**：DADAO 不新造流水线，Minor 已是 gem5 内建的顺序 in-order 流水线，与 `wuqing`（IF-ID-EX-MEM-WB 顺序单发射）结构同源（`core-implementation-tiers.md §2`）；自写会引入「第三套流水线实现」破坏「同一微架构族参数化」不变量。
- **为什么两阶段必须先于 Minor**：Minor 的 LSQ 调 `initiateAcc`/`completeAcc`，DADAO 现在 `completeAcc` 未实现、数据走 functionalMem 不产 packet ⇒ Minor 的 LSQ 拿不到请求/响应，接上是空转。
- **为什么 `ldm/stm` 必须宏操作展开**：一条 `StaticInst` 只允许一次 `initiateAcc`/一次 `completeAcc`（`timing.cc` 在 `completeAcc` 后立刻 `advanceInst`），`ldm`/`stm` 是「一条指令搬 N 元素」，必须展开为 N 微操作才能各自往返（`ADR-0057` D3）。
- **为什么周期表访存类必须交给 Minor 的 LSQ/内存系统**：不清零就是「真实内存往返 + 表里的 8 拍」双重计费，`numCycles` 系统性偏大且无法解释（`ADR-0057` D4 的同一理由，搬到 Minor）。

## 被否方案

- ① 在 `src/cpu/minor/**` 给 DADAO 加私有 hook（改 CPU 框架边界，跨模块、升级成本高，违反「不改框架边界」原则）。
- ② 保留 functionalMem 数据侧、让 Minor 的 LSQ 空转（等于 Minor 只有取指真实、数据侧仍不计时，Minor 沦为「半套时序」，与 M21 定位冲突）。
- ③ 自写 DADAO 顺序流水线核类替代 Minor（破坏「复用 gem5 结构、不新造」的 DRY 原则）。
- ④ 把周期表 264 行原样搬到 Minor（`TimingSimpleCPU` + wuming SRAM 的口径与 Minor 的流水/内存系统双重计费，数字不可解释）。

## Consequences（影响）

- **正面**：Minor 获得真实两阶段访存 + LSQ 结构时序；`numCycles` 构成可解释（取指 + 数据 + 非访存表值）；与 wuming RTL 的比值报告有据可依。
- **负面/约束**：`DadaoInst::execute()` 需重构为可续跑（`initiateAcc`/`completeAcc` 两阶段，结构性改动）；周期表需分层重标；若 `TimingSimpleCPU` 一并切两阶段则 `m16-gem5-006/012/018` 实测作废；中断/异常投递点需对齐 Minor commit 语义。
- **不变**：`AtomicSimpleCPU` 路径（同步 `execute()`、逐字节不变）与其既有基线；`spec/`、`.tao/contracts/`、版本号零改动（本 ADR 不改语义）。

## 状态说明

2026-12-08 由架构师起草（触发：用户 2026-12-08 裁定「先派 gem5 Minor」+ 6 条口径）。**逐条 decision 待用户确认**，确认后由主会话改 `**状态**` 为 Accepted 并在「逐条确认进度」追加勾选；未确认前不得实施 `m21-gem5-002` 起涉及 Minor 结构/周期表口径的实现（`m21-gem5-001` 的两阶段机制本身是 `ADR-0057` 的欠账，不依赖本 ADR 的 D1/D5 口径，可先行）。

逐条确认进度（待用户）：

- D1 流水线结构边界 —— ⏳ 待确认
- D2 两阶段 + 宏操作语义 —— ⏳ 待确认
- D3 精确异常 / 中断入口 —— ⏳ 待确认
- D4 SE/FS 复用边界 —— ⏳ 待确认
- D5 周期表口径 —— ⏳ 待确认
- D6 频率/时序口径 —— ⏳ 待确认
