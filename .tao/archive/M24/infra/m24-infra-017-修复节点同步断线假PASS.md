# m24-infra-017: 修复节点同步中途断线假 PASS

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（单脚本 `sdd/flow/sync_node_artifacts.sh`）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #12（局部复现，高）：`sdd/flow/sync_node_artifacts.sh:156,168,216-223` 在逐节点 `sync_one` 后台并行后，仅用 `wait "${pids[@]}"` 并 grep 日志 FAIL 判定结果。中途 ssh/rsync 断线、单节点 job 非零退出或日志不完整时，可能漏判或读到空日志仍报 `sync_node_artifacts: PASS`（假绿）。修复建议：逐个 `wait` PID 并检查每个节点退出码，增加完成标记（整节点所有同步/校验/运行库检查成功后才写；缺标记/非零一律失败）；勿改同步对象与远端布局。

## 目标 / 范围

1. 修改 `sdd/flow/sync_node_artifacts.sh`：每个节点后台 job 独立记录退出码/完成标记；逐个 `wait` 对应 PID，任何节点失败、无完成标记、日志缺项或异常退出都使最终退出码非零且不得打印 PASS；保留 `DRY_RUN=1`、`TOOLCHAIN=0`、`LONGRACE_PRIVATE=0` 等既有开关行为；不改变同步清单、md5 校验口径与远端目录语义。
2. 本地可重复复现/自检：用隔离的 stub（不连真实节点、不写共享目标）模拟三类：① 两节点都成功；② 一个节点 ssh/rsync 中途失败或提前退出；③ 一个节点 job 被杀/未完成无标记；断言前两类（失败场景）脚本 rc 非零且不出现 PASS，成功场景 rc=0 且 PASS。测试可用临时 PATH 下的假 `ssh`/`rsync`/`scp` 与仓库副本/小产物，不依赖真实节点；若脚本适合加 `--self-test` 或独立测试脚本，按现有脚本风格落地并避免破坏生产入口。
3. 可达 FAIL 注入：在测试 fixture 中把完成标记/退出码检查去掉或模拟断线，断言测试红；`cp`+md5 还原后回绿（独立 phase 目录，禁 `git checkout/restore/stash`）。
4. 静态/语法/门控：`bash -n sdd/flow/sync_node_artifacts.sh` rc=0；相关 `check_writer_guards`/`check_run_artifacts`/`check_dirs`/`check_knowledge_refs`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。

## 验收标准

1. 脚本逐节点等待并校验退出码 + 完成标记；任一节点失败/断线/无标记 ⇒ rc≠0 且不得输出 `sync_node_artifacts: PASS`；全部成功才 rc=0 PASS。
2. 本地 stub 三类测试全过且可重复；修复前现象（原脚本对模拟断线报 PASS 或漏判）有留档，修复后拒绝；至少 1 路注入红→还原→回绿，md5 对账一致。
3. 不触碰真实节点、不改共享测试产物/共享 longrace；`git status` 仅声明文件。
4. 门控 rc=0（同上）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `sdd/flow/sync_node_artifacts.sh`（及必要的测试/本任务书）；不改其它流程脚本/Makefile/spec/contracts；不 commit/push；临时目录按 `AGENTS.md` §8。
- 注释遵循 `AGENTS.md` §9；不改同步语义与远端路径常量。

## 完成区

