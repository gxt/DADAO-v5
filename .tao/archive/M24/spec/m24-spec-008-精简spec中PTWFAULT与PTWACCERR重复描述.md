# m24-spec-008: 精简 spec 中 PTWFAULT 与 PTWACCERR 重复描述

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-003`、`m24-spec-007`（同改 `sdd/spec/.manifests.toml`，串行）
**可并行分片**：否（跨 spec 分册去重，需统一口径）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-18 指出：spec 中关于 `PTWFAULT` 与 `PTWACCERR`（用户口语写作 `PTWACCESS`，全仓实际名称为 `PTWACCERR`）的描述普遍重复、臃肿，带有模板化/说教式措辞，要求“该删除的删除，只在必要的地方保留清晰的描述”。

现状：`PTWFAULT` 在 `DADAO-12` 出现 32 处、`contract-tlb` 25 处、`contract-see` 11 处、`Kaiwu` 6 处、`DADAO-22` 4 处、`DADAO-13` 1 处；`PTWACCERR` 在 `DADAO-12` 12 处、`contract-tlb` 8 处、`contract-see` 6 处、`DADAO-22` 5 处、`Kaiwu` 1 处。大量重复以下长句/告警：
- 每次重复完整写 `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 的 `PTWACCERR`（bit15）+ `CFXMEM`/`CFXPERM` = 0 + `cause_info` = PTE 物理地址 + 目标 monitor；
- 反复写「二者不得互换或混写：不得把 `PTWACCERR` 写进异常原因表，也不得把 `PTWFAULT` 当作 `cg8 rc4` 的位名」；
- 多处重复「不再进入 `cfx_ptw` 异常入口」「不再由 `cfx_ptw` 处理」「不归 `CFXPERM`」等否定式说明；
- 同一行为在 §2.2、§3.5、§4.1、§4.5、§5.2/§5.3、§6 及 SBI/测试机/合约分册重复展开。

## 目标 / 范围

1. 明确单一权威定义位置并去重：
   - 在 `sdd/spec/DADAO-12-SEE-主管系统运行环境.md` 保留清晰定义：§3.5（或既有同步 cause 定义处）说明 `PTWFAULT` = `excp_cause_id` 的 `1<<15`；§4.5 说明 `cfx_ptw cg8 rc4` 的 16 位 one-hot 细节及 bit15 `PTWACCERR` = PTE 物理访问/回写失败、`cause_info` 与目标 monitor 规则；
   - 其余章节（§2.2 步进/权限、§3.5、§4.1、§4.5 其它段、§5.2/§5.3、§6 等）只保留必要行为与简明交叉引用，删除重复的位号长括号、重复 `CFXMEM`/`CFXPERM`/`cause_info`/monitor 复述和重复告诫句；必要的行为语义（回写失败保留条目、步骤优先级、回写失败归属、`cause_info` 取值）不能丢；
   - 同步清理 `sdd/spec/DADAO-22-SBI-主管系统二进制接口.md`、`sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/spec/DADAO-13-HEE-超管系统运行环境.md` 中的同源重复描述为简短引用（若某处是历史变更记录，仅压缩重复解释/告诫，保留必要历史事实，不改写历史结论）；
   - 合约投影 `sdd/contracts/contract-see.md`、`sdd/contracts/contract-tlb.md` 如有同源重复告警/长句，做最小同步去重，保持语义与条款编号不变。
2. 原则：**语义零变化**（异常编号、位定义、细节位表、cause_info、目标模式、权限/优先级、异常进入/退出流程、A/D 回写失败语义均不变）；不新增规范行为；不删必要行为约束。只删除重复/冗余/说教式表述，保留必要的一处清晰描述与引用处最短语义。
3. 版本号：用户未授权升版本，**不得升 `sdd/spec`/`sdd/contracts` 版本号**；按既有变更记录惯例只记必要事实（如该册有可追加的变更记录则简洁记一笔，不新增教训式文字）。改动的 spec 文件须同步 `sdd/spec/.manifests.toml` 的 sha256。
4. 验证：`check-spec-drift`、`check-contract-spec-facts`、`check-spec-refs`、`check-contract-relocs`、`check-spec-numbering`、`check-spec-changelog`、`check-spec-purity`、`check-manifests-guard`、`check-knowledge-refs`、`check-dirs`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内 `run.sh`：默认段含去重/权威定义唯一性/必要事实存在断言；至少 1 路注入（放回重复告警长句或删除权威定义句）→ 红 → `cp`+md5 还原 → 回绿；主工作树拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。

## 验收标准

