# ADR-0068: gem5 Minor 接入的流水线结构边界与周期表口径

**状态**：Proposed（D1/D3/D4/D5①/D7 已确认；D2/D5②/D6 待确认；**不自行标 Accepted**）；**2026-12-16 用户裁定**：gem5 不再维护 wuming-cycle —— D5①/D5② 不再适用，旧时序 CPU 与周期表消费已退役（只记状态/范围变化，不擅改已确认 Decision 原文）
**日期**：2026-12-08
**关联**：`ADR-0057`（两阶段访存，范围收窄为 Kaiwu-Tiny 的 `TimingSimpleCPU`）；`docs/core-implementation-tiers.md §2`（`wuqing` 顺序流水线 / `wuming` 多周期 FSM）；`docs/core-wuming-cycle-model.md`（263 id 周期表）；`components/gem5/gem5-diff-vs-other-isas.md`（D07/D16/D17/D21）；`idl/docs/trace-format.md`（逐指令 trace）；任务 `m21-gem5-001..004`、`m21-chipyard-024`、`m21-chipyard-025`、`m21-testcases-001`；`ADR-0069`（wuqing 微架构）。
**范围**：M21 流水线里程碑的 **gem5 Minor 线**；`rtl-wuqing` 线见 `ADR-0069`（wuqing 首期只面向 Tiny，无 cache/MMU——用户 2026-12-08 裁定）。

## Context（背景）

M21 定位为「gem5 Minor + rtl-wuqing 两条线」，`golden = wuming RTL`，Minor 与 wuqing 各自先对齐再对比。盘上事实（2026-12-08 核实，可直接引用）：

- gem5 现状只有 `DadaoAtomicSimpleCPU`（`src/arch/dadao/DadaoCPU.py`）与 `DadaoTimingSimpleCPU`（写在 `configs/dadao/se.py` 里），`se.py`/`fs.py` 的 `--cpu-type` 只有 `atomic/timing`（D07）。
- `DadaoInst::initiateAcc()` 目前**同步调用 `execute()`**，`completeAcc()` 未实现；timing 的数据访问走 `functionalMem()`（`translateAtomic`/`translateFunctional` 后经 `physProxy` 功能读写），**不产生 packet**（`m16-gem5-006/015`、`m20-gem5-025` 口径）。
- Minor 的 LSQ（`src/cpu/minor/lsq.cc`/`execute.cc`）调 `initiateAcc` 发请求、`completeAcc` 收包 ⇒ **接 Minor 前必须先补真正的两阶段访存**（`ADR-0057` D1–D3 的欠账；该 ADR 已 Accepted 但明确「Minor/O3 若要接入，需另立 ADR」）。
- 逐指令 trace 格式已存在（`idl/docs/trace-format.md`），字段 `pc/insn/id/dst/val/exc`（`cycle` 只报告不参与功能比对）；**生产者只有 IDL（`idl_exec_trace.py`）与 QEMU（`idl_qemu_trace.py`）**。gem5 侧只有 `--trace-cpu` 的 PC/MODE 观测；RTL 侧已有 `WumingCore` 的 `exec`/`excp`/`wb-apply` printf——`wb-apply` 打印 `rd/rb/rf/ra` 的 en/idx（**目的寄存器名 = `dst`**）、`excp` 打印 cause/ip/info/vector（**异常对象 = `exc`**），**但无写回值（`val`）与 `id` 字段级投影**（`m21-chipyard-025` 补）。
- 周期表 `docs/core-wuming-cycle-model.md` **263 id**（206 静态行 + 57 动态行）绑定 `TimingSimpleCPU` + wuming SRAM（functionalMem 数据侧 + 表值记账），不能直接搬到 Minor/wuqing（用户裁定：周期表必须重新标定）。
- **Kaiwu-Tiny 没有 memory，只有 SRAM**（`spec/Kaiwu` + `contracts/machine.yaml`）：8 KiB BootROM + 256 KiB 主 SRAM + 8 KiB hmon SRAM；无 DDR/cache/PTW/MMU（`ptw:false`/`cache:false`）。gem5 Tiny 用 `NoncoherentXBar + SimpleMemory` 模拟 SRAM（`sram_round_trip=4`、`xbar_latency=4`、`beat_bytes=8`、`fetch_beats=8`）。
- 频率目标（2026-12-14 重整前背景；新口径见 D6）：当时记保 50 MHz、冲 100 MHz（M19 资源基线 LUT 68551 / FF 37858；50 MHz WNS +3.165、100 MHz −1.569）。gem5 是功能 + 结构时序模型，不直接承载 FPGA WNS；**2026-12-14 用户裁定后 100 MHz 不作目标、50 MHz 不作退化目标，频率实测只记录**（见 `ADR-0069` D4）。

