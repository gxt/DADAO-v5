# m23-tdd-001: 建立 `tdd/`（tests 改名 + tools/testcases 合并）

**模块**：tdd
**项目里程碑**：M23
**依赖**：`m23-sdd-001` 与 `m23-infra-005`（会重写 `Makefile`/`AGENTS.md`/`docs/**`/`.opencode/**` 与任务书路径，必须**先合入**）
**可并行分片**：否（测试路径被全仓引用）
**预估**：16–24 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始

## 派发前置（硬条件）

1. `m23-sdd-001` 已合入 master，worktree 已删除；
2. `git worktree list` 中无会改 `Makefile`/`AGENTS.md`/`docs/**`/`.opencode/**` 的在途任务；
3. `check-patch-tree` 0 problem（共享组件树不漂移）。
派单前用 `git log --oneline -5` + `git worktree list` 现场复核并记录。

## 背景

用户 2026-12-13 裁定：仓库根 `tests/` 改名为 **`tdd/`**，并把 `tools/testcases/` **合并进 `tdd/tools/`**（脚本与测试向量分层，避开 `arch/inst/tset/unit/README.md` 同名冲突）。

| 现路径 | 新路径 |
| --- | --- |
| `tests/`（向量、索引、ee-*、fuzz、data、shared） | `tdd/` |
| `tools/testcases/`（门控/生成器/长跑/parity/lib） | `tdd/tools/` |

## 目标

1. `git mv tests tdd`；`git mv tools/testcases/* tdd/tools/`（保留 `tdd/tools/README.md`，与 `tdd/README.md` 各归其位）；`tools/` 下不再有 `testcases/`。
2. **索引与门控**：
   - `tools/testcases/check_tests_index.py` → `tdd/tools/check_tests_index.py`：`TEST_TREE_BASES` 由 `("tests","toolchain/tests","sim/tests")` 改为 `("tdd","toolchain/tests","sim/tests")`；`tests/{inst,arch,unit,tset}.yaml` 与 `<scope>/` 路径随迁；self-test 注入路径同步；
   - `check_test_artifacts.py`、`check_runner_reap.py`、`longrace*.py`、`run_artifacts.py`、`l2_run.py`、`l3_*`、`sampling.py`、`report_io.py` 等全部路径/`lib` 导入；
   - `tests/unit/gem5`→`sim/tests/unit/gem5` 等已归位的例外保持不变。
3. **代码 import 与路径深度**：
   - `tdd/tools/*` 的 `REPO_ROOT`/`parents[N]` 按新位置修正；`tdd/tools/lib/*` 的相互导入与 `tools.testcases.lib` 点模块引用改 `tdd.tools.lib`（或路径注入）；
   - `tdd/ee-*`、`tdd/arch`、`tdd/fuzz`、`sim/tests`、`kernel/tests`、`toolchain/tests` 对 `tools/testcases` 的引用；
   - Makefile：所有 `tests/...`、`tools/testcases/...` 目标/帮助/longrace 成员命令。
4. **清单**：根 `.manifests.toml` 的 `dir_guard_roots` 中 `"tests"` → `"tdd"`；`tests/ee-tiny/.manifests.toml` 随迁（文件键不变）；`tdd/tools` 是否需要清单按 guard 规则判定。
5. **文档/规则**：`AGENTS.md`、`.opencode/**`、`docs/**`（含 `docs/Process*` 若已迁 sdd 则改 `sdd/process/**`）、`.tao/knowledge/**`、各 README 的自指路径。
6. 行为不变：测试判据、向量内容、门控断言除路径/导入外不变。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 全量显示 `tests→tdd` 与 `tools/testcases→tdd/tools` 为 rename；测试向量内容逐字节不变（抽 ≥8 个 `.S/.ll/.yaml` `cmp`）。
2. `check-tests-index` rc=0（条数与 BASE 一致，落点计数含 `tdd`/`toolchain/tests`/`sim/tests`）+ `--self-test` rc=0；`check-test-artifacts`/`check-run-artifacts` rc=0。
3. `make check`（L1）rc=0；`make check-inst-asm`、`check-arch-smoke`、`check-userland` 抽 2 个 rc=0（长跑类不在本任务全量）。
4. `check-manifests-guard`/`check-dirs`/`check-root-entries`/`check-comment-refs`/`check-knowledge-refs`/`check-tasks`/`check-task-number-refs` rc=0。
5. 活文件旧路径 0 命中：`tests/`、`tools/testcases`（排除 `.tao/archive/**`、`.tao/tasks/**`、ADR、changelog、`*.patch`——逐条豁免、无通配）；`tests/` 需注意 `unittest`/`pytest` 等词不是路径。
6. 注入：把 `TEST_TREE_BASES` 改回 `tests` ⇒ `check-tests-index` 红；把某 `tdd/tools` 脚本 `parents[N]` 改错 ⇒ 对应门控红；`cp`+md5 还原回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改路径相关文件 + `tdd/**` + 本任务书；不改测试判据/向量内容、不改 `spec/`/契约、不改组件行为。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-tdd-001/`。
- 主工作树可能有他会话在途修改：不要动；合并前按 `merge-base` 规则 rebase。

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
