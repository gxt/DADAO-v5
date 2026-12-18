# m24-infra-018: 修复包装进程信号释放锁竞态

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `gate_lock.py` / `writer_guard.py`）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）
