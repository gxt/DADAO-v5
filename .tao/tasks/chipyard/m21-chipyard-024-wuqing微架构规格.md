# m21-chipyard-024: wuqing 微架构规格（顺序流水线，参考 Rocket，只规格不实现）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`ADR-0069`（wuqing 微架构，Accepted 2026-12-10）；`docs/core-implementation-tiers.md §2`（wuqing 定义）
**可并行分片**：否（单一规格文档，单写者）
**预估**：4–6 h（无同类、粗估；纯设计文档，不涉及 RTL 编码）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：**不随本批派单**——wuqing 线规格先行，等 gem5 Minor 线（`m21-gem5-001..004`）推进、用户裁定 wuqing 线启动后再派。
**执行环境**：本地（只读设计）

## 背景

- `docs/core-implementation-tiers.md §2`：`dadao-wuqing` = 顺序流水线 / 单发射（IF-ID-EX-MEM-WB），尚无 RTL；后续可扩为顺序多发射（宽度参数化，不新建 generator）。
- 用户裁定（2026-12-08）：wuqing **参考 Rocket 流水线**（只结构参考，不复制代码）；首期只面向 Tiny，无 cache/MMU；频率保 50 MHz、冲 100 MHz。
- 用户拍板（2026-12-08）：**Minor 与 wuqing = 共享规格 + 各自实现 + 比值对时序**（`ADR-0068` D7 / `ADR-0069` D1）⇒ **本规格必须与 Minor 参数同源**（阶段/宽度/旁路/scoreboard/分支惩罚/SRAM 延迟/多周期单元延迟），作为 gem5 Minor 配置与 wuqing RTL 的共同约束。

## 范围（只出规格，不写 RTL）

1. 写出 **F1/F2/IBuf/ID/EX/MEM/WB 五级划分**（参考 Rocket 的 fetch1/fetch2/decode/execute/memory/writeback，逐级列职责、入/出寄存器、控制信号）；初版**关分支预测器**、**单发射宽度 1**（参数化，可扩多发射，`ADR-0069` D2）。
2. 列出 **DADAO 差异**（相对 Rocket 的结构差异，逐条写明语义来源）：
   - 四组寄存器：`rd`/`rb`/`rf` 为 **2R1W**、`ra` 为 **1R1W**（环形 + 隐藏 base，`ADR-0012` D7.5）；
   - `rrrr` 双目的（128 位双写）与 `ldm`/`stm` 多元素多写回的**写回队列**（一次退休多目的）；
   - **IP = 当前指令**（`rb0` 恒等于当前 IP，控制转移写 `rb0`/PC + npc，`advancePC` 语义）；
   - **大端**取指/访存；**16 位立即数**分片（`immu18`/`imms18`/`immu6` 等）；
   - **RAS 是架构状态**（`ra` 组 + `call`/`ret` 的硬件栈与 MemRAS，`spec/SimRISC-00 §2.4`）；
   - **Tiny 无 cache/MMU**（SRAM 主存，`contracts/machine.yaml`）；
   - **多周期单元 scoreboard**（除法/FP 除开方/乘等长延迟单元的发射-完成握手，参考 wuming 的 `WumingMul`/`WumingDiv`/`fpSlow` 形态）；
   - **首期含 FPU**（`rf` 组 + FP 运算单元，wuming 已实现，`ADR-0069` D5）；
   - **`cfx2rd`/`cfx2rc` 首期按 `ADR-0053` 组合读 + 由 wuqing 写回**（M22 request/done 握手后置，`ADR-0069` D3）。
3. 写清**与 Rocket 的对应关系**（哪一级对哪一级、哪些 Rocket 部件被替换/删除、哪些 DADAO 特有——只结构参考，不复制代码）。
4. 写清**频率预算**：50/100 MHz 下的关键路径与切段点（参照 M19 的 100 MHz 时序族收敛结论：`qHead→memData` 主族、译码/写回/入口切段）。

## 接口规范

- 输入：`docs/core-implementation-tiers.md §2`、Rocket 流水线结构（`.cache/refs/**` 只读参考，不复制）、`docs/core-wuming-cycle-model.md`（多周期单元与 SRAM 延迟口径）、`ADR-0053`（Gewu 边界）、`ADR-0069`。
- 输出：**`docs/core-wuqing-microarch.md`**（与 `docs/core-wuming-cycle-model.md` 同层），含阶段划分、DADAO 差异、Rocket 对应、频率预算、与 Minor 参数同源表。
- 约束：只结构参考 Rocket，不复制代码；不改 `spec/`、`contracts/`、版本号；本件**只出规格，不写 RTL/generator**。

## 验收标准

1. 规格文档落 `docs/core-wuqing-microarch.md`，含 F1/F2/IBuf/ID/EX/MEM/WB 逐级职责 + 入出寄存器 + 控制信号。
2. DADAO 差异清单逐条溯源到 `spec/SimRISC-*` 或 `contracts/*`（不凭经验写）。
3. **与 Minor 参数同源表**：阶段数/发射宽度/旁路/scoreboard/分支惩罚/SRAM 延迟/多周期单元延迟逐项列出，并指明 Minor 配置（gem5 参数）与 wuqing RTL 参数**一一对应**（`ADR-0068` D7 的落地）。
4. 频率预算：50/100 MHz 目标 + 关键路径切段点（引用 M19 时序结论，不重测）。
5. **注入 → FAIL → 还原 → 回绿（文档级）**：故意把同源表某一行改得与 Minor 参数不一致（如 SRAM 延迟 4→5 或发射宽度 1→2）⇒ 同源校验 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只写规格文档（`docs/core-wuqing-microarch.md` + 本任务书）；不写 RTL/generator 代码；不改 `spec/`、`contracts/`、`Makefile`；Rocket 参考只读（`.cache/refs/**` 不写回、不复制代码）。

## 已确认（2026-12-10，`ADR-0069` D2–D5）

- 五级 F1/F2/IBuf/ID/EX/MEM/WB；初版**关分支预测器**、**单发射宽度 1**（参数化，可扩多发射）——D2。
- Gewu 边界：`cfx2rd`/`cfx2rc` 首期**按 `ADR-0053` 组合读 + 由 wuqing 写回**；M22 request/done 握手后置——D3。
- 频率：保 50 MHz、冲 100 MHz；100 MHz 切段沿用 M19 结论（`qHead→memData` 主族、译码/写回/入口切段）——D4。
- 首期只 Tiny（无 cache/MMU）、**含 FPU**（`rf` 组 + FP 运算单元，wuming 已实现）——D5。
- （多周期单元 scoreboard 复用 wuming `WumingMul`/`WumingDiv`/`fpSlow` 形态 vs 流水线重写，属规格内设计决策，非用户裁定。）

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
