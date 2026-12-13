# m21-chipyard-010: 写回 mux 重组（不加拍，为 50 MHz 余量与 100 MHz 储备）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-009`、`m19-fpga-003`（50 MHz 重测结论）
**可并行分片**：否
**预估**：8–12 h
**档位**：中改
**状态**：已验证
**结论**：负结论，**未合并**（分支已删；数字与反例已入 DDLN E006 §6）
**派发条件**：`m19-fpga-003` 测完 50 MHz 余量（若 ≥0.5 ns 则本任务降为 100 MHz 储备，可延后）；与本任务同时不得有其它 chipyard 写者

## 背景

`m21-chipyard-009` 的比选里，候选 A（写回 mux 重组）被判「单独不足以修 100 MHz」而未做，但它**不加拍**、预期 +2–3 ns，是拿 50 MHz 余量最便宜的手段：

- 018 后 50 MHz 无 shell **+0.147**（TNS 0），带 shell + Explore 在 017 上是 +0.024 ⇒ 018 合入后预计 ~+0.8，仍可能不足 0.5 ns 余量
- 50 MHz 最坏路径是 `qBeat_6_reg[2] → wbRfData_reg[8]`（19.75 ns、route 80%），与 100 MHz 的 `qHead_reg[1] → wbRbData_reg[8]` 同族：**写回口前的选择级 + 高扇出网**
- 018 设计实测：`w0DataLog` 有 20 层嵌套 `Mux`（综合后约 9 级、~3 ns），`w0IdxLog`/`w0BankLog` 各 14 层

## 目标

1. 读 018 后的 `WumingCore.scala` 写回选择级，把「多源嵌套 Mux」改成**结构化的选择树**，至少包含：
   - 按 **bank** 拆分写回选择（每 bank 独立一份，就近驱动本 bank 的 `wb*Data`）
   - 源的**独热（one-hot）选择**替代嵌套 `MuxCase`，降低逻辑级数与高扇出网
   - 保持所有写路径语义不变：四 bank、`rf0`→FCSR、`ra0`→RAS、`swWriteEn`、`call/ret` RAS 操作、双写第二半、块传送/`ldm` 逐拍写、`sc` 成败值、`ldm` 窄写 mask
2. **不加拍**：周期与 018 完全一致（21 类逐项相同），否则本任务失去意义。
3. 综合 50/100 MHz 两档：50 MHz 目标 **≥0.5 ns 余量**；100 MHz 如实报（不作为本任务判据）。
4. 若 50 MHz 达成 ≥0.5 ns，则 `fpga/genesys2` 的 flow 可作为上板基线。

## 验收（逐条贴真实 rc/输出）

1. 功能 46/46 逐字节（018 后 oracle）；arith/fma/mul/fpcvt/div 全 PASS。
2. 周期 21 类**逐项等于 018**（不加拍），给比对输出。
3. 两档综合：`EXIT=0`+`FLOW_OK`；WNS/TNS/LUT/FF/BRAM/DSP；50 MHz 余量结论明确；最坏路径是否离开 `wb*Data` 族。
4. **可达 FAIL ≥2 路**：① 把某一路写使能在 one-hot 改造中漏接 ⇒ 功能红；② 把某 bank 的选择树接成共享（回到原结构）⇒ 时序回退（贴前后 WNS）；均 `cp`+md5+`touch` 还原回绿。
5. 私有树 `check-patch-tree` chipyard 段 0、`--source-state` base+1 clean、`check-component-changelog` rc=0。
6. 不改 spec/契约、不升版本号、不接板；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用私有树（`private_source.sh`），共享树只读；综合按 `Process-07 §5c`；**同一组件同一时刻只允许一个写者**（派发前先确认无其它 chipyard 任务在跑）。
