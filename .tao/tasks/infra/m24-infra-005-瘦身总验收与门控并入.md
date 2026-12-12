# m24-infra-005: 瘦身总验收与任务号门控并入 L1

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`–`004`、`m24-testcases-007`、`m24-llvm-001`、`m24-qemu-001`、`m24-gem5-001`、`m24-linux-001`、`m24-chipyard-001`、`m24-userland-001`
**可并行分片**：否
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

各模块清理完成后，把 `check_task_number_refs.py --check` 接入 L1，并做一次全仓总验收，防止任务号在代码/工具/测试/文档里复发。

## 目标 / 范围

1. 把任务号门控接入 `make check`（L1）与 `GATE_LOCKED_TARGETS`（按现有门控风格；失败信息给目录/文件/样例）。
2. 全仓零命中：`python3 tools/infra/check_task_number_refs.py --check` rc=0；审计链（`.tao/**`、`**/changelog.md`）豁免。
3. 复核 `m24-infra-001` 的 AGENTS/子代理规则已全部落地（抽查 engineer/reviewer/architect 文档与 `dispatch`/`complete`）。
4. 全量门控：`make check` rc=0；按里程碑收尾口径跑 L2（`check-modules`）或给出并行窗口下的替代证据（目标门控逐项）。
5. 收尾：清临时目录、删任务 worktree/分支、更新 MEMORY 与 M24 台账；记录本批 12 件汇总。

## 验收标准

1. `make check` rc=0，且 `check-task-number-refs` 在输出中为 PASS；`GATE_LOCKED_TARGETS` 含该目标。
2. `python3 tools/infra/check_task_number_refs.py --check` rc=0（0 命中）；`--self-test` PASS。
3. 注入：在仓内临时加一行 `m20-foo-001` 注释 ⇒ `make check`/门控红并点名文件；删除后回绿（`cp`+md5）。
4. `check-comment-refs`、`check-knowledge-refs`、`check-milestones-fresh`、`check-run-artifacts`、`check-temp-dirs` 全 rc=0。
5. 变动只含 `Makefile`、门控脚本（若需）、本任务书、MEMORY/台账；无业务代码/补丁/测试改动。
6. 证据脚本正例/反例、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `Makefile`、任务号门控脚本、本任务书、`.tao/knowledge/{MEMORY.md,milestones-m24.md}`；不碰业务代码/补丁/测试。
- 不 push；提交按 architect 流程；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
