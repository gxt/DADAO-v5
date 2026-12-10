# m20-infra-065: 116 worker 启动受 sshd `MaxStartups` 限制（20 并发失败率 75%）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-061` 复核
**可并行分片**：否
**预估**：2–3 h
**档位**：中改
**状态**：已验证
**执行环境**：本地 + 节点

## 背景（2026-12-07 `m20-infra-061` 复核实测）

节点容器 sshd 用默认 `MaxStartups 10:30:100`（已在 ics150/server207 确认）。复核探针：

- **10 个并发 ssh ⇒ 0 失败**（跑 2 次）；
- **20 个并发 ssh ⇒ 3/4 失败**（`Connection closed`）。

而 `m20-infra-046` 的 worker 池是「每节点 worker 数 = 核数/2（ics 20、server 16、zzx 4）」**同时**起 ssh。第六轮 116 个最终都注册成功（靠 046 的重启重连兜底），但启动阶段大量失败重试，既慢又不稳。

## 范围

1. **分批启动**：worker spawn 按节点做并发上限（如每节点同时 ≤6 个 ssh，其余排队），或全局 `stagger_s` 生效；
2. **连接复用（优先）**：同一节点的多个 worker 复用一条 ssh（`ControlMaster`/`ControlPersist`）或多路通道；若实现代价高，退化为分批；
3. 失败重连保留（045/046 既有），但**不得靠重试掩盖**：启动阶段失败应在日志里明确计数；
4. 不改 worker 数与节点分配口径（046 的 16/16/4 + 20×4）。

## 验收

1. 7 节点各按设计数（20/16/4）启动 ⇒ `Connection closed` 计数为 0（或 ≤1 且自动恢复），116 全注册耗时下降（贴前后对比）；
2. 注入：把并发上限调回 20 ⇒ 复现 `Connection closed`（可达 FAIL）；
3. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL。

## 约束

不改 spec/契约/版本号；不提交 git。

## 完成区

**测试结果**：通过全部；运行期证据目录内的 `run.sh` A/B/C/D 四段 PASS（rc=0）——A 默认：116/116 注册、`Connection closed`=0、总拒绝=0、`startup_ready_s=6.111`；B 注入旧行为（关复用+并发 20）：`Connection closed=25`、总拒绝 25、`startup_ready_s=92.4`（可达 FAIL）；C 还原：116/116、0/0、`startup_ready_s=6.119`；D 复用不可用（超长 ControlPath）⇒ 仅分批兜底：116/116、0/0、`startup_ready_s=7.992`。`longrace_sched --self-test` 138/138、`longrace --self-test` 46/46。
**修改文件**：`tools/testcases/longrace_sched.py`（每节点预建 ceil(workers/8) 条 ControlMaster ≤8 会话/条；每节点启动并发名额默认 6；stderr 拒绝按类计数进事件/sched.json/run.log；报告新增 registered/startup_ready_s/ssh_mux/spawn_max_per_node/transport；self-test 新增并发门控与字段用例）；`tools/testcases/longrace.py`（run.log 打 startup transport 行）。运行期证据/日志目录（不入库）。
**验收结果**：7 节点按 20/16/4 + 20×4 启动，ControlMaster 数 3/3/2/2/3/3/1（ics 3、server 2、zzx 1），116 全注册 6.1 s（旧行为 92.4 s；兜底 8.0 s）；主树跑证据脚本 rc=2 拒绝（自检）；整轮注入→FAIL→还原→回绿真实输出见证据日志。
**新发现/坑**：① sshd 除 `MaxStartups 10:30:100` 外还有 **`MaxSessions 10`**（实测三节点均 10）——单条 ControlMaster 承载 20 会话会有 10 条报 `Session open refused by peer`，故必须按 ceil(workers/8) 拆多条 master；该串已纳入拒绝计数，禁止靠重启掩盖。② ControlPath 是 unix socket（~108 字节上限），深 worktree 下要 `LONGRACE_CM_DIR` 指短目录。③ 注册耗时的剩余大头是既有 `stagger_s`（单节点 20 worker ×0.15 s、封顶 5 s），不是握手。④ master 只由 `-fN` 预建、run 结束 `-O exit` + 删 socket，禁用名字杀进程。
**遗留问题**：无（完整 L3 跑批非本任务验收项；本轮只验证启动/注册）。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `_mux_*`/`_ensure_ssh_master`/`_ssh_opts`/并发门控/拒绝计数/`run()` 收尾，并以真实 7 节点启动探针复验。

