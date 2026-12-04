# m19-fpga-016: 修 `Board.make_dir` 的 `cd` 前置缺陷（共享 runner）

**模块**：fpga
**项目里程碑**：M19
**依赖**：无（`m19-testcases-017` 复核发现）
**可并行分片**：是（只动 `tests/unit/host/board_common.py` + 测试）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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
