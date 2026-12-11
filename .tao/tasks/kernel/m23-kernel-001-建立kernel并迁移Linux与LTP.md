# m23-kernel-001: 建立 `kernel/` 并迁移内核/LTP 代码、测试与脚本

**模块**：kernel
**项目里程碑**：M23
**依赖**：`m23-firmware-001`（同类目录归位先例）、`m22-*` 内核/LTP 现状
**可并行分片**：否（跨目录引用单点）
**预估**：8–16 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始

## 背景

用户 2026-12-11 裁定：仓库根建立 **`kernel/`**，按 **1:1 镜像**迁入：

| 现路径 | 新路径 |
| --- | --- |
| `components/linux/` | `kernel/linux/`（patches/series/README/changelog/kernel-diff 文档） |
| `components/ltp/` | `kernel/ltp/`（patches/series/README/changelog） |
| `tests/unit/linux/` | `kernel/tests/unit/linux/` |
| `tools/linux/` | `kernel/tools/linux/` |

这会打破「所有上游组件都在 `components/`」的统一约定（`components/linux`、`components/ltp` 是 manifest 里的组件补丁树），因此必须同步更新 manifest、门控与文档；**不改补丁内容**（`git mv` 纯迁移）。

## 目标

1. 四个目录 `git mv` 到 `kernel/` 的 1:1 位置；新增 `kernel/README.md`（归属、构建入口、与 `spec/`/`contracts/` 的关系）。
2. **manifest**：`manifests/components.lock.toml` 的 linux/ltp 条目 `patch_dir`/`patch_series` 改指 `kernel/linux/...`、`kernel/ltp/...`；相关注释路径同步；`components/.manifests.toml` 从 `subdirs`/`subdir_owners` 删除 `linux`、`ltp`。
3. **门控与工具**（活文件，禁改 `.tao/archive/**`）：
   - `tools/infra/check_component_changelog.py`：扫描面加入 `kernel/linux`、`kernel/ltp`（或等价扩展）并更新自测注入；
   - `tools/infra/check_writer_guards.py`：`tools/linux/...` 三条登记与 `_read(...)` 路径；
   - `tools/infra/check_comment_refs.py`：`MACHINE_FILES`；
   - `tools/testcases/check_test_artifacts.py`：`suite_paths.py` 路径；
   - `tools/testcases/check_tests_index.py` 与 `tests/unit.yaml`：`tests/unit/linux/**` 的引用（若有）；
   - `tools/testcases/{longrace_matrix,longrace_sched}.py`：命令串里的 `tools/linux/...`；
   - `tools/qemu/*`、`tools/infra/musl_sigframe_probe.py` 等注释/路径引用。
4. **代码 import 与路径深度**：
   - `tools/linux/*` 内 `from tools.linux import ...` → 新包路径；`paths.py` 的 `parents[2]` → `parents[3]`；其它脚本的 `REPO_ROOT` 同步；
   - `tests/unit/linux/*.py` 的 `from tools.linux import ...` → `from kernel.tools.linux import ...`；`parents[3]` → `parents[5]`（或改为按 `kernel/` 根派生）；
   - `tests/ee-system/system_lib.py` 的 `from tools.linux import ...`；
   - `kernel/tools/linux/suite/*` 内互相 import 与 `tests/unit/linux/suite/...` 数据路径。
5. **Makefile**：所有 `tools/linux/...`、`tests/unit/linux/...`、`components/linux/...`、`components/ltp/...` 的目标/帮助/注释改指 `kernel/...`（含 `check-linux-k0..k6`、`linux-*`、`build-bootrom` 无关项、`check-config-pins`、suite/longrace 成员命令）。
6. **文档**：`docs/Process-07` 中 `tests/unit/linux`/`tools/linux`/`components/linux` 路径；`.tao/knowledge/MEMORY.md` 指针；`kernel/*/README.md` 内自指路径；`components/linux/README.md` 迁入后自指更新。
7. 不改变行为：补丁内容、测试判据、脚本逻辑除路径/导入外不变。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary` 显示 4 个目录内容为 rename（`.patch`/`.S`/`.yaml` 等 100%），脚本仅路径/导入改动；`git status` 文件集与完成区一致。
2. `python3 tools/infra/check_patch_tree.py`（共享源根）rc=0；`apply_series --component linux/ltp` 能按新 manifest 路径工作（`check-source-state` 或私有根抽验）。
3. `make check-config-pins` rc=0（它按 `components/linux/...` 解析 Kconfig，路径改后必须仍工作）；`make check-linux-k0` 与 `check-linux-k6` rc=0（至少各一个 K 门控）。
4. `make check`（L1）中与本迁移相关的门控全 0：`check-component-changelog`/`check-writer-guards`/`check-comment-refs`/`check-tests-index`/`check-test-artifacts`/`check-dirs`/`check-tasks`/`check-knowledge-refs`/`check-root-entries`；`check-manifests-guard` 若仍为 M24 台账基线红，记录 KNOWN-RED 并证明与本任务无关。
5. 活文件旧路径 0 命中：`components/linux`、`components/ltp`、`tests/unit/linux`、`tools/linux`（排除 `.tao/archive/**`、历史任务书/ADR/changelog 叙述、以及 `kernel/linux/patches/**` 内补丁正文——逐条列豁免）。
6. 注入：把 `Makefile` 某目标指回旧路径（或删 `kernel/tools/linux/paths.py`）⇒ 对应门控红；`cp`+md5 还原后回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述路径相关文件 + `kernel/**` + 本任务书；不改补丁内容、不改 `spec/`/`.tao/contracts/`、不改内核/QEMU/gem5 行为。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-kernel-001/`。
- 主工作树可能有他会话的在途修改（如 `components/chipyard/**`）：**不要动**；本任务只在自己的 worktree 内提交。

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
