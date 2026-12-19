# m24-spec-015: 同步旧 escape/cg9 口径残留文档

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-014` reviewer 观察 R1（范围外旧 escape/cg9 残留）；`m24-spec-011/012/013/014` 已合入
**可并行分片**：否（共享 knowledge/tdd/sim/hdl 文档）
**预估**：30–60 min
**档位**：小改（≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-spec-014` 已同步三份契约的旧 `escape` 偏移/`cg9` 帧选择与旧 semihosting 口径；reviewer 指出范围外仍残留旧口径的现行文档：
- `.tao/knowledge/MEMORY.md` 第 81 行：仍写 `escape` 的 `imms18` bit1 选帧（0=cg5、1=cg9）、cg5 偏移 0/+4、cg9 只允许 0、`imms20 ∈ {0,4,8}`；
- `tdd/inst/inventory.md` 第 182 行：`escape_ciii_cfx` 条目仍写旧 `imms20 {0,4,8}`/`cg9` 帧选择 legality；
- `sim/gem5/README.md` 第 57–58 行（及可能相关当前说明）：仍写 `escape` 旧偏移/`cg9`/`imms20`；
- `hdl/chipyard/README.md` 若干段（第 257/651–681 行附近）含旧 `immu18>=0x3FF00`/`cg9` 帧选择/`escape` 旧语义——需区分现行有效描述与明确标为历史/旧方案的段落，只修当前仍作现行口径的段落，历史记录保留但不误导；
- `sdd/spec/Toolchain-01` §3.1/§8 仍有旧 `escape`/`-multiple-to-single` 状态（**spec 改册需用户明确授权，本任务不改 spec，只在任务书待裁定记录**）。

## 目标 / 范围

1. 按现行 spec/契约（`DADAO-12 §5.1`/`SimRISC-11`、`Kaiwu §5.1`、`Toolchain-01 §5`、`Toolchain-02 §4.2`、`contract-isa/asm/see` 最新）修正上述**非 spec** 现行文档中的旧口径：
   - `.tao/knowledge/MEMORY.md` 第 81 行改为当前 `escape cfxHA` 单操作数/`imms18=0`/非0⇒ILLI/出口意图取自 cg5 rc0–rc3 口径（保留“cfx 不是 CSR”“excp_cause_ip 可写不等于安全边界”等有效事实）；
   - `tdd/inst/inventory.md` escape 条目、`sim/gem5/README.md` 当前说明、`hdl/chipyard/README.md` 当前有效描述按现行 spec/契约改写；全仓 grep 其它现行非 spec 文档中旧 `imms20 {0,4,8}`/`cg9` 帧选择/旧 semihosting 范围残留（历史/changelog/archive/ADR 不改，若历史段落需明确标注历史或保留原文，请记录判断依据并对可能误导的现行段落修正）。
   - 不修改 `sdd/spec/`、`sdd/contracts/`、归档 ADR 正文、历史 changelog、运行期产物；不改代码/补丁/测试/版本/组件 pin；不修改 `.manifests.toml` 数据（清单只写数据）。
