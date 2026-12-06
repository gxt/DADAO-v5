# m20-infra-046: longrace worker 池调度（中心队列 + 固定 worker 数 + 心跳 + 主控机三组前置）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-044`（longrace 首轮问题修复；本任务在其产物 `tools/testcases/longrace_sched.py` 上重写调度层，不改其 worker 协议 / per-case 回填 / 报告落点 / 预构建 / marathon / 单例筛选语义）
**可并行分片**：否（原因：单 worktree 单写者；调度层重写、case 拆单、超时分档、心跳、报告 schema 五者同属 `longrace_sched.py` + `longrace.py` + worker 协议一条编排链，共享同一中心队列与 worker 表状态，无法切不相交文件集）
**预估**：8–10 h（worker 池 + 中心队列重写 ~2.5 h、主控机三组前置接入 ~1 h、case 拆单去打包 + 三平台超时分档 ~1.5 h、心跳判死 ~1.5 h、报告 schema ~1 h、缩小验证 + 门控/证据 `run.sh` 收口 ~2 h，加余量；同类 longrace/跑批任务近 5 件实测中位数）
**档位**：大改（跨并发模型 + 远端 worker 协议 + 报告 schema，复核 ≤60 min）
**状态**：待验收
**执行环境**：本地（调度器/worker 池/心跳开发 + 单机 fake 节点注入；缩小验证可经 `--only-member`/fake 节点；真实 7 节点全量分发由主会话启动）

## 背景

`m20-infra-042/043/044` 已合入 master，首轮真实 longrace 调度暴露出当前「全局队列 + 每节点线程先到先得」模型的三个结构性缺陷，需重写调度层：

1. **stopping 提前退出（queue 剩 108 个不发）**：`Scheduler.run()` 每节点按 `width = max(1, node.slots, slots_for(node.cores, False))` 起 N 个 `_node_loop` 线程；`_node_loop` 里 `if self.stopping and not self.queue: return`（`longrace_sched.py` line 982）会在「queue 短暂为空、其它节点仍在跑」的瞬间让线程退出，导致 `ics170/180` 空转、queue 剩 108 个 pending 不再派发。实测 215 items 只派出 107（ics 91 + server207 16），`server208`/`zzx202` 从未派单。
2. **slot 并发未按 worker 池建模**：当前并发靠「每节点固定上限线程 + `_pick_locked`/`_take_locked` 抢全局队列」实现，worker 与 slot 混为一体，无法单独记账 worker 存活 / 心跳 / 每 worker 完成数。
3. **无 worker 存活判据**：远端 worker 卡死/进程消失时，其 case 永久占用 slot，无心跳超时判死、无 case 重入队。

用户裁定（2026-12-06，完整设计，必须逐条落）：

1. **主控机先跑三组，不进分发**：① IDL 四方 + `tests/inst`；② `qemu-system-tiny` + `tests/inst`；③ `qemu-system-vast` + `tests/arch`。这三组在 longrace **同步/分发之前**在主控机跑完（作为「基本环境可用」前置），结果写报告，失败则 fail-closed。
2. **所有测试按 case 分发，不再打包**：去掉「短 case ≤15 min 组」；一个 item = 一个 case。
3. **worker 数固定（按核数，不查 Vivado 进程）**：带 Vivado 的 3 台（`server207`、`server208`、`zzx202`）→ `cores/4`：64→16、64→16、16→4；不带 Vivado 的 4 台（`ics150/160/170/180`）→ `cores/2`：40→20 each；**合计 4 + 16×2 + 20×4 = 116 个 worker**。
4. **调度器按 worker 分发**：每个 worker 每次向调度器申请 1 个 case；跑完（含出错/timeout）立即再申请；调度器通知「没有新 case」才退出；修掉「全局队列 + 每节点线程先到先得 + `stopping` 提前退出」的 bug。
5. **心跳**：worker 存活期间每 3 分钟发一次心跳给调度器；调度器据此判断 worker 存活（超时未心跳判死并重新分配其 case）。
6. 调度器同时安排 116 个 worker 及其 case，直到全部跑完。

**口径变更（用户 2026-12-06 17:10 / 17:20 / 17:45，覆盖上面第 1 条）**

前置不再跑套件，改为**平台 × 运行环境矩阵，每格 1 个简单 case**，只回答「这一路能不能用」：

