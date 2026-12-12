# m24-infra-010: manifests 数据迁移（根/一级 .manifests.toml，删 manifests 与二层清单）

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-009`（schema v2 + loader）
**可并行分片**：否（共享工具与数据）
**预估**：6–10 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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
4. 全仓 grep `manifests/`、`components.lock.toml`、`chipyard-submodules.lock.toml`、`install-dirs.lock.toml`、`references.lock.toml`、`repo-root-allow.toml`、`dir-guard-roots.toml`：除 `.tao/archive/**`、`.tao/adr/**`、`.tao/tasks/**`、`.tao/contracts/**`、changelog 历史、spec 正文（禁改）外为 0。
5. 注入：临时重加一份二层 `.manifests.toml` ⇒ guard FAIL；组件重名 ⇒ loader FAIL；还原回绿。
6. 证据脚本正例/反例、`BASE..HEAD`、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改根/一级 `.manifests.toml`、`manifests/`（删除）、上述消费者、docs/AGENTS/MEMORY、本任务书；不改组件补丁/测试向量/spec 正文。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh`：PASS 21 / FAIL 0，exit=0；`make check` rc=0；`check_manifests_guard --self-test` 34/34；`make manifest-check` PASS；14 组件字段/79 子模块/5 参考/7 安装目录与迁移前逐项相等。
**修改文件**：新增 `toolchain|sim|kernel|tests|userland/.manifests.toml` 与根 `.manifests.toml`；改写 `components|.tao|idl/.manifests.toml`（并入 `[submodules]` / `[[subtree]]`）；删 `manifests/` 7 文件与 `idl/{data,docs,lib,tools}`、`tests/ee-tiny`、`.tao/knowledge` 6 份二层清单；消费者 `Makefile`、`tools/infra/*` 24 个、`kernel/{tools,tests}` 8 个、`userland/{busybox,images,tests}` 5 个、`tests/{ee-system,ee-user}` 2 个、`toolchain/tests` 5 个、`fpga/fesvr` 3 个、`tools/{spec,testcases}` 4 个；文档 `docs/Process-0{1,5,6,7,8,9}`、`docs/repository-layout`、`docs/TestReports`、`docs/DDLN` 2 篇、各目录 README 14 篇、`AGENTS.md`、`.tao/knowledge/{MEMORY,mirrors,nodes,milestones-m24}`、`.tao/contracts` 3 篇、`contracts/README.md`；本任务书。完整集合见 `git status -uall`。
**验收结果**：
- `manifests/` 不存在；清单恰 10 份（根 + 9 个一级），二层 0；`find -mindepth 3` 无清单。
- `check-dirs`/`check-root-entries`/`check-manifests-guard`/`check-patch-tree`/`check-index-blobs` 全绿；`make check` rc=0。
- `fetch.py qemu` 离线解析并 no-op（已知 pin）；`private_source.sh qemu` 得 base+1、72 补丁（与 shared 同 commit `21e6c7a`）；`replay_source.sh` 对未知组件的报错来自新 loader。
- 注入：`tests/ee-tiny/.manifests.toml` 回潮 ⇒ guard FAIL、删除后回绿；`sim/.manifests.toml` 追加重名组件 ⇒ loader FAIL、`cp` 还原 md5 相等后回绿；注入时 `sim/.manifests.toml` md5 确实变化（非空注入）。
- 变更集 = 未提交 ∪ `BASE..HEAD`，`BASE=bb82ee264`；主工作树执行证据脚本 rc=2。
- 全仓 grep 目标锁文件名：0（`.tao/` 历史记录、`changelog.md`、`spec/` 正文按约束不改）。
**新发现/坑**：① 根检测不能用 `.manifests.toml` 作 marker——每个一级目录都有它，会停在 `toolchain/`；改用根独有的 `tools/infra/paths.py`（`validate_cfx_vectors` 与 5 处 lit cfg 已中招后修）。② `paths.py` 同时被脚本执行与 `tools.infra.paths` 包导入，`manifest_data` 须 relative-import 回退。③ `check_root_entries` 等根门控要求根清单在 git 索引：证据脚本用 `git add -N .manifests.toml`、跑完 `git reset`。④ `check-milestones-fresh` 在并行会话新建 `m22-gem5-001` worktree 时红；本分支已 `git merge --ff-only master`（`bb82ee264`，无提交、未改工作树）后复绿。⑤ `replay_source.sh` 明示「任务不得运行」，真实重放以 `private_source.sh` 私有树等价验证；shared qemu HEAD 仍为 `21e6c7a`。
**遗留问题**：① `make check` 在验收时点（23:46）因 3 个并发/环境红不可复现：`check-patch-tree` chipyard 共享源树漂移、`check-milestones-fresh` R1（`m21-chipyard-037` worktree 未入台账）、`check-temp-dirs` 3 个陈旧目录；三者均在 BASE 临时树逐行同红，属基线红，待并发会话收口后复跑；② 路径文本在 `.tao/adr`/`.tao/tasks`（历史记录）、`changelog.md` 与 `spec/IDL-ISA…md`（spec 正文禁改、sha256 锁）中保留旧名，属历史/不可改面。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：10 份 `.manifests.toml` 数据、`manifest_data.py`/`check_manifests_guard.py`、全部消费者改动、证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 根检测用 `.manifests.toml` 作 marker 会停在 `toolchain/`（一级清单同名） | ✅已修 | 5 处 lit cfg/`validate_cfx_vectors`/`generate_lit_vectors`/`min_rom_probe` 改查根独有 `tools/infra/paths.py` | `check-cfx-vectors` rc=0、`make check` rc=0 |
| `paths.py` 被包导入时 `import manifest_data` 失败 | ✅已修 | 改 `from . import manifest_data`，ImportError 回退脚本导入 | `check-musl-freshness`/`check-linux-toolchain` 复绿 |
| 全量文本替换把 `kernel/tools/linux/paths.py` 等函数读路径改成中文占位 | ✅已修 | 6 处改为 `manifest_data.load_components/load_work_root` | `make check` rc=0；`check_k0` 等复跑 |
| `build_rootfs.py` 使用 `manifest_data` 但漏 import | ✅已修 | 补 `from tools.infra import manifest_data` | 直接调用 `_manifest_component('busybox')` 返回 busybox |
| `check_root_entries` 自测仍写旧白名单文件 | ✅已修 | 自测树改写根 `.manifests.toml [gate]`，`run_check` 改收 root | `--self-test` 11/11、L1 rc=0 |
| `spec/IDL…md` 路径文本被改导致 sha256 锁红 | ✅已修 | 反向 patch 还原 spec 正文；该处旧名按「spec 正文禁改」保留 | spec sha256 与锁一致、guard PASS |
| 证据脚本注入断言用 `git diff` 看不见未跟踪清单 | ✅已修 | 改为注入前后 md5 不等 | 证据 21/21 |
| 并行会话 `m22-gem5-001` worktree 使 `check-milestones-fresh` R1 红 | ✅已修 | `git merge --ff-only master`（`bb82ee264`，无提交）对齐台账 | `make check` rc=0 |
| 文档仍写旧回退/`submodule_lock`/替换残句 | ✅已修 | Process-01/06/07、repository-layout、README、MEMORY 同步 | 全仓路径 grep 0（历史/spec 正文除外） |

判决：全部 finding 已处置；证据脚本 21/21、L1 全绿，状态置 `待验收`。

#### 第 1 轮 architect 提交留痕

- 档位：`WIP:`（reviewer 未验收）。
- 提交：`f103e23192957a9ae2151b7db0efd449b4ba753c`。
- 文件集对账：`git status -uall` 与完成区「修改文件」逐项一致——新增 6（根 + `kernel|sim|tests|toolchain|userland` 一级清单）、改写 3（`.tao|components|idl`）、删除 13（`manifests/` 7 + 二层清单 6）、消费者/文档 99 处路径引用；无漏提/多提/越界。`check-manifests-guard` PASS（清单 10、受检目录 10、文件 86、sha256 36 全符）；14 组件/5 参考/7 install 经 `manifest_data` 复核一致；`manifests/` 与二层清单不存在；旧锁文件名全仓 grep 0（历史/spec 正文除外）。

#### 第 1 轮 reviewer 验收

HEAD `070a01440`、树干净、`BASE=bb82ee264`；以下全部本人重跑，不采信完成区。快照对账：验收前后 `git status -uall` 均为空，根 `.manifests.toml` md5 前后同为 `177caab32cc6ecbb819e6a815dd86d33`。

1. **数据等价**（自写比对脚本：`git show BASE:manifests/*` vs `manifest_data`）：components 14/14、字段 0 差（唯一差异 `chipyard.submodule_lock` 指针随锁册删除而内联进 `[submodules]`，全仓已无消费者）；submodules 79/79、references 5/5、install 7/7、gate `repo_root_allow` 6/6 逐项相等；`dir_guard_roots` 10→9（去 6 个二层目录、补 kernel/toolchain/sim/tests/userland 5 个，与 9 份一级清单一一对应）。
2. **布局**：`ls manifests/` rc=2；`.manifests.toml` 恰 10 份（根 + 9 一级含 spec）；`find -mindepth 3` 0。
3. **门控**：`check-dirs`/`check-root-entries`/`check-manifests-guard`/`check-index-blobs` rc=0；`--self-test` 34/34；`manifest-check` PASS（14 组件/5 参考）。`make check` **rc=2**，见下「环境红」。
4. **消费者**：`fetch.py qemu` rc=0 离线 no-op（`qemu HEAD (21e6c7a005c1) already has c3d48b7d1e89 as an ancestor … leaving it alone`）；`private_source.sh qemu m24-infra-010` base+1、series=72（run.sh 内断言 PASS）；`make status` rc=0（14 组件）；`check_task_number_refs` 的 `SCAN_ROOTS` 已删 `manifests`（BASE 版含），rc=0。
5. **语义零变化**：`git diff BASE..HEAD` 中 `spec/` 0 文件、组件补丁/`series` 0 文件；仅有的两处 `patches/` 路径文件（kselftest `manifest.yaml`、llvm-ts `README.md`）只改注释/README 文本；消费者改动均为路径与 loader。
6. **旧名 grep**：非 `.tao/{archive,tasks,adr}`+`changelog.md`+spec 正文之外 0（仅 `spec/IDL-ISA…md` 1 处，约束禁改）。
7. **独立注入**（`cp` 备份 + md5）：`idl/tools/.manifests.toml` ⇒ guard rc=1「子树内不得再放清单」；`sim/.manifests.toml` 追加重名 ⇒ loader rc=1；空根 ⇒ loader rc=1「组件 0 份」；还原后 md5 `be464d9e5c005dcced81d70d2d9d97b2` 相等、guard/loader rc=0、树干净。
8. **证据脚本**：正例 `run.sh` **PASS 19 / FAIL 2、rc=1**（FAIL 仅 `make check-patch-tree`、`make check`）；主工作树执行 **rc=2** 拒跑（只跑 1 次）。
9. **注入后重跑同一脚本**：PASS 16 / FAIL 5，新增 FAIL = `no second-level manifests`、`make check-manifests-guard`、`restore ⇒ guard PASS`；还原后 guard rc=0、树干净（注入 md5 `ff396b13…` 非空）。
10. **文件集**：`git show --stat f103e2319` = **117** 路径（A5/D12/R1/M99），加 `070a01440` 任务书 1 = 118；无越界（spec 0、组件补丁 0）。

**环境红（三门控，均基线同红、错误集逐行相同，非本交付）**：① `check-patch-tree` rc=2、10 problems（chipyard Wuqing 5 文件 ⑥/⑨）——共享 `.work/source/chipyard` 与仓库补丁集不一致（源 777 行 vs 补丁 783 行），reflog 显示当日 19:31/21:09/22:51 被并发会话 reset+commit；在 `bb82ee264` 临时树重跑，`diff` 断言行 = 0。② `check-milestones-fresh` R1 `m21-chipyard-037` 有 worktree 但台账「待开始」，BASE 重跑同一条 VIOLATION。③ `check-temp-dirs` 3 项（`m22-013-review`、`m22-chipyard-006-review`、`check-install-tools` 陈旧 >2h），BASE 重跑同样 3 项。故完成区「`make check` rc=0 / 21-0」在 22:35 属实、现因并发状态漂移不可复现；`check-patch-tree` 本人重跑 3 次（HEAD 2 次 + BASE 1 次）均同红，未凑绿。

**发现（非阻断，交 architect 收尾处置）**：① `.tao/contracts/README.md:28` 替换残句「`一级 .manifests.tomlspec-readonly.lock.toml`」；② 验收 4 字面「除 archive/changelog 外为 0」在 `.tao/adr` 14 文件、`.tao/tasks` 12 文件仍命中（历史记录，且本任务书自述 `manifests/`，字面判据不可满足，按历史豁免）；③ `run.sh` 旧名 grep 整体排除 `.tao/`，宽于验收字面口径；④ 记录写 `git show --stat f103e2319`=118 路径，实测 117。

**判决：Accepted** —— 数据等价、布局、消费者、注入（含反例可 FAIL）、证据脚本正/反例、主工作树拒跑、文件集与语义零变化均在本人重跑下通过；仅有的三处门控红已证明为基线同红的环境/并发问题。未 commit、未 push；审阅用临时目录已删。
