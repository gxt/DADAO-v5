# m24-infra-009: 统一 .manifests.toml schema v2 + 组件/参考/门控加载器

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`（已完成）
**可并行分片**：否（共享 schema）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：通过 16/16（运行期证据目录内的 `run.sh`；首轮 15/16 仅变更集因本任务书尚未改动而缺一条，补齐后终轮全绿）；guard `--self-test` 33/33；`make check` rc=0。
**修改文件**：`tools/infra/check_manifests_guard.py`、`tools/infra/manifest_data.py`（新增）、`docs/Process-06-spec目录保护规范.md`、`docs/Process-07-门控分层规范.md`、本任务书。
**验收结果**：
- guard v2：元数据-only、`[[subtree]]` 双向/越界/二层回潮、`[gate]` 根清单注册表与旧文件回退、`[[component]]` 重名各有独立可达 FAIL 用例；仓库现行 10 份清单 PASS。
- `load_components()` = 14 组件，`name/repository/commit/patch_dir/patch_series/enabled` 与 `manifests/components.lock.toml` 逐项一致；`load_references()` = 5（3 参考 + 2 快照）；`load_install_dirs()` = 7 键；`load_gates()` roots 10 + allow 6 与旧文件逐项一致。
- 注入：组件跨清单重名 ⇒ `ManifestError`；0 组件 ⇒ fail-closed；subtree `../evil` ⇒ guard FAIL；子树内 `.manifests.toml` ⇒ FAIL；独立 phase 重建后回绿。主工作树执行证据脚本 rc=2。
- 变更集（未提交 ∪ `$BASE..HEAD`）== 上述 5 路径；未改数据文件，业务工具未动。
**新发现/坑**：`make check` 首轮 rc=2 为临时目录根下他任务陈旧目录（任务书已 `已验证`、无 worktree），清理后重跑 rc=0（第 1/3 次重试）；guard 自测 PASS 行只打印用例名、不打印错误串，证据脚本的覆盖断言须匹配用例名而非错误文本；loader 的组件段最初漏了旧文件回退，由「与旧锁比对」用例暴露后补上。
**遗留问题**：无（数据迁移与消费者切换归后续任务）。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：`check_manifests_guard.py` 全文件（v2 段校验/子树遍历/注册表回退/自测）、`manifest_data.py` 全文件（发现/合并/回退/fail-closed）、两份 Process 文档改动、证据脚本、本任务书。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `load_components` 未回退旧 `components.lock.toml`，仓库现状直接 0 份报错 | ✅已修 | 补 legacy 回退并复用同一套唯一性/形状校验 | 14 组件逐项比对 PASS |
| guard 自测 v2 用例失败：TOML 内联表写成双花括号（按 `.format` 误写） | ✅已修 | 改为字面单花括号 | self-test 33/33 |
| `[gate]` 缺 `dir_guard_roots` 时被无条件判错，无法只声明 `repo_root_allow` | ✅已修 | 该键存在才校验；注册表按 key 回退旧文件 | 自测「回退旧注册表」PASS |
| 覆盖断言用错误串匹配，而 PASS 行不含错误文本 | ✅已修 | 改为匹配用例名 | 证据脚本 4/4 PASS |
| `make check` 首轮红于他任务陈旧临时目录（与本任务无关） | ✅已修（清理后重试 1/3） | 删除该已 `已验证` 任务的陈旧目录 | 重跑 `make check` rc=0 |
| 变更集断言缺本任务书：完成区尚未写入 | ✅已修 | 写入完成区后终轮复跑 | 终轮 16/16 |

判决：全部 finding 已处置；证据脚本与 L1 均绿，状态置 `待验收`。

#### architect 提交留痕（WIP）

档位：`WIP:`（reviewer 未验收，状态 `待验收`）
提交：`d09caaf096f0966c2b3337d8f91d3c62442e0dfd`
文件集对账：staging 5 路径 == 完成区「修改文件」5 项（`check_manifests_guard.py`、`manifest_data.py` 新增、`Process-06`、`Process-07`、本任务书）；无越界、无 `manifests/` 数据文件改动、无业务工具；`check_manifests_guard.py` rc=0（10 清单 PASS）、`--self-test` 33/33。

#### 第 1 轮 reviewer 验收

**重跑记录（本人执行，命令均在仓库根）**
- 文件集：`git show --stat d09caaf09` → 5 项；变更集（未提交 ∪ `BASE..HEAD`，`BASE=1981c6a20`）= 同 5 路径；无 `manifests/**` 数据、无业务工具、无 `Makefile`。
- `python3 tools/infra/check_manifests_guard.py` → **rc=0**（清单 10 / 受检目录 10 / 文件 86 / sha256 36）。
- `… --self-test` → **rc=0，33/33**（v1 21 + v2 12）：元数据-only、`[[subtree]]` 双向/越界/绝对路径/二层回潮、`[gate]` 回退旧注册表、`[[component]]` 重名、schema=2 强制、空子树 vacuous 逐条 PASS。
- `make check-dirs` / `make check-root-entries` / `make check-manifests-guard` → 各 **rc=0**。
- 仓库根执行**运行期证据目录内的 `run.sh`** → **PASS 16 / FAIL 0，exit=0**（含 `make check rc=0`、加载器等价 `components=14 references=5 install_dirs=7 gate_roots=10 repo_root_allow=6`、主工作树拒跑 rc=2、变更集 5 路径）。
- 独立复算（不复用其比对脚本）：`load_components` 14 个 name 与 `manifests/components.lock.toml` 集合相等、`repository/commit/patch_dir/patch_series/enabled` 逐项 0 差异；`load_references` = 3 参考 + 2 快照 = 5；`load_install_dirs` 7 键全等；`load_gates` roots 10 / allow 6 全等。
- 文档核对：`docs/Process-06/07` 的 schema v2 段与实现一致（`[[subtree]]` 字段集与禁 `..`/绝对路径、元数据-only 合法、注册表「根清单优先 + 回退旧文件」、二层回潮 FAIL、`files`/`subdirs` 皆空且无 v2 段才 vacuous、游离清单豁免根清单）。

**独立注入（改被测产物 → 重跑同一脚本 → 还原，md5 对账）**
1. 删 `manifest_data.py` 的「component 0 份」fail-closed → 同一脚本 **PASS 15 / FAIL 1，exit=1**，红在 `组件 0 份未 FAIL rc=0`；`cp` 还原后 md5 `58031f62…` 与注入前相等。
2. 删 `check_manifests_guard.py` 的 `_check_subtree_path` 绝对/`..` 拒绝 → **PASS 13 / FAIL 3，exit=1**，红在 `subtree 越界未 FAIL`（self-test、`make check` 同红）；还原后 md5 `d61a864a…` 相等。
- 两轮还原后 `git status --porcelain -uall` 为空；注入前后快照均 0 行。

**环境/并发干扰（非交付物缺陷；重试 2/3，根因留痕不掩盖）**
- 22:12:59 / 22:13:12 他会话新建 `m22-chipyard-007`、`m22-chipyard-014` 两个 worktree，且 master 已提交 `74960466a`、`175c8c817` 把这两行移入「进行中」；本分支基线 `1981c6a20` 尚无该台账更新 ⇒ `check-milestones-fresh` **R1 两条 VIOLATION（仅点名这两个他任务）**，`make check` rc=2；失败集**仅此一个 gate**，其余全绿。
- 时序佐证：干扰发生前我跑出两次 `make check rc=0`（证据脚本第 1、2 轮）；干扰后 3 次 rc=2 且红因逐字相同。**合并前置须先 rebase 到最新 master，rebase 后复跑 `make check` 须 rc=0（否则回炉）。**

**约束核验**：只改 5 路径 ✅；未碰 `manifests/**`、业务工具、`Makefile`、`spec/`、契约 ✅；未 commit/push（HEAD 仍 `e00132e4d`）✅；完成区 13 行、无运行期路径 ✅；本变更集 `check_task_number_refs --root .` 0 命中（rc=0），新增注释无任务号/日期/人名 ✅。

**发现（非阻断）**：① 证据脚本的临时工作目录退出时不清理，收尾前须删；② `--self-test` 无「组件 0 份」用例（该反例在证据脚本第 5 节，验收标准 1 未要求）。

**判决：Accepted**（验收命令块在我自己的重跑下全部通过；唯一红项 `make check` 经证据判定为上述并发干扰，须按上条在 rebase 后复跑）。
