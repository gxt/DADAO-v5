# m19-chipyard-010: FP 比较/最小最大/转换的时序处理

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-008`、`m19-fpga-001`
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：待开始

## 背景

`m19-chipyard-008` 之后，FP 加减/乘已切段（7 拍）、FMA 9 级（10 拍）；50/100 MHz 仍未达，剩余关键路径是寄存器堆读地址锥（由 `m19-chipyard-009` 评估）。FP 比较/最小最大/转换/分类仍是**单周期组合**实现，尚未测量，属下一档：按 DDLN `E005` 的判据（先按功能角色，倍数只作校核）决定切段还是多周期路径约束。

用户 2026-11-29：目标 **100 MHz**，50/100 两档并测，100 MHz WNS ≥ 0 为通过。

## 目标

1. **先测**：对 `WumingCompareRecFN`（`ftcmp/focmp/ftmin/ftmax` 等）、`INToRecFN`/`RecFNToIN`（整数↔浮点、舍入）、`classifyRecFN`、`sclb` 分别做独立综合，给出每条指令的单独延迟（寄存器到寄存器，含布线）。
2. **按角色分类处理**：
   - 比较/最小最大：若 >10 ns 且属 FP 主路径 ⇒ 切段（2–3 级）；若 <10 ns 则保留单拍。
   - 转换/分类：频率低、一次性 ⇒ 若超周期 ≤2× 用 MCP（配 `-setup/-hold`），≥3× 切段；若 <10 ns 保留。
   - 缩放 `sclb`：同转换类。
3. `WumingCore` 按需要增加等待状态（`sFpCmp`/`sFpCvt`）或 MCP 约束；写回在 `done` 拍，多周期不采样中断。
4. 周期实测并记录（`ftcmp/focmp/ftmin/ftmax`、转换族、`sclb`）；`ftdiv/fodiv`、add/sub/mul、fma 不回归。

## 验收（逐条贴真实 rc）

1. 单条指令延迟表（独立综合）：每条的实际延迟与是否进入 SoC 关键路径。
2. 功能等价：改前 RTL 钉 oracle；比较的 NaN/±0/无序、转换的舍入/溢出/NaN、min/max 的 NaN 语义逐值相等。
3. 周期 trace：新旧对比；未改动指令不回归。
4. **可达 FAIL ≥2 路**：① 某条切段少一级 ⇒ 周期断言红；② 转换舍入语义改错 ⇒ 功能断言红；均 `cp`+md5+`touch` 还原重建回绿。
5. 综合：50/100 MHz 两档并测；**100 MHz WNS ≥ 0** 若仍未达，给出剩余路径（预期转向寄存器堆读锥，由 009/后续处理）与缺口。
6. `check-patch-tree`（私有树）chipyard 段 0；`check-component-changelog` rc=0；`check-gem5-decode` 不回归。
7. 不改其它指令语义、不改 spec/契约（周期由主会话批量更新）、版本未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-010` 的私有树，共享树只读；综合派 `server207/208`、`zzx-NF5280`（两档并行），跑完清临时目录；完成区不写具体 `.work/**` 路径。
