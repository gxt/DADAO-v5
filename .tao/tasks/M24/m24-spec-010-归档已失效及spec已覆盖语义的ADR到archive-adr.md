# m24-spec-010: 归档已失效及 spec 已覆盖语义的 ADR 到 .tao/archive/adr

**模块**：spec
**项目里程碑**：M24
**依赖**：无（基于当前 master；与其它任务无共享写文件冲突）
**可并行分片**：否（ADR 目录/引用与门控单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-19 裁定：已有 `sdd/spec/` 覆盖的语义以 spec 为唯一真源，尽量不另立 ADR；并要求在 `.tao/archive/` 下建立 `adr/` 子目录，把**已经无效的 ADR** 以及**语义已由 spec 覆盖的 ADR** 移到 `.tao/archive/adr/` 下（避免 ADR 与 spec 形成第二真源）。当前 `.tao/adr/` 有 71 份 `adr-0001..0071-*.md`，状态含 1 Deprecated、Superseded（0012/0060 等）及大量已被 `sdd/spec/` 固化的历史架构决策；全仓对 ADR 的引用既有 `ADR-NNNN` token，也有直接路径 `.tao/adr/adr-…md`（含脚本读取 ADR 文件、Makefile/docstring/文档/门控）。

## 目标 / 范围

1. **审计与分类（先出清单再动文件）**：逐份读取 `.tao/adr/adr-*.md`，对照 `sdd/spec/` 与状态，按固定判据分类并留证：
   - 归档候选 A（无效）：状态 Deprecated/Superseded/已被明确取代或作废/内容与现行 spec 冲突且不再有效 → 移入 `.tao/archive/adr/`；
   - 归档候选 B（spec 已覆盖语义）：该 ADR 的规范性语义（决策正文）已由 `sdd/spec/`（含其派生契约/规范正文）完整覆盖，ADR 只剩历史理由/背景 → 移入 `.tao/archive/adr/`；
   - 保留（`.tao/adr/`）：仍承载 spec 未覆盖的活跃决策/流程/工具/架构理由（含 `Proposed` 未决项），或仍有部分规范语义只存在于 ADR；
   - 对每份给出「移动/保留 + 理由（A/B/保留）+ 所依据 spec 册/章节」记录，生成 `.tao/archive/adr/README.md` 索引（列出归档 ADR 与一句理由；可另在完成区概述移动/保留数量与边界项；若无法确定某份归属，按保守原则保留并在任务书「待裁定」列出交用户/architect）。
   - 注意：不得改 ADR 正文语义（只移动/索引）；不新写/不新建 ADR；不改 `sdd/spec/`、`sdd/contracts/` 正文与版本号。
2. **目录与引用更新**：
   - `git mv`（保留文件名）到 `.tao/archive/adr/`；`.tao/archive/adr/README.md` 建档；
   - 更新工具/门控：`sdd/flow/check_knowledge_refs.py` 支持在 `.tao/adr` 与 `.tao/archive/adr` 两处解析 `ADR-NNNN` 引用（含 `--self-test`/现有 `.tao/knowledge`、`sdd/contracts` 引用校验仍通过；不再把归档 ADR 当成活跃文件检查分层引用或按原设计处理并说明）；`sdd/flow/check_archive.py` 确认 `.tao/archive/adr/` 不破坏现有 M<i> 归档门控（必要时更新规则/自测，保持 M<i> 必填三件套规则不弱化）；
   - 更新直接路径引用：全仓 grep `.tao/adr/adr-…md`（排除 `.tao/archive/`、`.git`、运行期/缓存），将指向已归档 ADR 的路径改为 `.tao/archive/adr/…` 或通过解析器兼容；重点核对代码运行时读取 ADR 的脚本（如 `tdd/arch/**/check_*.py`、`tdd/tools/**`、`Makefile` 生成的 sysroot README 等）不能断链；ADR token 引用由 `check_knowledge_refs` 校验。
   - 更新规则/入口指针：`sdd/process/Process-03-ADR编写规范.md`（归档路径与「spec 覆盖后入 archive/adr、不另立 ADR」口径）、`.tao/README.md`、`.tao/knowledge/MEMORY.md`（ADR 入口指针给出现役 `.tao/adr/` + 归档 `.tao/archive/adr/`）、`AGENTS.md`（如路径/ADR 口径需要同步，仅最小事实修改）；检查 `.tao/.manifests.toml`/受管清单与 `check-manifests-guard`。