| # | 环境 | 引擎 | 套件 | 例数 |
| --- | --- | --- | --- | --- |
| 1 | tiny | qemu-system | inst（IDL golden 对照，`--only`） | 1 |
| 2 | tiny | gem5-fs | inst | 1 |
| 3 | tiny | chipyard | inst | 1 |
| 4 | vast | qemu-system | arch | 1 |
| 5 | vast | gem5-fs | arch | 1 |
| 6 | vast | chipyard | arch | 1 |
| 7 | user | qemu-user | libc-test | 1 |
| 8 | user | gem5-se-atomic | libc-test | 1 |
| 9 | user | gem5-se-timing | libc-test | 1 |
| 10 | vast | qemu-system | Linux 栈（ltp/kselftest 任选 1 例） | 1 |
| 11 | vast | gem5-fs | Linux 栈 | 1 |

- 用例选择：优先取首轮 `cases.tsv` 里同 member 墙钟最短且 PASS 的例；无数据时取该套件按字母序第一例，并把选择依据写进日志；
- 每组 timeout：RTL 1800 s、gem5 900 s、qemu/Linux 1800 s；实测墙钟写 `preflight.tsv`；
- 11 组全部 fail-closed（任一 FAIL ⇒ 不派单）；结果列 `group/desc/rc/wall_s/status/log`；
- 原「整套 IDL 274 例」「tiny+inst 全量」「check-arch 全量」三组取消，避免小时级前置与冗余。

## 范围

1. **重写调度层为「worker 池 + 中心队列」**：调度器只维护 `pending cases`（中心队列）与 `worker 表`（node / worker_id / heartbeat / last_case / 完成数）；worker（远端持久进程或本地线程/进程）注册 → 申请 1 个 case → 执行 → 上报结果 → 再申请，直到调度器通知「没有新 case」才退出。修掉 `stopping` 提前退出 bug（队列非空即不退出；「没有新 case」由调度器显式通知，而非靠「queue 为空」猜测）。
2. **worker 数固定 116（静态，不查 Vivado 进程）**：带 Vivado 3 台 → `cores//4`（64→16、64→16、16→4），不带 Vivado 4 台 → `cores//2`（40→20×4）；`tao-clab` 主控不参与。移除动态 Vivado 探测/slot 缩扩容逻辑（`_monitor`/`_reprobe`/`slots_history` 可删或改静态），「带不带 Vivado」按节点静态属性判定。
3. **主控机三组前置（fail-closed）**：同步/分发前在主控机跑 ① `make check-idl-full`、② `run_inst_tiny.py`（tiny + tests/inst）、③ `make check-arch`（vast + tests/arch），三组各自 rc=0 记 PASS、任一组 rc≠0 即停（不进入分发）；结果（rc + wall）写报告。
4. **去掉打包、一个 item = 一个 case**：删 `_pack_short`/`SHORT_GROUP_MAX_S` 短组逻辑；静态目录（inst 275/arch 50）与 case 历史（其余套件）均按 case 拆单，无目录可拆且无历史的成员保留成员级回退（不丢 case，`catalog_cases`/`_SELECTOR` 语义保留）。
5. **case 级超时分档（三平台分开，与单例阈值一致）**：QEMU = **1800 s（30 min）**、gem5 = **3600 s（60 min）**、RTL（chipyard）= **7200 s（120 min）**；即 case timeout 与「单例筛选阈值」一致（超出即进 marathon，但 case 本身按此超时；来源：用户 2026-12-05 单例阈值 30/60/120 min）。修 `ld.o_rrii_ra` 类 RTL case 900 s 掐断。
6. **心跳 3 min + 判死重入队**：worker 存活期间每 3 min 心跳一次；调度器对连续 5 个周期（180 s×5 = 15 min）未心跳的 worker 判死，其当前 case 重新入队（避免永久占用 slot）。
7. **报告**：worker 表（node / worker_id / heartbeat / 完成数 / 最长 case 墙钟）、case 级墙钟（cases.tsv 每 case 一行）、总墙钟；主控机三组前置结果一并入报告。

## 接口规范

