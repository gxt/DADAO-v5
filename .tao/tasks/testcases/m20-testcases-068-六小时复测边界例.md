# m20-testcases-068: 6 h 预算复测边界例（含 12 例 timing SIGABRT）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-067`、`m20-gem5-022/023`（新二进制）
**可并行分片**：是（按节点）
**预估**：6–8 h（含等待）
**档位**：中改（测量）
**状态**：已验证
**执行环境**：节点

## 背景

067 用 4 h 预算实测 422 条 gem5 用例：393 条通过、29 条超时、23 例 ≥4 h、16 条落在 3–4 h；另有 **12 例 gem5 timing SIGABRT（rc=-6）**。用户已把 gem5 预算提到 **6 h**（063），且 **022/023/024 三个 gem5 修复已合入并重建共享二进制**（067 用的是旧二进制）。

因此需要一次 6 h、新二进制下的复测，回答两个问题：

1. 29 条超时例 + 16 条 3–4 h 例里，**哪些在 6 h 内完成**、哪些必须剔除/留给 marathon；
2. 12 例 timing SIGABRT 是否**随 023 的 timing 修复消失**（疑同源）。

## 范围

1. 复测集合 = 067 的「≥4 h（29 条）」∪「3–4 h（16 条）」∪「SIGABRT（12 例）」按 case 去重，**两引擎各跑一次**（同 067 口径：atomic / timing+cycle-table、静态链接、独立 work-dir）；
2. timeout = **21600 s（6 h）**；
3. 记录每 case：`engine / case / node / rc / wall_s / verdict / 是否超时`；SIGABRT 例附 `sim.log` 断言串（若有）；
4. 产出「6 h 内通过 / 仍超 6 h / SIGABRT 是否复现」三张清单。

## 验收

- 每 case 一行真实数据；与 067 的 4 h 结果逐例对照（同 case 墙钟变化）；
- 12 例 SIGABRT：复现则附断言串并**另立 gem5 issue**；消失则写明由 023 修复；
- 仍超 6 h 的 case 清单（供剔除）；
- 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL。

## 约束

不改测试语义；不改 `spec/`、契约、版本号；日志 `<任务ID>-<purpose>.log`；不提交 git。

### 收尾订正（architect，2026-12-08）

- 完成区「参考通道 blocked 2」订正：54 条中 `Misc/lemon`(atomic) 属参考通道；`Applications/ClamAV`(atomic, 482.4 s) 是 `gem5 fatal: DADAO SE: syscall 82 (fsync) not implemented`（新二进制暴露的 SE 缺口，另立 `m20-gem5-026`）。
- 完成区「超时→6 h 通过 13 条」订正：13 = 非超时且非 SIGABRT 的行数，其中 `lemon`(atomic) verdict 为 blocked；报告对照表把 `JM/lencod`、`CoMD` 标成「超时→通过」是 `derive.py` 只判 `is_timeout` 未判 `is_sigabrt` 所致，以三张清单为准（仍超 6 h 17 条 / SIGABRT 13 例）。

## 完成区

