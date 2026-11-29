# m19-chipyard-007: DSP48 流水乘法（B1/B2 多周期）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-005`、`m19-fpga-001`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：待开始

## 背景

`m19-chipyard-005` 把组合除法改成迭代实现后，50 MHz WNS 从 −142.8 ns 改善到 −43.1 ns，关键路径已离开除法；新瓶颈是 `qHead → rf` 上的 **3×DSP48E1 组合 64 位乘法**（data path 63.2 ns，145 级），外推 **Fmax ≈ 15.9 MHz**。用户 2026-11-28 裁定：**乘法改为 DSP48 流水**。

契约现状：`mul.*` 在 `contracts/wuming-cycles.yaml` 中为 **1 拍**（组合实现），与 RTL 实况一致；本任务改成流水后需同步契约（由主会话在合入后更新，engineer 只给实测值）。

## 目标

1. `WumingALU` 的组合 `*` 拆为 **3 级 DSP48 流水**（延迟 3 拍、吞吐 1/拍）；有符号/无符号 × 8/16/32/64 宽度语义不变（低 W 位取结果、零/符号扩展按现行为）。
2. `WumingCore` 加 `sMul` 状态等待 `done`（写回在 `done` 拍），多周期期间**不采样中断**（与 `sDiv`/`sSwym` 同口径）。
3. 功能等价：改前 RTL 钉 oracle，全部 `mul.*` 变体逐值相等；覆盖负数、0、最大/最小值、混合符号。
4. 周期实测：各宽度/符号的 `mul`→`done` 真实 trace，给出最终周期值（预计 3，若实现需要更多拍如实报）。
5. 综合（用户 2026-11-29：**目标是 100 MHz**）：**50 MHz 与 100 MHz 两档同时做**（可并行到两台节点，各跑 synth+impl）；判据是 **100 MHz WNS ≥ 0**，50 MHz 作为回退档必须同时为正；给出 LUT/FF/DSP/BRAM 与关键路径。若 100 MHz 仍不过，必须给出剩余关键路径、差多少 ns、以及还需要什么改动（属本任务还是后续）。

## 验收（逐条贴真实 rc）

1. `check_mul.py`（或等价）功能：全变体 × 边界/随机，789 级别的断言量；oracle 来自**改前**二进制，禁止同源自比。
2. 周期 trace：四宽度 × 有/无符号，`div-done - div + 1` 口径同 005。
3. **可达 FAIL ≥2 路**：① 周期改小 1 拍 ⇒ 周期断言红；② 有符号结果符号修正改错 ⇒ 功能断言红；均 `cp`+md5+`touch` 还原并重建回绿。
4. 综合（同 `m19-fpga-001` 方法：Vivado 2025.1、`xc7k325tffg900-2`、`-directive runtimeoptimized`、DPI stub）：**50 MHz 与 100 MHz 两档并行评测，100 MHz WNS ≥ 0 为通过判据**（50 MHz 同时为正）；否则给出剩余关键路径、缺口 ns 与所需改动。
5. `check-patch-tree`（私有树）chipyard 段 0 problem；`check-component-changelog` rc=0；`check-gem5-decode` 不受影响。
6. 不改其它指令语义、不改 spec、版本号未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-007` 的私有树，共享树只读；综合可派 `server207/208`、`zzx-NF5280`，跑完清临时目录；完成区不写具体 `.work/**` 路径。
