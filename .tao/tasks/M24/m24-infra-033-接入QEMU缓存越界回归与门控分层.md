# m24-infra-033: 接入 QEMU 缓存越界回归并纳入自动门控

**模块**：infra
**项目里程碑**：M24
**依赖**：第三轮复审报告第 2 节第 2 项；`m24-qemu-006`（`check_sram_oob.py` 已加入 `sim/tests/unit/qemu/`）；`m24-infra-032`（QEMU regression 门控接线）
**可并行分片**：否（Makefile/门控接线共享）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

第三轮复审发现（低）：
- `sim/tests/unit/qemu/check_sram_oob.py` 未列入 `Makefile` 的 `QEMU_UNIT_PROBES_SYS`，`#22` SRAM 越界回归回退不会被 `check-qemu-regressions` 发现；
- `check-qemu-regressions` 目前只在 qemu 模块门控按需运行，不在 L1/L2/L3 自动门控内。

## 目标 / 范围

1. 将 `check_sram_oob` 接入 `Makefile` 的 `QEMU_UNIT_PROBES_SYS`（并同步目标帮助文本/通过数等计数，不写死过时数字）。
2. 按 `sdd/process/Process-07` 门控分层评估并接入自动门控：使 QEMU unit regressions（含 6 个探针）在合适的 L1/L2/L3 或 engine module gate 自动执行；须兼顾 L2 时间预算（`check-modules` ≤300 s @48 jobs）与依赖（需已安装 `qemu-system-dadao`/`qemu-dadao`；不破坏无安装根环境的既有门控口径；如不能入 L1 需在 L2/L3 的自动入口明确接入并给出依据；若已有同类 engine gate 机制则复用，不新建门控命名）。
3. 验证：独立验证新接线——正常路径 `check-qemu-regressions` 通过（6 probes，含 `check_sram_oob`）；注入一路失败（如临时改坏 `check_sram_oob.py` 断言或传入错误 probe 期望→门控 FAIL→`cp`+md5 还原回绿；禁 git checkout/restore/stash）；确认真实自动入口（L1/L2/L3 对应目标）会运行该门控且失败会阻断；`make check`（L1）全绿（不因新增检查引入环境红）；记录运行时间与输出。
4. 更新相关文档（`Makefile` 帮助/Process-07 若需、任务书完成区）；不改 QEMU 源码/补丁语义/其它测试；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；证据脚本落运行期证据目录内 `run.sh`（默认+注入、主树拒绝 rc=2、变更集口径）。

## 验收标准