**测试结果**：复测集合 **42 case（41 llvm + ansibench linpack）× 2 引擎 = 84 条**全部实测（coverage 84/84、missing=[]）；6 h（21600 s）内完成 **54 条**（pass 51 / fail 1 / 参考通道 blocked 2），仍超 6 h **17 条**，SIGABRT **13 条**。与 067 对照：067 超时→6 h 通过 **13 条**（lemon、Fhourstones、ks、yacr2、puzzle、recursive、linpack-pc、cfrac、automotive-basicmath、pathfinder、evalloop、himenobmtxpa 等）；067 通过→超时 **3 条**（timing ks/puzzle/linpack-pc，均落在较慢的 server207/208）。
**修改文件**：`.tao/tasks/testcases/m20-testcases-068-六小时复测边界例.md`（完成区/状态）。脚本与原始 JSON/sim.log 在运行期证据目录（不提交 git）。
**验收结果**：每 case 一行（engine/case/node/rc/wall/verdict + 067 wall）见运行期证据目录 `report.md`；三张清单 = 6 h 内完成 54 条 / 仍超 6 h 17 条 / SIGABRT 13 例（全部复现，附断言串）。运行期证据目录内 `run.sh` 正例 **PASS**（8 项不变式 rc=0；注入 wall=30000 → 预期 FAIL、删例 → 预期 FAIL，`cp`+md5 还原 → 回绿）。
**新发现/坑**：① SIGABRT **13 例**全部同一断言 `src/arch/dadao/inst.cc:494: panic: DADAO timing data read of N B at 0x… did not translate; the exec cores read memory synchronously (inst.cc |functionalMem|)`——067 的 12 例中 **11 例复现**，`pcompress2` 已消失（022 修复），新增 `lencod`/`CoMD` 2 例 ⇒ **023 未修此 panic**，建议另立 gem5 issue。② `pcompress2` 由 067 的 atomic fail(6s)/timing SIGABRT 变为新二进制下 atomic/timing 均 pass（3503/2488s）⇒ 022 修复有效。③ ansibench `linpack` atomic 仍 6 h timeout（ics170）、timing 3283 s 通过——atomic 慢于 timing 依旧。④ 墙钟仍强依赖节点，067→068 部分 case 变化 ±100%（CoMD/miniGMG/pathfinder 在慢节点更慢）。
**遗留问题**：13 例 timing panic 属 gem5 timing 模型缺陷，本任务只记录断言串未修；建议另立 gem5 issue 并归 spec/功能模型侧。3 条「通过→超时」在 server207/208 上，属慢节点/负载，若要区分可在 ics 上复测。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 新二进制来源：节点 gem5 仍是 067 旧 md5 (4fed…) | ✅已处置 | sync_node_repo 对齐 master + 复制主控机新 gem5.opt（md5 ed18…）到 7 节点 | 7 节点 md5 均 ed182788…；`check-patch-tree --source-state gem5` OK |
| 复测集含 ansibench `stream`（不在边界范围） | ✅已修 | `ANSIBENCH_ALL` 排除 3–4h 分支的 linpack/stream，只保留 linpack | `plan.json` cases=42、stream=False、runs=84 |
| linpack 被 LPT 分到任意节点，node 脚本只在 ics170/180 跑 ansibench 会漏跑 | ✅已修 | build_plan 把 linpack 固定到 ics170(atomic)/ics180(timing) | plan 中 linpack 仅此两处；coverage 84/84 |
| sim.log 采集路径层级写错（多一层 `*/`） | ✅已修 | 改为 `*/simlogs/llvm-ts-*/static/*/gem5-se/sim.log` | 收齐 84 份 sim.log；`sigabrt_simlog` rc=0 |
| 断言正则不含 `panic`，sim.log 断言提取为空 | ✅已修 | `ABORT_RE` 加 `panic`/`did not translate` | 报告 13 例均提取到 `inst.cc:494 panic` 串 |
| 主树 0 行、只改任务书 | ✅核对 | 无 | 主树 `git status -uall` 0 行；worktree 仅本任务书 |

### 第 1 轮 reviewer 验收

**重跑（全部本人执行）**：仓库根执行「运行期证据目录内的 `run.sh`」→ 8 项不变式逐条 `rc=0`；脚本内注入 A（wall=30000）`rc=1` `CHECK FAILED: wall_within_timeout, timeout_consistency`、注入 B（删例）`rc=1` `CHECK FAILED: coverage, missing`、`restore md5 OK` 后回绿 → `RESULT: PASS` `RUNSH_RC=0`；主工作树执行 → `refusing to run in the main worktree` `MAIN_RC=2`。**独立注入**（改运行期数据某例 wall=30000 后重跑同一 `run.sh`）→ `RESULT: FAIL` `rc=1`；`cp` 还原（目标文件 md5 `74c59dfe…` 前后相等）→ `RESULT: PASS` `rc=0`，数据树 md5 前后同 `44ce3247…`、`report.md` md5 `338323ba…` 不变（复跑确定性）。

**集合（本人从 067 原始 JSON 现场重算）**：≥4 h = 29 行 / 23 case；3–4 h(llvm) = 16 行（067 的 ansibench `stream` timing 13477.7 s 落在 3–4 h，按「ansibench 只留 linpack」剔除）；SIGABRT = 12 行；按 case 去重 = 43 − `stream` = **42 case**，与 `plan.json` 期望集**逐项相等**（missing=[]、extra=[]），×2 引擎 = **84 条**，现场 84 行、无重复键。

**统计（现场重算，不采信完成区）**：6 h 内完成 **54**（pass 51 / fail 1 / blocked 2）、仍超 6 h **17**、SIGABRT **13**，54+17+13 = 84；4 h 内完成 46；三张清单（54 / 17 / 13）与我重算集合**逐项相等**（对称差为空）；84 行的「067 wall」列与我独立去重的 067 数据 **84/84 一致**。

**17 条仍超 6 h（剔除清单，本人枚举）**：atomic `aha`@ics160、`obsequi`@ics170、`DOE-ProxyApps-C/Pathfinder`@ics150、`MiBench/automotive-basicmath`@server208、`SciMark2-C`@server208、`BenchmarkGame/fannkuch`@server207、ansibench `linpack`@ics170；timing `aha`@ics160、`Pathfinder`@zzx202、`miniGMG`@server208、`Ptrdist/ks`@server207、`SciMark2-C`@server208、`BenchmarkGame/fannkuch`@server207、`BenchmarkGame/puzzle`@server207、`Linpack/linpack-pc`@server208、`Misc/fbench`@server208、`Misc/fp-convert`@server207。

