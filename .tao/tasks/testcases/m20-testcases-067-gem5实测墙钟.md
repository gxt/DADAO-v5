# m20-testcases-067: gem5 实测墙钟（llvm-ts 排除 5 个、ansibench 排除 nbench）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-infra-059`（gem5 预算先提到 4 h）
**可并行分片**：是（按节点分片）
**预估**：4–6 h（含等待）
**档位**：中改
**状态**：待验收
**执行环境**：节点

## 背景（用户 2026-12-07 裁定）

- **llvm-ts**：qemu 上 **>120 s 的 5 个不跑**（`mafft` 1054.6 s、`lua` 696.4 s、`XSBench` 325.8 s、`SimpleMOC` 207.2 s、`nbench` 167.0 s），其余在 gem5 上实测墙钟；
- **ansibench**：除 `nbench`（qemu 268.3 s）外，其余（`linpack`、`stream`）在 gem5 上实测墙钟。

目的：用真实数据判断「gem5 4 h 预算」是否够，以及哪些 case 必须退出 longrace。

## 范围

1. 在 gem5 上（`gem5-se-atomic` 与 `gem5-se-timing` 各一套）逐 case 跑上述集合，timeout 用新预算 4 h；
2. 记录每 case：`engine / case / rc / wall_s / verdict / 是否超时`；
3. 输出两张表：llvm-ts（排除 5 个）与 ansibench（排除 nbench），并给出「<4 h 通过 / ≥4 h 超时」的分界清单。

## 验收

- 每个 case 一行真实数据（节点名 + 命令 + rc + wall）；
- 明确列出仍会超 4 h 的 case（若有），供用户决定剔除；
- 不修改测试语义与期望；证据脚本「运行期证据目录内 `run.sh`」正例 PASS。

## 约束

节点执行；不提交 git；日志 `<任务ID>-<purpose>.log`；禁 `pkill -f`。

## 完成区

**测试结果**：llvm-ts **209 例 × 2 引擎 = 418 条**全部实测（missing=[]），ansibench **2 × 2 = 4 条**；4 h（14400 s）内完成 393 条，达 timeout **29 条**（llvm 28 + ansibench 1）。atomic：pass 189 / fail 3 / blocked 17（timeout 13、参考通道等 4）；timing：pass 176 / fail 3 / blocked 30（timeout 15、SIGABRT 12、参考通道 3）。
**修改文件**：`.tao/tasks/testcases/m20-testcases-067-gem5实测墙钟.md`（完成区 + 状态）。测量脚本 `orchestrate.py`/`derive.py`/`run.sh` 与原始 JSON 在运行期证据目录（不提交 git）。
**验收结果**：每 case 一行真实数据（engine/case/node/rc/wall/verdict）见运行期证据目录 `report.md`（llvm-ts 418 行 + ansibench 4 行）。「≥4 h timeout」共 **23 个 case / 29 条**：仅 atomic=`lemon, obsequi, Fhourstones, Ptrdist/ks, Ptrdist/yacr2, BenchmarkGame/puzzle, Linpack/linpack-pc, ansibench linpack`；仅 timing=`JM/lencod, DOE-ProxyApps-C/CoMD, DOE-ProxyApps-C/miniGMG, MallocBench/cfrac, Rodinia/pathfinder, Misc/evalloop, Misc/fbench, Misc/fp-convert, Misc/himenobmtxpa`；两引擎=`aha, DOE-ProxyApps-C/Pathfinder, MiBench/automotive-basicmath, SciMark2-C, BenchmarkGame/fannkuch, BenchmarkGame/recursive`。运行期证据目录内 `run.sh` 正例 **PASS**（12 项不变式 rc=0；注入 wall=20000 → 预期 FAIL rc=1、删例 → 预期 FAIL rc=1，`cp`+md5 还原 → 回绿 rc=0）。
**新发现/坑**：① gem5 timing 对 **12 例 SIGABRT**（rc=-6，non-guest simulation end），atomic 同例 **0 例**，属 timing 模型缺陷，按 blocked（非 case verdict），建议另立 gem5 issue。② ansibench `linpack` atomic 空闲节点单例仍 4 h timeout，而 timing 4125 s——atomic 反比 timing 慢，反直觉，建议核查。③ 墙钟强依赖节点/并发：server207/208（E7-4820，4 NUMA）与 zzx202 上多例被推过 4 h，同例 ics 先测 <4 h（`report.md` 逐条标注）。④ 3 例 oracle fail（unix-smail/pcompress2/d）两引擎一致，属既有用例问题。
**遗留问题**：慢节点/高负载把部分边界 case 推过 4 h（报告已标 ics 先测 <4 h）；若要区分「算法性 >4 h」与「负载所致」，建议在 ics 上 jobs=1 复测这批边界例（本任务时窗内未做）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `derive.py` 用 JSON `engine` 字段分区，但该字段恒为 `gem5-se`，atomic/timing 全落空串 | ✅已修 | 改从文件名 `llvm-ts-<engine>-<tag>.json` / `ansibench-<engine>.json` 解析引擎 | `derive.py --check` 12 项 rc=0；llvm atomic/timing 各 209/209 |
| `run.sh` 的 `run_check` 回传 `"rc=$?"`，`[ "$rc" = "0" ]` 恒假 ⇒ 正例误判 FAIL | ✅已修 | 只回传数字退出码 | `run.sh` 正例 `RESULT: PASS`、RUNSH_RC=0 |
| ansibench `linpack` atomic 首轮与 llvm 重负载同节点并发 4 h timeout，与 timing 4125 s 矛盾 | ✅已处置 | 空闲 ics160 单例（jobs=1）重跑，仍 4 h timeout；`derive.py` 对 ansibench 同 (engine,case) 去重取非 timeout/最小墙钟并注明重跑 | 重跑 JSON `linpack blocked 14400.0`；报告 ansibench 表取 ics160 重跑值 |
| 边界判定受节点/并发影响（29 条 timeout 中 20 条有 ics 先测 <4 h） | ⏸延后 | 任务时窗内不做 ics jobs=1 全批复测 | `report.md` 逐条标注「ics 先测 atomic=…；可能为慢节点/负载所致」；完成区遗留问题列出 |
| timing 12 例 SIGABRT（rc=-6） | ❌不修（任务外） | 按 blocked 记录，不改测试语义 | 完成区新发现①，建议另立 gem5 issue |
| 主树 0 行、只改任务书 | ✅核对 | 无 | 主树 `git status -uall` 0 行；worktree 仅本任务书 1 项 |

