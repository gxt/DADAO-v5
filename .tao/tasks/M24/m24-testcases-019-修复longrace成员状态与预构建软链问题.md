# m24-testcases-019: 修复 longrace 成员状态规则与预构建软链问题

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-infra-034` longrace 报告 2026-12-20-01 分诊；`m24-testcases-018`（member_final_status 收紧）
**可并行分片**：否（共享 `tdd/tools/longrace.py`/报告判据）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-infra-034` 的 longrace 报告 `2026-12-20-01` 出现 6 个红成员（3×`libc-test`、3×`llvm-ts`，EXIT=2/`[exit marker] rc=1`），分诊结果：
- 6 成员**逐用例 fail=0**，非 PASS verdict 计数与 `2026-12-19-08` 基线逐项一致（仅 ltp PASS+2；case 集合差异 new=0）；红全部源于 `m24-testcases-018` 将 `member_final_status` 收紧为 driver rc∉{0,124} ⇒ FAIL，而 `libc-test`/`llvm-ts` 驱动对 blocked/known-fail 用例返回 rc=1；这是判据与驱动约定冲突，不是本轮重建回归。
- longrace `--prebuild` 复制 chipyard-sim 组件时带入 `.conda-env` 软链（指向 `.work/conda/chipyard`），触发 `.longrace` 内 `.work` 引用硬裁定 3 ⇒ attempt1 rc=2；需在 prebuild 复制时排除该运行期软链/避免 `.longrace` 内含 `.work` 引用。

## 目标 / 范围

1. 修复 `tdd/tools/longrace.py` 的 `member_final_status`/成员 rc 判据：正确区分「driver/成员实际失败（workqueue error/真正 FAIL/timeout 超阈等）」与「driver 对 blocked/known-fail 用例返回 rc=1 但逐用例无 fail」的既有约定；不允许把真正 driver fail/异常 rc 放行；保持 `m24-testcases-018` 要解决的误绿（workqueue/rc=1 真失败）不被弱化；补/改 `--self-test` 单元反例覆盖 rc=1 真失败 vs blocked/known-fail 场景，并用 `2026-12-20-01` 报告数据离线复算验证 6 成员不再误红（或按新规则准确状态），不动历史报告原文。
2. 修复 `longrace --prebuild` 复制 chipyard-sim（或通用组件复制）时 `.conda-env` 等指向 `.work` 的软链/引用排除规则：不得把 `.work` 引用带入 `.longrace` 运行期目录；补 self-test/验证（可模拟/用副本检查），保留现有 `.conda-env` 复制必要功能或给出不破坏 chipyard 仿真构建的替代（若构建需要 conda 环境，用安全复制/指向 `.longrace` 内副本而非 `.work`，不得弱化硬裁定 3）。
3. 验证：`tdd/tools/longrace.py --self-test`/相关单测、`check_test_artifacts`/`check_dirs`/`check_knowledge_refs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check` L1；证据脚本 `run.sh` 落运行期证据目录内（默认+注入≥2路：回退 rc 判据或软链排除→检查 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；不重跑完整 longrace（最终验证归后续 `m24-infra-036`）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**`改`待验收`；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 验收标准

1. `member_final_status` 对 blocked/known-fail 驱动 rc=1 不误判成员 FAIL，同时真实 driver/工作队列失败仍可达 FAIL 并有 self-test；`2026-12-20-01` 离线复算符合预期。
2. `--prebuild` 复制不再将 `.work` 引用/软链带入 `.longrace` 且不破坏 chipyard-sim prebuild；硬裁定 3 不被弱化；单测/门控/证据合规；无越界/版本改动。

## 约束

- 允许改：本任务书、`tdd/tools/longrace.py`（及必要相关 self-test/工具文档）、运行期证据/日志。
- 不改其它工具/组件/源码/spec/contracts/版本/历史报告；不 commit/push；不重跑长跑；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
