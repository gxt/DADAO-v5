# m19-chipyard-030: semihosting 单形态收敛（仿真也走 hmon，去掉 DPI 短路开关）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m20-chipyard-019`（共享 sim 重建）、`m19-integ-005`、`m19-chipyard-024/025`
**可并行分片**：否（改 core config + sim harness）
**预估**：8–16 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景（用户 2026-12-05 裁定）

> 「原本 chipyard DPI 短路的方式只是过渡。」

现状：chipyard 仿真用 `semiHostShortCircuit=true`（译码短路 → `WumingSemiBlackBox` DPI 应答），FPGA 用 `=false`（trap → hmon → tohost）。QEMU/gem5 是模拟器直答（不可能跑 BootROM），机制与两者都不同但 ABI 一致。

目标：**chipyard 仿真与 FPGA 走同一条真实路径（trap → hmon → tohost）**；`semiHostShortCircuit` 消失；core config 只剩一个，FPGA 差异只保留 **harness/时钟/UART 绑定**（与 Rocket/BOOM 的「同 core config + 不同 harness」一致）。

## 目标

1. **移除 `semiHostShortCircuit`**（或固定 false 后删除参数）；`WumingTinyConfig` 不再有形态分支。
2. **仿真侧 tohost/fromhost 应答者**：hmon 固件写 `tohost`（SRAM `0x0110`）/轮询 `fromhost`；仿真需在 **TestHarness/DPI 层** 提供应答（复用现有宿主 semihosting 实现），**不再由 `WumingSemiBlackBox` 直接应答 trap**。
3. `WumingTinyFPGAConfig` 退化为 harness 绑定（`WithDadaoFPGA50MHz`、`WithUARTTSIClient`），core 部分与仿真相同。
4. **测试收口**：`tests/inst/00-isa-design/trap_semihosting.S` 去掉 `DADAO_SEMIHOST_VIA_HMON` 开关——chipyard 永远走 hmon；帧断言（`cause_id/cause_info`）只对 chipyard/FPGA 生效，QEMU/gem5 只断言 **ABI**（`rd16/rb16/rd8`、`IP+=4`、不进向量对模拟器不适用）。`tests/unit/host/board_inst_run.py` 的 `-defsym` 同步删除。
5. **性能测量**：同用例（`trap_semihosting` + 3 例 inst）仿真墙钟 delta；若 >2× 且不可接受，允许保留 DPI 作为**显式可选调试开关**（默认关闭），但**默认行为必须与 FPGA 一致**。
6. 数据/门控：`inputs.sha256`/`expected.tsv` 若因用例改动重生成；`check-idl 275/275`。

## 验收（逐条贴真实 rc/输出）

1. `grep -rn semiHostShortCircuit components tests tools` 0 命中（或仅 changelog）。
2. chipyard 仿真 `trap_semihosting`：hmon 帧被写（`cause_id=1`、`cause_info=0x7F0FFF00`），返回 `trap+4`；与 FPGA 板级同结果。
3. 四方：IDL/QEMU/gem5 只断言 ABI，chipyard 断言 ABI+帧；全部 PASS；`check-idl 275/275`。
4. **可达 FAIL**：让 hmon 不写 tohost ⇒ 仿真卡死/红；还原回绿。
5. 性能 delta 报告（前后各 3 例×3 次）。
6. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/`changelog`/`index-blobs` rc=0；`check_tiny_hmon` 306。
7. 不改 spec（若需改口径另提）、不升版本号、不接板、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；私有源树；共享 sim 由 infra-004/本任务按需重建。
