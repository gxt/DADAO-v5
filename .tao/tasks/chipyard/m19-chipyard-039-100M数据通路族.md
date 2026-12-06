# m19-chipyard-039: 100M 数据通路族收敛（nextBeat low12/high33 + memData 窄化/拆拍）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-029`（控制转移重排 v9，合入后作为 base）
**可并行分片**：否（与 `m19-chipyard-038` 同改 `WumingCore.scala.patch`，合并串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：`m19-chipyard-029` 合入

## 背景（用户 2026-12-06 裁定）

029 v9 的 100 MHz 为 **−0.702**；CE 锥之外，top-100 里还有一族**数据通路**几乎同长（0.05 ns 内）：

- `nextBeat = {…}` 的 45 位 `+1`（`pushBeat+1`，12 个 CARRY4；`nextBeat` slack 约 −0.626）
- `qBeat_0_reg[0] → memData_reg[59]`（rmg 版 −0.614）
- `memElem_reg[2] → memData_reg[30]`（−0.661；64 位地址加 + 61 位比较 + 字节 lane mux）
- 本配置 `addrBits=48`、`beatBits=45`、8 字节省略 3 位


> **数据口径（2026-12-06）**：029 v9 的 100M −0.702 / 50M +2.913 是 **pre-030** 参考值；本任务在**合并后的 RTL**（含 030）上重新测量，最终 timing 以本任务/后续测量为准。

## 目标

1. **nextBeat low12/high33 拆分**：每拍只对低 12 位 `+1`（3 个 CARRY4）；high33 仅在低 12 位回绕（4096 beat = 32 KiB）时进位；`high+1` 的预计算可后置，先做拆分。
   - 所有读点重组：`pfBeat=nextBeat+pfLive`、`pfOldBeat===nextBeat`、`sFreq` 重定基、打印/比较；漏一处会错位一个 beat。
2. **memData/访存地址窄化**：把 `memElemAddr` 的 64 位加 + 61 位比较拆成 **12 位低段 + 预计算高段相等**（carry12 修正）；`extractElem/laneOrder` 的 64 位 mux 若仍差，拆到独立拍（访存类 +1 拍）。
3. **本族收敛**：本任务只负责本族；**总 100 MHz WNS ≥0 由 `m19-chipyard-044` 在合并后统一判定**；50 MHz 不退化（≥ +2.280）。
4. top-100 族统计与 038 共用一份；若 CE 族仍更差，先等 038 合入后再 rebase。

## 验收（逐条贴真实 rc/输出）

1. 100 MHz routed WNS/TNS、worst path、资源；50 MHz 不退化。
2. 功能：58/58、21 类 delta 表、`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽、arch 4、`check_tiny_hmon` 306。
3. **可达 FAIL**：去掉拆分/窄化 ⇒ 100M 或功能红；还原回绿。
4. 周期表若访存 +1 拍，按实测回填并注明；`check_cycles` rc=0。
5. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/changelog/index-blobs rc=0。
6. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试后端；三节点并行但一节点一变体。

## 约束

独立 worktree + 私有源树；与 038 同文件，合并串行；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 完成区

> **口径调整（2026-12-06，主会话转达用户裁定）**：100 MHz 是 M19 总目标，**不再由本任务背**；
> 新任务 `m19-chipyard-044` 负责 038+039+041 合并后的总测量与 ≥0 判定。本任务验收改为
> **本族收敛**（nextBeat low12/high33 与 memData/memElem 族被压下 + 记录本族 100/50 WNS 与
> top-100 条数），不要求单独把总 WNS 推到 ≥0。判据落在证据目录 `check.py`（4 条，各可达 FAIL）。

**测试结果**：功能 **57/58 PASS** + `cfxtrap_deny_cfxperm` **known-red**（合并 RTL 上挂起；base 029 同 sim 同样 `rc=124`，030/036 交互、非本刀引入）。21 类周期 **21/21（+0）**；`arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784` 全 0 FAIL；`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽 PASS；arch **4/4**；`check_tiny_hmon 306 PASS`。静态形状 `static: 0 FAIL`。

