# m24-infra-018: 修复包装进程信号释放锁竞态

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `gate_lock.py` / `writer_guard.py`）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #13（局部复现，高）：

- `sdd/flow/gate_lock.py:172,290-297`：`_spawn` 用 `subprocess.call` 同步等待；外层收到 TERM/INT/HUP 时 `finally` 立即关闭锁 fd 释放 `flock`，但被包装的子进程（make/构建）仍在运行写入，另一等待者可获得锁造成并发写坏。
- `sdd/flow/writer_guard.py:1048-1060`：`cmd_run` 在 `try/finally` 中 `subprocess.run`，信号处理 `_signalled` 抛 `SystemExit` 后 `finally: end(paths)` 立即移除 writer record，子进程树可能仍在运行，同样造成“锁已释放但仍在写”。

修复建议：转发信号给子进程/进程组，等待子进程树退出后再释放 `flock`/writer 记录；若包装器自身被强杀，也应有可检测的持有者/孤儿处理策略（不静默假释放）。

## 目标 / 范围

1. 修改 `sdd/flow/gate_lock.py` 与 `sdd/flow/writer_guard.py`：建立子进程进程组（或等价可信号传播的启动方式），收到 TERM/INT/HUP 时向子进程组转发并在释放 `flock`/结束记录前等待其退出（有界；子进程忽略 TERM 时按既有语义升级/返回）；保留正常退出码传播、nested 逻辑、记录格式、`--allow-concurrent` 等既有行为。
2. 扩展两个脚本的 `--self-test`（或新增隔离测试）覆盖：① 包装命令运行中向包装器发 SIGTERM ⇒ 子进程树终止/退出后才可被第二个等待者获得锁/写入记录移除；② 子进程延迟退出/忽略 TERM 时锁仍被持有；③ 正常 rc 传播不回归。测试用隔离临时目录与自有子进程组，不写共享锁/状态；不得按通用名杀进程（按 PID/进程组精确清理）。
3. 可达 FAIL 注入：在测试 fixture 中恢复“收到 TERM 立即释放锁”行为（或移除等待）⇒ 新测试红；`cp`+md5 还原后回绿（独立 phase 目录，禁 `git checkout/restore/stash`）。
4. 门控与回归：`python3 sdd/flow/gate_lock.py --self-test` rc=0；`python3 sdd/flow/writer_guard.py --self-test` rc=0；`make check-writer-guards`（或等价 `sdd/flow/check_writer_guards.py`）rc=0；`check-knowledge-refs`/`check-dirs`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。

## 验收标准

