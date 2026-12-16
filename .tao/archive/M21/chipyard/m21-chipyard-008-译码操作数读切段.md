# m21-chipyard-008: 译码/操作数读切段（sExec 拆两拍，消取指→异常控制锥）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-007`（写回级寄存）
**可并行分片**：否（与 015/016 同改 `WumingCore` 状态机，串行）
**预估**：16–24 h
**档位**：大改
**状态**：已验证

## 背景（016 落地后的 routed 实测）

`m21-chipyard-007` 写回级寄存落地后，rf 写回锥已离开 top-100。100 MHz routed 最坏路径（布线报告路径 1）：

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

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m21-chipyard-008` 的私有树，共享树只读；综合按 `§5c`；完成区不写具体 `.work/**` 路径。

## 待裁定

1. ~~周期口径~~ **已定（用户 2026-12-02）：全族统一 +1 拍**（本表「预期 B」列），按「叠加后终值」落契约与 gem5 同步；第三列（仅单周期族 +1）作废，仅保留为历史比选。
2. **切点位置**：寄存「译码 `d` + 操作数读结果」还是只寄存「操作数读结果」——影响第一段长度（~13 ns vs ~18 ns）与下一刀方向；engineer 实测后回报，本刀先按「译码+操作数读」切。
3. **netlist 层级命名**：报告里 `qHead/slowWp/memBase/wbRaIdx` 被标为 `gewu/`、`fma/fmaFo/`、`ras/`、`imul/` 前缀，是 Vivado 展平/重建层级的产物（这些寄存器实际在 `WumingCore`）；逐信号精确敏感化需 engineer 在私有树 netlist 复核，不改变本刀结构结论。

## 完成区

**测试结果**：通过 8/8 组（self/static/func/cyc/regress/patched/inject_direct/inject_cyc）；综合判据 9/11（两条 WNS 判据为真实实测红，缺口见遗留）
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`、`components/chipyard/changelog.md`、本任务书
**验收结果**：
- 切段（`static` rc=0，9/9 PASS）：`sDec`=states(27)（状态数 27→28）；`inst`/`d`/`srcA`/`srcB` 寄存器 + `readCLat`；`sDec` 末整体锁存并进 `sExec`；ILLI/UNDI/cfx 地址权限在 `sDec`（live 译码），`sExec` 无 decode 类异常入口；执行使用寄存视图；读口只在 `sDec`/`sCs`/`sFmaSrc`/块循环/访存元素；全仓只有一处 `state := sExec`（`sDec` 出口）。
- 功能等价（基线 = 015+016 master 私有树，sim md5 `e9da2dd8…`；新 sim `4d11c1d3…`）：45 个 `tests/inst` 代表例 + 零号探针 **46/46 逐字节相同**（`func` rc=0）；`arith` 11237 / `fma` 630 / `mul` 968 / `fpcvt` 31856 / `div` 784 全 PASS（`regress` rc=0）。
- 周期（21 类，`cyc` rc=0）：全族 +1，与任务书「预期 B」列逐项一致——fence 1→2、swym0 1→2、add.si 2→3、add/sub.uo.dual 3→4、mul.uw 7→8、mul.uo.dual 8→9、clmul.dual 4→5、cs 3→4、ftadd 8→9、ftfma 12→13、ftdiv 29→30、it2ft 6→7、ld.o 7→8、ldm.o 19→20、rd2rd 5→6、lr.o 7→8、sc.o 2→3、st.o 7→8、stm.o 19→20。
- 综合（§5c 私有树载荷 `9bcb5f783998`、节点 207=50/208=100、`md5sum -c` 通过、`EXIT=0`+`FLOW_OK`、用完即清）：50 MHz WNS **−0.636**（TNS −34.115）、100 MHz **−10.590**（TNS −92060.578）；LUT 70 572/71 908、FF 36 385/36 459、BRAM36 64、DSP 38。两档 top-100 的起点无 `qHead`、终点无 `causeInfo`（各 0 次，锥已离开）；最坏 `fpSlow/divFo/sigZ_reg[48] → core/wbRa0Data_reg[36]/D`，20.42 ns = logic 6.23（30.5%）+ route 14.19（69.5%）、64 级（50 MHz 侧 `fpSlow/remFo/rmagZ_reg[6]` 同锥 20.47 ns）。
- 注入 ①`direct`（执行直连 live 译码/操作数）：`static` 2 FAIL；100 MHz WNS **−12.878**（top-100 起点 `qBeat_2_reg[0]`、58 条路径终点 `gewu/escapeIntrMask_*`（reviewer 现场复核订正），取指锥回来）；`cp`+md5+`touch` 还原重建后 sim md5 回 `4d11c1d3…`、`static` 回绿。②`cyc`（期望 +1→+0）：21/21 FAIL，还原回绿。
- 门控：`check-patch-tree` 472 patches OK（chipyard 35 段 0 problem）、`--source-state` chipyard/testchipip base+1 clean、`patched` 633 blobs 与重放树一致、`check-index-blobs`/`check-component-changelog`/`check-no-residue`/`check-knowledge-refs` rc=0；未改 spec/契约、版本未升、不接板、未提交 git。
- 合并处置：015=配置、016=写回级、017=译码级；017 基于含 015+016 的 master 之上，文件面与 016 同（`WumingCore`）但不动 `wb*`/`sWb`，合并取并集、冲突以本刀为准。
**新发现/坑**：① 016 之后的真正剩余锥是**写回级 producer mux**（`fpSlow → wb*Data`，~20.4 ns、route 69%），不是取指锥；下一切点应是「单元结果就近寄存 / 按 bank 拆 wb mux」。② `gewu.io.wdata` 必须给 `sDec` 喂 live 操作数：`writeOk` 的 `CACHE-14` 编码检查读 `wdata`，否则 `cfx_cache_ctrl` 的 CFXREG 判定会用上一条指令的操作数。③ `d` 是 Bundle，`RegInit(0.U.asTypeOf(chiselTypeOf(dLive)))` 整体寄存即可（firtool 名为 `d_*`/`srcA`/`readCLat`）。④ `make verilog` 在生成物已存在时会 "Nothing to be done" 静默不重建（会造成「基线=新树」同 md5 假象）；重建必须先 `rm -rf generated-src/<harness>` + `rm .classpath_cache/chipyard.jar`。
- 待裁定回报（切点 / netlist 命名）：切点取「译码 `d` + 操作数读」；两档 top-100 已无译码/取指锥，剩余瓶颈是 016 写回 producer（20.4 ns），故本次实测无法区分「只寄存操作数读」是否足够——本刀默认实现（前者）已不构成瓶颈。剩余路径名为 `core/fpSlow/divFo/sigZ_reg[48] → core/wbRa0Data_reg[36]`，注入版为 `core/qBeat_2_reg[0] → core/gewu/escapeIntrMask_0_reg[*]`；`gewu/`、`fpSlow/` 是展平网表的实例名（寄存器都在 `WumingCore` 内），不是 Vivado 重建层级。
**遗留问题**：100 MHz WNS ≥ 0 未达成（−10.590，缺口 10.59 ns；50 MHz −0.636，缺口 0.64 ns），剩余锥 = 016 写回级 producer mux（`fpSlow/divFo/sigZ_reg[48] → wbRa0Data_reg[36]`，20.42 ns、64 级、route 69.5%），需另立任务（单元结果寄存 / 按 bank 拆分写回 mux）；周期契约终值（叠加后写回族 +2、不写回族 +1）由主会话批量更新。

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查 `WumingCore.scala` 改动（`sDec` 状态、三类寄存器、异常两段、读口预算、semihosting、cfx 写数据）并核对实测。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `gewu.io.wdata` 仍用寄存操作数 ⇒ `CACHE-14` 的 `writeOk` 在 `sDec` 用错操作数 | ✅已修 | `gewu.io.wdata := Mux(state === sDec, srcALive, srcA)` | 结构断言；`patched` 633 blobs；综合重跑 |
| F2 `cs`/FMA 第三源若在 `sDec` 一起读 ⇒ rd/rf 两读口预算越界 | ✅按预算保留 | 第三源仍在 `sCs`/`sFmaSrc` 读（`rEn`/`rIdx` 未改这两项） | `cs` 3→4、`ftfma` 12→13；功能 46/46 |
| F3 `sFpCvt`/`sDiv`/`sFpSlow` 原逐拍重读 live 操作数，改寄存后是否等价 | ✅已验证 | 指令在飞期间无写口活动，单元改用寄存值 | `ftdiv`/`it2ft`/`fpcvt` 31856 全 PASS |
| F4 semihosting 的 A/C 源在 `sExec` 已无读口（`rEn` 只在 `sDec`）⇒ 服务号/参数变 0 | ✅已修 | `semiOp := srcA(7,0)`、`semiArg := readCLat`（`sDec` 只对 semi 读 C） | 45 images 全含 semihosting SYS_EXIT/SIGUPD，46/46 |
| F5 解码类异常提前到 `sDec` 后，队列/`ip` 状态是否与旧 `sExec` 判定一致 | ✅已验证 | `enterHmon` 用 live `ip`/`instLive`，未提前 pop | 46/46；两路注入均可达 FAIL |
| F6 切点是否真把 `qHead→causeInfo` 移出 top-100，而非只换位置 | ✅已验证 | — | 两档 top-100 `qHead`/`causeInfo` 命中 0；注入 direct 后回到 `qBeat→gewu` |
| F7 综合前误用被编辑污染的「基线」build（两树同 md5） | ✅已修正 | 另建 `-base` 私有树从 master 重建（sim md5 `e9da2dd8…`），oracle 以它钉 | `func` 46/46 对真基线 |

**判决**：所有 finding 已处置；100 MHz WNS 未达是真实测量缺口（非实现缺陷），任务状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录**（在任务 worktree 内执行仓库根运行期证据目录内的 `run.sh`；rc 取被检命令自身）
- `self` rc=0（两个 self-test PASS）；`static` rc=0（9/9 PASS）；`func` rc=0 → `check: 0 FAIL (45 images + zero probe)`；`cyc` rc=0 → `cycle classes: 21/21 PASS`；`regress` rc=0（arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784，5 个 self-test 全 PASS）；`patched` rc=0（`633 blobs identical`）。
- `flowcheck` rc=0：`FLOW 50 MHz: vivado.EXIT=0 FLOW_OK=yes WB_STAGE=136 DEC_STAGE=4760 PASS`（100 MHz 同）。`check` rc=1：9 条 CHECK 中仅 `criterion 100MHz WNS >= 0 actual=-10.59 rc=1`、`criterion 50MHz WNS > 0 actual=-0.636 rc=1`，其余 7 条 rc=0 ⇒ 非零 rc 全部来自 WNS 判据。
- 周期现场对账：`ldm.o base=19 new=20 delta=+1`、`fence base=1 new=2 delta=+1`；重跑后周期 JSON 与工程师版 md5 逐字节相同、基线 JSON 未变（基线二进制 `e9da2dd8…` ≠ 新二进制 `4d11c1d3…`，非同源自比）。
- **综合（原始 rpt 现场取数，未重跑 Vivado）**：50 → WNS −0.636 / TNS −34.115 / LUT 70572 / FF 36385 / BRAM36 64 / DSP 38；100 → −10.590 / −92060.578 / 71908 / 36459 / 64 / 38；两档 `vivado.EXIT=0`+`FLOW_OK`；两档 top-100 各 100 条，起点含 `qHead`、终点含 `causeInfo` 均 0 次；100 最坏 `fpSlow/divFo/sigZ_reg[48] → core/wbRa0Data_reg[36]/D` = 20.421 ns（logic 6.231 / 30.5% + route 14.190 / 69.5%、64 级）；50 最坏 `fpSlow/remFo/rmagZ_reg[6] → wbRa0Data_reg[0]` 20.468 ns。
- **RTL 逐条（源码核）**：`Enum(28)`+`sDec = states(27)`（27→28）；`inst/d/srcA/srcB/readCLat` 五寄存、`sDec` 末整体锁存后 `state := sExec`（全仓唯一一处）；入 EXEC 三处（`continueAt`、`sFwait` 命中、`sFwait` 取数回填）全部改道 `sDec`；异常两段——`ILLI`/`UNDI` 与 `CFXREG`/`CFXPERM` 在 `sDec` 用 `*Live` 判，`sExec` 只剩 RAS/MALIGN/CFXESC/TLB 访存类；`gewu.io.addr`/`wdata` 按 `state===sDec` 选 live（`writeOk` 的 CACHE-14 检查落在有操作数的拍）；`fma.io.c := readC` 且 `rEn[2]` 仍限 `sCs`/`sFmaSrc`（cs/FMA 第三源未动）；读口 `rEn` 仅 `sDec`/`sCs`/`sFmaSrc`/`inCopy`/`inCls`/`r2ElemReq`，逐消费者核对块传送、ldm/stm 打包、窄 `lr` 合并、`sc` 存数均在使能拍；`sSwym`/`sDual`/`sCopy`/`sCls`/`sWb` 不读活操作数，异常返回经 `enterHmon→continueAt→sDec`；基线树源码 md5 = master 补丁后镜像、任务树源码 md5 = 本分支补丁后镜像（双向核对）。
- **独立注入（脚本未内置）**：把 `continueAt` 的 `state := sDec` 改回 `state := sExec`（入口绕过 `sDec`）⇒ `static` `every instruction passes the decode stage FAIL` rc=1；重建后 sim md5 `3ed774c8…`（≠ `4d11c1d3…`，证明真重建）⇒ `func` rc=1（`zero_regs: no SYS_EXIT line`）。`cp`+md5+`touch` 还原（源码 md5 回 `566e98ea…`）→ 重建 sim md5 回 `4d11c1d3…` → `static` rc=0、`func` 0 FAIL 回绿。
- **门控（真实 rc，均 0）**：`check-patch-tree`（12 patch set / 472 patches OK，chipyard 35 段）、`check-source-state`（chipyard、testchipip base+1 clean）、`check-index-blobs`（362 new-file OK）、`check-component-changelog`（44 项 PASS）、`check-knowledge-refs`、`check-tasks`、`check-no-residue`。
- **约束**：改动仅 3 个文件（补丁/changelog/任务书），无 spec、无契约、无版本号升级、不接板；两节点载荷已清、无 slot 目录、无 `flow.tcl` 进程；快照对账——主工作树 `git status` 前后均 0 行，任务 worktree 前 0 行、后仅本审阅记录 1 处修改，运行期证据文件 md5 前后全等；审查全程只读、未提交 git。
- **诚实性**：完成区写「综合判据 9/11（两条 WNS 判据为真实实测红）」、遗留写「100 MHz WNS ≥ 0 未达成（−10.590，缺口 10.59 ns）」，未把 WNS 写成通过。

**findings（①② 文档级不阻断，③ 记残余风险）**：① 完成区「注入 direct … 4 条路径终点 `gewu/escapeIntrMask_*`」与现场不符——top-100 中 **58** 条终点为 `gewu/escapeIntrMask_*`（起点 100/100 为 `qBeat_2_reg[0]`、100 条终点全在 `gewu`）；② RTL 两处注释仍写 cfx 判定「taken in `sExec`」/「the `cfxFault` path above」，实际已移 `sDec`；③ `tests/inst/11-cfx/*` 与 ILLI/UNDI 用例不在 45 张 oracle 图内，异常两段的语义改动只有源码核对 + `static` 断言覆盖，建议补跑（验收清单未要求）。

**判决：Accepted** —— 验收命令块在我自己的重跑下全部通过、约束无违反；100 MHz WNS 未达为真实测量缺口，是否放行由 architect 终审。