- 逻辑：门控覆盖 spawn→ready（失败/退出释放），最多 6 条未注册 ssh；master 失败自动退化为直连 + 门控；worker 按 `index % masters` 分摊，存活 master 缺失时该 worker 直连。
- 防造假：拒绝计数现场从 stderr 新增段派生，与证据脚本 grep 实计数两侧对账；注入只改环境变量、不改源码，B 段 ~31 次拒绝可复现；`run.sh` 头部主工作树自检 rc=2。
- 兜底：超长 ControlPath ⇒ 0 条 master、每节点 ≤6 直连，116 注册 8.0 s、0 拒绝（phase D）。
- 范围：仅 2 个工具文件；未动 spec/契约/版本号、worker 数与分配口径。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 单 master 方案在 `MaxSessions=10` 下 20 worker 只 10 条能连，其余靠重启（掩盖） | ✅已修 | 改为 ceil(workers/8) 条 master、worker 轮转分摊；拒绝标记加 `Session open refused by peer` | 真实 7 节点：master 3/3/2/2/3/3/1，总拒绝 0，注册 6.1 s |
| F2 拒绝计数只认 `Connection closed`，会漏 mux/ kex 类拒绝 | ✅已修 | 分类计数（closed/mux/kex），报告出 total 与分类 | 证据 A/C/D `transport_total=0`、B=25 且与 grep 一致 |
| F3 长路径 ControlPath 会让 master 全失败而静默退化 | ✅已修 | `LONGRACE_CM_DIR` + >100 字节时记事件并走门控直连 | 深 worktree 用短目录后 7 节点 master 全就绪 |
| F4 `run()` 早退（push 失败/异常）可能留下 master | ✅已修 | `_push_scripts` try/except + `run()` finally 调 `_close_ssh_masters` | 证据 `run.sh` 三轮后无遗留 socket（`cm` 目录为空） |

#### 第 1 轮 reviewer 验收（2026-12-07 22:11–22:48）

**重跑记录（本人执行，rc 取被检命令自身）**
- 主工作树执行运行期证据目录内 `run.sh` ⇒ `refusing to run in the main worktree`，rc=**2**。
- 任务 worktree 执行同一 `run.sh` ⇒ rc=**0**，`FAILS=0`，A/B/C/D 四段全 PASS：
  A 默认 `registered=116/116`、`Connection closed=0`、`transport_total=0`、`startup_ready_s=6.102`、`ssh_mux=true`、`spawn_max_per_node=6`、`ssh_masters=3/3/2/2/3/3/1`（server207/208=2、四台 ics=3、zzx=1）；
  B 注入旧行为 `closed=18`、`ready=62.28s`；C 还原 `closed=0`、`ready=6.105s`；D 兜底 `mux_ready_nodes=0`、`closed=0`、`ready=7.578s`。
- 自检：`longrace_sched --self-test` **138/138 rc=0**；`longrace --self-test` **46/46 rc=0**。
- **独立注入（非环境变量、直接改被测源码默认为旧行为）** ⇒ 同一 `run.sh` rc=**1**、`FAILS=10`（A `closed=36`、`mux=false:0`、C `closed=15`、D `closed=24`）；`cp` 还原后 md5 `d7b1e0b2…` 与注入前**逐字节相等**，再跑 rc=**0**、`FAILS=0`。
- **MaxSessions 独立核实**：三节点 `/etc/ssh/sshd_config` 均 `#MaxSessions 10`（默认生效）；自建单条 master 后并发开 20 会话 ⇒ **10 条 `Session open refused by peer`**、10 条成功 ⇒「单 master 承 20 会话必拒 10」属实，拆 `ceil(workers/8)` 条 master 必要（8≤10 留余量）。
- 拒绝计数：B 段 `sched.json` `transport={total,closed,mux_refused,kex}` 与 stderr 实计数逐项相等（19=19、18=18），`check-longrace: WARNING — <worker> ssh 握手被拒 N 次` 逐 worker 打印，与 closed 计数同值；重连逻辑（`_restart_locked`/`WORKER_RESTART_DELAY_S`）未被删改。
- 收尾清理：7 节点 `master_proc=0 socket=0`，本地无 `ControlMaster/ControlPath` 进程、无 `.sock` 残留；我自建的 mux 一律 `ssh -S <sock> -O exit` 精确退出，未用 `pkill -f`。

**约束核验**：改动仅 3 文件（任务书 + `longrace_sched.py` + `longrace.py`），`git diff --name-only` 无 `spec/`、无 `.tao/contracts/`、无 manifest、无版本号；worker 数与 16/16/4+20×4 口径未动；我未提交、未改主工作树（主树 `git status` 中 `MEMORY/Makefile/README` 等改动来自并行会话，与本任务无关）。

**特别判断**
1. **ControlMaster 故障域放大（1→8）确实存在**：杀一条 master ⇒ 该 master 上 3/3 个 mux 会话**同时**断（实测输出同步停更）；远端 worker 进程随之退出（3/3 `GONE`，**无幽灵双跑**），本地走 `eof → worker_dead → _restart_locked` 自动重连。故不会静默误判，但一次 master 挂会连带 ≤8 个 worker 同时重启、当前 case 重入队——**非阻断，上报 architect 定夺**是否要加 master 存活探测/降级直连。
2. **ControlPath 退化路径可靠**：`len(sock)>100` 直接记 `control_path_too_long` 事件且不尝试，部分 master 失败时该 worker 按 `mux_ready` 缺席直连 + 每节点 6 门控；D 段实测 0 master、116/116、0 拒绝。

**非阻断 finding（请 architect 收尾一并改）**：① 报告顶层 `ssh_mux` 是「开关」而非「生效」——D 段 0 master 时日志仍打 `ssh_mux=true`（per-node 字段与门控均正确，仅日志误导），建议改 `any(node.ssh_mux)` 或改名；② 完成区 B 段 `closed=25` 与我三轮实测 18/19/23 属随机波动（判据为 ≥1，非验收数字）。

**判决：Accepted**（验收命令在我本人重跑下全部通过、约束无违反；`run.sh` 具备可达 FAIL 路径且经独立源码注入证实）。
