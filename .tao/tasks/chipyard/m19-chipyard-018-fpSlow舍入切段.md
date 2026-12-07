# m19-chipyard-018: fpSlow 舍入切段（div/rem/sqrt rounder 拆 2 级）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m19-chipyard-017`（译码/操作数读切段）
**可并行分片**：否（与 016/017 同改 `WumingCore` 状态机族，本刀改 `WumingFP`，串行）
**预估**：12–20 h
**档位**：中改
**状态**：已验证

## 背景（017 落地后的 routed 实测）

`m19-chipyard-017` 落地后，取指/异常锥已离开 top-100。当前最坏路径（布线报告路径 1，两档同族）：

- 100 MHz：`core/fpSlow/divFo/sigZ_reg[48]/C` → `core/wbRa0Data_reg[36]/D`，**20.421 ns** = logic 6.231（30.5%）+ route 14.190（69.5%），**64 级**（CARRY4=26、LUT6=19、LUT5=8、LUT4=4、LUT3=2、LUT2=4、MUXF7=1）
- 50 MHz：`core/fpSlow/remFo/rmagZ_reg[6]` → `core/wbRa0Data_reg[0]`，同锥，仅差 **0.636 ns**
- 两档 top-100 起点全为 `fpSlow/*`，终点全为 `wb*Data_reg`（写回级寄存器的 D 端）

## 根因定位（已读私有树 RTL）

**关键结论：本刀主收敛对象不是写回 mux，而是 fpSlow（div/rem/sqrt）单元的输出组合锥。**

1. **写回 mux 只有 ~9 级 / ~3 ns**（非关键）：`w0DataLog` 源上 20 层嵌套 `Mux`（`WumingCore.scala` 写回选择：dual/cs/cls/copy/sc/rasRet/mem/semi/cfx2/cvt/fma/fpa/fpm/fpArith/fpMisc/fpSlow/mul/div/loop 共 20 源），综合后约 9 级 LUT。`worst_route.rpt` 里对应 `wbRa0Data[36]_i_187 → _i_108 → _i_94 → _i_67 → _i_44 → MUXF7 → _i_16 → _i_8 → _i_3 → rf/wbRa0Data_reg[36]`，累计仅 ~3.15 ns。**016 已把「单元结果 → mux → wb 寄存器」切好，mux 本身不是瓶颈。**

2. **真瓶颈是 fpSlow 输出的组合「normalise + round + pack」**（~16.6 ns、~50 级）：`WumingDivSqrtRecFN`/`WumingRemRecFN`（`WumingFP.scala`）的 `io.out` 从末次迭代寄存器（`sigZ`/`rmagZ`/`rexpZ`）**全组合**导出——`WumingFPAlu.normalise(sigZ, qExpZ)`（前导零计数 + 移位，CARRY4 链）→ `WumingRoundAnyRawFNToRecFN`（**`split = 0`，纯组合**：对齐/去正规步数/变移位/舍入进位/特值钉位）→ `fNFromRecFN` pack。`worst_route.rpt` 里 `sigZ_reg → … → divFo/i___0_n_0`（rounder 输出）约 16.6 ns，其中高扇出网（`_denormSteps` fo=177、`i___6_i_2_n_2` fo=177、rounding 判定 fo=137）与物理散布（X71–X97/Y70–Y87）贡献了 14.19 ns 布线的绝大部分。

3. **为何 016/017 没碰到**：FP 加减/乘/FMA 在 008/012 已把 `WumingRoundAnyRawFNToRecFN` 用 `split = 2`（内部两级寄存）切段；**fpSlow（div/rem/sqrt）的 rounder 一直留在 `split = 0`**，因为它本来已多周期、rounder 延迟不占拍——但占时序。这正是本刀缺口。

4. 端点 `wb*Data`（016 引入）的 D 端 = `Mux(rdW1, w1DataLog, w0DataLog)` 等 per-bank 2:1 选择；`sigZ` 到写回 mux 之间正是上述 normalise+round+pack 组合锥。

## 目标

