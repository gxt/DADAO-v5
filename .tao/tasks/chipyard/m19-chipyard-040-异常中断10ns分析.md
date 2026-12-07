# m19-chipyard-040: 同步异常/异步中断入口的 10 ns 压力分析（只读）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m19-chipyard-029`（v9 冻结；100M −0.702 与 top-100 族表）
**可并行分片**：是（只读分析，不改 RTL）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：无

## 背景（用户 2026-12-06）

用户指出：**同步异常和异步中断要处理的事都很多，10 ns 内完成有压力**。029 的 top-100 族表也显示：做了 per-entry CE 后，主族从 `d_cfxHa` 转到 **`asyncIntrMask/S`（51）** 与 **`trapNum/CE`（22）**。需要在 100 MHz 目标下，把「异常/中断入口到底要在一拍里做完哪些事」拆清楚，判断哪些必须同拍、哪些可以寄存/提前/拆拍。

## 目标

1. **列清单（RTL 逐项）**：同步异常入口（CFXTRAP、ILLI、CFXMEM、escape、trap、cfx 权限异常）与异步中断入口（mask、pending、ack、vector、jumpFlush、flush 队列/预取）各自在**入口拍**要完成的操作。
2. **路径族统计**：从 v9/A/rmg 的 routed `top_paths.rpt` 提取 `asyncIntrMask`、`trapNum`、`enterTrapTo`、`entryVector`、flush 相关路径：源/目的、logic/route、级数、CARRY4；给出每族最差 slack 与条数。
3. **同拍必要性判定**：逐项标注「必须同拍 / 可寄存 1 拍 / 可提前到上一拍 / 可改成投机+修正」；给出对指令周期/异常精确性的影响（以 spec 的异常入口语义为准）。
4. **候选切法**（按收益/风险排序）：例如
   - 入口向量/目标/帧地址提前寄存（decode 边界）
   - pending/mask 用 one-hot/预计算，减少宽 mux
   - CFXTRAP 与 trap 共用入口寄存器，延后非关键字段
   - flush/队列更新与入口向量分离拍
   每项写：预计省多少逻辑/route、加几拍、影响哪些用例/契约。
5. **结论**：给 038/039/后续 100M 任务一份优先级清单；**不改 RTL、不接板**。

## 验收（逐条贴真实 rc/输出）

