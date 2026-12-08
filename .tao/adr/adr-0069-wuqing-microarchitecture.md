# ADR-0069: wuqing 顺序流水线微架构（参考 Rocket + Gewu 边界）

**状态**：Proposed（逐条 decision 待用户确认；**不自行标 Accepted**）
**日期**：2026-12-08
**关联**：`ADR-0068`（gem5 Minor 接入，D7 已确认 Minor/wuqing 共享规格）；`ADR-0053`（Gewu = cfx 寄存器堆，D1–D7）；`docs/core-implementation-tiers.md §2`（`dadao-wuqing` 顺序流水线 / 单发射）；`m21-chipyard-024`（wuqing 规格任务）。
**范围**：M21 的 **rtl-wuqing 线**（首期只面向 Tiny，无 cache/MMU——用户 2026-12-08 裁定）。

## Context（背景）

M21 两条线：gem5 Minor（结构时序参考）与 rtl-wuqing（真实 RTL 流水线）。`dadao-wuqing` 尚无 RTL（`core-implementation-tiers.md §2`），本 ADR 定其微架构口径。用户 2026-12-08 已拍板两条：① **Minor 与 wuqing = 共享规格 + 各自实现 + 比值对时序**；② **rtl-wuqing 参考 Rocket 流水线**（只结构参考，不复制代码）。

## Decision（决策）

- **D1 共享规格（已确认 2026-12-08）**：一份微架构规格同时约束 **Minor 配置**（gem5 参数）与 **wuqing RTL**（chipyard 参数），参数同源：**阶段数 / 发射宽度 / 旁路 / scoreboard / 分支惩罚 / SRAM 延迟 / 多周期单元延迟**。功能 golden = wuming RTL；Minor 只作结构时序参考，不承诺逐拍一致；最后比较每指令/每循环拍数的**比值与分布**，不设逐拍相等阈值。承载：`ADR-0068` D7 + `m21-chipyard-024` 的「与 Minor 参数同源表」。
- **D2 流水线结构（参考 Rocket）**：五级 **F1/F2/IBuf/ID/EX/MEM/WB**（对应 Rocket 的 fetch1/fetch2/decode/execute/memory/writeback，只结构参考）。**待用户确认**：① 是否带分支预测器（建议初版静态/关，与 Minor 初版关 BP 对齐——`ADR-0068` D1）；② 发射宽度参数化从 1 起步（`core-implementation-tiers.md §2` 已定单发射→可扩多发射）。
- **D3 Gewu 功能边界（按 `ADR-0053` D1–D7）**：**Gewu = cfx 寄存器堆 + 判权/帧/escape/power/hmon + redirect 请求**，**非流水级**；**wuqing = PC/取指/译码/执行/访存/写回/退休 + 四组寄存器 + RAS + 冒险/冲刷**，译码留在核内；Gewu 不驱 PC/flush（`ADR-0053` D4）；`cfx2rd`/`cfx2rc` 若按 M22 方向「归 Gewu 并按完成状态判就绪」，需扩 **request/done 握手**，但**写回仍由 wuqing 寄存器堆完成**；**PTW/cache 数组是核状态**，Gewu 只有寄存器面。**待用户确认**：`cfx2rd`/`cfx2rc` 是否按 M22 方向归 Gewu（首期 Tiny 无 PTW/cache，此条可缓）。
- **D4 频率**：保 50 MHz、冲 100 MHz（M19 资源基线 LUT 68551/FF 37858/BRAM36 64/DSP 38；50 MHz WNS +3.165、100 MHz −1.569）。**待用户确认**：wuqing 的 100 MHz 关键路径切段是否沿用 M19 的切段结论（`qHead→memData` 主族、译码/写回/入口切段）。
- **D5 首期范围**：**wuqing 首期只面向 Tiny，无 cache/MMU**（用户裁定）；SRAM 主存（8 KiB BootROM + 256 KiB SRAM + 8 KiB hmon，`contracts/machine.yaml`）。**待用户确认**：Tiny 首期是否含 FPU（`rf` 组与 FP 运算单元，wuming 已实现）还是先整数流。

## Rationale（理由）

- **为什么参考 Rocket**：Rocket 是 chipyard 生态内成熟的顺序 5 级流水线（Sodor 血统），`core-implementation-tiers.md §2` 已点名「结构溯源：DADAO 参考实现的 5 级核（Sodor 血统，仅结构参考，不复制代码）」；借用其已收敛的流水线划分与冒险/旁路结构，避免重新设计一遍经典 5 级流水线。
- **为什么 Minor 与 wuqing 共享规格**：两条线各自对齐 wuming 后再互比，若参数不同源，比值对时序就失去可比性（`ADR-0068` D7）；同源规格让「Minor 结构时序 vs wuqing RTL」的比值能归因到微架构差异而非参数漂移。
- **为什么 Gewu 不驱 PC/flush**：`ADR-0053` D4 已定重定向责任归 core，防止组合环/双驱动；wuqing 同样遵守。
- **为什么译码留在核内**：`ADR-0053` D7 已定 decoder 不搬进 Gewu（cfx 指令类解码属指令集解码职责，每核不同）。

## 被否方案

- ① wuqing 自写一套与 Rocket 无关的全新流水线结构（浪费已收敛的经典 5 级划分，且增加「第三套流水线实现」）。
- ② 复制 Rocket 代码（违反「只结构参考、不复制代码」与 license/维护成本）。
- ③ Gewu 承载 PC/flush（`ADR-0053` D4 已否：组合环/双驱动）。
- ④ Minor 与 wuqing 各写各的规格（比值对时序失去可比性，`ADR-0068` D7 已否）。

## Consequences（影响）

- **正面**：wuqing 有明确微架构口径，与 Minor 同源、可与 wuming 比值对时序；Gewu 复用边界清晰（不重复实现 cfx 面）。
- **负面/约束**：五级流水线需处理 DADAO 特有写回队列（`rrrr` 双目的 + `ldm`/`stm` 多写回）与 2R1W/1R1W 端口压力；大端/16 位立即数/RAS 架构状态的取指与译码路径需定制。
- **不变**：`spec/`、`.tao/contracts/`、版本号零改动（本 ADR 不改语义）；Gewu 的 `ADR-0053` D1–D7 不变。

## 状态说明

2026-12-08 由架构师起草（触发：用户 2026-12-08 追加 4 条设计口径中的 Rocket 参考 + Gewu 边界两条）。D1 已确认；D2–D5 逐条待用户确认。确认后由主会话改 `**状态**` 为 Accepted 并追加逐条确认进度；未确认前，`m21-chipyard-024`（wuqing 规格）按已确认的 D1 先行、其余 decision 落地时以裁定为准。

逐条确认进度：

- D1 共享规格 —— ✅ 已确认（2026-12-08）
- D2 流水线结构（Rocket）—— ⏳ 待确认
- D3 Gewu 功能边界 —— ⏳ 待确认
- D4 频率 —— ⏳ 待确认
- D5 首期范围 —— ⏳ 待确认
