# m24-spec-012: 清理模块基线/upstream ADR 并归位清单与文档

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-011`（正在归档 5 份边界 ADR、更新 `.tao/archive/adr/README.md` 与 `MEMORY.md`；本任务须在其合入后执行/合并前 rebase）
**可并行分片**：否（共享 `.tao/adr/`、`.tao/archive/adr/README.md`、`.tao/knowledge/MEMORY.md`）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-19 裁定：**已有 `.manifests.toml` 作为组件基线/上游身份唯一真源，不需要每个模块在 ADR 中再保留一份 baseline/upstream 文档**。现行部分 ADR 只是重复清单中的仓库/commit/浅克隆字段，且已产生漂移（例如 ADR-0006 仍写 LLVM 23.1.1/`6dfe1677…`，而 `toolchain/.manifests.toml` 已是 23.1.3/`0d261d1c…`；旧清单路径也已过时）。这些 ADR 不会参与 `fetch`/`apply-series`/`check-manifests-guard` 门控，保留会形成第二真源和过期文档。

用户同意把现有 baseline/upstream ADR 做一次清理：迁移其中非清单的独有决策到组件文档/知识记录后归档；今后不再按模块新立 baseline/upstream ADR，基线变更只改 `.manifests.toml` + 组件 `changelog.md`（或组件 README 说明）。

## 目标 / 范围

1. **审计 7 份候选 ADR**（均在 `.tao/adr/`）：`adr-0006-llvm-baseline.md`、`adr-0008-qemu-baseline.md`、`adr-0022-embench-upstream.md`、`adr-0023-picolibc-upstream.md`、`adr-0024-chipyard-baseline.md`、`adr-0033-ansibench-corpus.md`、`adr-0047-gem5-baseline.md`。
   - 逐份区分「清单已有（repository/commit/shallow/shallow_ref/patch_dir/patch_series/role/子模块快照等）」与「清单未承载的独有选择理由/范围边界」；
   - 独有内容迁入合适落点：组件 `README.md`/`changelog.md`、`.tao/knowledge/MEMORY.md`，或（仅必要时）在对应 `.manifests.toml` 注释中补一句；**不把 commit/仓库等基线值重复抄到文档**（唯一真源仍是清单）；
   - 重点检查：ADR-0006/0008 旧基线与浅镜像边界（现清单/组件 README 已说明的无需重复）；ADR-0023 的 `1.8.12` vs `main`/`1.8.12-1` 选版理由（能留组件 README 或 MEMORY 的简短理由即可）；ADR-0024 的 lite 子模块策略与 Chipyard 工具链隔离 `D3/D4`（迁移到 `hdl/chipyard/README.md` 或 `MEMORY.md`，若已有则核对）；ADR-0033 的 ansibench「仅计时/冒烟、不作正确性 oracle；仅 CoreMark CRC 为唯一自校验」边界（迁移到 `tdd` 组件/测试文档或 `MEMORY.md`）；ADR-0047 的 gem5 角色（清单 `role` 已部分承载，独有内容归位后归档）。
   - 每份迁移后在任务书/自审记录列出「迁到哪里/为何无需迁」。
2. **归档**上述 7 份 ADR 到 `.tao/archive/adr/`（正文不改，仅移动；`git mv` 或等价）；更新 `.tao/archive/adr/README.md`：
   - 预期从 `m24-spec-011` 后的计数（41 归档 + 30 保留）变为 **48 归档 + 23 保留**（以现场实际为准，双向核对文件集合）；
   - 在已归档表逐项加入 7 份，判据/理由写明「基线/上游由 `.manifests.toml` 锁定（唯一真源），原 ADR 为重复记录/已漂移，独有内容已迁至组件文档/知识记录」；保留表删除对应 7 行；更新标题计数与说明（若需扩展归档判据表述，最小补充「清单/组件文档已承载」口径，不弱化既有 A/B 判据）。
3. **清理指针与规则**：
   - 全仓 grep 这 7 个 ADR 的引用：活文档（`*README.md`、`MEMORY.md`、任务书/流程/契约等非历史正文）若以它们作为「活跃决策依据」则改指清单/迁移落点；归档文件与历史 changelog/归档正文不改；确保 `check_knowledge_refs`/`check_archive` 解析正常；
   - `.tao/knowledge/MEMORY.md` 补充/核对：组件基线与上游身份以 `.manifests.toml` 为唯一真源，不按模块另立 baseline/upstream ADR；组件基线变更只改清单 + 组件 changelog；
   - 若合适，在 `AGENTS.md` ADR 政策段补一条最小规则（不超过 1–2 行）：组件基线与上游锁定以 `.manifests.toml` 为唯一真源，不再按模块单立 baseline/upstream ADR（若改动 AGENTS，须保持与现有 ADR 政策一致，不扩范围）。
   - 保持 `ADR-0005`（组件锁多源 schema/选源规则）、`ADR-0002`、`ADR-0016`、`ADR-0027` 等非 baseline/upstream 政策类 ADR 不动。
4. **清理 `m24-spec-011` 移交的非阻断残留**（不阻断该任务，但随本次归档/规范同步一并收口）：
   - **F-A（旧 ADR 直链）**：将活跃文档中的 `.tao/adr/adr-0004-test-machine.md` 等已归档 ADR 直链改为归档路径或稳定 `ADR-NNNN` 引用（按门控可解析口径）；至少包括 `sdd/contracts/contract-see.md`、`sdd/contracts/contract-elf.md`、`sdd/contracts/contract-linux-boot.md`、`sdd/process/Process-03-ADR编写规范.md`、`tdd/inst/README.md`、`tdd/inst/schema.md`、`tdd/tools/arch/min_rom_probe_042t.py`；全仓 grep 上述 5 份已归档 ADR 及其他已归档 ADR 的直链，只改活跃文档（历史 `.tao/archive/**`/changelog 不改）；同步检查相关契约来源头/版本不变。
   - **F-B（`-multiple-to-single` 旧状态）**：更新 `sdd/contracts/contract-asm.md` §8/§11 的「尚未实现/未实现」表述为与 `sdd/spec/Toolchain-02-工具链约定.md` 一致的现行状态（已实现、默认关闭、四条拒绝规则、补丁/lit 指针；版本号保持不变，按需在变更记录记内容改）；`Toolchain-01` §8 若仍有旧状态句，仅记入任务书「待裁定/遗留」不越权改 spec（需用户另行授权改册）。
5. **验证与证据**：
   - 运行期证据脚本置于运行期证据目录内 `run.sh`：默认段核 7 份归档 blob 与迁移前一致、`README` 索引 48/23 双向一致、独有内容落点存在、受影响门控（`check_archive`、`check_knowledge_refs`、`check_manifests_guard`、`check_dirs`、`check_task_number_refs --check`、`check_milestone_residue --check`、`make check` L1）全 PASS、变更集口径、主工作树拒绝 rc=2；注入段 ≥2 路（如临时删除/改坏归档索引或迁移落点段落→FAIL→`cp`+md5 还原→回绿；禁 `git checkout/restore/stash`）。
   - 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；只改任务书、ADR/归档索引、组件 README/changelog、MEMORY/AGENTS（必要）、清单注释（仅必要）、运行期证据；不改代码/补丁/spec/contracts/版本号/组件 pin；不 commit/push（提交权归 architect）。

## 验收标准

1. 7 份 baseline/upstream ADR 均已归档、正文 blob 逐字节不变；归档/保留集合与 README 索引双向一致（预期 48/23，以现场计数为准）；`MEMORY.md`/组件文档承接全部独有决策，无活跃指针悬空。
2. 不重复抄录 `.manifests.toml` 已有基线值；未改动组件 pin/源码/测试/spec/contracts/版本号。
3. `make check`（L1）与相关知识/归档/清单门控全绿；证据脚本默认+注入（≥2 路）可达 FAIL→还原回绿、主工作树拒绝 rc=2；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`.tao/adr/`（7 份移出）、`.tao/archive/adr/`（7 份移入 + `README.md`）、`.tao/knowledge/MEMORY.md`、`AGENTS.md`（仅必要最小规则）、相关组件 `README.md`/`changelog.md`、对应 `.manifests.toml` 注释（仅必要，不改 pin/结构）、`sdd/contracts/contract-{see,elf,linux-boot,asm}.md`（仅 F-A/F-B 链接/状态同步，不改语义/版本）、`sdd/process/Process-03-ADR编写规范.md`、`tdd/inst/{README,schema}.md`、`tdd/tools/arch/min_rom_probe_042t.py`（仅 F-A 链接）、运行期证据目录。
- 不合并/不 push/不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名按 `AGENTS.md`；勿用 `git add -A` 或 `git checkout/restore/stash` 还原。

## 完成区

**测试结果**：通过；运行期证据目录内的 `run.sh` 默认段 17/17 PASS、注入段 16/16 PASS（4 路注入均 FAIL→`cp`+md5 还原→回绿）；`make check`（L1）rc=0。
**修改文件**：
- 移动 7 份 ADR：`adr-0006-llvm-baseline.md`、`adr-0008-qemu-baseline.md`、`adr-0022-embench-upstream.md`、`adr-0023-picolibc-upstream.md`、`adr-0024-chipyard-baseline.md`、`adr-0033-ansibench-corpus.md`、`adr-0047-gem5-baseline.md` 由 `.tao/adr/` 移至 `.tao/archive/adr/`（正文 blob 逐字节不变）。
- 归档索引/知识/规则：`.tao/archive/adr/README.md`、`.tao/knowledge/MEMORY.md`、`AGENTS.md`、`sdd/process/Process-03-ADR编写规范.md`。
- 组件/测试文档：`toolchain/picolibc/README.md`、`toolchain/musl/README.md`、`kernel/linux/README.md`、`hdl/chipyard/README.md`、`sim/gem5/README.md`、`tdd/README.md`、`tdd/tset/embench/README.md`。
- F-A：`sdd/contracts/contract-see.md`、`sdd/contracts/contract-elf.md`、`sdd/contracts/contract-linux-boot.md`、`tdd/inst/README.md`、`tdd/inst/schema.md`、`tdd/tools/arch/min_rom_probe_042t.py`。
- F-B：`sdd/contracts/contract-asm.md`（§8/§11 与变更记录附录）。
**验收结果**：7 份归档正文 blob 与 BASE 一致；归档索引 48 归档 + 23 保留双向一致（C 判据 7 行）；7 份独有决策落点存在且未抄 manifest 基线值；F-A 活跃文档无悬空直链；F-B 与 `Toolchain-02 §4.2` 一致、版本不变；`check_archive`、`check_knowledge_refs`、`check_manifests_guard`、`check_dirs`、`check_task_number_refs --check`、`check_milestone_residue --check`、`check_spec_drift`、`check_spec_refs`、`check_component_changelog`、`check_private_dirs`、`make check` 全绿；证据脚本在主工作树拒绝 rc=2。
**新发现/坑**：① 7 份独有内容落点：0006/0008 → `.tao/knowledge/MEMORY.md` + `.tao/knowledge/mirrors.md`（浅镜像边界原已记载）；0022 → `tdd/tset/embench/README.md`；0023 → `toolchain/picolibc/README.md`；0024 → `hdl/chipyard/README.md`；0033 → `tdd/README.md` §1.1；0047 → `sim/gem5/README.md`。② `.tao/knowledge/mirrors.md`「当前浅取组件」列表仍是旧版本基线值（本任务未改，建议后续改由清单派生）。③ `sim/qemu/patches/target/dadao/common-semi-target.c.patch` 注释保留 `.tao/adr/adr-0020-see-semihosting.md` 历史直链（组件补丁不可改，已由证据断言列为唯一例外）。
**遗留问题**：`sdd/spec/Toolchain-01-汇编语言.md` §8 仍写 `-multiple-to-single`「尚未实现」；本任务不改 spec，留待用户授权改册（F-B 仅同步 `contract-asm`，`Toolchain-02 §4.2` 已是现行口径）。

## 审阅记录

### 第 1 轮 engineer 自审

**判决**：通过（无未修 finding）。

- 逐项核对 7 份 ADR：清单已有的 repository/commit/shallow/shallow_ref/role/submodules 字段未重复抄录；独有选择理由/范围边界已落到上述 7 处；归档判据仅最小补充 C（清单/组件文档已承载），A/B 未弱化。
- F-A：3 份契约 + Process-03（改现役示例）+ tdd 三文件已改归档路径或现役示例；全仓活跃直链仅剩 1 处组件补丁历史注释；受影响契约版本号与 Toolchain-01 spec blob 未变。
- F-B：`contract-asm` §8/§11 改为已实现、默认关闭、四条拒绝规则并补补丁/lit 指针，与 `Toolchain-02 §4.2` 一致；版本仍 0.5.3，按既有格式补变更记录附录；Toolchain-01 §8 未改并记入遗留。
- 证据：`run.sh` 默认 17/17、注入 4 路（索引计数篡改/归档正文篡改/§8 旧状态回退/删除被引用归档 ADR）均可达 FAIL→还原→回绿；主工作树 rc=2；变更集全在允许清单；未改清单/源码/补丁/测试/spec 语义与版本。
- 自查修正：embench README「上游选择」误插入补丁集列表（已移至节末）；MEMORY「本地上游」笔误（已改）；Process-03 判据 4 仍引上游 commit（已改为接口/契约约定并注明基线归清单）。
- 备查：`mirrors.md` 旧版本列表与组件补丁历史直链属越权范围外未改，已记新发现/坑。

### 第 1 轮 architect 提交审核

**档位**：WIP（reviewer 尚未验收，状态 `待验收`）。首个提交 hash：`c3843e73126b8096f6c8901adb9cbe657ef3c7f0`（`git rev-parse HEAD` 逐字）。

**文件集对账**：显式 staging（禁 `git add -A`）26 文件 = 7 份 `R100` 移动 + 19 份修改；与完成区「修改文件」逐项一致，无漏提/多提/越界。`toolchain/musl/README.md`、`kernel/linux/README.md` 属 F-A 类 `ADR-0006`（浅裸镜像）直链修正（改指 `.tao/knowledge/mirrors.md`），落在任务书「相关组件 README」允许清单且完成区已声明，判定为合理最小修正，无需补声明。

**关键核验**：7 份归档正文 blob 与 BASE 逐字节相同；归档索引 48 归档 + 23 保留与磁盘双向一致；判据 C 表述未弱化 A/B；独有内容落点（MEMORY/mirrors、embench、picolibc、chipyard、gem5、tdd §1.1）无重复抄 manifest 基线值；`contract-see/elf/linux-boot` 仅路径改、版本未升；`contract-asm` §8/§11 与 `Toolchain-02 §4.2` 一致、版本仍 0.5.3、变更记录附录合规；F-A 活跃文档无悬空直链（仅任务书历史文字与组件补丁注释例外）。

**门控抽查**：`make check`（L1）EXIT=0；`check_archive`、`check_knowledge_refs`、`check_manifests_guard`、`check_spec_refs`、`check_spec_drift`、`check_task_number_refs --check`、`check_milestone_residue --check`、`check_component_changelog` 全 PASS。任务书合规（无 `.work/**`/宿主路径，完成区 12 行 ≤30）。

**finding 处置**：无阻断。非阻断观察——`tdd/tset/embench/README.md` 第 11/20 行残留空引用（`（P6）`、`（+ ， 重写）`），系基线既有、非本任务引入，未越界修改。

### 第 1 轮 reviewer 验收

**判决**：**Accepted**（仅「工程师达标」证据；终审归 architect）。

**输入绑定与变更集**（`BASE=$(git merge-base HEAD master)`）：`BASE=a078ba98eec9ccf3c62f4179ad195cdd3ab75db8`、`HEAD=f6ed3e0374f8de9e28cf190dea3a1d04ec7b9911`、任务 WIP 提交 `c3843e73126b8096f6c8901adb9cbe657ef3c7f0`（`git cat-file -t` = commit，逐字一致）；`git status --porcelain -uall` 空（未提交为空），`git diff --name-status $BASE..HEAD` = 26 = 7 份 `R100` + 19 修改，与完成区「修改文件」逐项一致；无 spec/清单/pin/源码/补丁/测试改动。

**快检查重跑（我本机真实输出/退出码）**：`check_archive.py` rc=0；`check_archive.py --self-test` rc=0（15/15 用例）；`check_knowledge_refs.py` rc=0（0 悬空，0 具体运行期引用）；`check_manifests_guard.py` rc=0；`check_dirs.py` rc=0；`check_task_number_refs.py --check` rc=0；`check_milestone_residue.py --check` rc=0；`check_spec_drift.py` rc=0（12 合约/0 错误）；`check_spec_refs.py` rc=0；`check_component_changelog.py` rc=0；`check_private_dirs.py` rc=0；`check_patch_tree.py` rc=0（14 补丁集/555 OK，0 problem）；`--source-state` llvm-project/qemu/embench-iot/picolibc/chipyard(testchipip,rocket-chip)/gem5/linux/musl 全 OK；`make check`（L1）rc=0（repository checks (L1): PASS）。

**证据脚本重跑**：仓库根执行运行期证据目录内 `run.sh`，全量 rc=0、`[SUMMARY] pass=33 fail=0 known_red=0`（默认 17/17 + 注入 16/16）；主工作树直接执行 `run.sh` ⇒ `run.sh: refusing to run in the main worktree (…)`、rc=2（拒绝路径可达）。

**独立反例注入（我自选，非工程师 4 路点位）**：① 删归档索引 `adr-0023-picolibc-upstream.md` 行 ⇒ `run.sh --inject` rc=1、`注入1 还原后 archive-index 断言 -> PASS expected=green; actual=rc=1`；`cp`+md5 还原（`7cbb40c0463b20325a0e27091cc6d899` 前后相等）。② 改坏迁移落点（删 `tdd/README.md` §1.1 的 `CoreMark 自带 CRC` 串）⇒ `run.sh --default` rc=1、`unique rationale migrated … missing=['tdd/README.md:CoreMark 自带 CRC']`；`cp`+md5 还原（`4213243c5c2247a64d91c3701005627e` 前后相等）。还原后全量 `run.sh` rc=0（33/33）。

**内容核验**：7 份归档 blob 与 `$BASE` 逐字节相同（`git hash-object` BASE/HEAD/工作树三者相等）；索引 48 归档 + 23 保留与目录双向一致；判据 C 新增且 A/B 未弱化；独有决策落点齐全（0006/0008 → MEMORY + mirrors；0022 → embench README；0023 → picolibc README 选版口径；0024 → chipyard README 基线策略；0033 → tdd §1.1；0047 → gem5 README 定位与基线），未抄清单基线值（无 40-hex commit/URL）；F-A 活跃文档无悬空直链（仅组件补丁历史注释例外，证据断言已列白名单）；`contract-see/elf/linux-boot` 仅链接路径改、版本不变（0.8.4/0.2.2）；`contract-asm` §8/§11 与 `Toolchain-02 §4.2` 一致、版本仍 0.5.3、变更记录附录合规；`Toolchain-01` blob 未变。

**非阻断 finding**：① 代码/清单注释仍引已归档 ADR（`sdd/flow/fetch.py:366`、`tdd/.manifests.toml:79`、`toolchain/.manifests.toml:94` 的 `ADR-0006 D2`；`sdd/flow/{apply_series,check_patch_tree,manifest_check}.py` 的 `ADR-0024 D1`），属「归档正文/changelog/历史注释不改」的范围外，由证据脚本排除规则放行，建议后续顺手改指 `mirrors.md` 或清单；② `adr-0006/0008` 的 Rationale（否决 22.1.8/v10.2.4 等）随正文归档未迁移，已按用户裁定「正文不改」处置，建议后续把「被否版本理由」并入 `mirrors.md`；③ `mirrors.md`「当前浅取组件」旧基线值未改（范围外，已由完成区记新发现）；④ embench README 既有空引用系 `$BASE` 既有（`git show $BASE:…` 逐字相同），非本任务引入，不阻断；⑤ `contract-elf.md` 无 `**版本**` 行，但改动仅一处链接路径（`git diff` 逐行核对 + 证据脚本 `cur.replace(new, old) == old` 断言 PASS），无语义变化。

**约束核验**：仅改允许清单文件（任务书/ADR 移动/归档索引/MEMORY/AGENTS/Process-03/组件 README/F-A 链接/contract-asm/运行期证据）；未 commit/push；未用 `git checkout/restore/stash` 还原（一律 `cp`+md5）；工作树 `.work`/`.dadao` 为主树软链；临时目录仅任务专属目录。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

**判决**：**Accepted**（交叉复核通过，可提交）。

**关键核验（本机独立重跑）**：`BASE=a078ba98e`（= merge-base）；`git diff --name-status master...HEAD` = 26 = 7 份 `R100` + 19 修改，与完成区「修改文件」逐项一致；7 份归档 blob `git rev-parse $BASE:… == HEAD:… == 工作树 hash-object` 三方逐字节一致；归档索引 README 表（48 归档 + 23 保留）与磁盘 `adr-*.md` 集合**双向**一致（Python 集合比对，非计数）；7 份独有内容落点（picolibc 选版口径 / chipyard lite+工具链隔离 / tdd §1.1 CoreMark CRC / gem5 定位 / embench 上游选择 / MEMORY+mirrors）存在且 `git diff` 新增行无 40-hex commit 抄录；F-A 活跃文档无残留已归档 ADR 直链（grep 排除 archive/changelog/patches/任务书历史后为空）；F-B `contract-asm` §8/§11 改「已实现、默认关闭、四条拒绝规则」+ 变更记录附录，版本仍 0.5.3；`contract-see` 0.8.4、`contract-linux-boot` 0.2.2 仅链接路径改、版本未升；AGENTS/MEMORY/Process-03 规则同步与任务书范围一致且未扩范围。门控：`check_archive.py` rc=0、`check_knowledge_refs.py` rc=0（0 悬空）、`check_manifests_guard.py` rc=0 本机重跑通过。提交号真实：`c3843e731`（engineer WIP，26 文件）、`f6ed3e037`（architect 提交审核），与 reviewer 记录逐字一致。

**非阻断项处置**：reviewer 5 条非阻断 finding 全部认可、属范围外/基线既有，无需本任务处置——① 代码/清单注释仍引已归档 `ADR-0006 D2`/`ADR-0024 D1`（`sdd/flow/*.py`、`*.manifests.toml` 注释），属「归档正文/历史注释不改」且改清单注释违反「清单只写数据」，建议后续任务改指 `mirrors.md`；② `adr-0006/0008` Rationale 随正文归档（用户裁定「正文不改」）；③ `mirrors.md` 旧浅取列表范围外；④ embench 空引用经 `git show $BASE` 逐字核对为基线既有；⑤ `contract-elf` 无版本行、仅链接改。以上均不违反验收标准、未越界、未升版本、未改 pin/源码/补丁/测试。

**文件集对账**：本次仅 `git add .tao/tasks/M24/m24-spec-012-清理模块基线upstream-ADR并归位清单与文档.md`（reviewer 第 1 轮验收记录 + 本交叉复核记录），无漏提/多提/越界。