1. 清单表 + 路径族表（条数、最差 slack、CARRY4、route 占比），数据来自真实 routed 报告。
2. 每项「同拍必要性」有 spec/RTL 依据（引用 `spec/DADAO-12`、`spec/Kaiwu`、`SimRISC-*` 对应节）。
3. 候选切法按收益/风险排序，注明拍数代价与语义影响。
4. 证据脚本固定「运行期证据目录内的 `run.sh`」（解析 top_paths 的脚本 + 输出），主树执行 rc=2。
5. 不改 RTL/spec/契约/版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`（只读 RTL/证据）；不接板；临时件放任务目录；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 完成区

**测试结果**：只读分析，无功能回归。证据脚本 `run.sh` 从任务 worktree 跑 **rc=0**；主工作树/非 git 目录 **rc=2**；注入自检 PASS。
**修改文件**：运行期证据目录内的 `run.sh`、`parse_entries.py`、`analysis-entry-10ns.md`、`out/run.log`（未入库）；本任务书状态/完成区。**未改 RTL/spec/契约/版本号，未提交 git**。
**验收结果**（真实 routed，数据现场统计）：
- 入口清单：同步 `enterHmon/enterTrapTo` **13 项**（S1-S5 + G1-G8）、异步 5 项（A1-A5），逐项给 spec 节（DADAO-12 §5.2 三-步骤 3-6 / §5.3 五-步骤；`spec/Kaiwu` §1.2/§2/§4.4）与 RTL 行号；Tiny 无 `cfx_hart` ⇒ 异步入口不合成（`GewuFile.sv` 第 453 行已证 `if(io_excp_valid) asyncIntrMask<=all-1`）。
- 族表 v9（−0.702）：95/100 `qData/qBeat CE`，96/100 源 `d_cfxHa_reg[5]`，worst 22 级/logic1.777/route8.404/CARRY4=3；入口族不在 top-100。
- 族表 A=`cerep`（−1.018）：`asyncIntrMask/S` **51**（−1.018，logic1.284/route9.110=87.6%，**21 级/CARRY4=0**）+ `trapNum/CE` **22**（−0.850）+ frame/D 10 + ip CE 4 共享同一 21 级锥；nextBeat/D 13（34 级/CARRY4=15）另一锥。
- 族表 rmg（−0.614，最佳）：`qData/qBeat CE` **66**；入口计数/帧仅 **5**（最差 −0.510，好于 WNS）⇒ 入口族只在 A 成主族。
**同拍必要性**：入口语义必须同拍（§5.2 步骤 4→5→6 原子），但实测入口锥 **logic 仅 1.28 ns、route 9.1 ns**，是合并的宽选择/使能网（fo=511/173/113/100）而非操作深度 ⇒ 拆操作收益小，拆「共享使能/选择」收益大。
**候选切法（收益/风险序）**：C1 sDec 预算并寄存 `trapTargetIdx`（拟新增名）`/postEntryMode/permDenied/trapDenied`（0 拍，先例=v9 `escLegalLat`）> C2 入口状态写拆分/per-cfx one-hot（0 拍）> C3 monitor 向量/掩码连续预算（0 拍）> C4 `asyncIntrMask` 全 1 寄存 1 拍（+1 隐藏，Vast 需锁 asyncKick）> C5 `trapNum`++ 寄存 1 拍 > C6 64 位帧整体拆拍（高风险，不建议）。
**交接**：038 per-entry CE 后预计撞到本入口锥→先 C1+C2；039 数据通路族不含此锥，原计划即可；Vast 异步 C4 须配 asyncKick 锁。
**新发现/坑**：① 入口族在 rmg 已退出 top，只在 A 出现⇒A 是把 CE 拆开后控制锥转嫁，A 整体更差，别拿 A 当 baseline。② 设计为 `WumingTinyConfig`（无 hart），报告里 `asyncIntrMask/S` 是**同步**进入的置全 1，不是异步投递。③ 「必须同拍」是语义约束，不等于「逻辑必须一坨」——可 0 拍结构拆分。
**遗留问题**：无（只读；100 MHz 闭合由 038/039 执行）。

## 审阅记录

### 第 1 轮 engineer 自审（只读分析 + 证据脚本）

审查范围：`run.sh`、`parse_entries.py`、`analysis-entry-10ns.md`、族表数值与 spec/RTL 引用。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 证据脚本注入用通用 `/tmp`（`tempfile`），违反临时目录约定 | ✅已修 | inject 改用 `out/inject/` 并在结束时 `rmtree` | `run.sh` rc=0，`out/` 无残留 |
| F2 `q*/CE` 族正则要求前导 `/`，实测 v9/rmg 计数得 0 | ✅已修 | 改为 `(?:^|/)q(Data\|Beat\|Desc)_\d+_reg\[` | run.sh `[PASS] v9...=95`/`rmg...=66` |
| F3 报告误写「两监视器 mask 全 1」；生成 SV 只置进入后（hmon） | ✅已修 | 改为「进入后监视器（hmon）」 | `GewuFile.sv` 第 453 行 `if(io_excp_valid) asyncIntrMask_0<=all-1` |
| F4 v9 的 logic/route/级数标在 `top_paths`（summary 无此项） | ✅已修 | 注明 detail 取自同 tag `worst_route.rpt` | 文件已更新 |
| F5 主树/非 git 目录拒绝未验证 | ✅已修 | run.sh 头部 ROOT/MAIN 判据在写产物前 | 主树 rc=2、`/tmp/opencode` rc=2 |
| F6 断言期望值为常数（51/22/66/−0.702 等）是否「写死」 | ❌不修 | 常数是**被检事实**的参考值，actual 每次现场解析；且 inject 证明断言可达 FAIL | `inject` 删 51 条→计数断言 FAIL→还原 PASS |

**自审判决**：F1-F5 已修、F6 有据不修；无未修 finding，状态可置「待验收」。

### 第 1 轮 reviewer 验收

**重跑记录**（判决只基于本人命令输出，不采信完成区转述）：

- 任务树根执行运行期证据目录内的 `run.sh` → **rc=0**、`RESULT: PASS`；16 条 `[PASS]` 全绿（v9 100/95/96/−0.702；A 51/22/−1.018/21 级/CARRY4=0/logic≤1.35/route≥8.9；rmg 66/−0.614/入口≤5），`phase1/2/3 rc=0`，`INJECT(drop 51) → assertion FAILs (good)` + `RESTORE=51`；`out/run.log` 与我重跑输出 md5 逐字节相同。
- 主树根执行同脚本 → **rc=2**（`refusing to run in the main worktree`）；非 git 目录 → **rc=2**（`not a git tree`）。根判据 = cwd `git rev-parse --show-toplevel` 比对 `git worktree list` 首项，符合 ISS-left-019。
- 门控：主树 `check-knowledge-refs`/**0**、`check-tests-index`/**0**、`check-milestones-fresh`/**0**；任务树 `check-tests-index`/**0**、`check-milestones-fresh`/**0**、**`check-knowledge-refs`/2**（见判决）。
- 族表独立重算：A 报告 Destination 100 条中 asyncIntrMask/S=**51**、trapNum/CE=**22**、escapeIp|causeInfo=**10**、ip/CE=**4**、nextBeatReg/D=**13**；rmg qData|qBeat|qDesc/CE=**66**、syncNum/CE=4、prevIp/D=1、memData/D=11；v9 `top_paths` `/CE`=**95**、源 `d_cfxHa_reg[5]`=**96** —— 与报告逐项一致。
- 最差路径实读：A `Slack -1.018 / 10.394ns (logic 1.284=12.353% route 9.110=87.647%) / Logic Levels 21 无 CARRY4`；A 中同时含 `fo=511` 与 `fo=173` 且 `lv=21` 的路径恰 **87** 条 ⇒「87/100 同锥」成立；v9 `worst_route` `10.181 (1.777/8.404=82.546%) / 22 级 / CARRY4=3`。
- spec：DADAO-12 §5.2(一)(二)(三) 步骤 1–6、§5.3(一)(三)(四)(五) 均存在，且与 S1–S5/G1–G8/A1–A5 逐项对得上；SimRISC-12 §1.1 LR-SC 在（S2 依据成立）。
- RTL 行号实读命中：`enterHmon` 2122–2132、`resvValid` 2135、`ipNext` 2136、`continueAt` 2141、`enterTrapTo` 2153–2158、`jumpFlush` 2052–2058、`when(intr.valid)` 2250、`intrAck/resvValid` 2257–2258（v9 备份）；GewuFile `prev*/cause*/escape*` 2362–2372、`runMode/curCfx` 2375–2377、`asyncIntrMask:=allOnes` 2400–2403、`trapNum/syncNum++` 2454–2457、`entryVector` 2106–2107、`asyncKick=RegInit` 1012（当前源码树）。生成 SV 中 `if(io_excp_valid){asyncIntrMask_0<=all-1; runMode<=2'h3; curCfx<=entryHa}` 实测在第 **453** 行，内容成立；C1 先例 `escLegalLat/escTargetLat` 实存（WumingCore 643–644/2361–2362）。
- C1–C5：C1（前级预算+寄存）、C2（写拆分/去合并）不加指令周期，**0 拍**判定成立；C4/C5 的 +1 拍与「向量首条指令前生效」论证、C6 高风险不建议，拍数代价与语义影响逐项写明，收益/风险排序合理。
- 范围：任务树 `git status` 仅 `M 任务书`、HEAD==master（未提交）；主树 `git status` 空；未改 RTL/spec/契约/版本号；证据目录仅声明的 4 个文件，`out/` 无注入残留。

**判决：Needs Revision**

- **失败命令**：任务树根执行 `make check-knowledge-refs` → **rc=2**；真实尾行 `结果: FAIL (1 具体 .work/** 引用不可复现)`、`[ISS-352] … 异常中断10ns分析.md:44`。根因 = 完成区「修改文件」行写了具体运行期证据路径，违反 AGENTS.md §5「任务书不写运行期路径」与本任务验收第 4 条（证据脚本固定写「运行期证据目录内的 `run.sh`」）；合入 master 后主树同门控必红。其余门控与证据脚本均绿（见上）。
- **改法（仅一处）**：完成区该行去掉具体运行期前缀，改为「运行期证据目录内的 `run.sh`、`parse_entries.py`、`analysis-entry-10ns.md`、`out/run.log`（未入库）」；改后任务树重跑该门控须 rc=0。
- **非阻断 finding（文档级，交 architect 收尾一并改，不另开轮）**：① 完成区「同步 12 项（S1-S5+G1-G8）」实为 **13**（分析表 13 行）；② `GewuFile.sv` 写「496 附近」实为 **453**；③ 「fo=511/173/113/100/**86**」中 86 不在 A 报告（A 锥实为 511/173/113/100/157…，86 出自 v9 `worst_route`）；④ 「Gewu 2320」应为 **2321–2322**（1012 正确）；⑤ 验收第 2 条点名 `spec/Kaiwu` 却未引任何节（Kaiwu §1.2/§2/§4.4 正好支撑「Tiny 无 hart 不合成」「G5 强制 hypv」）；⑥ GewuFile 行号取自当前源码树、v9 树同位 +7（头部只写「多 escapeLegal 输出」）；⑦「mid-net 完全相同」实为前 17/26 个 net 共享、尾部 5 级分叉；⑧ C1 的 `trapTargetIdx` 在 RTL 中尚不存在（拟新增名，建议标注）。
- **已核/未采信**：已核 = 证据脚本根判据与三相、注入自检、族表全部计数与最差路径明细、spec 节、RTL 行号、范围与前后快照（`git status` 与证据四件 md5 一致）；未采信 = 完成区任何转述数字。

### 返工处置（第 1 轮 reviewer Needs Revision）

| 项 | 处置 | 改了什么 |
|---|---|---|
| 阻断：完成区「修改文件」写具体运行期路径，`check-knowledge-refs` rc=2 | ✅已修 | 改为「运行期证据目录内的 `run.sh`…」；任务树重跑该门控 rc=0 |
| ① 同步「12 项」→13 | ✅已修 | 完成区与报告均按 S1-S5+G1-G8=13 |
| ② `GewuFile.sv`「496 附近」→453 | ✅已修 | 报告/自审 F3 均改「第 453 行」 |
| ③ `fo=…/86` 出自 v9 非 A | ✅已修 | A 扇出改 511/173/113/100/157（86 归 v9） |
| ④ `Gewu 2320`→2321–2322 | ✅已修 | 报告 §1.2 注 |
| ⑤ 未引 `spec/Kaiwu` 节 | ✅已修 | 头部与 §1.1 补 `Kaiwu §1.2/§2/§4.4` |
| ⑥ GewuFile 行号来源 | ✅已修 | 头部注明「当前源码树，v9 树同位 +7」 |
| ⑦「mid-net 完全相同」 | ✅已修 | 改「前 17/26 个 net 共享、尾部 5 级分叉」 |
| ⑧ `trapTargetIdx` RTL 不存在 | ✅已修 | 标注「拟新增名」 |

**复验**：任务树 `run.sh` rc=0、主树 rc=2、`make check-knowledge-refs` rc=0；状态仍「待验收」，未提交 git。

### 第 2 轮 reviewer 验收

**重跑**（本人执行，不采信完成区自述）：

- 任务树根 `make check-knowledge-refs` → **rc=0**，尾行 `结果: PASS (0 具体 .work/** 引用; 0 悬空小节级互指…)`；任务书全文非通配 `.work/` 具体路径 = **0**（唯一命中是第 1 轮记录引用的通配串，门控判「占位/通配跳过」）。
- 证据脚本：任务树根执行运行期证据目录内的 `run.sh` → **rc=0**、`RESULT: PASS`、`phase1/2/3 rc=0`、`INJECT(drop 51)→FAILs(good)` + `RESTORE=51`、16 条 `[PASS]`；主树根执行同脚本 → **rc=2**（`refusing to run in the main worktree`）；非 git 目录 → **rc=2**。
- 其余门控：任务树 `check-tests-index`=**0**、`check-milestones-fresh`=**0**；主树 kref/tidx/mfresh=**0/0/0**。
- 范围：任务树 `git status` 仅 `M 任务书`、HEAD==master（未提交）；主树 `git status` 空；证据四件 md5 中 `run.sh`/`parse_entries.py`/`out/run.log` 与第 1 轮基线**逐字节相同**（脚本未被改动），仅分析报告因返工变更；`out/` 无注入残留。

**8 条非阻断修正抽查（逐条实读，全中）**：

- ① 完成区「**13 项**（S1-S5+G1-G8）」、报告 §1.1 实为 13 行；② `GewuFile.sv`「**第 453 行**」（完成区/报告/自审 F3 三处一致）；③ 扇出改 `fo=511/173/113/100/157`，86 已归 v9；④ 报告 §1.2 改 `2321–2322`；⑤ 报告头部与 §1.1 补 `spec/Kaiwu` §1.2/§2/§4.4；⑥ 头部注明「v9 树同位 **行号 +7**」；⑦ 改「**前 17/26 个 net 共享、尾部 5 级分叉**」（§0 与 §2.2）；⑧ `trapTargetIdx` 标「**拟新增名**，RTL 中尚不存在」。
- 残留复核：报告与完成区已无 `12 项` / `496` / `fo=86` / `mid-net 完全相同`。

**判决：Accepted**

- 第 1 轮阻断项（任务书具体运行期路径）已消除，任务树该门控 rc=0；证据脚本两向 rc 与范围全部复验通过，可置「已验证」。
- 新增 finding⑨（文档级，交 architect 收尾改，不阻断）：报告 §1.2「`asyncKick` 已是寄存器（Gewu 1012 / **`escapeKick` 2321–2322**）」信号名与行号不配——实读 `escapeKick`=**2320**、`asyncKickNow`=**2321–2322**；应写 `asyncKickNow 2321–2322`（或 `escapeKick 2320`），`1012` 正确。
- 未采信：完成区「✅已修」自述，以上均以本人命令输出与实读为准。
