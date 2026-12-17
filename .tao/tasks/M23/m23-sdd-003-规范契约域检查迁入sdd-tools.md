# m23-sdd-003: 规范/契约域检查迁入 `sdd/tools/`

**模块**：sdd
**项目里程碑**：M23
**依赖**：`m23-tdd-004`（共享 `Makefile`，须先合入）
**可并行分片**：否（改 `Makefile` 等共享文件，与后续 `m23-sdd-004` 串行）
**预估**：2–3 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

用户 2026-12-17 裁定按“被守护的资产”三分 `tools/infra`：测试域→`tdd/tools`、规范/契约域→`sdd/tools`、其余→`sdd/flow`。本件迁规范/契约域检查与夹具。

## 目标

1. `git mv` 迁以下文件到 `sdd/tools/`：
   - `tools/infra/check_contract_relocs.py`
   - `tools/infra/check_contract_spec_facts.py`
   - `tools/infra/check_contracts_dir.py`
   - `tools/infra/check_contracts_pending.py`
   - `tools/infra/check_spec_drift.py`
   - `tools/infra/check_spec_refs.py`
   - `tools/infra/test_spec_drift_fixtures.py`
   - `tools/infra/check_interface_alignment.py`（跨模块接口对齐，归契约域；若现场证明其检查的是非规范资产，记「待裁定」并保留原位）
2. 更新脚本内自指路径/`sys.path`/Usage 文本（`sdd/tools` 与 `tools/infra` 同为两层，`parents[2]` 不变；若引用共享库仍指向 `tools/infra` 直至 `m23-sdd-004`）；同步 `Makefile` 中各目标脚本路径（当前涉及 `check_spec_drift`/`check_spec_refs`/`check_contracts_dir`/`check_contracts_pending`/`check_contract_relocs`/`check_contract_spec_facts`/`check_interface_alignment` 等）、`sdd/tools/check_spec_refs_selftest.py` 的引用、`sdd/README.md`/`sdd/tools/README.md`（若有）、`.opencode`/`AGENTS.md`/`sdd/process`/`docs`/`.tao/knowledge` 活文件引用。
3. 检查名字冲突：`sdd/tools/` 已有 `check_spec_*` 工具；确认迁入文件与现有文件不重名、不破坏既有 import；self-test 仍可运行。
4. 不改门控判据、阈值、逻辑。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 显示上述文件 rename；`tools/infra/` 不再有它们。
2. 各脚本直接调用与 `--self-test` rc 与迁移前一致；`make check` rc=0（环境红按基线错误集逐行 diff 证明）；`check-dirs`、`check-task-number-refs`、`check-knowledge-refs`、`check-run-artifacts`、`check-manifests-guard` rc=0。
3. 活文件旧路径（`tools/infra/<迁走文件名>`）0 命中；豁免仅「已验证/归档任务书、归档、ADR、补丁、changelog」逐条登记、无通配；**待派/未完成任务书（如 `.tao/tasks/M24/`）里的旧路径须同批改指**，不得按 `.tao/tasks/**` 通配豁免。
4. 注入：把 `Makefile` 一处目标改回 `tools/infra/...` ⇒ 红；`cp`+md5 还原回绿；另把某 self-test 夹具改坏 ⇒ 对应自检红、还原回绿。
5. 完成区 ≤30 行、不写运行期路径；证据脚本放运行期证据目录。

## 约束

- 只迁本件清单文件与其引用；不动测试域 3 文件（`m23-tdd-004`）与其余 `tools/infra`（`m23-sdd-004`）。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sdd-003/`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
