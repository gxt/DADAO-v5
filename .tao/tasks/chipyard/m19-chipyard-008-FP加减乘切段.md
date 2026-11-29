# m19-chipyard-008: FP 加减/乘切段 + FMA 舍入级再切（冲 100 MHz）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-007`、`m19-fpga-001`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：待开始

## 背景

按 `.tao/knowledge/timing-m19.md` 的分类（角色判据，超周期倍数只作校核）：

- `m19-chipyard-007` 把 FP FMA 切成 7 段（8 拍）后，关键路径转到 **FP 加减 `WumingAddRecFN`（56–58 ns，142–143 级）**；FMA 自身 S6（舍入）单级 **11.54 ns**，把单级上限压到 ≈87 MHz。
- 目标 **100 MHz**（50 MHz 回退档），两档并测，**100 MHz WNS ≥ 0** 为通过判据。
- 用户 2026-11-29：按 DDLN D011 的判据，FP 加减/乘属「复用 + FP 主路径」⇒ **切段**，不用 MCP。

## 目标

1. **FP 加减**（`WumingAddRecFN`，`ftadd/ftsub/foadd/fosub`）切段：先按逻辑边界评估每级延迟（目标 ≤8 ns），预计 4–5 级；加 `sFpAdd` 等待状态，写回在 `done` 拍，多周期不采样中断。
2. **FP 乘**（`WumingMulRecFN`，`ftmul/fomul`）切段：预计 3–4 级；同一状态机口径。
3. **FMA S6（舍入）再切一级**：把 11.54 ns 降到 ≤8 ns，使 FMA 单级上限不再卡在 87 MHz。
4. 周期契约由主会话在定稿后批量更新（本任务只给实测值）。
5. 综合（Vivado 2025.1、`xc7k325tffg900-2`、`-directive runtimeoptimized`、DPI stub）：**50/100 MHz 两档并行**，**100 MHz WNS ≥ 0**；否则给出剩余关键路径、缺口 ns、所需改动。

## 验收（逐条贴真实 rc）

1. 功能等价：改前 RTL 钉 oracle；FP 加减/乘覆盖 NaN/±∞/0/次正规/4 舍入方向/两格式；FMA 回归；逐值相等（禁止同源自比）。
2. 周期 trace：`ftadd/ftsub/ftmul/…` 新旧对比；`ftfma`/`fofma`、`ftdiv`/`fodiv` 不回归。
3. **可达 FAIL ≥2 路**：① 某 lane 少一级 ⇒ 周期断言红；② 舍入/NaN 语义改错 ⇒ 功能断言红；均 `cp`+md5+`touch` 还原并重建回绿。
4. 综合：**100 MHz WNS ≥ 0**、50 MHz 同时为正；给 LUT/FF/DSP/BRAM 与关键路径归属。
5. 中断原子性：静态判据（Tiny 无中断源），不得写成行为验证。
6. `check-patch-tree`（私有树）chipyard 段 0；`check-component-changelog` rc=0；`check-gem5-decode` 不受影响。
7. 不改其它指令语义、不改 spec、版本号未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-008` 的私有树，共享树只读；综合可派 `server207/208`、`zzx-NF5280`（两档并行），跑完清临时目录；完成区不写具体 `.work/**` 路径。
