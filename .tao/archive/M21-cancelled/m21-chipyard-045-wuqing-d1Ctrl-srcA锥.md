# m21-chipyard-045: wuqing `d1Ctrl → id2ex_srcA` 锥（ID2 后半）

> **归档（用户 2026-12-14 裁定 6A）**：M21 改为“以清晰流水线划分为目标”，本任务按关键路径切段的路线终止；暂停现场保留于运行期证据，不再派单/合并。

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-036`（ID1/ID2 拆分）、`039`/`044`（probe 数据）
**可并行分片**：否（`WuqingId`/`WuqingBuses` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R）
**档位**：中改（复核 ≤40 min）
**状态**：已取消（2026-12-14 用户 6A 裁定归档，不合并）
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（039/044 后实测）

036 把 ID 拆成 ID1（译码）/ ID2（读口+前推+scoreboard）后，ID2 后半仍超预算：

- `d1Ctrl → id2ex_srcA`（ID `i1`）：**10.503 ns**（039），044 后 11.969 ns（同族）；
- **048 后新 worst 同终点**：`id2ex_ipPlus4 → id2ex_srcA` **9.834 ns / 19 级**（032/044 flow），并入本件（同读口选择锥，不新开号）；
- ID2 的 `i2 ibuf→d1Ctrl` 已降到 8.846；超的是 `d1Ctrl`（ID1 寄存的控制包）→ 读口/前推选择 → `id2ex`。
- **048/041 后**：041（RegFile 写口拆分）0 拍、写口族两 flow 均不在 top-100；032/044 flow post worst `topReg/mrptrReg→escape*`（−0.431），M19 flow postc worst `wbq/entries_2_grp→dData`（−0.220），同族仍有 `id2ex_ipPlus4→escape*`/`→id2ex_srcA`；041 postc −0.220 对 canonical +0.054 为 candidate。

## 目标

先分解 10.5–12 ns 的级数，再选最小改动：

1. `d1Ctrl → 读口索引/一位热码` 与 `读口索引 → srcA 选择` 分两段量；
2. 候选：
   - A：ID2 内把读口索引/前推选择再寄存一拍（等价 ID 第三拍；会改拍数，须显式重标）；
   - B：ID1 结束前预译码 src 组/索引（随 `d1Ctrl` 带一位热码），ID2 只做 mux 选择；
   - C：把第三源（`srcC`）与 `srcA/srcB` 分开寄存（第三源已在 ID2 的 `second` 拍，先看它是否主段）。
3. 改完先功能（275/40 + 冒险/前推专项），再 100 MHz P&R。

## 验收

- 锥分解表 + 选型理由。
- 功能：275/275 + trace 40/40；背靠背 RAW/WAW、WB→ID 前推、`add.si/aip.si` 读改写、`cs.*` 条件写。
- 周期：同镜像 A/B 逐镜像相等；若选 A 改拍数，必须显式重标 S12–S18 并说明。
- 100 MHz P&R（同 flow），g1–g8 + 新键 `d1Ctrl→id2ex_srcA` 与 `id2ex_ipPlus4→id2ex_srcA`；族换源统计；与 canonical 最新数比较（合并后复测；048 canonical +0.054）。
- 注入：回退改动 ⇒ 锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 chipyard patches + docs + 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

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
