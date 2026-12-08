# m21-gem5-003: Minor 功能对拍（逐指令 trace，golden = wuming RTL）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-001`（两阶段）+ `m21-gem5-002`（Minor 能跑）+ `m21-chipyard-025`（RTL golden trace producer）
**可并行分片**：否（同一 `components/gem5` 组件 + 同一 gem5 trace producer；对拍用例跑批可节点并行但实现串行）
**预估**：6–8 h（粗估；gem5 侧 producer 落地 + ≥20 例对拍调试；RTL producer 已拆出到 `m21-chipyard-025`）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树；chipyard RTL 侧 golden 由 `m21-chipyard-025` 提供）

## 背景

- 逐指令 trace 格式已存在（`idl/docs/trace-format.md`）：字段 `pc/insn/id/dst/val/exc`，`cycle` 只报告不参与功能比对；`dst/val` 是写回集合，**「同值写回不列出」**，`rb0`/`rd0` 永不列出。
- **生产者现状（盘上事实）**：IDL（`idl_exec_trace.py`）与 QEMU（`idl_qemu_trace.py`）两侧已实现。gem5 侧只有 `--trace-cpu` 的 PC/MODE 观测（`ISA::traceInstruction`），**无字段级 trace**。
- **RTL 侧已有观测，但缺值**：`WumingCore.scala.patch:3449` 的 `wb-apply` printf 已打印 `rd=${wbRdEn}/${wbRdIdx} rb=… rf=… ra=… fcsr=… ra0=… rasop=…`（**目的寄存器名 = `dst`**）、`:2208` 的 `excp` printf 已打印 cause/cause_ip/info/vector（**异常对象 = `exc`**）、`exec` printf 已打印 ip/inst（`pc`/`insn`）。**缺的是 `val`（写回值）与 `id` 字段级投影**——由 `m21-chipyard-025` 补齐（RTL golden trace producer，本件依赖它，已拆件）。
- `golden = wuming RTL`；Minor 与 wuming 各自先对齐再对比（`discussing.md` M21 定位）。Kaiwu-Tiny 无 memory、只有 SRAM（`spec/Kaiwu` + `contracts/machine.yaml`），RTL 侧访存对象是 SRAM。

## 范围

1. **gem5 侧逐指令 trace producer**：把 Minor（及 atomic 参照）退休指令投影成 `pc/insn/id/dst/val/exc` 字段（复用 `idl/docs/trace-format.md` 口径）。
2. **定向 ≥20 例** + 与 wuming RTL（`m21-chipyard-025` 产出）的 trace 逐字段比对；SE/FS 各自口径；不合格能定位到指令序号/字段。
3. 不承担 RTL 侧 producer（已拆到 `m21-chipyard-025`）；本件消费 `m21-chipyard-025` 的 RTL 侧字段级 trace。

## 接口规范

- 输入：`idl/docs/trace-format.md`；gem5 `inst.cc` 退休点；`m21-chipyard-025` 的 RTL 侧 trace。
- 输出：gem5 侧 trace producer + 比对脚本 + ≥20 例报告。
- 约束：不改既有字段语义；`cycle` 只报告；golden = wuming RTL；禁同源自比（两侧同二进制）、禁恒真。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. gem5 侧 producer 输出字段与 `idl/docs/trace-format.md` 逐字段一致（自检：`rb0`/`rd0` 不列、写回集合口径、异常对象）。
2. ≥20 例逐字段比对 PASS（记录真实 verdict/槽数/墙钟）；失败能定位到指令序号/字段（`seq` 定位 + 字段 diff）。
3. SE 与 FS 各自口径分开报告。
4. **注入**：故意错一个字段（如 `dst` 排序或 `val` 值）⇒ 比对 FAIL 且能定位到该字段；`cp`+md5 还原 ⇒ 回绿。
5. 禁同源自比（两侧同二进制/同文件一致不算证据）、禁恒真断言。

## 约束

gem5 侧只改 `components/gem5/patches/**`；不直接改 `components/chipyard/**`（RTL producer 归 `m21-chipyard-025`）；私有树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：≥20 例的选例口径（覆盖指令族/访存/控制/异常）；是否复用 `tests/inst/**` 镜像（272 个 opcode 镜像）作基础选例。
- **T2**：异常对象 `exc` 在 RTL 侧投影的字段映射（`excp` printf 的 cause/cause_ip/info 与 `idl/docs/trace-format.md` 的 `cfx`/`cause`/`ip`/`info` 逐字段对应），由 `m21-chipyard-025` 定义、本件消费，需对表。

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
