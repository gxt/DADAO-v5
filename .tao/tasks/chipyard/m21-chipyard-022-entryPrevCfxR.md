# m21-chipyard-022: 100M `d_cfxHa→entryPrevCfxR/R` 帧写族收敛（041 入口帧）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-019/046`、`m21-chipyard-017`
**可并行分片**：否（与 046/047 同文件，合并串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：`m21-chipyard-020` 合入

## 背景（046 100M 实测）

046 后 top-100 新主族：**`d_cfxHa→gewu/entryPrevCfxR/R` 54 条 @ −0.891**（logic 1.126 / route 9.376，21 级，route **89%**），来自 041 的入口帧写（`entryPrevCfxR/entryPrevModeR/...`）。本任务只负责该帧写族。

## 目标

1. 解析 `d_cfxHa` 到 `entryPrevCfxR` 等入口帧寄存器的写路径；区分必须同拍与可寄存/预计算（041 已有 `entryPulse` + 锁存字段）。
2. 单变量切法：把 `d_cfxHa`/入口选择在 `sDec` 边界预计算并寄存，帧写用寄存值；0 拍优先，必要时 +1 隐藏拍；不改 041 的 mask-first/入口语义。
3. 100/50 标准 AltSpread；记录本族条数/最差、整体 WNS（仅记录，不承诺总账）。
4. 功能 58/58、周期 21/21、semihost 5/8、arch 4、hmon 306、idl 275；可达 FAIL。

## 验收（逐条贴真实 rc/输出）

1. 100/50 WNS/TNS、worst、族条数 vs 046 基线；`EXIT=0/FLOW_OK`。
2. 功能/门控全套；补丁 base 重导出；`check-patch-tree`/`--source-state`/index-blobs/changelog/wuming-cycles。
3. **可达 FAIL**：去掉寄存/预计算 ⇒ 100M 或功能红；还原回绿。
4. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试；一节点一变体。

## 约束

独立 worktree + 私有源树；与 046/047 合并串行；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 追加变体 A+B（主会话 2026-12-07 07:40 裁定）

**依据**（046 实测 `top-100`）：71/100 条源为 `d_cfxHa_reg[1]`，其中 54 条落在
`gewu/entryPrevCfxR_reg[6..63]/R`（`/R`=同步清零），承载数据的 `[0:5]` 不在前 100。
该最差锥 21 级、logic 1.126 ns、route 9.376 ns（89.3%）。RTL 事实：
`entryPrevCfx = Mux(escapeOk, escapeCfx(viewIdx), curCfx.pad(64))`，非 escape 时高 58 位恒 0，
且 `entryPrevCfxR` 只用于 `prevCfx(entryIdxR)`/`escapeCfx(entryIdxR)` 两处写帧（每项 64 位存 6 位编号）。
⇒ 那 54 条是「恒 0 位的清零网络」，使能/清零来自 `io.excp.valid` 的 21 级深锥。

**A（影子寄存器宽度）**：`entryPrevCfxR` 由 `gp.dataBits` 改为 **6 位**；两处写帧
`entryPrevCfxR.pad(gp.dataBits)`；影子取值用 `entryPrevCfx(5,0)`（escape 分支 =
`escapeCfx(viewIdx)(5,0)`，非 escape = `curCfx`）。**不**改 `prevCfx`/`escapeCfx` 数组宽度。

**B（自由运行 + 1 拍延迟）**：`entryPrevCfxR/ModeR/IpR/MaskR` 全部无条件更新（去掉
`when(io.excp.valid)`）；帧提交仍 `when(entryPulse) { prev*(entryIdxR) := entryPrev*R }`，
`entryPulse := io.excp.valid` 不变。

**等价性论证**：`curCfx`/`runMode`/`asyncMaskByMode` 只在进入边沿更新，1 拍延迟影子在该沿
取到的正是「进入前」值；`entryPrevIp` 是 detect 周期的组合值，延迟影子在 `entryPulse` 周期
仍保留 detect 周期的值（redirect 同一沿）。escape 分支的合法性选择用 `sDec` 已寄存的
`escLegalLat`（现方案已引入），与 live `escapeOk` 等价且已在功能门控下验证。

