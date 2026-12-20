# m24-llvm-010: 修复数据指导符唯一集诊断路径使 check-lit 全绿

**模块**：llvm
**项目里程碑**：M24
**依赖**：用户 2026-12-20 裁定修复既有 check-lit 基线 `DADAO-MC :: data-directive-unique-set.s`（225/226）；`m23-sdd-001` 迁移 spec 路径至 `sdd/spec/` 后测试期望已改 `sdd/spec/Toolchain-01`
**可并行分片**：否（共享 `toolchain/llvm-project` 组件补丁/诊断）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：已验证
**执行环境**：本地 + 既有私有构建流程

## 背景

`m23-sdd-001` 将规范移到 `sdd/spec/` 并把 lit `toolchain/tests/unit/llvm/lit/MC/DADAO/data-directive-unique-set.s` 的期望改为 `sdd/spec/Toolchain-01`；但 LLVM 组件补丁 `toolchain/llvm-project/patches/llvm/lib/Target/DADAO/AsmParser/DADAOAsmParser.cpp.patch` 中 `outOfSetDataDirectiveHint()` 诊断仍写 `"accepted; spec/Toolchain-01 §7.1)"`，导致该 lit 自 M23 起长期为唯一基线红（`check-lit` 225/226，各 LLVM 任务均登记 KNOWN-RED）。用户 2026-12-20 裁定**修复**。正确口径为对齐现行规范路径 `sdd/spec/Toolchain-01`。

## 目标 / 范围

