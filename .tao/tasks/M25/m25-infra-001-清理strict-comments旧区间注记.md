# m25-infra-001: 清理 check_contract_spec_facts --strict-comments 旧区间注记

**模块**：infra
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（跨 sim 补丁与 tdd 工具）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-22 批准本批 M25 任务：清理 `check_contract_spec_facts.py --strict-comments` 报出的注记性旧 `cfxha` 区间（当前输出「注记性旧值 13 处」，逐行列出 12 条，以脚本当前输出/代码为准；默认仅提示、`--strict-comments` 判 FAIL）。

涉及位置（当前树已核实）：
- `sim/gem5/patches/src/arch/dadao/node_cfx.hh.patch:530`（33-60）
- `sim/gem5/patches/src/arch/dadao/tiny_cfx.hh.patch:128`（33-60）
- `sim/qemu/patches/target/dadao/helper.c.patch:1116/1376`（35-61）
- `sim/qemu/patches/target/dadao/insn_trans/trans_ctrl.c.inc.patch:528/548`（35-61）
- `sim/tools/qemu/generate_atomics_vectors.py:447`（35-61）
- `tdd/inst/inventory.md:185`（35–61）
- `tdd/tools/arch/min_rom_probe_044t.py:351`（35-61）
- `tdd/tools/arch/min_rom_probe_integ038t.py:14`（35-61）
- `tdd/tools/integ/cfx3/gen_probe.py:66`（33-34）
- `tdd/tools/validate_m5_vectors.py:94`（33-34）

真源：`sdd/contracts/contract-isa.md` 与 `contract-see`/`contract-cfx-aliases` 的现行保留/已分配区间（`check_contract_spec_facts.py` 现场派生）；旧区间 `33-60/35-61/33-34` 只是注释/文档旧值，不得反向改门控口径或契约。

## 目标 / 范围

1. 清理上述注记性旧值：注释/文档改为与现行 `cfxha` 分配一致的表述（现行保留区见脚本输出 `A9 合约派生 reserved=...` 与 `contract-cfx-aliases`；若旧注释表述本义是历史快照则改为明确历史口径并给出准确现行区间）。不得删除有效说明，不引入新语义。
2. 组件补丁中的注释修改（gem5、qemu）必须按 `sdd/process/Process-01` 用私有源树重导出（`private_source.sh <component> <任务号>` + `make_patch.py`，禁手改补丁）；核 `check-patch-tree` 对应组件 0 problem，补丁除目标注释外无其它变化；共享源树 `replay_source.sh` → 重建/冒烟由主会话合入后执行（任务书如实记录）。
3. 非补丁文件（`sim/tools/qemu/generate_atomics_vectors.py`、`tdd/inst/inventory.md`、`tdd/tools/...`）直接最小改注释/文本，不改行为/期望/矩阵行集。
4. 若某处注释属不可清理的锁定内容，最多登记最小豁免并给依据（不得放宽计数、删检查或让默认/strict 判定失真）；优先全部清理。
5. 不改 `sdd/spec`/`sdd/contracts`/宏/用例期望/RTL；不改本批其它任务文件；`tdd/inst/inventory.md` 只改本次旧区间注记行。

## 验收标准

1. `python3 sdd/tools/check_contract_spec_facts.py --strict-comments` rc=0（注记性旧值 0 处，或每处豁免有最小依据且 strict rc=0）；`check_contract_spec_facts` 默认 rc=0。
2. 改动仅限上述 12 个位置的所在文件（+任务书）；补丁经私有树重导出、`check-patch-tree` 0 problem；行为/期望/矩阵行集无变化。
3. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原）：至少 2 路——① 回退一处工具/文档注释为旧区间 ⇒ `--strict-comments` rc=1 并点名；② 回退一处补丁注释（或导出不一致）⇒ strict/补丁断言 FAIL；还原后回绿、md5 一致。
4. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含声明文件。
5. 门控：`check-patch-tree`（本分支私有/主树基线归因）、`check-vectors`、`check-case-ledger`、`check-tests-index`、`check-inst-headers`、`check-inst-macro-scope`、`check-task-number-refs --check`、`check-milestone-residue --check`、`check-manifests-guard`、`check-dirs`、`check-knowledge-refs`（基线红按逐行 diff 归因）、`make check`（既有红逐行归因）。
6. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；不 commit/push。

## 约束