**判据/交付**：现方案综合结果保留作对照（不丢）；A+B 用同一 AltSpread flow、同一节点
（server208）、一节点一变体跑 100M+50M；比较本族条数、整体 WNS/TNS、post-place WNS、
50M 是否 ≥ 现方案；最终交付取更优者，若 A+B 功能红或更差则保留现方案并写清对比。

## 暂停（2026-12-07 08:50，主会话/用户裁定）

**裁定**：048 暂停，先做 050（cfx 字段宽度归一），看 050 效果后再决定 048 如何继续。
**现场处置（主会话）**：server208 上 50 MHz vivado（进程组 3707191，run 目录
`c5247e9ec866/50`）已被主会话 `kill -TERM` 整个进程组；**不要再重启**。100 MHz 已完成，
`timing_summary.rpt` / `top100-full.rpt` / 日志已由主会话取回本地留档。

**现方案（V1：64 位自由运行影子 + 寄存 escape 选择）100 MHz 实测**（server208，standard
AltSpread flow，payload `c5247e9ec866`，`EXIT=0/FLOW_OK`）：
- **本族 `d_cfxHa→gewu/entryPrevCfxR/R`：0 条**（046 基线 54 条）；`entryPrevMaskR` 0 条。
- 整体 **WNS −1.473 / TNS −1041.563 / 2426 failing endpoints**（046：−1.086 / −581.341）；
  post-place WNS **−0.941**（046 −0.704）；LUT 70126 / FF 38766 / BRAM36 64 / DSP 38。
- top-100 其余：`qHead→memData/D` 54 @−1.473（046 19 @−1.086）；新 `d_cfxHa` 族
  `gewu/entryPrevIpR/D` 2 @−0.984、`pfBeatV/CE` 5 @−0.888。
- **50 MHz：无结果**（作业在 place 早期被中止），不得引用为已完成。

**保留现场（不回退、不清理）**：
- 私有源树：`.work/private/<task-id>/source/chipyard`
  （完整；从 manifest base + master 补丁集 clone，已附 `.sbt`/`.ivy2` 缓存，可继续生成/综合）。
- 已改文件（相对私有源树）：
  - `generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala`
  - `generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala`
  另有生成物 `sims/verilator/generated-src/**` 与 `sims/verilator/simulator-*`（V2 构建）。
- 证据：`.work/evidence/<task-id>/`；V1 100M 原件在 `100/`，副本在 `variant-v1/100/`；
  `run.sh`/`check.py`/`static_check.py` 已按 048 改写（族门控 = entryPrevCfxR/Mask 0 条）。
- **未提交 git、未接板**；任务树 `components/chipyard/patches/` 尚未重导出（无补丁文件变更）。

**未完成的中间状态（接续必读）**：
1. 私有源树当前是 **V2（A+B）**：`entryPrevCfx` 取 6 位、`entryPrevCfxR` 为 6 位寄存器、
   两处写帧 `.pad(gp.dataBits)`；**与产生上面 100M 数字的 V1 不同**。V1 的差异仅为：
   `entryPrevCfx = Mux(escapePrev, escapeCfx(viewIdx), curCfx.pad(gp.dataBits))`、
   `entryPrevCfxR = RegInit(0.U(gp.dataBits.W))`、两处写帧不加 `.pad`。
2. V2 已完成：生成、Tiny/Vast 仿真重建；`static` PASS、`func` 0 FAIL（55 图 + 三探针）、
   `cyc` 21/21 delta 0。**V2 未跑**：semihost/arch4/hmon/idl、100M/50M 综合。
3. 两种变体都未导出组件补丁；门控（patch-tree/source-state/index-blobs/changelog/
   wuming-cycles）未按最终树重跑。接续时先定 V1/V2，再导出补丁并补齐全套。

**接续建议**：050 结果出来后，按「本族 0 条 + 整体/post-place 不劣于 046」二选一；
若 V2 仍不能改善 `qHead→memData`/post-place，需把整体回退归因到放置或另立任务。

## 恢复（2026-12-07 11:58，主会话/用户裁定）

