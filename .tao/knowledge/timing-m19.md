# M19 时序任务分配基线

> 通用判据（切段/MCP/迭代的分工与反例）见 DDLN `E-核芯设计`（E005/E006 含示例）；本页只留**本项目的单元归属、优先级与状态**。
> 周期数（拍）以 RTL 实测为准；定稿后统一迁入 `docs/core-wuming-cycle-model.md` 并重生成契约（`ISS-546`），本页不重复记周期。

## 1. 目标与当前状态

- **当前目标（用户 2026-12-02 调整）**：优先 **50 MHz** 打通 Genesys2 上板通道；**100 MHz 暂缓**（数值保留，不作为当前判据）。
- 器件：Genesys2 `XC7K325T-2FFG900C`；两档并测，WNS ≥ 0 为收敛，**上板还要求 ≥0.5 ns 余量**。
- **50 MHz 现状**：018 落地后无 shell **+0.147**（TNS 0）；带 shell + Explore 在 017 RTL 上 **+0.024**（0 failing），018 合入后待重测（`m19-fpga-003`）。余量仍薄。
- **100 MHz 现状**：**−7.702**（TNS −74,096），自 016 起累计改善 6.3 ns（−13.99 → −10.59 → −7.70）。
- 资源（018、50 MHz）：LUT 70,961 / FF 37,171 / BRAM36 64 + RAMB18 8 / DSP 38。

## 2. 已完成的关键切段（每刀都使对应锥离开 top-100）

- `div/rem`：组合除法 → 按位迭代（`m19-chipyard-005`）。
- FP FMA 7 段；FP 加减/乘切段；FP 转换/缩放切段（`m19-chipyard-008`/`010`/`012`）。
- 整数乘 5 级 DSP48 流水（`m19-chipyard-014`）：DSP 74 → 38。
- 寄存器堆 bank 专用端口 + 特殊 0 号外移（`m19-chipyard-013`）：LUT −19%。
- Tiny 去 L2 / 去 atomics / 去 CLINT·PLIC（`m19-chipyard-006`/`015`）：BRAM 200 → 68，LUT −8K 量级。
- **写回级寄存**（`m19-chipyard-016`）：写回族 +1 拍换来写回锥离开 top-100。
- **译码/操作数读切段**（`m19-chipyard-017`）：`sExec` 拆两拍，取指→异常锥消失。
- **fpSlow rounder `split=2`**（`m19-chipyard-018`）：div/rem/sqrt 输出锥消失，fpSlow 族 +2 拍。

## 3. 剩余锥与归属（100 MHz 恢复时按此顺序）

1. **live 译码/操作数 → 写回锥**：`qHead → wbRbData`（17.3 ns、46 级、route 主导）。来源是 017 为保 `sDec` 判定而保留的 live 译码路径；下一刀应关断/寄存这条 live 路径。**未立任务**（需 architect 先设计切点与加拍代价）。
2. **fpSlow 段 C**：`midR → wb*Data`（11.1 ns，超 1.78 ns）。预案：寄存 `normalise` 输出（fpSlow 族再 +1 拍）。**未立任务**。
3. **写回 producer mux**：`qBeat → wb*Data`（50 MHz 侧最坏，19.75 ns、route 80%）。已立 `m19-chipyard-020`（不加拍，one-hot + 按 bank 复制，预期 +2–3 ns）。
4. 布局策略：100 MHz 默认 `place_design` 会因重叠节点布不通（262 overlaps，5 h 14 m 白跑），必须用 `AltSpreadLogic_high`/Explore；flow 已要求固化（`m19-fpga-003`）。

## 4. 任务路线（当前生效）

1. `m19-fpga-003`：018 合入后重测 FPGA 50 MHz 单档 + 固定 place 策略 + 确定性复跑。
2. `m19-chipyard-020`：写回 mux 重组（不加拍），给 50 MHz 余量与 100 MHz 储备。
3. `m19-chipyard-019` → `m19-fpga-004` → `m19-fpga-005`：TSI 端口 → UART 接线与真机往返 → 放核握手与端到端。
4. 100 MHz 恢复时：先派 architect 设计第 3 节第 1/2 项，再立册；不要把没设计的切法写成任务。

## 5. 收尾

- 目标达成后，本页的「单元归属/优先级」并入 DDLN（去项目化），周期数并入周期模型，本页删除。
- 每档完成后更新：当前关键路径、已完成单元、资源数字。
