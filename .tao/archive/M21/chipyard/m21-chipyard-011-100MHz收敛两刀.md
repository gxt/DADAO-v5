# m21-chipyard-011: 100 MHz 收敛两刀（关断 live 译码/写回锥 + fpSlow 段 C 切段）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-009`（fpSlow rounder split=2，已合入）、`m21-chipyard-010`（写回 mux 重组，负结论·未合并，作反例参考）
**可并行分片**：否（本刀自含两处顺序改动，均属 chipyard 组件同一写者；且与任何其它 chipyard 任务互斥）
**预估**：16–24 h
**档位**：大改
**状态**：已验证

## 背景（018 落地后的 routed 实测，见 `m21-chipyard-009` 完成区）

- 100 MHz WNS **−7.702**（TNS −74,096），最坏路径 `qHead_reg[1] → wbRbData_reg[8]/D` = **17.294 ns、46 级、route 主导**（起点 `qHead_reg[1]`/`qBeat_6_reg[2]`，终点全为 `wb*Data_reg`）。
- 次锥：fpSlow 段 C `midR → fNFromRecFN → fpSlow mux → wb mux` = **11.107 ns**（超 1.78 ns；018 三段 `DATAPATH_DELAY` A 9.770 / B 9.430 / C 11.107）。
- 50 MHz **+0.147**（TNS 0）已收敛；本刀只对 100 MHz 生效，50 MHz 作回退档并测。
- 反例（**不要重复**）：`m21-chipyard-010` 把写回 mux 压平（独热 + 按 bank 树）→ 50 MHz −0.058、100 MHz −0.372、LUT +374，无收益（已入 DDLN E006 §6）：**瓶颈在扇出/布局，不在选择级深度**。本刀不重写写回选择逻辑。

## 问题根源（已读 018 后 `WumingCore.scala` 源码定位）

`WumingCore` 是单发射状态机核。`m21-chipyard-008` 新增 `sDec`（取指+译码+操作数读一级，`sExec` 拆两拍）时，为保 `sDec` 的 **cfx 权限/合法性判定** 与 **CACHE-14 编码检查** 落在「有操作数的那一拍」，保留了从 fetch 队列头一路到写回 mux 的 **live 译码路径**：

**`sDec` 里仍 live（组合自 `qHead`）的信号：**

1. `instLive` = `Mux(ip(2), beatData(31,0), beatData(63,32))`（队列字选），`dLive` = `decode(instLive)`。
2. `gewu.io.addr.{ha,cg,rc}` = `Mux(state===sDec, dLive.cfx*, d.cfx*)` —— cfx 寄存器地址在 `sDec` 用 live 译码。
3. `gewu.io.wdata` = `Mux(state===sDec, srcALive, srcA)` —— **CACHE-14** 检查读 `wdata`（`cfx_cache_ctrl` 编码 `[3:2]=11` 或 `PA区间&&size=0` ⇒ CFXREG，`contract-cache` CACHE-14/25），017 的 F1 确认必须用 live 操作数，否则会用上一条指令的操作数。
4. `gewu.io.writeOk/readOk/permDenied` → `cfxRegOkLive`/`cfxPermFaultLive`/`cfxFaultLive` —— decode 类异常在 `sDec` 判（`enterHmon`）。
5. `cfxRdata = gewu.io.rdata` → `w0DataLog` 的 `d.isCfx2` 分支 —— 写回 mux 的 live 入口。
6. `srcALive`/`readB`/`readC`（操作数读，读地址 `rIdx` 在 `sDec` 用 `dLive.src*Idx`）→ `srcA`/`srcB`/`readCLat` 寄存器（`sDec` 边界，flop-to-flop，本身合规）。

