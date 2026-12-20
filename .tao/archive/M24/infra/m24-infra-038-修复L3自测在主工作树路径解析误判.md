# m24-infra-038: 修复 L3 自测在主工作树路径解析误判

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-037`（l3_run self-test 64 项）已合入
**可并行分片**：否（共享 `tdd/tools/l3_run.py`）
**预估**：30 min
**档位**：小改（≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-infra-037` 合入后，`python3 tdd/tools/l3_run.py --self-test` 在任务 worktree（自测临时目录经 `.work` 软链指向主工作树）为 64/64 PASS，但在主工作树报 `FAIL (63/64)`：用例 `green L3 => report gate PASS` 报 `manifest.tsv:2 指向的日志缺失/为空（伪造全绿？）`，错误路径出现重复拼接的 selftest 临时目录前缀。

根因：`_manifest_log_path()` 把位于 `REPO_ROOT` 下的 selftest scratch 日志转成相对 `REPO_ROOT` 的路径，而 `_run_selftest` 以 `report_gate.check(..., repo_root=base)` 调用（`base` = selftest scratch 目录），`_resolve_log` 再把该相对路径拼到 `base` 下导致路径重复；在 worktree 场景中 `.work` 是软链，`log.resolve()` 指向主工作树、不在该 worktree 的 `REPO_ROOT` 内，返回绝对路径而偶然通过。实际 L3 报告（`check_l3_report.py` CLI 默认 `repo_root=REPO_ROOT`）不受影响。注：主树 `l3_run.py --self-test` 的报告门禁解析根（修复前为 selftest scratch 目录 `base`）与 CLI 默认 `repo_root=REPO_ROOT` 本就不同口径，即主树误判根因；本修复将 selftest 门禁根统一为 `REPO_ROOT`。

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

**测试结果**：worktree `python3 tdd/tools/l3_run.py --self-test` rc=0（PASS 64/64）；主工作树旧逻辑对照 rc=1（FAIL 63/64，`manifest.tsv:2` 路径重复），套用修复版本后主工作树 rc=0（PASS 64/64）；`check_l3_report.py --self-test` 双侧 rc=0（16/16）；真实报告 `20261220T112428Z` 门禁双侧输出一致且 rc=1（既有基线红 `unit/full rc=2`，不回归）；注入空日志 selftest rc=1、还原后 rc=0。
**修改文件**：`tdd/tools/l3_run.py`（selftest 两处 `report_gate.check` 的 `repo_root=base` → `repo_root=REPO_ROOT`）；本任务书（背景去除具体运行期路径引用、完成区/自审）。
**验收结果**：运行期证据目录内的 `run.sh` default/inject 均 `SUMMARY PASS fail=0`（主工作树拒绝 rc=2、变更集精确集合、注入反例 + cp/md5 还原）；`check_knowledge_refs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_run_artifacts`/`check_milestones_fresh`/`check_temp_dirs`/`check_private_dirs` 均 rc=0；L1 `make check` rc=0。
**新发现/坑**：`_manifest_log_path()` 以 `REPO_ROOT` 为相对根，报告门禁解析根必须同为 `REPO_ROOT`（不能用 selftest scratch 目录）；worktree 的 `.work` 软链使 `log.resolve()` 落在主树、相对分支被绝对路径偶然掩盖。证据脚本须在父 shell 设备份状态，子 shell 取输出会丢失全局变量。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

改动审查：`tdd/tools/l3_run.py` 仅两处 `report_gate.check(..., repo_root=base)` 改 `repo_root=REPO_ROOT`，与 `_manifest_log_path()` 相对根一致；未改 `_resolve_log`、`_manifest_log_path`、断言与 `check_l3_report.py`；缺失/空日志仍 FAIL（空日志注入 + 真实基线验证）；无新增注释/依赖/签名/任务号。任务书清理背景中的具体运行期路径并补完成区，无越界。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 初版证据脚本在子 shell 取备份 md5，主树临时替换未按期还原 | ✅已修 | 备份函数改在父 shell 记录状态，加 trap 兜底 | 重跑 default/inject rc=0，主树 `l3_run.py` md5 复原且干净 |
| inj-oldlogic 变更断言误与原备份比（旧逻辑即原文件） | ✅已修 | 改与套用修复后的 md5 比较 | inject 全项 PASS |

