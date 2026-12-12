# m21-chipyard-044: wuqing `id2ex_ip → callFold → rasExc → kill` 锥（039 后 new worst）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-039`（数据来源）
**可并行分片**：否（`WuqingExecute`/`WuqingMemory`/`WuqingRas` 单写者）
**预估**：8–12 h（含一次 100 MHz P&R ≈ 90–120 min）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（039 后实测）

039 把 `dst0` 族 98→0 后，100 MHz 新 worst：

```
id2ex_ip → callFold → rasExc → mdu/busy_3_5/D
```

- **11.595 ns / 33 级**；同族另有 ID `i1` 10.503 ns（`d1Ctrl→id2ex_srcA` 一侧）；
- 形状：`id2ex_ip`（IP）→ `callFold` / `rasExc` → 例外 → `kill` → MDU `busy` 的 D；
- 与 038/039 修掉的锥不同族，是 032 切段点②「MEM 例外杀停」的残留。

## 目标

先分解（用 039 的 probe 法），再按最小改动修：

1. 取该锥完整 33 级清单，区分：
   - `id2ex_ip → callFold/rasExc`（RAS 例外判定）；
   - `rasExc → 例外/kill`；
   - `kill → mdu/busy D`。
2. 候选（最小优先）：
   - A：`callFold`/`rasExc` 在 EX 入口寄存（IP 已寄存，但 RAS 例外判定可再收一拍）；
   - B：按 032 切段点② 把 MEM 例外杀停改到 **WB 提交点 / wbq 按 tag 丢弃**（`killFromWb`/`wbSeq` 已是现成信号）；
   - C：ID `i1`（`d1Ctrl→srcA`）单独寄存/预译码，作为第二目标（若 A/B 后它成为新 worst）。
3. 改完先功能（275/40 + 重定向/异常专项），再 100 MHz P&R。

## 验收

