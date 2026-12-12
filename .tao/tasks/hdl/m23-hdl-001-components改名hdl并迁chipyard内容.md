# m23-hdl-001: `components/` 改名 `hdl/` 并迁入 chipyard 相关测试/脚本（含 fpga 待裁定）

**模块**：hdl
**项目里程碑**：M23
**依赖**：`m23-sim-001`（同类归位先例）
**可并行分片**：否（跨目录引用单点）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 派发前置（硬条件，任一不满足不得派单）

1. `m21-chipyard-044` 与 `m22-chipyard-005` 均已合入 `master`，且其 worktree 已删除；
2. `git worktree list` 中不再有 chipyard 任务 worktree；
3. `python3 tools/infra/check_patch_tree.py` 中 chipyard 段 0 problem；
4. 届时 `git log --oneline -5` 与 `git worktree list` 现场复核，写入派单记录。

原因：M21/M22 正在改 `components/chipyard/patches/**`，目录改名会与其分支产生大面积冲突/覆盖。

## 背景

用户 2026-12-12 裁定：`components/` 只剩 chipyard，应改名为 **`hdl/`**；把 `tests/` 与 `tools/` 中与 chipyard 相关的内容迁入该目录。**fpga 是否迁入待裁定**（推荐迁入 `hdl/fpga/`，理由见下）。

## 目标

1. `git mv components hdl`（保留 `hdl/chipyard/**` 与 `hdl/.manifests.toml` 历史）；`manifests/dir-guard-roots.toml` 的 `"components"` → `"hdl"`。
2. `manifests/components.lock.toml` 的 chipyard `patch_dir`/`patch_series` → `hdl/chipyard/...`；相关注释同步。
2b. `git mv fpga/genesys2 hdl/board-genesys2`、`git mv fpga/fesvr hdl/fesvr`，删除空 `fpga/`；`fpga/README.md` 合并进 `hdl/README.md`（不保留 `fpga` 子目录名）；更新全部 `fpga/...` 引用。
3. `git mv tools/chipyard hdl/tools/chipyard`；`git mv tools/testcases/lib/chipyard_engine.py hdl/tools/lib/chipyard_engine.py`（或 `hdl/tools/chipyard/engine.py`，取一处并在 README 写死），更新全部消费者：
   - `tests/arch/**`（`run_arch.py`、`common/platform.py`、`*_rtl.py` 等）；
   - `tests/ee-{tiny,user,vast,system}`（这些目录**不移动**，只改 import/路径）；
   - `tools/testcases/{longrace_matrix,longrace_sched}.py`、`tools/testcases/lib/*` 其它引用；
   - `sim/tools/*`、`kernel/tools/*` 若引用 chipyard。
4. `hdl/.manifests.toml`：`subdirs` 与 `subdir_owners` 按迁入结果更新（`chipyard`，若 fpga 迁入则加 `fpga`；`tools` 是否纳入清单视 `check-manifests-guard` 的递归规则，默认只列直接子目录）。
5. 门控与文档：`tools/infra/check_component_changelog.py` 扫描面 `components` → `hdl`；`check_comment_refs.py` 的 `SCAN_ROOTS` 加 `hdl`、去 `components`；`check_dirs.py`/`check_root_entries` 相关；`Makefile`（chipyard 构建/门控/IDL 四方差/longrace 成员）、`docs/Process-07`、`docs/repository-layout.md`、`README.md`、`.tao/knowledge/MEMORY.md`。
6. 行为不变：补丁内容、门控判据、脚本逻辑除路径/导入外不变。

## fpga 处置（用户 2026-12-12 裁定：迁入，但扁平化）

- `fpga/genesys2/` → `hdl/board-genesys2/`（**改名**，明确“板级”层级）；
- `fpga/fesvr/` → `hdl/fesvr/`（保留上游名 fesvr：Verilator/RTL 仿真的 host 前端）；
- **不保留 `fpga/` 这一层目录名**；`fpga/README.md` 内容合并进 `hdl/README.md`（层级总览 + 板级/前端说明），原文件删除；
- 同步 13 处 `fpga/...` 引用（`tools/host/README.md`、`docs/Process-07`、Makefile/脚本、`hdl/board-genesys2/*` 自指等）；`grep -rn "fpga/"`（活文件）应为 0（历史任务书/ADR/archive 豁免）。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 全量显示 `components→hdl` 及其他迁移为 rename；chipyard 补丁 100%；完成区与 `git status` 一致。
2. `check_patch_tree` chipyard 段 0 problem，`--source-state chipyard` `content=OK`；`apply_series --component chipyard` 私有根可应用。
3. `make check-module COMPONENT=chipyard`（或 `check-module-gates`）rc=0；`check-idl-full` 不在本任务要求（重型），但 `check-gem5-decode` 等不回归。
4. `check-component-changelog`（+self-test）/`check-comment-refs`/`check-dirs`/`check-root-entries`/`check-manifests-guard`/`check-tests-index`/`check-tasks`/`check-knowledge-refs` rc=0。
5. 活文件旧路径 0 命中（`components/`、`tools/chipyard`、`tools/testcases/lib/chipyard_engine.py`；排除 `.tao/archive/**`、历史任务书/ADR/changelog、补丁正文——逐条列豁免、无通配）。
6. 注入：把 Makefile 或某消费者指回旧路径 ⇒ 对应门控红；`cp`+md5 还原回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改路径相关文件 + `hdl/**` + 本任务书；不改补丁内容、不改 `spec/`/`.tao/contracts/`、不改 chipyard 行为。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-hdl-001/`。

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
