# m19-fpga-016: 修 `Board.make_dir` 的 `cd` 前置缺陷（共享 runner）

**模块**：fpga
**项目里程碑**：M19
**依赖**：无（`m19-testcases-017` 复核发现）
**可并行分片**：是（只动 `tests/unit/host/board_common.py` + 测试）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：无

## 背景

`tests/unit/host/board_common.py` 的 `Board.make_dir()` 经 `_ssh` 执行 `cd <dir> && mkdir ...`：当目录**尚不存在**时 `cd` 必失败 ⇒ `SetupError`。`m19-testcases-017`/`013` 都靠预建目录绕过。

## 目标

1. 改为「mkdir 不带 `cd` 前缀」（`mkdir -p <dir>`），或先 `mkdir` 再 `cd`；保证目录不存在时能创建。
2. 给可达 FAIL：用不存在的板级目录跑一次 `board_app_run.py`（或单测）⇒ 修复前 `SetupError`、修复后成功创建；给前后输出。
3. 回归：`m19-fpga-011` 的 `board_inst_run.py` 3 例离线/板上冒烟不受影响（有板时跑 1 例；无板则离线 `--selftest`）。

## 验收（逐条贴真实 rc/输出）

1. 修复前后对「目录不存在」的行为对比（真实输出）。
2. `board_app_run.py --selftest` / 相关单测 rc=0。
3. 可达 FAIL：改回旧实现 ⇒ 红；还原回绿。
4. 不改 RTL/spec/契约；不升版本号；不提交 git；主树零写入；完成区 ≤15 行。

## 约束

独立 `git worktree`；**不提交 git**；板级按 §5d（若用板）。

## 完成区

**测试结果**：`board_app_run.py --selftest` PASS=29 FAIL=0 rc=0（新增 3 条 make_dir 检查）；证据 `run.sh` 13/13 PASS rc=0（含注入红→还原绿）；`board_inst_run.py --help` rc=0、py_compile 三文件 rc=0。
**修改文件**：`tests/unit/host/board_common.py`（`_ssh(..., cd=False)` 分支；`make_dir` 用 `cd=False`）；`tests/unit/host/board_app_run.py`（selftest 11 断言 cd=False + 新增 #12 真实 shell 反例）。运行期证据目录内的 `run.sh`。
**验收结果**：真实远端 `fire` 不存在目录 `~/fpga/m19-fpga-016-1-2026-12-04`：旧 `cd` 前缀 rc=1 `cd: ... No such file or directory` → `SetupError`；`make_dir()` 后 `test -d` rc=0（已创建，随后清理）。注入旧实现：selftest PASS=26 FAIL=3 rc≠0；还原（md5 `b61f5e5e…` 对账）后 PASS=29 FAIL=0。
**新发现/坑**：原 selftest 用 mock `_ssh` 只测 cmd 字符串，`_ssh` 内部的 `cd` 前缀从未被执行 ⇒ 该缺陷逃逸；新增的真实 shell（PATH 假 `ssh` shim）检查才能触发。
**返工记录（R1）**：完成区「修改文件」去掉具体 `.work/**` 路径，改为「运行期证据目录内的 `run.sh`」；仅文档改动，代码/门控未动。
**遗留问题**：未跑整例板上冒烟——仓库内无 `.bit` 产物（仅证据目录有），重烧属硬件操作需用户在场；离线 selftest/编译门控已全绿。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `_ssh` 加 `cd` 关键字可能影响其它调用方 | ✅已修（核查） | 仅 `make_dir` 传 `cd=False`；`run/run_timed/_remote_md5/drain_tty/stage` 均默认 True，行为不变 | run.sh 固定段 13/13 PASS；真实远端 stage 路径未变 |
| 原 selftest 用 mock `_ssh` 无法暴露 cd 前缀 | ✅已修 | 新增 #12：PATH 假 `ssh` shim + 不存在目录真实执行 | 注入旧实现 → FAIL=3；还原 → PASS=29 |
| 注入/还原可能污染工作树 | ✅已修 | `cp` 备份 + md5 对账，独立 `-inj` phase 目录 | `restored file md5 == backup` PASS |
| `dir==""` 时 `mkdir -p ''` 仍失败 | ❌不修 | 既有行为、非本缺陷、无调用方传空 | `Board("x","")` 不在任务范围 |

