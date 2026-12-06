# m20-infra-046: longrace worker 池调度（中心队列 + 固定 worker 数 + 心跳 + 主控机三组前置）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-044`（longrace 首轮问题修复；本任务在其产物 `tools/testcases/longrace_sched.py` 上重写调度层，不改其 worker 协议 / per-case 回填 / 报告落点 / 预构建 / marathon / 单例筛选语义）
**可并行分片**：否（原因：单 worktree 单写者；调度层重写、case 拆单、超时分档、心跳、报告 schema 五者同属 `longrace_sched.py` + `longrace.py` + worker 协议一条编排链，共享同一中心队列与 worker 表状态，无法切不相交文件集）
**预估**：8–10 h（worker 池 + 中心队列重写 ~2.5 h、主控机三组前置接入 ~1 h、case 拆单去打包 + 三平台超时分档 ~1.5 h、心跳判死 ~1.5 h、报告 schema ~1 h、缩小验证 + 门控/证据 `run.sh` 收口 ~2 h，加余量；同类 longrace/跑批任务近 5 件实测中位数）
**档位**：大改（跨并发模型 + 远端 worker 协议 + 报告 schema，复核 ≤60 min）
**状态**：待开始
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

**口径变更（用户 2026-12-06 17:10 / 17:20，覆盖上面第 1 条）**

- ① IDL **只跑 golden 对照 + qemu**（`idl_four_way.py --platforms qemu`），不含 gem5/chipyard；
- ② `qemu-system-tiny` + `tests/inst`；③ `qemu-system-vast` + `tests/arch`（不变）；
- 再各加 **1 例 smoke**：④ gem5 + `tests/inst` 单例、⑤ chipyard + `tests/inst` 单例；
- smoke 用例取首轮有实测墙钟且 PASS 的短例，**避开** `cfxtrap_deny_cfxperm`（= `ISS-m19-008`，open）；
- 五组都 fail-closed，结果写 `preflight.tsv`（group/desc/rc/wall_s/status/log）。

已核实事实（现码证据，勿重复查证）：

- **并发/退出根因**：`longrace_sched.py` `Scheduler.run()`（line 1005）按优先级组起线程、`_node_loop`（line 971）「`_pick_locked` → `_take_locked` → 执行 → `_finish_locked`」循环，退出条件 `if self.stopping and not self.queue: return`（line 982）；`stopping` 在 `run()` 起线程前即置 True（line 1009）。
- **slot 现口径**：`slots_for(cores, vivado)`（line 128）= Vivado ⇒ `cores//4`，否则 `cores*3//4`；动态探测 `_monitor`/`_reprobe`/`_apply_probe`（line 914–968）每 60 s 重查 Vivado 缩/扩容。本任务改为**静态固定 worker 数**（见口径 3），不查 Vivado 进程。
- **节点清单**：`l3_run.py` `DEFAULT_HOSTS`（line 167）= `tao-clab` local 64（主控不参与）、`server207/208` 64、`ics150/160/170/180` 40、`zzx202` 16；Vivado 装在 `zzx202`/`server207`/`server208`（`/tools/Xilinx/2025.1/`）。
- **case 拆单现状**：`items_from_members`（line 524）无历史时经 `catalog_cases`（line 494）按静态清单拆单（`inst`= `tests/inst/**/*.S` 275 例、`arch`= `tests/arch.yaml` 50 例），其余套件无目录可拆退成员级；长 case 单独成组、短 case 经 `_pack_short`（line 477）+ `SHORT_GROUP_MAX_S=900`（line 58）打包——本任务去掉打包。
- **超时现状**：`_case_timeout`（line 458）= `max(MIN_CASE_TIMEOUT_S=60, wall × CASE_TIMEOUT_FACTOR=3)` 上钳 `member_timeout`/`MAX_CASE_TIMEOUT_S=4*3600`；首轮 `ld.o_rrii_ra` 900.07 s timeout 被掐（RTL 单 case 900 s 不够）。
- **worker 协议**：`WorkerExecutor.run_item`（line 711）本地子进程 / 远端 scp `worker.py`+`jobs-<id>.json` 再 `ssh "cd <remote_repo> && timeout -k 10 <timeout+GRACE> python3 worker.py …"`，`cat` 回 `results-<id>.jsonl`；`_remote_timeout`（line 624）= `timeout_s + EXECUTOR_GRACE_S(120) + 60`；`l3_run.WORKER_SRC`（l3_run.py line 732）只认 `inst`/`results` artifact。
- **主控机三组前置对应**：`make check-idl-full`（Makefile line 1659，`idl_four_way.py --platforms qemu,gem5,chipyard`）；`run_inst_tiny.py`（tests/ee-tiny，`DADAO_TEST_PROFILE=tiny --platforms qemu`）；`make check-arch`（Makefile line 2159，`run_arch.py --level all --mode {hmon,smon,umon} --platforms qemu`，DADAO_TEST_PROFILE=vast）。

## 范围

1. **重写调度层为「worker 池 + 中心队列」**：调度器只维护 `pending cases`（中心队列）与 `worker 表`（node / worker_id / heartbeat / last_case / 完成数）；worker（远端持久进程或本地线程/进程）注册 → 申请 1 个 case → 执行 → 上报结果 → 再申请，直到调度器通知「没有新 case」才退出。修掉 `stopping` 提前退出 bug（队列非空即不退出；「没有新 case」由调度器显式通知，而非靠「queue 为空」猜测）。
2. **worker 数固定 116（静态，不查 Vivado 进程）**：带 Vivado 3 台 → `cores//4`（64→16、64→16、16→4），不带 Vivado 4 台 → `cores//2`（40→20×4）；`tao-clab` 主控不参与。移除动态 Vivado 探测/slot 缩扩容逻辑（`_monitor`/`_reprobe`/`slots_history` 可删或改静态），「带不带 Vivado」按节点静态属性判定。
3. **主控机三组前置（fail-closed）**：同步/分发前在主控机跑 ① `make check-idl-full`、② `run_inst_tiny.py`（tiny + tests/inst）、③ `make check-arch`（vast + tests/arch），三组各自 rc=0 记 PASS、任一组 rc≠0 即停（不进入分发）；结果（rc + wall）写报告。
4. **去掉打包、一个 item = 一个 case**：删 `_pack_short`/`SHORT_GROUP_MAX_S` 短组逻辑；静态目录（inst 275/arch 50）与 case 历史（其余套件）均按 case 拆单，无目录可拆且无历史的成员保留成员级回退（不丢 case，`catalog_cases`/`_SELECTOR` 语义保留）。
5. **case 级超时分档（三平台分开，与单例阈值一致）**：QEMU = **1800 s（30 min）**、gem5 = **3600 s（60 min）**、RTL（chipyard）= **7200 s（120 min）**；即 case timeout 与「单例筛选阈值」一致（超出即进 marathon，但 case 本身按此超时；来源：用户 2026-12-05 单例阈值 30/60/120 min）。修 `ld.o_rrii_ra` 类 RTL case 900 s 掐断。
6. **心跳 3 min + 判死重入队**：worker 存活期间每 3 min 心跳一次；调度器对超时 2 个周期（6 min）未心跳的 worker 判死，其当前 case 重新入队（避免永久占用 slot）。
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
4. **心跳判死重入队**：worker 每 3 min 心跳；注入「某 worker 停跳心跳 2 周期」→ 该 worker 判死、其 case 重新入队并被其它 worker 领走、不永久占用（贴心跳时间线 + case 重分配证据）。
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
