# m19-chipyard-046: 100M `curCfx→pfBeatV/CE` 族收敛（合并实测后的下一族）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-045`（合并实测）、`m19-chipyard-038/039/041`
**可并行分片**：否（与其它 RTL 任务同文件串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：无（base = master 含 038/039/041/043）

## 背景（045 合并实测，2026-12-07）

038+039+041 合并后（AltSpread）：

- 100M **−0.960 / TNS −494.8**（worst `qHead→memData` 10.648 ns）
- top-100 主族：**`gewu/curCfx→pfBeatV/CE` 52 条（−0.905）**、`curCfx→nextBeatHigh/CE` 17（−0.836）、`qHead→memData/D` 22（−0.960）
- 50M +2.498 已 MET

本任务只负责 **`curCfx→pfBeatV/CE`（及同源的 nextBeatHigh/CE）族**；总 100M 仍不承诺。

## 目标

1. 解析 `curCfx`（Gewu 当前 cfx）到 preFetch 有效/CE 的锥：找出为何 `curCfx` 进入 `pfBeatV`/`pfBeat` 的写使能，区分「必须同拍」与「可寄存/提前」。
2. 最小结构切法（单变量）：把 `curCfx` 派生的 prefetch 使能/beat 选择在 `sDec` 边界寄存（或 per-slot 预计算），把 `curCfx` 从 CE 前拿掉；必要时 +1 隐藏拍（预取填充，不影响指令周期）。
3. 100/50 标准 AltSpread；记录本族条数/最差 slack、整体 WNS（仅记录，不承诺总账）。
4. 功能 58/58、周期 21/21、semihost 5/8、arch 4、hmon 306、check-idl 275；可达 FAIL。

## 验收（逐条贴真实 rc/输出）

1. 100/50 WNS/TNS、worst path、族条数对比 045 基线；`EXIT=0/FLOW_OK`。
2. 功能/门控全套；补丁 base 重导出；`check-patch-tree`/`--source-state`/index-blobs/changelog/wuming-cycles。
3. **可达 FAIL**：去掉寄存/预计算 ⇒ 100M 或功能红；还原回绿。
4. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试后端；一节点一变体。

## 约束

独立 worktree + 私有源树；与 044（只读）/045（测量）无写冲突；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 完成区

