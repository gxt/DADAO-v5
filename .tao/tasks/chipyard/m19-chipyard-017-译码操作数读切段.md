# m19-chipyard-017: 译码/操作数读切段（sExec 拆两拍，消取指→异常控制锥）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-016`（写回级寄存）
**可并行分片**：否（与 015/016 同改 `WumingCore` 状态机，串行）
**预估**：16–24 h
**档位**：大改
**状态**：待开始

## 背景（016 落地后的 routed 实测）

`m19-chipyard-016` 写回级寄存落地后，rf 写回锥已离开 top-100。100 MHz routed 最坏路径（布线报告路径 1）：

- 起点 `core/qHead_reg[1]/C`（fetch 队列头指针，扇出 **104**），终点 `core/gewu/causeInfo_0_reg[63]/D`（异常 cause_info 向量）
- **23.660 ns** = logic 4.495（19%）+ route 19.165（81%），**63 级**（CARRY4=13、LUT6=26、LUT5=6、LUT4=5、LUT3=2、LUT2=6、MUXF7=3、MUXF8=2）
- 途经 netlist 名：`qCount` → `slowWp` → `slowOp` → `mulW1En` → `fma/fmaFo/clsSrcStart` → `fpSlow/remFo` → `ras/cR`(fo=**1024**) → `rf/cR`/`passBitsZ` → `ras/memBase`(64 位 CARRY4 链) → `ras/memStart` → `wbRaIdx`/`wbRasOp`(fo=**691**) → `imul/ip`/`prevIp` → `causeInfo`
- 另有少量同源路径终点为 `nextBeatReg_reg[39]/D` 等；top-100 全为 `qHead → gewu`

**根因（已读私有树 RTL 定位）**：`WumingCore` 是**单发射状态机核**（非流水线）。`sExec` 一拍内组合地完成：`inst = qData(qHead+curOff)`（队列头索引）→ `d = decode(inst)` → 操作数读（含 ra 库经 `ras`/MemRAS 环译码）→ 执行/访存地址（`memAddrNow = srcA + …`）→ 异常判定 → `excpInfo`（`enterHmon` 的 `info` = `ip`/`inst`/`memAddrNow`/`callRetAddr`…）→ 同拍写 `gewu.causeInfo`。`qHead` 扇出 104 进入整条锥；寄存器堆读地址、`memBank` 等 fo>50 的高扇出网是 81% 布线的来源。路径里的 `slowWp`/`slowOp`/`mulW1En`/`clsSrcStart` 是译码结果 `d.*` 派生的跟踪寄存器（`slowWp`/`slowOp` = 慢指令移位/位域跟踪；`mulW1En` = FMA/乘写 1 使能；`clsSrcStart` = 块分类源起始），出现在路径里是译码锥的旁支，非独立根因。

## 目标

1. 把 `sExec` 的单周期「取指+译码+操作数读」锥从「执行+异常+写回」里**切出来**：新增译码/操作数读流水级，寄存 `inst`/`ip`（或译码 `d`）与操作数 `srcA`/`srcB`/`readC`；第二拍才执行、判异常、写 `causeInfo`（经 016 写回级提交）。
2. 切点选在**寄存器堆读**处：让读地址/`memBank` 等 fo>50 的高扇出网变成**寄存输出**（物理上就近放 rf），直击 81% 布线；异常判定分两段（译码类故障第一拍、访存/执行类第二拍），不再同拍全 mux。
3. 复测 50/100 MHz：**目标 100 MHz WNS ≥ 0**；若单刀未达，给剩余锥（预计瓶颈转移到「取指+译码+操作数读」锥，约 13 ns）与缺口，不设假收敛。

## 候选切法（已比选，本刀采用 B）

- **A（不加拍）队头译码预寄存 + 扇出复制 + 异常帧解耦**：预寄存 `qData(qHead)`/`d`；`qHead`、寄存器堆读地址 `max_fanout` 复制；`excp*` 在 core→gewu 边界寄存一拍（异常进入 +1 拍，正常指令不变）。合计削 ~7-8 ns（剩 ~15-16 ns）。**不够 100 MHz**（需 ≤10 ns），50 MHz 勉强；只作伴随优化，不作本刀主收敛。
- **B（加拍，推荐）译码/操作数读流水级**：见「目标」。把 23.66 ns 切成「取指译码读操作数」≈13 ns 与「执行异常」≈8-10 ns，瓶颈 23.66→~13 ns。
- **C（加拍，更彻底）IF/ID + ID/EX 两级**：全族 +2 拍，接近完整流水线；跨度太大，不拆作单刀。

## 口径

- 判据用**布线后** WNS/TNS（`Process-07 §5c`），非综合后；阶段延迟读 `DATAPATH_DELAY`，与 slack 分列不换算（`10−slack ≠ delay`）。
- 「100 MHz WNS ≥ 0」为通过；50 MHz 为回退档，两档并测。
- 周期契约由主会话统一更新（engineer 只给实测值）；本刀不得升版本号、不改 spec/契约语义。

## 周期变化表（预期，实测为准）