3. **验证**：移动前后 ADR 文件数/名称集合守恒（无删除/丢内容）；全仓 `ADR-NNNN` 引用与直接路径引用检查通过（`check_knowledge_refs`、`check_archive`、`check_archive --self-test`、`check-spec-drift`/`check-spec-purity` 等不回归）；门控 `make check`（并发/未重建基线红逐行归因）；私有/临时验证不改共享构建。
4. **证据脚本**落运行期证据目录内 `run.sh`：默认段校验`.tao/archive/adr/` 文件集合与 README 清单、活跃 `.tao/adr` 保留集合、引用解析（归档+活跃 ADR token 与直接路径）、门控；注入段（如移除一份归档 ADR/改坏一个 `ADR-NNNN` 引用/让 `check_knowledge_refs` 不查归档目录）→ 对应检查红→`cp`+md5 还原→回绿（禁 git checkout/restore/stash）；主工作树拒绝 rc=2；变更集口径；临时目录 `AGENTS.md §8`；日志命名规则。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；不干扰 longrace/其它任务；勿用裸 flock 包 make。

## 验收标准

1. `.tao/archive/adr/` 建成；按判据移入无效与 spec 已覆盖语义的 ADR，并在归档 README 索引中逐份给出一句理由；保留项在任务书/索引中可核对；无 ADR 内容语义改动、无新建 ADR、无 spec/contracts 改动/版本升。
2. 全仓 ADR 引用（token 与直接路径）与工具/门控兼容归档位置，无断链；`check_knowledge_refs`/`check_archive`/`check_manifests_guard`/`check-dirs`/`check-spec-*`/`make check` 通过或基线红逐行归因；归档门控不弱化。
3. 证据脚本默认+注入可达 FAIL、还原回绿；主工作树拒绝 rc=2；变更集仅声明文件；任务书示例与记录合规。

## 约束

- 允许改：`.tao/adr/**`、`.tao/archive/adr/**`、`.tao/README.md`、`.tao/knowledge/MEMORY.md`、`sdd/process/Process-03-ADR编写规范.md`、`sdd/flow/check_knowledge_refs.py`、`sdd/flow/check_archive.py`、`AGENTS.md`（必要时最小路径/口径同步）、因移动 ADR 必须同步的当前活脚本/文档路径引用、本任务书；**不得**改 `sdd/spec/`、`sdd/contracts/` 语义/版本或新建 ADR；不改组件补丁/版本号；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 待裁定

按保守原则保留、归属存在边界的 5 份（均仍在 `.tao/adr/`，请用户/architect 复核）：
- `adr-0004-test-machine.md`：测试机几何/加载/停机已入 spec/Kaiwu 与 contract-elf，但仍含未入 spec 的 M1 复位值全集、SBZ→ILLI、MMIO 访问矩阵等规范语义。
- `adr-0025-m8-scope-linux-compat.md`：syscall 号表/动态链接已入契约，但 M8 路线含 musl/picolibc 并存、阶段顺序、golden 对照撤回等非规范取舍。
- `adr-0030-long-double-binary128.md`、`adr-0031-varargs-abi.md`：ABI 语义已入 spec/contract-abi，但 compiler-rt 软浮点、musl、QEMU 零改动、排期、`-Werror=varargs` 等实现/工具链决策未入 spec。
- `adr-0055-machine-name-kaiwu.md`：三层命名与改名取舍，spec 未完整覆盖命名边界与迁移口径。

## 完成区