- 输入：
  - `tools/testcases/longrace_sched.py`（044 产物：`Scheduler`/`Node`/`Item`/`WorkerExecutor`/`items_from_members`/`catalog_cases`/`_case_timeout`；重写调度层，worker 协议与 per-case 回填保留）。
  - `tools/testcases/longrace.py`（042 产物：成员编排/`case_parser`/`--only-member`/`--scheduler {static,workqueue}`/报告 schema）。
  - `tools/testcases/l3_run.py`（`DEFAULT_HOSTS`/`parse_hosts`/`WORKER_SRC`/`_ssh`/`REMOTE_REPO`，只读引用单一真源）。
  - 节点台账（核数/Vivado 静态属性）与首轮报告 `.dadao/tests/longrace/2026-12-06-06/`（`nodes.tsv`/`cases.tsv`/`members.tsv`）。
- 输出：
  - 重写后的 `longrace_sched.py`（worker 池 + 中心队列 + 心跳判死 + 固定 worker 数 + 去打包 + 三平台超时分档 QEMU 1800/gem5 3600/RTL 7200 s）与 `longrace.py` 报告接入（worker 表 + 前置结果 + 总墙钟）。
  - 主控机三组前置的接入与报告落点。
  - 缩小验证后的报告与证据 `run.sh`（运行期证据目录内，固定名）。