## Decision（决策）

- **D1 流水线结构边界（fetch/decode/execute/lsq/commit 与 DADAO 的对应）**：**不新写流水线结构**，复用 gem5 `MinorCPU` 内建的五段（fetch2/decode/execute/lsq/commit）。DADAO 侧只需提供两件事：① `StaticInst` 的两阶段接口（`initiateAcc` 发请求 / `completeAcc` 收包，见 D2）；② 分类接口（`isControl`/`isMemRef`/`isUncondCtrl`/`isDirectCtrl`/`isIndirectCtrl` 等）供 Minor 前端与分支预测使用——当前只设了 `IsLoad/IsStore/IsAtomic/IsInteger/IsFloating/IsInvalid/IsNonSpeculative`（D21 相关），需核对补齐。**已确认（2026-12-09）**：Minor 初版**关分支预测器（BP off）**，只验功能与结构时序；RAS 仍按架构状态实现，预测器后加。
- **D2 两阶段访存 + `ldm/stm` 宏操作在 Minor 下的语义**：单元素 `ld`/`st`（各宽度）与 `lr`/`sc` 的访存部分，每条指令一次 `initiateAcc` 发请求、一次 `completeAcc` 收响应后写回/完成；**不需要续跑机制**。`ldm`/`stm` 按 `ADR-0057` D3 做**宏操作展开**：解码产出宏操作对象，N 元素各为一个微操作（`microPC` 记元素序号），每个微操作走自己的 `initiateAcc`/`completeAcc` ⇒ N 次真实往返；`fetchMicroop` 复用同一次取指，**不增加取指次数**。**stats 口径必须显式定义**（`numInsts`/`numMacroInsts`）。`DADAO-12` 允许多元素指令部分生效 ⇒ **不造回滚**。**待用户确认**：`lr`/`sc` 的保留集与 ACQUIRE/RELEASE 如何在 LSQ 原子语义下对齐。
- **D3 精确异常 / 中断入口（已确认 2026-12-09：首期不迁投递点）**：DADAO 的异步进入当前在 `execute()` 里做指令边界投递（`nodeDeliverAsync`、`hasPendingSignal`），这是 `TimingSimpleCPU`/`AtomicSimpleCPU` 的粒度。**首期保留该投递点、不迁到 Minor 的 commit 语义**（Tiny 无 async，无实际影响；Vast/异步后置）。Minor 的 commit 点仍是精确异常边界（结构时序参考口径），但 `002` 不实施 commit 语义迁移。
- **D4 SE/FS 复用边界（2026-12-09 确认；2026-12-13 修订：Vast FS 纳入本期）**：SE 与 FS 复用 `DadaoMinorCPU`/`DadaoFsMinorCPU`；Vast FS 新增 `DadaoNodeMinorCPU`（`BaseMinorCPU` + `DadaoNodeMMU`），复用现有 NodeMMU/NodeTLB，**不新建第二套 TLB/MMU**；Tiny 路径不变。两阶段访存在 SE 走 `SETranslatingPortProxy`，FS 走 `translateTiming`（Tiny `FsTlb` / Vast `NodeTLB`）。Vast×Minor 拆三件：`m22-gem5-002`（类/配置/冒烟）→ `003`（功能对拍）→ `004`（时序口径/门控）。**仍待用户确认**：两阶段数据侧走 `NoncoherentXBar` 三档时延是否与 `sdd/data/wuming-cycles.yaml` 的 `memory_system` 块共用。
- **D5 周期表口径（哪些行保留、哪些交给 Minor）**：把 263 id 表**按「核型号 × 指令族」分层**（`wuming` / `minor` / `wuqing`）。Minor 只保留**非访存**表值（访存交给 LSQ + 内存系统，避免与流水/内存系统双重计费）。
  - **D5① 已确认（2026-12-08）：开关式，默认 off**。两阶段由配置开关控制：`TimingSimpleCPU` 默认 **off**（继续 functionalMem + 周期表值，`m16-gem5-006/012/018` 基线保留）；`Minor` 走 **on**。开关 on 时 C/D 类访存表值在同一开关下清零（避免「真实往返 + 表值」双重计费）。分工写死：`m21-gem5-001` 实现**开关 + 清零钩子**，`m21-gem5-004` 负责**周期表分层与重标**。无 001-b，`m16` 基线不作废（默认 off 时保留）。
  - **D5② 待用户确认**：非访存表值在 Minor 流水线下是否仍以 `extraExecLatency` 记账，还是退化为「只用于比值报告」（建议：只保留访存清零、非访存仍用 `extraExecLatency`，输出比值报告不设阈值——`ADR-0057` D6 的延续）。
