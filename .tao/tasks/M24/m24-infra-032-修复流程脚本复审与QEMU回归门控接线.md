# m24-infra-032: 修复流程脚本复审与 QEMU 回归门控接线

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `Makefile`/流程脚本）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

2026-12-19 第二轮复审：

1. **[中高] `sync_node_artifacts.sh` ldd 检查在 ssh 断线时误报 `runtime libs OK`（#12 只修一部分）**：`sdd/flow/sync_node_artifacts.sh:374` 一带 ssh 失败被 `|| true` 吞掉、miss 为空仍打印 OK；须区分 ssh 失败/命令失败与真正无缺库，失败判红并保留证据。
2. **[中] 戳记用 `abspath` 导致主树/worktree 共享构建树来回重新配置（#39）**：`Makefile` 的配置戳记（LLVM/QEMU 等 `source=$(abspath ...)` 路径；请核查所有同类 stamp）对符号链接/worktree 路径不同；改规范化为真实路径（`realpath` 等，注意目标未创建时的稳健性）并加测试/自测。
3. **[小] 5 个新增 QEMU 回归脚本未接入任何门控**：`check_gpf_fragment`、`check_pi_futex`、`check_ptw_oob`、`check_ret_precise`、`check_sigframe_ra`（`sim/tests/unit/qemu/`）无门控调用。按现有 `module_gates.toml`/`check-module`/Process-07 模式接入 qemu 模块门控（新增 `check-*` 目标须符合 Process-07 命名规范、注册 `.PHONY`/`help`/`module_gates.toml`/gate 表；`check-module-gates` 必须 PASS；若有自测/成本控制按约定处理）。

## 目标 / 范围

1. 复现/修复 `sync_node_artifacts.sh` ldd ssh 断线假 OK（用本地 stub ssh/子进程注入验证 ssh 失败必红），跑 `sync_node_artifacts.sh --self-test`（若有）与相关门控；不改节点真实状态。
2. 修复 `Makefile` 配置戳记路径归一化（主树 vs worktree 同一构建树不因 `abspath` 不同反复 configure）；验证同一构建树经不同符号链接/worktree 路径访问时戳记一致、真正改配置仍触发重配。
3. 接入 5 个 QEMU 回归脚本到 qemu 模块门控（或既有 qemu 门控统一入口），确保 `check-module-gates` PASS、新增目标遵循 `check-*` 命名与 Process-07 登记、`check-gate-naming` 通过；验证脚本路径/失败可达。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-module-gates`/`check-gate-naming`/`make check`（基线红逐行归因，勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务。

## 验收标准

1. ldd 检查在 ssh 断线/命令失败时必红且不再假 OK；戳记路径在不同合法路径形式下稳定、配置真变才重配；5 个 QEMU 回归脚本已由门控实际调用且 `check-module-gates`/`check-gate-naming` PASS。
2. 注入/自测红→还原回绿；证据脚本与门控合规；无 spec/contracts/组件补丁越界或版本升。

## 约束

- 允许改：`Makefile`、`sdd/flow/sync_node_artifacts.sh`、`sdd/flow/module_gates.toml`、`sdd/process/Process-07-门控分层规范.md`（登记）、必要测试/自检/任务书；不改组件补丁/spec/contracts；不升版本号；不 commit/push；不写节点真实状态/共享源树。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
