# m21-chipyard-018: 100M 合入后关键路径族复查（只读，不做总账）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-014`、`m21-chipyard-015`、`m21-chipyard-017`（均已合入）
**可并行分片**：否（合并后的总测量）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：038、039 合入 master

## 背景（用户 2026-12-06 纠正）

100 MHz 是 M19 的方向，但**本任务不做总账**；只做合入后的关键路径族复查：
- 041 已清入口族（合入）
- 038 负责队列 CE 族（per-entry CE/valid）
- 039 负责 nextBeat/memData 族（low12/high33、memElem 窄化/拆拍）
- **总 WNS 判定不在本任务；045 的合并实测仅作事实引用（不承诺 ≥0）**

## 目标

1. 在 **038+039+041 合并后的 master RTL** 上**只读**解析 routed 报告（不重跑综合），给出 top-100 路径族表（源/目的/CE-D/跨域、CARRY4、route、最差 slack）。
2. 列出剩余族与「下一族」建议；**不判定总 WNS、不承诺 ≥0、不开新 RTL**；总账由主会话/后续任务决定。
3. 功能/周期：58/58、21 类 delta、semihost 5/8、arch 4、`check_tiny_hmon` 306、`check-idl` 275。
4. 更新 `docs/core-wuming-cycle-model.md`/契约（若周期变化）；门控全套。
5. 结论写任务书；100M 目标状态与遗留写清。

> 派单修正（2026-12-07）：本任务为**只读族复查**；目标 3/4 的
> 功能/周期/契约与门控全套不执行（无 RTL 改动，由 045/主会话另办）。

## 验收（逐条贴真实 rc/输出）

1. top-100 族表与每族 worst；如合并 RTL 无现成报告，可只读引用各任务证据，不重跑。
2. 功能/门控全套；可达 FAIL（去掉 038/039 任一修复 ⇒ 100M 或功能红）。
3. 只给族表与建议；不擅自开新 RTL 大改。
4. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试后端。

## 约束

独立 worktree + 私有源树；三节点可并行（一节点一变体）；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 结论（只读族表，2026-12-07）

**合并 RTL 实测（045，synth=default / place=AltSpread / route=Default；事实引用，不判总账）**：100M WNS **−0.960** / TNS −494.820（1279 failing endpoints），worst `qHead[2]→memData[31]` 10.648 ns（logic 2.415 / route 8.233，25 级 / CARRY4=2）；50M **+2.498** / TNS 0，worst `qBeat_6[0]→memData[61]` 17.413 ns（26 级）。两档 EXIT=0 / FLOW_OK；两档 path group 均为 `mmcm_clkout0`，top-100 跨域均为 0（038 summary 无时钟列，跨域 n/a）。

**045-100 top-100 剩余族（100 条；按 worst 排序；state 行合并 1 条 `state_reg[0]_rep`）**

| 目的族/pin | CE-D | 条数 | 最差 | logic/route ns | route% | 级 | CARRY4 | 源族 |
|---|---|---|---|---|---|---|---|---|
| memData/D | D | 22 | −0.960 | 2.415/8.233 | 77.3 | 25 | 2 | qHead ×22 |
| pfBeatV/CE | CE | 52 | −0.905 | 1.650/9.036 | 84.6 | 23 | 2 | gewu/curCfx ×52 |
| nextBeatHigh/CE | CE | 17 | −0.836 | 1.650/8.870 | 84.3 | 23 | 2 | gewu/curCfx ×17 |
| qBeat/D | D | 6 | −0.827 | 1.650/9.000 | 84.5 | 23 | 2 | gewu/curCfx ×6 |
| state/D | D | 3 | −0.769 | 1.917/8.561 | 81.7 | 24 | 4 | gewu/curCfx ×3 |

50M top-100：`qBeat→memData/D` 41（+2.498）、`d_cfxCg→pfBeatV/CE` 50（+3.010）、`pfReqBeat/CE` 6、`pfStale/D` 2、`pfValid/D` 1；有裕量，不作下一族。

**下一族（按条数）**
- **`gewu/curCfx → pfBeatV/CE` 52**（最大族；−0.905，23 级，route 84.6%，CARRY4=2）：与 `nextBeatHigh/CE` 17、`qBeat/D` 6、`state/D` 3 同属 curCfx 锥（合计 78/100），路径经 `escapeNum/entryCause/trapDenied/entryIdx` 到 prefetch valid CE。建议 0 拍：sDec 预计算/寄存权限与入口选择（`trapDenied/entryIdx`），或对 `pfBeatV/nextBeatHigh` 做 per-entry/one-hot CE；**本任务不开 RTL**。
- **`qHead → memData/D` 22（最差 −0.960）**：25 级、logic 2.415/route 8.233（77.3%）、CARRY4=2，即 039 遗留的译码拍读口地址锥。建议 0 拍：`qBeat(qHead)` 影子寄存，或 `descLive` 读口地址在 `sDec` 入口寄存；**本任务不开 RTL**。
- `curCfx → nextBeatHigh/CE` 17、`qBeat/D` 6、`state/D` 3 随同一 curCfx 锥收敛，不单独立项；50M 族（`qBeat→memData` 41、`d_cfxCg→pfBeatV` 50）有 +2.498 裕量。

