# m23-sdd-001: 建立 `sdd/` 并迁移 spec、契约、规范工具与 Process 文档

**模块**：sdd
**项目里程碑**：M23
**依赖**：`m23-hdl-001`（目录归位先例）、`m23-sim-001`/`m23-toolchain-001`
**可并行分片**：否（规范路径被全仓引用）
**预估**：16–24 h
**档位**：大改/契约（复核 ≤60 min）
**状态**：待开始

## 背景

用户 2026-12-13 裁定：仓库根建立 **`sdd/`**（规范驱动开发层），按语义子目录（**不用 `-` 连接**）迁移：

| 现路径 | 新路径 |
| --- | --- |
| `spec/`（规范正文，自带 sha256 `.manifests.toml`） | `sdd/spec/` |
| `contracts/`（机器可读契约：`opcodes.yaml`、`machine.yaml`、`cfx-aliases.txt` 等） | `sdd/data/` |
| `.tao/contracts/`（`contract-*.md` 文本契约） | `sdd/contracts/` |
| `tools/spec/`（`check_asm_prose`、`gen_legality_list`、`check_scope` 等） | `sdd/tools/` |
| `docs/Process-01..09`（流程规范） | `sdd/process/` |

新增 `sdd/README.md`。**不改任何规范语义、契约字段、版本号**；`git mv` 纯迁移 + 路径/导入更新。

## 目标

1. 上述五个目录 `git mv` 到 `sdd/`；`docs/` 下其余文档不动。
2. **清单**：
   - 根 `.manifests.toml` 的 `[gate].dir_guard_roots` 中 `"spec"` → `"sdd/spec"`（按需新增 `sdd` 或其子树登记）；`sdd/spec/.manifests.toml` 随目录迁移（sha256 值不变，因内容不变）；
   - `.tao/.manifests.toml` 从 `subdirs` 删除 `contracts`。
3. **引用更新**（三种形态都要处理）：字面 `spec/`、`contracts/`、`.tao/contracts`、`tools/spec`、`docs/Process`；`from tools.spec import ...` 点模块形；`Path(...) / "spec" / ...` 分段拼接形。范围：`Makefile`、`tools/**`、`tests/**`、`kernel/**`、`sim/**`、`hdl/**`、`toolchain/**`、`userland/**`、`firmware/**`、`.opencode/**`、`AGENTS.md`、`docs/**`、`.tao/knowledge/**`。
4. **生成物**：`tools` 内生成器的默认输出/输入路径（如 `gen_legality_list.py` 的 `contracts/opcodes.yaml`/`legality_rules.yaml`、`gen_asm_list.py`、`gen_cfx_alias_table.py`）改到 `sdd/data`；生成物头行若含旧路径，按既有“生成器输出逐字节一致”规则处理（改生成器与生成物同批，或按既有豁免记录）。
5. **AGENTS.md / `.opencode/commands` / `docs/Process-06`（spec 保护规范）**：只把路径改成 `sdd/...`，不改规则语义。
6. 历史材料（`.tao/archive/**`、`.tao/tasks/**`、ADR 历史、`changelog.md`）不改写；作为豁免逐条列出。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 全量（不带 pathspec）显示五个目录为 rename；spec 文件 sha256 与 BASE 一致（`.manifests.toml` 校验通过）。
2. `check-manifests-guard` rc=0（含 `sdd/spec` 清单、无游离清单）；`check-root-entries` rc=0；`check-dirs` rc=0。
3. 规范/契约门控全 0：`check-asm-prose`、`check-asm-list-consistency`、`check-asm-list-drift`、`check-scope`、`check-spec-codeblocks`、`check-legality-drift`、`check-contract-spec-facts`、`check-fx-aliases`、`check-d7-consistency`、`check-fp-contract`、`check-fp-ieee-audit`、`check-index-blobs`、`check-comment-refs`、`check-knowledge-refs`、`check-task-number-refs`、`manifest-check`。
4. `make check`（L1）rc=0；若有他会话基线红（如 chipyard 在途），按 `diff` 逐行判 KNOWN-RED 并证明与本任务无关。
5. 活文件旧路径 0 命中：`spec/`、`contracts/`、`.tao/contracts`、`tools/spec`、`docs/Process`（排除 `.tao/archive/**`、`.tao/tasks/**`、ADR、changelog、`*.patch`、生成物 provenance——逐条列豁免、无通配）。
6. 注入：把某门控的 `contracts/opcodes.yaml` 指回旧路径 ⇒ 红；把 `spec/` 引用改回旧路径 ⇒ `check-asm-prose`/`check-scope` 红；`cp`+md5 还原回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改路径相关文件 + `sdd/**` + 本任务书；不改规范/契约语义与版本号；不改 `manifests/components.lock.toml` 的组件版本。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sdd-001/`。
- 主工作树可能有他会话在途修改（如 `m24-chipyard-001` 改 `hdl/chipyard` 补丁）：不要动；本任务改动与其文件集不相交，合并前 rebase。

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