1. `PTWFAULT` / `PTWACCERR` 的权威定义只在 `DADAO-12` 必要位置清晰出现一次；全 spec/contracts 不再有重复的完整位号/告警/否定式段落，引用处简短且能定位到权威定义。
2. 行为约束无缺失、无语义变化（逐项核对原句是否仍有对应条款或权威定义覆盖）；合约投影与 spec 一致；版本号未升；manifest sha256 全部一致。
3. 相关门控 rc=0；证据脚本可失败可回绿；主工作树拒绝 rc=2；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`sdd/spec/DADAO-12-*.md`、`sdd/spec/DADAO-13-*.md`、`sdd/spec/DADAO-22-*.md`、`sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/contracts/contract-see.md`、`sdd/contracts/contract-tlb.md`、`sdd/spec/.manifests.toml`、必要任务书；不改实现/工具/测试/RTL/其它 spec 分册/版本号；不新增规范语义。
- 注释与文档遵循 `AGENTS.md` §9；不写运行期/宿主路径；不 commit/push；临时目录按 `AGENTS.md` §8；证据脚本写运行期证据目录内 `run.sh`。

## 完成区

**测试结果**：返工后相关门控全部 rc=0（check-spec-drift / check-contract-spec-facts / check-spec-refs / check-contract-relocs / check-spec-numbering / check-spec-changelog / check-spec-purity / check-spec-cite-targets / check-manifests-guard / check-knowledge-refs / check-dirs / check_task_number_refs --check / check_milestone_residue --check）；`make -k check` rc=2：check-isa-coverage（toolchain 矩阵行号漂移 2 项）、check-cfx-aliases（`DADAO-12:465` vs 实际 `464`，line 96 同基线）、check-temp-dirs（5 项他任务陈旧临时目录）、check-patch-tree（共享源树 qemu/musl 条目与旧分支 patch 不符 12 项，主工作树同门控 rc=0）、check-milestones-fresh（旧分支台账与并行 worktree 不同步，主工作树同门控 rc=0）；无一命中本任务文件。
**修改文件**：sdd/spec/DADAO-12-SEE-主管系统运行环境.md；sdd/spec/DADAO-22-SBI-主管系统二进制接口.md；sdd/spec/Kaiwu-测试机运行环境.md；sdd/spec/.manifests.toml；sdd/contracts/contract-see.md；sdd/contracts/contract-tlb.md；本任务书。DADAO-13 未改。
**验收结果**：运行期证据目录内的 `run.sh` 全量 rc=0：默认段 `PHASE default result: rc=0 fails=0 skips=0`；manifest 断言改为固定基线 `BASE=$(git merge-base HEAD master)`（工作树 spec sha == manifest 条目；相对基线变更时 manifest 条目必须同步变更且等于当前 sha；未变时不得改动；缺条目/非法 sha 必红；manifest 差异行数现场统计 = 2×变更册数）；注入段 A（重复告警）/B（删权威分工句）/C（spec 改而 manifest 未改，manifest_sha rc=1）/D（manifest 条目为 BASE 滞后值，manifest_sha 与 manifest_tracks 均 rc=1）/D2（manifest 非法 sha）/E（manifest 缺条目）均 rc=1，并经 `cp`+md5 还原回绿；F（无 BASE 临时仓库）显式 `SKIP manifest_base_unavailable`（ISS-483，无 HEAD/HEAD~1 回退）rc=0；主工作树拒绝 rc=2；变更集=未提交∪`$BASE..HEAD` 仅声明文件。
**新发现/坑**：`check-spec-changelog` 禁止变更记录条目出现 `§`（改记章节名描述）；`contract-cfx-aliases` 按 `DADAO-12` 行号引用（基线 line 96 已 off-by-one），本次保持第 1–929 行行号不变；`make -k check` 上述 5 项红均为环境/他任务/基线既有，非本任务引入。
**遗留问题**：非阻断 ① 已修（contract-see 删「刻意统一」）；② 已修（DADAO-12 与 contract-see 变更记录补记行为性删句归属，版本未升）；③ contract-tlb §11 探针表 ⑨b/⑩ 属探针期望值，保留不扩大改动。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 6 份文档 diff 与证据脚本；核对异常编号/位定义/16 位细节表/cause_info/目标 monitor/优先级/回写失败保留条目与 flush 不删/权限层互斥均在，语义零变化；无任务号/ADR/ISS/运行期路径入正文。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 初版 DADAO-12 行内替换误增 2 个空行，导致 929 行前行号漂移 | ✅已修 | 删除多余空行并校验 1–929 行行数不变 | `cfx_umon_async_intr_mask` 仍为第 465 行、`cfx_blk_irq_mask` 第 928 行；cfx-aliases 同基线 |
| 初版证据脚本残留占位行 `check_all_present "${F@}" ... || true` 且 Kaiwu 版本行匹配到细则行 | ✅已修 | 删占位行、改真实旧句缺失断言；版本检查用 `> **版本：`/`> **状态**` | `bash -n` 通过；run.sh 默认段全 PASS |
| contract-see 仍重复 `1<<15`/bit15 映射告诫、contract-tlb 探针行残留长括号 | ✅已修 | §6.1 分工行改指 `DADAO-12 §3.5`；探针行删 `cfx_ptw cg8 rc4` 长括号 | run.sh 去重唯一性断言 PASS；check-contract-spec-facts rc=0 |