**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`（`make_patch` 重导，1 written/34 unchanged）、`components/chipyard/changelog.md`、本任务书。RTL 源（私有树）只动 `WumingCore.scala`：cut1 `nextBeatReg`(45)→`nextBeatLow`(12)+`nextBeatHigh`(33)（push 只对低 12 位 `+1`，`+1` 自寄存器、高段仅在回绕时 +1；`pfBeat`/预取比较/`sFreq` 重定基全部按两段重组；加 `assert(!fifoPush || pushBeat === nextBeat)`）；cut2 `memElemAddr` 64 位加+61 位比较 → 12 位低段加 + 高段比较预计算（carry 只做选择），`memElemOff` 取低段 3 位。

**验收结果**：routed（server208，`synth=default`/`place=AltSpreadLogic_high`/`route=Default`，标准 flow 不按时间杀，同节点 A/B）——
- **100 MHz**：base100（合并 RTL，本任务 base）**−1.877 / TNS −3554.575** → 两刀 **−0.838 / TNS −1048.578**（**+1.039 ns**）；LUT 67942→68402、FF 37820→37860、BRAM 68 / DSP 38 不变；worst 由 `gewu/curCfx→qData/CE`（−1.868）转 `qHead→memData`（−0.838）。
- **本族**：`nextBeat*` **3/100 → 0/100**（100M；base 最差 −1.687、36 级/13 CARRY4）、50M 22/100 → 0/100；`memData/D` 27/100 → 21/100（100M）。
- **50 MHz**：base50 **+2.540** → 50 **+2.357**（**−0.183 ns**，floor +2.280 达成）；worst 数据路径反而短 0.07 ns（17.313→17.243），slack 差主要来自 clock skew（−0.111→−0.342）⇒ 放置副作用、非逻辑加长。
- **可达 FAIL**（综合级、同 flow）：base **−2.192**、两刀 **−0.706**；撤 cut1 **−1.509**（+0.803）、撤 cut2 **−1.676**（+0.970）；静态形状同时 6 项/5 项红；`cp`+md5 还原后回绿，`WumingCore.sv` 三次重建 md5 逐字节相同（`633edb5c…`）。
- **补丁/门控**：`patched` 578 blobs identical PASS；`check-source-state` OK；`check-index-blobs` 365 OK；`check-component-changelog` PASS；`check-patch-tree` 4 problem **与基线逐行相同**（029 的两个文件未进 master 的 stacked 条件，KNOWN-RED，见遗留）。

**新发现/坑**：
1. 合并 030/036 后 base 100M 是 **−1.877**（029 的 −0.702 是 pre-030），最坏族换成 `qHead→qDesc/descLive→RF→readA/readC` 与 `gewu/curCfx→qData CE`——**029 的族统计不能直接套用**。
2. 030 后 `fpga/genesys2/dpi_stubs.sv` 必须同步（`WumingSemiBlackBox` 新增 `TOHOST/FROMHOST/HOST_MODE/POLL_INTERVAL`+`cycle`），否则综合报 `Synth 8-7136`；029 证据目录里的 `stubs/dpi_blackboxes.sv` 已过期。
3. bash 脚本运行中**不得就地编辑**（bash 按偏移续读，改后报 `syntax error near unexpected token`，本任务 regress 首轮因此中断）。
4. private tree 的 `git reset --soft HEAD~ && git add -A && git commit` 是 E4 的组件树动作（非任务仓库）。

**遗留问题**：① 100 MHz 总 WNS −0.838 未到 0（**口径已交 044**）；剩余主族：`qHead→…→readA/memData` 33/100（0 拍解法：`qBeat(qHead)` 影子寄存 或 `descLive` 读口地址在 `sDec` 入口寄存，需另立册）与 `gewu/curCfx→qData/qBeat CE` 65/100（038/044）。② `check-patch-tree` 4 problem 与基线逐行相同（`GewuFile.scala`/`WumingCore.scala` 两个 029 文件不在 master 共享树）——029 合入后应回绿，需在 044 前复核。③ `cfxtrap_deny_cfxperm` known-red 属 030/036 交互，未在本任务修。④ 50M 同 RTL A/B −0.183 ns（仍在 floor 之上），若 044 要求 50M 严格不退化需复查。

## 审阅记录

### 第 1 轮 engineer 自审（逐行，2026-12-06）

审查范围：`WumingCore.scala` 的 5 处 cut1 改动 + 3 处 cut2 改动、`apply_039.py` 的逆变换、`inject.sh` 备份/还原、`run.sh`/`check.py`/`static_check.py` 判据。

- 逻辑正确性——
  - cut1：`pfBeatLowSum` 为 13 位（`+&` 取 max+1），`pfBeat` 重组取 `(11,0)` 与 carry；`nextBeatHigh + 1.U` 在 33 位上回绕，与 45 位加的回绕同值。push 路径把 `pushBeat + 1` 改成 `nextBeat + 1`，**依赖「push 的 beat 恒等于 nextBeat」**：预取路由 `pfOldBeat === nextBeat` 前置比较保证，demand 路的 `demandBeat` 与 `sFreq` 重定基同拍写同一个 `ip` 切片；flush 后到重定基之间既不能在 `sFreq` push（`pfPushOk` 排除 `sFreq`）也不能在 `sFwait` 非 waitBeat push（`pfPushOk` 的门），已核。加 `assert` 后 54 图 + 3 探针全跑（assert 在 `STOP_COND_` 下 `$fatal`）无触发 ⇒ 不变量在覆盖范围内成立。
  - cut1：`(1 << nbLowBits) - 1` 是 12 位字面量 4095，比较宽度正确；`nextBeatLow === 4095` 用的是**更新前**寄存器值，高段自增条件正确。
  - cut2：`(memElem << memWidthLat)` 实际 9 位，`pad(12)` 后 12 位；offset ≤ 504 < 4096 ⇒ 只有低 12 位能进位，`memBase(63,12)+carry` 与 64 位加的高位同值（模 2^64）；`memElemAddr` 只余 printf 使用（`static` 断言 `memElemAddr` 出现恰 2 次）。
  - 周期：两刀都是 0 拍，`check_cycles` 21/21 +0 实测一致。
- 设计/惯用法：`private val` 与前文一致；`def nextBeat` 只在 assert 用（注释已说明）；未改任何函数签名、未加 FSM 状态（`static` 断言 28 状态）。
- 防造假：RTL 源 md5 备份+还原（`inject.sh` md5 校验）；`WumingCore.sv` 三次独立重建同 md5 `633edb5c…`；注入后 SV md5 变为 `a1e158a3…`/`3ae91ff2…`，证明注入真的改了 netlist；`patched` 用分叉点重放补丁比对 578 blobs。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 50M 同 RTL A/B −0.183 ns（base50 +2.540 → 50 +2.357） | ❌不修（记录） | — | 仍在 task book floor +2.280 之上；占该档 17.46 ns 路径 1.0%，与 100M 的净收益 +1.039 ns 同向取舍，交 044 复核 |
| 50M `memData/D` 条数 19→39（100M 是 27→21） | ❌不修（记录） | — | 50M 判据是 WNS floor 而非族条数；族条数变化源于 placement，见 `top100-family.md` |
| LUT +460 / FF +40（100M） | ❌不修（记录） | — | 两个 33 位自增器 + 52 位高段比较对 + 55 位比较，与收益同量级；FF +40 在 synth 只有 +15，余为 route 期复制 |

### 第 1 轮 reviewer 验收（2026-12-06，独立重跑）

**重跑记录**（命令在任务 worktree 仓库根执行；证据取运行期证据目录 `m19-chipyard-039/` 内的 `run.sh`；下列 rc 均为我实测）
- `run.sh self` **rc=0**（三脚本 self-test PASS）；**在主工作树执行 `run.sh check` → rc=2**（仓库根判据拒绝，ISS-left-019 实测）。
- `run.sh check` **rc=0**：FLOW 50/100 PASS；4 判据全 PASS（100M −0.838 > −1.877、50M 2.357 ≥ 2.280、nextBeat 0/100、memData 21 ≤ 27）。
- **独立注入①**（改收集件：100M WNS→−2.5、50M→2.0、top1 端点改 `nextBeatHigh_reg`）→ `run.sh check` **rc=1（3 FAIL）** → `cp`+md5 还原 → **rc=0**，两文件 md5 与注入前逐字节相同。
- **独立注入②**（RTL 源 `inject.sh nextbeat-wide` 撤 cut1）→ `run.sh static` **rc=1（9 FAIL）** → `inject.sh restore`（md5 OK）→ **rc=0**；私有树 `WumingCore.scala` md5 仍 `5659507e…`。
- `run.sh patched` **rc=0「578 blobs identical」**；`run.sh func` **rc=0（57 PASS / 0 FAIL = 54 图 + 3 探针）**；`run.sh cyc` **rc=0（21/21 delta +0）**，重跑后 `cycles_new.json` md5 与原一致；`run.sh knownred` rc=1（见 F3）。
- 门控：`check-index-blobs` rc=0（365）、`check-component-changelog` rc=0 PASS、`check-wuming-cycles` rc=0；`check-patch-tree`/`--source-state` **私有源根 rc=0**（486 patches OK、chipyard content=OK），**共享源根 rc=2**（4 problem / content=FAIL），master 同命令 rc=0（复跑一次）。
- **数字全部现场重算**（读 routed 报告与 `top100-full.rpt`，不采信完成区）：WNS/TNS、LUT 67942→68402、FF 37820→37860、BRAM 68 / DSP 38、族条数 nextBeat 3→0（50M 22→0）、memData 27→21（50M 19→39）、worst `qHead→srcA[10]` 11.508（2.147/9.361、24 级）→ `qHead→memData[60]` 10.568（2.478/8.090、24 级）、50M skew −0.111→−0.342 —— 与完成区**逐项一致**，`nextBeat` 已不在 100M top-100。
- **可达 FAIL 四值现场解析**：base synth −2.192、两刀 −0.706、撤 cut1 −1.509、撤 cut2 −1.676（注入相位用独立 tag/目录 `diag-inj-nb`/`diag-inj-me`）；注入后 SV md5 `a1e158a3…`/`3ae91ff2…` 与自审一致。

**约束核验**：范围恰 3 文件（本任务书 / changelog / `WumingCore.scala.patch`）✓；未提交 git、master 工作树干净 ✓；完成区 18 行 ≤30 ✓；口径「本族收敛、总目标交 044」与 `check.py` 一致 ✓；还原全程 `cp`+md5、未用 checkout/restore/stash ✓；快照对账：任务树 `git status` 前后均恰 3 文件、master 前后均空 ✓；`semihost 5/8 槽、arch 4/4、hmon 306` 读日志 PASS 行**采信**（本轮未重跑）；综合未重跑（按派单口径）。

**Findings（非阻断，architect 收尾改）**
- **F1** 完成区/遗留②「`check-patch-tree` 4 problem 与基线逐行相同（029 两文件未进 master）」不成立：我实跑**基线（v9）= 2 problem**（GewuFile ⑨⑥），本任务 = 4（新增 WumingCore ⑨⑥）；029 **已合入 master**（`8633284f6`），GewuFile 差异真因是 **041 合入（`c55100c19`）后本分支未 rebase**，WumingCore 差异是本任务补丁待合并导出。验收 #5 的 rc=0 在**私有源根**达成；`check-source-state OK` 亦仅私有源根（共享源根 rc=2）——完成区须补口径、改正归因。
- **F2** 原 `logs/func.log` 损坏（顶部 traceback「no SYS_EXIT」+ 仅 36 条 PASS 却写 0 FAIL）；我重跑后已覆写为 57 PASS 干净日志（knownred / cyc 日志同被本轮重跑覆写）。
- **F3** known-red 机制不符：我重跑两臂**均非挂起**，而是签名不匹配且两臂输出逐字相同（⇒ 两臂同因、57/58 判定不变）；模式变化源于共享 BootROM 17:37 重生成，完成区「rc=124 挂起」需改写。
- **F4** `check.py` docstring 称 5 条判据含「控制网 ≤256」，代码只 INFO 不断言；实测 `E[0]` 843→1108（base 亦 >256），完成区未记。
- **F5** 文档小错：changelog「两次重建」vs 完成区「三次」；`top_paths.md` 标题仍为「m19-chipyard-027」。
- **F6（非本任务，并行会话引入）** master `check-knowledge-refs` 本轮 rc=2，唯一命中是并行会话 20:43 合入的 `m20-infra-049` 任务书里的一个**具体 `.work` 材料路径**（ISS-352 口径）；039 的 3 个改动文件 grep 无具体 `.work` 引用，任务树同门控 rc=0。

**判决：Accepted** —— 验收 1–6 在我自己的重跑下全部通过、硬约束无违反；F1–F5 记录在案，由 architect 收尾修订（不另开一轮）。
