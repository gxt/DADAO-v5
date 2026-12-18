# m24-linux-007: 补齐内核套件重建探针路径字段覆盖

**模块**：linux
**项目里程碑**：M24
**依赖**：无（与其它 linux 组件任务串行）
**可并行分片**：否（单探针文件）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-linux-006` reviewer 第 1 轮非阻断 finding R1：`kernel/tests/unit/linux/suite_rebuild_probe.py` 覆盖了 `run_suite.build_kernel()` 输入指纹的多数维度，但对指纹中的路径字段 `source_dir`/`build_dir` 无断言。独立注入「删除 `build_inputs_fingerprint()` 中 `source_dir`/`build_dir` 两个字段」后探针仍 rc=0 `PASS (44/44)`；实现本身含两字段且逻辑正确，仅探针覆盖缺口。

## 目标 / 范围

1. 在 `kernel/tests/unit/linux/suite_rebuild_probe.py` 增加可达断言：路径字段（`source_dir`/`build_dir`）任一变化须触发指纹不匹配/重建，避免两字段被静默删除或忽略。
2. 先复现：删除指纹实现中 `source_dir`/`build_dir` 字段后探针须红；还原后探针回绿（`cp`+md5，禁 git checkout/restore/stash）。
3. 跑 `suite_rebuild_probe.py`（应 ≥ 原 44 项 + 新增）、`check_k6.py --no-build`/`check_k6_interactive.py --no-build` 最小回归按需、相关门控（`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-config-pins`/`make check` 基线红逐行归因）；证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）。
4. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不改 `run_suite.py` 实现语义（除非发现真缺陷且披露）；不升版本号；不 commit/push。

## 验收标准

1. 探针新增路径字段断言可达 FAIL：删除/忽略 `source_dir`/`build_dir` 字段时 probe 红，还原回绿。
2. 探针全绿、原 44 项不回归；变更集仅探针文件+本任务书；门控通过或既有基线红逐行归因。
3. 证据脚本符合可达 FAIL/主工作树拒绝/变更集口径；完成区/审阅记录格式合规。

## 约束

- 允许改：`kernel/tests/unit/linux/suite_rebuild_probe.py`、必要时 `kernel/linux/changelog.md`、本任务书；不改内核实现/其它测试/契约；不升版本号；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
