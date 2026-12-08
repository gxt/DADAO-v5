# m21-gem5-001: gem5 Minor 前置——真正两阶段访存（`initiateAcc`/`completeAcc`）+ `ldm/stm` 宏操作展开

**模块**：gem5
**项目里程碑**：M21
**依赖**：无（`ADR-0057` D1–D3 的欠账；本件不依赖 `ADR-0068` 的 D1/D5 口径，可先行）
**可并行分片**：否（`components/gem5` + `.work/source/gem5` 单写者；`inst.cc` 是核心单文件）
**预估**：6–8 h（粗估；无同类两阶段重构的实测中位数，参照 `m20-gem5-025` 4–6 h 但本件结构性改动更重）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树；DADAO 实跑 + trace 对比）

## 背景（盘上事实，2026-12-08 核实）

- `DadaoInst::initiateAcc()`（`components/gem5/patches/src/arch/dadao/inst.cc.patch`）目前**同步调用 `execute()`**，`completeAcc()` **未实现**；timing 的数据访问走 `functionalMem()`（`translateAtomic`/`translateFunctional` 后经 `physProxy` 功能读写），**不产生 packet**（`m16-gem5-006/015`、`m20-gem5-025` 口径）。
- Minor 的 LSQ（`src/cpu/minor/lsq.cc` / `execute.cc`）调 `initiateAcc` 发请求、`completeAcc` 收包 ⇒ **接 Minor 前必须先补真正的两阶段访存**（`ADR-0057` D1–D3 的欠账）。
- `ADR-0057` 已 Accepted，但范围收窄为 Kaiwu-Tiny 的 `TimingSimpleCPU`，明确「Minor/O3 若要接入，需另立 ADR」（`ADR-0068`）。
- 每条 32 位指令 = 一个 `StaticInst`（`ExtMachInst = uint32_t`、PC 步进 `+4`）；单元素访存（`ld`/`st` 各宽度、`lr`/`sc` 的访存部分）一次 `initiateAcc`/一次 `completeAcc`，无需续跑；`ldm`/`stm` 是「一条指令搬 N 元素」，必须宏操作展开（`ADR-0057` D3）。

## 范围

1. **真正的两阶段**（`inst.cc`）：单元素访存指令在 `initiateAcc` 发请求（经 `ExecContext::readMem/writeMem` 或等价 timed 路径）、`completeAcc` 收响应后写回目标寄存器/完成状态；不再同步 `execute()` 一锅端。
2. **`ldm`/`stm` 宏操作/微操作展开**：解码产出宏操作对象，N 元素各为一个微操作（`microPC` 记元素序号），每个微操作走自己的 `initiateAcc`/`completeAcc` ⇒ N 次真实往返；`fetchMicroop` 复用同一次取指，**不增加取指次数**。
3. **`AtomicSimpleCPU` 逐字节不变**：两阶段只在 timing 类 CPU 生效；atomic 保持同步 `execute()`、行为逐字节不变。
4. **`TimingSimpleCPU` 回归不得退化**（口径见「待裁定 T1」）。

## 接口规范

- 输入：现有 DADAO `StaticInst`（`inst.hh`/`inst.cc`）+ `ADR-0057` D1–D3。
- 输出：可续跑的两阶段 `StaticInst`（`initiateAcc` 发请求、`completeAcc` 收包）；`ldm`/`stm` 宏操作 + 微操作对象。
- 约束：不改 `src/cpu/simple/**` 与 `src/cpu/minor/**` 框架边界（除非必要并披露越界）；不改 `spec/`、`.tao/contracts/`、版本号。

## 验收标准（每条可执行，含「注入 → FAIL → 还原 → 回绿」）

1. `system.mem` **数据侧包数 > 0**（两阶段路径下 `ld`/`st` 确实走了内存系统）——与现状 functionalMem（0 包）对照；单元素与块传送都验证。
2. `AtomicSimpleCPU` 逐字节不变：同一 ELF 在 atomic 下输出/退出码改前改后逐字节一致。
3. `TimingSimpleCPU` 回归：同一 ELF 的 `numCycles` 方向与量级自洽（记录改前/改后两值）；或按「待裁定 T1」的裁定明确口径为「不变」。
4. `ldm`/`stm` 宏操作展开后 **atomic 语义与展开前等价**（宏操作在 atomic 下必须与展开前一致）。
5. **注入**：把两阶段关掉（回 `functionalMem`）⇒ 数据侧包数回 0 / Minor 相关路径 FAIL；`cp`+md5 还原 ⇒ 回绿（禁 git 还原）。
6. stats 口径（`numInsts`/`numMacroInsts`）显式定义并写进完成区。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 必须是主工作树软链；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径（统一写「运行期证据目录内的 `run.sh`」）；日志命名 `<TASK-ID>-<purpose>.log`；禁 `pkill -f`。

## 待裁定

- **T1（核心口径，联动 `ADR-0068` D5）**：两阶段落地后，`TimingSimpleCPU` 的 `ld`/`st` 是否同步切换到两阶段 + 清零周期表 C/D 类（`ADR-0057` D4 口径），还是**保持 functionalMem + 表值现状、仅 Minor 用两阶段**？推荐：001 默认保持 `TimingSimpleCPU` 现状（回归零退化），两阶段由 Minor 触发；周期表口径交 `m21-gem5-004`。
- **T2**：`lr`/`sc` 在 Minor 下的两阶段与原子性（保留集 + ACQUIRE/RELEASE）如何对齐 LSQ 的原子语义（保留集是否仍 ISA 层持有 + `invalidatePeerReservations`）。
- **T3**：两阶段数据侧包走 `NoncoherentXBar` 的三档时延（frontend/forward/response）是否与 `contracts/wuming-cycles.yaml` 的 `memory_system` 块共用同一份（`mem_latency`/`xbar_latency`/`beat_bytes`）。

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
