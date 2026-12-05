# m20-infra-044: longrace 首轮问题修复（每节点并发 + 18 个 rc=2 定位 + per-case 覆盖）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-042`（longrace 重建：成员编排/报告 schema/覆盖矩阵/单例筛选）、`m20-infra-043`（longrace 节点调度：Vivado 感知 slot + 全局队列 work-stealing；本任务在其产物 `tools/testcases/longrace_sched.py` 上修复，不改其成员级 timeout×3 / 预构建 / marathon 语义）
**可并行分片**：否（原因：单 worktree 单写者；并发修复、rc=2 定位、per-case 回填三者同属 `longrace_sched.py` + `longrace.py` + l3 worker 协议一条编排链，共享同一份调度循环、报告 schema 与远端日志落点，无法切不相交文件集）
**预估**：6–8 h（并发修复 `_node_loop` 按 slot 多线程 ~2 h、18 个 rc=2 逐成员远端核验/分类/修复 ~2.5 h、per-case 回填覆盖全 runnable ~1.5 h、缩小重跑 + 门控/证据 `run.sh` 收口 ~1.5 h，加余量；同类 longrace/跑批任务近 5 件实测中位数）
**档位**：大改（跨并发模型 + 远端 worker 协议 + per-case 回填，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（调度器/worker 协议/报告回填开发 + 单机 fake 节点注入；18 个 rc=2 需 ssh 逐成员核远端 exec 日志；缩小重跑可经 `--only-member` + 派节点）

## 背景

`m20-infra-042/043` 已合入 master，首轮真实 longrace 于 2026-12-06 跑完（报告 `.dadao/tests/longrace/2026-12-06-06/`，`git_commit=e544f5127`）。结果三处不达标，需本任务修复：

1. **每节点串行（并发未生效）**：`nodes.tsv` 每节点 `peak_inflight=1`，但已按节点给 slot（server207/208=16、ics150/160/170/180=30、zzx202=12）。`longrace_sched.py` `Scheduler.run()` 里 `threads = [Thread(target=self._node_loop, args=(node,)) for node in self.nodes]` —— **每节点 1 个线程**，`_node_loop` 是「取一个 → 执行（阻塞）→ 再取」，所以同一时刻每节点最多 1 个 item 在跑，`peak_inflight` 恒 1。slot 只被 `_pick_locked` 当上限检查、从未驱动并发。用户要求负载均衡，未达成。
2. **18 个 rc=2 快速失败**：`manifest.tsv` 28 个 runnable 成员里 6 PASS / 4 rc=1 / **18 rc=2**。多数 rc=2 成员的 member log 形如 `item=…-mNN rc=2 wall≈2.5s log=/home/ubuntu/DADAO-v5/.longrace/logs/sched/…/member-….log`——`log=` 指向**远端** `~/DADAO-v5`（独立仓库）下的路径，远端 worker 快速失败（wall≈2.5 s），需定位是远端仓库未同步/软链/驱动参数还是 worker 协议。
3. **per-case 只覆盖 inst + libc-test**：`cases.tsv` 452 行，仅 inst（38×3=114）与 libc-test（337，仅 user-gem5-se-atomic 一个成员）有 per-case，其余 runnable 成员（embench/ansibench/picolibc/arch/kselftest/ltp/llvm-ts）`cases=0`。

已知事实（现码证据，勿重复查证）：

- **串行根因**：`longrace_sched.py` `run()`（每节点单线程）与 `_node_loop`（取→执行→再取）；`_pick_locked` 已按 `len(inflight) >= slots` 做上限（缩容安全的硬断言在 `_take_locked`）。
- **远端仓库**：`l3_run.py` `REMOTE_REPO = os.environ.get("L3_REMOTE_REPO", "~/DADAO-v5")`（line 177）——远端节点仓库是独立 clone，路径 `~/DADAO-v5`；`DEFAULT_HOSTS` 7 评测节点（server207/208=64、ics150/160/170/180=40、zzx202=16，tao-clab 是 local 主控不参与）。
- **worker 协议**：`longrace_sched.py` `WorkerExecutor.run_item` 远端路径 = scp `worker.py`+`jobs-<id>.json` 到 `<remote_repo>/.longrace/logs/sched/<run-id>/`，再 `ssh "cd <remote_repo> && timeout -k 10 <item.timeout+120> python3 …/worker.py …"`，`cat` 回 `results-<id>.jsonl`；`worker.py` 的 `parse()` 只认 `inst`（`records` 键）与 `results`（`results` 键）两种 artifact schema。
- **per-case 回填**：`WorkerExecutor._augment_cases` 用 `case_parser`（`longrace.py` 提供）在 worker 无 `cases` 时从 runner artifact 回填；仅 `inst`/`libc` 两 schema 走到位，其余成员 artifact schema 未被 worker 识别或命令未产生 `--json-out`。
- **`--only-member scope:suite`** 已存在（`longrace.py` line 1286/505），可用于缩小重跑；`--scheduler {static,workqueue}` 默认 workqueue。
- **`tiny-four-way:idl` rc=2 例外**：wall=193.809 s（非快速失败），274/275（1 例真实不一致），单独归类为真实失败，不并快速失败修复。

