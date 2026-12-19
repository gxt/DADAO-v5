# m24-infra-029: 门控命名规范与小范围归一

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-028`（同改 `Makefile`，串行）
**可并行分片**：否（Makefile/命名规范单写者）
**预估**：1 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-19 指出门控目标/脚本命名混乱，选择「先定规范 + 小范围归一」：
- `Makefile` 有 80 个 `check-*` 目标，但 L1 `_locked-check` 依赖里尚有三个非 `check-` 前缀：`manifest-check`（词序反）、`validate-vectors`、`validate-encoding`；`test-*` 与 `check-*` 两类执行型目标边界不清。
- `check_*.py` 脚本分布在 `sdd/tools`、`sdd/flow`、`sim/tools`、`tdd/tools`、`hdl/tools`、`kernel/tests`、`toolchain/tools` 等，缺「跨组件门控放哪」的明文规则；`process-07` 只登记层次不定义命名/落点。
- 无机械门控防止新目标再用 `validate-*`/`*-check` 或 L1 混入非 `check-*`。

## 目标 / 范围

1. 在 `sdd/process/Process-07-门控分层规范.md` 增加「门控与测试目标命名 / 脚本落点规范」小节（并在需要处更新该文档中的旧名引用）：
   - `check-*`：门控/验证入口（静态一致性、执行收口或观测报告谓词），可单独 `make`，有明确退出码判据；**L1 `_locked-check` 依赖必须全部为 `check-*`**；新建门控一律 `check-<对象>`。
   - `test-*`：测试驱动/执行套件（供 check-* / L2 / L3 聚合调用或手动调试），**不是独立门控名、不得进入 L1 `_locked-check`**；现役白名单 `test-codegen`、`test-elf`、`test-m6`、`test-picolibc-smoke`、`test-repro`；新增正式门控用 `check-*`，新增纯测试驱动须显式更新白名单与文档。
   - 禁止门控名：`validate-*`、`<对象>-check`（如 `manifest-check`）；旧名直接删除，**不保留兼容 alias**（用户 2026-12-19 裁定）。
   - 脚本落点：跨组件/通用静态门控 → `sdd/tools/check_*.py`；仓库/流程/清单/目录/新鲜度/运行产物门控 → `sdd/flow/check_*.py`；组件专用探针/测试驱动可留在组件目录（`sim/tools`、`tdd/tools`、`hdl/tools`、`kernel/tests`、`toolchain/tools` 等）；跨组件门控（如 syscall ABI 检查）应放 `sdd/tools`。新门控须在 Process-07 表登记层次/脚本实际路径，归属 L1 则同时入 `_locked-check`。
2. 小范围归一（`Makefile`）：
   - `manifest-check` → `check-manifest`（`sdd/flow/manifest_check.py` 不变），更新所有内部依赖（`fetch`/`fetch-refs`/`apply-series`/`_locked-build-*`/`_locked-check` 等）、`.PHONY`、help 文本；**删除 `manifest-check` 目标，不保留 alias**；
   - `validate-vectors` → `check-vectors`（脚本 `tdd/tools/validate_vectors.py` 不变，路径不搬），更新 `.PHONY`/help/`_locked-check`；**删除 `validate-vectors` 目标，不保留 alias**；
   - `validate-encoding` → `check-encoding`（脚本 `sdd/tools/validate_encoding.py` 不变），更新 `.PHONY`/help/`_locked-check`；**删除 `validate-encoding` 目标，不保留 alias**；
   - 同步更新当前活引用（非历史）：`sdd/process/Process-07`、`tdd/README.md`、`tdd/INVENTORY.md`、`tdd/inst/inventory.md`、`tdd/inst.yaml`、`docs/execution-environment-tiers.md` 及脚本/docstring 中指向旧目标名的当前说明（如 `tdd/tools/check_case_ledger.py`、`tdd/tools/check_tests_index.py`、`sdd/tools/check_contract_spec_facts.py` 的标签字符串按需），确保无活引用指向已删目标；不改 ADR/归档/已合并任务书/changelog 历史条目（历史文本不改写，完成区列出保留项）。
   - 其余 `test-*` 白名单与既有 `check-*` 目标名不改；不大规模搬家。
3. 新增 L1 机械门控 `check-gate-naming`：
   - 脚本 `sdd/flow/check_gate_naming.py`，在 Makefile 增 `check-gate-naming:` 目标并加入 `_locked-check`、`.PHONY`、help；在 Process-07 gate 表新增对应 L1 行（源路径指向脚本）。
   - 断言（全部基于现场解析 Makefile，非写死清单）：① `_locked-check` 依赖非空、无重复、全部匹配 `check-*`；② Makefile 顶层目标不得出现 `validate-*` 或 `*-check`（无任何白名单 alias）；③ 顶层 `test-*` 目标集合 ⊆ 现役白名单；④ 三个旧名 `manifest-check`/`validate-vectors`/`validate-encoding` 均不得再作为目标存在；⑤ 三个新目标 `check-manifest`/`check-vectors`/`check-encoding` 存在且（前两者？全部）在 L1 依赖中（按规范它们都是 L1）。
   - `--self-test`：内置 fixture good + 反例注入（L1 出现 `validate-foo`/重复项、顶层新增 `test-foo`/`validate-foo`/`foo-check`、旧名 `validate-vectors` 或 `manifest-check` 目标回潮、新目标缺失或不在 L1）各自可达 FAIL，good 回绿。
4. 证据脚本落运行期证据目录内 `run.sh`：默认段校验新目标存在、旧名目标不存在（`make -n`/dry-run 或解析拒绝）、门控自测、`make check`；注入段（改动 Makefile 或 fixture：如把 `check-vectors` 依赖改成 `validate-vectors`、新增 `test-foo`、回潮旧名目标、删新目标）→ `check-gate-naming` 红 → `cp`+md5 还原 → 回绿；主工作树拒绝 rc=2；变更集口径。
5. 门控：`make check-gate-naming`、`make check-manifest`、`make check-vectors`、`make check-encoding`（各 rc=0，且旧名目标不存在）、`make check-knowledge-refs`/`check-dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-index-blobs`/`check-test-reports`/`make check`（既有基线红逐行归因）；完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 验收标准

1. Process-07 明文规定 `check-*`/`test-*` 命名、禁止项（旧名不留 alias）与脚本落点规则；规范可机械执行。
2. 三个 L1 例外更名完成、旧名目标已删除（无 alias）、内部依赖与当前活引用全用新名；其余目标不改名。
3. `check-gate-naming` 进 L1，`--self-test` 与证据注入可达 FAIL、还原回绿；`make check` 通过或既有基线红逐行归因。
4. 证据脚本默认+注入 rc=0、主工作树拒绝 rc=2、变更集仅声明文件；完成区/审阅记录格式合规。

## 约束

- 允许改：`Makefile`、`sdd/flow/check_gate_naming.py`（新增）、`sdd/process/Process-07-门控分层规范.md`、`tdd/README.md`、`tdd/INVENTORY.md`、`tdd/inst/inventory.md`、`tdd/inst.yaml`、`docs/execution-environment-tiers.md`、必要的当前活引用脚本注释/标签（`tdd/tools/check_case_ledger.py`、`tdd/tools/check_tests_index.py`、`sdd/tools/check_contract_spec_facts.py`）、本任务书；不改 spec/contracts/组件补丁/版本号；不改 ADR/归档/已合并任务书/changelog 历史条目；不 commit/push；不搬家/不改名其它脚本与目标；不升版本号。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认+注入全 PASS、rc=0（自测 11/11；4 类 Makefile 注入→`check-gate-naming` 红→`cp`+md5 还原回绿）；`make check-gate-naming`/`check-manifest`/`check-vectors`/`check-encoding` 均 rc=0；旧名 `make -n` 各 rc=2（No rule to make target）；主工作树执行证据脚本拒绝 rc=2。
**修改文件**：`Makefile`；新增 `sdd/flow/check_gate_naming.py`；`sdd/process/Process-07-门控分层规范.md`；`tdd/README.md`；`tdd/INVENTORY.md`；`tdd/inst/inventory.md`；`tdd/inst.yaml`；`docs/execution-environment-tiers.md`；`tdd/tools/check_case_ledger.py`；`tdd/tools/check_tests_index.py`；`sdd/tools/check_contract_spec_facts.py`（标签）；本任务书。未改历史：`.tao/archive/**`、`.tao/adr/**`、已合并任务书、`*/changelog.md` 与组件补丁历史注释（按约束保留）。
**验收结果**：L1 直接门控 `check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_index_blobs`/`check_test_reports`/`check_contract_spec_facts`/`check_issues`/`compileall sdd/flow` 均 rc=0；`make -k check` 其余全 PASS（含 `check-gate-naming`），仅两处非本任务缺陷红：`check-no-residue`（未提交新增 `sdd/flow/check_gate_naming.py` 命中 `*_gate*` 模式；临时 index 模拟入库后该门控 PASS）、`check-temp-dirs`（其它任务陈旧临时目录 1 项，只报告不删）。
**新发现/坑**：① `check-no-residue` 的 `*_gate*` 模式会命中未入库的 `check_gate_naming.py`，提交后（tracked）即绿；② 门控解析 Makefile 须排除 `_locked-*` 内部目标与宏体，顶层集合 = 显式规则 ∪ `GATE_LOCKED_TARGETS` 生成目标，`.PHONY` 仅作声明集合（防「只留 .PHONY 无规则」假存在）。
**遗留问题**：`make check` 两处红见验收结果（`check-temp-dirs` 待收尾清理其它任务目录；`check-no-residue` 提交后自然转绿）；未 commit/push。

## 审阅记录

### 第 1 轮 engineer 自审

- 改动逐行审查：`check_gate_naming.py` 的 `_logical_lines` 跳过 recipe/`define` 宏体并拼接续行；目标集合 = 显式规则 ∪ `GATE_LOCKED_TARGETS`（eval 生成），`.PHONY` 仅纳入声明集合用于禁名/白名单检查、新目标存在性按显式规则判定，避免「仅 .PHONY 无规则」假绿；五组断言与任务书一一对应，`--self-test` 11 例可分别翻转。
- 归一：`Makefile` 三目标更名且旧定义/`.PHONY`/help/内部依赖同步删除；无 alias；新增 `check-gate-naming` 入 `.PHONY`/L1/help。文档活引用更新覆盖任务书清单与两处 docstring；历史目录按约束未动。
- 注释/出处：新增注释只写契约指针、断言与踩坑事实，无任务号/日期/辩解句。
- 防造假：证据脚本默认/注入分离 phase 目录，注入用 `cp`+md5 对账，主工作树拒绝 rc=2，变更集 = 未提交 ∪ `$BASE..HEAD` 与声明文件 diff=0。
- 判决：无阻断 finding；状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核

- 档位：**WIP**（`**状态**` 为 `待验收`，reviewer 尚未验收）。
- 提交 1（engineer 文件）：`f2c4082afd03520176e70ae8a0d0f7d173668acd`，`WIP: m24-infra-029 门控命名规范与小范围归一`（11 文件，含新增 `sdd/flow/check_gate_naming.py`）。
- 文件集对账：变更集（`git status --porcelain -uall`）与完成区「修改文件」12 项逐项一致，无漏提/多提/越界；`git diff --cached --name-only` 对账通过。三旧名目标在 Makefile 中完全删除（无 alias 定义、无内部依赖残留、`.PHONY`/help/L1 无残留）；三新目标 `check-manifest`/`check-vectors`/`check-encoding` 存在且入 `_locked-check`；`check-gate-naming` 入 L1/`.PHONY`/help/Process-07 表，脚本存在、`--self-test` 11/11、真实 Makefile 解析 PASS。活引用无旧名残留（仅 Process-07 §1.2 禁止项规则文本，非活引用）；无 spec/contracts/data/版本号/补丁变更。
- 受管清单：`sdd/flow` 不在 `dir_guard_roots`、`tdd/.manifests.toml` `recursive=false`、仅改内容未增删 tdd 文件；`check_manifests_guard.py` rc=0 PASS。
- `check-no-residue` 提交后转绿（rc=0，新文件已 tracked）。

### 第 1 轮 reviewer 验收

**重跑记录（worktree 内，命令自身 rc）**：
- `make check-gate-naming` → `check-gate-naming: 165 top-level targets, 69 L1 prerequisites` / `PASS  gate target naming rules` / rc=0。
- `python3 sdd/flow/check_gate_naming.py --self-test` → `check-gate-naming self-test: 11/11 passed` / rc=0。
- `make check-manifest` → `manifest validation: PASS` / rc=0；`make check-vectors` → `validate_vectors: 156/156 m1 identities covered OK ...` / rc=0；`make check-encoding` → `validate_encoding: 263 条记录 OK` / rc=0。
- `make -n manifest-check` / `validate-vectors` / `validate-encoding` → `No rule to make target ...` / rc=2；`make -n check-manifest/check-vectors/check-encoding/check-gate-naming` → 各打印对应脚本 / rc=0。
- 运行期证据目录内的 `run.sh` 默认段 → `RESULT: PASS (phase=default)` / rc=0；注入段（4 路 Makefile 注入→红→`cp`+md5 还原→回绿）→ `RESULT: PASS (phase=inject)` / rc=0；主工作树执行同一 `run.sh` → `refusing to run in the main worktree` / rc=2。
- `make -k check` → rc=2，失败仅 `check-temp-dirs`（其它任务陈旧临时目录 1 项，非本任务、未删除）；`check-gate-naming` 在 `make check` 内 PASS。直接门控：`check_knowledge_refs` rc=0、`check_dirs` rc=0、`check_manifests_guard` rc=0、`check_task_number_refs --check` rc=0、`check_milestone_residue --check` rc=0、`check-index-blobs` rc=0、`check-test-reports` rc=0、`check_contract_spec_facts` rc=0、`check_issues` rc=0、`compileall sdd/flow` rc=0。
**独立注入（临时 Makefile 副本，`--makefile`）**：L1 重复项→`N1: duplicate ...` rc=1；`check-encoding` 仅删出 L1→`N5: required new target not in _locked-check` rc=1；顶层 `foo-check`→`N2: forbidden ... foo-check` rc=1；`validate-vectors` 回潮→`N2`+`N4` rc=1；L1 混入 `manifest-check`→`N1` rc=1；原 Makefile 复跑 `make check-gate-naming` rc=0。门控断言非恒真。
**非阻断 finding**：`GATE_LOCKED_TARGETS` 多次赋值/`+=` 未合并（只取首个赋值）；当前 Makefile 为单一 `=`，不影响本次验收；建议后续加固并补 self-test 用例。
**约束核验**：变更集 = 未提交 ∪ `$BASE..HEAD` = 12 文件，与完成区「修改文件」一致；三旧目标无 alias/无内部依赖/无 `.PHONY`/help 残留；三新目标 + `check-gate-naming` 在 L1/`.PHONY`/help/Process-07 表；无 spec/contracts/补丁/版本号/ADR/归档/changelog 越界；受管清单 rc=0；任务书无运行期/宿主路径；提交号 `f2c4082afd03520176e70ae8a0d0f7d173668acd`、`42f4e167a314a4bf734e7cde32837d11aab3c6e4` 真实存在；未 commit/push。
**快照对账**：写前 `git status --porcelain -uall` 空；11 个交付文件 md5 与写前快照一致，写后仅本任务书审阅记录改动，变更集仍 12 文件。
**判决**：Accepted（无阻断 finding）。

### reviewer 非阻断 finding 修复记录

- 修复：`sdd/flow/check_gate_naming.py` 改为按顺序合并解析 `GATE_LOCKED_TARGETS` 全部赋值（`=`/`:=`/`+=`/`?=`，含续行），有效值重复项新增 `N6` 断言、不支持目标类别新增 `N7` 断言。
- 自测：新增 `+=` 续行追加 `validate-vectors` / `foo-check` / `test-foo` / 重复项 / 普通非 `check-*` 目标、`:=` 覆盖为旧名、合法 `+=` 续行追加 `check-*` 共 7 例（`--self-test` 计数 18/18 rc=0；反例各达 FAIL、合法追加回绿）。
- 复验：`make check-gate-naming` rc=0；运行期证据目录内 `run.sh` 默认段与 `--inject`（含 `+= validate-vectors` 注入）rc=0；主工作树执行拒绝 rc=2；L1 直接门控全 rc=0；`make -k check` 仅余他任务陈旧临时目录与他任务在跑 worktree 未入台账类红（均非本任务，归因不删）。状态保持 `待验收`；未 commit/push。

### 第 2 轮 reviewer 复审

**重跑记录（worktree 内，命令自身 rc）**：
- `python3 sdd/flow/check_gate_naming.py --self-test` → `check-gate-naming self-test: 18/18 passed` / rc=0。
- `make check-gate-naming` → `165 top-level targets, 69 L1 prerequisites` / `PASS  gate target naming rules` / rc=0。
- `make check-manifest` / `check-vectors` / `check-encoding` → `manifest validation: PASS` / `validate_vectors: 156/156 ...` / `validate_encoding: 263 条记录 OK` / 各 rc=0；`make -n manifest-check`/`validate-vectors`/`validate-encoding` 各 rc=2。
- 运行期证据目录内的 `run.sh` 默认段 → `RESULT: PASS (phase=default)` / rc=0；`--inject`（5 路，含 `GATE_LOCKED_TARGETS += validate-vectors`）→ `RESULT: PASS (phase=inject)` / rc=0；主工作树执行同一 `run.sh` → rc=2。
- `make -k check` → rc=2，失败仅 `check-milestones-fresh`（`VIOLATION: R1: m24-llvm-007: 有 worktree 但未列入...`，他任务）与 `check-temp-dirs`（其它任务陈旧临时目录 1 项，非本任务、未删除）；`check-gate-naming` 在 `make check` 内 PASS。
- 直接门控：`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-index-blobs`/`check-test-reports`/`check_contract_spec_facts` 均 rc=0；`compileall sdd/flow` rc=0。
**加固独立验证（临时 Makefile 副本，`--makefile`）**：
- 在 `$(foreach ...eval...)` 行前插入 `GATE_LOCKED_TARGETS += validate-vectors` → `N2`+`N4`+`N7` rc=1，且 `make -qp` 数据库确有 `validate-vectors:` 目标（真实目标，非解析假象）；`+=` 续行同 → rc=1。
- `+= test-foo` → `N3`+`N7` rc=1；`+= foo` → `N7` rc=1；`+= check-extra`（合法）→ PASS rc=0。
- `GATE_LOCKED_TARGETS ?= validate-vectors` 追加在既有 `=` 之后 → PASS rc=0（`?=` 不覆盖已定义值）；`?=` 作为首个赋值 → `N2`+`N4`+`N7` rc=1；`:=` 覆盖 → 同上 rc=1。
- 原 Makefile 复跑 → `make check-gate-naming` rc=0；临时副本已删除，仓库 Makefile md5 未变。
**finding 处置**：第 1 轮非阻断 finding 已闭环（解析器按序合并 `=`/`:=`/`+=`/`?=` 全部赋值，新增 N6 重复项/N7 类别断言，self-test 18/18）。新增文档级非阻断 finding：Process-07 gate 表行仍写「十类反例注入」且未列 N6/N7（实际 17 注入 + good =18），不影响门控行为，建议 architect 收尾时同步。
**约束核验**：变更集 = 未提交 ∪ `$BASE..HEAD` = 12 文件（原 11 + 任务书），无新增文件；仅脚本与任务书改动，其余 10 文件 md5 与第 1 轮一致；无 spec/contracts/补丁/版本号/ADR/归档/changelog 越界；脚本与任务书无运行期/宿主路径；`git diff --check` rc=0；状态 `待验收`；未 commit/push。
**快照对账**：写前 `git status --porcelain -uall` 为 `M sdd/flow/check_gate_naming.py` 与 `M 本任务书`；写后仅本任务书新增第 2 轮记录，脚本 md5 未再变化，变更集仍 12 文件。
**判决**：Accepted（无阻断 finding）。

### 交叉复核（architect，/complete 步骤 2.5）

**判决**：Accepted（无阻断 finding）。

**关键核验**：
- 旧名三目标在 `Makefile` 完全删除（无 alias/内部依赖/`.PHONY`/help 残留）；全仓 `grep` 仅剩 Process-07 规则文本、`check_gate_naming.py` 自身 N4 清单与其它已合并任务书历史记录（按约束不改）。
- 三新目标 `check-manifest`/`check-vectors`/`check-encoding` 与 `check-gate-naming` 均入 `_locked-check`/`.PHONY`/help；`_locked-check` 69 项依赖全为 `check-*`。
- 脚本按序合并 `=`/`:=`/`+=`/`?=` 全部赋值，新增 N6（重复项）/N7（不支持类别）；`--self-test` 18/18 rc=0（16 反例 + 1 合法追加 + good 控制）；`make check-gate-naming` rc=0（165 top-level targets / 69 L1 prerequisites）。
- 直接门控 `check_knowledge_refs`/`check_task_number_refs --check`/`check_manifests_guard` 均 rc=0；变更集 = 未提交 ∪ `$BASE..HEAD` = 12 文件，与完成区「修改文件」逐项一致；无 spec/contracts/补丁/版本号/ADR/归档/changelog 越界；脚本/文档无运行期/宿主路径、无任务号引用；提交号 `f2c4082afd03520176e70ae8a0d0f7d173668acd`、`42f4e167a314a4bf734e7cde32837d11aab3c6e4` 真实存在。

**doc finding 处置**：Process-07 gate 表 `check-gate-naming` 行「十类反例注入」→「16 类反例注入 + 1 类合法追加，共 18/18，含 N6 重复项 / N7 不支持目标类别」，与实际 `--self-test` 对齐（只改计数/注入说明，不改规则/实现/既有事实）。

**提交**：脚本加固提交 `555d8a91a0a323f8e6a940935540d7a427e4293c`（`m24-infra-029: 加固 GATE_LOCKED_TARGETS 解析与自测`）；本记录 + Process-07 修正为次一提交。