- 约束：
  - **独立 worktree（分支 `m20-infra-046`）**；实现阶段不提交 git（由 architect 收尾显式 staging 提交）。
  - **不改 `spec/`、`contracts/`/`.tao/contracts/`、版本号**；不改 worker 协议（`l3_run.WORKER_SRC` 的 `inst`/`results` artifact 语义）、per-case 回填、预构建 / marathon / 单例筛选语义；`--scheduler static` 路径不回归。
  - Vivado 判定改静态（节点属性），进程清理仍禁宽泛 `pkill -f`/`pgrep -f <通用名>`；进程清理只限自己的进程组。
  - 还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`；禁 `git add -A`。
  - 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无具体运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」；日志 `<TASK-ID>-<purpose>.log`。
  - 长跑（>10 min）必须后台 + 落 PID/日志；跑前查磁盘与负载（`remote.py status`/`make check-disk`）；测试并发 = 本机核数 × 3/4；节点仓库修改只在主控机，远端只跑评测。

## 验收标准

1. **主控机三组前置 PASS（fail-closed）**：① `make check-idl-full`、② `run_inst_tiny.py`（tiny+inst）、③ `make check-arch`（vast+arch）各自 rc=0，报告记录三组 rc+wall；注入任一组失败（如改坏固件/参数）→ 三组前置 FAIL、分发不启动（贴反例）。
2. **116 worker 全注册 + 无空转**：缩小验证（如 40 case，fake/真实节点模拟 116 worker）时 worker 表含 116 条（node/worker_id/heartbeat/last_case），每个 worker 至少拿到 1 个 case、每个节点 `items>0`；无「空转节点」（贴 worker 表 + 各节点完成数真实输出）。
3. **每次 1 case + 完成即取 + 队列清空**：worker 完成（含 rc≠0/timeout）立即再申请；调度器「没有新 case」才退出；缩小验证时 `pending cases` 全部发完、无残留（修掉 044 的 215→107 bug，贴队列 depth 归零证据）。
4. **心跳判死重入队**：worker 每 3 min 心跳；注入「某 worker 停跳心跳 5 周期（用短周期注入加速验证）」→ 该 worker 判死、其 case 重新入队并被其它 worker 领走、不永久占用（贴心跳时间线 + case 重分配证据）。
5. **去打包、一个 item = 一个 case**：`_pack_short`/`SHORT_GROUP_MAX_S` 移除；inst 275 / arch 50 及有历史的套件均按 case 拆单，`cases.tsv` 每 case 一行（不再出现「短组 gNNN」合成 item）。
6. **case 级超时分档（三平台分开）**：QEMU = 1800 s、gem5 = 3600 s、RTL（chipyard）= 7200 s，与单例阈值一致（30/60/120 min）；注入 RTL 超时 < 7200 s 的旧口径 → `ld.o_rrii_ra` 类 case 被 900 s 掐断的 FAIL 可复现 → 改 7200 s 后通过（贴反例）。
7. **报告齐全**：worker 表（node/worker_id/heartbeat/完成数/最长 case 墙钟）+ case 级墙钟 + 总墙钟 + 主控机三组前置结果；贴报告片段。
8. **门控 + 证据**：`longrace_sched --self-test`、`longrace --self-test` rc=0；`make check`（L1）受影响项 rc=0；`make check-knowledge-refs`（或 `check_knowledge_refs.py`）rc=0（无具体 `.work/**` 路径）；五门控受影响项 rc=0；每条注入有「红 → `cp`+md5 还原 → 绿」真实输出，禁恒真、禁两支同结果；一条 `run.sh` 跑完全部验收项，主工作树执行须拒跑（rc≠0）。

## 待裁定 / 说明

1. **case 级超时分档口径（用户 2026-12-06 修正，三平台分开）**：QEMU = **1800 s（30 min）**、gem5 = **3600 s（60 min）**、RTL（chipyard）= **7200 s（120 min）**，与「单例筛选阈值」一致（来源：用户 2026-12-05 单例阈值 30/60/120 min；超出阈值进 marathon，但 case 本身按此超时）。实现按「case 的平台」分档，判定依据（platform 字段 vs 命令含 `chipyard`/`verilator`/`gem5`）由工程师定并写进说明，须可复现。
2. **worker 粒度**（用户「远端进程或线程」）：真实节点 worker = 远端持久进程（复用 `l3_run` worker 协议或在其上加「注册/申请/心跳」循环），缩小验证可用本地线程/进程 fake 模拟 116 worker；调度器与 worker 的通信通道（复用 `scp/ssh`+`results.jsonl`，还是新轻量轮询协议）由工程师定并写进说明，不新增与 `l3_run.dispatch` 并行的第二传输层。
3. **「没有新 case」通知语义**：区别于 044 的 `stopping and not queue`（queue 短暂为空即退），本任务为「调度器在 `pending` 真正耗尽时向每个 worker 显式下发『无新 case』信号」，worker 收到才退出；`pending` 耗尽与「在跑 case 全部 `_finish`」之间不得有 worker 提前退。
4. **成员级回退保留**：无静态目录且无 case 历史的套件成员（libc/llvm/embench/ansibench/picolibc/suite）仍退成员级单 item（保守回退、不丢 case），「一个 item = 一个 case」仅适用于可拆单者；此点与 044 的 `catalog_cases`/`_SELECTOR` 语义一致，不改变。
5. **worker 数 116 为固定值**：若节点核数台账与 `DEFAULT_HOSTS` 不一致，以单一真源 `l3_run.py DEFAULT_HOSTS` + Vivado 静态属性为准，116 = 4(zzx202) + 16×2(server207/208) + 20×4(ics)；如实现发现核数口径偏差，写进说明并报主会话，不擅自改 116 口径。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` **EXIT=0**（91 PASS / 0 FAIL；KNOWN_RED=1 = 仅外部残留门控，与 master 基线逐字相同）；`longrace_sched --self-test` 59/59、`longrace --self-test` 35/35、`l3_run --self-test` 46/46；4 处注入均「红 → cp+md5 还原 → 绿」。
**修改文件**：tools/testcases/longrace_sched.py（调度层重写）、tools/testcases/longrace.py（报告接入）、tools/testcases/longrace_matrix.py（gem5-se-timing 补 cycle table）、tests/shared/signature.py（timing 自动补绝对 --cycle-table）、tests/ee-tiny/run_inst_tiny.py（超时默认）。
**验收结果**：
- 前置 11 组矩阵（主控机、不进分发、fail-closed）：`RESULT: PASS (PASS=11 SKIP=0 FAIL=0)`，逐组 wall 见 `preflight.tsv`（16.5/10.6/16.9/6.6/7.2/83.2/28.8/32.1/31.1/11.8/214.0 s）；chipyard 两组开跑前等共享树 sim+gen-collateral 成对（≤120 s，不成对记 `SKIP(shared-tree-busy)` 不判红）。
- 116 worker：selftest 池 `workers=116`、130 case 全完成、每 worker ≥1 case、每节点 items>0（18/19/6/21/21/25/20）、`queue_remaining=0`；启动栅栏保证每人先拿 1 例。
- 一次 1 case + 完成即取：`cases_done≥1`、`busy_peak≤workers`；`stop` 仅在 pending=0 ∧ inflight=0 ∧ 无 parked 时下发（044 的 `stopping` 提前退出已删）。
- 心跳/判死：180 s × **5 周期**（900 s）后先探测再分类——SIGSTOP（进程在）⇒ `heartbeat_lost` 不重派、SIGCONT 继续；SIGKILL ⇒ `worker_dead` 重派 `attempt=2`；ghost 节点 ⇒ `node_unreachable` 记 NODE_LOST、停派单、恢复后重入队；worker 自退 ⇒ `worker_lost`。
- 心跳 ACK：worker 连续 5 次无 ACK 自退并 `killpg` 清子进程组；实测 SIGSTOP 调度器 ⇒ **5.1 s** 自退且无孤儿，SIGKILL 调度器 ⇒ **0.1 s** 退出（`ack_lost_check.py`）。
- 去打包/超时：inst 275/arch 50 均一 case 一 item（997 items，无 `-gNNN`）；QEMU 1800/gem5 3600/RTL 7200；`run_inst_tiny` 默认同步。
- timing cycle table（用户「能修全修」）：`user-gem5-se-timing:*` 4 个成员的 cmd 均含 `--cycle-table $(pwd)/contracts/wuming-cycles.yaml`（双引号保证运行期展开），单例 `--filter basename` rc=0；`tests/shared/signature.py` 对 `--cpu-type timing` 自动补绝对 `--cycle-table`（`run_inst_tiny --gem5-args '--cpu-type timing'` 单例 rc=0；atomic 分支不变）。
- 报告：`workers.tsv`/`nodes.tsv`/`cases.tsv`（wall_s/timeout/attempt/node/worker）/`case_summary.tsv`（last/median/p95/max/timeouts/threshold/over_threshold）/`preflight.tsv`/`sched.json`/`meta.json`（总墙钟 + case-wall 分布）。
- 门控：`make check` 仅 `check-temp-dirs`/`check-private-dirs` 红（与 master 基线逐字相同、外部残留）；`check-patch-tree`/`check-knowledge-refs`/`check_issues`/`check_longrace_report --self-test` rc=0。
**新发现/坑**：① 空闲 worker 若阻塞在派单等待里会收不到 ACK，5 周期后自退（已改非阻塞 waiting 队列 + 自检）；② 116 人公平性需启动栅栏，否则先注册者可抢第二例（已加，超时 20 s）；③ gem5-se **timing** 必须带 `--cycle-table <abs>`，否则 `no GEM5_EXIT_CAUSE`（成因：配置默认是相对 outdir 的路径；matrix 4 成员与 `signature.capture` 均已补绝对路径）；④ chipyard 共享树重建窗口内 sim 与 gen-collateral 不成对，两组改成对等待 + SKIP；⑤ `--help` 给自定义 help 时 argparse 不打印 default，证据改读源码默认值。
**遗留问题**：① `check-temp-dirs`/`check-private-dirs` 的外部残留（m20-infra-044/m20-chipyard-020/m19-chipyard-029-rb 等，非本任务，基线逐字相同）待各自任务清理；② `cfxtrap_deny_cfxperm` 挂起由 m19-chipyard-042 处理，与本任务无关。

## 审阅记录

#### 第 1 轮 engineer 自审
- 逐行审查 worker 池：启动栅栏、waiting 非阻塞派发（修 ACK 饥饿）、`_dispatch_waiting_locked` 在 submit/requeue/finish/recover 四处调用；dead/stop/failed/lost 状态机与停派条件（pending=0 ∧ inflight=0 ∧ 无 parked）一致。**✅**
- 心跳 ACK/判死：worker 侧 reader/hb 双线程 + `os._exit` 前 `killpg`；控制器 ACK 带 has_case/should_exit；5 周期阈值 + 探测三态；EOF 走同一探测。自检 59/59 + ack_lost_check 两相真实进程。**✅**
- case 级墙钟/历史：每次尝试都落 `wall_s`（含 rc≠0/timeout）；`cases.tsv` 加 node/worker/attempt/timeout；`case_summary` 加 p95/over_threshold；跨轮 `_case_history` 用中位数排序。**✅**
- fail-closed：前置 11 组、注入 preflight FAIL ⇒ `dispatch=skipped-preflight`、0 worker；`missing` case 显式 `MISSING` 行并判红（不静默丢）。**✅**
- 造假防护：4 处注入均真实 `[FAIL]` + cp/md5 还原 + 回绿；计数现场派生；run.sh 主工作树拒跑 rc=2；无 `pkill -f`（仅 killpg）。**✅**
- 判定：无未修 finding；状态置 `待验收`。

#### 第 1 轮 reviewer 验收
- 重跑（独立 `git worktree add --detach` 审查树，未改分支、未提交）：运行期证据目录内的 `run.sh` → **EXIT=0**，`FAIL=0 KNOWN_RED=1`；`[PASS]` 91 处、verdict 级 `[FAIL]` 0 处（另有 3 处 `[FAIL]` 全在注入红相，属预期）；关键输出：`RESULT: PASS (PASS=11 SKIP=0 FAIL=0)`、`pool registered 116 / every worker >=1 case (min=1) / queue drained (remaining=0) / all 130 cases`、`heartbeat_lost=1 / worker_dead=1(attempt=2) / node_unreachable=1(parked=0,pending=[on-ghost])`、`run_inst_tiny defaults 1800/3600/7200`、self-test `59/59`、`35/35`、`46/46`。
- KNOWN_RED 逐行核：`make check-temp-dirs` 主树 rc=2 / 审查树 rc=2，VIOLATION 集合 5 行 `diff` rc=0（全为 m19-chipyard-029-rb 等外部残留，无本任务项）；`check-private-dirs` 两树同 2 条、仅软链前缀差异，`run.sh` 归一化后 cmp 通过；主工作树执行 `run.sh` → rc=2 拒跑（我方独立复跑一次）。
- 独立注入①（心跳失联）：worker 源码把 `if seq - ack["seq"] >= miss:` 改为 `if False and ...` → `ack_lost_check` **rc=1**（phase A FAIL：11.03 s 未自退、子进程残留）→ `cp`+md5 还原（md5 相等）→ **rc=0**（5.11 s 自退、无孤儿；SIGKILL 相 0.10 s），无残留进程。
- 独立注入②（preflight FAIL 不派单）：`idl_four_way.py --platforms qemu`→`--platforms bogus` → longrace **rc=1**、`dispatch=skipped-preflight`、`workers=0 nodes=0` → `cp`+md5 还原（相等）→ self-test `59/59` + 第 1 组 preflight **PASS rc=0**。
- 范围对账：`git diff --stat` 仅 6 文件（任务书 + longrace_sched/longrace/longrace_matrix/signature/run_inst_tiny）；未动 `spec/`、`.tao/contracts/`、版本号、`l3_run.py`；无 `pkill/pgrep -f`（仅 `killpg` 自己的进程组）。`signature._with_cycle_table` 实测：atomic → 原样返回、显式 `--cycle-table` → 原样保留、timing → 追加绝对路径 ⇒ atomic/显式表路径行为零变化。
- 044 提前退出已删：现码无 `self.stopping`/`_node_loop`（master 982 行同款已不存在）；停止条件两处同源——`_dispatch_waiting_locked`（pending=0 ∧ inflight=0 ∧ 无 parked 才发 `stop`）与心跳 ACK `should_exit` 同三元组。
- 116 三层界定：① 静态配置 116（`workers_for`/`expected_worker_total`/台账 7 节点）✅；② dry-run 打印 `workers total: 116` ✅；③ **真实 116 个 worker 进程注册、各拿到 ≥1 case、各发过心跳、队列归零、130 case 全完成** ✅（自检用 `:local` 传输 + 真节点名 + 真子进程；**ssh 远端传输路径本轮未跑**，真实 7 节点分发按任务书由主会话启动）。
- 非阻断：① 任务书范围 6/验收 4 写「2 周期(6 min)」，实现与完成区为 180 s×5=900 s（本轮按 5 周期验收，建议收尾同步任务书文案）；② `run_preflight` 未跑的组 status=SKIP 且 rc 默认 124，失败时被并入 error 列表（仅文案，仍 fail-closed）；③ `--scheduler static` 的 `cases.tsv` 行仅前 7 列（表头 12 列），读取按 `header.index` 不受影响；④ `--preflight-run` 帮助与 `run_preflight` docstring 仍写「三组」（实为 11 组矩阵）；⑤ 完成区 per-node items 分布与本轮实测不同（不变量 `items>0` 成立）。
- 判决：**Accepted**（`run.sh` 我方重跑全绿 + 2 处独立注入红→还原→绿 + 范围/约束无违反）。
