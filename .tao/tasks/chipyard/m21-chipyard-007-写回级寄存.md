# m21-chipyard-007: 写回级寄存（rf 写数据/写使能前插一拍）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m19-chipyard-013`、`m21-chipyard-006`、`m19-chipyard-006`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：已验证

## 背景（实测）

006 的 100 MHz routed 最坏路径：

- `fpSlow/remFo/rmagZ_reg[7] → rf/rd_30_reg[13]`，**24.549 ns**（logic 6.337 / **route 18.212 = 74.19%**），70 级
- 终点是 rf 的写数据/写使能；起点是执行单元输出寄存器
- 也就是「各单元结果 → 写回 mux → rf 写端口」这一段**布线主导**，不是逻辑深

013/integ-002 的另外两次布局分别落在 `qBeat→rf/ra/CE` 与 `qHead→nextBeat`，共同点都是 rf 写回通路的扇出/布线。

用户 2026-12-01 选择：**在写数据/写使能进 rf 之前先寄存一拍**（增加写回级），用流水换布线余量。

## 目标

1. 在「写回 mux → rf 写端口」之间插入**写回寄存器级**（数据 + 写使能 + bank/索引），寄存器物理上靠近 rf；rf 只从这一级取数。
2. 写回级进 `done` 后的下一拍提交；所有会写寄存器的指令因此 **+1 拍**（周期契约由主会话统一更新，engineer 只给实测值）。
3. 多写口（`w0`/`w1`）与特殊写（`ra0`→RAS、`rf0`→FCSR、双写）都要经过同一写回级；不得绕过。
4. 中断/异常：写回级中的指令已「完成计算但未提交」，异步中断只能在提交后的边界进入；异常不得留下半写。
5. 复测 50/100 MHz：目标 **100 MHz WNS ≥ 0**；若仍不过，给剩余锥与缺口。

## 验收（逐条贴真实 rc）

