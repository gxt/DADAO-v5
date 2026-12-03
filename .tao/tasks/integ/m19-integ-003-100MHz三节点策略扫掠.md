# m19-integ-003: 100 MHz 三节点布局策略扫掠（同一载荷、不同 directive）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-chipyard-018`（当前 100 MHz RTL）
**可并行分片**：是（3 个节点各一臂，互不干扰）
**预估**：4–6 h
**档位**：中改
**状态**：待开始

## 背景

100 MHz 现在 **−7.702 ns**（018 的 RTL，`AltSpreadLogic_high` + `Explore` 才布通）。但**默认 flow 会布不通**：`m19-chipyard-018` 实测默认 `place_design` 跑 **5 h 14 m** 后仍报 `262 node overlaps`（`ERROR [Route 35-2]`），只能放弃。`m19-fpga-003` 又在带 shell 的构建上确认 `AltSpreadLogic_high` 稳定布通。

Vivado 的全局布局是迭代搜索，**没有用户可设的迭代上限**；能控制的是：① 选 directive（决定搜索策略）；② 外部 wall-clock 超时；③ 布局结束立刻写 `placed.dcp`（此后中断可续 route）。

用户 2026-12-03：三台综合节点（`server207` 64 核 / `server208` 64 核 / `zzx-NF5280` 16 核）**分别跑不同策略**，一次拿到对比。

## 目标

1. 用**同一载荷**（master 补丁集下的 `DigitalTop`，`WumingTinyConfig`，100 MHz 约束）在三个节点各跑一臂：

   | 臂 | 节点 | place_design | route_design |
   |---|---|---|---|
   | S1 | server207 | `-directive AltSpreadLogic_high` | `-directive Explore` |
   | S2 | server208 | `-directive Explore` | `-directive Explore` |
   | S3 | zzx-NF5280 | `-directive ExtraTimingOpt` | `-directive Explore` |

2. **控制手段（硬性）**：
   - 每臂加**分段上限**：`synth` 1 h、`place` **4 h**、`route` **2 h**（`timeout` 分开计时），任一阶段超时即记 `TIMEOUT(<阶段>)` 并保留日志，**不得**无限跑；
   - 布局结束后立刻 `write_checkpoint placed.dcp` 并检查**合法性**（是否报 `node overlaps`）；非法即记 `ILLEGAL`，不进入 route；
   - 记录每臂各阶段耗时（synth / place / route）。
3. 产出对比表：`臂 / 节点 / 合法性 / WNS / TNS / failing / LUT / FF / BRAM / DSP / synth 耗时 / place 耗时 / route 耗时 / 是否超时`；与 018 的 `−7.702`（AltSpread+Explore）对比。
4. 给结论：**当前 RTL 在最好用的策略下 100 MHz 的下界是多少**、哪条 directive 值得固化进 flow 默认值。
5. 附一次**受控反例**：在任一节点上用 `place_design -directive Default` + **2 h** 超时跑一次。
   - 目的分两层：**2 h 内不完成 ⇒ 记 `TIMEOUT(place)`**，说明默认策略远慢于 `AltSpreadLogic_high`（后者 ~1–2 h 内合法布通）；
   - 「最终是否合法」这一层**不重跑**：`m19-chipyard-018` 已有实测（5 h 14 m 后 `262 node overlaps`、`ERROR [Route 35-2]`），引用该记录即可。
   - **不要**为复现非法状态烧 5 h。

## 验收（逐条贴真实 rc/输出）

1. 三臂各一份原始 `rpt`/`log` 与 `vivado.EXIT`；墙钟耗时；合法性判定（`node overlaps` 有/无）。
2. 对比表齐全（上述字段），三个载荷的 `manifest` md5 相同（同一载荷）。
3. 受控反例：`Default` + 1 h 超时 ⇒ 记录 `TIMEOUT` 或 `ILLEGAL`（贴关键行）。
4. **可达 FAIL ≥1**：任一臂若把 `-directive` 写错（非法值）⇒ `vivado` 立即报错；或用受控反例证明「策略确实影响合法性与结果」（不是恒真）。
5. 节点卫生：`~/m19/<payload>/<freq>/` 用完即清、无残留 Vivado、只按自己 PID/进程组清理。
6. 不改 RTL/spec/契约、不升版本号、不接板；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；载荷按 `Process-07 §5c`（私有树生成、不进主仓/共享树）；三节点可并行，但**每个节点同一时刻只一臂**。