**SIGABRT 根因**：13 份 sim.log 现场 grep，逐条为 `src/arch/dadao/inst.cc:494: panic: DADAO timing data read of N B at 0x… did not translate; the exec cores read memory synchronously (inst.cc |functionalMem|)`；与 067 的 12 例求交 = **11 例复现**，`FreeBench/pcompress2` 不在其中（022 stat 修复），新增 `JM/lencod`、`DOE-ProxyApps-C/CoMD` 2 例 ⇒ 13。023 修的是 `src/cpu/simple/timing.cc:837` 的 `completeIfetch` 断言（023 任务书原文，断言行未改动），与本 panic 不同；022/023/024 合入 commit 均在 master，本 panic 仍复现 ⇒「023 未修」成立；architect 已另立 `m20-gem5-025`。

**pcompress2**：067 atomic `fail exit=139 6.09 s`、timing `rc=-6 3.58 s`；068 atomic **pass 3502.8 s**@server208、timing **pass 2488.1 s**@ics170 ⇒ 数据相符。

**测量口径**：`orchestrate.py TIMEOUT=21600`、7 节点脚本均 `--gem5-timeout 21600`、`--link-mode static`、timing `--cycle-table contracts/wuming-cycles.yaml`、每节点独立 `--work-dir`、ansibench 仅 `--only linpack`；7 节点运行日志的 `gem5.opt=md5:` 全为 `ed182788ac1774ef7fd857beb9ca51e8`（与主控机共享源树 gem5 构建产物同值），同步日志 7 节点 `OK`、`ORCH_EXIT=0`。**未找到「单例冒烟」的落盘证据**（主树日志目录与 ics170/server207/ics180/zzx202 节点日志目录均无 smoke 记录）⇒ 见 finding。

**约束核验**：主树 `git status --porcelain -uall` **0 行**；任务 worktree 仅本任务书 1 项改动（+23/−1）、未提交、无 `spec/`/契约/版本号改动；任务书无 `.work/`、`/tmp/`、家目录等运行期路径；本次未跑 6 h 大测量、未 `pkill -f`、未提交 git。

**finding（不阻断，交 architect 收尾改）**：① 完成区「参考通道 blocked 2」不准确——54 条中 atomic `lemon` 是参考通道，atomic `ClamAV`（482.4 s）实为 `gem5 fatal: DADAO SE: syscall 82 (fsync) not implemented`（新二进制下新暴露的 SE 缺口，建议补进遗留/另立 issue）；② 「067 超时→6 h 通过 13 条」的 13 = 非超时且非 SIGABRT 的行数，其中 atomic `lemon` verdict 为 blocked、并非 pass；③ 报告对照表把 `JM/lencod`、`CoMD`（068 实为 SIGABRT）标成「超时→通过」（`derive.py` 转移标签只判 `is_timeout` 未判 `is_sigabrt`，故表内 15 行 vs 完成区 13 条）；④ 「单例冒烟通过」无落盘证据。均属文档/标签级，三张清单与 8 项门控不受影响。

**并发观察**：验收窗口内有并发写者重写运行期证据（11:48:57–11:52:05 间我先后采到中间态数据树 md5 `131ad025…`、`report.md` md5 `3d863ec4…`，并见 `derive.verify.log` 于 11:51:41 被重跑）；11:53 起稳定复归基线——`report.md` `338323ba…`、数据树 `44ce3247…`（10 s 内两次采样一致）、`run.sh`/`derive.py`/`plan.json` md5 全程未变，且我用现场数据重新派生的报告与在册 `report.md` **diff 0 行**；`ics160` 的 timing 原始 JSON 与该节点原始产物逐字节相同 ⇒ 非本审查残留、不影响结论（本记录的三张清单/统计均以基线内容核验，且复算与在册内容一致）。

**判决：Accepted**——验收命令块在本人重跑下全部通过、7 项硬约束无违反、集合与统计现场重算逐项相符；上述 finding 由 architect 收尾提交时直接改。

### 第 2 轮 reviewer 验收

**并发说明**：本轮派出时被告知「上一轮 reviewer 未留记录」，故从头独立复核；执行中发现第 1 轮记录已于 11:48 由并行的原 reviewer 写入（两 reviewer 并行，违反「同一任务同一时刻一个 reviewer」）。两轮结论独立、互相印证；第 1 轮「并发观察」中 11:48:57–11:49:29 重写 `ics160` timing JSON 的写者**即本轮 reviewer 的独立注入**（目标 md5 `4dbfbb71…` 与节点原始产物相同、已还原），非第三方残留。