1. 最小修改 LLVM 组件：在 `sdd/flow/private_source.sh llvm m24-llvm-010` 私有源中把 `DADAOAsmParser.cpp` 的 `outOfSetDataDirectiveHint()` 诊断文字 `spec/Toolchain-01 §7.1` 改为 `sdd/spec/Toolchain-01 §7.1`（仅此诊断字符串；不改其它行为/拒绝集合/大小写语义）；经既有 `make_patch` 重导出补丁（series 不变、单文件补丁对应），更新 `toolchain/llvm-project/changelog.md` 追加一条（按组件体例，含任务号/日期/执行者，摘要写清诊断路径同步、series 数、影响）；私有源 `check_patch_tree` 0 problem、`--source-state` OK、`make_patch` 幂等；不改 `toolchain/tests`（现有 lit 已按 `sdd/spec/Toolchain-01` 期望，无需改；如核实确需最小修正须披露）。
2. 重新生成/构建受影响工具（`build-mc`/`llvm-mc`，按既有私有构建流程，不写共享源树；如需共享安装根 `install-host` 由主会话在合入后按门禁串行执行——若任务内可通过私有安装根 `install-host-private` 自洽验证则优先，不并发写共享根/节点）：验证实际 `llvm-mc` 对该诊断输出 `sdd/spec/Toolchain-01`；`check-lit` **226/226 全绿**（至少用修复后工具链在私有/受控路径验证完整 MC+CodeGen+E2E，如实记录）；针对该向量确认修复前 225/226 红、修复后 226/226 绿（双侧证据）；回归 CodeGen+E2E 兼容 lit 不红；门控 L1 `make check`（共享树当前红仅可能为未 replay 的本补丁，注明基线/私有源状态）；证据运行期目录 `run.sh` 默认+注入（如临时改回旧诊断字符串或改坏测试期望→检查/该 lit FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；`check_knowledge_refs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_component_changelog`/`check_index_blobs` 等 rc=0；完成区≤30行、无运行期/宿主路径；第 1 轮自审写任务书、`**状态**` 改 `待验收`；不 commit/push；不改 spec/contracts/版本/其它组件/源码树；临时目录/日志命名按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`/裸 `flock` 包 make。
3. 注：不改工具链版本号/组件基线；节点/共享安装根最终同步与 L2/L3 由主会话合入后按流程完成；本任务不跑 longrace/板测/FPGA/硬件操作。

## 验收标准

1. 补丁/私有源/导出合规（series 不变、changelog 一条、check_patch_tree/--source-state OK）；实际诊断输出 `sdd/spec/Toolchain-01`；`check-lit` 226/226 全绿（含修复前 225/226 双侧证据），CodeGen/E2E 不回归。
2. 证据默认+注入（FAIL→还原回绿）、门控/变更集/完成区/自审合规；无越界/无共享源写入/无版本或基线改动。

## 约束

- 允许改：本任务书、`toolchain/llvm-project/patches/**`（仅受影响补丁）、`toolchain/llvm-project/changelog.md`、运行期构建/日志/证据（不入库）；不改 `toolchain/tests` 除非必须且披露。
- 不写共享源树/共享安装根（除流程允许的私有构建；如确需共享安装根先在任务书说明并由主会话协调）；不 commit/push；不改 spec/contracts/版本/其它组件；不跑长跑/板测/硬件；临时目录按 `AGENTS.md §8`；日志命名规则。

## 完成区

**测试结果**：私有源完整构建 `build-mc`+`lld` rc=0，`install-host-private` rc=0；私有 `llvm-mc` 对 `.byte 1` 输出 `accepted; sdd/spec/Toolchain-01 §7.1)`（rc=1），`.dd.b08` 接受（rc=0）。修复前基线/注入旧串 full check-lit 225/226（仅 `DADAO-MC :: data-directive-unique-set.s` 失败，rc=1）；修复后 full check-lit 226/226 rc=0，CodeGen+E2E 129/129 rc=0。运行期证据目录内的 `run.sh` 默认+2 路注入（旧诊断串、破坏 lit 期望均 FAIL→cp+md5 还原回绿）全 PASS、`SUMMARY fails=0` rc=0；主工作树拒绝 rc=2。
**修改文件**：`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/AsmParser/DADAOAsmParser.cpp.patch`、`toolchain/llvm-project/changelog.md`、本任务书。
**验收结果**：补丁由私有源 `make_patch.py` 重导出（`1 written, 99 unchanged`；二次 `0 written, 100 unchanged`；仅 1 份补丁改、`series` 100 行不变）；私有源 `check_patch_tree` 0 problem、`--source-state llvm-project` content=OK/clean=True；`check_index_blobs`/`check_component_changelog`/`check_knowledge_refs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_dirs`/`check_tests_index` 全 rc=0；共享根 `make -k check` rc=2，失败目标仅 `check-patch-tree`（该补丁 ⑥⑨ 未 replay）与 `check-milestones-fresh`（台账 R1 未移入进行中：m24-llvm-010/m24-spec-017，非本任务可改）。
**新发现/坑**：FileCheck 为子串匹配，把 lit 期望从 `sdd/spec/Toolchain-01` 改回 `spec/Toolchain-01` 仍会误绿；注入须用非子串期望（如加 `-injected`）。任务 worktree 默认无 `.cache` 软链，私有源需指向主树镜像；私有源导出前需保持 `base+1` 干净提交（本次 amend 补丁提交后 `apply_series` 幂等）。
**遗留问题**：共享源树/共享安装根未 replay/重建（按 Process-01 合入后由主会话执行，本任务不写共享）；`check-milestones-fresh` 台账 R1/A1 基线红属主会话台账登记；私有源/构建/安装根保留待复核，收尾清理由主会话执行。无其它遗留。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查：仅在私有源 `DADAOAsmParser.cpp` 把 `parseDirective` 的集外数据指示符诊断串由 `accepted; spec/Toolchain-01 §7.1)` 改为 `accepted; sdd/spec/Toolchain-01 §7.1)`，一行一字符改动；拒绝集合、大小写 lower 路径、提示选择与 `.dd.*` 接受路径未改；`make_patch` 导出仅该 patch 文件的字符串与 index 行变化，99 份未变、series 100 不变；changelog 按 M24 体例追加一条（含日期/任务号/执行者/摘要/影响）。
- 注释与出处复核：未改代码注释/新增任务号装饰；诊断字符串是契约路径，与 lit 期望及 `sdd/spec/Toolchain-01` 一致；changelog 属审计链允许含任务号。
- 证据脚本复核：主树拒绝 rc=2 在写任何产物前；默认段与注入段用独立 phase 目录与日志标签（default/inj-old-string/restore-old-string/inj-bad-expectation/restore-bad-expectation）；变更集=`未提交∪$BASE..HEAD`；注入用 `cp`+md5 还原（无 git checkout/restore）；无 `tee` 吞退出码；计数由 lit 输出现场统计；旧串注入证明 225/226 红↔226/226 绿双侧，期望注入证明 lit 可达 FAIL。
- 运行期证据复核：私有安装根与共享安装根 resolved path 不同，未写共享源/构建/安装根；注入还原后私有源 clean 且 `--source-state` content=OK；所有日志基名 `<任务号>-<用途>.log`（构建 EXIT 见运行期日志目录）。
- finding：首版证据脚本的 `lit_counts` 在成功时无 `Failed:` 行被记为 missing、注入期望子串仍匹配、空集合比较写法导致假 FAIL；均已修正并复跑全 PASS。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `lit_counts` 成功态无 `Failed:` 行解析为 missing | ✅已修 | 成功时 failed 归零 | 默认/恢复段 `passed=226 failed=0` PASS |
| 注入期望 `spec/Toolchain-01` 仍匹配实际 `sdd/spec/Toolchain-01`（FileCheck 子串） | ✅已修 | 改为 `sdd/spec/Toolchain-01-injected` 非子串期望 | 注入段 lit FAIL、还原 PASS |
| 空输出与字面 `empty` 比较致 3 处假 FAIL | ✅已修 | 空集合分支输出 `empty` | 证据脚本 `SUMMARY fails=0` rc=0 |

### 第 1 轮 architect 提交 + 文件集审核

- 档位：`WIP:`（reviewer 尚未验收，状态 `待验收`）。
- 首个提交：`WIP: m24-llvm-010 修复数据指导符唯一集诊断路径使 check-lit 全绿`，提交号 `d1c12a2517a200fced3e7aa59ac9e44c2a2f717e`。
- 文件集对账：显式 staging 3 文件（`DADAOAsmParser.cpp.patch`、`changelog.md`、本任务书），`git diff --cached --name-only` 与完成区「修改文件」逐项一致；无越界/无版本或基线改动/无 `toolchain/tests` 改动；`series` 100 行不变（`wc -l` 复核）；补丁仅 2 处变（诊断串 + index blob `379041988→b44003c53`）。
- 门控复跑（只读，未写共享源/共享安装根）：`check_index_blobs`（403 new-file OK / 152 modification skipped）/`check_component_changelog`（12 文件×4 断言 48 项）/`check_knowledge_refs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_manifests_guard`/`check_tests_index`（521 条）全 rc=0；changelog 一条体例与 m24-llvm-009 一致；任务书 54 行、完成区 23 行（≤30）、无运行期/宿主路径。
- 关键核验（只读抽核私有源/证据）：私有源 `DADAOAsmParser.cpp:1350` 诊断已为 `sdd/spec/Toolchain-01 §7.1`；证据 `default/diag-byte.txt` 实测 llvm-mc 输出含 `sdd/spec/Toolchain-01 §7.1`、`lit-failed-default.txt` 空（0 失败）、`inj-old-string/lit-failed.txt` 显示旧串注入该 lit FAIL；变更集 3 文件 bad=0 base=`dcb0320e4`。
- finding（非阻断）：同补丁内 3 处内部注释仍写旧路径 `spec/Toolchain-01`（patch 第 1613/1632/1714 行，`Pseudo-instruction expansion`/`set.ft`/`set.fo` 合并说明），属非用户可见、非诊断、既有存量，且任务范围明确「仅诊断字符串」，故不越界修正；如需统一规范路径另立任务。
- 后续（已知，主会话合入后处理）：分支基线 `dcb0320e4` 早于 master（`99f036f41`→`843714133`），合入前需 rebase；共享源树 replay + `install-host` + 节点 `sync-node-repo` 由主会话合入后按 Process-01 执行；台账移入进行中/终态由主会话改。

### 第 1 轮 reviewer 验收

- 时间：2026-12-20 23:20 CST；档位：中改（≤40 min）；结论：**Accepted**。
- 变更集对账：`git diff --name-only dcb0320e4..HEAD` = 任务书、`toolchain/llvm-project/changelog.md`、`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/AsmParser/DADAOAsmParser.cpp.patch` 3 文件；`git status --porcelain -uall` 编辑前空、编辑后仅本任务书 M；`BASE=$(git merge-base HEAD master)` 口径与完成区一致；`series` 100 行、`git diff --name-only BASE -- toolchain/llvm-project/patches` 仅 1 份补丁。
- 提交号复核：`d1c12a2517a200fced3e7aa59ac9e44c2a2f717e`（WIP 实现）、`8ade9c463`（WIP 审核记录）、基线 `dcb0320e4`、master `a080e5d3c` 均 `git cat-file -t` = commit；补丁 `index 000000000..b44003c53` 与私有源 `git hash-object` = `b44003c5315ae...` 一致。
- 补丁内容：`git diff BASE..HEAD -- <patch>` 仅 2 处（诊断串 `spec/Toolchain-01 §7.1`→`sdd/spec/Toolchain-01 §7.1` + index 行）；私有源 `check_patch_tree.py` rc=0（14 套/555 patches OK），`--source-state llvm-project` rc=0（`HEAD=15a634c876e6 count=1 clean=True expected=1 content=OK`）；`make-patch` 0 written, 100 unchanged；changelog 一条含日期/任务号/执行者/摘要/影响，`check_component_changelog` rc=0。
- 独立只读核验：私有安装根 `llvm-mc` 对 `.byte 1` rc=1 且输出含 `accepted; sdd/spec/Toolchain-01 §7.1)`、无旧 `accepted; spec/Toolchain-01`；`.dd.b08` rc=0；目标 lit `data-directive-unique-set.s` 1/1 rc=0；full check-lit 226/226 rc=0；CodeGen+E2E 129/129 rc=0。
- 门控复跑：`check_index_blobs` rc=0（403 new-file/152 mod skipped）、`check_component_changelog` rc=0、`check_knowledge_refs` rc=0、`check_manifests_guard` rc=0、`check_task_number_refs --check` rc=0、`check_milestone_residue --check` rc=0、`check_dirs` rc=0、`check_tests_index` rc=0（521）、`check_run_artifacts` rc=0；任务书/完成区无具体运行期/宿主路径。
- `run.sh` 复跑（任务树，运行期证据目录）：首轮 rc=1，唯一 FAIL 为 `make -k check violations limited...` 多出 `m24-spec-018` 台账 R1（该任务 worktree 首轮时存在、尚未合入；属分支台账基线滞后/并发，非本任务缺陷）；`m24-spec-018` 合入并移除后复跑 rc=0、`SUMMARY fails=0`、44 PASS/0 FAIL：FULL_LIT 226/226、compat 129/129、私有 patch-tree/source-state/make-patch 幂等全 PASS、变更集 count=3、series 100、changed patch 1、主工作树拒绝 rc=2。
- 里程碑门控：`check_milestones_fresh.py`（任务树默认）rc=1，仅 `m24-llvm-010` A1/R1 与 `m24-spec-017` R1（分支台账停在「待开始」，属主会话台账登记）；`--root` 主工作树 rc=0（台账已含各任务「进行中」），证明红项非本任务交付缺陷。
- 独立反例注入（临时树，已删除；`master`+本任务 diff，模拟 rebase 后）：先 rc=0；把补丁诊断串改为 `sdd/spec/Toolchain-01-injected` 后同一 `run.sh` rc=1，FAIL=`gate patch-tree-private`、`gate source-state-private`、`gate make-patch idempotent unchanged`（1 written）；`cp`+md5 还原（md5 `29a1e44a...`）后复跑 rc=0、`SUMMARY fails=0`；临时树移除，私有源 clean、诊断仍 `sdd/spec/Toolchain-01`。
- 约束核验：仅改 3 文件；未改 `toolchain/tests`/spec/contracts/版本/基线/其它组件；未写共享源/共享安装根（私有安装根 resolved 路径与共享根不同，`run.sh` 自检通过）；未 commit/push；未用 `git checkout/restore/stash`；临时树注入按「优先临时树」执行并 `git worktree remove` 清理。
- finding 处置：① 并发 `m24-spec-018` 台账红已随合入消失，任务树复跑 rc=0；主会话合入前按流程 rebase + replay 共享源 + 共享 check-lit + 节点同步。② 非阻断：补丁内 3 处内部注释仍写旧 `spec/Toolchain-01`（patch 1613/1632/1714 行，非诊断、既有存量、超出本任务「仅诊断串」范围），留后续统一，不阻断。③ 文档级：architect 记录中 master 时点号 `99f036f41`/`843714133` 均为真实 commit，review 期间 master 已推进 `a080e5d3c`，不影响验收。
- 快照对账：编辑前 `git status` 空；编辑后仅任务书 M；补丁/changelog/series md5 与复核前快照一致（`29a1e44a...`/`aa4530e9...`/`b4466f93...`）；变更集仍为 3 文件。
- 判决：**Accepted**。任务书 `**状态**` 待主会话改为已验证；本 reviewer 未提交/未推送。

### 交叉复核（architect，/complete 步骤 2.5）

- 结论：复核 reviewer Accepted 成立，无遗漏/无越界；可交主会话 rebase 合入。
- 关键核验（只读，未重跑长构建）：`git diff master...HEAD --name-only` = 3 文件（任务书/changelog/补丁），与完成区一致；补丁 diff 仅 2 处（诊断串 `spec/Toolchain-01 §7.1`→`sdd/spec/Toolchain-01 §7.1` + index blob `379041988→b44003c53`）；`series` 100 行不变；changelog 一条体例合规；`check_index_blobs`/`check_component_changelog`/`check_knowledge_refs`/`check_task_number_refs --check`/`check_manifests_guard` 全 rc=0。
- finding 处置：非阻断——补丁内 3 处内部注释旧 `spec/Toolchain-01`（patch 1613/1632/1714 行，非诊断/非用户可见/既有存量/超出「仅诊断串」范围），留后续统一，不改补丁避免重建与越界。
- 已知后续（主会话合入后执行）：分支基线 `dcb0320e4` 早于 master `a080e5d3c`，合入前 rebase；共享源 llvm-project replay + `install-host` + 共享 check-lit 226/226 + 节点 `sync-node-repo`；任务书 `**状态**` 改已验证、台账移终态。