**现周期 = 016 落地后的实测值**（016 已完成「写回族 +1」）；本刀（B）在 016 基础上再 +1。engineer 逐族实测后回报，主会话批量更新 `contracts/wuming-cycles.yaml` + `docs/core-wuming-cycle-model.md` + gem5 `wuming_cycles.cc`。

**叠加口径**：017 与 016 叠加后，相对 M19 起点（016 前）——写回族 016 +1 + 本刀 +1 = **+2**（如 add.si 1→2→3、mul.uw 6→7→8、ftfma 11→12→13）；不写回族 016 +0 + 本刀 +1 = **+1**（如 fence 1→2、st.o 7→8、swym 1+N→2+N）。契约批量更新按叠加后的**终值**落。

| 族 | 现周期（016 后实测） | 预期（B，全族 +1） | 若选「仅单周期族 +1」 |
| --- | --- | --- | --- |
| add.si | 2 | 3 | 3（单周期，仍 +1） |
| add/sub.uo dual | 3 | 4 | 3（慢·复用，+0） |
| cs.n | 3 | 4 | 3（慢·复用，+0） |
| mul.uw | 7 | 8 | 7（慢·复用，+0） |
| mul dual | 8 | 9 | 8（慢·复用，+0） |
| clmul dual | 4 | 5 | 4（慢·复用，+0） |
| ftadd | 8 | 9 | 8（慢·复用，+0） |
| ftfma | 12 | 13 | 12（慢·复用，+0） |
| ftdiv | 29 | 30 | 29（慢·复用，+0） |
| it2ft | 6 | 7 | 6（慢·复用，+0） |
| ld.o | 7 | 8 | 7（慢·复用，+0）* |
| ldm.o | 19 | 20 | 19（慢·复用，+0）* |
| rd2rd | 5 | 6 | 5（慢·复用，+0） |
| lr.o | 7 | 8 | 7（慢·复用，+0）* |
| sc.o | 2 | 3 | 3（单周期，仍 +1）† |
| fence | 1 | 2 | 2（单周期，仍 +1） |
| swym N | 1+N | 2+N | 2+N（单周期，仍 +1） |
| st.o | 7 | 8 | 7（慢·复用，+0）* |
| stm.o | 19 | 20 | 19（慢·复用，+0）* |

`fodiv`、`br/jump/call/ret/trap/cfx2/nop` 等未列入者按同一口径：写回族 016 已 +1、本刀再 +1；不写回族本刀 +1；终值以 016 完成区实测为准。

\* `ld/st/ldm/stm/lr` 的访存地址 `memAddrNow` 在 `sExec` 一拍内由操作数算出、正是本刀关键路径的一部分；「复用现有分拍不加拍」能否成立需 engineer 确认（若不能，这些族在「仅单周期族 +1」口径下仍 +1）。
† `sc` 成功路径走 `sMreq`、失败路径 1 拍；按 016 实测「sc.o 1→2」作单周期计，归类需 engineer 复核。

## 验收（逐条贴真实 rc）

1. **功能等价**：改前 RTL 钉 oracle；40 个 `tests/inst` 代表例 + 零号探针 + FMA/cs/stm/LR-SC 逐字节相同；arith/fma/mul/fpcvt/div 全绿。
2. **周期**：全族 +1 拍（逐类记录）；三平台（chipyard/gem5/QEMU）周期对照同步，不回归。
3. **可达 FAIL ≥2 路**：① 去掉操作数读级寄存（直连）⇒ 时序断言红（WNS 回退到 ~23 ns）；② 周期断言把「+1」改「+0」⇒ 周期红；`cp`+md5+`touch` 还原重建回绿。
4. **综合**：50/100 MHz 两档（`Process-07 §5c`：私有树载荷、节点目录、md5 校验、用完即清、只按自己进程组杀）；必须 `EXIT=0`+`FLOW_OK`；给 LUT/FF/BRAM/DSP 与 WNS；报告关键路径是否离开 `qHead→causeInfo` 锥、落到哪一段。
5. `check-patch-tree`（私有树）chipyard 段 0；不改 spec/契约语义、版本未升、不接板。
6. 完成区写清与 015/016 的合并处置（三者都改 `WumingCore`/状态机，合并取并集、以本刀为准）。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-017` 的私有树，共享树只读；综合按 `§5c`；完成区不写具体 `.work/**` 路径。

## 待裁定

1. ~~周期口径~~ **已定（用户 2026-12-02）：全族统一 +1 拍**（本表「预期 B」列），按「叠加后终值」落契约与 gem5 同步；第三列（仅单周期族 +1）作废，仅保留为历史比选。
2. **切点位置**：寄存「译码 `d` + 操作数读结果」还是只寄存「操作数读结果」——影响第一段长度（~13 ns vs ~18 ns）与下一刀方向；engineer 实测后回报，本刀先按「译码+操作数读」切。
3. **netlist 层级命名**：报告里 `qHead/slowWp/memBase/wbRaIdx` 被标为 `gewu/`、`fma/fmaFo/`、`ras/`、`imul/` 前缀，是 Vivado 展平/重建层级的产物（这些寄存器实际在 `WumingCore`）；逐信号精确敏感化需 engineer 在私有树 netlist 复核，不改变本刀结构结论。