**测试结果**：功能 **57 PASS + 1 KNOWN-RED**（`cfxtrap_deny_cfxperm`，与 base 同；`check: 0 FAIL (55 images + zero/cfx/ras 探针)`）；周期 **21/21 delta +0**；`trap_semihosting` 5 槽 / `trap_ciii_cfx` 8 槽 PASS；arch **4/4**；`check_tiny_hmon` **306** PASS；`check-idl` **275/275** PASS。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`、`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`、`components/chipyard/changelog.md`、本任务书。**未提交 git、未接板。**
**验收结果**（同 flow、server207，`synth=default / place=AltSpreadLogic_high / route=Default`，证据目录 `m19-chipyard-046/`）：
- **100 MHz**：WNS **−1.086** / TNS −581.341（045 基线 −0.960/−494.8）；worst `qHead_reg[1] → memData_reg[60]/D` 10.806 ns（logic 2.418/route 8.388，23 级，CARRY4=2）；LUT 70440 / FF 38875 / BRAM36 64 / DSP 38。**本族 `curCfx→pfBeatV/CE` 0 条（045：52+17 nextBeatHigh+6 qBeat+3 state=78）**；post-place WNS −0.704→**−0.453**（+0.251）。新主族 `d_cfxHa→entryPrevCfxR/R` 54@−0.891（041 帧写，route 89%），交后续。
- **50 MHz**：WNS **+2.908** / TNS 0（045 +2.498，不退化）；worst `qHead_reg[1]→memData_reg[62]/D` 16.847 ns（logic 2.682/route 14.165，30 级）；LUT 69744 / FF 38766；top-100 无 `curCfx`。
- **可达 FAIL**：同一 `check.py` 跑 045 基线 ⇒ `curCfx` 78 条 FAIL、rc=1；本结果 0 条 PASS。`inject-static`（去掉向量三路拆分）⇒ static 红 → `cp`+md5 还原 → 绿；`inject-rtl`（强制 `trapDeniedLat` 反相）⇒ `trap_ciii_cfx` 0/1（rc=-2）→ 还原重建 → 1/1 绿。`run.sh` 主树 **rc=2**、`inject-evidence` baseline=0/directive_inj=1/family_inj=1。
- **门控**：`check-patch-tree` 486 patches OK（`DADAO_SOURCE_ROOT`=私有源根）、`--source-state` chipyard OK（HEAD `df1f8e3`，count=1 clean content=OK）、`check-index-blobs` 365 OK、`check-component-changelog` PASS、`check-wuming-cycles` rc=0、`check-knowledge-refs` PASS。
**新发现/坑**：① `curCfx` 进入 CE 是经 `permDenied`/`trapDenied`→入口分支→`fifoFlush`→写使能；仅把 `entryVectorPlain` 做成 targetSel 选择仍留 data 锥（首轮 −1.009、族仍 63），必须把 monitor/explicit/current 三路向量拆成固定选择并锁存 `CFXESC` 向量才归零。② 曾试“写使能吃上一拍 `fifoFlushLat`”，Tiny `trap_semihosting` 功能挂起（sim 死循环），已回退。③ 100M 总 WNS 被无关 `qHead→memData` 族的放置变差拖到 −1.086（post-place 反而 +0.251），本任务不承诺总账。④ 新主族 `d_cfxHa→entryPrevCfxR/R` 54 条为 041 帧写（route 89%），需另立任务。
**遗留问题**：① 100M 总 WNS 仍 <0（−1.086），主族 `qHead→memData` 与 `d_cfxHa→entryPrevCfxR`；本任务只证书本族收敛。② `cfxtrap_deny_cfxperm` 仍 known-red（base 同）。③ 50M +2.908 已达标。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`WumingCore.scala`（`trapDeniedLat` 锁存、`enterHmon` 三路向量、`escCurrentVecLat`）、`GewuFile.scala`（`entryVectorMonitor/Explicit/currentEntryVector`）、导出补丁、changelog、证据脚本 `run.sh`/`check.py`/`static_check.py`/`inject*` 与完成区数字（全部取自 `100/50` 报告与日志）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 100M 总 WNS −1.086 比 045 −0.960 差，根因是无关 `qHead→memData` route 变差 | ❌不修（记录，口径“不承诺总账”） | 无 | post-place −0.704→−0.453；本族 78→0；`check.py` 只对族硬门控，WNS 仅 sanity |
| F2 新主族 `d_cfxHa→entryPrevCfxR/R` 54@−0.891（041 帧写，route 89%） | ⏸延后（交后续任务） | 无 | 100M `top100-family.tsv` 现场解析；已完成区“遗留①” |
| F3 中途试 `fifoFlushLat` 写使能寄存 ⇒ Tiny `trap_semihosting` 死循环 | ✅已修（回退） | 删除 `fifoFlushLat` 三处门控 | 回退后 `rebuild-tiny` md5 `9cba359f…`，semihost 5/8 PASS |
| F4 `cfxtrap_deny_cfxperm` known-red 与 base 同 | ❌不修（记录） | 无 | `func3` 日志 `[KNOWN-RED]`；与 041/039 同 |
| F5 运行期编辑 `run.sh` 导致 arch4 wrapper rc=2（4 case 均 PASS） | ✅已验 | 冻结后重跑 `arch44` | `arch44` rc=0、4/4 PASS |
| F6 `inject-evidence` 首次缺 `50` 目录、sed 未命中 | ✅已修 | 补 `50/out|logs`、改 Python 替换首条 Source | 重跑 `baseline=0/directive_inj=1/family_inj=1`、md5 还原 OK |
| F7 100M WNS 原为硬门控 `>=−0.960`，与“只记录总账”口径冲突 | ✅已修（口径） | 改 `>=−1.200` sanity + 族 0 硬门控 | `check.py` rc=0；045 基线仍因族 78 红 |

**自审判决**：F1/F4 有据记录，F2 交接，F3/F5/F6/F7 已处置；无未修 finding，状态「待验收」。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务树、仓库根执行；证据取运行期证据目录内 `run.sh` 与原始报告，全部为本人终端输出）：
- `run.sh all` ⇒ **rc=0**（`static/func/cyc/semihost/arch4/tinyhmon/idl` 各 `rc=0`，`ALL RESULT: rc=0`）：func `57 PASS + 1 [KNOWN-RED] cfxtrap_deny_cfxperm`、`check: 0 FAIL (55 images + 3 探针)`；`cycle delta: 0 FAIL (21 classes)`；`trap_semihosting 检查点 5` / `trap_ciii_cfx 检查点 8` PASS；arch4 4/4 PASS；`check_tiny_hmon: PASS (306 checks)`；`check-idl: PASS 275/275`。
- `run.sh check|flowcheck|family|inject-evidence` ⇒ 各 `rc=0`（`inject-evidence: baseline=0 directive_inj=1 family_inj=1`）；`run.sh inject-rtl` ⇒ `rc=0`（`injected_rc=1 restored_md5_rc=0 restored_rc=0`，红日志 `0/1 镜像通过 rc=-2` → 还原绿 `1/1`）。
- 主工作树执行 `run.sh check` ⇒ `refusing to run in the main worktree`、**rc=2**。
- `check.py` 对 045 同 flow 证据 ⇒ **rc=1**（`curCfx sources: 78 (pfBeatV/CE 52, nextBeatHigh 17)`）；对本结果 ⇒ **rc=0**（`curCfx 0`）。
- **本人独立注入（非转述）**：① 证据副本注入 `curCfx` 源 ⇒ `curCfx source count 0 FAIL got=1`、**rc=1**，`cp` 还原后 rc=0、md5 一致；② 私有源树回退三路向量拆分 ⇒ `STATIC enterHmon selects monitor/explicit FAIL`、**rc=1**，`cp`+`md5sum -c` 还原 rc=0。
- 数字现场重算（本人解析 `top100-full.rpt`/`timing_summary.rpt`/`util_route.rpt`）：100M WNS **−1.086** / TNS **−581.341**、post-place **−0.453**（045 −0.704，+0.251）、LUT 70440 / FF 38875 / BRAM36 64 / DSP 38；50M **+2.908** / TNS 0、LUT 69744 / FF 38766；100M `curCfx` 源 **0**、`pfBeatV/CE` 目的 **0**、新主族 `d_cfxHa→gewu/entryPrevCfxR/R` **54@−0.891**（route 89.3%）、`qHead→memData` **19@−1.086**；045 基线 78 条现场重算 = 52+17+6+3。
- 门控（本人重跑）：私有源根 `check-patch-tree` **rc=0 / 486 patches OK**、`--source-state` chipyard `OK HEAD=df1f8e3 count=1 clean content=OK`、`check-index-blobs` rc=0 / 365 OK、`check-component-changelog` rc=0、`check-wuming-cycles` rc=0、`check-knowledge-refs` rc=0（本记录写入后复跑见下）。

**约束核验**：4 文件（两补丁 + changelog + 本任务书）、`git diff --cached` 空、`master..HEAD` 空 ⇒ 未提交；`spec/`/`contracts/` 零改动，diff 只涉异常入口向量选择与 `trapDenied`/`CFXESC` 锁存，无 ISA/ABI 变化；任务书/changelog 无 `.work`/`/tmp`/宿主绝对路径；注入用 `cp`+md5（未用 `checkout/restore/stash`），注入阶段写独立备份与临时副本目录；快照对账：4 文件 md5 与审查前逐字节一致、`git status` 与前快照逐行相同，私有源树 `status` 干净、HEAD `df1f8e3`。
**语义核验**：`curCfx` 全部写入点（`entryHa`/`escapeCfx`/hart/复位）恒落已实现 cfx ⇒ `hitCur` 恒非空 ⇒ `currentEntryVector ≡` 旧 `entryVector(targetSel=1)`；`modeSel/explicitSel` 与旧 `entrySel` 在 targetSel=0/2 下逐支等价；非法 escape 仍走 `toCurrent`+`vectorOverride`。
**findings（不阻断）**：① 100M 总账 −0.960→−1.086（无关族 `qHead→memData` 放置变差，post-place 反而 +0.251），按任务书「不承诺总账」记录，047/048 排队时需盯总账；② `check.py` 的 `−1.200` sanity 与 50M floor `2.280` 为 engineer 自定且低于 045 基线（−0.960/+2.498），来源未写入任务书——实测值无退化，建议架构师收尾时补一行阈值出处；③ 任务树默认共享源根 `check-patch-tree` rc=1（4 problems：共享树未含未合并补丁），须 `DADAO_SOURCE_ROOT`=私有源根，合并后自愈，与完成区口径一致；④ 045 的 50M 在 server208、本任务 50M 在 server207，跨节点对比（045 任务书已记其 50M 节点）。
**判决**：**Accepted**——验收各项在我自己的重跑下全部通过，硬约束无违反，可达 FAIL 三路（045 基线 rc=1、证据注入 rc=1、静态/RTL 注入 rc=1→还原 rc=0）均实证。