2. 验证：grep 全仓旧串确认范围；`check_knowledge_refs`/`check_manifests_guard`/`check_dirs --strict-worktrees`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-test-reports`/`make check`（L1）；证据脚本 `run.sh` 落运行期证据目录内（默认+注入≥2 路如回退旧 MEMORY/inventory/README 段落→检查/门控 FAIL→`cp`+md5 还原→回绿；主树拒绝 rc=2、变更集口径）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 验收标准

1. 指定/全仓现行非 spec 文档中旧 escape/cg9/semihosting 口径已同步为最新口径，历史部分处置有据；`Toolchain-01` spec 未越权改动并记录待授权。
2. 门控全绿、证据脚本默认+注入可达 FAIL→还原回绿/主树拒绝 rc=2、无越界/版本改动；完成区/自审合规。

## 约束

- 允许改：本任务书、`.tao/knowledge/MEMORY.md`、`tdd/inst/inventory.md`、`sim/gem5/README.md`、`hdl/chipyard/README.md`（仅现行口径段落）、其它发现的现行非 spec 文档（改前在任务书自审列出）、运行期证据/日志。
- 不改 `sdd/spec/`（含 Toolchain-01）、`sdd/contracts/`、ADR/归档正文、历史 changelog、源码/补丁/测试/版本/manifest 数据；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 范围扩展自审清单（改前登记：其它发现的现行非 spec 文档）

全仓 grep 旧 `imms20`/`cg9` 帧选择/旧 semihosting 范围后，除任务点名的 MEMORY/inventory/sim-gem5/README 外，以下**现行非 spec 文档**仍有旧口径，纳入本任务最小修正（均为文档措辞同步，不涉及 spec/契约/源码/测试/清单数据）：

- `docs/DDLN/C-资源管理/DD-C001-资源管理--核芯功能扩展.md`（`CFXESC` 旧“有效帧”/`ILLI` 口径）
- `docs/DDLN/C-资源管理/DD-C002-资源管理--共有寄存器模型.md`（`cg8 rc1`/`cg9` 旧异步口径、`cg5` 旧现场口径）
- `docs/DDLN/C-资源管理/DD-C003-资源管理--运行模式与两轴权限.md`（`cg8 rc1`/`cg9` 旧异步口径、`escape` 旧恢复口径）
- `docs/DDLN/C-资源管理/DD-C004-资源管理--异常进入与退出.md`（`escape` 只同步/偏移 0/4/无帧有效位旧口径）
- `docs/DDLN/D-运行平台/DD-D002-运行平台--测试机运行环境.md`（semihosting 固定标记漏 `cfxha == 3`）
- `docs/DDLN/F-编译工具/DD-F002-编译工具--汇编语言.md`（`escape` 偏移一律写字节旧口径）
- `docs/DDLN/H-操作系统/DD-H003-操作系统--异常与陷入.md`（`escape` 偏移 0/4 两种返回旧口径）
- `docs/DDLN/README.md`（C004/H003 摘要旧 `escape` 偏移）
- `docs/core-wuming-cycle-model.md`、`docs/gem5-minor-cycle-layering.md`（semihosting 行漏 `cfxha==3`）
- `tdd/arch/README.md`、`tdd/arch/vast-arch-inventory.md`（monitor `cg15 rc3` 旧异步掩码、`cg5 rc8`–`rc11` 旧出口意图、`cg5 异常帧` 旧现场口径）

历史/越界处置：`README.md` 里程碑段、`docs/DDLN/Z-发展历程/`、历史 changelog、归档 ADR、`docs/TestReports/` 保留原文（历史记录）；`hdl/chipyard/README.md` 第 655/664/675 行附近旧 `cg9`/`escape` 段落标为 `（历史）` 并保留原文，现行段（semihosting 应答者、cfx_pmem 完成投递）改写现行口径；本轮周期文档中「旧编码形」实测行保留为历史标注。越界残留在 `tdd/data/GEM5-002t-semantic-matrix.tsv`、`tdd/tools/arch/min_rom_probe_045t.py`、`tdd/inst/11-cfx/trap_ciii_cfx.S`、`tdd/arch/umon/{mode_entry.S,expected.yaml}`、`hdl/tools/chipyard/excp/{app.S,prevcfx.S}`、`kernel/tests/unit/linux/check_syscall_contract.py`（数据/测试/工具，按约束不改），仅记录。

## 待裁定（需用户授权改册，本任务不改）

- `sdd/spec/Toolchain-01 §3.1`（旧 escape 偏移/imms20/cg9 帧口径）与 `§8`（`-multiple-to-single` 旧“尚未实现”）需用户明确授权改册为已实现/默认关/四条拒绝（与 `Toolchain-02 §4.2` 对齐）。

## 完成区

**测试结果**：通过（默认段 + 4 注入段全 PASS）；`make check` L1 仅 `check-patch-tree` 为 KNOWN-RED（主分支并发推进到 `0c4e27b88`，与分支基线 `af2bdb711` 的共享源/patch 集漂移；本树对 `BASE` clean-tree 逐行 diff 完全相同，环境项、非本任务产生；rebase 到 master 后已消除，见 reviewer 验收），其余 L1 全绿；另清理已结束任务遗留的陈旧临时评审目录（环境项，重试 1 次）。
**修改文件**：本任务书、`.tao/knowledge/MEMORY.md`、`tdd/inst/inventory.md`、`sim/gem5/README.md`、`hdl/chipyard/README.md`、`docs/DDLN/README.md`、`docs/DDLN/C-资源管理/DD-C001`、`DD-C002`、`DD-C003`、`DD-C004`、`docs/DDLN/D-运行平台/DD-D002`、`docs/DDLN/F-编译工具/DD-F002`、`docs/DDLN/H-操作系统/DD-H003`、`docs/core-wuming-cycle-model.md`、`docs/gem5-minor-cycle-layering.md`；另交付运行期证据目录内的 `run.sh`（gitignore，未入库）。
**验收结果**：运行期证据目录内的 `run.sh` 输出 `RESULT: PASS`（rc=0）：变更集 15 文件在允许集内、越界改动空；wording 检查 PASS；`check_knowledge_refs`/`check_manifests_guard`/`check_dirs --strict-worktrees`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check-test-reports` 全 rc=0；`make check` 除 `check-patch-tree` KNOWN-RED（基线 diff 相同）外全绿；4 路注入（MEMORY、inventory、sim/gem5/README、hdl/chipyard/README 回退旧段落）均 rc=1、diff 非空→`cp`+md5 还原→回绿；主工作树执行拒绝 rc=2。
**新发现/坑**：`sdd/spec/Toolchain-01 §3.1/§8` 旧口径仍在（spec 未越权改，待用户授权）；`docs/core-wuming-cycle-model.md` 与 `docs/gem5-minor-cycle-layering.md` 的「旧编码形」`escape` 实测行保留为历史测量；越界残留（数据/测试/工具）见上方自审清单，未改；主分支推进致 `check-patch-tree` KNOWN-RED，合入前 rebase 应绿。
**遗留问题**：本任务范围内无（越界残留与 `Toolchain-01` spec 按上述记录/待裁定处置；`check-patch-tree` KNOWN-RED 待主会话 rebase 到最新 master 消除）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查 15 个文件改动：现行段已同步 `escape cfxHA` 单操作数/`imms18=0`/非 0⇒`ILLI`/`cg5 rc0–rc3` 出口意图/`cg5 rc2` 目标 mask/`CFXESC`，semihosting 统一 `cfxha==3 && immu18[17:8]==0x3FF`；未写任务号/运行期路径；未改 spec/契约/版本/测试/清单数据。
- finding 1：初版证据脚本 wording 检查把现行「无旧偏移/帧选择位」和 `（R2，历史）` 标题误判（`帧选择位` 子串过宽、`（历史）` 匹配过窄）。处置：✅已修，收窄禁用串为 `bit1 = 帧选择位`/`帧选择位：`，标题判定含 `历史`；复验默认段 wording PASS。
- finding 2：证据脚本对 MEMORY/inventory 整段回退旧行时文件恰回到 HEAD 基线（`git diff` 为空，撞「空注入」判据）；改为只回退含旧 legality 的子串并保留其余新口径改动。处置：✅已修，4 路注入 md5 变化 + `git diff --name-only` 非空 + wording rc=1 + 还原回绿。
- finding 3：任务列出的 `check_reports` 目标在 Makefile 不存在（`make -n` rc=2），实际门控为 `check-test-reports`；处置：✅已按实际目标 `make check-test-reports` 执行 PASS（越界/命名差异说明）。
- finding 4：`make check` 第二次运行在 `check-temp-dirs` 红：非活动陈旧临时评审目录（已结束任务遗留）>2 h。处置：✅已修，按 `AGENTS.md §8` 确认非活动 worktree 后清理该陈旧目录，重跑 `make check` rc=0（环境项，非本任务引入）。
- finding 5：主分支并发推进到 `0c4e27b88` 后 `check-patch-tree` 变红（llvm 补丁集与共享源漂移），非本任务改动。处置：⏸已按基线判据归因（本树 vs `BASE` clean-tree 同共享源逐行 diff 相同，记 KNOWN-RED；证据脚本以 KNOWN-RED 输出并保持其余全绿），合入前由主会话 rebase 最新 master 消除；复验 `m24-spec-015-make-check-baseline.log` diff 为空。
- finding 6：`README.md` 里程碑段、`DDLN/Z-发展历程`、历史 changelog/归档/ADR 与 hdl 历史段保留旧措辞。处置：❌不修（历史记录，合理保留；hdl 历史段已加「历史」标注并在正文加现行指向）。
- 结论：所有现行 finding 已修或有据保留，任务状态置 `待验收`。

