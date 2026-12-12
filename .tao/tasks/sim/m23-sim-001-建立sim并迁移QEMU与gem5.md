# m23-sim-001: 建立 `sim/` 并迁移 QEMU/gem5 代码、测试与脚本

**模块**：sim
**项目里程碑**：M23
**依赖**：`m23-kernel-001` / `m23-toolchain-001`（同类目录归位先例）
**可并行分片**：否（跨目录引用单点）
**预估**：6–12 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始

## 背景

用户 2026-12-12 裁定：仓库根建立 **`sim/`**，把 QEMU 与 gem5 相关的代码、测试与脚本 1:1 迁入；**chipyard 与 `tests/ee-*` 执行环境不迁**：

| 现路径 | 新路径 |
| --- | --- |
| `components/qemu/` | `sim/qemu/` |
| `components/gem5/` | `sim/gem5/` |
| `tools/qemu/` | `sim/tools/qemu/` |
| `tools/gem5/` | `sim/tools/gem5/` |
| `tests/unit/gem5/` | `sim/tests/unit/gem5/` |

这会打破 `components/` 统一约定（qemu/gem5 是 manifest 组件补丁树），需同步 manifest、门控、文档；**不改补丁/测试判据内容**（`git mv` 纯迁移，脚本只改路径/导入）。

## 目标

1. 上述路径 `git mv` 到 `sim/`；新增 `sim/README.md`（归属、构建入口、与 manifest 的关系）。`components/` 只剩 chipyard。
2. **manifest**：`manifests/components.lock.toml` 的 qemu/gem5 `patch_dir`/`patch_series` 改指 `sim/...`；相关注释同步；`components/.manifests.toml` 从 `subdirs`/`subdir_owners` 删除 `qemu`、`gem5`。
3. **门控与工具**：
   - `tools/infra/check_component_changelog.py`：扫描面加入 `sim`（`sim/*/changelog.md`），更新自测注入；
   - `tools/infra/check_comment_refs.py`：`SCAN_ROOTS` 加 `sim`；
   - `tools/infra/module_gates.toml` / `check_module.py` / `private_install.py` / `writer_guard.py` / `check_install_tools.py`：qemu/gem5 的 gate 路径与安装根路径；
   - `tools/testcases/*`、`tools/infra/musl_sigframe_probe.py` 对 `tools.qemu`/`tools.gem5` 的 import（改 `sim.tools.qemu` 等）；
   - `tools/infra/check_dirs.py`/`check_root_entries` 相关白名单（如需要）。
4. **代码 import 与路径深度**：
   - `sim/tools/{qemu,gem5}/*` 的 `REPO_ROOT`/`parents[N]` +1；互相 import；
   - `sim/tests/unit/gem5/*` 的 `parents[N]` +2；对 `tools/gem5`/`components/gem5` 的路径；
   - `tests/ee-*`（tiny/user/vast/system）、`tests/arch/*`、`tests/shared/*` 对 `tools/qemu`/`tools/gem5`/`tests/unit/gem5`/`components/{qemu,gem5}` 的引用（**不移动这些目录**，只改路径）。
5. **Makefile**：`build-qemu`/`build-gem5`/`qemu-system-dadao` 安装、`check-qemu-*`/`check-gem5-*`/`check-wuming-*`/`check-tiny-hmon`、`id l` 四方差、longrace 成员命令等全部路径与帮助文本。
6. **文档**：`docs/Process-07`、`docs/repository-layout.md`、`README.md`、`.tao/knowledge/MEMORY.md`、相关 README 自指路径。
7. 行为不变：补丁内容、测试判据、脚本逻辑除路径/导入外不变。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 全量（不带 pathspec）显示 5 组目录内容为 rename；补丁 100%；脚本仅路径/导入改动；完成区文件集与 `git status` 一致。
2. `python3 tools/infra/check_patch_tree.py` rc=0；`--source-state` 对 qemu/gem5 均 `content=OK`；`apply_series --component qemu|gem5` 私有根抽验。
3. `make build-qemu` 与 `make build-gem5`（或对应目标，可复用现有构建树）rc=0；`check-gem5-decode`、`check-wuming-cycles`、`check-tiny-hmon`、`check-inst-asm` 至少抽 3 个 rc=0。
4. `check-component-changelog`（+self-test）/`check-comment-refs`/`check-tests-index`/`check-writer-guards`/`check-dirs`/`check-root-entries`/`check-tasks`/`check-knowledge-refs`/`check-module-gates` rc=0；`check-manifests-guard`/`check-milestones-fresh` 若仍为他会话基线红，记录 KNOWN-RED 并证明无关。
5. 活文件旧路径 0 命中（排除 `.tao/archive/**`、历史任务书/ADR/changelog/补丁正文，逐条列豁免、无目录通配）。
6. 注入：把 `Makefile` 某目标指回旧 `tools/gem5/...` ⇒ 门控红；把 `sim/tools/gem5` 某脚本 `parents[N]` 改错 ⇒ 红；`cp`+md5 还原后回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述路径相关文件 + `sim/**` + 本任务书；不改补丁内容、不改 `spec/`/`.tao/contracts/`、不改仿真器行为。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sim-001/`。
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
