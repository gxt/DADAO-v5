# m20-integ-004: issues-left.yaml 逐条复核与关闭

**模块**：integ
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（`.tao/knowledge/issues-left.yaml` 单一写者；逐条判定口径统一）
**预估**：6–10 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-11-29 裁定：M20 负责关闭 `issues-left.yaml` 的遗留 issue。当前该册 **44 条 open**
（`grep -c "status: open"`）。本件**逐条按现码/现产物复核**，不得采信 issue 原文
（此规矩已入 `docs/DDLN/Y-研发流程/DD-Y007 §10`）。只做判定与登记，**不改实现**——
「仍成立需修」的条目保留 open 并补证据，修是另立的修复任务。

## 目标

对 44 条 open 逐条给判定之一，落到 `issues-left.yaml` 对应字段：

1. `closed` + `resolved_by`：由**哪次改动/哪个提交/哪条现码位置**解决（指到文件:行或命令输出）；`closed_in: M20`。
2. 命题不成立/前提撤销（多 hart 不实现、脚本已退役、口径已改）⇒ `closed` + `resolved_by` 写 moot 说明。
3. 仍成立且需修 ⇒ 保留 `open`，title 补「现码证据 + 建议落点」。
4. 需用户语义裁定 ⇒ 保留 `open`，title 加 **待裁**，完成区汇成清单交主会话转 `discussing.md`。

禁：批量「看着像就关」、按 issue 原文采信、顺手改实现（修是另一件任务）。

## 范围（真源与落点）

- 只改 `.tao/knowledge/issues-left.yaml` 的 `status`/`resolved_by`/`closed_in`/`title` 字段。
- 判定证据取自现码/现产物/现 spec/现契约（`git log` 提交号、文件:行、命令 rc），**不写运行期路径**。
- 不新建文档；逐条判定结论落 issue 字段 + 完成区统计，不留 `.work/` 引用。

## 验收

1. `python3 tools/infra/check_issues.py` rc=0。
2. 完成区给统计 `复核 N / 关闭 a / 保留 b / 待裁 c`（N=44，a+b+c=N）。
3. 证据脚本 = 运行期证据目录内 `run.sh`：① 现场重算 N/a/b/c 并与文件一致；② 每条 `closed`
   的 `resolved_by` 非空且指向真实提交号/文件:行；③ 注入反例（把一条本应 open 的改 `closed`
   并给空 `resolved_by`）⇒ `run.sh` FAIL，`cp`+md5 还原后回绿（`check_issues` 本身对空
   `resolved_by` 也判红，注入须同时让计数断言 FAIL）。
4. reviewer **抽 5 条独立复核**：结论与 engineer 一致，且每条 `closed` 能被 reviewer 独立验证到现码。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