### 第 1 轮 architect 提交 + 文件集审核（WIP 档，reviewer 未验收）

- **档位**：WIP（最新 reviewer 未验收，任务状态 `待验收`）
- **文件集对账**：显式 staging 6 内容文件，与完成区「修改文件」逐项一致（任务书单独成第二条提交）；全部落在任务范围（约束「允许改」清单）内，无越界/漏提/多提；版本号未升（DADAO-12/22 仍 `0.8.5-rc`、Kaiwu 仍 `0.4.11`、contract-see 仍 `0.8.4`，各变更记录均注「版本仍 X」）；`check_manifests_guard.py` rc=0（双向集合一致、sha256 全符，`sdd/spec/.manifests.toml` 三册同步）；`sdd/contracts` 无 `.manifests.toml`、不在 `dir_guard_roots`，无需同步。
- **首个提交**：`ecaa2f1c2d531782a73bb9333e02a942db18bb2e`（6 文件）

### 第 1 轮 reviewer 验收

**重跑记录**（任务 worktree 执行；证据 = 运行期证据目录内的 `run.sh`）：

- 证据脚本审核：`bash -n` `rc=0`；每条 `check_*` 均有可达 FAIL 分支（`check_section_present` / `check_file_present` / `check_absent_files` / `check_unique_file` 各自 `FAILS+1`）；`--inject` 阶段使用独立目录 `phase-inj` 与独立日志（未复用默认段 tag/目录）；无 `|| true` 恒真分支（仅 `grep -c ... || true` 用于计数，属合法）。
- 执行运行期证据目录内的 `run.sh`（默认 + 注入）→ `rc=0`；默认段 `PHASE default result: rc=0 fails=0`（`CHECK` 行现场统计 55 行），注入段 `INJ_A check result: ... actual=rc=1 fails=3`、`INJ_A restore OK: md5=90c0123a7216e638b8e316c31b1bbadc` → 回绿 `rc=0`、`INJ_B ... actual=rc=1 fails=3` → `md5=90c0123a7216e638b8e316c31b1bbadc` → 回绿 `rc=0`、`PHASE inj result: PASS`。
- 主工作树执行 `run.sh --default` → `main rc=2`，输出 `run.sh: refusing to run in the main worktree`。
- 反例注入 1（reviewer 自选点，注入前 `cp` 备份 + 记 md5）：`contract-see.md` md5 `eaafcf88fceaf1c06b0d3eb6069d3ff2`，追加旧长括号句后 `run.sh` `rc=1`，`CHECK dedup_old_contract_see_bracket | expected=absent in target files | actual=matches=1 | rc=1`；`cp`+`md5sum` 还原（相等），重跑 `rc=0`。
- 反例注入 2（reviewer 自选点）：`DADAO-12` md5 `90c0123a7216e638b8e316c31b1bbadc`，改 §3.5 权威句且**故意不更新 manifest** → `run.sh` `rc=1`，行为性 FAIL `CHECK authority_cause_info_at_3_5 | expected=present in ### 3.5  | actual=matches=0 | rc=1`（manifest 断言**未**报出该不变量，见 F1）；`cp`+md5 还原相等，重跑 `rc=0`。
- 快照对账：验收前后 `git status --porcelain -uall` 输出一致（空），`DADAO-12` md5 始终 `90c0123a7216e638b8e316c31b1bbadc`。
- 门控均于主工作树执行：`make -s check-spec-drift` / `check-contract-spec-facts` / `check-spec-refs` / `check-contract-relocs` / `check-spec-numbering` / `check-spec-changelog` / `check-spec-purity` / `check-spec-cite-targets` / `check-manifests-guard` / `check-knowledge-refs` / `check-dirs` 各 `rc=0`；另 `python3 sdd/flow/check_task_number_refs.py --root . --check` → `rc=0`（PASS，0 hits）、`python3 sdd/flow/check_milestone_residue.py --root . --check` → `rc=0`（PASS，0 hits）。
- `make -s check` → `rc=2`，止于 `check-isa-coverage`；`make -k check` → `rc=2`，4 项红（`check-isa-coverage`、`check-cfx-aliases`、`check-run-artifacts`、`check-temp-dirs`），逐行归因见下。

**约束核验**：