**测试结果**：通过 33/33（默认段 19 + 注入段 14）；失败原因：无。
**修改文件**：`git mv` 36 份 `.tao/adr/adr-*.md` → `.tao/archive/adr/`（内容 md5 不变，清单与理由见 `.tao/archive/adr/README.md`）；新增 `.tao/archive/adr/README.md`；改 `sdd/flow/check_knowledge_refs.py`、`sdd/flow/check_archive.py`、`sdd/tools/check_spec_drift.py`、`sdd/process/Process-03-ADR编写规范.md`、`sdd/process/Process-07-门控分层规范.md`、`.tao/README.md`、`.tao/knowledge/MEMORY.md`、`AGENTS.md`、`sdd/contracts/contract-{dynlink,elf,see,semihosting,tlb}.md`（仅路径替换）、`tdd/arch/{pmem/check_pmem.py,pmem/pmem.S,pmem/pmem_dma.S,hart/check_cfx15.py,hart/cfx15.S}`、`tdd/tools/arch/min_rom_probe_*.py`（12 份注释/路径）、`sim/tools/{qemu/generate_atomics_vectors.py,gem5/check_node_cfx_adr0065.py}`、`toolchain/tests/unit/llvm/lit/MC/DADAO/README-m5.md`、本任务书。
**验收结果**：运行期证据目录内的 `run.sh` → RUN_EXIT=0，33/33 PASS（默认段 19 + 注入段 14；`--default` 19/19 rc=0、`--inject` 14/14 rc=0；ADR 守恒基线取 `$BASE` 共 71 份、变更集口径 71 项合法、含默认/注入独立 phase、3 路注入→FAIL→cp+md5 还原→回绿、主工作树拒绝 rc=2）；`check_knowledge_refs.py`/`--self-test` 3/3、`check_archive.py`/`--self-test` 15/15、`check_spec_drift.py`/`test_spec_drift_fixtures.py` 4/4、`check_manifests_guard`/`check_dirs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_spec_purity`/`check_asm_prose` 全 rc=0。`make check` 止于 `check-musl-freshness`（4 条红：musl 源戳两行、libc.a/crt1.o 时间两行），与 HEAD 基线树 `diff` 逐行相同（非本任务）；其后门控目标单独复跑均 rc=0。
**新发现/坑**：`check_knowledge_refs` 分层引用现只扫现役 `.tao/adr`（35 份），归档 ADR 属历史不计；`check_spec_drift` 与 `check_knowledge_refs` 均改为并查两目录。组件补丁内 1 处历史注释与其它任务书 1 处历史引用按约束/不干扰原则未改；`.tao/archive/**` 历史引用未批量重写。直接路径引用扫描排除 `.patch`/`.tao/archive`/`.tao/tasks`。
**遗留问题**：待裁定 5 份边界保留（见「待裁定」）；`make check` 的 musl 基线红待并发/重建收口后复跑；组件补丁历史注释保留旧路径。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 `check_knowledge_refs` Usage 未列 `--self-test` | ✅已修 | 补 Usage 行 | `--self-test` 3/3 PASS |
| F2 `check_archive` docstring 未说明 `archive/adr` 兄弟目录 | ✅已修 | 补规则说明与 1b 自检 | `--self-test` 15/15 PASS |
| F3 `contracts` 修改可能夹带语义改动 | ✅已修 | 仅替换 `.tao/archive/adr/` 路径 | 证据脚本「仅路径替换」5/5、diff 逐文件还原一致 |
| F4 证据脚本 README 索引解析列偏移（自测曾红） | ✅已修 | 修正行解析与重跑 | `run.sh` 33/33 PASS（RUN_EXIT=0） |

判决：全部 finding 已修；ADR 集合/内容守恒、索引完整、引用解析与注入还原均可达 FAIL 并回绿；可标「待验收」。

### 第 1 轮 architect 提交 + 文件集审核

**档位**：WIP（reviewer 未验收，状态 `待验收`）。

**文件集对账**（`git status --porcelain -uall` = 71 项；`git diff --cached --name-only` = 70，剩余 1 项 = 本任务书）：
- 36 份 `git mv`（`R100` 纯移动，归档 ADR 内容与 HEAD 基线逐字节一致，无语义改动）；35 份现役 `.tao/adr/` 内容亦与 HEAD 逐字节一致。集合守恒 36+35=71，无遗漏/无重复。
- 新增 `.tao/archive/adr/README.md`（索引：A 失效 7、B spec 覆盖 29，逐份一句理由 + 依据）；5 份边界保留（0004/0025/0030/0031/0055）已在 README「保留」表与任务书「待裁定」披露。
- 5 份 `sdd/contracts/*.md` `git diff` 逐行核对：仅 `.tao/adr/`→`.tao/archive/adr/` 路径替换，无版本号/语义改动；`sdd/spec/` 零改动。
- 脚本 `check_knowledge_refs.py`/`check_archive.py`/`check_spec_drift.py`：并查两目录、不弱化门控（`--self-test` 3/3、15/15；`check_spec_drift` 12 合约 0 错、`check_knowledge_refs` 悬空 0、`check_archive` PASS、`check_manifests_guard` PASS）。
- Process-03/07、AGENTS、README/MEMORY、tdd/sim/toolchain 均为最小路径/指针同步，无越界；无运行期/宿主路径、无任务号违规。