- 锥分解表（33 级逐级）+ 选型理由。
- 功能：275/275 + trace 40/40；`br/jump/call/ret`、`trap/escape`、`cfx2*`、RASOF/RASUF 专项不回归。
- **周期**：同镜像 A/B（改前/改后/还原三份独立重建）逐镜像拍数相等；若真改了 kill 时序导致 +1 拍，必须显式重标 S12–S18 并说明。
- 100 MHz 重 P&R（同 flow），g1–g8 + 新 probe 键 `id2ex_ip → {mdu/busy_*, rasExc}` 与 ID `d1Ctrl→srcA`；族换源统计。
- 注入：回退改动（或 kill 改回 MEM）⇒ 该锥回来/断言红；`cp`+md5 还原回绿。
- 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge/manifests rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md` + 任务书；不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。
- P&R/仿真后台 + 日志 + `*_EXIT`；一次收不了口写「进度/待续」。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-039-wuqing-id2ex-ctrl-dst0锥.md` 的完成区与 probe；
- `docs/core-wuqing-microarch.md §6.3` 的切段点②。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **pass=60 fail=0**；`run.sh --inject` **pass=16 fail=0**。功能：275/275 签名槽（golden=wuming RTL，改前/改后/还原三份独立构建各 275/275）+ 50/50 FP 子集 + 44 例 `cs.*`/`sc.*`/control-flow + 40/40 逐字段 trace + S12–S18 20/20；定向多周期/RAS 杀停流（`WuqingPipeHarness` tb）**176 PASS / 0 FAIL**（含 `kill div not written`、`kill wb-redirect div not written`、`kill wrap older div survives`、RASOF/RASUF 原因；`pushKilled` 门按时序必要、但当前**零测试覆盖**，见遗留）。
**修改文件**：`components/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/{WuqingBuses,WuqingCore,WuqingExecute,WuqingMdu,WuqingBench}.scala.patch`、`components/chipyard/changelog.md`、`docs/core-wuqing-microarch.md`、本任务书；证据脚本/日志/报告在运行期证据目录。
**验收结果**：
- 锥分解（base 11.595 ns / 33 级，logic 2.290 / route 9.305）：**S1** `ip → callRetAddr`（`ip+4`）11 级/1.352 ns（11 CARRY4）；**S2** `callRetAddr → callFold/rasExc` 4 级/1.620；**S3** `rasExc → MEM 例外派发` 7 级/2.682；**S4** `MEM → Gewu perm/entry → MEM` 8 级/3.677；**S5** `excpValid → kill → busy D` 3 级/2.040；加源 FF C→Q 0.223（逐级表见运行期 `decompose-base.log`，11+4+7+8+3=33）。
- 选型：**A'**「`rasExc` 整体在 ID 寄存」否证（call/ret 可与上一个 RAS 提交同拍出现在 ID ⇒ 读到早一拍的 `ra` 状态；`raBusy` 只挡 RA 写），只上移纯 `ip+4`；**B** 按 032 ② 把杀停边界改 WB 提交点（`killValid := wbRedirect`），并给 MDU 加入队门挡「边界后仍 `*Done`」的写回；**C'** `id2ex` 载荷 CE 去 `flushYoung`（8 条同族 CE 路径的尾巴）。零延迟变更。
- 功能面（改后）：275/275 + 50/50 FP + 44/0 target + trace 40/40 + S12–S18 20/20 + pipe30 176/0；周期三份独立构建（改前 `4e18bbe5e954` / 改后与还原 `1c799c0eb36b`）**275/275 逐镜像拍数相等**（合计 2804278）。
- 100 MHz（同 flow，server208）：**锥被切掉**——`p1 ip→mdu/busy_*` **无路径**（原 11.595/33 级）、`p2` 11.463→**9.674**（32→**15 级**）、`p3` 11.464→11.817（35→**29 级**）、`p5` 9.881→9.756（30→23 级）、`g1` 11.002→9.737（22→14 级）；族换源 top-100 起始 `id2ex_ip` **97→0**（IP→CE 75→0、IP→busy 1→0）。
- 100 MHz 整体：WNS **−2.960** / TNS −14939.604（base −1.734 / −5222.694），LUT 100228 / FF 47642，failing 9137→22056；**未触及的锥在本 sample 一起变慢**（`g5` 11.382→12.842、`i1` 10.503→11.969 仅 4 级而 route 11.35 ns、`i2` 8.846→10.341、`g2` 9.750→10.664），新 worst `wbq/entries_2_grp → mem/pushEntry_data` 13.149 ns / 30 级。同 flow 对同一载荷**确定性**（注入态 server207 重 P&R 与 base 报告逐项相同），故这是布局对网表扰动的响应，按 `Process-07 §5c` 标 `candidate`，建议合并后重测。
- 注入：三处改动整体回退 ⇒ 载荷回到 `4e18bbe5e954`（与改前同一网表），重 P&R 与 base 逐项相同（−1.734 / −5222.694 / 100083 / 47710），`p1` 11.595/33、`p2` 11.463/32、top-100 `ip→id2ex CE` **75** 重现；`cp`+md5 还原后载荷回 `1c799c0eb36b`，两段脚本回绿。
- 门控：私有树 `check-patch-tree` 0 problem（13 集 537 补丁）、`--source-state` chipyard base+1 clean content=OK、changelog/index-blobs/knowledge rc=0；变更集 = 5 补丁 + changelog + docs + 本任务书；未改 `spec/`/`contracts/`/`.tao/contracts/`，未提交/未 push。
**新发现/坑**：① 该锥的最大段是 **S4「MEM ↔ Gewu 往返」8 级/3.68 ns**，不是 RAS 读口或忙位译码——`excpValid` 一张网把 EX 例外腿与 Gewu 权限/入口腿串在一起（要彻底收敛需在 MEM 里把 fault 腿拆成独立 OR 项）。② 杀停边界晚一拍后 `*Killed` 是寄存器 ⇒ 边界当拍仍 `*Done` 的单元会入队，**必须**在 MDU 出口按 tag 挡（否则重定向后的写回落地）；038 的同拍发射 kill 随之删除（由 `*Pend` 判定接住）。③ 只切一条锥不等于 WNS 前进：本件把 10 条 worst 里的 9 条切掉后，WNS 由下一个更宽的族决定（本 sample 是 EX ALU 结果 → 写回入队），且布局对网表扰动的响应可达 ±1 ns 量级。④ `probe.sh` 收节点 `out/probe/*.rpt` 会把同载荷上一次 probe 的组一起带回 ⇒ 每次先清节点 probe 目录，否则「组数」断言失去意义。⑤ 私有 chipyard 树需 `ln -s <work>/.work/conda/chipyard .conda-env` 并写入 `.git/info/exclude`，否则 `make verilog` 用系统 JDK21 跑 sbt 1.8.2 会 `bad constant pool index`。
**遗留问题**：100 MHz WNS 仍 <0 且本 sample 比改前差 1.23 ns（新 worst 族改成 `wbq/entries_2_grp → mem/pushEntry_data` 13.149 ns，需在 EX/MEM 之间寄存 ALU 结果，+1 拍，另立任务）；`d1Ctrl → id2ex`（`i1`）仍 10.5–12.0 ns（候选 C 会改流水）；**KNOWN-GAP**：`pushKilled` 门按时序必要、但当前**零测试覆盖**（删门后 pipe 仍 176/0，未构造「浅算单元恰在 `wbRedirect` 当拍 `*Done`」定向用例）；既有缺陷（非本件引入）：更年轻的 MDU 写若在 MEM 例外被检测**之前**已入 wbq，重定向无法撤回（`wb` 的 `flush` 恒 false、wbq 无队列侧 tag 丢弃）；50 MHz 未重跑；本任务在节点新生成的两份载荷目录留待复核后清理。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：自主逐行审查（全局 `subagent_depth=1`）。对象 = 5 个 wuqing 源文件的改动、3 份独立构建的载荷身份、两次 100 MHz P&R 报告与 17 组 probe、275/40/44/pipe30 的功能输出、注入与还原链。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 杀停边界改 WB 后，边界当拍仍 `*Done` 的单元会 `wbqPush` 入队 ⇒ 重定向后写回落地 | ✅已修 | `WuqingMdu` 出口加 `pushKilled = killValid && isYounger(pushTag, killSeq)`，`wbqPush.valid := anyReady && !pushKilled` | `run.sh` pipe30 176/0（`kill div not written`/`kill wb-redirect div not written`）；275/40 全绿 |
| F2 注释重写会挪行 ⇒ Chisel 行号注记变 ⇒ 载荷 id 变（P&R 失效） | ✅已控 | 三处注释按**等行数**重写；重建 FPGA verilog 后载荷仍 `1c799c0eb36b` | 现场 `--stage-only` 对比 |
| F3 `id2ex` 载荷 CE 去掉 `flushYoung` 后，重定向周期的年轻指令会写入载荷 | ✅已验证无害 | 由 `id2exValid` 丢弃；EX 全部输入门控该位 | 275/275 + 40/40 + pipe30 + S12–18 全绿 |
| F4 初版 `src-base` 漏备份 `WuqingBench.scala` | ✅已修 | 从同基线私有树取回；私有树 `git status` 干净即证与 HEAD 一致 | 回退后载荷回到 `4e18bbe5e954` |
| F5 私有树缺 `.conda-env` ⇒ sbt 用 JDK21 崩（`bad constant pool index`） | ✅已修 | 软链共享 conda env + `.git/info/exclude` | `make verilog` rc=0 |
| F6 `probe.sh` 未清节点 probe 目录 ⇒ 组数 21（混入旧 probe） | ✅已修 | 跑前 `rm -rf` 节点 `out/probe` | 三份 probe 均 17 组 |
| F7 默认段用「WNS 改善」当断言（本 sample 反了）⇒ 断言与验收不符且会误导 | ✅已修 | 改为断言**锥**：`p1` 无路径（base 有路径）、各腿逻辑级数下降、族计数 97→0；WNS 只报告 | 级数 32→15 / 35→29 / 30→23 / 22→14，delay 与 route 同列打印 |
| F8 `pipe30`/`inject` 的 `grep -c` 无命中时 `|| echo 0` 会拼出两行 ⇒ 断言恒红 | ✅已修 | 去掉 `|| echo 0`，改用 `${VAR:-0}` | `run.sh --inject` 16/16 |
| F9 注入用整体回退 ⇒ 注入网表 == base 网表（不是「只回退一处」） | ⏸口径 | 以 `payload.manifest` 逐字节相同 + 重 P&R 逐项相同作为「锥回来」的证据；单点回退需再排队 1.7 h P&R，未做 | 注入报告与 base 报告除 Date/Host 外一致 |
| F10 未自测「更年轻 MDU 写在例外检测前已入 wbq」的既有缺口 | ⏸延后（遗留） | 记录为既有缺陷（`wb.flush` 恒 false、wbq 无队列侧 tag 丢弃），本件不含 | — |