## 范围

1. **每节点并发**：`Scheduler.run()` 把「每节点 1 个 `_node_loop` 线程」改为**每节点按 `node.slots` 起 N 个 worker 线程/协程**（或等价线程池），每个 worker 跑「`_pick_locked` → `_take_locked` → 执行 → `_finish_locked`」循环；保持「完成即取 + tail-spread + Vivado 缩容」语义不变：
   - 缩容：`_take_locked` 既有 `len(inflight) >= slots` 硬断言已防超派，空闲 worker 在 slot 降后不再取新任务，在跑的自然结束；
   - 扩容：slot 升后空闲 worker 能继续取（线程数 ≥ 峰值 slot，或按需扩线程）；
   - `peak_inflight` 应接近 slots（至少 >1）。
2. **18 个 rc=2 定位与修复**：逐个核 18 个失败成员的 member log（`.longrace/logs/members/…`）与远端 exec 日志（远端 `~/DADAO-v5/.longrace/logs/sched/…/member-….log`，本地同步/ssh `cat` 取证），分类根因——远端仓库未同步到本分支（脚本/驱动缺失）、远端 `.longrace`/软链缺失、驱动参数错误、worker 协议/artifact schema 不匹配、环境缺依赖——可修的修，不可修的写明并归 `SUITE_ENV`/`PENDING`（不静默当 PASS，也不把环境失败混成真实 rc=2）。`tiny-four-way:idl` 274/275 单独标注为真实不一致（非本任务范围修）。
3. **per-case 覆盖**：确认所有 runnable 成员都能产出 per-case 行（不只 inst/libc-test），覆盖 embench/ansibench/picolibc/arch/kselftest/ltp/llvm-ts；对 artifact schema 不被 `worker.py`/`case_parser` 识别的成员，补齐 schema 映射或 `--json-out` 约定，使 `cases.tsv` 覆盖全部 runnable 成员。
4. **验收重跑**：重跑一轮 longrace（可用 `--only-member` 缩小），验证 `peak_inflight > 1`、18 个 rc=2 降到可解释集合（环境/结构失败显式归类）、`cases.tsv` 覆盖全部 runnable；证据 `run.sh`。
5. **不改 `spec/`、`contracts/`/`.tao/contracts/`、版本号**；不改 longrace 成员级 timeout×3 / 预构建 / marathon / 单例筛选语义；`static` 调度路径不回归。

## 接口规范

- 输入：
  - `tools/testcases/longrace_sched.py`（m20-infra-043 产物：调度循环/slot/work-stealing/worker 协议/报告 schema）。
  - `tools/testcases/longrace.py`（m20-infra-042 产物：成员编排/报告 schema/`case_parser`/`--only-member`/`--scheduler`）。
  - `tools/testcases/l3_run.py`（`DEFAULT_HOSTS`/`parse_hosts`/`REMOTE_REPO`/`_ssh`/`WORKER_SRC`，只读引用单一真源）。
  - 首轮报告 `.dadao/tests/longrace/2026-12-06-06/`（`nodes.tsv`/`manifest.tsv`/`members.tsv`/`cases.tsv`/`meta.json`）与成员/远端 exec 日志（`.longrace/logs/…`）。
  - 远端节点仓库 `~/DADAO-v5`（独立 clone）及其 `.longrace/logs/sched/…`（ssh 取证）。
- 输出：
  - 修复后的 `longrace_sched.py`（每节点并发）与 `longrace.py`/worker 协议（per-case 回填 + rc=2 归因），改动最小、不新增并行通道（复用 l3_run worker 协议）。
  - 缩小重跑后的报告与证据 `run.sh`（运行期证据目录内，固定名）。
