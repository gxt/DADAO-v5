# m24-infra-009: 统一 .manifests.toml schema v2 + 组件/参考/门控加载器

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`（已完成）
**可并行分片**：否（共享 schema）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-12 定案：不再保留 `manifests/` 目录；**根目录 + 每个一级目录各一个 `.manifests.toml`**，用 `[[component]]`、`[[reference]]`、`[gate]`、`[install_dirs]` 等段表达不同需求；二层现有文件清单也合并到一级（用 `[[subtree]]` 段）。本任务只做 **schema 与加载器**，不动数据（数据迁移由 `m24-infra-010`）。

## 目标 / 范围

1. `tools/infra/check_manifests_guard.py` 扩展为 schema v2（兼容现有 v1 清单）：
   - 顶层允许键新增：`component`（数组表）、`reference`（数组表）、`gate`（表）、`install_dirs`（表）、`subtree`（数组表）；
   - **元数据-only 清单**（无 `files`/`subdirs`，但有上述任一段）合法，不触发 A7；
   - `[[subtree]]`：每项含 `path`（相对清单目录、禁止 `..`/绝对路径）、`owner`、`files`、`subdirs`、`recursive`、`ignore`；按现有 A2/A4/A5/A6/A8/A9 逐子树校验；子树内不得再放 `.manifests.toml`（发现即 FAIL，防二层回潮）；
   - `[gate]`：`dir_guard_roots = [...]`、`repo_root_allow = [...]`（每项含 `name`/`reason`）；注册表优先读根 `.manifests.toml`，**兼容回退**旧 `manifests/dir-guard-roots.toml`（010 删除回退）；
   - `[[component]]`/`[[reference]]`/`[install_dirs]` 只做**形状校验**（键类型/必填/唯一 name），不解析业务语义。
2. 新增 `tools/infra/manifest_data.py`：
   - `find_manifests(root)`：扫根与一级 `*/.manifests.toml`（只一层）；
   - `load_components(root)`：合并所有 `[[component]]`，校验 `name` 唯一、0 份 fail-closed、`enabled` 布尔、`repository`/`commit` 形状；返回 dict；
   - `load_references(root)`、`load_gates(root)`、`load_install_dirs(root)`（install_dirs 从 `userland/.manifests.toml` 的 `[install_dirs]` 读，兼容旧 `manifests/install-dirs.lock.toml`）；
   - 所有 loader 在数据迁移前对旧文件**回退**（010 删除回退）。
3. 暂不改业务工具（fetch/apply/... 仍读旧文件），也不动数据文件；只保证新 loader 与旧数据等价。
4. 文档：`docs/Process-06/07` 更新 schema v2 段（含 `[[subtree]]`/元数据段说明）。

## 验收标准

1. `make check` rc=0（旧数据未动，guard 仍绿）；`check_manifests_guard.py --self-test` 覆盖新增：元数据-only、`[[subtree]]` 双向、子树内清单 FAIL、`gate` 注册表、`component` 重名 FAIL。
2. `manifest_data.load_components()` 返回 **14 个组件**，`name/repository/commit/patch_dir` 与 `manifests/components.lock.toml` 逐项一致（脚本比对）。
3. `load_references` = `references.lock.toml` + `reference-snapshots.toml` 的并集；`load_install_dirs` = `install-dirs.lock.toml` 的 7 个键值；`load_gates` = `repo-root-allow.toml` + `dir-guard-roots.toml` 内容。
4. 可达 FAIL：构造组件重名/两份 manifest 同时声明同一 name/`[[subtree]]` 越界路径 ⇒ loader/guard 各红一次；还原回绿。
5. 文件集：仅 `tools/infra/{check_manifests_guard.py,manifest_data.py}`、`docs/Process-06/07`、本任务书；无数据文件改动。
6. 证据脚本正例/反例、`BASE..HEAD`、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改上述文件；不碰 `manifests/**`、业务工具、Makefile、spec/契约。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
