# m24-infra-038: 修复 L3 自测在主工作树路径解析误判

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-037`（l3_run self-test 64 项）已合入
**可并行分片**：否（共享 `tdd/tools/l3_run.py`）
**预估**：30 min
**档位**：小改（≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-infra-037` 合入后，`python3 tdd/tools/l3_run.py --self-test` 在任务 worktree（`.work` 软链主工作树）为 64/64 PASS，但在主工作树 `/mnt/tao/DADAO-v5` 报 `FAIL (63/64)`：用例 `green L3 => report gate PASS` 报 `manifest.tsv:2 指向的日志缺失/为空（伪造全绿？）：/mnt/tao/DADAO-v5/.work/selftest/.../.work/selftest/...`。

根因：`_manifest_log_path()` 将 `REPO_ROOT/.work/selftest/...` 下日志转成相对 `REPO_ROOT` 的路径（`.work/selftest/...`），而 `_run_selftest` 以 `report_gate.check(..., repo_root=base)` 调用（`base=REPO_ROOT/.work/selftest/l3-run-selftest-*`），`_resolve_log` 再把相对路径拼到 `base` 下导致路径重复；在 worktree 场景中 `.work` 是软链，`log.resolve()` 指向主工作树 `.work/...` 不在该 worktree 的 `REPO_ROOT` 内，返回绝对路径而偶然通过。实际 L3 报告（`check_l3_report.py` CLI 默认 `repo_root=REPO_ROOT`）不受影响。

## 目标 / 范围

1. 最小修复 `tdd/tools/l3_run.py` self-test 的报告门禁路径解析（如 `report_gate.check(..., repo_root=REPO_ROOT)` 或等价最小修正），使 selftest 在主工作树与 worktree 均能通过；不得弱化断言（manifest 日志必须真实存在且非空）；实际 L3 manifest 路径语义（相对仓库根/绝对）与 `check_l3_report.py` 行为不回归。
2. 验证（真实命令/退出码/日志）：
   - 主工作树 `python3 tdd/tools/l3_run.py --self-test` rc=0（64/64 或增断言后项数全过）；worktree 内同样 rc=0；修复前主树 FAIL / 修复后 PASS 双侧证据；
   - `python3 tdd/tools/check_l3_report.py` 对现有真实 L3 报告（如 `.dadao/tests/l3/20261220T112428Z`）不回归（既有基线口径如实记录）；
   - 注入反例：使某 manifest 日志缺失/为空/路径解析回退错误 → selftest（或报告门禁检查）FAIL → `cp`+md5 还原回绿（≥1 路，另验证修复本身注入旧 `repo_root=base` 可复现主树 FAIL）；
   - 证据 `run.sh` 落运行期证据目录（默认+注入、主树拒绝 rc=2、变更集口径）；`check_knowledge_refs`/`check_milestones_fresh`/清单/临时目录/私目录等门控 rc=0；L1 `make check` 不回归。
3. 改后第 1 轮自审写任务书、`**状态**` 改 `待验收`；不 commit/push；不改 spec/contracts/版本/生成数据/长跑口径/锁与通道；完成区≤30行、无运行期/宿主路径；日志命名与临时目录按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock` 包 make。

## 验收标准

1. 主工作树与 worktree `l3_run.py --self-test` 均全 PASS；断言未弱化（缺失/空日志必 FAIL）；旧逻辑注入可复现主树 FAIL、修复后回绿；真实 L3 报告门禁不回归；L1 rc=0。
2. 证据/门控/变更集合规（仅任务书与 `tdd/tools/l3_run.py`，无越界/版本/spec/contracts 改动）；完成区/自审格式合规且与日志一致。

## 约束

- 允许改：本任务书、`tdd/tools/l3_run.py`（如必要的最小相关测试/文档）；运行期日志/证据不入库。
- 不跑完整 longrace/L3 重跑/板测/bit 构建/硬件操作；不写共享源/共享安装根；不 commit/push/merge；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock`。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
