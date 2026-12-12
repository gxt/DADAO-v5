# m21-chipyard-046: wuqing `wbq→MEM→RAS→auxData` 锥的 RTL 切段（+1 拍）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-037`（A/B 数据：Explore 臂 12.112/28、剩余结构 ~2.1 ns）
**可并行分片**：否（`WuqingMemory`/`WuqingId`/`WuqingRas` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R + 重标 S12–S18）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（037 结论）

037 的 A/B 证明：放置能解释约 1 ns，**剩余 ~2.1 ns 是结构**。B 臂原始路径逐段实测（自 5.728 ns 起）：

- `wbq→mem` 1.40 ns、`mem→ras` 2.27 ns、**RAS 63:1 读 3.57 ns**、`mem` 尾段 4.89 ns；
- 锥总 12.112 ns / 28 级；切点在 **12.962 ns**（auxData/RAS 读口处）。

## 目标

按 037/reviewer 的首选切法：把 **ID `auxData` / RAS 63:1 读口**在 ID→MEM 边界寄存一档（即 +1 拍），把锥切成 **7.23 / 4.89 ns** 两段（均 <10 ns）；顺带评估 `pushEntry.data` 按源拆分（0 拍、只压尾段，单独不够，作低成本先行）。

- 切段会 **+1 拍**：必须按 036 口径显式重标 S12–S18，并在完成区给「+1 前后」逐项对照；
- 不改架构语义（RAS/前推/异常优先级不变）。

## 验收

- 先给路径逐段分解（037 B 臂原始 28 级），再实施；写清切点与拍数变化。
- 功能：275/275 + trace 40/40；RAS 专项（call/ret/FOLD/spill/RASOF/RASUF）、`ldm/stm`、`cs.*` 不回归。
- **周期**：S12–S18 重测，逐项给出「+1 前后」；同镜像 A/B（改前/改后/还原）验证每族一致 +1（或按实际增量）。
- 100 MHz P&R（同 flow），g1–g8 + 新键 `wbq→pushEntry`/`auxData→…`；与 canonical（当前 −1.614）比较；族换源统计。
- 注入：回退切段 ⇒ 锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md` + 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-037-wuqing-WB入队AB.md` 的 A/B 数据与逐段；
- `.tao/tasks/chipyard/m21-chipyard-036-wuqing-ID第二拍.md` 的 +1 拍重标口径；
- `m21-chipyard-010` 的「压平 mux 无收益」负结论（本次对象不同，需按 probe 判）。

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
