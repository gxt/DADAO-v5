# m24-infra-022: 修复流程脚本清理补丁与节点同步问题

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（多文件流程脚本）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节）：

1. **#36**：清理脚本会删除仍在使用的私有树（`sdd/flow/clean_stale_tmp.py:32-39,75-110`，局部复现）；识别活跃任务（`git worktree list` + 台账/私有树标记等），git 失败时拒绝删除，不得误删运行中任务私有树。
2. **#37**：补丁生成遇到改名会漏掉删除（`sdd/flow/make_patch.py:155`、`sdd/flow/check_patch_tree.py:387`，局部复现）；导出/校验加 `--no-renames`（或等价明确处理删除+新增），保证改名被完整表达。
3. **#40**：安装根参数写成祖先目录时整树删除（`sdd/flow/private_install.py:367,427-428`，局部复现）；拒绝共享根的祖先目录/危险路径，只允许任务私有根。
4. **#41**：一台节点 scp 失败后放弃其余节点（`sdd/flow/sync_node_repo.sh:129`，局部复现）；逐节点记录失败并继续其余节点，最终汇总非零，不静默中止漏同步。
5. **#62**：prune 删掉 `refs/dadao/patched/*` 后不重建（`sdd/flow/fetch.py:171`、`sdd/flow/sync_cache.py:257-263`，推理）；清理后重建 refs 或避免删除在用 refs，保证后续查询/校验可用。

## 目标 / 范围

1. 逐项先写/跑隔离 stub 或单元复现确认（不连真实节点、不删真实树；本地临时 fixture）；确认后修改上述脚本/必要测试。
2. 验证：活跃私有树不被删除且陈旧树处理符合预期；改名补丁生成/校验能正确包含删除+新增并被 `check_patch_tree` 接受；祖先安装根被拒绝；节点同步某台失败仍继续其余并汇总失败；prune 后 refs 重建可用。不破坏既有脚本 CLI/退出码/门控语义。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥5 路）撤修复后测试红，还原回绿。
4. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、相关脚本自测/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」。

## 约束

- 允许改：`sdd/flow/clean_stale_tmp.py`、`sdd/flow/make_patch.py`、`sdd/flow/check_patch_tree.py`、`sdd/flow/private_install.py`、`sdd/flow/sync_node_repo.sh`、`sdd/flow/fetch.py`、`sdd/flow/sync_cache.py` 及必要测试/本任务书；不改 spec/contracts/其它组件；不 commit/push；临时目录按 `AGENTS.md` §8。
- 清理只限自己的 PID/进程组与隔离测试目录；不连真实节点、不干扰当前 longrace/并行任务。

## 完成区

