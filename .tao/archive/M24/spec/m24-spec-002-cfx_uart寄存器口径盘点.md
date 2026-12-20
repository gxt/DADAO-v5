# m24-spec-002: cfx_uart 寄存器口径盘点

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：是（只读盘点，不改规范/代码）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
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

**测试结果**：通过 5/5（证据脚本 `--inject` 段）；默认段全绿（见验收结果）
**修改文件**：`.tao/tasks/M24/m24-spec-002-cfx_uart寄存器口径盘点.md`（仅任务书）
**验收结果**：运行期证据目录含 `report.md`、`run.sh`、`m24-spec-002-audit.log`、`m24-spec-002-gates.log`、`m24-spec-002-run.log`；`run.sh` 默认段 rc=0（报告/关键引用/源锚点/变更集仅任务书/主工作树拒绝 rc=2）、`--inject` rc=0（复制报告坏引用→FAIL、`cp`+md5 还原→PASS、多余变更集→FAIL）；门控 rc：`check-knowledge-refs`=0、`check-dirs`=0、`check-manifests-guard`=0、`check_task_number_refs.py --check`=0。
**要点**：
- 规范：`DADAO-12 §4.10` 仅有 exist + 2×64 个「参照硬件协议」RW 槽 + `cg16` mask/pending/ack；无位语义/字段/宽度/复位/事件定义；无 `contract-uart`；`contract-see:52` 子事件列表漏 UART bit32/33；`DADAO-22 §10` 仅示例 `uart32_regs[0]`=TX(`rd16`)、`[1]`=RX(`rd8`)。
- RTL：Vast（Wuming/Wuqing）`GewuFile` 仅寄存器壳（`cg32/33` 纯存储复位 0、`cg16` mask/pending 恒 0/ack W1C、`exist=0x3`）；`GewuPeripherals` 仅预留 `GewuUartLayout/GewuUartIO`，无 `GewuUart` 模块/无 TX-RX/无事件源；Tiny 未实现 ⇒ `CFXREG`；8 KiB SRAM `0xf7ff_0000_0000`；板级 `UARTToSerial` 是 TSI 115200/div434 而非 cfx_uart，`dpi_stubs.sv` 无 UART 模型。
- Linux：仅 `arch/dadao/include/asm/uart.h` 常量+未被调用的 mask/ack helper；无 tty/serial 驱动，控制台为 `semihost_tty.c`（semihosting，major 240），defconfig no UART。
- QEMU/gem5/TDD：均仅寄存器壳、无数据面/事件置位（pending 恒 0）；**gem5 `cg8 rc1 exist=1` vs Vast/QEMU `0x3`**（探针期望互斥：`check_node_cfx_m20.py:164` 期望 1、`check_m20cfx.py:167` 期望 `0b11`），矩阵 reset=`HW` 不判值故三方报告漏检；矩阵 71 行，`tests-arch`/`board` 均 missing，仅有寄存器面探针。
**待裁摘要**：① 是否新立 `contract-uart.md` 与版本升级；② `cfx_uart_exist` 位语义（建议 bit0=UART32/bit1=UART33，修 gem5）；③ UART32/33 字段/宽度/状态/波特率/复位；④ 是否实现数据面与事件源（及板级通道）或明确「无设备、pending 恒 0」；⑤ `cg16 rc16` 可见复位写 `0x3_0000_0000` 与 `contract-see:52` 补 UART；⑥ Linux 保留 semihosting 还是补 tty 驱动；⑦ 是否补 `arch-uart-*`/板级/事件注入测试。
**新发现/坑**：gem5 exist=1 跨引擎漂移未被矩阵探针捕获（reset=HW 不判值）；`DADAO-22` 示例 rd16/rd8 与 `DADAO-12:837` 宽度规则关系未写清；三引擎 pending 均无置位路径；`docs/core-gewu-machine-state.md:230`「两者都没有核内 SRAM 窗口」与 `Kaiwu:77,192` 的 uart 8 KiB SRAM 冲突；任务背景「Linux 驱动已迁」实为仅常量头，无驱动。
**遗留问题**：按用户 2026-12-18 口径，规范/合约/RTL/驱动/测试/`discussing.md` 均未改（待用户逐条裁定）；门控无红项。