### 第 1 轮 architect 文件集审核（提交）

- **档位**：`WIP:`（reviewer 尚未验收，任务状态 `待验收`）。
- **文件集对账**：显式 staging 15 文件（禁 `git add -A`），`git diff --cached --name-only` 与完成区「修改文件」声明逐项相等（主文档 4 + DDLN 9 + 周期文档 2 + 任务书 1）；无漏提/多提/越界。
- **范围核验**：`git diff --name-only` 仅 15 文件——未改 `sdd/spec/`、`sdd/contracts/`、历史 milestone/changelog、归档 ADR、测试/工具/源码/版本/manifest 数据；`Toolchain-01 §3.1/§8` 未越权（待裁定保留）。
- **口径核验**：`escape cfxHA` 单操作数/`imms18=0`/非0⇒ILLI/`cg5` 出口意图 `rc0`–`rc3`/目标升权·未实现·无 monitor⇒CFXESC 与 `contract-isa §13.6`、`contract-see §6.2`、`DADAO-12 §3.6/§5.1` 一致；semihosting `cfxha==3 && immu18[17:8]==0x3FF` 与 `contract-semihosting §1` 一致；`cg15 rc2`（monitor 掩码）/`cg16 rc16/17/18`（源 mask/pending/ack）与 `contract-see §3` 一致；hdl 历史段（R2/ADR-0060/0061）已标「历史」并指向现行口径，`cfx_uart cg8 rc1 exist`（0.8.1 迁移段）为 uart 自身寄存器组、非 escape/cg9 残留。
- **finding（doc/事实，已最小修正）**：`DD-C002 §5`「出口意图」原把 `rc2`（返回 IP）与 `rc3`（`cg15 rc2` 快照）顺序写反，与 `DADAO-12 §3.6`（rc0 run mode/rc1 cfx/rc2 intr mask/rc3 ip）不符；已改为带 rc 标注的正确顺序，纳入本提交。其余 rc0–rc3 表述（DD-C003/DD-C004）核验一致。
- **门控抽查**：`check-manifests-guard`/`check-knowledge-refs`/`check-task-number-refs --check`/`check-milestone-residue --check` 全 rc=0；`check-patch-tree` 为 KNOWN-RED（分支基线 `af2bdb711` 落后 master `0c4e27b88`，共享源/patch 集漂移，非本任务，已按 BASE diff 归因，合入前 rebase 消除）。
- **合规**：任务书无运行期/宿主路径；完成区 7 行 ≤30、自审 10 行 ≤40；受管目录仅改现有文件、无 add/del/rename，无游离清单。
- **提交**：`WIP: m24-spec-015 同步旧 escape/cg9 口径残留文档` @ `83bd87930749310e3c23a5f274271b5a52649ee9`。