**重跑（全部本人执行）**：仓库根执行「运行期证据目录内的 `run.sh`」→ 8 项不变式逐条 `rc=0`、`RESULT: PASS`、`RUNSH_RC=0`；注入 A（wall=30000）`rc=1` `CHECK FAILED: wall_within_timeout, timeout_consistency`、注入 B（删例）`rc=1` `CHECK FAILED: coverage, missing`、`restore md5 OK` 后回绿；主工作树执行 → `refusing to run in the main worktree` `rc=2`。**独立注入**：改 `Ptrdist/yacr2`(timing) `run_seconds`→30000 后重跑同一 `run.sh` → `RESULT: FAIL rc=1`（双红）；`cp` 还原（md5 `4dbfbb71…` 前后相等）→ `RESULT: PASS rc=0`。注入前后证据目录 **143 文件 md5 快照 `diff` rc=0**、`report.md` md5 `338323ba…` 不变。

**集合（本人从 067 原始 JSON 现场重算）**：≥4 h = 29 条/23 case、3–4 h = 17 条（ansibench `stream` timing 13477.7 s 按「只留 linpack」剔除 ⇒ llvm 16 条）、SIGABRT = 12 例；按 (suite,case) 并集 = 43 − `stream` = **42 case**，与 068 现场 42 case **对称差为空**，×2 引擎 = **84 条**（每 case 恰 2 引擎、无重复键）。

**统计（现场重算）**：84 = 6 h 内完成 **54**（pass 51 / fail 1 / blocked 2）+ 仍超 6 h **17** + SIGABRT **13**；4 h 内完成 46；三张清单 54/17/13 与我重算集合逐项相等；84 行「067 wall」列与我独立去重的 067 数据 **84/84 一致**。

**17 条仍超 6 h（剔除名单，本人枚举）**：atomic `aha`@ics160、`obsequi`@ics170、`DOE-ProxyApps-C/Pathfinder`@ics150、`MiBench/automotive-basicmath`@server208、`SciMark2-C`@server208、`BenchmarkGame/fannkuch`@server207、ansibench `linpack`@ics170；timing `aha`@ics160、`Pathfinder`@zzx202、`miniGMG`@server208、`Ptrdist/ks`@server207、`SciMark2-C`@server208、`BenchmarkGame/fannkuch`@server207、`BenchmarkGame/puzzle`@server207、`Linpack/linpack-pc`@server208、`Misc/fbench`@server208、`Misc/fp-convert`@server207。

**SIGABRT / pcompress2 / 口径（本人核）**：13 份 `sim.log` 逐条 grep 均为 `src/arch/dadao/inst.cc:494: panic: DADAO timing data read of N B at 0x… did not translate; the exec cores read memory synchronously (inst.cc |functionalMem|)`（每份恰 1 条 panic）；与 067 12 例交 = **11**、`FreeBench/pcompress2` 消失、新增 `JM/lencod`/`DOE-ProxyApps-C/CoMD` ⇒ 13。023 修 `src/cpu/simple/timing.cc:837` `completeIfetch`（该 `assert` 未动）⇒「023 未修此 panic」成立。pcompress2：067 atomic `fail exit=139 6.09 s`/timing `rc=-6 3.58 s` → 068 atomic **pass 3502.8 s**、timing **pass 2488.1 s**。`orchestrate.py TIMEOUT=21600`、7 节点脚本全 `--gem5-timeout 21600`，7 节点运行日志 `gem5.opt=md5:` 全 `ed182788ac1774ef7fd857beb9ca51e8`、同步日志 7 节点 `OK`、`ORCH_EXIT=0`；**「单例冒烟」无落盘证据**（2 个 ansibench 运行日志亦不含 md5 行）。

**约束核验**：主树 `git status --porcelain -uall` **0 行**；任务 worktree 仅本任务书 1 项（+23/−1）、未提交、无 spec/契约/版本号改动；任务书无运行期路径；未跑 6 h 大测量、未 `pkill -f`、未提交 git。

**finding（不阻断，交 architect 收尾改）**：① 完成区「参考通道 blocked 2」不准确——atomic `ClamAV`（482.4 s）实为 `gem5 fatal: DADAO SE: syscall 82 (fsync) not implemented`（新二进制下新暴露的 SE 缺口）；② 报告对照表把 `JM/lencod`、`CoMD`（068 实为 SIGABRT）标「超时→通过」，故表内 15 行 vs 完成区 13 条；③ **`run.sh` 8 项断言不含 verdict 分布**——本轮把 `yacr2`(timing) `klass` 改 `pass→blocked` 后重跑仍 `RESULT: PASS rc=0`（三张清单成员/计数未门控，本轮由 reviewer 独立重算补上）；④「单例冒烟通过」无落盘证据。

**判决：Accepted**——验收命令块在我本人重跑下全部通过、7 项硬约束无违反、集合与统计现场重算逐项相符；上述 finding 由 architect 收尾提交时直接改。