### 第 1 轮 reviewer 验收（2026-12-04 22:38）

**重跑记录（我自己的输出/退出码）**
- `python3 tests/unit/host/board_app_run.py --selftest`（任务 worktree）⇒ `SELFTEST: PASS=29 FAIL=0`，rc=0。
- 仓库根执行运行期证据目录内的 `run.sh` ⇒ `SUMMARY: checks=13 fails=0`，rc=0；跑前/跑后 `board_common.py` md5 同为 `b61f5e5e0bc7ce916a193cfb807265a2`；在主工作树执行同一脚本 ⇒ rc=2 拒绝运行。
- 独立反例注入（改 `_ssh` 函数体使 `cd` 参数失效，注入点与 run.sh 的 sed 不同）⇒ `SELFTEST: PASS=28 FAIL=1`，rc=1（`[FAIL] board-dir nonexistent is created`）；`cp` 还原、md5 回 `b61f5e5e…` ⇒ `PASS=29 FAIL=0`，rc=0。
- 真实远端 fire（只读）：不存在目录裸 `cd <dir> && mkdir -p <dir>` ⇒ rc=1 `cd: … No such file or directory`；逐字复刻旧 `make_dir` 体 ⇒ `SetupError: cannot create board directory: … No such file or directory`（目录未创建）；新 `make_dir()` ⇒ `test -d` rc=0；清理后 `test -e` rc=1、`rmdir` rc=0，fire 无残留。
- 门控：`make check-tests-index` 主树与任务 worktree 均 rc=0（515 条 PASS）；`make check-knowledge-refs` 主树 rc=0、**任务 worktree rc=2**（阻断项见下）。

**约束核验**：变更集 = 空 `git status` ∪ `c4092fb3b..16bf496c4` = 仅 `board_common.py`、`board_app_run.py`、本任务书，无 RTL/spec/契约/版本号改动、未提交；`_ssh(..., cd=True)` 默认保持旧行为，grep 全部调用点（`run`/`run_timed`/`_remote_md5`/`drain_tty` 与两 runner 的 `make_dir()`，两处 `--board-dir` 均 required）不受影响；`~/` 仍按 `$HOME` 展开（#11 PASS）；开审/收审主树 `git status --porcelain -uall` 均 0 行；未占板、未重烧。

**判决：Needs Revision** —— 阻断项：`make check-knowledge-refs`（任务 worktree）rc=2，`[ISS-352] 具体 .work/** 引用` 命中本任务书第 36 行（完成区「修改文件」行末把运行期证据写成了具体 `.work/` 证据路径），违反「任务书不写运行期路径」。修法：该处改为「运行期证据目录内的 `run.sh`」后重跑该门控至 rc=0。非阻断备注：selftest 新检查复用既有 `tmp_root`（另一任务号的运行期临时根），沿用既有写法。

### 第 2 轮 reviewer 验收（2026-12-04 22:46）

- **重跑**：`make check-knowledge-refs`（任务 worktree）⇒ `结果: PASS (0 具体 .work/** 引用)`，rc=0；`grep '\.work/' 任务书` 仅剩 `.work/**` 星形豁免形（第 39/64 行），完成区具体路径已清除；`make check-tests-index` rc=0（515 条）。
- **代码未动**：`board_common.py` md5 `b61f5e5e0bc7ce916a193cfb807265a2`、`board_app_run.py` md5 `5876ada1e7bbe0b5ac01222a2ec5bad1`，与第 1 轮一致；`--selftest` ⇒ `PASS=29 FAIL=0`，rc=0。
- **范围**：返工提交 `e2a06ac64` 仅动本任务书（1 文件 +15/-1）；分支总变更集仍为任务书 + 两代码文件（同第 1 轮），无 RTL/spec/版本号；开审/收审主树 `git status --porcelain -uall` 均 0 行。
- **判决：Accepted**。