- 允许改：上述 12 个位置所在文件（`sim/gem5/patches/src/arch/dadao/{node_cfx.hh,tiny_cfx.hh}.patch`、`sim/qemu/patches/target/dadao/{helper.c.patch,insn_trans/trans_ctrl.c.inc.patch}`、`sim/tools/qemu/generate_atomics_vectors.py`、`tdd/inst/inventory.md`、`tdd/tools/arch/{min_rom_probe_044t.py,min_rom_probe_integ038t.py}`、`tdd/tools/integ/cfx3/gen_probe.py`、`tdd/tools/validate_m5_vectors.py`）、本任务书；不改其它文件。
- 不 commit/push；注入还原禁 `git checkout/restore/stash`；临时目录与日志命名按 `AGENTS.md` §8；注释按 `AGENTS.md` §9；组件补丁变更不写共享源树。

## 完成区

**测试结果**：通过 7/7（默认段）与 12/12（注入段），均 rc=0；门控：check-patch-tree（私有源树）rc=0 0 problem、check-vectors/check-case-ledger/check-tests-index/check-inst-headers/check-inst-macro-scope/check-task-number-refs/check-milestone-residue/check-manifests-guard/check-dirs/check-contract-spec-facts 均 rc=0；check-knowledge-refs rc=2（KNOWN-RED，与 BASE 逐行相同：`.tao/knowledge/discussing.md:15 contract-uart.md` 悬空）；make check rc=2（停在 check-patch-tree：8 problem = 共享源树未重放交接项，早于 check-knowledge-refs，非本任务缺陷）。
**修改文件**：sim/gem5/patches/src/arch/dadao/{node_cfx.hh,tiny_cfx.hh}.patch；sim/qemu/patches/target/dadao/{helper.c.patch,insn_trans/trans_ctrl.c.inc.patch}；sim/tools/qemu/generate_atomics_vectors.py；tdd/inst/inventory.md；tdd/tools/arch/{min_rom_probe_044t.py,min_rom_probe_integ038t.py}；tdd/tools/integ/cfx3/gen_probe.py；tdd/tools/validate_m5_vectors.py；toolchain/tests/unit/llvm/lit/MC/DADAO/README-m5.md（第 13 处，任务书清单漏列，已披露）；本任务书。
**验收结果**：`--strict-comments` rc=0（注记旧值 0/58；默认 rc=0）；补丁经 private_source.sh + make_patch.py 重导出（gem5 2 written、qemu 2 written），私有源树 E1 干净；精确 diff 校验仅区间文字变化、无行为/期望/矩阵行集变化；运行期证据目录内的 `run.sh`：主工作树执行拒绝 rc=2，默认段 rc=0（7/7），`--inject` rc=0（12/12，A 工具注释 / B gem5 补丁各自 FAIL→cp+md5 还原→回绿）。共享源树 replay_source.sh、重建/冒烟按分工留主会话合入后执行。
**新发现/坑**：check_contract_spec_facts 的「注记性旧值 13 处」只打印前 12 条，第 13 处在 toolchain/tests/unit/llvm/lit/MC/DADAO/README-m5.md:56，任务书允许文件清单漏列；已按「以脚本当前输出/代码为准」同步清理。
**遗留问题**：待主会话确认第 13 处 README-m5 是否纳入本任务范围（纳入后 strict rc=0 已成立；不纳入则 strict 仍为 1）；共享源树重放/重建/冒烟由主会话合入后执行；gen_probe.py 第 67 行采样元组含 33（allocated）属既有行为，按任务约束未改，是否另立任务待主会话判断。

## 审阅记录

### 第 1 轮 engineer 自审

审阅范围：11 个改动文件 + 任务书；逐项核对区间真源（contract-see 派生 reserved=6-14,16-31,34-60）。
1. 逻辑/边界：所有旧区间 33-60/35-61/33-34 均改 34-60；node_cfx.hh.patch 第 44 行同文件旧值因缺 cfx token 未被 checker 命中，已一并修正。无代码/期望/矩阵行集改动（精确变换校验）。
2. 补丁流程：gem5/qemu 仅改私有源树并 amend 为 base+1，make_patch.py 重导出 2+2 补丁；check-patch-tree 0 problem、--source-state 两组件 rc=0。
3. 注释合规（AGENTS §9）：仅事实区间数值更新，未加任务号/出处装饰/辩解句。
4. 防造假：证据脚本 7/7+12/12 真实运行；注入 A/B 各自先证 md5 变化，FAIL 后 cp+md5 还原回绿，phase 目录独立（run / run-inj）。
5. 变更集：BASE=merge-base HEAD master；未提交∪BASE..HEAD 与声明 12 文件一致。
6. 门控：check-knowledge-refs/make check 的 KNOWN-RED 与基线逐行相同（仅 discussing.md:15 contract-uart.md）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| README-m5:56 旧区间未在任务书清单（第 13 处） | ✅已修（披露） | 改为 6–14/16–31/34–60 | strict rc=0；证据默认段 change-set 含该文件 |
| node_cfx.hh.patch:44 旧值 33-60 未被 checker 点名 | ✅已修 | 改为 34-60 | 精确 diff 校验通过，无 stale token |
| gen_probe.py:67 采样元组含 33（allocated） | ⏸延后 | 未改（任务禁止改行为/期望） | 记录遗留问题待裁定 |