- 约束：
  - **独立 worktree（分支 `m20-infra-044`）**；实现阶段不提交 git（由 architect 收尾显式 staging 提交）。
  - **不改 `spec/`、`contracts/`/`.tao/contracts/`、版本号**；不改成员级 timeout×3 / 预构建 / marathon / 单例筛选语义；`static` 路径行为与现有一致（不回归）。
  - Vivado 检测保持**精确**（进程名/cmdline），禁宽泛 `pkill -f`/`pgrep -f <通用名>`；进程清理只限自己的进程组。
  - 还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`；禁 `git add -A`。
  - 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无具体运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」；日志 `<TASK-ID>-<purpose>.log`。
  - 长跑（>10 min）必须后台 + 落 PID/日志；跑前查磁盘与负载（`remote.py status`/`make check-disk`）；测试并发 = 本机核数 × 3/4；节点仓库修改只在主控机，远端只跑评测。

## 验收标准

1. **每节点并发注入**：fake 节点（如 `fake-a:local@4`，slots=3）跑多 item，验证同一节点 `peak_inflight ≥ 2`（接近 slots）、时间线上两个 item 的 `start` 在同一节点重叠；贴时间线真实输出。
2. **缩容不超派**：动态 slot 注入（Vivado 出现 → slot 降），验证 `_take_locked` 硬断言与 `inflight <= slots` 全程成立（贴 `slots_history` + timeline 证据）。
3. **rc=2 归因表**：18 个 rc=2 成员逐条给出「根因 + 证据（远端 exec 日志片段/ssh 取证）+ 处置（已修 / 归 SUITE_ENV / 归 PENDING / 真实失败）」，`tiny-four-way:idl` 单独标注 274/275；贴真实日志片段。
4. **per-case 覆盖**：缩小重跑后 `cases.tsv` 覆盖全部 runnable 成员（不只 inst/libc-test），每成员 `cases>0`（结构不适用/环境失败的成员以显式归类行说明，不静默缺行）；贴 `cases.tsv` 行数与各成员覆盖。
5. **缩小重跑达标**：`--only-member` 缩小重跑一轮，`nodes.tsv` 每节点 `peak_inflight > 1`、rc=2 降到可解释集合、`cases.tsv` 覆盖全 runnable；贴报告片段。
6. **门控**：`make check`（L1 静态 + 冒烟）受影响项 rc=0；`make check-knowledge-refs`（或 `check_knowledge_refs.py`）rc=0（无具体 `.work/**` 路径）；`longrace_sched --self-test` 与 `longrace --self-test` rc=0；五门控受影响项 rc=0。
7. **注入可达 FAIL（每条有反例）**：并发/缩容/per-case 回填各有「红 → `cp`+md5 还原 → 绿」，禁恒真、禁两支同结果。
8. **证据**：一条 `run.sh` 跑完全部验收项；`run.sh` 在主工作树执行须拒跑（rc≠0）。

## 待裁定 / 说明

1. **首轮数据与现象（供用户醒来查看，2026-12-06-06 报告）**：
   - wall **4147.74 s**（69 min）、budget OK（28800 s，`budget_status=OK`）；`git_commit=e544f5127`。
   - `manifest.tsv` 28 个 runnable 成员：**6 PASS（rc=0）**（tiny-qemu-system inst/embench、tiny-gem5-fs inst、vast-qemu-system arch、vast-gem5-fs arch、vast-chipyard arch）、**4 rc=1**（tiny-chipyard inst/embench/picolibc、user-gem5-se-atomic libc-test）、**18 rc=2**。
   - `nodes.tsv`：7 节点全部 `peak_inflight=1`（slots 给了 16/16/30/30/30/30/12 却每节点串行）；`zzx202` 独跑 13 item、wall=4146.99 s 拖满整轮，其余节点 wall≈157–1816 s 早退。
   - `cases.tsv`：452 行，仅 inst（114）+ libc-test（337）有 per-case；`tiny-four-way:idl` 274/275（1 例真实不一致）。
2. **关键假设（本任务要验证/证伪）**：远端 `~/DADAO-v5` 是**独立仓库**（非主控 `/mnt/tao/DADAO-v5` 的挂载），`.longrace` 与 `tests/ee-user/`（user 驱动）等**需远端存在且同步到本分支代码**；18 个 rc=2 里「快速失败 wall≈2.5 s + `log=` 指向远端路径」的高度怀疑远端仓库未同步 / 脚本缺失（`python3 <missing>.py` 退出码恰为 2）。工程师须 ssh 逐成员取证确认，不臆断。
3. **rc=2 归因口径**：`SUITE_ENV` = 远端环境缺依赖/仓库未同步（可解释、不计真实回归）；`PENDING` = 依赖未就绪（如 `m20-gem5-021`）；真实失败 = 语义不一致（如 four-way 274/275）。最终把「18 个 rc=2」收敛到这三类之一，不得以重试掩盖根因。
4. **并发线程数口径**：每节点 worker 线程数 ≥ 峰值 slot（动态 Vivado 缩扩容时用「固定上限线程 + `_take_locked` 硬断言」保缩容安全），避免缩容后空转线程泄漏 slot 记账；具体实现（固定 N 线程 vs 按 slot 增减）由工程师定并写进说明，但必须满足验收 1/2。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审
（工程师自审 subagent 的意见、问题、判决及 finding 处置）

#### 第 1 轮 reviewer 验收
（审查者独立验证的重跑记录、约束核验、判决；Needs Revision 返工后，下一轮标 `第 2 轮`）
