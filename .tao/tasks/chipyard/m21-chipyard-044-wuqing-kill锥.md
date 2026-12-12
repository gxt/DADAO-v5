# m21-chipyard-044: wuqing `id2ex_ip → callFold → rasExc → kill` 锥（039 后 new worst）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-039`（数据来源）
**可并行分片**：否（`WuqingExecute`/`WuqingMemory`/`WuqingRas` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R ≈ 90–120 min）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（039 后实测）

039 把 `dst0` 族 98→0 后，100 MHz 新 worst：

```
id2ex_ip → callFold → rasExc → mdu/busy_3_5/D
```

- **11.595 ns / 33 级**；同族另有 ID `i1` 10.503 ns（`d1Ctrl→id2ex_srcA` 一侧）；
- 形状：`id2ex_ip`（IP）→ `callFold` / `rasExc` → 例外 → `kill` → MDU `busy` 的 D；
- 与 038/039 修掉的锥不同族，是 032 切段点②「MEM 例外杀停」的残留。

## 目标

先分解（用 039 的 probe 法），再按最小改动修：

1. 取该锥完整 33 级清单，区分：
   - `id2ex_ip → callFold/rasExc`（RAS 例外判定）；
   - `rasExc → 例外/kill`；
   - `kill → mdu/busy D`。
2. 候选（最小优先）：
   - A：`callFold`/`rasExc` 在 EX 入口寄存（IP 已寄存，但 RAS 例外判定可再收一拍）；
   - B：按 032 切段点② 把 MEM 例外杀停改到 **WB 提交点 / wbq 按 tag 丢弃**（`killFromWb`/`wbSeq` 已是现成信号）；
   - C：ID `i1`（`d1Ctrl→srcA`）单独寄存/预译码，作为第二目标（若 A/B 后它成为新 worst）。
3. 改完先功能（275/40 + 重定向/异常专项），再 100 MHz P&R。

## 验收

- 锥分解表（33 级逐级）+ 选型理由。
- 功能：275/275 + trace 40/40；`br/jump/call/ret`、`trap/escape`、`cfx2*`、RASOF/RASUF 专项不回归。
- **周期**：同镜像 A/B（改前/改后/还原三份独立重建）逐镜像拍数相等；若真改了 kill 时序导致 +1 拍，必须显式重标 S12–S18 并说明。
- 100 MHz 重 P&R（同 flow），g1–g8 + 新 probe 键 `id2ex_ip → {mdu/busy_*, rasExc}` 与 ID `d1Ctrl→srcA`；族换源统计。
- 注入：回退改动（或 kill 改回 MEM）⇒ 该锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md` + 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-039-wuqing-id2ex-ctrl-dst0锥.md` 的完成区与 probe；
- `docs/core-wuqing-microarch.md §6.3` 的切段点②。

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