**测试结果**：7 个脚本 `--self-test` 全 PASS（clean_stale_tmp 9 项、make_patch 5 项、check_patch_tree 13 结构 + 2 rename 项、private_install 10 项、sync_node_repo 17 项、fetch 3 项、sync_cache 4 项）；`bash -n`/`py_compile` rc=0；`check-knowledge-refs`/`check-dirs --strict-worktrees`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check` rc=0；`make -k check` rc=2 仅既有/并发基线红（check-isa-coverage 2 项矩阵行号漂移、check-cfx-aliases 1 项 spec 行号 465/464、check-temp-dirs 5 项他任务陈旧目录），均非本任务文件。
**修改文件**：sdd/flow/clean_stale_tmp.py、sdd/flow/make_patch.py、sdd/flow/check_patch_tree.py、sdd/flow/private_install.py、sdd/flow/sync_node_repo.sh、sdd/flow/fetch.py、sdd/flow/sync_cache.py、本任务书。
**验收结果**：运行期证据目录内的 `run.sh` 默认段与注入段均 rc=0（默认段含 7 脚本自测+断言、语法检查、5 静态门控、主工作树拒绝 rc=2、变更集=未提交∪`$BASE..HEAD` 仅声明文件、无临时残留；注入段独立 phase 目录，7 路撤修复各自红→`cp`+md5 还原→回绿，注入后文件进 `git diff --name-only`，变更集摘要不变）。
**新发现/坑**：① `git diff --name-only` 开改名检测会漏旧路径（只报新路径），补丁模型须在枚举与逐路径 diff 用 `--no-renames` 表达为删除+新增；② 原 `active_branches()` 忽略 `git worktree list` 退出码，失败时活动集为空会误删；改 fail-closed rc=2 并补任务书/台账/路径保护；③ `sync_cache` 导出原只看对象在不在，ref 被 prune 后 `already in` 假绿；须同时查 ref 并用 `update-ref`/push 重建；④ `make_patch` 的 `--self-test` 在旧路径补丁缺失时应报 FAIL 而非抛异常。
**遗留问题**：无（节点同步按任务约束仅用隔离 stub 验证，未连真实节点/未改共享树）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逻辑与边界：`clean_stale_tmp` 在活动查询失败时拒绝删除（rc=2），并合并 worktree 分支/路径、任务书在用状态、里程碑台账「进行中」与进程引用；`make_patch`/`check_patch_tree` 在路径枚举与逐路径 diff 加 `--no-renames`，改名导出为删除+新增且断言⑨双侧校验；`private_install` 在任何 staging/删除前拒绝文件系统根、家目录、仓库及其祖先、共享根祖先/内部与非任务私有根（保留共享根 token 语义）；`sync_node_repo` 对 scp/ssh 逐节点记录失败并继续，末行汇总失败节点后非零；`fetch` 在 `--prune` 前后快照并恢复 `refs/dadao/*`，`sync_cache` 导出要求 ref+对象都在并重建。
- 注释与出处：新增注释仅契约/不变量/踩坑事实（如改名必须删除+新增、prune 删本地 ref 事实），无任务号/日期/辩解型注释；任务书完成区无具体运行期或宿主路径。
- 防造假：各 `--self-test` 均含可达 FAIL 断言（含原始 bug 复现断言：raw prune 丢 ref）；证据脚本注入 7 路实测红→`cp`+md5 →回绿，还原后逐文件 md5 与变更集摘要一致；未用 git checkout/restore/stash。
- finding 处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| clean_stale_tmp 残留未用 `_TASK_ID` 常量 | ✅已修 | 删除未用常量 | `--self-test` rc=0；`py_compile` rc=0 |
| private_install 允许 `--install-root` 等于任务私有根，会整树删 source/build | ✅已修 | 收紧为严格位于任务私有根内并加自测用例 | `--self-test` rc=0（10/10 项 PASS） |
| private_install 自测 `call()` 未用 `env` 参数 | ✅已修 | 移除未用参数 | `--self-test` rc=0 |
| sync_node_repo 自测 `ST_NAME` 赋值未用 | ✅已修 | 移除赋值 | `--self-test` rc=0（17/17 项 PASS） |
| 证据脚本 `+` 正则导致 check_patch_tree 注入红判定误报 | ✅已修 | marker 匹配改 `grep -F` + 行内 PASS/FAIL 检查 | `run.sh --inject` rc=0（PASS=51 FAIL=0） |
| make_patch 旧路径补丁缺失时自测抛异常而非 FAIL | ✅已修 | 缺失补丁按空文本判定并记 FAIL | 注入自测 rc=1 且 marker FAIL；还原 rc=0 |

- 判决：所有 finding 已修，无未修项，可进入独立验收。

### 第 1 轮 architect 提交（WIP）

- 档位：`WIP:`（状态 `待验收`，reviewer 尚未验收）。
- 文件集对账：变更集（未提交 ∪ `$BASE..HEAD`）= 8 文件（7 脚本 + 本任务书），与完成区「修改文件」及任务约束（允许改 7 脚本 + 本任务书）逐项一致；无未跟踪文件；`$BASE..HEAD` = 8 文件（7 脚本 + 本任务书，两 WIP 提交），未提交仅本任务书审阅记录；无 spec/contracts/组件实现越界；未连真实节点、未改共享树（节点同步仅隔离 stub 验证）。`sdd/flow` 不在根清单 `dir_guard_roots`（`sdd/spec/idl/.tao/hdl/tdd/toolchain/sim/kernel/userland`）内，非受管目录；`check_manifests_guard.py` rc=0（PASS，双向集合一致、sha256 全符）。
- 首个提交号（7 脚本）：`f4eb089b6393c1509b5b9380c5cebb1da7e9ae3a`。

### 第 1 轮 reviewer 验收

- 重跑证据脚本：仓库根执行运行期证据目录内的 `run.sh`（默认+注入）→ rc=0，`summary: PASS=99 FAIL=0`；默认段 `change-set ... (8 file(s))`、`main-worktree-refusal: expected rc=2 actual rc=2`、`bash -n`/`py_compile` rc=0、5 静态门控 rc=0；注入段独立 phase，7 路各红→`cp`+md5 还原→回绿，`final restore md5 matches` 7/7。另在主工作树独立执行 `run.sh --refuse-probe` → rc=2（`refusing to run in the main worktree`）。
- 独立重跑（相对路径）：`python3 sdd/flow/clean_stale_tmp.py --self-test` 等 7 脚本 → rc=0，末行均 PASS；`bash -n sdd/flow/sync_node_repo.sh` → rc=0；`python3 -m py_compile` 6 脚本 → rc=0；`check_knowledge_refs.py`/`check_dirs.py --strict-worktrees`/`check_manifests_guard.py`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check` → 均 rc=0。
- `make -k check` → rc=2；红项仅 `check-isa-coverage` 2 项、`check-cfx-aliases` 1 项（DADAO-12:465 vs 464）、`check-temp-dirs` 5 项（他任务目录）。在 BASE `6dea05e21` 的临时 worktree（已删除）复跑三项，失败行逐行相同（仅路径前缀/mtime 不同）；三处输入文件相对 BASE 未改，非本任务文件。
- 独立反例（不沿用工程师 7 路）：删除 `clean_stale_tmp.py` 的活动 worktree 路径保护段 → `--self-test` rc=1，`FAIL baseline: stale non-active dirs are candidates`，末行 `FAIL`；`cp`+md5 还原（bb3efc1e2448c48c05e03f0ba1bfb6b9，md5 相等）→ rc=0 PASS；还原后 `git status --porcelain -uall` 空。
- 技术核对：#36 `git worktree list` 失败 rc=2 且零删除；worktree/任务书/台账/进程引用均保护（进程 cwd 实测 `no candidate`）。#37 改名以删除+新增表达，`check_patch_tree` 接受、rename-only 集报缺旧路径。#40 文件系统根/家目录/仓库祖先/共享根祖先或内部/越界路径均 rc=2；共享根需 `DADAO_SHARED_INSTALL_OWNER` token。#41 单节点 scp/ssh 失败继续其余节点，末行汇总非零。#62 prune 后 ref+对象重建，raw prune 丢 ref 复现。
- 约束核验：变更集 = 未提交∪`$BASE..HEAD` 8 文件（7 脚本+本任务书），无 spec/contracts/组件实现越界；`sdd/flow` 不在 `dir_guard_roots`；提交号 `f4eb089b6393c1509b5b9380c5cebb1da7e9ae3a`、`952645df64c2b701511e1cbce9a5786b831f25dc` 存在；注释无任务号/日期/辩解句；任务书无运行期/宿主路径（写后复跑 `check_knowledge_refs` rc=0）。
- finding（文档级，非阻断）：architect 记录中「未提交变更集=8 文件」「`$BASE..HEAD` 为空」与最终提交状态不符（最终未提交 0、BASE..HEAD 8；并集仍=8 且已独立验证）；不影响产物/门控，留 architect 收尾订正。
- 判决：Accepted（无阻断项；节点同步按约束仅 stub 验证，未连真实节点）。

### 第 1 轮 交叉复核（architect，/complete 步骤 2.5）

- 独立重跑：7 脚本 `--self-test` 均 rc=0（clean_stale_tmp/make_patch/check_patch_tree/private_install/fetch/sync_cache/sync_node_repo 末行均 PASS）；`check_knowledge_refs`、`check_task_number_refs --check`、`check_manifests_guard` 均 rc=0。
- 变更集核对：`$BASE..HEAD`（BASE=`6dea05e21`）= 8 文件（7 脚本 + 本任务书），无 spec/contracts/manifest/组件实现越界；版本未升；完成区 ≤30 行；新增代码注释无辩解句/日期/任务号。
- 技术核对：#36 fail-closed（`git worktree list` 失败 rc=2 零删除）+ worktree/任务书/台账/进程引用保护；#37 `--no-renames` 表达删除+新增且 rename-only 集报缺旧路径；#40 文件系统根/家目录/仓库祖先/共享根祖先或内部均 rc=2、共享根需 token；#41 逐节点 scp/ssh 失败继续其余并汇总非零；#62 prune 快照恢复 `refs/dadao/*` 且 raw prune 丢 ref 复现。
- 提交号核验：`f4eb089b6393c1509b5b9380c5cebb1da7e9ae3a`、`952645df64c2b701511e1cbce9a5786b831f25dc` 均 `git rev-parse` 存在。
- doc finding 处置：修正第 1 轮 architect 记录「未提交变更集=8 文件」「`$BASE..HEAD` 为空」→ 变更集（未提交 ∪ `$BASE..HEAD`）= 8 文件、`$BASE..HEAD` = 8 文件、未提交仅本任务书审阅记录（并集不变，产物/门控不受影响）。
- 判决：确认 Accepted（无阻断项）。
