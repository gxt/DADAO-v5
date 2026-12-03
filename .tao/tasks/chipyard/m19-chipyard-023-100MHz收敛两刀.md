# m19-chipyard-023: 100 MHz 收敛两刀（关断 live 译码/写回锥 + fpSlow 段 C 切段）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-018`（fpSlow rounder split=2，已合入）、`m19-chipyard-020`（写回 mux 重组，负结论·未合并，作反例参考）
**可并行分片**：否（本刀自含两处顺序改动，均属 chipyard 组件同一写者；且与任何其它 chipyard 任务互斥）
**预估**：16–24 h
**档位**：大改
**状态**：待开始

## 背景（018 落地后的 routed 实测，见 `m19-chipyard-018` 完成区）

- 100 MHz WNS **−7.702**（TNS −74,096），最坏路径 `qHead_reg[1] → wbRbData_reg[8]/D` = **17.294 ns、46 级、route 主导**（起点 `qHead_reg[1]`/`qBeat_6_reg[2]`，终点全为 `wb*Data_reg`）。
- 次锥：fpSlow 段 C `midR → fNFromRecFN → fpSlow mux → wb mux` = **11.107 ns**（超 1.78 ns；018 三段 `DATAPATH_DELAY` A 9.770 / B 9.430 / C 11.107）。
- 50 MHz **+0.147**（TNS 0）已收敛；本刀只对 100 MHz 生效，50 MHz 作回退档并测。
- 反例（**不要重复**）：`m19-chipyard-020` 把写回 mux 压平（独热 + 按 bank 树）→ 50 MHz −0.058、100 MHz −0.372、LUT +374，无收益（已入 DDLN E006 §6）：**瓶颈在扇出/布局，不在选择级深度**。本刀不重写写回选择逻辑。

## 问题根源（已读 018 后 `WumingCore.scala` 源码定位）

`WumingCore` 是单发射状态机核。`m19-chipyard-017` 新增 `sDec`（取指+译码+操作数读一级，`sExec` 拆两拍）时，为保 `sDec` 的 **cfx 权限/合法性判定** 与 **CACHE-14 编码检查** 落在「有操作数的那一拍」，保留了从 fetch 队列头一路到写回 mux 的 **live 译码路径**：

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
- **E（不加拍，不推荐）与写回 mux 并刀**：`m19-chipyard-020` 已证写回 mux 压平无收益（DDLN E006 §6）；段 C 的 route 占比高、源端是 `midR` 的高扇出网，不加拍难有效。记录为负例，不做。

## 推荐组合：**先 A 后 D**

1. **刀 1 = A（不加拍）**：关断 live 译码/写回锥（17.294 ns 消除）。预期 100 MHz WNS **−7.702 → 约 −1.1**（新最坏 = fpSlow 段 C 11.107 ns）。
2. **刀 2 = D（加拍，仅 fpSlow 族 +1）**：段 C 11.107 ns → 两段 ~5–6 ns。预期 WNS **约 −1.1 → 约 0**（新最坏 = `sDec` 操作数读 `qHead→srcA` 或 `d→gewu→wb`，两刀后需实测，018 时二者均 < 11 ns）。
3. **两刀后估算**：100 MHz WNS **≈ 0 ~ +0.5 ns**（能否到 +0.5 ns 上板余量取决于 `sDec` 操作数读路径与其余次锥；若不足，第三刀方向 = `sDec` 操作数读再切或 rf 写口扇出削减，**本刀不承诺**，只回报缺口）。

## 口径

- 判据用**布线后** WNS/TNS（`Process-07 §5c`），非综合后；阶段延迟读 `DATAPATH_DELAY`，与 slack 分列不换算（`10−slack ≠ delay`）。
- 「100 MHz WNS ≥ 0」为通过；50 MHz 为回退档，两档并测；100 MHz 必须用 `place_design -directive AltSpreadLogic_high`（默认放置 262 overlaps 布不通，`timing-m19.md` 已固化）。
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

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-023` 的私有树，共享树只读；综合按 `§5c`；完成区不写具体 `.work/**` 路径；同一组件同一时刻只允许一个写者。

## 待裁定

1. **刀 2 周期口径**：fpSlow 族「018 后 +3、M19 起点 +5」是否直接并入契约终值（`contracts/wuming-cycles.yaml` + `docs/core-wuming-cycle-model.md` + gem5 `wuming_cycles.cc`），由主会话在验收后批量更新（本刀只报实测值）。
2. **刀 A 若 `sExec` 组合锥超 10 ns**：是否启用候选 C（新增 `sCfx` 拍，仅 cfx2 族 +1）——需 engineer 实测回报后由主会话/用户裁定；本刀默认按 A 落。
3. **cfx 判定从 `sDec` 后移到 `sExec` 的可观测影响**：非法 cfx 访问的异常进入晚一拍、且其指令「花 2 拍才进 monitor」；此为内部微架构时序，精确性/判序/`cause_ip`/`cause_info`/目标 monitor 均不变，不属周期契约。engineer 需在完成区显式确认无观测语义变化（尤其 `cause_info` = 指令编码、CACHE-11 判序），若发现契约级差异即停、转主会话。