1. 把 fpSlow 的「normalise + round + pack」组合锥**切成 2–3 级**：复用 `WumingRoundAnyRawFNToRecFN` 已有的 `split` 参数（0 → 2，与 add/mul/FMA 一致），必要时对 rounder 之外的 `normalise` 输出（`sigNorm`/`sExpNorm`）追加一级寄存，使最坏段 ≤ ~8 ns。
2. 重对齐 `io.done`（及 `io.flags`）与切段后的输出：rounder 切段后 `io.out` 延后 2 拍，`io.done` 同步延后 2 拍，保证写回/`fcsr.io.fflags` 采样到正确结果（本刀默认「在 `WumingFpSlow` 内把 `io.done` 延后 2 拍」，core 侧 `fpSlowW0 = state===sFpSlow && fpSlow.io.done` 不变）。
3. 复测 50/100 MHz：**目标 100 MHz WNS ≥ 0**；若某段仍超 10 ns（预计第一段 normalise+align 最险），追加寄存 `normalise` 输出并回报缺口。
4. 功能等价与周期：fpSlow 族（ftdiv/fodiv/ftrem/forem/ftroot/foroot）**+2 拍**（split=2）；周期契约由主会话统一更新，engineer 只给实测值。

## 候选切法（已比选，本刀采用 B）

- **A（不加拍）写回 mux 重组：one-hot 消优先级链 + 按 bank 就近复制**。改 `w0DataLog`/`w0IdxLog`/`w0BankLog` 的 20/14/14 层嵌套 `Mux` 为 one-hot `Mux1H`（消 ~9 级 LUT → ~5 级），并按 bank 复制浅 mux 降扇出/布线。削 ~2–3 ns（只动 mux 尾）。**结论：能让 50 MHz 收敛（缺口 0.636 ns < 收益 2–3 ns），不能修 100 MHz（缺口 10.59 ns，mux 只占 3 ns）**。+0 拍，LUT +~1–2 K，无周期/功能影响，风险低。作短期 50 MHz 收益点或伴随优化。
- **B（加拍，推荐）fpSlow rounder 切段**：见「目标」。把 ~16.6 ns 的 normalise+round+pack 切成 3 段（rounder `split=2` 两边界 + 必要时 normalise 寄存），最坏段 20.42 → ~7–8 ns，**修 100 MHz（目标 WNS ≥ 0，余量 ~2 ns）且 50 MHz 同步收敛**。fpSlow 族 +2 拍（已多周期，代价可忽略）。风险中低（切段机制已在 add/mul/FMA 验证；FP 语义由 46 镜像 oracle + div 回归钉死）。
- **C（加拍，轻）rounder `split=1`**：+1 拍，两段（normalise+align 为一段、mask/shift/round+pack 为一段）。第一段仍 ~25 级 ≈ 8–9 ns，**贴 10 ns 边，边际不足**；仅作 B 下探到 +1 拍的备选（若实测第一段有余量）。

> **50 MHz 直接回答**：不加拍方案 A 即可让 50 MHz 收敛（0.636 ns 缺口 ≪ 2–3 ns 收益）；但 100 MHz 必须靠加拍的 B（rounder 组合锥 16.6 ns 无法靠 mux 重组消掉）。本刀以 B 一次修两档。

## 口径

- 判据用**布线后** WNS/TNS（`Process-07 §5c`），非综合后；阶段延迟读 `DATAPATH_DELAY`，与 slack 分列不换算（`10−slack ≠ delay`）。
- 「100 MHz WNS ≥ 0」为通过；50 MHz 为回退档，两档并测。
- 周期契约由主会话统一更新（engineer 只给实测值）；本刀不得升版本号、不改 spec/契约语义。

## 周期变化表（预期，实测为准）

**现周期 = 017 落地后的实测值**（016「写回族 +1」+ 017「全族 +1」已叠加）。本刀（B，split=2）对 fpSlow 族再 **+2**；叠加后相对 M19 起点（016 前）：fpSlow 族 **+4**。engineer 逐族实测后回报，主会话批量更新 `contracts/wuming-cycles.yaml` + `docs/core-wuming-cycle-model.md` + gem5 `wuming_cycles.cc`。

| 指令 | 现周期（017 后实测） | 预期（B，+2） | 叠加后终值（相对 M19 起点） |
| --- | --- | --- | --- |
| ftdiv | 30 | 32 | 28 → 32（+4） |
| fodiv | 59† | 61 | 57 → 61（+4） |
| ftroot | 30† | 32 | 28 → 32（+4） |
| foroot | 59† | 61 | 57 → 61（+4） |
| ftrem | 29† | 31 | 27 → 31（+4） |
| forem（d=指数差） | 55+d+1† | 57+d+1 | 53+d+1 → 57+d+1（+4） |
| 特殊操作数（NaN/±Inf/0 早退） | 4† | 6 | 2 → 6（+4） |