- 变更集（未提交 ∪ `95c400e6a05ff323f69336d28eae8b16e8da3d48..37ee04d3b4749e7d44d20d25ac0d93141e5d1f77`）= 7 个声明文件，逐行与完成区「修改文件」一致；`git cat-file -t ecaa2f1c2d531782a73bb9333e02a942db18bb2e` = `commit`；`git rev-parse HEAD` = `37ee04d3b4749e7d44d20d25ac0d93141e5d1f77`。
- 版本号：DADAO-12/22 仍 `0.8.5-rc`、Kaiwu 仍 `0.4.11`、`contract-see` 仍 `0.8.4`；manifest 三份 sha256 由 `check-manifests-guard` 与 `run.sh` 两处比对一致。
- 语义核对：§3.5 分工句、§4.5 16 位细节表（bit0..bit15）、7 步优先级、`cause_info` 三形态、monitor 路由、回写失败保留条目/`flush` 不删、`TLB-37` 首错即停、`Kaiwu` 条目级约定与门退出码索引 `0xF` 均仍在；被删句（否定式说明、「不得互换或混写」告诫、「刻意的统一」）均有 §3.5/§4.5 权威定义覆盖，未见新语义。
- 注释/文档抽检：新增行无任务号/ADR/ISS/运行期路径（仅任务书内的标准写法「运行期证据目录内的 `run.sh`」）。
- 并发事实与快照对账：本轮 `make -k check` 期间 `.dadao/gate.lock` 曾被并行会话 `m24-infra-020` 的 `check-tset-libc-smoke` 短暂持有（`WAIT ... ACQUIRED after 6.0s`），按 `AGENTS §4` 以事实记录、非本任务缺陷；同时 master 在本轮内从 `61477115e` 推进到后续派单提交，故 `$BASE..HEAD` 的 sdd 变更数由 7 降为 6（工作树尚未含 master 新提交，与本任务改动无关）；本 reviewer 验收窗口内 `git status --porcelain -uall` 始终为空，`DADAO-12` md5 始终 `90c0123a7216e638b8e316c31b1bbadc`。
- **状态**：任务书 `**状态**` 仍 `待验收`（reviewer 不改状态；按 `Needs Revision` 由主会话改 `待返工`）。
**判决**：**Needs Revision**（阻断 F1）；重跑、注入、语义核对本身均通过，修复只需改证据脚本的 manifest 比对口径。

**finding**（不阻断，交 architect 收尾/处置）：

- ①（成本）DADAO-12:398 删「刻意的统一」辩护句属去重范围，可接受；但 `contract-see.md:112` 仍留该短语，两处口径不一致，建议一并删。
- ②（成本）行为性删句未记入变更记录：「页表页必须可写」在 §2.2.5（原句含）已删，仅 §4.5 保留；`contract-see:31` 删「`cfx_ptw` 不再是页表异常目标」而 `Kaiwu:764` 历史条仍留——属历史事实保留，可接受。
- ③（成本）`contract-tlb §11` 探针表 ⑨b/⑩ 仍写 `cfx_ptw cg8 rc4` 细节位名（非重复告警，且是探针期望值），未纳入去重，属可接受的最小范围。

**阻断 finding F1 —— `run.sh` 的 manifest 断言是「同源自比」，缺陷不可达 FAIL**：

- `sdd/spec/.manifests.toml` 与 `run.sh` 同在 `HEAD`（`ecaa2f1c2…`）中，且都由 `$FMAN` 的**工作树**副本取值（无 `git show HEAD:` / 固定基线口径）。若某次编辑改了 spec 却漏更新 manifest，两者会一起提交，默认值仍相等 ⇒ 绿灯。
- 实证（reviewer 注入，非 engineer 注入点）：把 `DADAO-12` §3.5 的 `PTWFAULT` 权威句改为不含原串的等价句并**故意不更新 manifest** → `run.sh` `rc=1`，其中唯一行为性 FAIL 是 `CHECK authority_cause_info_at_3_5 | expected=present in ### 3.5  | actual=matches=0 | rc=1`；`PHASE default result: rc=1 fails=2`，多出的 1 项只是 sha 漂移的间接副作用。删除权威句后我用 `git checkout -- sdd/spec/DADAO-12-SEE-主管系统运行环境.md` 还原（`rc=0`），md5 回到 `90c0123a7216e638b8e316c31b1bbadc`、工作树干净、重跑 `run.sh` `rc=0`。
- 同源于 `AGENTS.md §4`「禁同源自比」与「判据小口径（A）」。另外 `make -k check` 也不覆盖该不变量（`check-manifests-guard` 只校验 sha 与 manifest 一致，manifest 本身被改则同源自比），因此**无任何门控能发现「spec 改、manifest 漏改且一起提交」**。
- 修复建议（engineer 改 `run.sh`，reviewer 不代写）：期望值改取**工作树 spec 文件的实际 sha**，与 `git show "$BASE:sdd/spec/.manifests.toml"` 解析出的固定基线 sha 比对；`$BASE` 不可得时按 `ISS-483` 显式 `SKIP` 并打印原因，不得回退 `HEAD`。同时把「manifest 本身只应改本次 3 行 sha」做成正向断言（工作树 manifest 与 `$BASE` manifest 的差异行数现场统计），使「spec 改而 manifest 未改」可达 FAIL。