1. 两处 wrapper 均在子进程树退出后才释放锁/移除 writer 记录；TERM/INT/HUP 场景有真实测试证明第二个等待者在子进程退出前拿不到锁（或拿锁被拒绝/等待），退出后才成功。
2. 两个 `--self-test` 与 `check-writer-guards` 全绿；原有 nested/正常路径/rc 传播不回归；测试子进程清理无残留（按进程组核验）。
3. 注入红→还原→回绿证据完整，md5 对账一致；不干扰共享锁/共享测试产物/当前 longrace。
4. 门控 rc=0（同上）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `sdd/flow/gate_lock.py`、`sdd/flow/writer_guard.py`（及必要测试/本任务书）；不改其它流程脚本/Makefile/spec/contracts；不 commit/push；临时目录按 `AGENTS.md` §8。
- 清理只限自己的 PID/进程组；禁 `pkill -f` 通用名；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：通过 5/5 组：`gate_lock.py --self-test` 15/15 PASS；`writer_guard.py --self-test` 21/21 PASS；`check_writer_guards.py` 35/35 PASS；`check-knowledge-refs` / `check-dirs --strict-worktrees` / `check_task_number_refs.py --check` / `check_milestone_residue.py --check` rc=0。`make -k check` 红项均为既有/他任务基线：check-patch-tree 20 problem 与 master 基线逐行相同，check-run-artifacts 命中他任务非法日志名，check-temp-dirs/check-private-dirs 为他任务陈旧目录；本任务相关门控全绿。
**修改文件**：sdd/flow/gate_lock.py、sdd/flow/writer_guard.py、本任务书
**验收结果**：运行期证据目录内的 `run.sh` 默认段 44 PASS/0 FAIL（rc=0）：两自测与写者护栏、四静态门控、主工作树拒绝 rc=2、变更集仅声明文件、注入段独立 phase 目录红→`cp`+md5 还原→回绿（注入后 `git diff --name-only` 非空）、无临时残留；`make check` 基线红逐行对照记录见运行期日志目录。
**新发现/坑**：① gate_lock 锁 fd 继承使包装器被 SIGKILL 后 flock 仍由子进程树持有；② writer record 增可选 `child_pid`/`child_pid_start` 以在包装器强杀后把仍存活的孤儿 child 判为 live（fail-closed），子进程退出后才转 stale；③ 证据脚本临时目录必须用任务目录下的子目录，不能清理任务目录本身（会连带删除同目录 worktree）；已修正并全量重跑。
**遗留问题**：`make check` 未全绿（既有基线红 check-patch-tree 及他任务/共享陈旧项 check-run-artifacts、check-temp-dirs、check-private-dirs，均非本任务范围，未处置）；本任务无未决项。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 子进程清理只核 pid，未按进程组核验 | ✅已修 | 自测用 `pid pgid` 写 ready 文件，断言 `_pid_alive` 与 `_group_alive` 均为假；清理仅按自有 pgid/pid `SIGKILL` | 两自测全绿且无残留进程 |
| 强杀包装器可能静默释锁/误判 stale | ✅已修 | gate_lock 标记锁 fd 可继承；writer record 记录子进程 pid/start 并让 evaluate 对存活孤儿判 live；各加硬杀自测 | 自测 S10 / 硬杀孤儿用例 PASS |
| 注入证据需防空注入与还原漂移 | ✅已修 | 注入段核对两文件 md5 改变、`git diff --name-only` 非空、独立 phase 目录；还原用 `cp`+md5；比对变更集摘要 | 注入段全绿（两文件 md5 还原一致） |
| 注释与出处审查 | ✅无问题 | 仅保留契约/不变量/踩坑事实，无任务号、日期、辩解型注释 | 自审逐行复查通过，静态门控 rc=0 |
| 是否仍有未修 finding | ✅无 | — | 状态可改 `待验收` |

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（reviewer 未验收，任务状态 `待验收`）
- H1 = `be04ef659b1100e79f02ac5dda6ad6f6a1853fd0`（提交 `WIP: m24-infra-018 修复包装进程信号释放锁竞态`）
- 文件集对账：`git diff --name-only fefafdf8c` 与 `git status --short -uall` 均仅 3 文件——`sdd/flow/gate_lock.py`、`sdd/flow/writer_guard.py`、本任务书；与完成区「修改文件」逐项一致，无越界/漏提/多提，未触碰其它共享文件；`sdd/flow/` 无 `.manifests.toml`（仅修改既有文件，非增删改名，无清单变更）。
- 门控/抽核：`check_knowledge_refs.py` rc=0（0 具体 `.work/**` 引用、0 悬空小节级互指）；`py_compile gate_lock.py writer_guard.py` rc=0；`gate_lock.py --self-test` rc=0（15/15 PASS）；`writer_guard.py --self-test` rc=0（21/21 PASS）。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 根执行，退出码为命令自身）：