**测试结果**：通过 23/23（`--self-test` 隔离 stub 断言）；默认证据脚本 PASS=16 FAIL=0，注入阶段 PASS=8 FAIL=0。失败原因：无。
**修改文件**：`sdd/flow/sync_node_artifacts.sh`；`.tao/tasks/M24/m24-infra-017-修复节点同步断线假PASS.md`。
**验收结果**：`bash -n` rc=0；`--self-test` rc=0（成功两节点 rc=0/PASS+远端 md5 一致；ssh 中途失败、rsync 失败、job 被杀 137 均 rc≠0、无 PASS、报 completion marker missing；`DRY_RUN=1` 无 rsync；`TOOLCHAIN=0 LONGRACE_PRIVATE=0` 不同步对应目录）。修复前留档：基线脚本副本 + 基线条目日志显示 sshfail/killed 均 rc=0 且 PASS（假绿）。修复后拒绝：注入去掉逐 PID 退出码/完成标记检查 ⇒ `--self-test` rc=1（6 项断言 FAIL，含 `killed:marker-missing`），`cp`+md5 还原后 `--self-test` rc=0；`git diff --name-only` 注入后非空。运行期证据目录内的 `run.sh` 默认 rc=0、`--inject` rc=0；主工作树执行拒绝 rc=2；变更集（未提交∪`$BASE..HEAD`）仅上述两文件。相关门控 `check_writer_guards`/`check_run_artifacts`/`check_dirs`/`check_knowledge_refs`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。
**新发现/坑**：`wait "${pids[@]}"` 只返回最后一个 PID 的退出码，且后台子 shell 内 `fail=1` 不回传父进程；仅靠 `grep FAIL` 会漏掉无 FAIL 文案的异常退出/被杀/空日志。改为逐 PID `wait`+逐节点退出码+非空日志+完成标记后才判 PASS（缺失/非零/异常均失败）。`make check` rc=2：KNOWN-RED `check-patch-tree` 20 problem（chipyard 断言 ⑥/⑨，共享源树问题），错误集与既有基线 `make check` 日志逐行 `diff` 完全一致（rc=0），非本任务引入，待主会话登记 issue。
**遗留问题**：无（KNOWN-RED 待登记 issue）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逻辑：`sync_one` 节点失败改本地 `node_fail` 并返回非零；末步写 `$LOG_DIR/$host.done`；父进程按 `ARR` 索引逐 PID `wait` 取 rc，检查日志非空、rc=0、完成标记存在、沿用 `FAIL` 文案兜底；任一不满足 `fail=1` 且最终不打印 PASS。
- 边界：保留 `DRY_RUN=1`/`TOOLCHAIN=0`/`LONGRACE_PRIVATE=0`、同步清单/远端路径常量不动；`mkdir` 失败显式报错返回 1；`set -e` 早退/信号退出由 rc+缺标记捕获；日志缺失/空由 `-s` 捕获。
- 注释：仅新增不变量与双节点失败事实说明，无任务号/日期/辩解句。
- 防造假：stub 经临时 `PATH` 拦截 `ssh`/`rsync`，远端映射到 phase 临时根；反例断言存在可达 FAIL（注入后实测 6 项 FAIL）；还原用 `cp`+md5，未用 git checkout/restore/stash。
- finding 处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 自测 `switches:no-longrace` 误判（`FILES` 会建 `.longrace` 空父目录，不代表目录同步） | ✅已修 | 断言改查 `.longrace/build/keep.txt` 不存在 | `--self-test` rc=0 |
| 自测 `local` 声明含未用 `rc` | ✅已修 | 删除未用变量 | `bash -n` / `--self-test` rc=0 |

- 判决：无未修 finding，可进入独立验收。

### 第 1 轮 architect 提交与文件集审核

- 档位：WIP（reviewer 未验收）
- 提交：`fc6cfbff04532b65722b6c7e54d83411be0598d0`（H1）
- 文件集对账：`git status --short -uall` 与 `git diff --stat fefafdf8c` 仅 2 文件——`sdd/flow/sync_node_artifacts.sh`、`.tao/tasks/M24/m24-infra-017-修复节点同步断线假PASS.md`，共 225 insertions / 15 deletions，与完成区「修改文件」及任务范围（只改脚本 + 任务书）逐项一致，无越界（未改其它流程脚本/Makefile/spec/contracts），无未跟踪文件。
- 门控/自检：`bash -n sdd/flow/sync_node_artifacts.sh` rc=0；`python3 sdd/flow/check_knowledge_refs.py` rc=0（PASS，0 具体 `.work/**` 引用 / 0 悬空）；`bash sdd/flow/sync_node_artifacts.sh --self-test` rc=0（23 项断言全 PASS）。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 仓库根执行）：

- `bash -n sdd/flow/sync_node_artifacts.sh` → rc=0
- `bash sdd/flow/sync_node_artifacts.sh --self-test` → rc=0（23 项断言全 OK，末行 `sync_node_artifacts --self-test: PASS`）
- `make check-knowledge-refs` → rc=0（PASS，0 具体 `.work/**` 引用 / 0 悬空）
- 运行期证据目录内 `run.sh`（默认）→ rc=0，`SUMMARY: PASS=16 FAIL=0`（含 `check_run_artifacts` rc=0）
- 运行期证据目录内 `run.sh --inject` → rc=0，`SUMMARY: PASS=8 FAIL=0`（注入→红→还原→绿全过）
- 主工作树执行同一 `run.sh` → rc=2（`run.sh: refusing to run in the main worktree`）
- `python3 tdd/tools/check_run_artifacts.py` → rc=0（PASS，0 illegal）
- `make check` → rc=2（KNOWN-RED `check-patch-tree: 20 problem(s)`，chipyard 断言 ⑥/⑨，与完成区声明一致）

**reviewer 独立注入**（改被测脚本，非 engineer 自检）：