**判决**：通过，无未修项；状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核（WIP）

**档位**：`待验收`（reviewer 尚未验收）⇒ `WIP:` 前缀提交。

**文件集对账**：变更集 = 任务书 + `tdd/tools/l3_run.py`（2 文件，与完成区「修改文件」逐项一致）；无越界/版本/spec/contracts/生成数据改动；`tdd/.manifests.toml` 仅覆盖 `ee-tiny` 子树，`tdd/tools/` 非受管子树，`check-manifests-guard` rc=0；`git diff --check` 无空白错误。

**关键核验**：worktree `--self-test` 独立复跑 rc=0（PASS 64/64）；根因与修复正确——`_manifest_log_path()` 以 `REPO_ROOT` 为相对根，`_resolve_log(value, repo_root)` 非绝对时拼 `repo_root`，故 `repo_root=REPO_ROOT` 为正确语义；缺失/空日志断言未弱化（`check()` 仍 `is_file() and st_size>0` 判 FAIL，注入 B 空日志 FAIL）；证据 `run.sh` default/inject 均 `SUMMARY PASS fail=0`、主树拒绝 rc=2、变更集精确、cp+md5 还原回绿；双侧真实报告门禁输出逐字节一致（rc=1 既有基线红 `unit/full rc=2` 不回归）；L1 `make check` rc=0。

**提交**：`911fe3db285342f768c2ce766034b7d619c4f081`（`WIP: m24-infra-038 修复 L3 自测在主工作树路径解析误判`）。

**finding**：无阻断项；无 doc/事实 finding 需修正。

### 第 1 轮 reviewer 验收

**输入绑定**：`BASE=$(git merge-base HEAD master)` = `e7200ced6`；变更集 = 未提交 ∪ `$BASE..HEAD` = 任务书 + `tdd/tools/l3_run.py`（与完成区逐项一致，无越界/版本/spec/contracts/生成数据改动）；`git status --porcelain -uall` 空；HEAD `f88a73418`（`911fe3db2` + `f88a73418` 两提交均在），提交号经 `git cat-file -t` 核验。

**实现审核**：`tdd/tools/l3_run.py` 仅两处 `repo_root=base` → `repo_root=REPO_ROOT`（selftest 用例 1/用例 2），与 `_manifest_log_path()` 以 `REPO_ROOT` 为相对根一致；未改 `check_l3_report.py`（`is_file() and st_size>0` 未弱化）、未改 `_resolve_log`/断言/签名/依赖；无新增注释/任务号/日期。

**独立重跑（快检查）**：
- worktree `python3 tdd/tools/l3_run.py --self-test` rc=0，`l3_run --self-test: PASS (64/64)`。
- 主工作树旧逻辑（主树当前文件 md5 `532c263bc761b9929ec0986d97fe07c7`）：rc=1、`FAIL (63/64)`，`[FAIL] green L3 => report gate PASS (errors=manifest.tsv:2 指向的日志缺失/为空…)`，错误路径含重复拼接的 selftest 前缀（`<selftest 目录>/<selftest 目录>` 两次），签名复现。
- 主工作树套用修复版（临时 `cp` 覆盖）：rc=0、`PASS (64/64)`；`cp`+md5 还原 `532c263bc761b9929ec0986d97fe07c7` = ORIG，主树 `git status --porcelain -uall` 空。
- `check_l3_report.py --self-test` rc=0（16/16）；真实报告 `20261220T112428Z` 双侧 rc=1、`manifest rows = 21`、既有基线红 `unit/full rc=2`，双侧输出 `diff` rc=0（逐字节一致），不回归。
- 门控（worktree）：`check_knowledge_refs`/`check_manifests_guard`/`check_milestones_fresh`/`check_temp_dirs`/`check_private_dirs`/`check_task_number_refs --root . --check`/`check_milestone_residue --root . --check` 均 rc=0；L1 抽查运行期日志：saved `EXIT=0` 且 `repository checks (L1): PASS`（未重跑全 L1）。