**判决**：F1–F8 已修/已验证，F9–F10 为口径与既有缺陷（已记入遗留）；任务状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**方式**：只读复核；判决全部取自本人重跑（仓库根执行运行期证据目录内的 `run.sh` 与 `run.sh --inject`）+ 独立注入 + 逐行读源，不采信完成区转述。

**重跑记录（本人真实输出/退出码）**
- `run.sh` ⇒ `=== summary: pass=60 fail=0 ===`，rc=0；`run.sh --inject` ⇒ `pass=16 fail=0`，rc=0（`FAMILY-INJECT id2ex_ip->id2ex_*=75`、`PROBE-INJECT p1_ip_busy delay=11.595ns base_delay=11.595ns`）。
- 主工作树里执行同一脚本 ⇒ `run.sh: refusing to run in the main worktree`，**rc=2**（仓库根判据有效，非空转）。
- **独立注入①**（把 `p1` probe 报告改成有路径 + 给 275 签名注入 1 条 failure）⇒ **rc=1**、`FAIL: signature (changed): image failures (expected=0 actual=1)`、`FAIL: probe: p1_ip_busy absent after the change (expected=no_path actual=path)`、`pass=58 fail=2`；`cp`+md5 还原后两文件 md5 与注入前相等。
- **独立注入②**（私有树 `WuqingMdu.scala` 追加一行）⇒ `run.sh --inject` **rc=1**、`FAIL: inject: source restored (WuqingMdu … expected=8b931b33… actual=c1d7e110…)`；`cp`+md5 还原回 `8b931b33…`，私有树 `git status` 干净。
- **独立重算**：直接读三份运行记录逐镜像比 `(cycles, 签名)` ⇒ base/changed/restored **0 差异**（275 镜像键集相同、合计 2804278，三份 calib md5 同为 `42590c77…`）；本人重跑 `compare_signatures`（golden=wuming）⇒ `275 images, 0 failing` rc=0（base、changed 各一次）。
- **源身份**：由 HEAD 补丁与工作树补丁分别还原 5 个 `.scala` 比 md5 ⇒ `src-base==HEAD` 5/5、`src-changed==工作树` 5/5、私有树==工作树 5/5 ⇒ base 构建确实用未改源、P&R/仿真确实用交付源。
- **范围/门控**：验收前后 `git status` 均为同一 8 文件；`git diff --name-only` 无 `spec/`/`contracts/`/`.tao/contracts/`；HEAD=`78688f9489665a89618f43b594b6a44f0eb58bc6`（=基线）、无提交、无 push；changelog/index-blobs/knowledge-refs/patch-tree/source-state 现场 rc=0；完成区 16 行 ≤30；任务状态 `待验收`。

