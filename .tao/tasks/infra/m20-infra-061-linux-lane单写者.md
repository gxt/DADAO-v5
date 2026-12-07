# m20-infra-061: Linux lane 单写者（共享树 headers_install / LTP 并发写）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-057`
**可并行分片**：否
**预估**：2–3 h
**档位**：中改
**状态**：已验证
**执行环境**：本地 + 节点

## 背景（`m20-infra-057` 复核实测，2026-12-07 20:45）

057 给节点腿加了 `--reuse-kernel`，避免了 `.work/build/linux` 的 `writer-guard REFUSED(75)`。但 reviewer 另测出**残留缺口**：同一节点上两条 linux per-case 并发时，

- 一轮双双 rc=0；
- 另一轮双双失败：`unifdef: can't open …/unistd.h.tmp`、`libltp.a did not build (rc=2)`。

说明 `headers_install` 与 LTP 构建仍在**共享树**里并发写，且没有 writer-guard 保护。`--reuse-kernel` 只绕开了内核构建，没解决 LTP/头文件。

## 范围

1. 在调度层把 **linux lane 按节点串行化**（同一节点同一时刻只跑一个 linux 族 item），或在共享写点加 guard/锁；
2. 覆盖点：`headers_install`、LTP 构建（`libltp.a`）、内核构建（若不走 reuse）；
3. 不得靠「重试」掩盖：冲突必须是**结构性避免**，不是失败后重跑；
4. 与 054 的 kill_tree、055 的语料门控不冲突。

## 验收

1. 同节点两条 linux item 连续跑 3 轮 ⇒ 每轮都 rc=0（无 `unifddef ... .tmp`、无 `libltp.a did not build`）；
2. 注入：故意让两条并发 ⇒ 被调度层串行化（时间线显示不重叠），或 guard 明确拒绝且**自动重排**而非判红；
3. 端到端：ics150 上 `ltp-msgctl03`/`shmt07`/`msgget02` 各跑一遍全 PASS；
4. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL。

## 约束

不改测试语义；不改 `spec/`、契约、版本号；不提交 git。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **EXIT=0，PASS=8 FAIL=0**（自检 138/138；local 相位 7/7；注入段按预期 rc=1 且 `peak=2`；node 相位 16/16；收尾 2/2）。
**修改文件**：`tools/testcases/longrace_sched.py`（`Item.lane`、`_pick_item_locked`/`_lanes_in_flight_locked`/`_note_lane_wait_locked`、`start/end/result/report` 带 lane 与 `lane_waits`、自检新增 lane 用例）、`tools/testcases/longrace_matrix.py`（`Member.shared_lane` + 10 个 vast linux 成员置 `linux-shared-tree`）。`spec/`、契约、版本号零改动。
**验收结果**：
- 同节点两条 linux item 连续 3 轮（ics150，真实 worker 池 8 worker）：每轮 2 条 item **均 rc=0**（3 轮 wall 均 18.7 s，6 个独立 boot 均为唯一 run 目录），`ltp-msgctl03`/`shmt07`/`msgget02` 三例逐轮 verdict **PASS**，时间线 `lane_overlap=1`、`lane_wait=1`/轮，item 日志无 `unifdef`、无 `libltp.a did not build`；每轮两条 `results.json` 均 `kernel.reused=true`。
- 注入（独立相位、进程内关掉 lane 排他、不改源码）：同节点两条 lane item 重叠 `peak=2`、`lane_wait=0`、串行断言红 ⇒ 预期 FAIL；随后独立进程回绿（`lane_overlap=1`）。跨节点 lane 仍并行（overlap 0.72 s），非 lane item 与 lane 同节点并行（`same_node_peak=2`）。
- 根因实测（informational，不进退出码）：节点上 6 次并发 `install_headers` ⇒ 2 次 rc=1，`mv: cannot stat 'include/generated/uapi/linux/.tmp_version.h'`（与 057 的 `unifdef ... .tmp` 同类），串行复跑 rc=0；证明共享写点 = `O=` 共享内核构建树的 `make headers_install`。
- `longrace.py --dry-run` rc=0（`items total: 3655`，逐 case item 均带 lane）。
**新发现/坑**：① 每个 item 的私有 `--work-dir` 已让 LTP 构建树私有，`libltp.a` 失败是 `headers_install` 把半成品 uapi 头拷进私有 `hdrs/` 的**次生结果**，主冲突点是共享内核构建树；② 直接手敲两条 `run_suite`（不经调度层）仍会踩，须走 longrace；③ 容器节点 sshd 并行认证上限约 10（20 worker 并发有 6 条 `Connection closed`），证据节点相位用 8-worker 池（lane 语义与 worker 数无关），并在节点上跑一次性仓库副本（不动在跑会话的共享仓库）。
**遗留问题**：① 结构性代价：同节点 linux 族吞吐降为 1 条（任务书选项 1 的直接后果；若要恢复并行需改为「共享写相位锁」，不在本任务范围）；② lane 只覆盖调度层，手动并发不在范围。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 自检 `lane_done` 把非 lane 的 `free` 也算进期望 dict，断言必红 | ✅已修 | 拆 `lane_done_all` 与 lane 子集 | 自检 138/138 |
| F2 证据 node 相位 glob 少 `work-*/` 一层、且把 `origin=run` 误断言为 landing | ✅已修 | `work-*/runs/*/results.json`；断言 `reused` + `origin∈{run,landing}` | node 16/16 |
| F3 `stop` 分支在「pending 全被 lane 挡住」时可能误停 | ✅已修 | 条件加 `not self.pending`（有排队项绝不下 stop） | 自检 + local 相位 |
| F4 证据节点相位 20 worker 触发 sshd 上限（环境性红） | ✅已修 | 8-worker 池 + stagger 0.15，注释说明原因 | node 相位稳定 PASS |
| 逻辑：lane 释放后由 `_finish`/`_monitor` 触发重派，blocked item 保留队列顺序，不重试不丢弃 | ✅ | `_pick_item_locked` 只跳过、不删 | local 7/7、注入 peak=2 |
| 范围：只改 2 个测试基础设施代码文件 + 本任务书；未动 spec/契约/版本号；未提交 git | ✅ | — | 证据收尾段逐项比对 `git diff` 文件集 |