**证据脚本审核**：运行期证据目录内 `run.sh` 逐条核过——每条断言有可达 FAIL（注入 A/B 均能转红），变更集用 `git merge-base` + 未提交 ∪ `$BASE..HEAD`（非裸 status）；注入 phase 独立目录 `phase-inject/inj-oldlogic|inj-emptylog`，未复用默认段；主树拒绝逻辑按 cwd 推根并与 `git worktree list` 首项比较。其运行期日志 default/inject 均 `SUMMARY PASS fail=0`（采信 + 抽核关键行：`inj-oldlogic` 旧逻辑主树 `FAIL (63/64)` 重复路径、`inj-emptylog` 空日志红点名、还原 md5 一致）。

**独立反例注入（非 engineer 点位）**：破坏 `check_l3_report.py::_resolve_log` 的 `Path.is_absolute()`（改 `relative_to(REPO_ROOT)`）→ selftest rc=1、3 项 `[FAIL]`、还原 md5 `9bab07955d6146bb969090a4bf6ac8b4` 回绿 64/64。

**证据真实性/时序 caveat（非阻断）**：reviewer 于 20:16:26–20:16:36 在主树做旧逻辑对照时，该文件在 20:16:30–20:16:36 曾被并行写入修复版（md5 监测），导致注入脚本锚点计数为 0、注入实际为空操作；空操作下主树旧逻辑已独立复现 FAIL(63/64)，且主树文件最终为 master 版、状态干净、worktree 内容不受影响，不判阻断，仅记录供主会话知悉。

**判决**：**Accepted**（证据链满足快检查全量重跑 + 独立注入，无阻断项）。**finding**（doc 级，不阻断）：完成区「worktree 场景偶然通过」表述准确，但「真实 L3 报告不受影响」未说明主树 `l3_run.py --self-test` 与 CLI 默认根不同；建议 architect 收尾时补一句。

**写后复跑**：`python3 sdd/flow/check_knowledge_refs.py` rc=0（0 具体 `.work/**` 引用）；改动仅本任务书 1 文件（`git status --porcelain -uall` 仅显示任务书 `M`），未提交/push。

### 交叉复核（architect /complete 步骤 2.5）

**判决**：Accepted（复核确认，无阻断项）。

**关键核验**：变更集 = 任务书 + `tdd/tools/l3_run.py`（2 文件；`git diff master...HEAD` 仅 4 行，两处 `repo_root=base`→`repo_root=REPO_ROOT`）；`_manifest_log_path()` 返回 `str(log.resolve().relative_to(REPO_ROOT))`，`_resolve_log` 非绝对时 `repo_root / p`，故 `repo_root=REPO_ROOT` 为正确语义；`check_l3_report.py::check` 默认 `repo_root=REPO_ROOT` 未改、`is_file() and st_size>0` 断言未弱化；无越界/版本/spec/contracts/生成数据改动。

**主树核验**：`/mnt/tao/DADAO-v5`（`master` @ `e7200ced6`）`git status --porcelain -uall` 空；`tdd/tools/l3_run.py` md5=`532c263bc761b9929ec0986d97fe07c7` == `git show master:tdd/tools/l3_run.py`（并行写入 caveat 已核主树干净、无残留修复版，非阻断）。

**finding 处置**：reviewer doc 级 finding（「真实 L3 报告不受影响」未说明主树 `l3_run.py --self-test` 与 CLI 默认根不同口径）→ 已按 6.5 在背景补一句，未动既有审阅记录。