- **D6 频率/时序口径（2026-12-14 修订）**：gem5 Minor 只提供**功能 + 结构时序**参考（比值报告，不设阈值）；**rtl-wuqing 侧不再以 50/100 MHz 作为目标或退化目标**（`ADR-0069` D4 修订：100 MHz 不作目标、50 MHz 也不是可接受的退化目标），其结构判据 = 跨模块/长组合锥寄存边界或 MCP，频率实测只作记录；本 ADR 不把 gem5 数字当 FPGA 频率判据。
- **D7 Minor 与 wuqing 的关系（已确认 2026-12-08；2026-12-14 修订）**：**一份共享微架构规格 + 两套实现 + 最后比值对时序**。一份微架构规格同时约束 Minor 配置与 wuqing RTL（功能段数/宽度/旁路/scoreboard/分支惩罚/SRAM 延迟/多周期单元延迟同源）；功能 golden = wuming RTL；Minor 只作**结构时序参考**，不承诺逐拍一致；最后比较每指令/每循环拍数的**比值与分布**，不设逐拍相等阈值。承载见 `ADR-0069` D1 与 `m21-chipyard-024`。**2026-12-14 修订**：wuqing 按 Rocket 结构重整后，wuqing 侧受新结构影响的周期项（分支惩罚、旁路延迟、多周期单元延迟、块模型、重定向惩罚等）**待新结构实测重标**（`ADR-0069` D1/D2；详见 `docs/core-wuqing-microarch.md` §6.3/§7），重标前不以旧值作同源门控或通过依据；`sdd/data` 契约现场同值项 S8（SRAM 延迟 4）/S10（beat 宽度 8）同值同源保持；**S9/S11 判不同源（未对齐登记）**：Rocket `Frontend.scala` 没有 `fetch_beats`/`xbar_latency` 这两个核内参数；`xbar_latency=2` 属 gem5 Minor `NoncoherentXBar` 内存系统建模（wuqing RTL 未使用该值），`fetch_beats=1` 属 wuming 去切段后直接取指口径，wuqing 用自身 outstanding fetch slot 结构参数 `fetchBeats`（`require>=2`，当前 8）；S9/S11 不作门控通过依据。

## Rationale（理由）

- **为什么复用 MinorCPU 结构而非自写**：DADAO 不新造流水线，Minor 已是 gem5 内建顺序 in-order 流水线，与 `wuqing`（IF-ID-EX-MEM-WB 顺序单发射）结构同源（`core-implementation-tiers.md §2`）；自写会引入「第三套流水线实现」破坏「同一微架构族参数化」不变量。
- **为什么两阶段必须先于 Minor**：Minor 的 LSQ 调 `initiateAcc`/`completeAcc`，DADAO 现在 `completeAcc` 未实现、数据走 functionalMem 不产 packet ⇒ Minor 的 LSQ 拿不到请求/响应，接上是空转。
- **为什么 `ldm/stm` 必须宏操作展开**：一条 `StaticInst` 只允许一次 `initiateAcc`/一次 `completeAcc`，`ldm`/`stm` 是「一条指令搬 N 元素」，必须展开为 N 微操作才能各自往返（`ADR-0057` D3）。
- **为什么周期表访存类必须交给 Minor 的 LSQ/内存系统**：不清零就是「真实内存往返 + 表里的 8 拍」双重计费，`numCycles` 系统性偏大且无法解释（`ADR-0057` D4 的同一理由，搬到 Minor）。
- **为什么两阶段用开关、默认 off**：`TimingSimpleCPU`（wuming 对齐）的 `m16-gem5-006/012/018` 基线是 functionalMem + 表值口径；开关 off 保住基线不返工，on 才启用两阶段 + 清零，两个口径可切换对比。

## 被否方案

- ① 在 `src/cpu/minor/**` 给 DADAO 加私有 hook（改 CPU 框架边界，跨模块、升级成本高）。
- ② 保留 functionalMem 数据侧、让 Minor 的 LSQ 空转（Minor 沦为「半套时序」，与 M21 定位冲突）。
- ③ 自写 DADAO 顺序流水线核类替代 Minor（破坏「复用 gem5 结构、不新造」的 DRY 原则）。
- ④ 把周期表 263 id 原样搬到 Minor（`TimingSimpleCPU` + wuming SRAM 口径与 Minor 流水/内存系统双重计费）。
- ⑤ 两阶段无开关直接切 `TimingSimpleCPU`（推翻 `m16-gem5-006/012/018` 基线、无对比口径，被 D5① 的开关式取代）。

