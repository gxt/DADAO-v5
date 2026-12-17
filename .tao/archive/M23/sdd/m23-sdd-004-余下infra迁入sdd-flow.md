# m23-sdd-004: 余下 `tools/infra` 迁入 `sdd/flow/`，去掉顶层 `tools/`

**模块**：sdd
**项目里程碑**：M23
**依赖**：`m23-tdd-004`、`m23-sdd-003`（先迁走测试域/规范域检查，本件迁剩余并删 `tools/`）
**可并行分片**：否（改 `Makefile` 等共享文件，串行）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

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

**测试结果**：通过 53/53；证据脚本（运行期证据目录内的 `run.sh`）rc=0；失败原因：无。
**修改文件**：`sdd/flow/**` 59 文件（自旧 infra 目录 rename，含 5 个 `.sh` 100755、`module_gates.toml`、共享库；仅自指/Usage/自检 fixture 路径更新）；`Makefile`（91 处路径 + `compileall sdd/flow`）；`sdd/tools/check_contract_spec_facts.py`（A9 代码根/排除/自检树）；`sdd/process/Process-01/04/05/06/07/09*.md`、`sdd/README.md`、`docs/repository-layout.md`、`docs/TestReports/M13-*`、`.opencode/{agents/{architect,reviewer}.md,commands/complete.md}`、`AGENTS.md`、`.tao/knowledge/{milestones-m23,mirrors,nodes}.md`；`firmware/lib/bootrom_guard.py`、`hdl/{README.md,tools/**}`、`idl/tools/**`、`kernel/**`、`sim/**`、`tdd/**`、`toolchain/**`、`userland/**` 的导入/sys.path/自指路径；本任务书。
**验收结果**：`git diff -M --summary <BASE>` 59 rename（98–100%）+ 删除 `.gitkeep`，无 mode change；`tools/` 不存在（`ls` rc=2、`git ls-files tools` 0 行）；5 个 `.sh` 均 100755，`bash -n` 全 rc=0；导入冒烟 rc=0，`sdd/flow/paths.py repo_root` 输出仓库根 rc=0，`compileall sdd/flow` rc=0，消费入口 `make_vmlinux.py --help`/`make_defconfig.py --help`/`check_components`/`check_module validate` rc=0；`check-dirs`/`check-root-entries`/`check-manifests-guard`/`check-knowledge-refs`/`check-comment-refs`/`check-task-number-refs`/`check-run-artifacts`/`check-tests-index`/`check-private-dirs` 全 rc=0，`check-task-number-refs --self-test`/`check-comment-refs --self-test` rc=0，`check_archive`/`check_writer_guards`（35/35）/`check_contract_spec_facts`（727 文件、A 类失败 0）/`check-qemu-forms` rc=0；`check_milestones_fresh` rc=1 与 `check-temp-dirs` rc=2 均为环境红（并发会话未入台账 worktree `m24-infra-012`；他任务陈旧目录 `INFRA-102t` 0 B），各自与基线错误集归一化后逐行 diff 相同；`make check` rc=2 停于 `check-milestones-fresh` 同行环境红，`check-private-dirs` 单跑 rc=0。
**旧路径**：活文件旧路径（路径形/点模块形）非豁免 0 命中（split-pair 0）；豁免逐条登记：归档 590 文件/2046 处、ADR 3 文件/8 处、已验证任务书 38 文件/214 处、本任务书旧路径清单 11 处、`*/changelog.md` 2 文件/4 处、`*.patch` 0 处；无待派/未完成其它任务书命中。
**注入**：`Makefile` 的 `check-dirs` 改回旧路径 ⇒ `make check-dirs` rc=2 红，`cp`+md5（`c8a501ad…`）还原 rc=0 绿；`kernel/tools/linux/make_vmlinux.py` 导入改回旧模块 ⇒ `--help` rc=1 红，还原 md5（`50490c1c…`）rc=0 绿；`hdl/tools/chipyard/inst_sweep.py` `sys.path` 改回旧目录 ⇒ rc=1 红，还原 md5（`cd030939…`）rc=0 绿；均有 md5+diff 变更断言、独立 phase 目录，还原后 md5 与注入前相等。
**新发现/坑**：隐藏扫描面 `sim/tools/qemu/semantics_gate.py` 的 `_UMON_SCAN_DIRS` 与 `Makefile` 的 `compileall` 仍指顶层 `tools`（`make check` 才暴露），已随迁；门控扫描面与 selftest fixture 须同迁（`check_task_number_refs`/`check_comment_refs` 的 `SCAN_ROOTS`、`check_contract_spec_facts` 的 `CODE_ROOTS`/排除/自检树、`check_dead_refs`/`check_dirs` glob）；`toolchain/tools/infra` 是独立模块路径，批量替换须排除前缀；`check_dead_refs`（非 L1）仍报 9 处基线既有缺失，非本任务引入。
**遗留问题**：无（环境红 `check-milestones-fresh`/`check-temp-dirs`/`make check` 已按基线同行 diff 证明、重试 0 次；无未完成项）。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：逐文件核对 59 rename + 187 路径修改 + 文档/门控改动；确认除路径替换、扫描面/自检 fixture 与文档同步外无逻辑、阈值、函数签名变更；`git diff --check` rc=0；无新增任务号/辩解型注释。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 批量替换误伤 3 处 `toolchain` 路径（出现 `"toolchain"/"sdd"/"flow"`） | ✅已修 | 恢复为 `"toolchain"/"tools"/"infra"` | `git grep` 无异常；三文件 `--help` rc=0 |
| 批量替换误改 `sdd/contracts/README.md`（禁止改 `sdd/contracts`） | ✅已修 | 恢复原文 | `git diff -- sdd/contracts/README.md` 空 |
| 隐藏扫描面 `sim/tools/qemu/semantics_gate.py::_UMON_SCAN_DIRS` 仍指 `tools`，`make check-qemu-forms` rc=1 | ✅已修 | 改为 `sdd/flow` | `make check-qemu-forms` rc=0（扫描 146 文件、0 命中） |
| `Makefile` 仍有 `compileall tools` 目标 | ✅已修 | 改 `compileall sdd/flow`；`Process-07` 同步 | `compileall` rc=0；Process-07 diff 核对 |
| 门控扫描面/自检 fixture（task-number/comment/dead_refs/dirs/contract-spec-facts） | ✅已修 | `"tools"`→`"sdd/flow"` 等 + fixture 路径 | 各 self-test/direct 调用 rc=0 |
| 文档与规则面（AGENTS/.opencode/sdd/process/docs/knowledge） | ✅已修 | 路径同步；`sdd/README.md` 增 `sdd/flow/` 行；ledger 列格式不变 | `check-knowledge-refs`/`check_milestones_fresh` rc=0 |
| 证据脚本初版环境红比对含全量 PASS 行且 split-pair 未套豁免；并发 worktree `m24-infra-012` 新增 `check-milestones-fresh` 环境红 | ✅已修 | 仅取 VIOLATION/结果 FAIL 并归一化 mtime；split-pair 按同豁免分类；`check-milestones-fresh` 与 `make check` 按目标对照基线错误集 | 运行期证据目录内 `run.sh` rc=0（53 PASS） |
| 本任务书旧路径清单 11 处 | ⏸豁免（任务书口径） | 保留任务目标原文；按当前任务书豁免登记 | 非豁免 0 命中；待派其它任务书无命中 |