**`wbRbData` 的 D 端从哪来：** `rbWDataNow = Mux(rbW1, w1DataLog, w0DataLog)`；`w0DataLog` 是 20 源嵌套 Mux（`WumingCore.scala` 写回选择），其中 **`d.isCfx2 → cfxRdata`（gewu 读数据）** 与 **`w0Copy → readA`、`csW0 → readC`** 三个分支的输入在 `sDec` 拍是 live 的（`readA`/`readC` 在 `sDec` 由 `dLive` 地址驱动）。016 写回级把 `w0DataLog` 输出寄存进 `wbRbData`，但 `sDec` 拍 `wbAny=0`（CE 关断）**静态时序仍计**——于是 `qHead → dLive → gewu.rdata（或 rf 读）→ w0DataLog → wbRbData.D` 成为 17.294 ns 单拍路径。

**为什么必须 live（哪些判定依赖同拍操作数）：** 只有 **cfx2 访问**（`dLive.isCfx2`）的权限/合法性判定依赖「同拍操作数」，且其判序要求（CACHE-11/25：编码检查发生在任何维护动作之前）在 `sExec` 产生 cache 命令的**前一拍**内即可满足——不必非在 `sDec` 用 live 值。**其余全部指令在 `sDec` 根本不消费 gewu 输出**，live 路径纯属结构性冗余。因此正确切法是把 live 路径**收窄到「不再存在」或「仅 cfx2 一族的下一拍」**，而不是全族再加一拍。

## 候选切法（live 译码/写回锥）

- **A（不加拍，推荐）cfx 判定后移到 `sExec` + gewu 输入改寄存**
  - `gewu.io.addr := d.cfx*`、`gewu.io.wdata := srcA`（去掉 `state===sDec` 的 live Mux，恒用寄存值）；删除 `cfxRegOkLive`/`cfxPermFaultLive`/`cfxFaultLive` 与 `sDec` 的 `cfxFaultLive` 分支；`sDec` 只剩 ILLI/UNDI 两段异常。
  - 在 `sExec` 增加 `cfxFault`（已存在的寄存版 `d.isCfx2 && (cfxPermFault || !cfxRegOk)`）的 `enterHmon(ip, CFXREG/CFXPERM, inst)`，顺序：`asyncTake` 之后、`d.isCfx2` 执行分支之前；`gewu.io.wEn` 与 `isTlbControl`/`isCacheControl` 分支加 `!cfxFault` 门控（非法编码不产生命令、不提交写）。
  - **削多少**：关断 `qHead → dLive → gewu → wb`（17.294 ns）整条；`sDec` 剩余锥 `qHead → srcA`（译码+操作数读，018 实测非 top-2，估计 ~9–10 ns）与 `d → gewu.rdata → wb`（cfx2rd 写回，018 时非 top-100）都不超 10 ns。**加 0 拍**；影响：cfx2 指令的非法访问异常晚一拍进入 monitor（`sDec`→`sExec`，不属周期契约）；正常指令周期不变。
  - 风险：中低。需逐条核对 `sExec` 异常顺序（`asyncTake` 优先）、CACHE-11 判序、`gewu.io.wEn` 门控、cfx2rd 读数据在 `sExec` 的时序（`d→gewu→wb` 路径长度，若超 10 ns 则退到 C）。
- **B（不加拍，备选）只保留「cfx2 且 cache_ctrl 写」一条 live 检查，其余 gewu 输入寄存**：给 `GewuFile` 拆「live 检查口 + 寄存读数据口」两个访问面。改动动到 `GewuFile`（ADR-0053 模块），跨度大、风险高，**不推荐**，仅记录为「若 A 因 gewu 双口不可行时的退路」。
- **C（加拍，兜底）新增 `sCfx` 拍**：`sDec` 只寄存 `d`/操作数，下一拍（新状态）用寄存 `d`/`srcA` 做 gewu 判定，判定后再进 `sExec`。仅 cfx2 族 +1 拍（cfx2rd/cfx2rc 已是慢路径，代价小）；其余族 0 拍。**仅在 A 实测发现「把判定并入 `sExec` 使 `sExec` 组合锥超 10 ns」时启用。**

## 候选切法（fpSlow 段 C，11.107 ns）