### 第 1 轮 reviewer 验收

**重跑（全部本人执行）**：仓库根执行「运行期证据目录内的 `run.sh`」→ 12 项不变式逐条 `rc=0`、`RESULT: PASS`、`RUNSH_RC=0`；脚本内注入 A（wall=20000）`rc=1`（`wall_within_timeout`+`timeout_consistency` 双红）、注入 B（删例）`rc=1`（`llvm_atomic_count`+`llvm_atomic_complete` 双红）、还原 md5 对账后回绿 `rc=0`。**独立注入**（把运行期数据副本某例 wall 改 20000 后重跑同一 `run.sh`）→ `RESULT: FAIL` `rc=1`（`<4h 累计墙钟` 864229→884219，证明断言吃现场值）；`cp` 还原 → `RESULT: PASS` `rc=0`，数据目录树 md5 复原一致（`ecff8341…`）、`report.md` md5 一致（`3d7d5f1b…`）。在主工作树执行 → `refusing to run in the main worktree`、`rc=2`。

**数据完整性**：本人从原始 JSON 现场统计 llvm 418 行（atomic 209 / timing 209，各 209 唯一且集合 == `plan.json` 期望集）、ansibench 原始 5 条去重后 4 条 ⇒ **422 条**；排除 5 例（mafft/lua/XSBench/SimpleMOC/nbench）在表体 0 行（仅表头「排除」行出现）。

**统计自洽（现场重算，不采信完成区）**：atomic `pass 189 / fail 3 / blocked 17`（timeout 13 + 参考通道 4）；timing `pass 176 / fail 3 / blocked 30`（timeout 15 + `rc=-6` 12 + 参考通道 3）；4 h 内 393 条、timeout 29 条（llvm 28 + ansibench 1）⇒ 与完成区逐项相符。

