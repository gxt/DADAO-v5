# m21-gem5-003: Minor 功能对拍（逐指令 trace，golden = wuming RTL）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-001`（两阶段）+ `m21-gem5-002`（Minor 能跑）；RTL 侧 trace producer 依赖 chipyard 组件（见待裁定 T1）
**可并行分片**：否（同一 `components/gem5` 组件 + 同一 trace producer；用例跑批可节点并行但实现串行）
**预估**：8–12 h（粗估；含 gem5 侧与 RTL 侧两个 trace producer 落地 + ≥20 例对拍调试）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树；chipyard RTL 侧 golden）

## 背景

- 逐指令 trace 格式已存在（`idl/docs/trace-format.md`）：字段 `pc/insn/id/dst/val/exc`，`cycle` 只报告不参与功能比对；`dst/val` 是写回集合，`rb0`/`rd0` 永不列出。
- **生产者现状**：只有 IDL（`idl/tools/idl_exec_trace.py`）与 QEMU（`idl/tools/idl_qemu_trace.py`）。gem5 侧只有 `--trace-cpu` 的 PC/MODE 观测（`ISA::traceInstruction`），RTL 侧只有 `WumingCore` 的 `printf exec ip/inst/cycle`——**两侧均无 `dst/val/exc` 字段级 trace**。
- `golden = wuming RTL`；Minor 与 wuming 各自先对齐再对比（`.tao/knowledge/discussing.md` M21 定位）。

## 范围

1. **gem5 侧逐指令 trace producer**：把 Minor（及 atomic 参照）退休指令投影成 `pc/insn/id/dst/val/exc` 字段（复用 `idl/docs/trace-format.md` 口径）。
2. **wuming RTL 侧逐指令 trace producer（golden 侧）**：把 `WumingCore` 的 exec 观测扩展/投影成同字段（`dst/val/exc`）。
3. **定向 ≥20 例** + 与 wuming RTL 的 trace 逐字段比对；SE/FS 各自口径；不合格能定位到指令序号/字段。

## 接口规范

- 输入：`idl/docs/trace-format.md`；gem5 `inst.cc` 退休点；`WumingCore.scala` exec 观测点。
- 输出：两侧 trace producer + 比对脚本 + ≥20 例报告。
- 约束：不改既有字段语义；`cycle` 只报告；golden = wuming RTL；禁同源自比（两侧同二进制）、禁恒真。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 两侧 producer 输出字段与 `idl/docs/trace-format.md` 逐字段一致（自检：`rb0`/`rd0` 不列、写回集合口径、异常对象）。
2. ≥20 例逐字段比对 PASS（记录真实 verdict/槽数/墙钟）；失败能定位到指令序号/字段（`seq` 定位 + 字段 diff）。
3. SE 与 FS 各自口径分开报告。
4. **注入**：故意错一个字段（如 `dst` 排序或 `val` 值）⇒ 比对 FAIL 且能定位到该字段；`cp`+md5 还原 ⇒ 回绿。
5. 禁同源自比（两侧同二进制/同文件一致不算证据）、禁恒真断言。

## 约束

gem5 侧只改 `components/gem5/patches/**`；RTL 侧只改 `components/chipyard/patches/**`（若 T1 裁定本件做 RTL producer）；私有树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1（关键）**：RTL 侧 trace producer（golden）是**本件做**，还是另立 chipyard 任务？它依赖 `components/chipyard`（与 `components/gem5` 不同写者，理论上可与 gem5 侧并行）。若本件做，则本件跨 gem5 + chipyard 两组件，需与主会话确认是否拆两件或接受跨组件单件。
- **T2**：≥20 例的选例口径（覆盖指令族/访存/控制/异常）；是否复用 `tests/inst/**` 镜像（272 个 opcode 镜像）作基础选例。
- **T3**：异常对象 `exc` 在 RTL 侧的观测可行性（`WumingCore` printf 目前无异常帧 dump，需扩展 `excp_cause`/`excp_cause_ip`/`excp_cause_info` 观测）。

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