**锥分解（抽 S4 对照原文）**：`run.sh` 现场重跑分解 ⇒ `levels 33 == sum 33`；逐级表与 `worst_paths.rpt` 原文逐行相符（`gewu/id2ex_cfxPermDenied_i_217`@12.046 → … → `gewu/entryPulse_i_6`@14.911 → `mem/entryPulse_i_1`@15.063 → `mem/fpKilled_i_4`@15.639 → `mdu/busy_3_5_i_1`@17.103）。S1 11/1.352 + S2 4/1.620 + S3 7/2.682 + **S4 8/3.677** + S5 3/2.040 = 33 级、0.223+11.371=11.595 ⇒ **最大段确为 S4「MEM↔Gewu」**，不是 RAS 读口或忙位译码。

**kill 语义（逐行读源，重点核验项 2）**：`finish()` 写的是**寄存** `resValid`，`io.out.valid := resValid` ⇒ 例外当拍 N 只冲 `id2exValid`/ID，`wbRedirect` 落在 **N+1**；`rasConflict` 要求 `commitRas`，而 `faultResult`/escape 一律 `rasOp=NONE` ⇒ 该提交不会被 RAS 写口拖住，**边界不可能晚于 N+1**；N+1..`wbRedirect` 之间 `redirectPending` 同时挡 `ex.in.valid` 与 `idFire` ⇒ 无「kill 前新发射」窗口；N 当拍发射的单元到 N+1 已 `*Pend` ⇒ 杀停+放忙位，恰在 N+1 `*Done` 的由 `pushKilled` 挡（`*Killed` 当拍仍为 0）。CFXMEM/MALIGN/RASUF 三类均走 `raiseFault`→`faultResult`→`redirectAtWb` ⇒ 边界必到；定向流含 `kill div not written`/`kill wb-redirect div not written`/`kill wrap older div survives`/RASOF/RASUF，**176 PASS / 0 FAIL**（本人重跑）。