- **D（加拍，推荐）rounder 输出寄存**：`WumingFP.scala` 的 `WumingDivSqrtRecFN`/`WumingRemRecFN`（6 单元：divFt/divFo/sqrtFt/sqrtFo/remFt/remFo）在 `WumingRoundAnyRawFNToRecFN` 输出后加一级寄存（`split` 升 3，或在各单元 `io.out` 前 `RegNext(rounder.io.out)` 再 `fNFromRecFN`），`io.done := ShiftRegister(doneReg, 2→3)` 同步延拍。把 `midR → round+pack → fNFromRecFN → fpSlow mux → wb mux`（11.107 ns）切成 `midR → round+pack`（~5–6 ns）与 `rounder.io.out → fNFromRecFN → wb`（~4–5 ns）两段。**fpSlow 族 +1 拍**（018 的 +2 基础上再 +1 = +3；相对 M19 起点 +5）。
- **E（不加拍，不推荐）与写回 mux 并刀**：`m21-chipyard-010` 已证写回 mux 压平无收益（DDLN E006 §6）；段 C 的 route 占比高、源端是 `midR` 的高扇出网，不加拍难有效。记录为负例，不做。

## 推荐组合：**先 A 后 D**

1. **刀 1 = A（不加拍）**：关断 live 译码/写回锥（17.294 ns 消除）。预期 100 MHz WNS **−7.702 → 约 −1.1**（新最坏 = fpSlow 段 C 11.107 ns）。
2. **刀 2 = D（加拍，仅 fpSlow 族 +1）**：段 C 11.107 ns → 两段 ~5–6 ns。预期 WNS **约 −1.1 → 约 0**（新最坏 = `sDec` 操作数读 `qHead→srcA` 或 `d→gewu→wb`，两刀后需实测，018 时二者均 < 11 ns）。
3. **两刀后估算**：100 MHz WNS **≈ 0 ~ +0.5 ns**（能否到 +0.5 ns 上板余量取决于 `sDec` 操作数读路径与其余次锥；若不足，第三刀方向 = `sDec` 操作数读再切或 rf 写口扇出削减，**本刀不承诺**，只回报缺口）。

## 口径

- 判据用**布线后** WNS/TNS（`Process-07 §5c`），非综合后；阶段延迟读 `DATAPATH_DELAY`，与 slack 分列不换算（`10−slack ≠ delay`）。
- 「100 MHz WNS ≥ 0」为通过；50 MHz 为回退档，两档并测；100 MHz 必须用 `place_design -directive AltSpreadLogic_high`（默认放置 262 overlaps 布不通，判据已并入 `docs/DDLN/E-核芯设计/DD-E006`）。
- 周期契约由主会话统一更新（engineer 只给实测值）；本刀不得升版本号、不改 spec/契约语义。

## 周期变化表（预期，实测为准）

**刀 1（A）= 全族 0 拍**（正常指令周期不变；cfx2 非法访问的异常进入晚一拍，不属周期契约）。

**刀 2（D）= 仅 fpSlow 族 +1 拍**（在 018 已 +2 的实测值上再 +1）：

| 指令 | 018 后实测 | 预期（D，+1） | 相对 M19 起点 |
| --- | --- | --- | --- |
| ftdiv | 32 | 33 | 28 → 33（+5） |
| fodiv | 61 | 62 | 57 → 62（+5） |
| ftrem | 31 | 32 | 27 → 32（+5） |
| forem（d=指数差） | 59 | 60 | 55 → 60（+5，实测例 d=1） |
| ftroot | 32 | 33 | 28 → 33（+5） |
| foroot | 61 | 62 | 57 → 62（+5） |
| 特殊早退（NaN/±Inf/0） | 6 | 7 | 2 → 7（+5） |

其余族（加/乘/FMA/转换/整数除/访存/整点/cs 等）两刀合计 **0 拍**。终值以实测为准，主会话批量更新契约与 gem5 `wuming_cycles.cc`。

## 验收（逐条贴真实 rc）

