# m21-chipyard-040: core scoreboard `nbusy`/`ntag` 写口分层

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-039`（同类根因；039 修 MDU 表）
**可并行分片**：否（`WuqingCore` 单写者）
**预估**：6–10 h（含一次 100 MHz P&R）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（与 039 同根因）

`WuqingCore.scala`：

```scala
val nbusy = RegInit(VecInit(Seq.fill(4)(VecInit(Seq.fill(64)(false.B)))))
val ntag  = RegInit(VecInit(Seq.fill(4)(VecInit(Seq.fill(64)(0.U(32.W))))))
```

写口是**动态 `(grp, idx)`**（置位 `nbusy(dst0Grp)(dst0)`、清位 `nbusy(rfGrp)(rfIdx)`、EX 条件写清位、重定向整清），与 039 的 `mdu/busy` 完全同形。区别是 `ntag` 每个 bit 有 32 位数据 ⇒ 4×64×32 = **8192** 个带 CE 的 FF，`grp`+`idx` 译码扇出比 `busy` 更大。

## 目标

先 probe 确认它是否在 top-100（用 039 的方法：`-to *nbusy_*` / `*ntag_*`）；若在，按“利用 bank 已知”改写：

1. 按 bank 拆 4 个独立寄存器组，每组一个写口，`grp` 2→4 译码、`bank_en & idx_onehot`；
2. 置位索引在 ID/ID2 预译码（一位热码随 `id2ex` 或直接进 Core 的写口），EX 只做 `&`；
3. 清位路径（WB drain、EX 条件写、重定向整清）同样按 bank 拆分；`ntag` 的 32 位数据不要进译码。

## 验收

- probe 前后：`nbusy/ntag` 相关锥的 delay/级数/扇出。**结构整改必做**（用户 2026-12-13：按 bank 拆分写口不因“当前时序满足”而跳过）；probe 只用于选型与效果验证，不作为跳过条件。
- 功能：275/275 + trace 40/40；RAW/WAW 专项（背靠背 `set.zw`/`or.w`、`mul` 后读、`rrrr` 双目的、条件写为假、重定向后读）。
- 周期：同镜像 A/B 逐镜像相等；S12–S18 不变。
- 100 MHz P&R（若改了），g1–g8 + 新 probe 键；族换源统计。
- 注入：回退改动 ⇒ 锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 `hdl/chipyard/{patches/**,series,changelog.md}` + 任务书（必要时 `docs/core-wuqing-microarch.md` 回填）；不改 `sdd/spec/`/`sdd/contracts/`；不提交/不 push。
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