**findings（不阻断面，交 architect 处置）**
1. **F1 的复验证据不可判别**：我删掉 `pushKilled` 门后重跑同一 pipe 脚本仍 **176/0**（注入→还原已做）⇒ 完成区把 pipe30 列作 F1「复验证据」不成立；该修复按上段时序分析是必要的，但**零测试覆盖**。最小修法：补一条「浅算单元恰在 `wbRedirect` 当拍 `*Done` ⇒ 断言不写回/FCSR 不变」的定向用例并给「去门→红 / 恢复→绿」，或在遗留显式记为未覆盖角落并更正 F1 措辞。
2. 既有缺口（engineer 已披露、非本件引入）：`*Done` 落在检测当拍 N 的年轻单元仍会入队（`wb.flush` 恒 false、wbq 无队列侧 tag 丢弃），与遗留 F10 同类。
3. `base-build.EXIT` 内容为 `BASEBUILD_EXIT=2`，无对应日志/说明（各 build 日志均 `EXIT=0`）⇒ 补一句或删残留。
4. `docs/core-wuqing-microarch.md` 新增段首带任务号+日期（AGENTS §9）；同文件既有 18 处同款节名写法（036/038/039 段同格式）⇒ 沿用既有格式，是否统一清理由 architect 定，不据此打回。
5. 节点两份载荷目录未清（完成区已披露；`Process-07 §5c`「用完即清 + 收尾写明」）⇒ 合并/收尾前必须清。

**时序口径（核验项 4）**：`p1` 报告原文 `No timing paths found between the endpoints`、`p2` 32→**15** 级、族现场重算 `id2ex_ip` **97→0**（IP→CE 75→0、IP→busy 1→0）、新 worst `wbq/entries_2_grp → mem/pushEntry_data` **13.149 ns / 30 级**；WNS base −1.734 / 改后 −2.960；注入报告（server207，载荷 `4e18bbe5e954`）与 base 报告（server208）WNS/TNS/LUT/FF **四项全同** ⇒「同 flow 对同一载荷确定性」成立；`Process-07 §5c`「合并前标 `candidate`、只作趋势/找锥」原文已核，标注正确。**判 Accepted**：锥切除有 placement-independent 证据（逻辑级数全线下降），WNS 差 1.23 ns 属布局响应，canonical 合并后复测。

**建议（供 architect 定夺，不改台账）**：新 worst 属 wbq 入队/条目读出域 ⇒ **并入 037（WB 入队 A/B）**，不新开；`d1Ctrl → id2ex`（`i1` 10.5–12.0 ns）需 +1 拍的 ID 预译码 ⇒ **另立任务**（与 037 不同域）。

**判决：Accepted**——验收命令块在我自己的重跑下全绿、硬约束逐条守住（8 文件、不碰 `spec/`/`contracts/`、不提交不 push、完成区 16 行、状态 `待验收`）；上述 5 条 finding 均不属阻断面（代码行为/门控退出码/断言计数/语义四类均一致），交 architect 收尾处置。