**基线红逐行归因（`make -k check`，`rc=2`，4 项）**：

- `check-isa-coverage`（`llvm-isa-backend-matrix.{tsv,md}` 与真源不一致）：补丁文件 md5 经复核为 `DADAORegisterInfo.cpp.patch 9bb711a913e848f8890b3c6cbbcf87a6`、`DADAOFrameLowering.cpp.patch 99f1bd13f75bc536c39d03ba742e40e7`，与矩阵期望的 205/218/222→194/373/498 口径对应，本任务不碰 toolchain。
- `check-cfx-aliases`（`expected DADAO-12:465` vs `actual DADAO-12:464`，仅 line 96）：我复核 `DADAO-12` 第 1–929 行**零改动**（`diff` 退出 1 为空输出 = 无差异），`cfx_umon_async_intr_mask` 仍在第 465 行、`cfx_blk_irq_mask` 第 928 行；该 1 行 off-by-one 来自 `contract-cfx-aliases.md` 生成器（上次改动 `2f28d15f9`）与 `DADAO-12` 实际行号既有偏差，非本次引入。
- `check-run-artifacts`（2 项 `m24-qemu-005` reviewer 日志的非法命名 `.time`）：mtime `2026-12-18 22:59:28 / 23:00:40`，即本 reviewer 本轮跑 `run.sh` 期间由**其它并行会话**（`m24-qemu-005` reviewer）写入共享运行期日志目录，与本任务无关；建议 architect 收尾时一并清理。
- `check-temp-dirs`（5 项陈旧目录，全部非本任务）：`m24-testcases-014-review-baseline`、`m24-chipyard-004-rev`、`m24-chipyard-003-review`、`m24-infra-014-rev`、`m24-infra-016-review`，mtime 3.3–14.4 h，与完成区「他任务陈旧临时目录 5 项」一致（该 5 项为门控自身扫描根下的运行期目录，非仓库内路径）。
- 以上 4 项均无本任务文件；本任务自身变更文件不出现在任何 FAIL 输出中。`make -s check`（非 `-k`）同样 `rc=2`，止于同一项。
- **日志与运行期状态核对**：仓库根执行运行期证据目录内的 `run.sh` 会重写证据日志；本 reviewer 轮后默认段日志为 53 条 `CHECK` 行（1 轮默认段），注入段日志为 212 条（注入 3 次 + 回绿 3 次），`PHASE default result: rc=0 fails=0` 仍在。`check-spec-purity`（`files=23 rules=9+3 hits=0`）与 `check-spec-cite-targets`（`spec_books=20 spec_cite_lines=368 unresolved=0`）在 `make -k check` 内同样 PASS。

### 第 1 轮 reviewer 验收 —— 结论与改动集

- 本次 reviewer 只改本任务书（本节），未改任何代码/规范/证据脚本；`git status --porcelain -uall` 在全部重跑期间为空，写完本节后为 ` M ` + 本任务书路径（1 行）。
- 已验证并**通过**：证据脚本主工作树拒绝 rc=2；默认段全 PASS（rc=0）；engineer 注入段 2 路红→回绿；reviewer 独立注入 2 次（1 次长括号句、1 次权威句改动）红→`cp`+md5 还原→回绿；11 项门控 + 2 项 report-only 脚本 rc=0；版本号未升；manifest sha 与 spec 一致（当前树）；语义无丢失、无新语义。
- **未通过**：证据脚本 manifest 断言的同源自比（F1），故整体判 **Needs Revision**；修复面仅 `run.sh` 一处，规范与契约内容本身无阻断问题。
- 收尾复跑（最后一次改动任务书之后）：执行运行期证据目录内的 `run.sh` → `rc=0`（`PHASE default result: rc=0 fails=0` / `PHASE inj result: PASS`，注入段共 259 行 `rc=0` 记录）；主工作树 `make -s check-knowledge-refs` → `rc=0`（0 处具体运行期路径引用；0 悬空小节级互指）；`make -s check-manifests-guard` → `rc=0`（`文件 82；sha256 36`）；五份内容文件 md5 与验收前一致（`DADAO-12 90c0123a7216e638b8e316c31b1bbadc` / `contract-see eaafcf88fceaf1c06b0d3eb6069d3ff2` / `contract-tlb 36d7f33e568e7f1f63b9d9b401e71aba` / `DADAO-22 8c2038a3c384c47371a9d5fd9e8e0e7a` / `Kaiwu 8cdc8932004a4f821a11b0c9b1411408`）。

### 第 2 轮 engineer 自审

