# m23-toolchain-001: 建立 `toolchain/` 并迁移 LLVM/musl/picolibc 代码、测试与脚本

**模块**：toolchain
**项目里程碑**：M23
**依赖**：`m23-kernel-001`（同类目录归位先例）、`m23-firmware-001`
**可并行分片**：否（跨目录引用单点）
**预估**：8–16 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始

## 背景

用户 2026-12-11 裁定：仓库根建立 **`toolchain/`**，把 LLVM、musl、picolibc 的组件补丁、测试与脚本全量迁入（1:1 镜像）：

| 现路径 | 新路径 |
| --- | --- |
| `components/llvm-project/` | `toolchain/llvm-project/` |
| `components/picolibc/` | `toolchain/picolibc/` |
| `components/musl/` | `toolchain/musl/` |
| `tests/unit/llvm/` | `toolchain/tests/unit/llvm/` |
| `tests/unit/picolibc/` | `toolchain/tests/unit/picolibc/` |
| `tests/tset/libc-test/` | `toolchain/tests/tset/libc-test/` |
| `tests/tset/llvm-ts/` | `toolchain/tests/tset/llvm-ts/` |
| `tools/llvm/` | `toolchain/tools/llvm/` |
| `tools/infra/{build_musl.py,build_picolibc.py,check_musl_freshness.py,test_picolibc_smoke.py}` | `toolchain/tools/infra/`（同名） |

这会打破「上游组件都在 `components/`」的约定，必须同步 manifest、门控、索引与文档；**不改补丁/测试判据内容**（`git mv` 纯迁移，脚本只改路径/导入）。

## 目标

1. 上述路径 `git mv` 到 `toolchain/`；新增 `toolchain/README.md`（归属、构建入口、与 `manifests/` 的关系）。`components/` 只保留 chipyard/gem5/qemu。
2. **manifest**：`manifests/components.lock.toml` 的 llvm-project/picolibc/musl/libc-test `patch_dir`/`patch_series` 改指 `toolchain/...`；相关注释同步；`components/.manifests.toml` 从 `subdirs`/`subdir_owners` 删除 `llvm-project`、`picolibc`、`musl`。
3. **索引/门控**（活文件，禁改 `.tao/archive/**`）：
   - `tests/tset.yaml` 中 `file: tset/libc-test/...`、`tset/llvm-ts/...` 的条目：因 `check_tests_index` 要求 `file` 位于 `tests/` 下，迁出后必须删除/改造这些条目（保留 tset 其它成员），并同步 `tools/testcases/check_tests_index.py` 的对应规则/注释；
   - `tools/infra/check_component_changelog.py`：扫描面加入 `toolchain`（注意 `toolchain/*/changelog.md` 与 `toolchain/tests/tset/*/changelog.md` 两层），更新 9 类自测注入；
   - `tools/infra/check_writer_guards.py`、`check_comment_refs.py`、`check_test_artifacts.py`、`check_install_tools.py` 等对 `tools/llvm`、`components/{llvm-project,musl,picolibc}` 的引用；
   - `tools/testcases/{longrace_matrix,longrace_sched,validate_mc_vectors}.py` 等命令串/常量。
4. **代码 import 与路径深度**：
   - `toolchain/tools/llvm/*` 内相互 import 与 `from tools.infra ...`（保留仓库根 `tools/infra` 可用）；
   - 4 个 infra 脚本：`import paths`/`toolchain_id` 改为 `from tools.infra import paths, toolchain_id`（或入 sys.path），`REPO_ROOT` 深度 +1；
   - `toolchain/tests/unit/{llvm,picolibc}/*` 的 `parents[N]` +2（`tests/unit/llvm/x.py` 3 层 → `toolchain/tests/unit/llvm/x.py` 5 层）、对 `tools/llvm`/`components/llvm-project` 的路径；
   - `tests/ee-user/*`（run_libc_test/run_llvm_ts 等）对 `tests/tset/{libc-test,llvm-ts}` 与 `tools/llvm` 的引用；
   - `tests/unit/host/*`、`tests/ee-system/*` 对 `components/llvm-project`/`tools/llvm` 的引用。
5. **Makefile**：`check-lit`/`check-unit`/`check-musl-freshness`/`build-musl*`/`build-picolibc`/`test-picolibc-smoke`/`check-install-tools`/`tset` 目标等全部路径；帮助文本。
6. **文档**：`docs/Process-07`、`docs/Process-08`、`README.md`、`.tao/knowledge/MEMORY.md`、各 README 自指路径。
7. 行为不变：补丁内容、测试判据、脚本逻辑除路径/导入外不变。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 全量（不带 pathspec）显示 8 组目录内容为 rename，补丁 `100%`；脚本仅路径/导入改动；完成区文件集与 `git status` 一致。
2. `python3 tools/infra/check_patch_tree.py` rc=0；`--source-state` 对 llvm-project/picolibc/musl 均 `content=OK`；`apply_series --component libc-test` 在私有源根可应用。
3. `make check-musl-freshness` rc=0；`make check-picolibc-smoke`（或对应目标）rc=0；`make check-lit` rc=0；`make check-unit` 中 `diff_ir_lli`/`check_tests_index` 等 rc=0。
4. `check-component-changelog`（含 `--self-test`）/`check-writer-guards`/`check-comment-refs`/`check-tests-index`/`check-test-artifacts`/`check-dirs`/`check-tasks`/`check-knowledge-refs`/`check-root-entries` rc=0；`check-manifests-guard` 若仍为 M24 基线红，记录 KNOWN-RED 并证明无关。
5. 活文件旧路径 0 命中（排除 `.tao/archive/**`、历史任务书/ADR/changelog/补丁正文，逐条列豁免、无目录通配）。
6. 注入：把 `Makefile` 某目标指回旧 `tools/llvm/...` ⇒ 对应门控红；把 `toolchain/tools/llvm` 某脚本 `parents[N]` 改错 ⇒ 红；`cp`+md5 还原后回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述路径相关文件 + `toolchain/**` + 本任务书；不改补丁内容、不改 `spec/`/`.tao/contracts/`、不改编译器/库行为。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-toolchain-001/`。
- 主工作树可能有他会话在途修改：不要动；只在 worktree 内提交。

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