**与单独结果对照（族数@worst；038-B 为 Default place，与 039/041/045 的 AltSpread 不可逐项相加）**
- vs 038-B：消失 `nextBeatReg` 40 / `lrOld` 7 / `srcA` 7 / `srcB` 6 / `cR` 2；`memData` 38→22；新 `curCfx→pfBeatV` 52、`nextBeatHigh` 17、`qBeat` 6、`state` 3。
- vs 039-100：消失 `qData/R` 53 / `csCLat` 5 / `qData·qBeat CE` 7 / `srcA` 4 / `cR` 3；`pfBeatV` 5→52；`memData` 21→22；新 `nextBeatHigh` 17。
- vs 041-100：消失 `qData/CE` 32 / `qBeat/CE` 17 / `nextBeat` 12 / `entryPrev*` 25 / `curCfx` 6（045 中不再出现；041 单独报告仍见 25，见坑）；`pfBeatV` 8→52；新 `memData` 22、`nextBeatHigh` 17。

**口径**：本任务只读、不重跑综合、不接板、不提交 git；045 的 WNS 仅事实引用，总账判定不在本任务。

## 完成区

**测试结果**：`run.sh all` rc=0（045 100/50 各 100 条，family sum=100，WNS 解析通过）；`run.sh inject` rc=0（baseline 0 / injected 1 / restored 0）；主树 `run.sh all` rc=2、非 git 目录 rc=2。未跑功能/门控（只读派单修正，无 RTL 改动）。
**修改文件**：`.tao/tasks/chipyard/m21-chipyard-018-100M总收敛.md`；运行期证据目录 `m21-chipyard-018/`（`run.sh`/`analyze.py`/`check.py`/`out/`/`logs/`）。
**验收结果**：045 100M WNS −0.960 / TNS −494.820（1279 failing），50M +2.498 / TNS 0；EXIT=0、FLOW_OK×2；100M worst `qHead[2]→memData[31]` 10.648 ns（2.415/8.233，25 级/CARRY4=2）；50M worst `qBeat_6[0]→memData[61]` 17.413 ns（26 级）。top-100 族表见「结论」；运行期证据 `m21-chipyard-019/{100,50}/out/{timing_summary,top100-full}.rpt`，`out/` 含 per-run family TSV、`final-family-045-100.md`、`diff-vs-standalone.md`。
**新发现/坑**：① 041 完成区/审阅称入口族全消失，但其 `collected/100` 仍有 `d_cfxHa→gewu/entryPrevCfxR/MaskR` 25 条 + `curCfx` 6；045 合并后不在 top-100，不能把「消失」归因于 041 单独。② 038-B 用 Default place，039/041/045 用 AltSpread，数字不可逐项相加。③ 045 的 100M WNS −0.960 比 039 单独 −0.838 差 0.122 ns，但 039 是 `clk_core`、045 是板级 `mmcm_clkout0`（`dut/` 包装），非同一报告口径。④ 045 剩余 78/100 是 curCfx 锥，22/100 是 qHead→memData；038 的 per-entry CE 只清 qData/qBeat CE，未覆盖 curCfx 预取控制。
**遗留问题**：总 WNS ≥0 判定与后续切法立项不在本任务；`gewu/curCfx→pfBeatV/nextBeatHigh` 与 `qHead→memData` 的 RTL 方案待主会话决定；功能/周期/门控未执行（只读派单）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-07）

审查范围：`analyze.py` 的 top-100 解析/族归并、`check.py` 断言、`run.sh` 注入与还原、结论数字（全部从 045/039/041/038 报告现场重算，无手抄）。逐行审查逻辑、边界与防造假；报告只读，未改 RTL/未重跑综合。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 初版 queue CE 断言用子串 `qBeat/`，误把 045-50 的 `pfReqBeat/CE` 算入 | ✅已修 | `check.py` 加 `count_exact`，只匹配 `qData/CE`、`qBeat/CE` | `run.sh all` rc=0；045-50 queue CE=0 |
| F2 `canon_inst` 未剥 `_replica_1`/`_rep__0_replica_6`，038-B srcA 被拆成 5+2 | ✅已修 | 循环剥 `_rep*`/`_replica*`/`_reg`/切片后缀 | 038-B `srcA/D` 7；045 `state/D` 3；`run.sh all` rc=0 |
| F3 041 单独报告仍见 entryPrev* 25，与 041 完成区「全消失」不一致 | ⏸记录（非本任务代码） | 结论/坑中按报告事实记录，不据 041 文字下结论 | `collected/100` 原始块 + `family-041-100.tsv` |
| F4 045 与 039 的 WNS 相差 0.122 ns，但时钟/包装不同 | ⏸记录（不判总账） | 结论只引用事实，标明 `mmcm_clkout0` vs `clk_core` | `run-summary.tsv`、045 报告头 |
| F5 038 summary 报告无时钟列，不能把跨域记 0 | ✅已修 | `cross_count` 在无时钟信息时输出 null | `family-038-B.tsv` 的 cross 列为空 |
| F6 注入需同时证明解析与断言可达 FAIL | ✅已验 | `run.sh inject` 在独立 `work/inj-evroot` 把 041 目的 `qData/CE` 改为 `asyncIntrMask/S`，再 `cp`+md5 还原 | baseline 0 / injected 1 / restored 0 |