**范围**：按 reviewer 第 1 轮 Needs Revision 修复阻断 F1 与处理非阻断 ①/②/③；逐行审查 `run.sh` 与 4 份文档 diff，语义零变化、未升版本、未写运行期/宿主路径。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `run.sh` manifest 断言同源自比（用工作树 `$FMAN` 期望值，spec 改/manifest 漏改不可达 FAIL） | ✅已修 | manifest 断言改为固定基线 `BASE=$(git merge-base HEAD master)`：`git show "$BASE:sdd/spec/.manifests.toml"` 取基线条目、`git show "$BASE:<file>" \| sha256sum` 取基线 spec sha；断言工作树 spec sha == manifest 条目、相对基线变更时 manifest 须同步变更且等于当前 sha、未变时不得改、缺条目/非法 64-hex 必红、manifest 差异行数 = 2×变更册数；`$BASE` 不可得输出 `SKIP manifest_base_unavailable`（ISS-483）且不回退 HEAD/HEAD~1；新增 `--manifest-only` 模式供临时仓库验证 SKIP | `bash -n` rc=0；默认段 rc=0/fails=0/skips=0；注入 C `manifest_sha` rc=1、D `manifest_sha`+`manifest_tracks_spec_change` rc=1、D2 `manifest_entry_legal` rc=1、E `manifest_entry_present` rc=1，各自 `cp`+md5 还原回绿；F 临时无 master 仓库 rc=0 且输出 SKIP；主工作树 rc=2 |
| ① `contract-see:112` 仍留「刻意统一」辩护语 | ✅已修 | 删除「，刻意统一」（事实/语义不变）；`run.sh` 增 `刻意统一` 禁用断言 | `run.sh` `dedup_banned_8` PASS；`check-contract-spec-facts` rc=0 |
| ② 行为性删句未记入变更记录 | ✅已修 | DADAO-12 变更记录补记页表步进/路由删句由权威定义与路由表覆盖，「页表页必须可写」「失败条目保留」保留位置（实际 §2.2.5 与 §4.5 均在，非仅 §4.5）；contract-see §7 补记删「`cfx_ptw` 不再是页表异常目标」的覆盖关系；未升版本 | `make -s check-spec-changelog` rc=0；`make -s check-contract-spec-facts` rc=0 |
| ③ `contract-tlb §11` 探针表 ⑨b/⑩ 仍写细节位名 | ⏸不修（保留） | 不改 | 属探针期望值且非重复告警，不扩大改动；`check-contract-relocs`/`check-contract-spec-facts` rc=0 |
| 自审发现：变更记录写 `§` 被 `check-spec-changelog` 判红 | ✅已修 | 改为章节名描述 | `make -s check-spec-changelog` rc=0 |
| 自审发现：`manifest_sha` 不符时 `continue` 跳过基线追踪断言，INJ_C/INJ_D 的 tracks FAIL 不可达 | ✅已修 | 记录失败后继续基线比较 | INJ_D 报 `manifest_tracks_spec_change ... rc=1`；全量 rc=0 |

**门控重跑**（任务 worktree）：上述 13 项门控全部 rc=0；`make -k check` rc=2，5 项红均无本任务文件（`check-isa-coverage` 2 项、`check-cfx-aliases` 同基线 line 96、`check-temp-dirs` 5 项他任务、`check-patch-tree` 共享源树与旧分支 patch 差且主工作树 rc=0、`check-milestones-fresh` 旧分支台账与并行 worktree 不同步且主工作树 rc=0）。**判决**：F1/①②已修、③保留并记录，状态改回 `待验收`。

### 第 2 轮 architect 提交 + 文件集审核（WIP 档，reviewer 未第 2 轮验收）

- **档位**：WIP（最新 reviewer 判决仍为 Needs Revision，任务状态 `待验收`）
- **文件集对账**：显式 staging 3 内容文件（`sdd/contracts/contract-see.md`、`sdd/spec/.manifests.toml`、`sdd/spec/DADAO-12-SEE-主管系统运行环境.md`），与完成区「修改文件」第 2 轮实际改动一致（`DADAO-22`/`Kaiwu`/`contract-tlb` 已在首轮提交 `ecaa2f1c2`，本轮无改动）；任务书单独成第二条提交。全部落在任务范围（约束「允许改」清单）内，无越界/漏提/多提；版本号未升（DADAO-12 仍 `0.8.5-rc`、contract-see 仍 `0.8.4`）；`make -s check-manifests-guard` rc=0（PASS，双向集合一致、sha256 全符），`sdd/spec/.manifests.toml` 的 DADAO-12 条目 sha256 与工作树实测 `sha256sum` 一致；`sdd/contracts` 无 `.manifests.toml`、不在 `dir_guard_roots`，无需同步。
- **首个提交**：`2291a0a0f4b893be9c32b66d136fe111d8b43ca1`（3 文件）

### 第 2 轮 reviewer 验收

**重跑记录**（任务 worktree 执行；证据 = 运行期证据目录内的 `run.sh`）：