1. `check_sram_oob` 列入 `QEMU_UNIT_PROBES_SYS`，`check-qemu-regressions` 实跑 6 probes 全过（含独立注入可达 FAIL→还原回绿）。
2. `check-qemu-regressions` 已接入明确的自动门控层（或按 Process-07 给出合规依据并接入 L2/L3/engine module gate，不得只留 on-demand）；自动入口验证通过且失败会阻断。
3. 门控/证据合规；不改 QEMU 语义/版本；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`Makefile`、必要的门控/流程文档（`sdd/process/Process-07` 若需）、`sim/tests/unit/qemu/check_sram_oob.py`（仅当需修探针/元数据）、运行期证据目录。
- 不写共享源/安装根（可只读使用现有安装根验证；若重建须另立/说明）；不物理硬件操作；不 commit/push；临时目录按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`；不要用裸 flock 包 make；日志命名规则。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认+注入 PASS=56 FAIL=0（3 路注入：改坏 `check_sram_oob.py` 期望使真实 `make check-modules` rc=2 阻断→`cp`+md5 还原→同入口 rc=0 回绿；移除 `QEMU_UNIT_PROBES_SYS` 的探针使静态接线红且实跑 5 probes；清空 `L2_SMOKE_TARGETS` 使接线红）。`make check-qemu-regressions` rc=0：6 probes 全 PASS（gpf 2/2、ptw_oob 2/2、ret_precise 3/3、sram_oob 5/5、pi_futex `SUMMARY checks=43 fails=0`、sigframe_ra PASS，~4 s）；`make check-modules`（L2）rc=0（四路全绿 + 默认 smoke `check-qemu-regressions` rc=0 wall 4.4 s，总 wall 46.1 s ≤ 300 s）；`make check`（L1）rc=0（`repository checks (L1): PASS`）。
**修改文件**：`Makefile`（`QEMU_UNIT_PROBES_SYS` 加 `check_sram_oob`、`QEMU_UNIT_PROBES_TOTAL` 派生计数+空列表 fail-closed、`QEMU_UNIT_WORK` 移到已归属 `unit` scope、`L2_SMOKE_TARGETS ?= check-qemu-regressions`、help/注释同步）、`sdd/flow/module_gates.toml`（仅注释同步探针集合描述）、`sdd/process/Process-07-门控分层规范.md`（L2 行与门控登记行：`check-qemu-regressions` 归 L2，列 6 探针与自动入口）、本任务书。
**验收结果**：默认段 `check-qemu-regressions: PASS (6 probes` 且逐探针 console 行与 sram `5/5 passed`；L2 真实入口输出 `l2_run: smoke check-qemu-regressions ... rc=0 wall=4.4s`、`plan.json` smoke 行 target=`check-qemu-regressions` rc=0、wall 46.1 ≤ budget 300；注入段 `make check-modules` rc=2、smoke 日志 `check-qemu-regressions: FAIL` 点名 `check_sram_oob`、`plan.json` smoke rc=2；还原后 md5 一致、探针不再出现在 `git diff --name-only`、L2 rc=0、smoke PASS 6 probes。静态门控：`check_knowledge_refs` 0 具体运行期路径引用/0 悬空、`check_task_number_refs --check` 0 hits、`check_milestone_residue --check`、`check_dirs`、`check_manifests_guard`、`check_module.py validate`（4 组件 9 门控）、`check_gate_naming`、`check_test_artifacts` 全 PASS；L1 `make check` rc=0。主工作树拒绝 rc=2；变更集口径（未提交 ∪ `$BASE..HEAD`）4 文件与「修改文件」逐项一致。
**新发现/坑**：① 开工时任务分支在 `ab32d4574`（落后 master 派单提交 `8d5eb77df` 一个提交，台账派单行未同步），L1 `check-milestones-fresh` R1 报红（有 worktree 但台账待开始）；`git merge --ff-only master` 快进到 `8d5eb77df` 后回绿（未提交、未覆盖工作树改动）；② `QEMU_UNIT_WORK` 原在测试产物根 `qemu/` 下，成功运行后遗留未归属顶层目录会使 L1 `check-test-artifacts` 红（前任务已记录），改到已归属 `unit` scope 后 PASS；③ 复用既有 L2 `--smoke-targets`/`smoke_phase`：`L2_SMOKE_TARGETS ?= check-qemu-regressions` 自动在四路后执行并计入 300 s 总预算，失败 `smoke_rc` 直接使 L2 非零，实测 smoke ~4.4 s；④ 派单建 worktree 应以含派单提交的 master 为基线。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：`Makefile`（`QEMU_UNIT_PROBES_*`、`QEMU_UNIT_WORK`、`L2_SMOKE_TARGETS`、help/注释）、`sdd/flow/module_gates.toml`（注释）、`sdd/process/Process-07-门控分层规范.md`（L2 行与门控登记）、任务书；核对分层依据（语义子集→L2、非 L1）、L2 300 s 预算与安装根依赖、既有 gate 机制与门控命名复用、注释合规（§9）、证据可达 FAIL 与还原纪律。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 任务分支落后 master 派单提交一个提交，L1 `check-milestones-fresh` R1 报红 | ✅已修 | `git merge --ff-only master` 快进基线到 `8d5eb77df`（未提交、保留工作树改动） | `make check` rc=0（`repository checks (L1): PASS`） |
| F2 `QEMU_UNIT_WORK` 原在测试产物根 `qemu/` 下，成功运行遗留未归属顶层目录致 L1 `check-test-artifacts` 红 | ✅已修 | 改到已归属 `unit` scope（`unit/qemu-unit-regressions`） | 证据默认段 `check_test_artifacts` PASS；`make check` rc=0 |
| F3 帮助/注释写死 5 探针与 PASS 计数；空探针列表会静默 PASS | ✅已修 | `QEMU_UNIT_PROBES_TOTAL=$(words ...)` 派生 PASS 计数、空列表 fail-closed；help/注释/Process-07 同步（不写死数字） | 默认输出 `PASS (6 probes`；注入移除探针输出 `PASS (5 probes` |
| F4 证据脚本 `check_l2_plan` 原按红态精确 rc=1 比对（`make` 失败常 rc=2）且日志名碰撞 | ✅已修 | 红态判非零、日志按 tag 唯一命名 | 注入段 `l2-inject-red` smoke rc=2 判定 PASS；证据 56/56 |
| F5 注释/出处合规 | ✅无问题 | 新增注释只写分层/预算/归属/目录约束事实，无任务号/日期/辩解句；完成区与审阅无运行期/宿主路径 | `check_task_number_refs --check` 0 hits；`check_knowledge_refs` PASS |

判决：全部 finding 已修，默认/注入均回绿，转「待验收」。

### 第 1 轮 architect 提交 + 文件集审核

- **档位**：WIP（reviewer 尚未验收，任务状态 `待验收`，按 architect 提交规则用 `WIP:` 前缀）。
- **文件集对账**：`git status --porcelain -uall` 变更集 4 文件 = `Makefile` + `sdd/flow/module_gates.toml` + `sdd/process/Process-07-门控分层规范.md` + 本任务书，与完成区「修改文件」逐项一致，无漏提/多提/越界。全部落在任务书「约束·允许改」范围（Makefile / 必要门控流程文档 / 本任务书）；`module_gates.toml` 仅注释同步（探针集合描述去「five」），无 gate 结构/命名改动；无 QEMU 源码/补丁/`check_sram_oob.py`（`3cab998ab` 已由 m24-qemu-006 合入）/spec/contracts/版本号改动。
- **关键核验**：
  - `check_sram_oob` 接线：`QEMU_UNIT_PROBES_SYS` 4 系统探针（gpf_fragment/ptw_oob/ret_precise/sram_oob）+ `QEMU_UNIT_PROBES_USER` 2（pi_futex/sigframe_ra）⇒ `QEMU_UNIT_PROBES_TOTAL=$(words ...)` = 6，与 help/注释/Process-07「6 探针」一致，不写死数字。
  - `QEMU_UNIT_WORK` 由 `$(TEST_ARTIFACTS_DIR)/qemu/unit-regressions` 移到已归属 `unit` scope 的 `$(TEST_ARTIFACTS_DIR)/unit/qemu-unit-regressions`；`check_test_artifacts` PASS（顶层目录全部已归属）。
  - L2 自动入口：`L2_SMOKE_TARGETS ?= check-qemu-regressions` 经既有 `l2_run.py --smoke-targets`/`smoke_phase` 在四路之后执行并计入 300 s 预算，`smoke_rc` 非零即 `rc=1` 阻断 L2；实测 smoke ~4.4 s、总 wall 46.1 s ≤ 300 s（未破预算）。
  - Process-07：L2 行（line 17）与门控登记行（line 59）同步，「层」列改 `L2`、列 6 探针与自动入口、注明不入 L1（跑被测语义）/L3；`module_gates.toml` 注释同步一致。
  - 门控命名：`check_gate_naming` PASS（167 顶层目标 / 70 L1 前置）；`check_module.py validate` PASS（4 组件 9 门控）。
  - 静态门控抽查：`check_knowledge_refs` PASS（0 具体运行期路径/0 悬空）、`check_task_number_refs --check` PASS（0 hits）、`check_manifests_guard` PASS、`check_milestone_residue --check` PASS、`check_dirs` PASS、`check_test_artifacts` PASS。
- **提交**：首个提交 `8448205c3f81e81b5a623fcb58d9204508a24f22`（`WIP: m24-infra-033 接入 QEMU 缓存越界回归并纳入自动门控`，4 文件）；本任务书随后单独提交（`WIP: m24-infra-033 审核记录`）。只 commit 不 push；不 merge master、不删 worktree、不改主工作树台账。
- **finding 处置**：engineer 第 1 轮自审 5 项 finding（F1 快进基线 / F2 unit scope 归属 / F3 派生计数+空列表 fail-closed / F4 红态 rc 判据+日志命名 / F5 注释出处）均已修且附复验证据；无遗留问题。
- **KNOWN-RED（非本任务）**：`check_milestones_fresh` R1 报红 1 项 —— `m24-llvm-009` 台账在「待开始」但有 worktree。根因：本分支基线 `8d5eb77df` 落后 master `32960da10`（llvm-009 派单 + spec-012 验证提交），分支台账未同步；`m24-infra-033` 本身在「进行中」、与任务书 `待验收` 一致。合并前主会话 rebase 到 master 即消除；不越权改主台账。

### 第 1 轮 reviewer 验收

**判决**：Accepted（2026-12-19 21:45）。
**快照对账**（验收前 / 验收后一致）：工作树 HEAD `b9f8b44cc`，`$BASE`=master `8861aa9d5`，未提交为空；变更集（未提交 ∪ `$BASE..HEAD`）4 文件 = Makefile / module_gates.toml / Process-07 / 本任务书，与完成区「修改文件」逐项一致；主工作树 `git status` 为空。`48fa52004`、`b9f8b44cc`、`8448205c3` 均 `git cat-file -t`=commit。
**快检查重跑**（均本人执行）：仓库根执行运行期证据目录内的 `run.sh` → `==== SUMMARY: PASS=56 FAIL=0 ====`、退出码 0；主工作树以仓库根执行运行期证据目录内 `run.sh --refuse-probe` → `run.sh: refusing to run in the main worktree (/mnt/tao/DADAO-v5)`，rc=2。
**独立注入**（非 engineer 3 路点位）：① 改 `check_sram_oob.py` 的 `OOB_OFF = SRAM_SIZE`→`SRAM_SIZE - 8`（把越界访问落在 8 KiB 内），独立跑 `--only warm_ld` rc=1（`guest exit 0x41`）；真实 `make check-modules` rc=2，日志 `l2_run: smoke check-qemu-regressions rc=2 wall=5.2s`、`smoke_red=1`，smoke 日志 `1/5 passed` + `check-qemu-regressions: FAIL ( check_sram_oob`；`cp` 还原 md5 `79cbcf95b6bd5c639437912367a69f30` 一致、`git diff` 空，再跑 `make check-modules` rc=0、`smoke rc=0 wall=5.0s`、`PASS (6 probes`、`module checks (L2): PASS`。② 证据脚本 md5 前后一致 `ef49afa89efb8063ac0eae04bf3026f1`。
**技术核验**（读代码）：`QEMU_UNIT_PROBES_SYS` 含 `check_sram_oob`，`QEMU_UNIT_PROBES_TOTAL=$(words …)` 现场派生（4+2=6），空列表 fail-closed；`QEMU_UNIT_WORK`=`$(TEST_ARTIFACTS_DIR)/unit/…`，`unit` 在 `manage_tests.SCOPE_MAP["unit"]` 已归属；`L2_SMOKE_TARGETS ?= check-qemu-regressions` 经 `l2_run.py smoke_phase` 计入 `elapsed` 与 `smoke_rc`（`rc = 1 if over or path_rc or smoke_rc`），`.PHONY` 与 `GATE_LOCKED_TARGETS` 已有该目标；新探针期望值（SRAM 8 KiB、CFXM 位、OOB 地址）来自 spec 常量并在 guest 内 `check_eq` 逐项断言，in-range 反例不触发、非恒真；`run.sh` 默认/注入分目录（default vs inject），注入用 `cp -p`+md5 还原，无恒真断言。
**静态门控重跑**：`check_knowledge_refs` rc=0（0 具体路径 / 0 悬空）、`check_task_number_refs --check` rc=0（0 hits）、`check_manifests_guard` rc=0、`check_test_artifacts` rc=0。
**约束核验**：允许改范围守住（4 文件）；无 QEMU 源码/补丁/`check_sram_oob.py` 净改动、无 spec/contracts/版本改动；不 commit/push；`cp`+md5 还原；注释只写事实。
**finding（文档级，按 6.5 不阻断）**：`check-qemu-regressions` 的 help 行仍写「qemu module gate」；完成区「~4 s」「46.1 s」与实测（smoke 3.9–5.2 s、L2 43.9–46.2 s）在量级内，均为现场值而非写死门限。交 architect 收尾时按需顺带修正。
**采信项**：engineer 完成区的 L1 `make check` rc=0 与 46.1 s 单次值未另行重跑（已在 `run.sh` 默认段复跑并通过）。

### 第 1 轮 交叉复核（architect /complete 步骤 2.5）

**判决**：Accepted 维持；无阻断项。

**关键核验**（读 `git diff master...HEAD` + 未提交 diff；未重跑全量 L2——reviewer 已实测）：
- 变更集（未提交 ∪ `$BASE..HEAD`）4 文件 = `Makefile` / `sdd/flow/module_gates.toml` / `sdd/process/Process-07-门控分层规范.md` / 本任务书，与完成区「修改文件」逐项一致；未提交仅本任务书（reviewer 第 1 轮记录）。
- `QEMU_UNIT_PROBES_SYS`=4（gpf_fragment/ptw_oob/ret_precise/sram_oob）+ `QEMU_UNIT_PROBES_USER`=2 ⇒ `QEMU_UNIT_PROBES_TOTAL=$(words …)`=6；`test … -gt 0` 空列表 fail-closed；`QEMU_UNIT_WORK` 已移到已归属 `unit` scope。
- `L2_SMOKE_TARGETS ?= check-qemu-regressions` 经 `l2_run.py smoke_phase`/`smoke_rc` 阻断 L2 且计入 300 s 预算（`rc = 1 if (over or path_rc or smoke_rc) else 0`）；`.PHONY`/`GATE_LOCKED_TARGETS` 均含该目标；`check_sram_oob.py` 存在（m24-qemu-006 合入）。
- Process-07 L2 行与门控登记行同步（`check-qemu-regressions` 归 L2、列 6 探针、不入 L1/L3）；`module_gates.toml` 仅注释去「five」，gate 结构/命名不变。
- 无 QEMU 源码/补丁/spec/contracts/版本改动；grep 无 stale「on-demand/5 探针/five」残留于 Makefile / module_gates.toml。

**doc finding 处置**（reviewer 2 项，均「按 6.5 不阻断」；交叉复核确认无需改动，不改语义/测试）：
1. help 行（`make check-qemu-regressions`）实际已写「L2 automatic via check-modules (smoke target) and qemu module gate」——L2 自动入口已提及，末尾「qemu module gate」仍准确（`module_gates.toml` 仍列其为 qemu 模块门控成员），非「只写 qemu module gate 未提 L2」；不构成缺陷，不修改。
2. 完成区「~4 s」「46.1 s」为单次现场实测值（reviewer 实测 smoke 3.9–5.2 s、L2 43.9–46.2 s 量级内），非写死门限，保留不改。

**提交**：本任务书追加本记录后显式 staging 单文件，commit 至分支 `m24-infra-033`；只 commit 不 push、不 merge master、不删 worktree、不改主工作树台账。