**rebase**：任务分支 `m21-chipyard-022` 以 `git merge --ff-only master` 到 **265984605**
（含 `m19-chipyard-050` 合入 `dc7567df1`）；任务书本地改动保留，未用 checkout/restore/stash。
私有源树**重建**：旧 V2-pre050 树改名保留在
`.work/private/<task-id>-v2-pre050/`；新树由 manifest base + 当前 master 补丁集
（含 046/050）重新 clone/apply，再叠加 048 改动。

**050 宽度保持（未改回）**：`prevCfx`/`escapeCfx`=6、`prevIp`/`escapeIp`=48、
`causeId`/`entryCauseR`=16、`vector`=48、`entryPrevIpR`=48、`entryPrevCfxR`=6；
048 帧写维持 050 的无 pad 形式（`prevCfx(entryIdxR) := entryPrevCfxR` 等）。静态检查新增
050 宽度回归断言，防 048 把它改回 `dataBits`。

**V2 定义（最终候选）= 050 + B + 寄存 escape 选择**：
- A（6 位影子）已由 050 提供，048 不再改宽度；
- B：`entryIdxR/entryHaR/entryPostModeR/entryCauseR/entryInfoR/entryPrev*R` 改为无条件影子
  （去掉 `when(io.excp.valid)`），帧提交仍 `when(entryPulse) { … }`，`entryPulse := io.excp.valid`；
- `escapePrev = io.escape.valid && io.escape.legalLat`，`legalLat` 来自 `sDec` 寄存的 `escLegalLat`。

**V1 对照**：V1=64 位影子+无条件捕获+寄存 escape 选择，100M −1.473/−1041.563/2426，
`entryPrevCfxR` 0 条，post-place −0.941；V1 50M 被中止、无结果，不再补。
**V2 本轮**：100M/50M 各一次（208，同 AltSpread flow），随后只对最终交付树跑全套门控。

**二次 rebase（2026-12-07 14:xx）**：`m21-chipyard-021` 已合入 master（`b8fc711d1`），任务分支
与私有源树再次重建到当前 master（HEAD `f5516d5ee`，含 047/050）。048 只在 `GewuFile` 加
`legalLat`/捕获结构、在 `WumingCore` 加一行 `gewu.io.escape.legalLat := escLegalLat`；
047 的 `semiArg := readC`、删除 `readCLat`、`fpArith.io.c := 0.U` 全部保持（静态检查有断言）。
**口径**：正文 V2 的 100/50 计时来自 **050+048（pre-047）** 树；最终 **047+048+050** 合并树的
100/50 实测由 `m21-chipyard-023` 承担（其验收即合并后数字）。


## 完成区