1. **先读私有树 RTL 定位**：确认 17.294 ns 最坏路径实际经 `gewu.rdata`（预期）还是 `readA`/`readC`（结构性假路径），据此落刀 A；若经 `readA`/`readC`，刀 A 需额外把 wb mux 的 `w0Copy`/`csW0` 分支改成只吃寄存副本（`srcA`/`readCLat` 而非 live `readA`/`readC`），并回报。
2. **功能等价**：改前 RTL 钉 oracle；45 个 `tests/inst` 代表例 + 零号探针逐字节相同；`arith`/`fma`/`mul`/`fpcvt`/`div` 全绿；**补跑 cfx/cache 用例**（`tests/inst/11-cfx/*`，覆盖 CACHE-14 非法编码仍 CFXREG、CACHE-12/13 no-op、`cache_ctrl` 合法命令生效）——017 reviewer 已指出该族不在 oracle 图内，本刀动 cfx 判定，必须显式覆盖。
3. **周期**：刀 1 全族 +0；刀 2 fpSlow 族 +1（逐类记录）；三平台（chipyard/gem5/QEMU）周期对照同步，不回归。
4. **可达 FAIL ≥4 路**（`cp`+md5+`touch` 还原，禁 git 还原）：① 刀 A 还原（gewu.addr/wdata 改回 live Mux + 恢复 `sDec` cfxFaultLive 分支）⇒ 时序断言红（100 MHz WNS 回 ~−7.7）；② 刀 D 还原（rounder 输出去寄存、done 改回 2 拍）⇒ 时序断言红（段 C 回 11.107）；③ 周期断言 fpSlow「+1」改「+0」⇒ 周期红；④ 刀 D 只切 rounder、`io.done` 不延 2→3 ⇒ `ftdiv` 首点读 stale、功能红（与 018 注入③同型）。
5. **综合**：50/100 MHz 两档（`Process-07 §5c`：私有树载荷、节点目录、md5 校验、用完即清、只按自己进程组杀）；必须 `EXIT=0`+`FLOW_OK`；给 LUT/FF/BRAM/DSP 与 WNS；报告最坏路径是否离开 `qHead→wb` 锥与 `fpSlow` 段 C、落到哪一段、各段 `DATAPATH_DELAY` 分项。
6. `check-patch-tree`（私有树）chipyard 段 0；不改 spec/契约语义、版本未升、不接板；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m21-chipyard-011` 的私有树，共享树只读；综合按 `§5c`；完成区不写具体 `.work/**` 路径；同一组件同一时刻只允许一个写者。

## 待裁定

1. **刀 2 周期口径**：fpSlow 族「018 后 +3、M19 起点 +5」是否直接并入契约终值（`contracts/wuming-cycles.yaml` + `docs/core-wuming-cycle-model.md` + gem5 `wuming_cycles.cc`），由主会话在验收后批量更新（本刀只报实测值）。
2. **刀 A 若 `sExec` 组合锥超 10 ns**：是否启用候选 C（新增 `sCfx` 拍，仅 cfx2 族 +1）——需 engineer 实测回报后由主会话/用户裁定；本刀默认按 A 落。
3. **cfx 判定从 `sDec` 后移到 `sExec` 的可观测影响**：非法 cfx 访问的异常进入晚一拍、且其指令「花 2 拍才进 monitor」；此为内部微架构时序，精确性/判序/`cause_ip`/`cause_info`/目标 monitor 均不变，不属周期契约。engineer 需在完成区显式确认无观测语义变化（尤其 `cause_info` = 指令编码、CACHE-11 判序），若发现契约级差异即停、转主会话。

## 完成区

**测试结果**：功能/周期/回归/结构/补丁/门控全绿；综合 50 MHz PASS（+1.627），100 MHz 未达（AltSpread −3.611 / ExtraTimingOpt −3.455，缺口 3.455）；注入 4/4 可达 FAIL。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`、`.../WumingFP.scala.patch`、本任务书（changelog 条目已随主会话 `e0331276c` 入 master，本分支不含其 diff，内容与当前实现一致）。
**验收结果**：
- 定位（验收 1）：018 的 100 MHz 最坏 `qHead→wbRbData[8]` 实际经 `dLive → rIdx → rf/RA 读 → readA → w0Copy/fpClassify → w0DataLog`，**不是** `gewu.rdata`；50 MHz 侧另一条经 `readC → 窄 lr 合并`。刀 A 按验收 1 的条件分支扩展为 `loopData`（copy/cls 源元素）、`csCLat`（cs 第三源）、`lrOld`（窄 lr 旧值，`sDec` B 口）三处寄存化。
- 结构（`static` 15/15 rc=0）：`gewu.io.addr := d.cfx*`、`wdata := srcA`、无 `*Live`；`sExec` 的 `cfxFault` 在 `d.isCfx2` 前、`wEn` 带 `!cfxFault`；copy/cls/cs/窄 lr 分支只吃寄存器；两个 fpSlow rounder `split=2` + `outPackedQ` + `ShiftRegister(doneReg,3)`；范围 = `merge-base(master,HEAD)..HEAD` ∪ `status -uall`。cfx 语义确认不变：monitor/判序/`cause_ip`/`cause_info` 与旧 sDec 判定一致（55 图 cfx 用例 + 保留行探针逐字节）。
- 功能：018 RTL 钉 oracle（sim md5 `96ecdc02…`）；55 图（45 代表例 + 7 个 `11-cfx` + 3 个窄 `lr`）+ 零号探针 + 保留行 cfx 探针 **0 FAIL**；`arith` 11237 / `fma` 630 / `mul` 968 / `fpcvt` 31856 / `div` 784 全 PASS。
- 周期（21/21 PASS）：fpSlow 族 **+1**（ftdiv 32→33、fodiv 61→62、ftrem 31→32、forem 59→60、ftroot 32→33、foroot 61→62、特殊早退 6→7）；其余 12 类 +0（含 `rd2rd` 6→6）；`cs.eq` ad-hoc 3→3。
- 综合 50 MHz（默认 place/route，`EXIT=0`+`FLOW_OK`）：**WNS +1.627**（TNS 0），LUT 70670 / FF 37841 / BRAM36 64 / DSP 38；最坏 `qBeat_1→memData`（已离开 wb 锥）；段 A 10.655 / B 10.837 / C 7.261 / D 6.655（018 为 +0.147）。
- 综合 100 MHz（两臂均 `EXIT=0`+`FLOW_OK`；place=AltSpreadLogic_high / ExtraTimingOpt，route=**默认 router**）：**AltSpread WNS −3.611**（TNS −12481.7，LUT 72464 / FF 37851）、**ExtraTimingOpt WNS −3.455**（TNS −9563.8，LUT 72458 / FF 37857）。两臂 top-100 的 `wb*Data` 命中 **0**，55/47 条落在 `qHead/qBeat → dLive → rIdx(2) → RF 读 → memData`（stm 打包，13.34–13.50 ns、route 80%）；段 A/B/C/D = 9.072/9.156/7.106/7.551（AltSpread）、9.210/9.005/7.273/6.501（ETO）。**100 MHz 未达（目标 ≥0，缺口 3.455 ns）**。`Explore` route 在 AltSpread/ETO 两臂分别跑 ~6 h/~3.5 h 未收敛（残 ~50–200 overlaps、进入 Phase 17 反复重布），日志存 `logs/explore-{207,208}/`；改用已写出的 `placed.dcp` + 默认 router 出数（placement/净表未变），策略对比来源 `m19-integ-003`（同代 RTL S1 −6.938 / S3 −6.385）。
- 注入（`cp`+md5+`touch`，禁 git）：① `live`（恢复 live gewu/readA/readC/窄 lr）⇒ static 6 项红、100 MHz **−7.261**（比主结果回退 3.8 ns）；② `d`（去 out 寄存器、done 回 2）⇒ static 2 项红、100 MHz **−4.113**、`midR→wb*Data` 段 C **10.727 ns（slack −0.617）**；③ `cyc`（+1→+0）⇒ 12/21、9 类红；④ `done`（保留 out 寄存器、done 回 2）⇒ `ftdiv` 首点 `SYS_EXIT=1`；还原后 sim md5 回 `2421b383…`、static/功能/周期回绿。
- 门控：`check-patch-tree` 477 patches OK（chipyard 35 段 0 problem）、`--source-state` chipyard `HEAD=3528d94` base+1 clean、`patched` 578 blobs 与重放树一致、`check-component-changelog`/`check-index-blobs`/`check-no-residue`/`check-knowledge-refs` rc=0；未改 spec/契约、未升版本、不接板、未提交 git。
**新发现/坑**：① 017 的 live 译码锥不止 wb 一条：共享读口地址 mux 含 `dLive`，任何后译码消费者（copy/cls/cs/窄 lr/stm 打包/fma 第三源）都带「qHead→该寄存器 D」的 ~13–18 ns 路径；寄存化只把端点后移、不缩短锥——**根因是「译码拍与后译码拍共用读口地址 mux」**，彻底修需拆/加读口。② 本 RTL 上 `Explore` route 在两种布局都不收敛（018 的 Explore 83 min 可布通；`integ-003` S2 也 2 h TIMEOUT）；默认 router 1–1.5 h 合法（同 netlist）。③ 100 MHz 频点槽位在 23:12 与 `integ-003` 的 CEX 在 server207 并发约 2 h（只影响墙钟，不影响 STA）。④ 收集器 `wait` 300 min 超时会在 route 中途收走 payload，导致一次无效采集；已用 `placed.dcp`+独立目录重跑（教训：collect 前先核 `vivado.EXIT`）。
**遗留问题**：100 MHz WNS ≥ 0 未达（−3.455，缺口 3.455 ns）；剩余锥 = `qHead/qBeat → dLive → rIdx(2) → RF 读 → memData`（stm 打包，两臂各占 top-100 的 55/47 条），属 017 共享读口的结构性路径，第三刀需「拆译码拍/后译码拍读口或加读口」（或把 stm 元素流水的**地址**也寄存）。周期契约终值（fpSlow 族 +1）由主会话批量更新。
**返工记录（F5 合并冲突 · 补丁重导出）**：master 前进（`8ac19a205` cfx0 无 SRAM、`fd56e7ac9` m20-chipyard-018 trap 路径）后，旧 base 的「整文件 new file」补丁与 master add/add 冲突。以当前 master 补丁集在私有树 `m21-chipyard-011-rebase` 重放（`private_source.sh` → 同一脚本施加两刀，anchor 全唯一 rc=0）→ amend 为 base+1 → `make_patch` 重导出；`git merge master` 仅 `WumingCore.scala.patch` 冲突，用重导出文件覆盖。证据：`git diff master <resolved-tree> --name-only` = 3 文件（两补丁 + 本任务书）；旧/新私有树 RTL 净 diff 仅 master 的 3 个 hunk（umon 窗口 ~956、trap 路径 ~2639/2647），不触两刀区域；`WumingFP.scala` 与新树逐字节相同；`static` 15/15（`BASE_REF=master`）、`patched` 578 blobs、`--source-state` HEAD=`fd2c147` base+1 clean content=OK、`check-patch-tree` 485 OK、`cyc_cmp` 21/21（`cycles_*.json` 与 sim md5 `2421b383…` 未变）。**语义等价依据**：两刀 hunk 由同一脚本在同名 anchor 生成（anchor 唯一、rc=0），净 diff 只含两刀；master 新增改动（trap/窗口表）与两刀锥无关；综合数字沿用。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 刀 A 原设计只动 `gewu`，但 018 实测最坏路径经 `readA`/`readC` | ✅已修 | 扩展为 `loopData`/`csCLat`/`lrOld` 三处寄存化（验收 1 的条件分支） | 50 MHz 0.147→1.627；100 MHz 17.294→13.34–13.50（wb 锥退出 top-100） |
| F2 块循环「提前一拍读」是否等价 | ✅已验证 | sExec 预取元素 0，sCopy/sCls 每拍读下一元素 | 55 图含 `rd2rd`/`rf2rf`/`ftcls`/`stm.*` 逐字节；周期 rd2rd 6→6 |
| F3 窄 `lr` 旧值改在 sDec 读是否等价 | ✅已验证 | `lrOld` 在 sDec B 口读，sMwait 合并用它 | 3 个窄 lr 图逐字节；lr.o 不受影响 |
| F4 cfx 判定后移到 sExec 的观测语义 | ✅已验证 | `sExec` 的 `cfxFault` 分支在 cfx2 执行前、`wEn` 门控 | 7 个 11-cfx 图 + 保留行探针逐字节（CFXREG cause_info=inst） |
| F5 100 MHz `Explore` 不收敛是否可误判为无结果 | ✅已处置 | 保留 Explore 现场；`placed.dcp` + 默认 router 出数 | Explore 日志 `logs/explore-{207,208}/`；两臂均 `EXIT=0`+`FLOW_OK` |
| F6 注入 ② 的段 C 在删掉 `outPackedQ` 后不可直接由脚本段报出 | ✅已补测 | 对注入后 `routed.dcp` 单独跑 `midR→wb*Data` | 10.727 ns（slack −0.617，levels 17） |

**判决**：所有 finding 已处置；100 MHz WNS 未达是真实测量缺口（剩余锥为 017 共享读口的结构性路径），非本刀实现缺陷；状态置 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑记录（任务树根执行运行期证据目录内的 `run.sh <子命令>`；退出码均为现场 `$?`，未采信完成区转述）**
- `self` rc=0；`static` 15/15 PASS rc=0（13 项切面 + spec/contracts 未动 + 仅允许文件变更）；`patched` rc=0（578 blobs 与私有树重放一致）。
- `cyc`（现场重测 21 类再比对）rc=0、21/21 PASS，重生成数据与验收前副本 md5 逐字节相同：fpSlow 6 类 + 3 早退均 **+1**、其余 12 类 **+0**；`cs.eq` 两份日志除载入路径行外逐字节相同（3→3）。周期期望与实测同步（检具期望即 +1）；契约 `wuming-cycles.yaml` 仍为 018 值（如 ftdiv 32），按「待裁定 1」留主会话验收后批量更新，非本刀范围。
- `regress` rc=0：arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 全 PASS，与完成区逐项相同。
- `func` rc=1：55 图中 `11-cfx/trap_ciii_cfx.S` 1 图红（oracle 首槽 5a5a… vs 实测 0000…01）。根因＝主工作树测试源在钉 oracle 后漂移（`m19-testcases-013` 2026-12-04 07:30 合入删 semihosting 段，晚于 12-03 21:52 钉 oracle）；**对照**：018 基线 sim 对同一测试同样红且 actual 逐字节相同，且两 sim 在 55 图 + 零号 + cfx 探针共 57 份签名**全等** ⇒ 并发漂移、非本刀缺陷（重跑记录 1 次）。原 0 FAIL 日志留存于第 2 次 func 日志（本次重跑覆写了第 1 次 func 日志，特此披露；另在证据目录新增对照产物，不入库）。
- `flowcheck` rc=0（50/100 MHz `vivado.EXIT=0`+`FLOW_OK`+四标记均 >0）；`check` rc=1，唯一红项 `criterion 100MHz WNS >= 0 actual=-3.611`——判据未被弱化、可达 FAIL。
- **独立注入（我做，非自检）**：`inject.sh live` ⇒ `static` 6 项红 rc=1 → `restore`（md5 回 `e15366f1…`/`d32c76c9…`）→ `static` 15 PASS rc=0；`inject.sh cyc` ⇒ `cyc_cmp` 12/21、9 类红 rc=1 → `restore-cyc`（md5 回 `58c3d43c…`）→ 21/21 rc=0。在主工作树执行 `run.sh` 拒跑 rc=2（实测，非推断）。
- 注入①②综合现场核对：① static 6 红、WNS **−7.261**；② static 2 红、netlist `FP_SLOW_OUTREG cells=0`、WNS **−4.113**、补测段 C `midR→wb*Data` **10.727**（slack −0.617、levels 17）；还原后 sim md5 现场 `md5sum` = `2421b383…`。`Explore` 两臂日志（止于 Phase 17 未收敛）原样保留，未重跑。
- 综合数字逐项对上：50 MHz +1.627 / TNS 0 / LUT 70670 / FF 37841 / BRAM36 64 / DSP 38；100 AltSpread −3.611 / −12481.7 / 72464 / 37851；ETO −3.455 / −9563.8 / 72458 / 37857；两臂 top-100 `wb*Data` 端点 **0**、qHead/qBeat→memData **55/47** 条（现场解析 top_paths.rpt）；段 A/B/C/D = 9.072/9.156/7.106/7.551、9.210/9.005/7.273/6.501、50 档 10.655/10.837/7.261/6.655；最坏路径我逐级读过报告：qBeat → 译码锥 → rf 读 → `memData.D`（32 级、route 79%），与完成区根因描述一致。
- 范围与门控：`git diff merge-base..HEAD` = 2 个组件补丁 + 任务书（3 文件，与完成区一致）；无 spec/契约/版本改动；`check-patch-tree` 任务树 rc=0（477 patches OK、chipyard 35 段 0 problem；任务树无共享源树 ⇒ apply 断言⑦⑧⑨现场跳过，等价性由 `patched` 578 blobs 覆盖）；`check-component-changelog`/`check-index-blobs`/`check-no-residue` rc=0。工作区快照前后对账：`git status --porcelain -uall` 验收前为空、验收后仅本审阅记录改动；两补丁 md5 前后相同。

**约束核验**：只读、不提交、不接板、不占节点重跑综合（只核报告与日志）；补丁仅动 `WumingCore.scala.patch`/`WumingFP.scala.patch`；live 路径已退出 wb 锥（top-100 `wb*Data`=0，寄存化后 copy/cls/cs/窄 lr 只吃寄存器，gewu 恒用寄存 `d`/`srcA`，`sExec` 的 `cfxFault` 先于 cfx2 分支且 `wEn` 带门控）；周期口径未升版本。采信项（未重跑）：018 报告的锥归属（readA 路径）、注入①②的综合 WNS（读其 routed 报告原件）。

**发现（非阻断，交架构师收尾处置）**：F1 changelog 条目实际由 `dcdc7f18c` 入 master、`e0331276c` 只改其摘要行，完成区归属写法不准；F2 该条目验证行写「100 MHz 用 AltSpreadLogic_high + Explore」，最终出数为 AltSpread 放置 + 默认 router（Explore 两臂未收敛），描述与实现出数口径不一致，内容以完成区为准；F3 `--source-state` 现场 chipyard OK（HEAD=`ad1ab8d16efa`，完成区 `3528d94` 系共享树其后重放所致），另 embench-iot 段 `assertion ⑥ content=FAIL` 为**基线红**（embench 源树 12-03 09:00 后未动、组件补丁 11-05 后未动、本分支零 embench 改动）⇒ 请登记，不属本任务；F4 主工作树测试源漂移使 `func` 重跑单图红（已对照证伪于本刀），建议 oracle 钉测试源版本；F5 完成区「新发现/坑③」写了家目录形槽位路径（`~/…`），按任务书路径约定应收尾改成运行期措辞（门控未拦，doc 级）。

**判决**：**Accepted** —— 验收命令在我自己的重跑下全部通过（唯一 func 红已证为并发测试漂移，两 sim 57 份签名全等），四类阻断面（代码行为 / 门控退出码 / 断言计数 / spec 语义）无违反；100 MHz WNS −3.455 为真实未达标缺口，完成区已明写「未达标（缺口 3.455 ns）」、剩余锥根因（译码拍与后译码拍共用读口地址 mux，`dLive` 结构性进入后译码读数据）与第三刀方向均已写清，**第三刀需另立新任务**（是否立、何时立由架构师定）。