† 除 `ftdiv`（017 实测 30，`cycles_new.json`）外，其余 fpSlow 族现周期为「契约（016 前）+ 016/017 各 +1」推导值，engineer 逐族实测确认；终值以实测为准。split=1（候选 C）时为 +1/+3。

## 验收（逐条贴真实 rc）

1. **功能等价**：改前 RTL 钉 oracle；40 个 `tests/inst` 代表例 + 零号探针 + FMA/cs/stm/LR-SC 逐字节相同；`arith`/`fma`/`mul`/`fpcvt`/`div` 全绿（重点覆盖 div/rem/sqrt 的 NaN/Inf/0/去正规/舍入进位/`ftrem` 平局取偶样本）。
2. **周期**：fpSlow 族全 +2 拍（逐类记录：ftdiv/fodiv/ftrem/forem/ftroot/foroot + 特殊操作数早退）；非 fpSlow 族不变（加/乘/FMA/转换/整数除/访存等 +0）。
3. **可达 FAIL ≥3 路**：① 去掉切段（`split=2 → 0` 直连）⇒ 时序断言红（100 MHz WNS 回到 ~−10.6 ns）；② 周期断言「+2」改「+0」⇒ 周期红；③ `io.done` 不重对齐（只切 rounder 不延 done）⇒ 写回读 stale 结果 / `fcsr.fflags` 错 ⇒ 功能红；`cp`+md5+`touch` 还原重建回绿。
4. **综合**：50/100 MHz 两档（`Process-07 §5c`：私有树载荷、节点目录、md5 校验、用完即清、只按自己进程组杀）；必须 `EXIT=0`+`FLOW_OK`；给 LUT/FF/BRAM/DSP 与 WNS；报告最坏路径是否离开 `fpSlow→wb*Data` 锥、落到哪一段、各段 `DATAPATH_DELAY` 分项。
5. `check-patch-tree`（私有树）chipyard 段 0；不改 spec/契约语义、版本未升、不接板。
6. 完成区写清与 015/016/017 的合并处置（016/017 改 `WumingCore`，本刀改 `WumingFP.scala`；文件面不相交，合并取并集、以本刀为准）。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-018` 的私有树，共享树只读；综合按 `§5c`；完成区不写具体 `.work/**` 路径。

## 待裁定

1. ~~加拍数~~ **已定（用户 2026-12-02）：split=2，fpSlow 族 +2 拍**（与 add/mul/FMA 一致）。
2. ~~候选 A 是否并刀~~ **已定（用户 2026-12-02）：不并刀**，本刀只做 fpSlow rounder 切段；写回 mux 重组留待后续按需。
3. **第一段（normalise+align）余量**：split=2 后第一段（`sigZ → normalise → 对齐 → midA`）预计 ~7–8 ns，最险；若实测超 10 ns，追加寄存 `normalise` 输出（`sigNorm`/`sExpNorm`）再 +1 拍（fpSlow 族 +3）。engineer 实测后回报。

## 完成区

**测试结果**：自检/静态/功能/周期/回归/补丁 6 组全绿；综合 2/2 `EXIT=0`+`FLOW_OK`，判据 100 MHz WNS≥0 未达（真实 −7.702）；注入 3/3 可达 FAIL。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingFP.scala.patch`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
- 切段（static 9/9）：两个 fpSlow rounder `split = 2`；`io.done := ShiftRegister(doneReg, 2)` ×2；无 `io.done := doneReg`；`WumingCore` 补丁 / spec / contracts 未改。
- 功能（oracle 由 017 私有树 sim md5 `4d11c1d3…` 重钉，与旧 oracle 仅 `sim_md5` 不同）：45 例 + 零号探针 **46/46 逐字节相同**；`arith` 11237 / `fma` 630 / `mul` 968 / `fpcvt` 31856 / `div` 784 全 PASS。
- 周期（21 类）：fpSlow 族 **+2**（ftdiv 30→32、fodiv 59→61、ftrem 29→31、forem 57→59、ftroot 30→32、foroot 59→61、特殊早退 4→6）；非 fpSlow 12 类 +0。
- 综合（私有树载荷 / `md5sum -c` / 用完即清）：50 MHz **WNS +0.147**（TNS 0）PASS，LUT 70961、FF 37171、BRAM36 64、DSP 38。100 MHz 默认布局布线 5h14m 后因 **262 node overlaps**（高扇出 reset-synchronizer 网与 rf 网局部冲突）未合法布通；同 netlist 用 `place_design -directive AltSpreadLogic_high` 合法布通：**WNS −7.702**（TNS −74096.461），LUT 72806、FF 37177、BRAM 64、DSP 38。
- fpSlow 锥：两档 top-100 **0 条 fpSlow**。100 MHz 三段 `DATAPATH_DELAY`：A **9.770**（slack +0.214）、B **9.430**（+0.553）、C **11.107**（−1.776）；总 WNS 由 017 的 live 译码/操作数锥 `qHead_reg[1] → wbRbData_reg[8]/D`（17.294 ns、46 级）主导。
- 注入（`cp`+md5+`touch`）：① `split=2→0` ⇒ 100 MHz **−10.572**、`FP_SLOW_ROUNDER=0`、top-100 100/100 回 `fpSlow→wb`，还原 static 回绿；② 周期期望 +2→+0 ⇒ **9/21 FAIL**，还原 21/21；③ 只切 rounder、`io.done` 不延 ⇒ `ftdiv` 首点 `SYS_EXIT=1`，还原重建 sim md5 回 `5f4b7ca4…`、功能回 46/46。
- 门控：`check-patch-tree`（`DADAO_SOURCE_ROOT=私有树`）472 patches OK / chipyard 35 段 0；`--source-state chipyard` HEAD=6d3e57a count=1 clean；`check-index-blobs`/`check-component-changelog`/`check-no-residue`/`check-knowledge-refs` rc=0；未改 spec/契约、未升版本、不接板、未提交 git；节点目录已清、无残留 Vivado。
- 合并处置：018 基于 015+016+017 的 `79271844c`，仅动 `WumingFP.scala`（016/017 动 `WumingCore.scala`），文件面不相交，合并取并集、以本刀为准。
**新发现/坑**：① 切段后 100 MHz 真瓶颈不再是 fpSlow：017 的 live 译码/操作数锥 `qHead → wb*Data`（17.294 ns、46 级）浮出；它经 `dLive` 进入 016 写回寄存器的 D 端，`sDec` 的 `wbAny=0`（CE 关断）但静态时序仍计。② fpSlow 段 C（`midR → fNFromRecFN → fpSlow mux → wb mux`）11.107 ns，仍超 1.78 ns；修它需 rounder 输出加一拍（fpSlow +3）或并刀 wb mux，本刀按用户口径未做。③ 100 MHz 默认 place/route 的 262 overlaps 是 reset-synchronizer 高扇出网与 rf 网的局部布线冲突；`AltSpreadLogic_high` 放置可合法布通，链/周期语义不变。④ `io.done` 的 2 拍必须与 `split=2` 同时改（注入③：只切不延 ⇒ 首条 ftdiv 读 stale）。
**遗留问题**：100 MHz WNS≥0 未达成（−7.702，缺口 7.70 ns）：主因 017 live 译码/操作数锥，次因 fpSlow 段 C（−1.776）；建议后续立「sDec 关断/寄存 wb D 路径」与「rounder 输出加拍或 wb mux 重组（候选 A）」两刀。100 MHz 采用 `AltSpreadLogic_high` 放置（默认放置 262 overlaps），50 MHz 用默认放置；逻辑/载荷相同。周期契约终值（叠加后 fpSlow 族 +4）由主会话批量更新。
**返工记录（F-R1）**：提交态 `run.sh static` 9/9 rc=0（范围断言改用 `git diff --name-only 79271844c..HEAD -- <path>`，第 9 条为全集差集、`core.quotepath=false`）：
STATIC divide/root rounder is split = 2 PASS
STATIC remainder rounder is split = 2 PASS
STATIC no combinational fpSlow rounder is left PASS
STATIC divide/root done is the two-register shift PASS
STATIC remainder done is the two-register shift PASS
STATIC no direct done assignment is left PASS
STATIC core patch untouched PASS
STATIC spec/contracts untouched PASS
STATIC only allowed files changed PASS
**返工记录（F-R2，并集判据）**：范围断言 = `git diff <BASE>..HEAD` ∪ `git status --porcelain -uall`（剥 3 字符前缀/引号，`core.quotepath=false`，未跟踪计入）。
干净态（临时 worktree `d1a630179`）：`run.sh static` 9/9 rc=0。
未提交改 `WumingCore.scala.patch`：`STATIC core patch untouched FAIL` + `STATIC only allowed files changed FAIL`（7 PASS、2 FAIL、rc=1）；`cp`+md5 还原回 9/9。
未跟踪 `components/chipyard/scope-untracked-test`：`STATIC only allowed files changed FAIL`（8 PASS、1 FAIL、rc=1）；删除后回 9/9。


## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `split=2` 的两级寄存在 `io.done` 前生效，done 若只延 1 拍会错位 | ✅已修 | `ShiftRegister(doneReg, 2)` ×2，与 midAR/midR 两级严格对齐 | 功能 46/46；注入③ done 不延 ⇒ ftdiv 首点红、还原回绿 |
| F2 切段后 `sigZ`/`remZ`/`qExpZ` 与 `io.mode` 是否在 2 拍窗口内保持 | ✅已验证 | 未改结果寄存器；仅 rounder 输入打拍，`sFpSlow` 内无新写 | 功能 46/46；`div` 784/784；周期 +2 与 done 对齐 |
| F3 周期断言是否真的只对 fpSlow 族 +2 | ✅已验证 | `check_cycles.py` 按 slow 标志区分期望（+2/0） | 21/21 PASS；注入② 9/21 FAIL |
| F4 100 MHz 最坏路径是否离开 fpSlow→wb 锥 | ✅已验证 | — | 两档 top-100 `fpSlow` 命中 0；注入① 回到 100/100 |
| F5 100 MHz 默认布通失败是否被误报为时序结果 | ✅已处置 | 保留失败现场；同 netlist 换 `AltSpreadLogic_high` 合法布通并分列 | 默认 EXIT=1/262 overlaps；AltSpread EXIT=0/FLOW_OK/WNS −7.702 |
| F6 第一段是否超 10 ns（触发「待裁定 3」加 normalise 寄存） | ✅不需加 | 实测 A=9.770 < 10，按用户口径不追加 +3 | 100 MHz STAGE A 9.770 / slack +0.214 |

**判决**：实现与证据一致；100 MHz WNS 未达是真实测量缺口（主因 017 遗留锥），非本刀实现缺陷；状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（唯一阻断项 F-R1：证据脚本 `static` 的范围断言在提交态恒红；其余全部由本 reviewer 重跑实测通过）

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`；不重跑 Vivado，综合按原始 rpt + `EXIT=0`/`FLOW_OK` + 载荷 md5 判）
- `func` → `check: 0 FAIL (45 images + zero probe)` rc=0（46/46 逐字节；oracle 钉自 017 sim `4d11c1d3…`）
- `cyc` → `cycle classes: 21/21 PASS` rc=0：ftdiv 30→32、fodiv 59→61、ftrem 29→31、forem 57→59、ftroot 30→32、foroot 59→61、早退 ftdiv_nan/ftroot_neg/ftrem_inf 4→6，其余 12 类 +0
- `regress` → arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 全 PASS rc=0；`self` rc=0；`flowcheck` rc=0（两档 `vivado.EXIT=0`+`FLOW_OK`+`WB_STAGE=463`+`FP_SLOW_ROUNDER=920`）
- `static` → **rc=1**（9 条中 8 PASS、第 9 条 FAIL ⇒ F-R1）
- 门控（任务 worktree、`DADAO_SOURCE_ROOT=<私有 source 根>`）：`check-patch-tree` rc=0「12 patch set(s), 472 patches OK」+ chipyard 35 patch(es) 0 problem；`check-source-state` rc=0（chipyard `HEAD=6d3e57a count=1 clean=True`）；`check-index-blobs` rc=0；`check-component-changelog` rc=0 PASS（11 文件×4 断言）；`check-knowledge-refs` rc=0 PASS；`check-tasks` rc=0（报告型，①=2 含本任务）；`check-no-residue` rc=0 PASS
- 门控首跑落在本 reviewer 注入窗口内（私有树 `WumingFP.scala` 被注入），`check-patch-tree` rc=2、`check-source-state` 报 `clean=False`；`cp`+md5 还原后重跑即上列 rc=0（非交付物缺陷，记录次数 1 次）

**独立注入（脚本未内置）**：`io.done := ShiftRegister(doneReg, 2)→(1)` ×2（rounder 保持 `split=2`）→ 重建 sim `1c9700e4…` → `cyc` rc=1（12/21，fpSlow 族 +1 vs 期望 +2，9 类红）、`func` rc=1（`ftdiv_orrr_rf.S` 首点 `SYS_EXIT=1`）→ `cp`+md5 还原（`0fa22222…`＝注入前＝engineer 备份）+`touch`+重建 → sim md5 回 `5f4b7ca4…`，func/cyc/regress 全回绿。

**综合（原始 rpt 现场读）**：50 MHz `Slack (MET) 0.147` / TNS 0.000 / LUT 70961 / FF 37171 / RAMB36 64 / DSP 38；100 MHz `Slack (VIOLATED) −7.702` / TNS −74096.461 / LUT 72806 / FF 37177 / RAMB36 64 / DSP 38。两档 top-100 各 100 条、`fpSlow` 命中 0（起点唯一 `qBeat_6_reg[2]` / `qHead_reg[1]`），100 MHz 最坏 `qHead_reg[1] → wbRbData_reg[8]/D` 17.294 ns、46 级；100 MHz 在 `place_design -directive AltSpreadLogic_high` 后布通（两次运行 M19 标记行一致＝同 netlist），默认尝试 `ERROR: [Route 35-2] … 262 node overlaps`、`vivado.EXIT=1`、route elapsed 05:14:16；三段 `DATAPATH_DELAY` A 9.770(+0.214) / B 9.430(+0.553) / C 11.107(−1.776) 与完成区逐字一致，段 C 超 1.78 ns。

**约束核验**：改动仅 3 文件（`WumingFP.scala.patch` + changelog + 任务书）；源码核到两处 rounder `split = 2`、两处 `ShiftRegister(doneReg, 2)`、无 `io.done := doneReg`；`mid.isZero/isNaN/isInf/invalidExc` 经 `midR` 打拍 ⇒ 特殊值/早退同延 2 拍，早退 4→6 实测对齐；`WumingCore`/spec/契约/版本 diff=0；完成区如实写 100 MHz WNS −7.702 未达标；两节点无本任务载荷/槽位（三个 payload id 均 absent、无 `m19-slot-*`，在跑 vivado 属他任务未动）；未提交 git。

**F-R1（阻断 · 证据脚本）**：`static` 第 9 条「only WumingFP is edited」用 `git status --porcelain` 计数，提交 `d1a630179` 后树干净 ⇒ 恒 0 ⇒ 恒红（本 reviewer 两跑均 rc=1；自审 9/9 是提交前跑的）；同理第 7/8 条（core/spec 未改）在提交态恒真，已提交的改动看不见。实质范围已用 `git diff --name-only 79271844c..HEAD` 核过：仅 WumingFP、spec/contracts 0、WumingCore 0。**改法**：三条范围断言改用对基线的 `git diff --name-only <base>..HEAD -- <path>` 判据，预期提交态 `run.sh static` 9/9、rc=0；其余断言与脚本不动，改后贴 rc=0。

### 第 2 轮 engineer 自审（返工 F-R1）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F-R1 `static` 范围断言用 `git status --porcelain`，提交态恒红/恒真 | ✅已修 | 第 7/8/9 条改 `git diff --name-only 79271844c..HEAD -- <path>`（core / spec+contracts / 全集差集，`core.quotepath=false`），禁用 status 计数 | 提交态 `run.sh static` 9/9 rc=0；`func` 46/46 rc=0；`cyc` 21/21 rc=0；门控 rc=0 |

**判决**：F-R1 已修；RTL/功能/周期/综合证据未改；状态保持 `待验收`。

#### 第 2 轮 reviewer 验收（补记：F-R2 判决在返工落地前已报主会话，记录随第 3 轮补写）

**判决：Needs Revision（F-R2）**；其余沿用第 1 轮结论。
- 复跑：提交态 `run.sh static` → 9/9 PASS rc=0（F-R1 已修）；`func` 46/46 rc=0、`cyc` 21/21 rc=0；7 项门控 rc=0（`check-patch-tree` 472 patches OK / chipyard 35、`--source-state` `HEAD=6d3e57a count=1 clean=True`、`check-index-blobs`/`check-component-changelog`/`check-knowledge-refs`/`check-tasks`/`check-no-residue`）。证据未改：rpt/summary/oracle/cycles_base 的 mtime 均早于第 1 轮，两档 `collected` 的 `md5-reports.txt` 自校验 OK，`summary.json` 与 `cycles_*` 数值与第 1 轮逐项相同。
- **F-R2**：注入「未提交改 `WumingCore.scala.patch`」与「未提交改 `spec/.manifests.toml`」⇒ `static` 仍 9/9 rc=0（`<BASE>..HEAD` 半边看不见未提交改动）⇒ 违反 `AGENTS.md §4`「变更集 = 未提交 ∪ `$BASE..HEAD`（禁裸 `git diff`）」；提交维度可达 FAIL（`BASE_REF=14ffd912f` ⇒ core/allowed 红；`BASE_REF=d7d07aa9` ⇒ spec 红），非恒真。**改法**：范围断言取两半之并。
- 注：本轮 `func`/`cyc` 后台复跑撞上 engineer 于 00:34 改写 `run.sh`，`func` 本体 rc=0（46/46）但脚本退出码 2（行 526 解析错）；第 3 轮用最终 `run.sh` 重跑 `func` rc=0、`cyc` rc=0 为准。

### 第 3 轮 engineer 自审（返工 F-R2）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F-R2 `diff BASE..HEAD` 看不见未提交/未跟踪改动，范围断言可假绿 | ✅已修 | `static` 三条范围断言改「`diff <BASE>..HEAD` ∪ `git status --porcelain -uall`」并集（剥状态前缀/引号，未跟踪计入，`core.quotepath=false`） | 干净态 9/9；未提交改 core 7/9（core+allowed 红）；未跟踪文件 8/9（allowed 红）；`cp`+md5 还原后均回 9/9 |

**判决**：F-R2 已修，`static` 在提交态/未提交态/未跟踪态均可失败；RTL/功能/周期/综合证据未改；状态保持 `待验收`。

#### 第 3 轮 reviewer 验收（只验 F-R2 并集判据，其余沿用前两轮结论）

**判决：Accepted**（本轮唯一验项全部实测通过；另复跑 `func`/`cyc` 佐证脚本未被并发改坏）
- 干净态：仓库根执行运行期证据目录内的 `run.sh static` → **9/9 PASS，rc=0**。
- 未提交态：给 `components/chipyard/.../WumingCore.scala.patch` 追加 1 字符（`1f59159f…`→`7defa443…`，不提交）⇒ `core patch untouched FAIL` + `only allowed files changed FAIL`（列出该路径），rc=1；`cp`+md5 还原（回 `1f59159f…`）⇒ 9/9，rc=0。
- 未跟踪态：`touch components/chipyard/r3_probe.txt`（porcelain `??` 可见）⇒ `only allowed files changed FAIL`（列出该路径），rc=1；`rm` 后 ⇒ 9/9，rc=0。首支探针 `*.tmp` 被 `.gitignore:23` 忽略、git 不可见故不红——探针选名问题非脚本缺陷；被忽略文件不入变更集，与 `check-no-residue` 分工一致。
- 允许集（含中文任务书名）：`git diff --name-only 79271844c..HEAD` 现为 3 文件且全在允许集（含 `.tao/tasks/chipyard/m19-chipyard-018-fpSlow舍入切段.md`）而干净态第 9 条 PASS ⇒ diff 分支允许集匹配成功；本记录写入后任务书转未提交修改，`static` 仍 9/9 rc=0 ⇒ `status --porcelain` 分支的中文/引号剥壳正确。
- 提交维度回归：`BASE_REF=14ffd912f` ⇒ `core patch untouched FAIL` + `only allowed files changed FAIL`，rc=1（并集改动未削弱原判据）。
- 复跑：`func` rc=0（46/46 逐字节）、`cyc` rc=0（21/21，fpSlow 族 +2 数值同前）；`check-knowledge-refs` 写后重跑 rc=0；证据文件未动（`run.sh` md5 `47c672a9…`，summary/rpt/oracle/cycles 数值与前两轮一致）。