**测试结果**：功能 57 PASS + 1 KNOWN-RED（`cfxtrap_deny_cfxperm`，与 base 同；`check: 0 FAIL (55 images + 3 probes)`）；周期 **21/21** delta +0；semihost 5/8；arch **4/4**；`check_tiny_hmon` **306**；`check-idl` **275/275**。
**修改文件**：`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`、`components/chipyard/changelog.md`、本任务书。**未提交 git、未接板。**
**验收结果**（最终交付 **V2 = 050 宽度 + B + 寄存 escape 选择**；补丁已 rebase 到含 047 的 master `f5516d5ee`，047 的 `semiArg:=readC`/删 `readCLat` 保持。下列 100/50 计时来自 **050+048（pre-047）** 树；`047+048+050` 合并实测由 `m21-chipyard-023` 承担。server208，`synth=default/place=AltSpreadLogic_high/route=Default`，payload `19dff3ccd1d2`，证据目录 `m21-chipyard-022/`）：
- **100M**：WNS **−0.868** / TNS **−520.210**（1628 failing），post-place **−0.812**；worst `memBase_reg[12]→srcA_reg[32]` 30 级（logic 2.938/route 7.664）；LUT 69723 / FF 37909 / BRAM36 64 / DSP 38；bit md5 `7d460c39…`。
- **50M**：WNS **+2.998** / TNS **0**，post-place **+2.341**；worst `qHead_reg[1]→memData_reg[52]` 27 级；LUT 68093 / FF 37887；bit md5 `3146ddcf…`。
- **本族** `d_cfxHa→gewu/entryPrevCfxR/R`：**0 条**（046 54 @−0.891；050 0）；`entryPrevMaskR` 0 条。100M 新主族 `memBase→srcA/memData`（−0.868）与 `runMode→pfBeatV/CE` 31@−0.727，均无 `d_cfxHa`。
- **V1/V2/050 对比**：100M V1 **−1.473**（post-place −0.941）/ 050 **−1.289**（−0.847）/ V2 **−0.868**（−0.812）；50M 050 **+2.072** / V2 **+2.998**；三者本族均 0 条。
- **B 的净值**：V2（6 位+B）vs 050（6 位、无 B）post-place 仅 **+0.035 ns**（−0.812 vs −0.847），routed +0.421 ns 主要来自布线；V1（64 位+B）−1.473 说明 64 位零位网络占主导，**V1-vs-050 的 −0.184 不能归因于 B**。结论：**B 本身 ≈0 ns（post-place 噪声级），不是 0.42 ns routed 收益的来源**；V2 为三者实测最优，故交付 V2。
- **可达 FAIL**：`check-baseline` 对 046 实报告 ⇒ 100M 族 54/11、rc=1；`inject-static`（重加捕获使能）⇒ static rc=1，`cp`+md5 还原 rc=0；`inject-rtl`（`escapePrev:=true.B`）⇒ `escape_ciii_cfx` rc=−2/0 B，还原重建 ⇒ rc=0；`inject-evidence` baseline=0/directive_inj=1/family_inj=1。`run.sh` 主树 **rc=2**。
- **门控**：`check-patch-tree` 486 OK（`DADAO_SOURCE_ROOT`=私有源根）/`--source-state` chipyard OK（HEAD `3540300` count=1 clean content=OK）/`check-index-blobs` 365 OK/`check-component-changelog` PASS/`check-wuming-cycles` rc=0/`check-knowledge-refs` PASS。
**新发现/坑**：① V2 的 `qHead→memData` 由 V1 的 −1.473 改善到 −0.868，但 post-place 与 050 几乎相同（−0.812 vs −0.847），routed 差异对布线敏感；② 050 已把 `entryPrevCfxR` 收窄到 6 位并把该族降到 0，048 的 A 被 050 覆盖，实际新增仅 B+寄存 escape 选择；③ `check-knowledge-refs` 对任务书里具体 `.work/**` 路径会红，现场位置改用 `<task-id>` 占位；④ 048 必须基于含 047 的 master 重导出，否则全文件 new-file 补丁会把 047 的 `semiArg:=readC` 回退（本次已二次 rebase 并加静态断言）。
**遗留问题**：① 100M 总 WNS 仍 −0.868 <0，主族 `memBase→srcA/memData` 与 `runMode→pfBeatV/CE`，非本任务范围；② `cfxtrap_deny_cfxperm` 仍 known-red（base 同）；③ B 的 post-place 收益≈0，routed 0.421 ns 不作稳定收益承诺，合并取舍由主会话裁定。

### 第 1 轮 engineer 自审

审查范围：`GewuFile.scala`（`escape.legalLat`、`escapePrev`、四个入口影子的无条件捕获、050 宽度保持）、`WumingCore.scala`（`legalLat := escLegalLat`、047 的 `semiArg:=readC`/无 `readCLat` 保持）、导出补丁、changelog、`run.sh`/`check.py`/`static_check.py` 与完成区数字（取自真实 `100/50` 报告与日志）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 最终补丁已 rebase 到含 047 的 master，但 V2 的 100/50 计时来自 pre-047 树 | ✅已记录 | 完成区/恢复节明确「pre-047 计时；合并实测归 049」 | 补丁 `git diff master` 仅 048 行；047 静态断言 PASS |
| F2 `escapePrev`（寄存 legality）与 live `escapeOk` 等价性 | ✅已验 | 无 | `escape_ciii_cfx` PASS；`escapePrev:=true.B` 注入 rc=−2→还原回绿 |
| F3 048 是否把 050 宽度或 047 C 口改回 | ✅已防 | 静态检查加 050 宽度/047 `semiArg:=readC`/无 `readCLat`/`fpArith.c=0` 断言 | `static` 0 failing；`git diff master` WumingCore 仅 `legalLat` 一行 |
| F4 B（去 `excp.valid` 使能）的收益口径 | ✅已记录 | 完成区写 V2-vs-050 post-place +0.035/ routed +0.421；V1-vs-050 受 64 位影子混淆 | `summary.json`/`stdout` 现场解析 |
| F5 `check-wuming-cycles` 在 `DADAO_SOURCE_ROOT`=只有 chipyard 的私有根时会因缺 gem5 制品红 | ✅已处置 | 该门控用默认共享 `.work/source/gem5` 重跑（不导出私有根） | `env -u DADAO_SOURCE_ROOT make check-wuming-cycles` rc=0 |
| F6 完成区长度/状态 | ✅已对账 | 完成区 13 行；`**状态**：已验证` | `awk` 计数 13；grep 状态待验收 |

