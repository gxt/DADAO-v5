# m21-gem5-004: Minor 周期表分层与重标

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-002`（Minor 能跑）；实测数据依赖 `m21-gem5-003`（有 Minor 对拍基准）；开关+清零钩子由 `m21-gem5-001` 提供
**可并行分片**：否（周期表生成器 `tools/gem5/gen_wuming_cycles.py` + `docs/core-wuming-cycle-model.md` 单写；与其它 gem5 任务串行/stacked）
**预估**：4–6 h（粗估）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树 + chipyard RTL 实测数据）

## 背景

- `docs/core-wuming-cycle-model.md` **263 id**（206 静态行 + 57 动态行）绑定 `TimingSimpleCPU` + wuming SRAM（functionalMem 数据侧 + 表值记账），不能直接搬到 Minor/wuqing（用户裁定：周期表必须重新标定）。
- 周期表钩子 `ISA::extraExecLatency` 唯一调用点是 `src/cpu/simple/timing.cc`；Minor 有自己的 execute/lsq 时序，非访存指令的「拍数」如何映射到 Minor 流水线需重新定义。
- **D5① 已确认（2026-12-08，开关式默认 off）**：`m21-gem5-001` 已实现**开关 + C/D 类访存表值清零钩子**；本件负责**周期表分层与重标**（含 Minor 行只保留非访存表值、输出与 RTL 的比值报告）。
- 用户裁定 3/5：频率保 50 MHz 冲 100 MHz；周期按 RTL 实测（不作 gem5 反推）。
- **基线红（2026-12-08 现场复核两次 rc=2）**：`make check-wuming-cycles` 的 `artifact-up-to-date` 断言报 `contracts/wuming-cycles.yaml 与现解析结果不一致（需重跑生成器）`；`.hh`/`.cc` 已一致，仅 YAML 漂移。本件开工**先处置基线红**：重跑生成器修漂移（若漂移来自 `docs/core-wuming-cycle-model.md` 的合法改动则同步；若来自手改 YAML 则回滚），或按 KNOWN-RED 口径记录并证明「错误集逐行相同」。

## 范围

1. 把 263 id 表拆成「**核型号 × 指令族**」分层（`wuming` / `minor` / `wuqing` 各一行或各一表）。
2. Minor 只保留**非访存**表值（访存交给 LSQ + 内存系统），避免与流水/内存系统双重计费；沿用 `m21-gem5-001` 的开关+清零钩子（开关 on 时 C/D 类访存表值=0）。
3. 输出 Minor 与 RTL 的**比值报告**（不设阈值，延续 `ADR-0057` D6）。

## 接口规范

- 输入：`docs/core-wuming-cycle-model.md` + `tools/gem5/gen_wuming_cycles.py` + `src/arch/dadao/wuming_latency.hh` + `m21-gem5-001` 的开关/清零钩子。
- 输出：分层后的周期表结构 + Minor 的非访存表值口径 + 比值报告。
- 约束：不改 `spec/`、契约版本号；周期表数值必须来自实测（gem5 模拟或 RTL trace），禁推断/设计值；不设比值阈值。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 分层结构落盘（`docs/core-wuming-cycle-model.md` 或新分层文档 + 生成器），Minor 行的表值与非访存指令一一对应，无双重计费路径。
2. `tools/gem5/gen_wuming_cycles.py --check` / `make check-wuming-cycles` 在新分层下 rc=0（**含基线红处置**：先修 YAML 漂移，或 KNOWN-RED + 错误集逐行相同，二者取一并写完成区）。
3. **机械 FAIL 路径**：生成器/校验脚本加一条断言「**Minor 行里访存族（C/D/E 类）表值 = 0**」——注入（给 Minor 某访存族填非零表值）⇒ 断言 FAIL；还原 ⇒ 回绿。这不是空断言：它防的是「真实 LSQ 往返 + 表值」双重计费回归。
4. 比值报告：Minor 与 RTL 的 `numCycles` 比值（记录值，不设阈值），非访存指令族逐族列出。
5. `m21-gem5-001` 的开关回归：默认 off 时 `check-wuming-cycles` 仍 rc=0（wuming 基线不受影响）。

## 约束

只改 `components/gem5/patches/**` + `docs/core-wuming-cycle-model.md`（或分层文档）+ `tools/gem5/gen_wuming_cycles.py`（+ 本任务书）；私有 gem5 树构建，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。注意：本件涉及 `tools/` 与 `docs/`，若与其它会话并行改这些共享文件需串行。

## 待裁定

- **T1（D5②，联动 `ADR-0068`）**：非访存指令的「表值」在 Minor 流水线下是否仍有意义（Minor 有 fetch/decode/execute 流水级，单条指令的 exec 拍数 ≠ 流水线吞吐）；建议最小口径 =「只保留访存清零 + 非访存仍用 `extraExecLatency`，输出比值报告不设阈值」。
- **T2**：`TimingSimpleCPU`（wuming 对齐）的基线（`m16-gem5-006/012/018`）在开关默认 off 下保留——本件是否需在开关 on 下对 wuming 基线做一次「访存类清零」的参考重测（仅记录、不作废 off 基线）。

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
