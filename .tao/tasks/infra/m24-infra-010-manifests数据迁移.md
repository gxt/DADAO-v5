# m24-infra-010: manifests 数据迁移（根/一级 .manifests.toml，删 manifests 与二层清单）

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-009`（schema v2 + loader）
**可并行分片**：否（共享工具与数据）
**预估**：6–10 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-12 定案：`manifests/` 目录删除；数据落 **根 + 一级目录各一个 `.manifests.toml`**，二层现有清单也合并到一级。009 已提供 schema v2 与 `manifest_data` loader；本任务做数据迁移与所有消费者切换。

## 目标 / 范围

1. 新建一级 `.manifests.toml`：
   - 根：`[[reference]]`（references + snapshots 合并）、`[gate]`（`repo_root_allow` + `dir_guard_roots`）；
   - `toolchain/.manifests.toml`：`[[component]]` llvm-project、musl、picolibc、libc-test；
   - `sim/.manifests.toml`：qemu、gem5；
   - `kernel/.manifests.toml`：linux、ltp；
   - `components/.manifests.toml`：chipyard + `[submodules]`（并入 `chipyard-submodules.lock.toml` 内容；保留现有文件清单）；
   - `userland/.manifests.toml`：busybox、buildroot + `[install_dirs]`（承接 `install-dirs.lock.toml`）；
   - `tests/.manifests.toml`：embench-iot、llvm-test-suite、ansibench。
2. 二层清单合并到一级：
   - `idl/{data,docs,lib,tools}/.manifests.toml` → `idl/.manifests.toml` 的 `[[subtree]]`；
   - `tests/ee-tiny/.manifests.toml` → `tests/.manifests.toml` 的 `[[subtree]]`；
   - `.tao/knowledge/.manifests.toml` → `.tao/.manifests.toml` 的 `[[subtree]]`；
   - 删除这些二层文件；`spec/.manifests.toml` 保持在 `spec/`（一级）。
3. 删除 `manifests/` 全部 7 个文件（`issues-counts.lock.toml` 已删）。
4. 消费者全部改走 `manifest_data`（或新 CLI）：
   - `Makefile` `component-enabled`；`tools/infra/` 的 `fetch.py`、`apply_series.py`、`replay_source.sh`、`private_source.sh`、`make_patch.py`、`status.py`、`check_patch_tree.py`、`check_index_blobs.py`、`submodule_patches.py`、`remote.py`、`sync_cache.py`、`sync_node_repo.sh`、`fetch_refs.py`、`check_dirs.py`、`paths.py`、`check_root_entries.py`、`check_manifests_guard.py`、`manifest_check.py`；`tools/testcases/arch/min_rom_probe_042t.py` 的 repo-root 判定。
   - `check_task_number_refs.py` 扫描根去掉 `manifests/`。
   - `docs/repository-layout`、`docs/Process-0{1,6,7,8,9}`、`AGENTS.md`/`MEMORY` 中路径引用同步；`.tao/knowledge/MEMORY.md` 的「参考仓库 + 锁文件」指针改根 `.manifests.toml`。
5. 不改组件内容/版本号/补丁集；数据只搬家。

## 验收标准

1. `manifests/` 不存在；`find . -name .manifests.toml` 只有一级/根（+ `spec/`），二层 0。
2. `make check` rc=0；`check-dirs`/`check-root-entries`/`check-manifests-guard`/`check-patch-tree`/`check-index-blobs` 全绿。
3. `manifest_data.load_components()` 14 个组件与迁移前逐项一致（脚本比对旧/新）；`fetch`/`apply-series`/`replay_source.sh <c>` 至少抽 1 个组件（建议 qemu）验证等价；`make status` 正常。
4. 全仓 grep `manifests/`、`components.lock.toml`、`chipyard-submodules.lock.toml`、`install-dirs.lock.toml`、`references.lock.toml`、`repo-root-allow.toml`、`dir-guard-roots.toml`：除 `.tao/archive/**` 与 changelog 历史外为 0。
5. 注入：临时重加一份二层 `.manifests.toml` ⇒ guard FAIL；组件重名 ⇒ loader FAIL；还原回绿。
6. 证据脚本正例/反例、`BASE..HEAD`、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改根/一级 `.manifests.toml`、`manifests/`（删除）、上述消费者、docs/AGENTS/MEMORY、本任务书；不改组件补丁/测试向量/spec 正文。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
