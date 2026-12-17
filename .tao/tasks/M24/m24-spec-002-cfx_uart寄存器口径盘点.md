# m24-spec-002: cfx_uart 寄存器口径盘点

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：是（只读盘点，不改规范/代码）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

`discussing.md` 跨里程碑待裁项：`DADAO-12 §4.10 cfx_uart` 正文只写「参照硬件协议」无寄存器字段/波特率/status 定义，也无 UART 合约；Linux 驱动已迁，Vast 实现 `cfx61`（UART32/33 + `cg16`），spec 正文仍空。用户 2026-12-18 裁定：**先只做盘点不改规范**，待用户逐条确认后再改 spec/合约。

## 目标 / 范围

1. 盘点现有事实（只读，不改任何入库规范/代码）：
   - `sdd/spec/DADAO-12-SEE-主管系统运行环境.md §4.10`、`sdd/contracts/contract-see.md` 及相关 `Kaiwu`/寄存器矩阵中关于 `cfx_uart`/UART32/UART33/cg16 的现有规定与空白；
   - Vast RTL 实现（`hdl/chipyard/patches` 的 `GewuFile`/`GewuUart`/`dadao-wuming`/`dadao-wuqing`/板级 `UARTToSerial`/`dpi_stubs`）实际寄存器面：`cg8 rc1 exist`、`cg32`/`cg33` 64 位寄存器实际存储/语义（是否仅存储、是否接 UART 数据面）、`cg16` mask/pending/ack 行为、异步源 bit61、复位值与访问权限；
   - Linux 驱动（`kernel/` 下 `cfx_uart` 驱动/补丁）实际使用哪些寄存器、波特率/状态位/中断约定；
   - QEMU/gem5 模型/TDD 用例/测试载体覆盖情况（哪些有/无）；
   - 规范缺口清单：建议的寄存器表草案（逐字段：偏移/位宽/名称/读写/复位/语义/来源）与待用户裁定项（是否新立 UART 合约、版本号、是否改 spec）。
2. 产出：运行期证据目录内盘点报告（结构化，含源码/规范行级引用与可复现 grep/检查命令）和本任务书完成区摘要；**不**修改 `sdd/spec`、`sdd/contracts`、RTL、驱动、测试或 `discussing.md`（除任务书外不改入库文件）。
3. 验证：变更集仅本任务书（加运行期证据目录，不纳入 git）；`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check` rc=0；证据脚本落运行期证据目录 `run.sh` 默认段 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`；报告不落不被引用的 `.work/**` 路径到任务书正文。

## 验收标准

1. 报告覆盖：规范现状、RTL 实现、Linux 驱动、QEMU/gem5/测试覆盖、缺口与建议寄存器表草案、待裁清单；每条结论有实查引用（文件+行/节）与命令输出。
2. 仓库入库改动仅任务书；规范/合约/代码零改动；门控与证据脚本合规。
3. 完成区 ≤30 行（给要点与待裁项摘要）、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 只读盘点：只改本任务书；不改 `sdd/spec`/`sdd/contracts`/`hdl`/`kernel`/`tdd`/`Makefile`/`discussing.md`；不 commit、不 push；临时目录按 `AGENTS.md` §8。若发现确需立刻修的缺陷，写进任务书「新发现/坑」并留待后续任务，不越界修改。

## 完成区

（待填写）

## 审阅记录

（待填写）