## 审阅记录

### 第 1 轮 engineer 自审

- 审查面：任务书完成区/状态/路径合规；报告引用与源码锚点；`run.sh` 拒绝主工作树、变更集口径、注入还原纪律、无 `tee` 吞码。
- finding 1：初版报告正文未显式写 `DADAO-12:849` 引用 token（仅 `:849`），被 `run.sh --inject` 的 `validate_report` 自检抓出；✅已修（改为显式 `DADAO-12:849`），复验 `--inject` rc=0、默认段 rc=0。
- finding 2：证据脚本临时 phase 目录需收尾清理；✅已加 `trap 'rm -rf "$TMPBASE"' EXIT`，独立目录 `run1`/`run1-inj` 保留在阶段内。
- 自审判决：无未修 finding；报告结论均有文件:行/命令输出支撑，入库变更集仅任务书，无运行期/宿主路径写入任务书；状态置 `待验收`，可交验收审查。

### 第 1 轮 reviewer 验收

- **文件集**：`git diff --name-only 6805a0fab..HEAD` 仅 `.tao/tasks/M24/m24-spec-002-cfx_uart寄存器口径盘点.md`；`git status --porcelain -uall` 空；无 spec/contracts/RTL/驱动/测试/discussing 入库改动。任务书无宿主绝对路径；`.work/**` 仅 1 处通配引用（AGENTS §5 豁免）。
- **证据脚本重跑**（仓库根执行运行期证据目录内的 `run.sh`）：
  - 默认段 rc=0：`SUMMARY total=22 failed=0`（report.exists/key-citations/sources-exist、20 条源锚点、changeset.taskbook-only、main-worktree-refuse-rc2 全绿）。
  - `--inject` rc=0：`INJECT_SUMMARY total=5 failed=0`（坏引用→FAIL、cp+md5 还原→PASS、多余变更集→FAIL、任务书-only→PASS）。
  - 脚本审核：`ROOT` 由 cwd `git rev-parse --show-toplevel` 推导并与 `worktree list` 首项比较，主工作树拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`；注入阶段独立目录 `run1-inj`；无 `tee` 吞码。
- **报告覆盖**：`report.md` 含 7 节（规范现状/Vast RTL/Linux 驱动/QEMU-gem5-TDD/缺口清单/建议寄存器表草案/待裁清单），覆盖任务书全部要求。
- **抽样核对 15+ 条引用**（文件+行/节/符号均真实存在）：`DADAO-12:830-835,837,849`、`contract-see:52,62`、`WumingParams:434`、`WuqingParams:363`、`GewuFile:1161-1177,1511-1533,1812-1825,1980-1993,2364-2372`、`GewuPeripherals:6-15,24-39,41-58`、`node_cfx.hh:225`、`cpu.h:471`、`check_m20cfx.py:167`、`check_node_cfx_m20.py:164`、`cfx-coverage.tsv:46-51`、`cfx-register-matrix.tsv:823-833`、`asm/uart.h.patch`、`semihost_tty.c.patch`、`DADAO-22:555-563`、`Kaiwu:77,192`、`docs/core-gewu-machine-state.md:230`、`gen_probe.py:206-236`、`three-way-report.md:57`。
- **独立门控**（均 rc=0）：`make check-knowledge-refs`（0 具体 `.work/**` 引用、0 悬空）、`make check-dirs`、`make check-manifests-guard`、`python3 sdd/flow/check_task_number_refs.py --check`（0 hits）。
- **约束核验**：只读盘点（仅任务书入库）✓；不 commit/push ✓；完成区 ≤30 行（15 行）✓；审阅记录 ≤40 行 ✓；状态 `待验收` ✓；完成区声明与真实输出逐项一致 ✓。
- **判决：Accepted**。报告结论均有实查引用支撑，跨引擎 `exist` 漂移（gem5=1 vs Vast/QEMU=0x3）与矩阵探针漏检机制（reset=HW 不判值）为真实发现；待裁清单完整。
