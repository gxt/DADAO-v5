# m21-chipyard-039: wuqing `id2ex_ctrl_dst0 → mdu/busy_*` 锥（038 后 new worst）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-038`（数据来源）
**可并行分片**：否（`WuqingCore`/`WuqingMdu` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R ≈ 90–110 min）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（038 后实测）

038 把 13.096 ns 的 `id2ex_imm → mdu/fpSlow/remFt/rmagZ` 锥消掉后，100 MHz 新 worst 换到**另一族**：

```
id2ex_ctrl_dst0 → mdu/busy_2_7/D（及同类 busy_* / res_redirectTarget）
```

- data path **12.374 ns**；WNS **−2.705**（038 后）；
- top-100 起始 `id2ex_ctrl_dst0`=98、`srcAIdx`=2；终点 `res_redirectTarget`=26 + `busy_*`；
- 与 038 的 fpSlow CE 锥**无关**，是本件独立的新锥。

## 目标

只处理这一条锥，先分解、再选最小改动：

1. 用 038 的 probe 脚本取该锥完整级数清单（逻辑/route 占比、模块归属），区分：
   - `id2ex_ctrl_dst0`（目的索引）→ scoreboard busy 位写/清（`busy_*` D/CE）；
   - `id2ex_ctrl_dst0` → `res_redirectTarget`（重定向目标）；
2. 候选（按最小改动排序，A/B 优先）：
   - A：目的索引/一位热码在 EX 入口寄存（或随 `id2ex` 一起寄存，避免长组合）；
   - B：busy 位按 bank 拆分写使能（减少单网扇出/布线）；
   - C：`res_redirectTarget` 路径单独寄存（若它才是主段）。
3. 改完先跑功能（275/40 + 重定向/异常专项），再做 100 MHz P&R。

## 验收

- 锥分解表（逐级）+ 选型理由。
- 功能：275/275 + trace 40/40；重定向/异常专项（`br/jump/call/ret`、`trap`/`escape`、`cfx2*`）不回归。
- **周期**：同镜像 A/B（改前/改后/还原三份独立重建）逐镜像拍数相等；若候选改了延迟，显式重标 S12–S18。
- 100 MHz 重 P&R（同 flow），g1–g8 probe + **新键** `id2ex_ctrl_dst0 → {busy_*, res_redirectTarget}`；族换源统计。
- 注入：回退改动（或 busy 位不寄存）⇒ 该锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md` + 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-038-wuqing-mdu-fpSlow锥.md` 的完成区、probe 脚本与 `decompose-base.json`；
- `m21-chipyard-020/021`（wuming 的 CE/扇出处置思路）。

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