### 第 1 轮 reviewer 验收（2026-12-19 22:41–22:50，小改档 ≤20 min，未超）

**提交/变更集对账**：`git rev-parse HEAD` = `7ba8bf61c7d9bce68865b14e03e73c1479c8f305`（审核记录）+ `3328a842c`（实现），任务书所引 `83bd87930749310e3c23a5f274271b5a52649ee9` `git cat-file -t` = `commit`（rebase 前实现提交，与 `3328a842c` 同一 `WIP:` 信息）。`BASE=$(git merge-base HEAD master)` = `5a02a6213a1e27c96608c978fe3caf57fb23d0e1` = `master`；`$BASE..HEAD` 恰 15 文件，`git status --porcelain -uall` 0 行，与完成区「修改文件」逐项相等。无 `sdd/spec`（含 `Toolchain-01`，最近改动仍 `3a45f4b66`）、`sdd/contracts`、manifest、源码/补丁/测试/版本/changelog/归档 ADR 改动；受管目录仅改既有文件；证据脚本为运行期证据目录内的 `run.sh`（gitignore，未入库）。
**证据脚本重跑**（仓库根执行运行期证据目录内的 `run.sh`，日志 `m24-spec-015-reviewer-run.log`）：

```
rc=0  PASS  check=change-set actual=count:15 base:5a02a6213… / out-of-scope-unchanged=empty / wording=0
PASS  check_knowledge_refs / check_manifests_guard / check_dirs / check_task_number_refs / check_milestone_residue / check_test_reports 均 actual_rc=0
PASS  check=make_check_L1 actual_rc=0
PASS  inject-memory / inject-inventory / inject-gem5 / inject-chipyard 均 actual_rc=1，restore md5 = before，post-restore rc=0
PASS  final-* 全部 actual_rc=0
RESULT: PASS
```

