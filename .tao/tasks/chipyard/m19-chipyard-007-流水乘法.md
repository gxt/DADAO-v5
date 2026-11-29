# m19-chipyard-007: 流水化 FP FMA（HardFloat MulAddRecFN）+ 整数乘法

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-005`、`m19-fpga-001`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：待开始

## 背景（已按复核结论修正）

`m19-chipyard-005` 把组合除法改成迭代后，50 MHz WNS 从 −142.8 ns 改善到 **−43.1 ns**，关键路径离开除法，路径 145 级 / 63.2 ns。

**复核纠正了一处归因**：这条新关键路径**不是整数 `mul.*`**，而是 **FP FMA 的尾数乘**——`fpArith/fmaFo` 上的 `WumingMulAddRecFN_1`（3×DSP48E1），属于 **`ftfma`/`fofma`（B4，契约现为 1 拍）**。整数乘法是否也在热路径上，需本任务实测确认（可能在第二位）。

用户 2026-11-29：**目标是 100 MHz**，50/100 MHz 两档同时评测，100 MHz WNS ≥ 0 为通过判据。

## 目标

1. **流水化 FP FMA**：把 `MulAddRecFN`（64 位尾数乘 + 指数/规格化/舍入）拆成多级流水；级数按 100 MHz 收敛需要定（先给出每级延迟评估），目标单级 ≤ 10 ns（含布线余量）。
2. **整数乘法**：若综合显示 `mul.*` 也在关键路径，按同一口径流水化（DSP48 输入/输出寄存器 + 必要的部分积流水）；若不在，记录证据说明。
3. `WumingCore` 增加对应的等待状态（`sFma`/`sMul`），写回在 `done` 拍；多周期期间**不采样中断**（与 `sDiv`/`sSwym` 同口径）。
4. 周期：给出 `ftfma`/`fofma`（及必要时 `mul.*`）的新周期实测值；`ftdiv`/`fodiv` 等既有 FP 路径不回归。
5. 功能等价：改前 RTL 钉 oracle，覆盖 FP FMA 的 NaN/±∞/0/次正规/舍入模式（按 spec 07 册）与整数乘法全宽度；逐值相等。
6. 综合（Vivado 2025.1、`xc7k325tffg900-2`、`-directive runtimeoptimized`、DPI stub）：**50 与 100 MHz 两档并行评测**，**100 MHz WNS ≥ 0** 为通过；若仍不过，给出剩余关键路径、缺口 ns、还需什么改动（属本任务或后续）。

## 验收（逐条贴真实 rc）

1. 功能：`check_fma.py`/`check_mul.py`（或等价）全变体 × 特殊值/舍入模式，oracle 来自改前二进制（禁止同源自比）。
2. 周期 trace：新旧对比，逐指令；`ftdiv`/`fodiv` 不回归。
3. **可达 FAIL ≥2 路**：① 流水级数少一级 ⇒ 100 MHz WNS 变负或周期断言红；② 舍入/NaN 语义改错 ⇒ 功能断言红；均 `cp`+md5+`touch` 还原并重建回绿。
4. 综合 100 MHz WNS ≥ 0；50 MHz 同时为正；给 LUT/FF/DSP/BRAM。
5. 中断原子性：静态判据（Tiny 无中断源），不得写成行为验证。
6. `check-patch-tree`（私有树）chipyard 段 0；`check-component-changelog` rc=0；`check-gem5-decode` 不受影响。
7. 不改其它指令语义、不改 spec、版本号未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-007` 的私有树，共享树只读；综合可派 `server207/208`、`zzx-NF5280`（两档并行），跑完清临时目录；完成区不写具体 `.work/**` 路径。