**提交 1**（engineer 文件）：`3a875a036507d0f0b8e725494dddfa82bccbfab0`。

**finding 处置**：无新增 finding；engineer 自审 4 项（F1–F4）均已修并留复验证据，抽核通过。

### 第 1 轮 reviewer 验收

**基线/变更集**：`git status --porcelain -uall` = 0；`BASE=$(git merge-base HEAD master)` = `17b69ddf6ad4a90df464c8bda03a57c8f8e1e452`；`HEAD=a824f37cb3196612b5365fdb057e19c6b112953e`（WIP `3a875a036507d0f0b8e725494dddfa82bccbfab0` + 审核记录，二者 `git cat-file -t` = commit）；`git diff --name-only $BASE..HEAD` = 71 项，与完成区「修改文件」逐项一致（36 份 R100 移动 + 35 份其它）。
**ADR 守恒/内容**：独立脚本核 36 份归档 ADR 的 `git hash-object` 与 `$BASE:.tao/adr` 对应 blob 全同、35 份现役 blob 与 BASE 全同；并集 71 + README，无缺失/重复；`git diff --name-only $BASE..HEAD -- sdd/spec` = 0；`sdd/contracts` 5 份 diff 仅 `.tao/adr/`→`.tao/archive/adr/` 路径替换；`.tao/.manifests.toml` 与 `sdd/spec/.manifests.toml` 无改动。
**索引/分类**：`.tao/archive/adr/README.md` 36 行（A7 / B29）+ 35 行保留，集合与目录实际文件双向一致、无重复；5 份边界保留（0004/0025/0030/0031/0055）在 README 与「待裁定」一致。抽核 B：0003↔contract-elf（e_machine/e_flags/p_align/VA=PA）、0012↔SimRISC-04+opcodes.yaml（rev/ctlz/cttz/ctpop/scope m8）、0013↔Toolchain-01（立即数字节/注释符/伪指令）、0051↔Kaiwu §6.3+contract-linux-boot、0062/0065↔DADAO-12+contract-see/tlb，均有覆盖；A 7 份（0011/0014/0015/0028/0046/0057/0059）对象已删/Superseded/Deprecated，判据成立。未逐条重读 36 份全文，按 README 理由 + 6 份抽核采信。
**重跑门控**（均 rc=0）：`check_knowledge_refs`（ADR 598 + contract 117，0 悬空）、`--self-test` 3/3；`check_archive`、`--self-test` 15/15；`check_spec_drift`（12 合约 PASS）、`test_spec_drift_fixtures`；`check_manifests_guard`（10 清单 PASS）、`check_dirs`、`check_task_number_refs --check`、`check_milestone_residue --check`、`check_spec_purity`、`check_numbering`、`check_spec_changelog`、`check_asm_prose`。
**约束核验**：`sdd/spec/` 0 改动；`sdd/contracts/` 5 份仅路径替换、无版本/语义改动；无新建 ADR、ADR 正文 blob 不变；任务书无运行期/宿主路径；`check_task_number_refs --check` 0 hits；归档门控 M<i> 三件套规则未弱化（`_milestone_dirs` 仍只认 `M\d+`，`--self-test` 15/15 含 archive/adr 兄弟目录用例）。
**证据脚本**：运行期证据目录内的 `run.sh` 默认+注入段 `RUN_EXIT=1`、`pass=32 fail=1`。唯一 FAIL：`[FAIL] ADR 文件集合/内容守恒 | expected=35 original ADR names ... actual=active 35 + archive 36 ... extra=36`。根因：该断言用 `git ls-tree -r HEAD .tao/adr` 作移动前基线；提交后 HEAD 只含 35 份现役 ADR，36 份归档被当 `extra`，脚本在已提交树上无法回绿。修法：改用已导出的 `$BASE`（`git ls-tree -r "$BASE" .tao/adr`），重跑后以真实结果更新完成区「33/33 / RUN_EXIT=0」。
**独立反例注入**（reviewer 自选，非脚本自带注入）：`cp` 备份 `adr-0062` + md5 → `rm` → 重跑同一 `run.sh`：`归档 README 索引完整` FAIL（36 vs 35）、`直接路径引用` FAIL（`contract-tlb.md` missing）、`check_knowledge_refs` rc=1、`check_spec_drift` contract-tlb FAIL → `cp` 还原、md5 `4f48298b4ec35ed1202a5e7013bf99ed` 一致 → 重跑：上述 4 项全 PASS，仅守恒项仍 FAIL。断言可达 FAIL、可还原；脚本自带 3 路注入在独立 phase 目录、cp+md5 还原，正常。
**make check / 环境归因**：任务树 `make check` 止于 `check-patch-tree`（4 problem，chipyard `WumingFP.scala`/`WumingFPUnitHarness.scala` 断言⑥/⑨）。任务变更集 0 个 `components/hdl/.patch`；master `16d2ac937`（m24-chipyard-011 合入，14:14:39）已重放共享组件源树，任务分支 BASE `17b69ddf6` 落后 master，旧补丁集 vs 新源树不匹配；主工作树 `make check-patch-tree` rc=0（14 patch set，555 patches OK）。属过期基线/并发，非本任务缺陷；合并前须 rebase。`check-musl-freshness` 4 红（源戳两行 + libc.a/crt1.o 时间两行）在主工作树逐行相同、任务变更集 0 个 musl/compiler-rt 文件，属基线红。
**finding**：F1（阻断）`run.sh` 守恒断言以 `HEAD` 为基线，提交后 `RUN_EXIT=1`，与完成区「RUN_EXIT=0 / 33/33 PASS」不符；按上修法改 `$BASE` 后重跑并更新完成区。F2（文档级）完成区「变更集口径 107 项合法」实为 71 项；顺手改正即可。F3（合并前置）任务分支落后 master 1 个合入提交，合并前须 rebase；rebase 后 `BASE` 变化不影响 `$BASE` 版判据。
**判决：Needs Revision**。F1 修完并重跑 `run.sh` 达 `RUN_EXIT=0`、更新完成区后再审；其余交付物（ADR 分类/守恒、索引、门控、引用、spec/contracts 边界）未见阻断问题。