主树拒绝：同一 `run.sh` 在主工作树执行 ⇒ `run.sh: refusing to run in the main worktree`，`MAIN_TREE_RC=2`。
**门控单独重跑**：`check_knowledge_refs.py` rc=0、`check_manifests_guard.py` rc=0、`check_dirs.py --strict-worktrees` rc=0、`check_task_number_refs.py --check` rc=0、`check_milestone_residue.py --check` rc=0；`make check`（L1）`MAKE_CHECK_RC=0`、`repository checks (L1): PASS`、`check-patch-tree: 14 patch set(s), 555 patches OK`（完成区 KNOWN-RED 经 rebase 已消除）。说明：任务书第 27 行写的 `check_knowledge_refs`/`check_manifests_guard` 的 `--check` 参数不存在（`--check` rc=2），完成区未照抄、按真实命令执行。
**reviewer 独立注入**（`DD-C004` 第 50 行，engineer 4 路均未触碰）：`cp -p` 备份 `md5=99f6b7cb…` → 行首插入旧句「**不可 `escape`**：捕获缓冲不是返回帧；异步返回走正常调度/交接路径。」（`md5=9de54fe4…`）→ 同一 `run.sh`：`FAIL check=wording actual_rc=1`、`VIOLATION: DDLN C004 still has old escape wording: 不可 `escape``，`FAIL check=final-wording actual_rc=1`，`RESULT: FAIL (6 failed checks)`，`SCRIPT_RC=1` → `cp -p` 还原 `md5=99f6b7cb…` → `run.sh` `RESULT: PASS` rc=0；注入前后快照 `diff` = `SNAPSHOT_IDENTICAL`，备份目录空，未用 `git checkout/restore/stash`。
**内容核验（只读对照现行 spec/契约）**：`contract-isa.md:1207`、`contract-see.md:68`、`DADAO-12 §3.5/§3.6/§5.4`（rc0 mode/rc1 cfx/rc2 mask/rc3 ip、同步与异步共用 `escape`）、`contract-semihosting.md:17`（`cfxha==3 && immu18[17:8]==0x3FF`）与 15 文件改动逐条一致；DD-C002 §5 rc 顺序正确；chipyard R2/ADR-0061/0060 三节已标「历史」并指向「cfx 0.8.1 迁移」；周期文档仅补 `cfxha==3`、旧编码形行保留为历史；DDLN 9 文件 + 2 周期文件在「范围扩展自审清单」改前登记，属任务目标 1 允许的「其它现行非 spec 文档」，属范围合理。DD-C002「快照到目标 cfx（`cg4/cg5 rc2`…）」与 `DADAO-12 §3.5`（同步写目标 cfx 的 cg4，其 cg5 为出口意图）略有出入，可理解为「目标 cfx 自己的寄存器」，属措辞级。
**Finding 处置**（均不阻断）：

- R1（内容，应立后续任务）：现行非 spec 文档仍有旧串残留，不在本任务书点名/自审清单内——`sim/gem5/README.md:518`（`trap <any cfxha>, 0x3FFxx` 短路，与同文件 719 行新口径矛盾）、`sim/gem5/README.md:647`（monitor `cg15 rc3` 掩码）、`tdd/arch/README.md:74`（monitor `cg15 rc3` 掩码）、`tdd/arch/vast-arch-inventory.md:257/272`（cg5 rc8–rc11、rc11 写 monitor cg15 rc3，R3 口径）、`docs/DDLN/README.md:67`（`cg5 现场`）、`docs/DDLN/H-操作系统/DD-H003` §4 标题「两种返回语义」。
- R2（证据脚本健壮性）：`check_wording` 对 DDLN 只抽固定串，未覆盖 DD-C001；`inject_case` 的 md5 未变/空 diff 失败只累加 `FAILS` 不早退（本次 4 路 md5 均变化，无实害）。
- R3（文档级小错，6.5）：完成区「主分支推进到 `0c4e27b88`…基线 `af2bdb711`」与 rebase 后现状不符，状态过时。
- R4（文档级小错，6.5）：任务书第 27 行门控名 `check_reports`/`check_dirs` 与实际 `make check-test-reports`/`check_dirs --strict-worktrees` 不符。