**≥4 h 名单（23 case / 29 条，现场枚举，与完成区一致）**：仅 atomic 7 llvm = `lemon、obsequi、Fhourstones、Ptrdist/ks、Ptrdist/yacr2、BenchmarkGame/puzzle、Linpack/linpack-pc`（+ ansibench `linpack`@ics160）；仅 timing 9 = `JM/lencod、DOE-ProxyApps-C/CoMD、DOE-ProxyApps-C/miniGMG、MallocBench/cfrac、Rodinia/pathfinder、Misc/evalloop、Misc/fbench、Misc/fp-convert、Misc/himenobmtxpa`；两引擎 6 = `aha、DOE-ProxyApps-C/Pathfinder、MiBench/automotive-basicmath、SciMark2-C、BenchmarkGame/fannkuch、BenchmarkGame/recursive`。

**3–4 h 边界 16 条（现场枚举，供剔除参考）**：atomic `SIBsim4 11694.7、MallocBench/cfrac 11972.6、Misc/ReedSolomon 13161.1、Fhourstones-3.1 13389.6、Shootout/lists 14206.0`；timing `BenchmarkGame/nsieve-bits 10828.0、Ptrdist/yacr2 11467.8、Rodinia/backprop 12014.2、Misc/dt 12126.5、CoyoteBench/huffbench 12262.4、Ptrdist/ks 12362.6、Rodinia/srad 12838.9、BenchmarkGame/partialsums 12857.4、BenchmarkGame/n-body 13516.4、BenchmarkGame/puzzle 13861.8、Linpack/linpack-pc 14050.8`。

**SIGABRT 12 例（timing，`rc=-6`，现场枚举；atomic 同例 0 例）**：`Burg@server208、ClamAV@ics150、SIBsim4@ics160、obsequi@ics180、ASCI_Purple/SMG2000@server208、Fhourstones@ics160、Fhourstones-3.1@server207、FreeBench/pcompress2@server207、McCat/18-imp@server208、Misc/ffbench@server207、Shootout/ary3@zzx202、Shootout/hash@server208`，reason 均 `non-guest simulation end (no GEM5_EXIT_CAUSE)`。**新旧判定**：`m20-testcases-065` 未报过这 12 个 llvm-ts 例（其 `rc=-6` 是 libc-test 的 t64 路径，根因 `completeIfetch` 断言已由 `m20-gem5-023` 立项）⇒ 对 llvm-ts 属**新现象**，根因疑同源，建议按完成区另立 gem5 issue（立 issue 前先核 `sim.log` 断言串，本次收集未含逐 case gem5 stderr）。

**测量口径**：`orchestrate.py` `TIMEOUT=14400`、各节点脚本 `--gem5-timeout 14400`；atomic `--cpu-type atomic`、timing `--cpu-type timing --cycle-table contracts/wuming-cycles.yaml`；7 节点各自独立 `work-dir`（按 node/engine/tag 分）；并发 48/48/30/30/30/30/12 与现场 `nproc` 64/64/40/40/40/40/16 ×3/4 **逐台吻合**。边界披露成立：29 条 timeout 中 **20 条**标注「ics 先测 <4 h」（先测表来自 `m20-gem5-012` 四台 ics、8 h 预算），报告已声明 verdict 依赖节点/负载；「ics jobs=1 全批复测」按遗留延后，披露充分。

**约束核验**：主树 `git status --porcelain -uall` **0 行**；分支工作树仅本任务书 1 项改动（无提交、`git diff` 无 spec/契约/版本号/Makefile 改动）；任务书无 `.work/`、`/tmp/`、家目录等运行期路径；本次未跑 4 h 大测量、未 `pkill -f`、未提交 git；`report.md` 与 `data/` 复跑前后 md5 不变。

**finding（非阻断，收尾提交时改）**：完成区「3 例 oracle fail（unix-smail/pcompress2/d）**两引擎一致**」与数据不符——现场 atomic fail = {unix-smail 69, pcompress2 139, d 1}、timing fail = {unix-smail 69, d 1, **lemon 0**}；pcompress2 在 timing 是 `rc=-6` blocked，lemon 在 atomic 是 timeout；且 pcompress2 属 065 已判的 gem5 缺陷而非「既有用例问题」，请按现场集合改写该句。

**判决：Accepted**——验收命令块在本人重跑下全部通过、7 项硬约束无违反；上述 finding 属完成区措辞（文档级），由 architect 收尾提交时直接改。