## Consequences（影响）

- **正面**：Minor 获得真实两阶段访存 + LSQ 结构时序；`numCycles` 构成可解释（取指 + 数据 + 非访存表值）；与 wuming RTL 的比值报告有据可依。
- **负面/约束**：`DadaoInst::execute()` 需重构为可续跑；周期表需分层重标（004）；中断/异常投递点首期不迁（D3 已确认，Vast/异步后置）。
- **不变**：`AtomicSimpleCPU` 路径（同步 `execute()`、逐字节不变）与其既有基线；`TimingSimpleCPU` 默认 off 的基线；`spec/`、`.tao/contracts/`、版本号零改动。

## 状态说明

2026-12-08 由架构师起草（触发：用户 2026-12-08 裁定「先派 gem5 Minor」+ 6 条口径 + 后续 2 条拍板）。`m21-gem5-001` 采用「**开关式、默认 off**」的 D5-无关验收 ⇒ **可先行，不依赖本 ADR 的 D1/D3/D4/D5②**；D5① 已确认（开关式默认 off），无 001-b、`m16` 基线不作废。`m21-gem5-002` 起涉及 Minor 结构/周期表口径的实现，须在本 ADR 相关 decision（D1/D3/D4/D5②）确认后方可实施。**2026-12-09 用户已确认 D1/D3/D4**（BP off、首期不迁投递点、首期只 Tiny；**2026-12-13 修订 D4：Vast FS 纳入本期**），故 `m21-gem5-002` 的结构/配置口径已就绪；仅 D2（`lr`/`sc` 原子语义）与 D5②（非访存表值口径）仍待确认。**2026-12-14 用户裁定**：wuqing 按 Rocket 结构重整（`ADR-0069` D1/D2/D4 修订），不再以 50/100 MHz 为目标、频率只记录；据此同步修订 D6/D7 的频率与同源表参数待重标表述（D6 仍待确认，D7 关系不变）。

逐条确认进度：

- D1 流水线结构边界 —— ✅ 已确认（2026-12-09：BP off，RAS 仍架构状态，预测器后加）
- D2 两阶段 + 宏操作语义 —— ⏳ 待确认（`lr`/`sc` 原子语义）
- D3 精确异常 / 中断入口 —— ✅ 已确认（2026-12-09：首期不迁投递点，Vast/异步后置）
- D4 SE/FS 复用边界 —— ✅ 已确认（2026-12-09 首期只 Tiny；**2026-12-13 修订：Vast FS Minor 纳入本期，拆 `m22-gem5-002/003/004`**）；xbar 时延共用 ⏳ 待确认
- D5 周期表口径 —— D5① ✅ 已确认（2026-12-08 开关式默认 off）；D5② ⏳ 待确认；**2026-12-16 用户裁定后整体不再适用（superseded）**：gem5 不再维护 wuming-cycle，Minor 不读/不施加周期表，原 `--wuming-cycles`/`--cycle-table`/`--two-phase` 与 `extraExecLatency` 已删除
- D6 频率/时序口径 —— ⏳ 待确认（现行 Minor 周期只报告结构时序与 RTL 比值，不设阈值）
- D7 Minor/wuqing 关系 —— ✅ 已确认（2026-12-08）

**2026-12-16 用户裁定记录（只写状态与范围变化，Decision 语义变更须用户另行确认）**：`AtomicSimpleCPU` 继续承担功能测试；原 `TimingSimpleCPU` 位置（含 longrun）改为 `MinorCPU`（Tiny/Vast FS、Vast SE）；gem5 内不再维护 `wuming-cycle`（`sdd/data/wuming-cycles.yaml` 保留为 RTL/历史口径）。因此：
- D5①/D5② 的分层/清零/非访存表值口径不再适用（Minor 运行期只计结构时序 + 内存系统）；
- D4 的「xbar 时延与 `memory_system` 块共用」改为显式常量 `MEM_LATENCY=4`/`XBAR_LATENCY=2`/`BEAT_BYTES=8`（同值、不读表，可用 CLI 覆盖）；
- D2 的 `ldm/stm` 宏操作展开与两阶段 LSQ 路径已在 Minor 落地；D3 异步中断投递点仍为首期口径（原 `arch-hart-004` KNOWN-DIFF 已由 Minor PASS 消解）；
- D1/D2/D3/D4/D6/D7 其余语义未被本次裁定改写。