### 第 1 轮 reviewer 验收（2026-12-07）

**重跑（全部本人实跑，rc 为本人所取）**
1. 仓库根执行运行期证据目录 `m21-chipyard-018/` 内 `run.sh all` ⇒ **rc=0**（65 CHECK 全 PASS / 0 FAIL，12 个 run 各 paths=100、family sum=100）；同目录 `run.sh inject` ⇒ **rc=0**（baseline rc=0 / injected rc=1 / restored rc=0）。
2. 主工作树 cwd 执行同一 `run.sh all` ⇒ `refusing to run in the main worktree` **rc=2**；非 git 目录执行 ⇒ `run.sh: not a git tree` **rc=2**。
3. 族表直读（045 `top100-full.rpt` 本人按 Destination 重数 100 条）：`pfBeatV` 52（`_0` 35 + `_1` 17）、`memData` 22、`nextBeatHigh` 17、`qBeat` 6、`state` 3（含 `state_reg[0]_rep`）＝100；逐块核 worst：memData −0.960 / 10.648 ns（2.415/8.233、25 级、CARRY4=2）、pfBeatV −0.905（1.650/9.036、23 级、CARRY4=2）、nextBeatHigh −0.836、qBeat −0.827、state −0.769（1.917/8.561、24 级、CARRY4=4）——与任务书表逐格一致；源族现场重算 `qHead×22`、`gewu/curCfx_reg[4]×52/17/6/3` 一致。
4. WNS/TNS/failing：045-100 `-0.960 / -494.820 / 1279`、045-50 `2.498 / 0.000 / 0`；`vivado_*.EXIT`=0、`FLOW_OK freq=100` 与 `freq=50`；两档 Path Group `mmcm_clkout0`、跨域 0；045 `directives synth=default place=AltSpreadLogic_high route=Default`。
5. 对照核：`qData/R` 53、`qData·qBeat CE` 7、`nextBeatReg` 40/12、`entryPrev*` 25、`curCfx` 6 在 045 均为 `-`；`pfBeatV/CE` 039=5 → 041=8 → 045=52；038-B `Command: place_design`（无 directive）＝Default，039/041/045 `placer ... 'AltSpreadLogic_high'`；039 `clk_core` vs 045 `mmcm_clkout0`（`dut/` 包装）——均与任务书一致。
6. **独立注入（临时树，共享证据未碰）**：把 4 份 045 报告复制到运行期临时 evroot ⇒ baseline **rc=0**；改 045-100 首条 `Destination …/memData_reg[31]/D` 为 `…/nextBeatReg_reg[42]/D` ⇒ **rc=1**，唯一 FAIL `CHECK 045-100 nextBeat gone actual=1`；`cp`+md5 还原（`fb66fd63…` 前后相等）⇒ **rc=0**；共享报告 md5 仍 `fb66fd63…`。
7. 041 事实（只记录，不据以改 041）：041 `collected/100` 按 Destination 重数 `entryPrev*` **25**（CfxR 14 + MaskR 11）、`curCfx` 6，而 `asyncIntrMask/trapNum/syncNum/frame/cause/escape/entryVector/prevIntrMask` 全 0 ⇒ 044 坑① 属实；041 完成区「入口族…全部消失，仅余 entry:mode-cfx/D 6」未列 entryPrev* 25，确有出入。

**约束核验**：改动仅任务书 1 文件（`git status -uall` 只此一项，主树干净）、无 RTL、未提交 git ✓；任务书无具体 `.work` 目录引用、无宿主绝对路径 ✓（`make check-knowledge-refs` rc=0）；完成区 7 行 ≤30 ✓；只读、未重跑综合、未接板 ✓；证据脚本按 cwd 推根、主树/非 git 均 rc=2 ✓；注入 `cp`+md5、未用 git 还原 ✓。

**发现（不阻断，交 architect）**：① `check.py`「candidates sorted by count」与 `analyze.py` 排序同源（自洽检查，偏弱）；② 5 族条数/worst 未写进断言，靠本轮直读补核（已核全）；③ 自带注入只覆盖 `041-100 entry core gone` 一条 FAIL 路径，已由本人独立注入补证 045 断言可达 FAIL；④ 任务书 `档位：大改（复核 ≤60 min）` 为派单前既有字段，与本轮「小改 ≤20 min」派单口径不同（非 engineer 本轮改动）。

**判决：Accepted**（验收 1–4 与上述 1–7 项重跑在本人执行下全部通过，约束无违反；发现①–④记为 finding 交 architect）