#### 第 1 轮 reviewer 验收（2026-12-07 21:48）

**重跑（本人执行，rc = 被检命令自身退出码）**
- `python3 tools/testcases/longrace_sched.py --self-test` → **rc=0，PASS (138/138)**（含 lane 6 项）。
- `python3 tools/testcases/longrace.py --dry-run` → **rc=0**，`items total: 3655`、`workers total: 116`。
- 仓库根执行运行期证据目录内的 `run.sh`（全量，ics150）→ **rc=0，PASS=8 FAIL=0**；node 相位 16/16：3 轮 wall 18.2/18.7/18.8 s、每轮 `peak=1 lane_waits=1`、两例 verdict PASS、item 日志无 `unifdef` 与 `libltp.a did not build`、`kernel.reused=true`、8 个 worker stderr 全 0 字节。
- 同一脚本 `--no-node` → **rc=0，PASS=4 FAIL=0**。

**独立注入（改被测产物，非脚本内 monkeypatch）**
- `cp` 备份 + 记 md5 → 把 `_pick_item_locked` 的 `busy` 改为 `set()` → 跑同一 `run.sh --no-node` → **rc=1，PASS=1 FAIL=3**（自检 136/138；`lane_check local` `peak=2` 红、`lane_waits=0`）。
- `cp` 还原 → md5 与备份**逐字节相等** → 重跑 `--no-node` → **rc=0，PASS=4 FAIL=0**。

**独立语义探针（不复用 lane_check.py；1 节点 3 worker：laneA / 非lane free / laneB / laneC）** → **rc=0，PASS(5/5)**：派发序 `laneA, free, laneB, laneC`（被挡者留队按原序）、`attempt` 全 =1（不失败不重试不丢弃）、`lane_overlap=1`、`same_node_peak=2`、`queue_remaining=0`；同轮证明 **pending 非空且全被 lane 挡住时未下发 stop**（验收项 2，044 提前退出未重现）。

**sshd 并发（本人探针 ics150，各 2 次）**：同时 20 条 → FAIL 3/20、4/20（`Connection closed by 127.0.0.1 port 22150`）；同时 10 条 → 0/10；按 0.15 s 错峰 20 条 → 0/20。节点 `sshd_config` 里 `MaxStartups 10:30:100`、`MaxSessions 10` 均为注释掉的默认值。**对 116 worker 启动的影响**：按节点最多 20 条、7 台节点各是独立 sshd，调度器默认 `stagger_s=0.15`（`longrace.py` 未覆盖）把单节点 20 条摊到 2.85 s ⇒ 实测 0 失败；失败路径存在（EOF → worker_dead → 2 s 退避重启），但 `MAX_WORKER_RESTARTS=3` 会把认证失败计入重启额度。**建议**：① 保持 stagger ≥0.15（现状已满足）；② 容器节点调 `MaxStartups`（环境改动，须用户裁定）；③ 或让 spawn/EOF 阶段的认证失败不计重启额度（另立任务）。

**约束核验**：`git diff --name-only` = 本任务书 + 2 个测试基础设施文件；`spec/`、`.tao/contracts/`、版本号 0 改动；未提交 git；主工作树无本审查写入（前后 `git status -uall` 快照差异逐行核对，全部来自并发会话的 M19 归档动作，无一行来自本审查）。

**发现（不阻断，交 architect 收尾改）**：① 完成区「3655 item 均带 lane」措辞不准——带 lane 的 runnable item 只有 vast `ltp`(94) + `kselftest`(10) = **104** 项，另 8 个 laned 成员是 PENDING_DEP 无 item，3655 是全量 item 数；② `lane_check.py` 的 no-retry 断言用 dict 长度（重复 result 行会被折叠），建议改断 `len(results)` 或 `attempt==1`（我已用独立探针核到 attempt=1）。

**吞吐判断**：同节点 linux 族降为 1 条是任务书选项 1 的直接后果；带 lane 的 runnable item 仅 104/3655（2.8%），且**仍可跨 4 台 ics 节点并行**（每节点 1 条）。按本次实测约 8 s/条（同轮两例启动间隔 21:33:32→21:33:40），104 条摊 4 节点 ≈ 26 条/节点 ≈ **+3.5 min/轮**；即便按 60 s/条估算也只 +22 min。相对「并发即结构性损坏（约半数轮次红）」，代价可接受。

**判决：Accepted**
