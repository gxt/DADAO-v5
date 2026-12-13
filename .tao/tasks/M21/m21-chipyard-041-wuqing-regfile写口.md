# m21-chipyard-041: `WuqingRegFile` 写口按 bank 拆分 + 索引预译码

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-039`/`040`（同根因批量清理）；与 `048` 同改 `WuqingWriteback`/`WuqingCore` ⇒ **048 先，041 后**
**可并行分片**：否（`WuqingRegFile` 单写者）
**预估**：6–10 h（含一次 100 MHz P&R）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（同类结构，规模最大）

`WuqingRegFile.scala.patch`：

```scala
val mem = RegInit(VecInit(Seq.fill(4)(VecInit(Seq.fill(64)(0.U(64.W))))))
when(io.wEn && io.wGrp =/= 2.U) {
  mem(io.wGrp)(io.wIdx) := io.wData
}
```

- 数组规模 **4 bank × 64 槽 × 64 位 = 16384 个 FF**；
- 写使能 `wGrp`（2 位）+ `wIdx`（6 位）译码到 4×64 个寄存器（每个 64 位）；`wIdx` 的 6 根线理论上扇到 **16384 个 CE**；
- 读口是 4 个 64:1 mux × 64 位（`rd/rb/rf` 各 2 读 + `x/z` 辅助读），与写口是两回事，本件只处理写口（读口另测）。

## 目标

先 probe 确认 WB 写口是否在 top-100（`-from *wb*` / `-to *rf/mem_*`）；若在：

1. 按 bank 拆 4 个独立写口：`when(we && grp===b) mem_b(idx) := data`，每 bank 内部 6→64 一位热码；
2. 把写索引/一位热码在 WB 入口预译码（或由 MEM/WB 寄存器携带），写口只做 `bank_en & onehot`；
3. 物理上把每个 bank 的 64×64 FF 放在自己的读口旁，idx 网按 bank 复制（16384→4096/ bank）。

## 验收

- probe 前后 delay/级数/扇出。**结构整改必做**（用户 2026-12-13：按 bank 拆分写口不因“当前时序满足”而跳过）；probe 用于选型与效果验证。
- 功能：275/275 + trace 40/40；写回专项（各 bank 写、`rd0/rb0/rf0` 特殊写、`set.w` 16 位 lane、`rrrr` 双目的、`ldm` 块写）。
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