**约束核验**：15 文件均在允许集内（11 个扩展文件改前登记）✅；spec/contracts/历史 changelog/归档 ADR/manifest/源码/测试/工具未改 ✅；`Toolchain-01 §3.1/§8` 未越权、待裁定保留 ✅；`run.sh` 主树拒绝 rc=2 ✅；证据脚本变更集 = 未提交 ∪ `$BASE..HEAD` ✅；注入日志独立命名 `m24-spec-015-inject-<case>.log` ✅；未 commit/push ✅；完成区 7 行 ≤30、本记录 ≤40 行 ✅；本任务书无运行期/宿主路径 ✅。
**判决**：**Accepted**（engineer 达标；R1 交主会话另立后续任务，不卡本任务；R2–R4 交 architect 收尾处理）。不代架构师作最终接受决定。

### 第 1 轮 architect 交叉复核（/complete 2.5）

**判决**：**Accepted**（交叉复核确认 reviewer 验收无遗漏关键验收项/约束违反/过严过松；R1 同任务收口、R3/R4 已修、R2 记录不阻断）。

**R1 收口（现行非 spec 文档旧串残留）**：`sim/gem5/README.md`（`trap <any cfxha>`→`cfx_hmon`、monitor `cg15 rc3`→`cg15 rc2` ×3）；`tdd/arch/README.md`（monitor/umon `cg15 rc3`→`cg15 rc2` ×3、`rc11` 整字恢复→`rc2`）；`tdd/arch/vast-arch-inventory.md`（monitor `cg15 rc3`→`cg15 rc2` ×10、`cg5 rc8`–`rc11`→`cg5 rc0`–`rc3`（映射 rc8→rc0/rc9→rc1/rc10→rc3/rc11→rc2，含「不写 hart `cg4`」、入口记录迁 `cg15`）、`cg5 异常帧`→`cg5 出口意图`）；`docs/DDLN/README.md`（`cg5 现场`→`cg5 出口意图`）；`DD-H003`（§4 标题「两种返回语义」→「返回点怎么定」）。保留（非 monitor 掩码/出口意图语境）：`tdd/arch/README.md:72`（`cg15 rc3` 保留 rc）、`vast-arch-inventory.md:283`（`cg15 rc3`=cfx_pmem dma_ctrl）。自审清单补列 2 文件。

**R2 处置**：证据脚本健壮性观察（不阻断）；最小补强 `run.sh`——ALLOWED 补列 2 新文件、`check_wording` 增 R1 旧串负向检查（未弱化判据、可复跑）。

**R3 处置**：完成区「测试结果」补「rebase 到 master 后已消除」注记。
**R4 处置**：第 27 行 `check_dirs`→`check_dirs --strict-worktrees`、`check_reports`→`check-test-reports`。

**关键核验（重跑）**：`run.sh` RESULT=PASS rc=0（变更集 17 文件在允许集内、越界空；wording 含新增 R1 检查 PASS；4 路注入 rc=1→cp+md5 还原回绿；final 全 rc=0）；`check_knowledge_refs`/`check_manifests_guard`/`check_dirs --strict-worktrees`/`check_task_number_refs --check`/`check_milestone_residue --check` 全 rc=0；`make check` L1 仅 `check-patch-tree` KNOWN-RED（baseline_diff=identical、current_rc=baseline_rc=1、base=5a02a6213；共享源 buildroot 结构检查漂移，与基线逐行相同、非本任务）。清理环境项回绿：`/tmp/opencode/review3`（已结束 llvm-009 遗留 ABI PoC）、`.work/private/m24-gem5-012`（已验证，4.5 GiB）。

**遗留（不阻断，建议另立后续任务）**：`tdd/arch/vast-arch-inventory.md`/`tdd/arch/README.md` 为测试载体清单，部分段落仍描述 0.8.1-rc 时代更深布局——`cg15` 入口记录字段序（0.8.2 重排）、`cg4`/`cg6`/`cg7` 语义（0.8.1 改 cg4=同步现场/cg6=内部空间描述/cg7=配置计数+scratch；README C002 摘要与 DD-C002 §4/§6 仍写旧 cg4 配置计数/cg6 暂存/cg7 空间描述）。本次仅同步 R1 点名的 monitor 掩码/出口意图/semihosting 旧串，布局类残留属独立文档债，不卡本任务。