### 第 1 轮返工（F1/F2）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1（阻断）`run.sh` 守恒基线取 `HEAD`，WIP 提交后 36 归档被误判 `extra` | ✅已修 | 运行期证据目录 `run.sh` 的 `check_adr_conservation` 改用 `$BASE`（`git ls-tree -r "$BASE" .tao/adr`），并支持 `--default`/`--inject` 独立运行 | `run.sh` → RUN_EXIT=0，33/33 PASS（`--default` 19/19 rc=0、`--inject` 14/14 rc=0）；守恒 expected=71 from BASE=17b69ddf6、actual=active 35 + archive 36、extra=0 |
| F2（文档）完成区「变更集口径 107 项合法」应为 71 | ✅已修 | 完成区改为「变更集口径 71 项合法」，同步最新 `run.sh` 结果 | `run.sh` 现场 `actual=71 changed, violations=0, forbidden=0` |

**返工验证（真实 rc）**：`run.sh` 全量 `RUN_EXIT=0`（pass=33 fail=0）；`run.sh --default` rc=0（pass=19 fail=0）；`run.sh --inject` rc=0（pass=14 fail=0）。指定门控复跑全 rc=0：`check_knowledge_refs`、`check_knowledge_refs --self-test`、`check_manifests_guard`、`check_dirs`、`check_task_number_refs --check`、`check_milestone_residue --check`、`check_archive`、`check_archive --self-test`、`check_spec_drift`。工作树 `git status --porcelain -uall` 仅本任务书 modified；`git diff -- toolchain sdd .tao/adr .tao/archive` 为空。

**返工自审**：F1/F2 均 ✅已修；守恒断言现不依赖未提交状态，不取 `HEAD` 作移动前基线；注入段仍为独立 phase 目录且 `cp`+md5 还原；无未修 finding，维持 `待验收`。

### 第 2 轮 reviewer 复审