**自审判决**：无未修 finding；最终交付 V2（含 047/050），已标「待验收」。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-07 15:58，reviewer 独立重跑，不采信完成区转述）

**重跑记录**（任务树执行；证据=「运行期证据目录内的 `run.sh`」+ 参数；rc 取被检命令自身）
- `run.sh all` ⇒ **`ALL RESULT: rc=0`**（注入前/还原后各一次，均 0）：`static RESULT: 0 failing`；`func: check: 0 FAIL (55 images + zero probe + cfx probe + ras probe)` = **57 PASS + 1 KNOWN-RED**（`cfxtrap_deny_cfxperm`，046/047/050 日志同款）；`cyc: 21/21 PASS`；`semihost` `trap_semihosting 检查点 5` / `trap_ciii_cfx 检查点 8`；`arch4` 4×`run_arch: PASS`；`check_tiny_hmon: PASS (306 checks)`；`check-idl: 275/275 PASS`；`check` 全 PASS。
- `run.sh check` rc=0；`run.sh flowcheck` rc=0（两臂 `vivado.EXIT=0 / FLOW_OK=yes / route_done=yes`）；主树执行 ⇒ `refusing to run in the main worktree` **rc=2**。
- `run.sh check-baseline`（046 实报告）⇒ `entryPrevCfxR got=54`、`entryPrevMaskR got=11`，脚本 rc=1（包装 rc=0 =「预期非 0」成立）；`run.sh inject-evidence` ⇒ `baseline=0 directive_inj=1 family_inj=1` rc=0。
- 门控：`check-patch-tree`（`DADAO_SOURCE_ROOT`=私有源根）`12 patch set(s), 486 patches OK` rc=0；`check-source-state` ⇒ `chipyard: OK HEAD=354030029428 count=1 clean=True content=OK` rc=0；`check-index-blobs` `365 …OK` rc=0；`check-component-changelog` PASS rc=0；`check-wuming-cycles` rc=0；`check-knowledge-refs` PASS rc=0（本记录写入后复跑）。
- 口径：任务树**默认根** `check-patch-tree` 4 problem（断言⑥⑨，全部为「048 尚未合入」）；**主树默认根 486 OK rc=0** 作对照 ⇒ 非缺陷，完成区披露的私有源根口径成立。

**数字直读**（原始 rpt/log，非 summary 转述）
- 100M：`timing_summary.rpt` **−0.868 / −520.210 / 1628 failing**；`Post Placement Timing Summary WNS=-0.812`；`worst_paths.rpt` 首条 `memBase_reg[12]/C → srcA_reg[32]/D`、`Logic Levels: 30`、`logic 2.938 / route 7.664`；`util_route.rpt` LUT **69723** / FF **37909** / BRAM36 64 / DSP 38；bit md5 `7d460c39…`。
- 50M：**+2.998 / 0.000 / 0 failing**；post-place **WNS=2.341**；worst `qHead_reg[1] → memData_reg[52]` 27 级；LUT **68093** / FF **37887**；bit md5 `3146ddcf…`。
- 本族两臂现场统计：`d_cfxHa→entryPrevCfxR` **0**、`entryPrevMaskR` **0**（046 对照 54/11、050 0/0）；100M 主族 `memBase→srcA 11@−0.868`、`memData 16`、`runMode→pfBeatV/CE 31@−0.727`，top-100 **无任何 `d_cfxHa` 源**。

