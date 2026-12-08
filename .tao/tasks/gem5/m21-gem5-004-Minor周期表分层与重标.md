# m21-gem5-004: Minor 周期表分层与重标

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-002`（Minor 能跑）；实测数据依赖 `m21-gem5-003`（有 Minor 对拍基准）
**可并行分片**：否（周期表生成器 `tools/gem5/gen_wuming_cycles.py` + `docs/core-wuming-cycle-model.md` 单写；与其它 gem5 任务串行/stacked）
**预估**：4–6 h（粗估）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + chipyard RTL 实测数据）

## 背景

- `docs/core-wuming-cycle-model.md` **264 行**绑定 `TimingSimpleCPU` + wuming SRAM（functionalMem 数据侧 + 表值记账），不能直接搬到 Minor/wuqing（用户裁定 5：周期表必须重新标定）。
- 周期表钩子 `ISA::extraExecLatency` 唯一调用点是 `src/cpu/simple/timing.cc`；Minor 有自己的 execute/lsq 时序，非访存指令的「拍数」如何映射到 Minor 流水线需重新定义。
- 用户裁定 3/5：频率保 50 MHz 冲 100 MHz；周期按 RTL 实测（不作 gem5 反推）。

## 范围

1. 把 264 行表拆成「**核型号 × 指令族**」分层（`wuming` / `minor` / `wuqing` 各一行或各一表）。
2. Minor 只保留**非访存**表值（访存交给 LSQ + 内存系统），避免与流水/内存系统双重计费。
3. 输出 Minor 与 RTL 的**比值报告**（不设阈值，延续 `ADR-0057` D6）。

## 接口规范

- 输入：`docs/core-wuming-cycle-model.md` + `tools/gem5/gen_wuming_cycles.py` + `src/arch/dadao/wuming_latency.hh`。
- 输出：分层后的周期表结构 + Minor 的非访存表值口径 + 比值报告。
- 约束：不改 `spec/`、契约版本号；周期表数值必须来自实测（gem5 模拟或 RTL trace），禁推断/设计值；不设比值阈值。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 分层结构落盘（`docs/core-wuming-cycle-model.md` 或新分层文档 + 生成器），Minor 行的表值与非访存指令一一对应，无双重计费路径。
2. `tools/gem5/gen_wuming_cycles.py --check` / `make check-wuming-cycles` 在新分层下 rc=0。
3. 比值报告：Minor 与 RTL 的 `numCycles` 比值（记录值，不设阈值），非访存指令族逐族列出。
4. **注入**：把某族表值改错或制造双重计费 ⇒ `check-wuming-cycles` 或比值异常 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**` + `docs/core-wuming-cycle-model.md`（或分层文档）+ `tools/gem5/gen_wuming_cycles.py`（+ 本任务书）；私有 gem5 树构建，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。注意：本件涉及 `tools/` 与 `docs/`，若与其它会话并行改这些共享文件需串行。

## 待裁定

- **T1（核心口径，联动 `ADR-0068` D5）**：非访存指令的「表值」在 Minor 流水线下是否仍有意义（Minor 有 fetch/decode/execute 流水级，单条指令的 exec 拍数 ≠ 流水线吞吐）；建议最小口径 =「只保留访存清零 + 非访存仍用 `extraExecLatency`，输出比值报告不设阈值」。
- **T2**：`TimingSimpleCPU`（wuming 对齐）的周期表是否随 `m21-gem5-001` 的两阶段一并切换（访存类清零）——若切，`m16-gem5-006/012/018` 实测作废需重标；若不切，两阶段仅 Minor 使用、`TimingSimpleCPU` 保持现状。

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
