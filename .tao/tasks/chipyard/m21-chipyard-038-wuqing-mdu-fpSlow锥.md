# m21-chipyard-038: wuqing `mdu/fpSlow` 的 CE 锥（100 MHz 当前 worst）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-036`（ID 第二拍；数据来源）
**可并行分片**：否（`WuqingMdu`/`WuqingExecute` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R ≈ 90–110 min）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（036 后实测）

100 MHz 同 flow（server208，6550 s）后 top-100 **100/100** 都是同一条锥：

```
id2ex_imm_reg[1] → mdu/fpSlow/remFt/rmagZ_reg[20]/CE
```

- data path **13.096 ns**、27 级；WNS **−3.729**；
- 035（ID 第二拍之前）的 worst 已是同族 `id2ex_ip → mdu/fpSlow` 13.311 ns ⇒ **与 ID 切段无关**，是 MDU 的 FP slow 单元锥；
- 036 的 ID 两半 g7 11.342 / g8 11.398 是下一级目标，不是当前 worst。

## 目标

只处理这一条锥：把 `imm`（含舍入/方向字段）到 `fpSlow` 的 `rmagZ`/`remFt` CE 路径缩短到 ≤10 ns，或在结构上把它移出 CE。

先做**锥分解**（必须先给数据）：
1. 用 036 的 probe 脚本取该锥完整 27 级清单，标出哪几级是「imm 译码/舍入模式 mux」、哪几级是「fpSlow 内部状态/CE」；
2. 对照 `WuqingMdu` 的 `fpSlow` 实现与 wuming `m21-chipyard-009`（fpSlow rounder split=2）与 `m21-chipyard-005`（转换/缩放 4 级）的既有结论，选**最小改动**：
   - 候选 A：在 MDU 启动时锁存 imm/舍入模式（若已有 start 锁存则补齐该字段）；
   - 候选 B：把舍入模式译码移到 EX，随 issue 一起寄存；
   - 候选 C：`fpSlow` rounder 再切一段（只在前两者不足时做，需评估对 `fpSlow` 延迟/周期的影响）。

## 验收

1. 锥分解表（27 级逐级：逻辑/布线占比、所属模块；候选取舍理由）。
2. 功能：275/275 + 40/40 trace；FP 专项（`ftdiv/foroot/ftfma`、转换/缩放、`fpSlow` 代表例）不回归。
3. **周期不变**：同镜像 A/B（改动前/后/还原三份独立重建）逐镜像拍数相等；S12–S18 与 036 一致（若候选 C 改了 `fpSlow` 延迟，必须显式重标并在完成区说明）。
4. 100 MHz 重新 P&R（同 flow），032 同款 probe：记录 WNS/TNS 与 g1–g8（尤其该锥是否消失/换源）；**族换源统计**（top-100 起始/终点）。
5. 注入：把改动回退（或 imm 不锁存）⇒ 该锥回来/断言红；`cp`+md5 还原回绿。
6. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md`（回填）+ 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
7. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
8. P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-036-wuqing-ID第二拍.md` 的完成区与 probe；
- `.tao/tasks/chipyard/m21-chipyard-009-fpSlow舍入切段.md`、`m21-chipyard-005-转换缩放切段.md`（wuming 同类）；
- `docs/core-wuqing-microarch.md` §6.3。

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