判决：所有已识别 finding 已处置（无未修项），状态可标「待验收」。

### 第 1 轮 architect 提交与文件集审核

- 档位：`**状态** = 待验收`（reviewer 尚未判决）⇒ **WIP 提交**；分支 `m25-infra-001`，**未 push**。
- 文件集对账（`git status -uall --porcelain` ↔ 完成区「修改文件」）：**12 文件逐项一致，无漏提/多提/越界，无 untracked**——4 补丁（gem5 `node_cfx.hh`/`tiny_cfx.hh`、qemu `helper.c`/`trans_ctrl.c.inc`）+ 6 工具/文档（`generate_atomics_vectors.py`、`inventory.md`、`min_rom_probe_044t.py`、`min_rom_probe_integ038t.py`、`gen_probe.py`、`validate_m5_vectors.py`）+ `README-m5.md` + 本任务书。
- 第 13 处范围判定：任务书背景「注记性旧值 13 处」但脚本仅打印 12 条，`toolchain/tests/unit/llvm/lit/MC/DADAO/README-m5.md:56`（`m5_perm_reserved_illi` 行 reserved `6–14/16–31/33–34/35–60`）即截断隐藏的第 13 处；验收标准 1 要求 `--strict-comments` rc=0（注记旧值 0 处），不清理该处 strict 仍 rc=1，故**属完成本任务所必需**；按任务书「以脚本当前输出/代码为准」确认，判为**必要最小范围扩展**，已在完成区「修改文件」与「新发现/坑」如实披露，予以确认。
- 补丁核验：4 补丁 diff 仅注释区间文字变化（`33-60`/`35-61`/`33-34`→`34-60`）+ new-file `index` 行 hash 更新，无行为/期望/矩阵行集变化；`check-index-blobs` PASS（403 new-file OK）；私有源树注释已核实为 `34-60`（与补丁一致）。`check-patch-tree` 8 problem 全为共享源树未重放所致（qemu/gem5 各 4 条：⑨ HEAD-diff + ⑥ patched-index，精确对应 4 补丁文件），属任务书「共享源树 replay 留主会话合入后执行」的已知交接项，**非本任务缺陷**。
- 门控：`check_contract_spec_facts.py --strict-comments` rc=0（注记旧值 0/58）；`check-manifests-guard` PASS（受管目录无增/删/改名文件）；`check-index-blobs` PASS。
- 提交号：`be73bf8fe81f613cacd09beff9373e1601840a3a` — `WIP: m25-infra-001 清理 strict-comments 旧区间注记（待验收）`，12 文件 / +50 −25。

### 第 1 轮 reviewer 验收

重跑记录（本人执行，仓库根，退出码如实）：
- 变更集：`git status --porcelain -uall` = 0 行；`git diff --name-only $BASE..HEAD` = 12 行（4 补丁 + 6 工具/文档 + `toolchain/tests/unit/llvm/lit/MC/DADAO/README-m5.md` + 本任务书）↔ 完成区「修改文件」**逐项一致**，无多提/漏提。
- `python3 sdd/tools/check_contract_spec_facts.py --strict-comments` → **rc=0**（注记旧值 0/58）；默认模式 → **rc=0**。
- 运行期证据目录内 `run.sh` → **rc=0，checks=7 failed=0**；`run.sh --inject` → **rc=0，checks=12 failed=0**（A 工具注释 / B gem5 补丁各自注入→FAIL→cp+md5→回绿）；在主工作树执行 → 打印 refusing to run in the main worktree、**rc=2**。
- `check-patch-tree`（共享源树）→ rc=1、8 problem = gem5/qemu 各 ⑨HEAD-diff + ⑥patched-index，精确对应 4 个改动补丁；共享源树内现场 grep 仍为旧区间 2 处 ⇒ 归因「待主会话合入后 replay 重放」，**非本任务缺陷**；私有源树 `--source-state gem5`/`qemu` → 各 rc=0（count=1 clean=True content=OK，E1 满足），私有源树 4 文件旧区间 0 处。
- 门控重跑：check-vectors / check-case-ledger / check-tests-index / check-inst-headers / check-inst-macro-scope / check-manifests-guard / check-dirs / check-index-blobs / check-task-number-refs --check / check-milestone-residue --check 均 **rc=0**；check-knowledge-refs **rc=2**，唯一悬空 = `discussing.md:15 contract-uart.md`，该文件本分支未改（$BASE..HEAD 0 行）⇒ 与基线逐行相同。
- 我方独立注入（自选 `tdd/inst/inventory.md`，非工程师两路）：cp 备份→改回旧区间→`run.sh` **rc=1**（strict FAIL + 精确 diff FAIL 并点名该文件）→ cp 还原、md5 前后相等→`run.sh` **rc=0（7/7）**，工作树恢复干净（验收前后 `git status --porcelain -uall` 均 0 行）。

