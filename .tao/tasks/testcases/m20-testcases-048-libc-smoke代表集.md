# m20-testcases-048: check-tset-libc-smoke 代表集逻辑失效收口（ISS-m20-034）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（与 `m20-testcases-047` 已合入无冲突；不触碰 `components/**`）
**可并行分片**：否（单文件单点；独立 worktree 即可）
**预估**：≤1 h
**档位**：小改（复核 ≤20 min；收口验证 + 注入 + 关 issue）
**状态**：待开始
**执行环境**：本地（qemu-dadao 用户态 + libc-test 语料）

## 背景（ISS-m20-034，P2）

`check-tset-libc-smoke` 的「代表集」逻辑失效：原 `tests/ee-user/run_libc_test_smoke_user.py:33` `DRIVER` 指向不存在的 `run_libc_test_user_suite.py`，`:36` 的 `import run_libc_test_user_suite as driver` 经 `sys.path` 命中 `tools/testcases/` 下薄 wrapper（import 期 `runpy.run_path` ⇒ `SystemExit`），`main()` 的 `select()` 代表集断言与 `--filter` 转发**从未执行** ⇒ 门控名为「代表集」实际跑全量 337 例且无过滤。

**现状（须核实并收口）**：`m20-integ-008` 已把 `DRIVER` 改为 `tests/ee-user/run_libc_test_user.py` + `importlib.util` 显式加载（不触发 `__main__`），但 issue 未关闭、且未单独立「选错集合 ⇒ 红」的注入证据。本件起手先核实现码是否已修复（`--list` 应 `类别数 5 / 代表数 5`、非 337），再补齐可达 FAIL 注入并关闭 issue。

## 范围

1. 核实 `DRIVER` 指向真实实现 `run_libc_test_user.py`、`importlib` 显式加载（不触发 `__main__`）；若仍指向 wrapper/非存在文件则修复（改 `DRIVER` + importlib）。
2. 端到端验证：`--list` 代表数 = 类别数（5，非 337）；`--filter` 转发生效（实际只跑 5 例，driver 报告 `--filter run (pilot); counts are a subset`）。
3. 给可达 FAIL：把 `DRIVER` 回退到非存在文件（或 `select` 改为选全部）⇒ 红（`SystemExit` / 代表数=337）；`cp`+md5 还原 ⇒ 绿。
4. 关闭 `ISS-m20-034`（`status: closed`、`closed_in: M20`、`resolved_by: m20-testcases-048`）。

## 验收

1. `make check-tset-libc-smoke` rc=0，且日志「类别数 5 / 代表数 5」（非 337）、`--filter` 生效。
2. 注入红/还原绿贴真实 rc；`cp`+md5 对账。
3. `check_issues` rc=0（034 已关）；不提交 git；证据 `run.sh`；完成区 ≤30 行。

## 约束

独立 worktree（分支 `m20-testcases-048`）；只改 `tests/ee-user/run_libc_test_smoke_user.py`（如需要）+ issue 台账 + 本任务书；不碰 driver 语义/期望值/分类器；`cp`+md5 还原；不提交 git；证据脚本固定名 `run.sh`；新 issue 号段 `ISS-m20-640`–`649`（派单口径）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