判决：无未修实现 finding，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（worktree `/home/ubuntu/.local/share/opencode/worktree/687cc5/m23-sdd-004`，BASE=`c2255cf45`，HEAD=`4eea69e66`）：

- 变更集：`git diff -M --summary 9e92508b2` = 59 rename + 1 delete（`tools/infra/.gitkeep`）；`tools/` 不存在（`ls` rc=2、`git ls-files tools` 0 行）；5 个 `.sh` 均 100755；`git status --porcelain -uall` 0 项（无 untracked/modified）。
- 导入冒烟：`python3 -c "from sdd.flow import paths, manifest_data, writer_guard, heartbeat"` rc=0；`python3 sdd/flow/paths.py repo_root` 输出仓库根 rc=0；5×`bash -n` 全 rc=0；`compileall sdd/flow` rc=0。
- 门控：`check-dirs` rc=0、`check-root-entries` rc=0、`check-manifests-guard` rc=0、`check-knowledge-refs` rc=0、`check-comment-refs` rc=0、`check-task-number-refs` rc=0、`check-run-artifacts` rc=0、`check-tests-index` rc=0、`check-private-dirs` rc=0、`check-writer-guards` 35/35 rc=0、`check-contract-spec-facts` 727 文件 rc=0、`check-qemu-forms` rc=0。
- `make check` rc=2 停于 `check-milestones-fresh`（VIOLATION: R1 m23-tdd-005 有 worktree 但未列入台账），属环境红（并发任务 `m23-tdd-005` 未入台账），非本任务引入。
- 注入 2 路：`Makefile` `check-dirs` 改回 `tools/infra` ⇒ `make check-dirs` rc=2 红，`cp`+md5（`c8a501ad…`）还原 rc=0 绿；`kernel/tools/linux/make_vmlinux.py` 导入改回 `tools.infra` ⇒ `--help` rc=1 红（ModuleNotFoundError），`cp`+md5（`50490c1c…`）还原 rc=0 绿。均非 git 还原。