约束核验：① 第 13 处 `README-m5:56` 为 `--strict-comments` 打印截断隐藏项，验收标准 1 要求 strict rc=0 ⇒ **必要最小范围扩展**，已披露、architect 已判纳入，确认；② 4 补丁 diff 仅注释区间文字 + new-file `index` hash，`check-index-blobs` rc=0（403），补丁可复现私有源树（⑥/⑨ rc=0）⇒ 确系私有树重导出、非手改；③ `gen_probe.py` 第 67 行 `RESERVED_CFX_SAMPLES=(6,16,33,35,60)` **未动**（仅第 66 行注释更新），行为/期望/矩阵行集无变化；④ 注释仅区间数值事实更新，无任务号/出处装饰（`check_task_number_refs --check` rc=0）；⑤ 状态=待验收、完成区 7 行、任务书无运行期/宿主路径（grep 0 命中）；提交号 `be73bf8…`、`6e876e2…` 与 `git rev-parse`/`cat-file` 对账一致；⑥ 采信项：私有树重导出的「2 written/2 written」计数未复跑导出（避免写共享面），以 ⑥/⑨ rc=0 + `check-index-blobs` rc=0 代替。

finding（文档级，不阻断，交 architect 收尾提交更正）：完成区「make check rc=2（停在 check-knowledge-refs）」与实跑不符——`_locked-check` 中 check-patch-tree 排在 check-knowledge-refs 之前，本树实跑 **rc=2 停在 check-patch-tree**（8 problem，即上述交接项）；rc=2 与「非本任务缺陷」的归因结论不变，属完成区停点描述错误。

判决：**Accepted**（快检查全量重跑通过、独立注入可达 FAIL 并还原回绿、约束无违反；`make check` 红项为交接项+基线红，按 finding 更正记录）。


### 第 1 轮 architect 交叉复核（§2.5 双模型互验）

独立复核（deepseek，仓库根；`--root` 指向任务 worktree）：
- `check_contract_spec_facts.py --strict-comments --root <worktree>` → **rc=0**（A9 注记旧值 0/58、合约派生 reserved=6-14,16-31,34-60、比较检查 60 项 0 失败）——与 reviewer 一致。
- 变更集 `git diff --name-status master...m25-infra-001` = 12 文件，与完成区「修改文件」逐项一致；4 补丁 diff 仅注释区间文字（`33-60`/`35-61`/`33-34`→`34-60`）+ new-file `index` hash；6 工具/文档 + `README-m5.md` 仅注释/文本变化（`gen_probe.py` `RESERVED_CFX_SAMPLES` 未动）——补丁重导出/仅注释变化成立。
- 门控顺序 `_locked-check`（Makefile:1386）：`check-patch-tree` 第 4 位、`check-knowledge-refs` 约第 35 位 ⇒ reviewer finding 成立（`make check` 停在 check-patch-tree 而非 check-knowledge-refs），已按 finding 更正完成区停点描述，rc=2 与「非本任务缺陷」归因不变。

补充发现（范围外，不阻断本任务，建议主会话评估后续）：
- checker `_is_reserved_mention` 逐行判定，`reserved` 关键字与 `cfxha 区间` 跨行时漏检：`tdd/tools/arch/min_rom_probe_045t.py:17`（`cfxha 6-14, 16-31, 35-61 => ILLI`，`reserved` 在第 16 行）与 `tdd/tools/arch/min_rom_probe_integ042t.py:7`（`cfx 6-14/16-31/35-61 => CFXMEM`，`reserved` 在第 6 行）仍残留 `35-61` 旧区间，与已清理的 `044t:351`/`integ038t:14` 语义同型，但不在 checker 报告的 13 处内 ⇒ strict rc=0 已成立，但注释口径尚未全覆盖。建议另立任务清理这 2 处并修 checker 跨行检测盲区（或由主会话裁定并入本批）。
- 同类「只查区间∩已分配、不查漏 reserved」盲区：`sim/qemu/patches/target/dadao/cpu.h.patch:139/394` 的 `35-60`（漏 34）亦未报，属既有口径、非本任务引入。

判决：**确认 Accepted**——reviewer 判决不遗漏、不过松；文档级 finding 已更正；上述盲区为范围外后续项，不影响验收标准 1 的 `--strict-comments` rc=0。