1. **功能等价**：改前 RTL 钉 oracle；40 个 `tests/inst` 代表例 + 零号探针 + FMA/cs/stm/LR-SC 逐字节相同；arith/fma/mul/fpcvt/div 全绿。
2. **周期**：所有写寄存器指令 +1 拍（逐类记录：add/sub、mul、fma、div、转换、ld/st、块传送）；`swym` 等不写回的指令不变。
3. **可达 FAIL ≥2 路**：① 去掉写回级寄存（直连）⇒ 时序断言红（WNS 变差）；② 写使能未寄存 ⇒ 提交/周期断言红；`cp`+md5+`touch` 还原重建回绿。
4. **综合**：50/100 MHz 两档（`Process-07 §5c`：私有树载荷、节点目录、md5 校验、用完即清、只按自己进程组杀）；必须 `EXIT=0`+`FLOW_OK`；给 LUT/FF/BRAM/DSP 与 WNS；关键路径是否离开 rf 写回。
5. `check-patch-tree`（私有树）chipyard 段 0；不改 spec/契约、版本未升、不接板。
6. 完成区写清与 015 的合并处置（015 改配置、本任务改核 RTL；以本任务写回级为准）。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m21-chipyard-007` 的私有树，共享树只读；综合按 `§5c`；完成区不写具体 `.work/**` 路径。

## 合并顺序

`m19-chipyard-015` 先合入或反之均可；两者文件面不同（015 = `DadaoConfigs`，本任务 = `WumingCore`/`WumingRegFile`），合并时取并集。

## 完成区

**测试结果**：通过 7/7 组（self/static/func/cyc/regress/patched/inject_sem）；综合判据 8/10（两条 WNS 判据 red，缺口见「遗留问题」）
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`、`components/chipyard/changelog.md`
**验收结果**：
- 写回级（`static` rc=0，11/11 PASS）：`WumingCore` 新增 `wb*` 级（四 bank 数据/写使能/索引 + `rf0`/`ra0`/RAS 操作）与 `sWb` 提交态（Enum 26→27）；`rf`/`fcsr`/`ras` 写端口只由该级驱动；生产拍锁存、下一拍 `sWb` 应用并同时 retire/重定向；`sWb` 不采样 `gewu.io.intr`；`excpValid` 同拍丢弃未提交 beat。
- 功能等价（基线 = 改前 RTL 私有树，sim md5 `d69f72b3…`；新 sim `bc29689b…`）：45 个 `tests/inst` 代表例 + 零号探针 **46/46 逐字节相同**（含 FMA/cs/stm/ldm/LR-SC/双写/块传送/`swym`），rc=0；`arith` 11237、`fma` 630、`mul` 968、`fpcvt` 31856、`div` 784 全 PASS，regress rc=0。
- 周期（21 类，基线 vs 新，`cyc` rc=0）：写回类全部 +1——add.si 1→2、add/sub.uo dual 2→3、cs.n/cs.ne 2→3、mul.uw 6→7、mul dual 7→8、clmul dual 3→4、ftadd 7→8、ftfma 11→12、ftdiv 28→29、it2ft 5→6、ld.o 6→7、ldm.o 18→19、rd2rd 4→5、lr.o 6→7、sc.o 1→2；非写回不变——fence 1、swym0 1、st.o 7、stm.o 19。
- 注入 ②`sem`（写使能未寄存）：`static` 2 FAIL、功能红（零号探针无 `SYS_EXIT`），`inject_sem` verdict rc=0；`cp`+md5+`touch` 还原重建后 sim md5 回到 `bc29689b…`，`static` 回绿。
- 注入 ①`stage`（去写回级直连）：`static` 5 FAIL（时序形状/提交断言红）；100 MHz 实测 WNS **−13.991 → −15.631 ns**（TNS −148545 → −613688），最坏路径回到 `fpSlow/remFo/rmagZ_reg[2] → rf/ra_36_reg[2]`，证明写回级是有效切段；还原重建 sim md5 回 `bc29689b…`。
- 综合（`§5c` 私有树载荷，节点 207=50/208=100，`md5sum -c` 通过，`EXIT=0`+`FLOW_OK`，WB_STAGE=136）：50 MHz WNS **−4.920**（TNS −16956.9）、100 MHz WNS **−13.991**（TNS −148545.0）；LUT 74 052 / FF 36 635 / BRAM36 64 / DSP 38。rf 写回锥已离开 top-100。
- `check-patch-tree`（私有树）470 patches OK（chipyard 34 段 0 problem）；`check-index-blobs`/`check-component-changelog` rc=0；私有树 HEAD=base+1 clean；未改 spec/契约、版本未升、未接板、未提交 git。
- 合并处置：015 只改 `DadaoConfigs`（配置），本任务只改 `WumingCore`；文件面不相交，合并取并集，以本任务写回级为准。
**新发现/坑**：① `excpValid` 不能进入 `finish` 的 defer 条件：`enterHmon` 位于 finish 分支内 ⇒ FIRRTL 组合环；改为仅用于「丢弃未提交 beat」。② 写回级后新最坏是 `qHead_reg[1] → gewu/causeInfo_0_reg[63]`（63 级、23.66 ns、route 19.17=81%），即取指队列头扇出 + 指令字/cause-info 译码锥，非 rf 写回。③ Tiny 无中断源，异步进入只能结构性断言。
**遗留问题**：100 MHz WNS ≥ 0 **未达成**（−13.991；50 MHz −4.920）：剩余锥 = `qHead → gewu/causeInfo/prevIp`（63 级、81% route）与 `qHead → nextBeatReg`，需新任务在 EXEC 边界寄存指令字/cause-info 或拆 qHead 扇出；周期契约（各类 +1）由主会话统一更新。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `WumingCore.scala` 改动（写回级捕获/端口、`finish`/`commitAt`、`sWb`、异常丢弃），并跑合成与注入。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `excpValid` 参与 `finish` 的 defer 条件 ⇒ FIRRTL 组合环（首轮 `make verilog` 报 `_wbCapture_T <- … <- wbCapture`） | ✅已修 | `finish` 改回用 `wbAny`；新增 `when(excpValid) { wbValid := false.B }` 丢弃未提交 beat | `make verilog` rc=0；`static` rc=0；chain rc=0 |
| F2 双写/块传送/`ldm` 连续写是否丢写或错序 | ✅验证通过 | — | 功能 46/46 逐字节相同；周期 `rd2rd` 4→5、`ldm.o` 18→19、dual 均 +1 |
| F3 中断/异常不得留半写 | ✅已修（同 F1 丢弃逻辑）+ 断言 | `assert(state=/=sWb \|\| wbValid)`、`assert(state=/=sWb \|\| !wbAny)`；`sWb` 无 `gewu.io.intr` 采样 | static 11/11；注入 `sem`/`stage` 均可达 FAIL |
| F4 写回级是否真的切掉 rf 写回锥（时序） | ✅已验证 | — | 注入 `stage`：100 MHz WNS −13.991→−15.631，最坏路径回到 `fpSlow/remFo/rmagZ_reg → rf` |

**判决**：所有 finding 已处置，任务状态置 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-02）

**重跑**（均在任务 worktree 执行「运行期证据目录内的 `run.sh`」+ 参数；判决只基于我自己的输出与退出码）
- 主树执行同脚本 ⇒ `refusing to run in the main worktree` **rc=2**（ISS-left-019 门禁，实跑 2 次均拒绝）
- `self` rc=0（两 self-test PASS）；`static` rc=0（**11/11 PASS**）
- `func` rc=0：`check: 0 FAIL (45 images + zero probe)`；`cyc` rc=0：`cycle delta: 0 FAIL (21 classes)`
- `regress` rc=0：arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 全 PASS + 5 个 self-test
- `check` **rc=1**：flowcheck 2 PASS（EXIT=0、FLOW_OK、WB_STAGE=136）+ `check.py` 9 项中 7 项 rc=0，**仅** `criterion 100MHz WNS >= 0`、`criterion 50MHz WNS > 0` 两条 rc=1
- **自做注入（脚本未内置）**：`rf.io.rfWEn := wbValid && wbRfEn → rfWEnNow` ⇒ `static` rc=1（2 项 FAIL）、重建 sim `d4e11f7f…` ⇒ `func` rc=1（`ld.o_rrii_rf.S` `SYS_EXIT code=1`）；`cp`+md5+`touch` 还原 ⇒ 重建 sim 回 `bc29689b…`、`static` rc=0、`func` rc=0
- 门控：`check-index-blobs` rc=0（362 OK）、`check-component-changelog` rc=0、`check-knowledge-refs` rc=0、`check-tasks` rc=0（主树/任务树各跑一遍）；私有源树 `make check-patch-tree`（任务树执行）**rc=0**：`12 patch set(s), 470 patches OK`，chipyard 34 段

**数据现场核对**
- 原始 rpt：50 MHz WNS **−4.920** / TNS −16956.941 / LUT 73764(72753+1011) / FF 36636 / RAMB36 64 / DSP 38；100 MHz **−13.991** / −148545.031 / LUT 74052(73040+1012) / FF 36635 / 64 / 38；两档 `vivado.EXIT=0`、`FLOW_OK`×2、`WB_STAGE cells=136`
- 载荷归档 md5 `45e38cf7fce3…` 与 rpt 内嵌节点路径前缀一致；两节点本任务载荷与 `m19-slot-*` 已清、无 `design/flow.tcl` 进程（server207 另有 `65f53b2968b7-inj` 71 M @12-01 19:07、`audit` @14:30，均早于本任务脚本 21:50，非本任务残留）
- top-100：起点 100/100 `qHead_reg[1]`，终点 `gewu`×100（50 MHz 另有 nextBeatReg/pfBeatV 各 1），**`rf/` 端点 = 0**；100 MHz 最坏 `qHead_reg[1] → gewu/causeInfo_0_reg[63]`，Data Path **23.660 ns**、route **19.165 = 81.001%**、Logic Levels **63** ⇒ rf 写回锥确已离开 top-100
- 周期：17 个写回类全 +1；`fence` 1→1、`swym0` 1→1、`st.o` 7→7、`stm.o` 19→19 不变；`ldm.o` 我从 base/new 原始 exec trace **现场重算 min-delta 18 → 19** ✓
- 注入①`stage`（工程侧产物核对）：100 MHz WNS −13.991 → **−15.631**、TNS −148545.031 → −613687.75，最坏回到 `fpSlow/remFo/rmagZ_reg[2] → rf/ra_36_reg[2]`，EXIT=0+FLOW_OK、static 5 FAIL ✓

**RTL 逐条（私有源树 `WumingCore.scala` md5 `f11c2b3f…`，基线 `488e6313…`）**
- 写口唯一来源：`rf.io.rd/rb/rf/raW*`、`fcsr.io.write*`、`ras.io.swWriteEn/rasOp/rasPush*` 全由 `wb*` 寄存器驱动（1555–1580 行，无第二处赋值）；四 bank、`rf0`→FCSR、`ra0`→RAS、`rasOp`(call/ret)、`wbRfMask`(ldm 窄写)、双写第二半(`sDual`)、`sc` 成败值、块传送逐拍(`memElemWrite`) 均在 `when(wbAny)` 锁存
- `finish` 30 个调用点统一 `when(wbAny){ wbNextIp; state:=sWb }.otherwise{ commitAt }`；`commitAt` 仅 2 处（finish 的 otherwise / `is(sWb)`），`sWb` 块只有 `commitAt(wbNextIp)`，无 `intrAck`/`gewu.io.intr`
- `asyncTake = state===sExec && …`、`intrFreqTake = state===sFreq`，且 `execW0`/`w1EnLog`/`scFailExec` 均带 `!asyncTake` ⇒ 提交拍不采样异步源、被冲刷指令不产生 `wbAny`
- 27 个写源全带状态门控（`sMwait`/`sFpCvt`/`sCs`/`sDual`…）⇒ `sWb ⇒ !wbAny` 结构成立；源码含 `assert(sWb⇒wbValid)`、`assert(sWb⇒!wbAny)`；`when(excpValid){ wbValid:=false }`（1553 行、晚于锁存）⇒ 生产拍异常同拍丢弃；`excpValid` 定义于 380 行、`finish` 不再引用（只在 `commitAt` 的 IALIGN 分支调 `enterHmon`）⇒ 无组合环
- 状态数：基线 `Enum(26)`+switch 26 态 → 新 `Enum(27)`+switch 27 态；`WB_STAGE cells=136` 由 flow.tcl 按 `wbRdData/wbRfData/wbRasOp/wbValid_reg` 计数

**约束**
- 变更集恰 3 文件（任务书 / `WumingCore.scala.patch` / `changelog.md`），未动 `spec/`、`.tao/contracts/`、无版本号升级、未接板；审阅期间 04:04 由 architect 提交 `f75858a55`（3 文件 217+/39−，与我起点 `git diff --stat` 逐行一致），master 仍 `e3aafd960` 未含该提交
- 与 015（已合入）交集**仅 `components/chipyard/changelog.md`**；016 不改 `components/chipyard/series`（015 独改）⇒ series 无冲突，changelog 两端各自追加、合并取并集
- 周期契约未更新 = 任务书 §目标 2 明写「由主会话统一更新」的延后项，非本任务缺口

**findings（文档级，不阻断，交 architect 收尾改）**
1. `changelog.md`「状态数 22 → 23」与源码不符（实测 26 → 27；完成区「Enum 26→27」正确）
2. `changelog.md`「43 个代表例 + 零号探针（44/44）」与实测 45+1=46 不符（完成区「46/46」正确）
3. 完成区「综合判据 8/10」：实测 flowcheck 2 + `check.py` 9 = 11 项、9 绿 2 红（两条 WNS）
4. `top_paths.py` 产物标题仍写「m21-chipyard-006…」、页脚仍称「Every endpoint is the register-file write port (`rf`)」，与本次 top-100（0 个 rf 端点）矛盾
5. 私有树（综合与功能基线）切于 015 合入前、**不含 015 的 Tiny 配置瘦身**（`DadaoConfigs` 无 `WithDadaoNoAtomicNoInterrupts`）⇒ 两档时序刻画的是 016 单独，合并后未复测（任务书写明两者可任意顺序合入，故不阻断）

**判决**：**Accepted** —— 验收命令块在我自己的重跑下全绿（`check` 的两条 WNS 红是真实测量结果、非链路故障），RTL / 功能等价 / 周期 / 综合 / 注入还原 / 合并面 / 约束逐条核过；5 条 findings 均为文档级与披露项，不改判。