- 备份 `cp sdd/flow/sync_node_artifacts.sh` + `md5sum` = `3bbc12e91dda18708b130bf1c09aee0e`
- 注入：删除 `: > "$LOG_DIR/$host.done"` 完成标记写入行
- `bash sdd/flow/sync_node_artifacts.sh --self-test` → rc=1，6 项断言 FAIL（`success:rc`/`success:PASS`/`dryrun:rc`/`dryrun:PASS`/`switches:rc`/`switches:PASS`），末行 `sync_node_artifacts --self-test: FAIL`
- 还原：`cp` 回备份，`md5sum` = `3bbc12e91dda18708b130bf1c09aee0e`（与注入前一致）
- `bash sdd/flow/sync_node_artifacts.sh --self-test` → rc=0（23 项全 OK，回绿）
- 全程未用 `git checkout`/`restore`/`stash`

**快照对账**：

- 验收前 `git status --porcelain -uall` 空、`git diff --name-only` 空
- 验收后 `git status --porcelain -uall` 空、`git diff --name-only` 空
- 变更集（`BASE=$(git merge-base HEAD master)` = `fefafdf8c0c8b5be681be5ef9e37186886aa0ccb`，`git diff --name-only $BASE..HEAD`）仅 2 文件：`sdd/flow/sync_node_artifacts.sh`、`.tao/tasks/M24/m24-infra-017-修复节点同步断线假PASS.md`，与完成区「修改文件」逐项一致

**约束核验**：

- 只改 `sdd/flow/sync_node_artifacts.sh` + 任务书：✅（变更集仅 2 文件）
- 逐节点 `wait` PID + 退出码 + 非空日志 + 完成标记，任一失败不打印 PASS：✅（代码审阅 + 自检 23 项 + 独立注入验证）
- 保留 `DRY_RUN=1`/`TOOLCHAIN=0`/`LONGRACE_PRIVATE=0` 行为：✅（自检 `dryrun:*`/`switches:*` 全 OK）
- 不改同步清单/md5 校验口径/远端目录语义：✅（diff 仅改 `sync_one` 失败传播与父进程判定，`FILES`/`LIBS`/`DIRS`/`RSYNC_EXCLUDES` 未动）
- 无任务号/日期/辩解型注释（新增注释仅不变量说明）：✅（`grep` 任务号 rc=1 无命中；新增注释为不变量）
- 无运行期路径写入任务书：✅（`make check-knowledge-refs` rc=0）
- 不 commit/push：✅（未提交）

**findings**：

- 无阻断项。审查期间曾遇 `check_run_artifacts` 因并发会话（m24-linux-002）在共享运行期日志目录写入非法名文件而短暂 rc=1，该文件随后被并发会话清理，重跑 rc=0；属并发干扰，非本任务缺陷。

**判决**：Accepted

### 第 1 轮 architect 交叉复核

- 变更集对账：`BASE=$(git merge-base HEAD master)=fefafdf8c`，`git diff --name-only $BASE..HEAD` 仅 2 文件——`sdd/flow/sync_node_artifacts.sh`、任务书，与完成区「修改文件」及任务范围（只改脚本 + 任务书）逐项一致；无越界（未改其它流程脚本/Makefile/spec/contracts）；工作树无未跟踪文件。
- 功能覆盖：`sync_one` 失败改本地 `node_fail` 并 `return 1`，仅当 `node_fail=0` 才写 `$LOG_DIR/$host.done` 完成标记；父进程按 `ARR` 索引逐 PID `wait` 取 rc，逐节点检查 rc=0、日志非空、完成标记存在、`FAIL` 文案兜底，任一不满足置 `fail=1`；最终仅 `fail=0` 才打印 PASS。覆盖断线（ssh 中途失败/rsync 失败/被杀 137/空日志/缺标记）场景，修复原 `wait "${pids[@]}"` 只取末 PID 退出码 + 仅 `grep FAIL` 的假绿。
- 约束核验：保留 `DRY_RUN=1`/`TOOLCHAIN=0`/`LONGRACE_PRIVATE=0` 及同步清单/远端路径常量（`FILES`/`LIBS`/`DIRS`/`RSYNC_EXCLUDES` 未动）；无任务号/日期/辩解型注释；任务书无具体 `/home` `/mnt` `/tmp` `.work/**` 宿主/运行期路径。
- 并发干扰已披露：`check_run_artifacts` 曾因并发会话 m24-linux-002 在共享运行期日志目录写入非法名文件而短暂 rc=1，已由并发会话清理，与 reviewer 记录一致，非本任务缺陷。
- 抽核命令/退出码（独立于 reviewer）：`bash -n sdd/flow/sync_node_artifacts.sh` rc=0；`bash sdd/flow/sync_node_artifacts.sh --self-test` rc=0（23 项断言全 OK）；`python3 sdd/flow/check_knowledge_refs.py` rc=0（PASS，0 具体 `.work/**` 引用 / 0 悬空）；独立注入（临时副本删除完成标记写入行）`--self-test` rc=1（6 项断言 FAIL：success/dryrun/switches 各 rc+PASS），与 reviewer 注入结论一致，证明断言可达 FAIL。
- 判决：Accepted