- `python3 -m py_compile sdd/flow/gate_lock.py sdd/flow/writer_guard.py` → rc=0
- `python3 sdd/flow/gate_lock.py --self-test` → rc=0，`self-test: 15/15 PASS`（S6/S7/S8/S9/S10 全 PASS）
- `python3 sdd/flow/writer_guard.py --self-test` → rc=0，`self-test: 21/21 PASS`（signal-forward/TERM-ignore/SIGHUP/normal-rc/hard-kill 全 PASS）
- `python3 sdd/flow/check_writer_guards.py` → rc=0，`check-writer-guards: 35/35 PASS`
- `make check-knowledge-refs` → rc=0（0 具体 `.work/**` 引用、0 悬空小节级互指）
- `python3 sdd/flow/check_task_number_refs.py --check` → rc=0（0 hits）
- `python3 sdd/flow/check_milestone_residue.py --check` → rc=0（0 hits）
- 运行期证据目录内的 `run.sh`（默认+注入）→ rc=0，`summary: PASS=44 FAIL=0`；默认段 44 项全 PASS（含主工作树拒绝 rc=2、变更集仅声明文件、无临时残留）；注入段独立 phase 目录红→`cp`+md5 还原→回绿
- 主工作树执行同一 `run.sh` → rc=2（`refusing to run in the main worktree`）
- reviewer 独立注入（改 `gate_lock.py` `_run_child` 收信号即 break、跳过 drain）→ `gate_lock.py --self-test` rc=1（12/15 PASS，S6/S7/S7b FAIL）；`cp`+md5 还原后 md5 一致，`gate_lock.py --self-test` rc=0（15/15 PASS）

**约束核验**：

- 变更集仅 `sdd/flow/gate_lock.py`、`sdd/flow/writer_guard.py`、本任务书（`git status --porcelain -uall` ∪ `$BASE..HEAD` 实测 3 文件，与完成区「修改文件」逐项一致）✅
- 进程组启动（`start_new_session=True`）、TERM/INT/HUP 转发与有界等待（`SIGNAL_GRACE=2.0`，超时升级 SIGKILL）、清理后释锁/删记录（`finally` 在 `_run_child` 返回后执行）✅
- 锁 fd 可继承（`os.set_inheritable(fd, True)`）、writer child pid 存活判定（`_orphan_child` + `child_pid_start`）✅
- 正常 rc 传播（S9/12）、nested（S1）、`--allow-concurrent`（W1b）不回归 ✅
- 按 PID/进程组精确清理（`reap` 用 `os.killpg(pgid, SIGKILL)` + `os.kill(pid, SIGKILL)`）✅
- 无任务号/日期/辩解型注释（`git diff` 新增行 grep 无命中）✅
- 无运行期路径（任务书 `check_knowledge_refs` rc=0）✅
- 不 commit/push ✅

**判决**：Accepted

### 第 1 轮 architect 交叉复核

- 独立重跑（均在任务 worktree 根执行，退出码为命令自身）：
  - `python3 sdd/flow/gate_lock.py --self-test` → rc=0，`self-test: 15/15 PASS`
  - `python3 sdd/flow/writer_guard.py --self-test` → rc=0，`self-test: 21/21 PASS`
  - `python3 sdd/flow/check_writer_guards.py` → rc=0，`check-writer-guards: 35/35 PASS`
  - `make check-knowledge-refs` → rc=0（0 具体 `.work/**` 引用、0 悬空小节级互指）
  - `python3 sdd/flow/check_task_number_refs.py --check` → rc=0
  - `python3 sdd/flow/check_milestone_residue.py --check` → rc=0
- 变更集对账：`git diff --name-only fefafdf8c..HEAD` 与 `git status --porcelain -uall` 均仅 3 文件（`sdd/flow/gate_lock.py`、`sdd/flow/writer_guard.py`、本任务书），与完成区「修改文件」逐项一致；`sdd/flow/` 无 `.manifests.toml`（仅改既有文件，无清单变更），根 `[gate].dir_guard_roots` 不含 `sdd/flow`，无越界/共享产物影响。
- 补丁内容抽核：`start_new_session=True` 建进程组、TERM/INT/HUP 转发 + `SIGNAL_GRACE=2.0` 有界 drain 后 SIGKILL、锁 fd `os.set_inheritable(True)`、writer record 记 `child_pid`/`child_pid_start` 且 `_orphan_child` fail-closed、按 pid/pgid 精确清理；与验收标准逐条对应，reviewer 判决未遗漏关键项。
- 判决：Accepted（未发现阻断问题，确认 reviewer 第 1 轮验收 Accepted 有效）。
