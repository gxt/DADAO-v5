# m23-sdd-004: 余下 `tools/infra` 迁入 `sdd/flow/`，去掉顶层 `tools/`

**模块**：sdd
**项目里程碑**：M23
**依赖**：`m23-tdd-004`、`m23-sdd-003`（先迁走测试域/规范域检查，本件迁剩余并删 `tools/`）
**可并行分片**：否（改 `Makefile` 等共享文件，串行）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

用户 2026-12-17 裁定按“被守护的资产”三分 `tools/infra`：测试域→`tdd/tools`（`m23-tdd-004`）、规范/契约域→`sdd/tools`（`m23-sdd-003`）、其余→`sdd/flow`（本件）。本件完成后顶层 `tools/` 消失。

## 目标

1. `git mv tools/infra sdd/flow`（迁前先确认 `tools/infra` 只剩本件范围文件，`__pycache__` 不入库）；`tools/` 目录整体删除。内容含：
   - 流程/源树/补丁/节点脚本：`apply_series.py`、`make_patch.py`、`private_source.sh`、`replay_source.sh`、`bootstrap_node.sh`、`sync_node_artifacts.sh`、`sync_node_repo.sh`、`fetch.py`、`fetch_refs.py`、`sync_cache.py`、`submodule_patches.py`、`gate_lock.py`、`private_install.py`、`writer_guard.py`、`module_gates.toml` 等；
   - 其余门控：`check_patch_tree.py`、`check_manifests_guard.py`、`check_milestones_fresh.py`、`check_milestone_tasks.py`、`check_tasks.py`、`check_archive.py`、`check_issues.py`、`check_dirs.py`、`check_root_entries.py`、`check_knowledge_refs.py`、`check_task_number_refs.py`、`check_comment_refs.py`、`check_temp_dirs.py`、`check_private_dirs.py`、`check_index_blobs.py`、`check_component_changelog.py`、`check_components.py`、`check_dead_refs.py`、`check_disk.py`、`check_code_range.py`、`check_writer_guards.py`、`check_comment_code_equiv.py`、`check_install_tools.py`、`check_builtins_freshness.py`、`check_module.py` 等；
   - 共享库：`paths.py`、`manifest_data.py`、`heartbeat.py`、`toolchain_id.py`、`issues_store.py`、`nodetop.py`；
   - 运维：`doctor.py`、`status.py`、`size_report.py`、`clean_*.py`、`archive_*.py`、`remote.py`、`node_corpora.py`、`musl_sigframe_probe.py`、`musl_sigframe_probe_user.c`。
2. 全仓引用改路径：
   - Python 导入 `from tools.infra import X` → `from sdd.flow import X`；`sys.path.insert(.../"tools"/"infra")` → `/"sdd"/"flow"`；脚本内自指字面 `tools/infra/...`；
   - 消费者遍及 `tdd/tools`、`sdd/tools`（`check_spec_refs_selftest.py`）、`kernel/tools`、`kernel/tests`、`toolchain`、`userland`、`sim`、`hdl`、`firmware` 等 26 处导入点；
   - `Makefile` 中其余 `tools/infra/...` 路径（`REPO_ROOT := python3 .../paths.py repo_root` 等变量行、`GATE_LOCKED_TARGETS`、help、longrace 成员）；
   - 门控自身扫描面：`check_task_number_refs.py` 的 `SCAN_ROOTS`（`"tools"` → `"sdd/flow"`）、`check_dirs.py` 的 `"tools/**/*.py"` 等模式与其静态 import 目标、`check_manifests_guard`/`check_root_entries` 相关口径；
   - 文档：`AGENTS.md`、`.opencode/**`、`sdd/process/**`、`sdd/README.md`、`docs/**`、`.tao/knowledge/**`（含 `MEMORY.md`）。
3. 注意 `sdd` 目录无 `.manifests.toml`（`dir_guard_roots` 只护 `sdd/spec`），`sdd/flow` 无需新清单；若门控报需登记则最小处理并说明。
4. 不改任何门控判据、阈值、脚本逻辑。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>`：余下文件 rename 到 `sdd/flow/`；`tools/` 不存在；`sdd/flow` 可执行位（`.sh` 100755）保留。
2. 导入冒烟：`python3 -c "from sdd.flow import paths, manifest_data, writer_guard, heartbeat"` rc=0；`python3 sdd/flow/paths.py repo_root` 输出仓库根；`private_source.sh`/`replay_source.sh`/`bootstrap_node.sh` 等 `bash -n` rc=0。
3. `make check` rc=0（环境红按基线错误集逐行 diff 证明）；`check-dirs`、`check-root-entries`、`check-manifests-guard`、`check-knowledge-refs`、`check-comment-refs`、`check-task-number-refs`、`check-run-artifacts`、`check-tests-index`、`check-temp-dirs` rc=0（环境项单独证明）。
4. 活文件旧路径 `tools/infra` / 点模块 `tools.infra` 0 命中（豁免仅：`.tao/archive/**`、**已验证/归档**任务书、`.tao/adr/**`、`*/changelog.md`、`*.patch`，逐条登记、无通配）；**待派/未完成任务书（如 `.tao/tasks/M24/` 内引用 `tools/infra/...` 的件）须同批改指**；`tools/` 顶层条目仅剩 0 个。
5. 注入：`Makefile` 任一 `sdd/flow` 改回 `tools/infra` ⇒ 门控红；改坏一处导入/`sys.path` ⇒ 对应命令红；`cp`+md5 还原回绿。
6. 完成区 ≤30 行、不写运行期路径；证据脚本放运行期证据目录。

## 约束

- 只做搬迁与引用更新；不动 `sdd/spec`、`sdd/contracts`、`sdd/data`；不改脚本逻辑。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sdd-004/`。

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