**约束核验**：

- 变更集 = `git merge-base HEAD master` 起算的工作提交（`b547c4ed1`+`4eea69e66`）与实际文件一致；59 rename 只改自指/Usage/sys.path/导入路径与扫描面/自检 fixture，无逻辑/判据变化。
- 消费者 import/sys.path 改 `sdd.flow` 正确；`Makefile` 91 处路径 + `compileall sdd/flow`；`check_contract_spec_facts` A9 根、`check_task_number_refs`/`check_comment_refs` 的 `SCAN_ROOTS`、`_UMON_SCAN_DIRS`、`check_dirs` glob 同步。
- `docs/TestReports/M13-*`、`kernel/.manifests.toml`、`.tao/knowledge/*` 只改路径命令，合规。
- 活文件 `tools/infra`/`tools.infra` 0 命中（豁免：归档 1847、ADR 7、已验证任务书 206、changelog 4、patch 0）；`toolchain/tools/infra/` 不被误伤。

**判决**：Accepted

#### 提交审计（architect）

- 档位：`WIP:`；提交号 `b547c4ed113773bdf46877396709d67c5d940eb9`（rebase 后）。
- 对账：`git status --porcelain -uall` 248 项 = 1 D(`tools/infra/.gitkeep`) + 188 M + 59 R/RM；`git diff -M --summary` 59 rename + 1 delete；5 个 `.sh` 均 100755；`tools/` 不存在；`git diff --check` rc=0；无 untracked（无 `__pycache__`）。
- 内容核对：59 rename 只改自指/Usage/sys.path/导入路径与扫描面/自检 fixture（REPO/"tools"/"infra"→"sdd"/"flow"、SCAN_ROOTS、glob），无门控判据/阈值/逻辑改动；`paths.py` `parents[2]` 不变；消费者改动全为 `("tools","infra")`→`("sdd","flow")` sys.path 元组与自指路径；`Makefile` 仅路径（`compileall sdd/flow`，无残留顶层 `tools/`）。
- 独立重跑（rebase 后）：check-dirs / root-entries / manifests-guard / knowledge-refs / comment-refs / task-number-refs / run-artifacts / tests-index / private-dirs / writer-guards(35/35) / contract-spec-facts(727 文件) / qemu-forms 全 rc=0；task-number/comment-refs `--self-test` rc=0；导入冒烟 rc=0；`paths.py repo_root` rc=0；5×`bash -n` rc=0；`compileall sdd/flow` rc=0。
- 环境红：`check-temp-dirs` rc=2（`/tmp/opencode/INFRA-102t` 0 B 他任务陈旧目录，非本任务，未删）；`check-milestones-fresh` rebase 前 rc=2（R1 并发 worktree `m24-infra-012` 未入台账），rebase 后 rc=0（随 master 引入该任务书而消解）。
- 注入 2 路：`Makefile` `check_dirs.py` 回旧路径 ⇒ `make check-dirs` rc=2 红，`cp`+md5 还原回绿；`kernel/tools/linux/make_vmlinux.py` 导入回 `tools.infra` ⇒ `--help` rc=1 红（ModuleNotFoundError），`cp`+md5 还原回绿。均非 git 还原。
- 合规判断：`docs/TestReports/M13-*`（2 份历史报告）仅改「复现」命令 `tools/infra/remote.py`→`sdd/flow/remote.py`，结论/数字未动，且 m23-tdd-001/m23-sdd-001 已有同先例（迁移时同步 TestReports 路径）⇒ 合规，不改回；`kernel/.manifests.toml` 仅改注释中 `fetch.py` 指针、数据未动 ⇒ 合规；`.tao/knowledge/{milestones-m23,mirrors,nodes}.md` 仅改命令/代码路径 ⇒ 合规。
- rebase：基线 `9e92508b2` → master `c2255cf45`（仅 `milestones-m24.md` + `m24-infra-012` 任务书，无文件重叠）rebase rc=0；rebase 后 `merge-base --is-ancestor master HEAD` 成立，关键门控复跑全绿。
