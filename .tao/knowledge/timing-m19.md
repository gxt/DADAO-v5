# M19 时序任务分配基线

> 通用判据（切段/MCP/迭代的分工与反例）见 DDLN `E-核芯设计`（E005/E006 含示例）；本页只留**本项目的单元归属、优先级与状态**。
> 周期数（拍）以 RTL 实测为准；定稿后统一迁入 `docs/core-wuming-cycle-model.md` 并重生成契约（`ISS-546`），本页不重复记周期。

## 1. 目标与当前状态

- **当前目标（用户 2026-12-02/12-04）**：先打通 Genesys2 上板通道；**100 MHz 已恢复为正式目标**（2026-12-04 用户裁定）。
- 器件：Genesys2 `XC7K325T-2FFG900C`；两档并测，WNS ≥ 0 为收敛，**上板还要求 ≥0.5 ns 余量**。
- **50 MHz（023 合入后）**：**+1.627**（TNS 0，默认 place/route）；LUT 70,670 / FF 37,841 / BRAM36 64 / DSP 38；最坏锥 `qBeat_1 → memData`。024 合入后（hmon 变大）**+0.309**。
- **100 MHz（023 合入后）**：**−3.455**（TNS −9,564，ETO；AltSpread −3.611），缺口 3.455 ns；剩余锥 `qHead/qBeat → dLive → rIdx(2) → RF 读 → memData`（stm 打包，13.34–13.50 ns，route 80%）。024 合入后同 RTL **−6.922**。
- 高扇出实测（023 routed dcp）：`_ras_io_topIdx[0]`/`_ras_io_oldestIdx[1]`/`csCLat_reg[0]_i_47_*` 各 **1025**、`aluSel` **1936**、`E[0]` 469；均为「1 位控制 × 64 位宽通路」且未做分片复制。

## 2. 已完成的关键切段（每刀都使对应锥离开 top-100）

- `div/rem`：组合除法 → 按位迭代（`m21-chipyard-001`）。
- FP FMA 7 段；FP 加减/乘切段；FP 转换/缩放切段（`m21-chipyard-003`/`010`/`012`）。
- 整数乘 5 级 DSP48 流水（`m21-chipyard-006`）：DSP 74 → 38。
- 寄存器堆 bank 专用端口 + 特殊 0 号外移（`m19-chipyard-013`）：LUT −19%。
- Tiny 去 L2 / 去 atomics / 去 CLINT·PLIC（`m19-chipyard-006`/`015`）：BRAM 200 → 68，LUT −8K 量级。
- **写回级寄存**（`m21-chipyard-007`）：写回族 +1 拍换来写回锥离开 top-100。
- **译码/操作数读切段**（`m21-chipyard-008`）：`sExec` 拆两拍，取指→异常锥消失。
- **fpSlow rounder `split=2`**（`m21-chipyard-009`）：div/rem/sqrt 输出锥消失，fpSlow 族 +2 拍。

## 3. 剩余锥与归属（100 MHz 恢复时按此顺序）

1. **live 译码/操作数 → 写回锥**：`qHead → wbRbData`（17.3 ns、46 级、route 主导）。已设计：cfx 判定后移到 `sExec`（用寄存 `d`/`srcA`），**0 拍**；见 `m21-chipyard-011`。
2. **fpSlow 段 C**：`midR → wb*Data`（11.1 ns，超 1.78 ns）。已设计：rounder 输出再加一级（fpSlow 族 +1 拍，`m21-chipyard-011` 第二刀）。
3. **写回 producer mux**：`qBeat → wb*Data`（50 MHz 侧最坏，19.75 ns、route 80%）。已立 `m21-chipyard-010`（不加拍，one-hot + 按 bank 复制，预期 +2–3 ns）。
4. 布局策略：100 MHz 默认 `place_design` 会因重叠节点布不通（262 overlaps，5 h 14 m 白跑），必须用 `AltSpreadLogic_high`/Explore；flow 已要求固化（`m19-fpga-003`）。

## 4. 任务路线（当前生效，2026-12-04 起）

0. **`m19-chipyard-027`**（RAS 读口收敛，ISS-m19-003）：去掉 `raTopData`/`raOldestData` 两个 tap，`top`/`oldest` 寄存器化，`ra` 回到 1 读 1 写（−2 棵 64:1 mux、约 −2000 LUT、两根 1025 网消失）。**必须先做**。
1. **`m21-chipyard-012`**（100 MHz 第三刀）：拆译码拍/后译码拍读口 mux（`dLive` 退出后译码读）；bank/特例前移到取指拍；控制信号按片复制（`aluSel`/`E[0]`/`_GEN_120`）；允许组合逻辑多份实例。必做诊断：`-flatten_hierarchy none` + synthesis directive 三选一（`default`/`PerformanceOptimized`/`AreaOptimized`）。


1. `m19-fpga-003`：018 合入后重测 FPGA 50 MHz 单档 + 固定 place 策略 + 确定性复跑。
2. `m21-chipyard-010`：写回 mux 重组（不加拍），给 50 MHz 余量与 100 MHz 储备。
3. `m19-chipyard-019` → `m19-fpga-004` → `m19-fpga-005`：TSI 端口 → UART 接线与真机往返 → 放核握手与端到端。
4. 100 MHz 恢复时：先派 architect 设计第 3 节第 1/2 项，再立册；不要把没设计的切法写成任务。

## 5. 收尾

- 目标达成后，本页的「单元归属/优先级」并入 DDLN（去项目化），周期数并入周期模型，本页删除。
- 每档完成后更新：当前关键路径、已完成单元、资源数字。