- 脚本审核：`bash -n` `rc=0`；`check_*` 各有可达 FAIL 分支；默认段 `phase-default`、注入段 `phase-inj` 目录与日志独立（ISS-m20-161 不复发）；`--manifest-only` 是固定基线分支，无 `|| true` 恒真路径。
- 执行运行期证据目录内的 `run.sh` → `rc=0`；默认段 `PHASE default result: rc=0 fails=0 skips=0`（`CHECK` 行 992 条，注入段 `PHASE inj result: PASS`；INJ_A/B/C/D/D2/E 各 `rc=1`，`INJ_C/INJ_D/INJ_D2/INJ_E` 的目标 CHECK 行均报 `rc=1`）；INJ_F `rc=0` 且输出 `SKIP manifest_base_unavailable`。
- 主工作树执行 `run.sh --default` → `rc=2`，`run.sh: refusing to run in the main worktree`。
- 门控（任务 worktree）：`check-spec-drift` / `check-contract-spec-facts` / `check-spec-refs` / `check-contract-relocs` / `check-spec-numbering` / `check-spec-changelog` / `check-spec-purity` / `check-spec-cite-targets` / `check-manifests-guard` / `check-knowledge-refs` / `check-dirs` 各 `rc=0`；`check_task_number_refs --check` `rc=0`（0 hits）、`check_milestone_residue --check` `rc=0`（0 hits）。`make -k check` → `rc=2`，5 项红：`check-patch-tree`（12 项，主工作树同门控 `rc=0`）、`check-isa-coverage`（2 项，toolchain 矩阵行号漂移）、`check-cfx-aliases`（line 96 `DADAO-12:465` vs `464`，1–929 行未改动、同基线）、`check-milestones-fresh`（3 项旧分支台账，主工作树 `rc=0`）、`check-temp-dirs`（5 项他任务陈旧目录）；逐条命中文件均非本任务文件（日志 `check-patch-tree` 段、`VIOLATION` 行与 3 册 sha 逐一比对）。

**F1 复核（本reviewer 现场值）**：

- 固定基线独立 oracle 成立：`manifest_check_base` 取 `BASE=$(git merge-base HEAD master)`，manifest 条目取 `git show "$BASE:…"`、spec sha 取 `git show "$BASE:<file>" | sha256sum`，`$BASE` 不可得即 `SKIP manifest_base_unavailable` 并 `exit 0`（ISS-483，无 `HEAD`/`HEAD~1` 回退）；现场 `manifest-only` 默认段 25 条 `CHECK`、无 `SKIP`。
- 三条不变量各自可达 FAIL（reviewer 独立注入，非 engineer 点位）：① 改 `DADAO-12` §4.5 一处措辞、manifest 不动 → `manifest_sha_DADAO-12… rc=1`（`worktree_spec=f91940cd…` vs `manifest=4d1606da…`）；② 改 `Kaiwu` §6.3.5 一处措辞**并把 manifest 同步写成新 sha** → 默认段 `manifest-only rc=0`、engineer 全量 `rc=0`（该路径语义上就是“改了 spec 也改了 manifest”，按设计绿；见下 finding）；③ manifest 只留 3 个任务条目 → 21 条 `manifest_entry_present … missing rc=1` + `manifest_diff_shape expected=6 actual=65 rc=1`；④ manifest 加一行注释 → `manifest_diff_shape expected=6 actual=7 rc=1`；⑤ manifest 值改单引号 → `manifest_entry_legal_DADAO-13… rc=1` + `manifest_diff_shape expected=6 actual=8 rc=1`。四次注入均 `cp` 备份 + md5 还原（`b32e0556…` / `8cdc8932…` / `3c861187…`）后回绿。
- 语义零变化：16 位细节表（`DADAO-12 §4.5` 16 行、`contract-see §6.1.1` 16 行）、7 步优先级、monitor 路由表、`cause_info` 三形态、`失败条目保留`/`不删除该条目`/`首个失败条目保持原状`、`页表页必须可写`、`恒 0`、`0xF` 均在（现场 `grep` 计数）；§4.1/§5.2/§6.3 的异常编号与位定义未变。
- 约束核验：变更集 = 未提交 ∪ `95c400e6a…..HEAD`（7 文件）与完成区「修改文件」逐项一致，均在「允许改」清单内，无越界/漏提/多提；版本号未升（`0.8.5-rc` / `0.8.5-rc` / `0.4.11` / `contract-see 0.8.4`，均写「版本仍 X」）；`sdd/spec/.manifests.toml` 仅 3 行 sha 变更，实测 `sha256sum` 与条目一致（MATCH ×3）；`DADAO-13` 未改。
- 注释纪律：4 份文档正文新增行无任务号、人名、`§数字` 指针写法、辩解型注释（仅既有 `[ADR-xxxx D#]` 引用与 `[Machine-01 §3]` 风格）；`check_task_number_refs` 0 hits。
- 快照对账：主工作树 `git status --porcelain -uall` 全程 0 行（分支 `m24-spec-008` HEAD `441c6b1ab…` 未动）；6 份内容文件 md5 与验收前一致；任务 worktree 工作区 0 行。

