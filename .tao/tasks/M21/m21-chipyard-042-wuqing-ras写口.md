# m21-chipyard-042: `WuqingRas.entries` 写口分层（63 路动态索引）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-034`（RAS 读口已收敛）、`039`/`040`/`041`（同类）
**可并行分片**：否（`WuqingRas` 单写者）
**预估**：6–10 h（含一次 100 MHz P&R）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景

`WuqingRas.scala.patch` 的写口（034 只处理了读口）：

```scala
entries(topPtr) := ...        // PUSH
entries(pushPtr) := ...       // SPILL
entries(phys(io.wIdx)) := ... // 软件写 raN
```

- 数组 **63 项 × 48 位**（约 3024 个 FF）；
- `topPtr`/`pushPtr`/`phys(wIdx)` 都是 6 位动态索引 ⇒ 每写一次就有 63 路译码扇出到 3024 个 CE；
- 034 之后 top 读已寄存，但**写**仍是动态索引；若它出现在 top-100，按同一根因处理。

## 目标

先 probe（`-from *ras/...*`、`-to *entries_*`）确认是否在 top-100；若在：

1. `entries` 按物理槽拆成独立写使能（一位热码 63 路），索引在 EX/MEM 预译码后寄存；
2. PUSH/SPILL/软写三条路径都走 `onehot & we`，避免 6→63 译码直接进 3024 个 CE；
3. 保持 RAS 语义（FOLD/SPILL/REFILL、RASOF/RASUF、软写 `ra63/62/0`）。

## 验收

- probe 前后 delay/级数/扇出。**结构整改必做**（用户 2026-12-13：按 bank 拆分写口不因“当前时序满足”而跳过）；probe 用于选型与效果验证。
- 功能：275/275 + trace 40/40 + RAS 专项（16 槽探针）不回归。
- 周期：同镜像 A/B 逐镜像相等；S12–S18 不变。
- 100 MHz P&R（若改了），g1–g8 + 新 probe 键；族换源统计。
- 注入：回退改动 ⇒ 锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