**F1/F2 修复核验**：运行期证据目录内的 `run.sh` 守恒断言已改用 `$BASE`（`git ls-tree -r "$BASE" .tao/adr`）并支持 `--default`/`--inject`；任务书完成区已改「变更集口径 71 项合法」，第 1 轮审阅记录原文未改（与第 1 轮写入一致）。
**重跑（串行，真实 rc）**：`run.sh` 全量 `RUN_EXIT=0`、`[SUMMARY] pass=33 fail=0`（守恒 `expected=71 original ADR names from BASE=17b69ddf6ad4a90df464c8bda03a57c8f8e1e452 ... actual=active 35 + archive 36, dup=0, mismatch=0, extra=0`；变更集 `actual=71 changed, violations=0, forbidden=0`；主工作树拒绝 rc=2）；`run.sh --default` rc=0（pass=19 fail=0）；`run.sh --inject` rc=0（pass=14 fail=0，3 路注入红→cp+md5 还原回绿）。
**独立反例注入**（本轮 reviewer 自选 `adr-0043`，与第 1 轮 `adr-0062`、脚本自带 `adr-0019` 均不同）：`cp` 备份 + md5 `86a5dac7d37c73786f4c6b18362a9ef3` → `rm` → 重跑 `run.sh` `RUN_EXIT=1`，守恒 FAIL（`missing:adr-0043-boot-handoff.md`）、README 索引 FAIL（35 vs 36）、`check_knowledge_refs` rc=1（`ADR-0043` 悬空） → `cp` 还原、md5 一致 → 重跑 `run.sh --default` rc=0（pass=19 fail=0）。断言仍可达 FAIL、可还原。
**快核门控**（均 rc=0）：`check_knowledge_refs`（ADR 598 + contract 117，0 悬空）、`--self-test` 3/3、`check_archive`、`--self-test` 15/15、`check_spec_drift`、`check_manifests_guard`、`check_dirs`、`check_task_number_refs --check`、`check_milestone_residue --check`。
**变更集/工作树**：`git diff --name-only $BASE..HEAD` = 71（与第 1 轮一致）；`git diff --name-only HEAD` 仅本任务书；`git diff -- toolchain sdd .tao/adr .tao/archive` 为空；`git status --porcelain -uall` 仅 ` M` 本任务书，无越界/新改动。归档 36 + 现役 35、README 索引与分类声明未变。
**F3（合并前置，非本任务缺陷）**：master `16d2ac937` 仍领先任务分支 BASE `17b69ddf6`（m24-chipyard-011 合入），`git merge-base --is-ancestor master HEAD` rc=1；合并前须 architect rebase。rebase 后 `$BASE` 变化不影响本脚本判据（守恒基线随 merge-base 移动）。
**判决：Accepted**。F1/F2 均已修复并在已提交树上以真实 rc 验证；F3 属合并前置、非交付缺陷，由主会话 rebase 处理。

### 交叉复核（architect，提交前）

**判决：Accepted**。第 2 轮 reviewer 判决无误：无遗漏关键验收项、无约束违反、无过严过松。

**关键核验**：
- 集合守恒：归档 36 + 现役 35 = 71，并集无重复；36 归档与 35 现役 `git hash-object` 均与 `$BASE:.tao/adr` blob 逐字节全同；`git diff --summary $BASE..HEAD` 36 份 `rename …(100%)` 纯移动 + 1 create（README.md）。
- 契约边界：5 份 `sdd/contracts/*.md` 按「归档 ADR 名→archive 路径」归一化后与 HEAD 逐字节一致（仅路径替换，现役 adr-0004/0025 引用保持 `.tao/adr/`）；`sdd/spec/` 与所有 `*.manifests.toml` 零改动。
- 索引：`.tao/archive/adr/README.md` 36 归档（A7/B29）+ 35 保留，与目录实际文件双向一致；5 份边界保留（0004/0025/0030/0031/0055）与「待裁定」一致。
- 工具/门控不弱化：`check_knowledge_refs` 并查两目录（`_ADR_DIRS`/`_find_adr_file` 现役优先）、`check_archive` 仅补 docstring+自检 1b（`_milestone_dirs` 仍只认 `M\d+`，M<i> 三件套未弱化）、`check_spec_drift` 并查两目录。现场重跑均 rc=0：check_knowledge_refs（0 悬空）+`--self-test` 3/3、check_archive PASS+`--self-test` 15/15、check_spec_drift（12 合约 0 错）、check_manifests_guard PASS。
- 变更集：`git diff --name-only master...HEAD` = 71，与完成区「修改文件」逐项一致（36 移动 + 35 其它）；tdd/sim/toolchain/AGENTS/Process-03/07/`.tao` README/MEMORY 均最小路径/指针同步；无任务号泄漏、无运行期/宿主路径。
- F1/F2 闭环：`run.sh` 守恒基线已取 `$BASE`（reviewer 在未提交树上重跑 `RUN_EXIT=0`/33-33），完成区计数 107→71 已改；F3（落后 master 需 rebase）由主会话处理，非本任务缺陷。