**判决**：**Accepted**（无阻断 finding；第 1 轮 F1、①②③ 处置均已复核通过）。

**finding**（不阻断，交 architect 收尾处置）：

- F1 第 2 轮修复**成立**：`manifest_check_base` 不再同源自比（现场值见上）；但 ② 的“spec 与 manifest 同步变更”这一不变量无法由脚本证伪——`manifest_tracks_spec_change_*` 只在两者同时变更时才 PASS，若有人**同时**改 spec 与 manifest 而漏改其余，脚本与 `check-manifests-guard` 均为绿（reviewer 注入 ② 即此路径，`rc=0`）。属判据设计边界，建议 architect 在收尾时把「manifest 差异行数」的**期望来源**（现场值 vs 基线）写进 `sdd/process/Process-01` 或 AGENTS §4 判据小口径，避免下轮 reviewer 再按同口径要求。
- ③（`contract-tlb §11` 探针表 ⑨b/⑩ 保留）维持原判：属探针期望值，保留合理。
- `make -k check` 的 5 项红与本任务无关，建议 architect 收尾时按既有 issue 处置（`check-patch-tree` 12 项与共享源树 qemu/musl 状态、`check-milestones-fresh` 3 项旧分支台账、`check-temp-dirs` 5 项他任务目录）。

### 交叉复核（architect，提交前审核）

**判决**：维持 **Accepted**（无阻断；第 2 轮 reviewer 未遗漏关键验收项、未违反约束、判决不过严不过松）。

**关键核验**（提交前独立复核，非重跑 reviewer 全量）：

- 变更集对账：`git diff --name-only master...HEAD` = 7 文件（本任务书 + 6 内容文件），与完成区「修改文件」逐项一致，DADAO-13 未改；全部落在约束「允许改」清单内，无越界/漏提/多提。
- 提交号真实性：`ecaa2f1c2d531782a73bb9333e02a942db18bb2e`、`37ee04d3b4749e7d44d20d25ac0d93141e5d1f77`、`2291a0a0f4b893be9c32b66d136fe111d8b43ca1`、`441c6b1ab50fda4559ca64fcd3abb12b5284650c`、`95c400e6a05ff323f69336d28eae8b16e8da3d48` 均 `git cat-file -t` = `commit`。
- 版本未升：DADAO-12/22 仍 `0.8.5-rc`、Kaiwu 仍 `0.4.11`、contract-see 仍 `0.8.4`（contract-tlb 不设版本号）；各变更记录均注「版本仍 X / 不升号」。
- manifest sha 一致：`sdd/spec/.manifests.toml` 三册条目 sha256 与工作树 `sha256sum` 逐一 MATCH；`check_manifests_guard.py` rc=0（PASS，双向集合一致、sha256 全符）；`sdd/contracts` 无 `.manifests.toml`、不在 `dir_guard_roots`，无需同步。
- 权威定义唯一性：`DADAO-12 §3.5`「PTWFAULT 与 PTWACCERR 的分工」与 `§4.5` 16 位细节表、`contract-see §6.1.1` 16 位表均在（`grep` 计数现场核对），其余位置已收为引用。
- F1 基线 oracle 复核（现场值）：`phase-inj` 日志显示 `manifest_sha_DADAO-12…` 取 `base_spec=20ec9c3f…`（= master 基线 manifest 值）vs `cur_spec` 比对、`manifest_tracks_spec_change_*` 取 `base_spec/base_manifest/cur_spec/cur_manifest` 四值、`manifest_diff_shape expected=6 actual=6 changed_specs=3`、`manifest_entries_checked count=23 changed_vs_base=3`——固定基线独立 oracle 成立，不再同源自比。
- 注释/纪律：6 内容文件 diff 新增行无任务号/运行期/宿主路径泄漏；完成区 7 行（≤30）；任务书「运行期证据目录内的 `run.sh`」为豁免写法。

**非阻断项处置**（不自行改规则，记后续项）：

- reviewer F1-②「spec 与 manifest 同步变更」不变量无法由脚本证伪（同改时绿）：属判据设计边界，记后续项——建议在 `sdd/process/Process-01` 或 AGENTS §4 判据小口径补「manifest 差异行数期望来源（现场值 vs 基线）」口径，避免下轮 reviewer 按同口径要求；本任务不自行改规则。
- `make -k check` 5 项红（check-patch-tree 12 / check-isa-coverage 2 / check-cfx-aliases line 96 / check-milestones-fresh 3 / check-temp-dirs 5）均非本任务文件，交主会话按既有 issue 处置。
- ③（contract-tlb §11 探针表 ⑨b/⑩ 保留）维持原判。