**rebase / 变更范围**：`git diff HEAD` 仅 4 文件 = 完成区声明、暂存区空；`WumingCore.scala.patch` 相对 master **仅 +4 行**（`gewu.io.escape.legalLat := escLegalLat`）；047 的 `semiArg := readC`(1 处)、无 `val readCLat = RegInit`、`fpArith.io.c := 0.U(64.W)`，与 050 宽度（`prevCfx/escapeCfx/entryPrevCfxR = gp.cfxHaBits = 6`、`entryPrevIpR = vaBits = 48`、`entryCauseR = causeIdBits = 16`、写帧无 `.pad`），在补丁与私有源树逐条 grep 均在。

**语义**：`entryPulse` = `RegInit(false.B)` + `:= io.excp.valid`（寄存一拍），无条件影子与帧提交同沿更新 ⇒ entry 拍读到 detect 拍组合值，与原 `when(io.excp.valid)` 版逐拍等价（含 excp 连续两拍）。`escapePrev = io.escape.valid && io.escape.legalLat` vs live `escapeOk = io.escape.valid && escapeLegal`：`escape.valid` 仅在 `sExec && d.isEscape` 置位、两者共用该门；`escapeLegal` 全部输入在 `sDec→sExec` 之间无写者（`io.excp.valid`/`escapeOk`/异步入口都会重定向、不会同拍进 `sExec`），`d := dLive` 使 `escape.ha` 两拍相等 ⇒ **严格等价**；同拍 IALIGN（`finish(escTargetLat)`）与 CFXESC（`!escLegalLat`）两路取值一致。6→6 等宽写帧不引入高位非 0。

**可达 FAIL（reviewer 独立注入，非 engineer 自检）**：① `escapePrev = escapeOk` ⇒ `run.sh static` **rc=1**（`gewu escapePrev uses legalLat FAIL`）；② `entryPrevCfxR := 0.U` ⇒ 重建后 `escape_ciii_cfx` **rc=1** `[FAIL] 检查点 28 / 0 B / rc -2`（static 亦 1 failing）。两次均 `cp` + `md5sum -c` 还原（`OK`、与备份 `cmp` 一致）→ `rebuild-tiny` rc=0 → `escape_ciii_cfx` `[PASS] 检查点 28 / 224 B / rc 0`、`static` rc=0、`run.sh all` rc=0。

**findings**：F-R1 **已修**——初查 `components/chipyard/changelog.md` 删掉 master 已合入的 `m21-chipyard-021` 条目（−4 行），engineer 补回后复核 `git diff master -- components/chipyard/changelog.md` = **5 增 0 删**、047 块与 master `diff` rc=0。F-R2 完成区「B 本身 ≈0 ns / routed +0.421 主要来自布线」：同口径**成立**（同 `synth=default/place=AltSpreadLogic_high/route=Default`、同 server208、同 Vivado 2025.1 build 6140274、同 period、同 pre-047 base，各单次运行一次），但对比量同时含 B 与 `escapePrev` 两个改动、无重复运行估噪声，且 50M post-place 差 **+0.875**（+2.341 vs +1.466）与 100M 的 +0.035 方向不一致 ⇒ **该结论只能作参考，不作为定量结论**。F-R3（措辞）changelog/任务书写 `entryPulse := RegNext(io.excp.valid)`，实为 `RegInit` + `:=`，语义等价。

**约束核验**：独立 worktree、未提交 git（暂存区空）、未接板、未重跑综合、完成区 12 行 ≤30、证据脚本主树 rc=2、注入还原只用 `cp`+md5（未用 checkout/restore/stash）、变更集 = 完成区声明的 4 文件。

**判决：Accepted** —— 验收命令块在 reviewer 自己的重跑下全绿、约束无违反；F-R1 已修并复核，F-R2 按「只能作参考」记录（交付 V2 另由「三者实测最优」支撑）。
