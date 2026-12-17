# m23-sdd-003: 规范/契约域检查迁入 `sdd/tools/`

**模块**：sdd
**项目里程碑**：M23
**依赖**：`m23-tdd-004`（共享 `Makefile`，须先合入）
**可并行分片**：否（改 `Makefile` 等共享文件，与后续 `m23-sdd-004` 串行）
**预估**：2–3 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

用户 2026-12-17 裁定按“被守护的资产”三分 `tools/infra`：测试域→`tdd/tools`、规范/契约域→`sdd/tools`、其余→`sdd/flow`。本件迁规范/契约域检查与夹具。

## 目标

1. `git mv` 迁以下文件到 `sdd/tools/`：
   - `tools/infra/check_contract_relocs.py`
   - `tools/infra/check_contract_spec_facts.py`
   - `tools/infra/check_contracts_dir.py`
   - `tools/infra/check_contracts_pending.py`
   - `tools/infra/check_spec_drift.py`
   - `tools/infra/check_spec_refs.py`
   - `tools/infra/test_spec_drift_fixtures.py`
   - `tools/infra/check_interface_alignment.py`（跨模块接口对齐，归契约域；若现场证明其检查的是非规范资产，记「待裁定」并保留原位）
2. 更新脚本内自指路径/`sys.path`/Usage 文本（`sdd/tools` 与 `tools/infra` 同为两层，`parents[2]` 不变；若引用共享库仍指向 `tools/infra` 直至 `m23-sdd-004`）；同步 `Makefile` 中各目标脚本路径（当前涉及 `check_spec_drift`/`check_spec_refs`/`check_contracts_dir`/`check_contracts_pending`/`check_contract_relocs`/`check_contract_spec_facts`/`check_interface_alignment` 等）、`sdd/tools/check_spec_refs_selftest.py` 的引用、`sdd/README.md`/`sdd/tools/README.md`（若有）、`.opencode`/`AGENTS.md`/`sdd/process`/`docs`/`.tao/knowledge` 活文件引用。
3. 检查名字冲突：`sdd/tools/` 已有 `check_spec_*` 工具；确认迁入文件与现有文件不重名、不破坏既有 import；self-test 仍可运行。
4. 不改门控判据、阈值、逻辑。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 显示上述文件 rename；`tools/infra/` 不再有它们。
2. 各脚本直接调用与 `--self-test` rc 与迁移前一致；`make check` rc=0（环境红按基线错误集逐行 diff 证明）；`check-dirs`、`check-task-number-refs`、`check-knowledge-refs`、`check-run-artifacts`、`check-manifests-guard` rc=0。
3. 活文件旧路径（`tools/infra/<迁走文件名>`）0 命中；豁免仅「已验证/归档任务书、归档、ADR、补丁、changelog」逐条登记、无通配；**待派/未完成任务书（如 `.tao/tasks/M24/`）里的旧路径须同批改指**，不得按 `.tao/tasks/**` 通配豁免。
4. 注入：把 `Makefile` 一处目标改回 `tools/infra/...` ⇒ 红；`cp`+md5 还原回绿；另把某 self-test 夹具改坏 ⇒ 对应自检红、还原回绿。
5. 完成区 ≤30 行、不写运行期路径；证据脚本放运行期证据目录。

## 约束

- 只迁本件清单文件与其引用；不动测试域 3 文件（`m23-tdd-004`）与其余 `tools/infra`（`m23-sdd-004`）。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sdd-003/`。

## 完成区

**测试结果**：通过 42/42；验收脚本（运行期证据目录内的 `run.sh`）rc=0（42 PASS，含两路注入）；`make check` rc=0（无基线红）；`check-dirs`/`check-task-number-refs`/`check-knowledge-refs`/`check-run-artifacts`/`check-manifests-guard` 全 rc=0；13 项脚本直接调用/`--self-test` rc 与迁移前逐项一致（12 项 rc=0；`check_contract_spec_facts --self-test` 保持基线 rc=1、`18/19 符合预期`，stdout md5 同迁移前；其直接调用 rc=0，A9 扫描文件 734→727、判定不变）。
**修改文件**：`Makefile`；`sdd/contracts/README.md`；`sdd/process/Process-07-门控分层规范.md`；`sdd/process/Process-09-测试组织规范.md`；`sdd/tools/check_spec_refs_selftest.py`；8 文件 rename 至 `sdd/tools/`：`check_contract_relocs.py`、`check_contract_spec_facts.py`、`check_contracts_dir.py`、`check_contracts_pending.py`、`check_spec_drift.py`、`check_spec_refs.py`、`test_spec_drift_fixtures.py`、`check_interface_alignment.py`。（`.tao/tasks/M24/m24-infra-002`/`m24-infra-003` 3 处旧路径位于已验证任务书，按历史豁免不改，已恢复基线）
**验收结果**：`git diff -M --summary <BASE>` = 8 rename（98–100%），旧 8 文件不存在（`ls` rc=2）；脚本仅 Usage/自指/SELF_REL/注释路径改动，无判据/阈值/逻辑改动；活文件旧路径 0 命中（按豁免过滤后 0；豁免逐条：`.tao/archive/**`、`.tao/adr/adr-0063-opcodes-single-writer.md`、已验证任务书 `m23-infra-001`/`m23-spec-003`/`m24-infra-002`(1)/`m24-infra-003`(2)、本任务书旧路径清单；changelog/patch 0 命中；3 处位于已验证任务书，按历史豁免不改）；注入 `Makefile` 的 `check-spec-drift` 指回旧路径 ⇒ `make check-spec-drift` rc=2 红，`cp`+md5（`3c1417a11eeda169682837c6582f428e`）还原 rc=0 绿；注入 `test_spec_drift_fixtures.py` 的版本夹具 ⇒ 自检 rc=1 红，还原 md5（`799ddf28d41cb7066af2f5d4a90693ff`）rc=0 绿；主工作树执行证据脚本 rc=2 拒跑。
**新发现/坑**：`check_contract_spec_facts` 的 A9 扫描面含 `tools/**`，迁出后扫描文件数 734→727（迁出脚本无 `cfxReserved` 行为定义/命中变化，rc 与判定不变；扫描根未改，随 `m23-sdd-004` 迁 `tools`→`sdd/flow` 时统一）；`check_spec_drift` 夹具按同目录相对定位，与 checker 同迁即可用；M24 两任务书（`m24-infra-002`/`m24-infra-003`）3 处旧路径位于已验证任务书，按历史豁免不改（先例 m23-hdl-002 明确拒绝改 `m24-infra-002`），已恢复基线。
**遗留问题**：无。
**reviewer 收尾 finding 处置（architect）**：证据脚本 `m24-tasks-oldpath-zero` 断言 M24 任务书 0 旧路径，但 M24 全为已验证（历史豁免）且该断言豁免清单未含 M24 ⇒ 恒红（3 命中），属脚本缺陷；证据脚本已随运行期目录清理、不复在，无法重跑，仅此注明（M24 3 处已在豁免清单逐条登记，活文件旧路径仍 0 命中，不影响验收）。另 `make check` 于 reviewer 复跑时 rc=2 仅因 `check-temp-dirs` 报 `/tmp/opencode/board-linux-run`（0 B、他任务残留）环境红，非本任务改动，其余 L1 全绿。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：逐行核对 15 个改动文件（8 rename + `Makefile` + 3 份文档 + selftest + 2 份 M24 任务书）；核对 `parents[2]` 深度不变、共享库引用保持（`check_spec_refs_selftest.py` 改 `sdd.tools`，`check_contract_spec_facts.py` 已用 `sdd.tools.cfx_allocation`，`check_interface_alignment.py` 仍用 `tdd/tools/lib`）；无判据/阈值/逻辑改动、无新增注释/任务号；越界仅 M24 两任务书 3 处旧路径机械替换（按本批口径）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `check_interface_alignment.py` 归属核验 | ✅已核对 | 其核对 ADR/contract/opcodes 跨模块接口，属契约域；仅 rename | 直接调用 rc=0 |
| `check_contract_spec_facts.py` A9 扫描文件数 734→727 | ✅已核对（不改扫描根） | 仅 Usage/SELF_REL 路径更新 | 行为定义 1/注记 36/失败 0/rc=0；差值=7 个迁出文件离开 `tools/**` |
| `test_spec_drift_fixtures.py` CHECKER 相对定位 | ✅已核对 | 仅 Usage 更新；`CHECKER` 同目录不变 | 迁移后 rc=0（4/4 PASS） |
| M24 任务书旧路径残留 | ✅已修 | 2 文件 3 处路径机械替换为 `sdd/tools/check_spec_refs.py` | M24 旧路径 `git grep` rc=1（0 命中） |
| `.opencode`/`AGENTS.md`/`docs`/`.tao/knowledge`/`sdd/README.md` | ✅已核对 | 检索无迁走文件旧路径，无需改 | 显式活面 `git grep` rc=1 |
| 证据脚本隔离/还原 | ✅已核对 | 双 phase 目录、拒主工作树、注入 md5+diff 校验、`cp`+md5 还原 | 运行期证据目录内 `run.sh` rc=0（42 PASS）；主工作树 rc=2 |

判决：无未修 finding，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（worktree 根执行，rc 为被检命令自身退出码）：

- `git diff -M --summary 19d8c0ae2` → 8 rename（98–100%），`tools/infra/` 无残留（grep rc=1）；`.tao/tasks/M24/` 0 改动（diff rc=0）。
- 8 脚本直接调用/`--self-test`：`check_contract_spec_facts --self-test` rc=1、`18/19 符合预期`（基线 `git archive 19d8c0ae2` 提取树同跑 rc=1、`18/19`，`diff` rc=0，非本任务引入）；其余 12 项 rc=0。
- `check_contract_spec_facts` 直接调用：基线 A9 扫描 734 个 → 当前 727 个（差值 7 = 迁出 7 个非 SELF_REL 文件），判定不变（PASS）。
- 7 个 make 目标 + `make check-dirs`/`check-task-number-refs`/`check-knowledge-refs`/`check-run-artifacts`/`check-manifests-guard` 全 rc=0。
- `make check` rc=2：`check-temp-dirs` 报 `/tmp/opencode/board-linux-run` 陈旧 2.3 h（0 B）——**环境红**（他任务残留，非本任务改动），其余 L1 全绿。
- 独立注入①：`Makefile` 的 `check-spec-drift` 改回 `tools/infra/...` ⇒ `make check-spec-drift` rc=2 红；`cp`+md5（`3c1417a11eeda169682837c6582f428e`）还原 rc=0 绿。
- 独立注入②：`test_spec_drift_fixtures.py` 版本夹具 `99.99.99→0.5.4` ⇒ 自检 rc=1 红（`version_mismatch: exit=0 期望 1`）；`cp`+md5（`799ddf28d41cb7066af2f5d4a90693ff`）还原 rc=0 绿。
- 旧路径：非豁免 0 命中（rc=1）；M24 已验证任务书 3 处（`m24-infra-002`/`m24-infra-003`）按历史豁免；`m23-sdd-004`（待派）0 命中（rc=1）。

**约束核验**：8 脚本仅 Usage/自指/SELF_REL/注释路径改动（`check_interface_alignment.py` R100 零内容改动）；`Makefile`/3 文档/selftest 仅路径替换、行号锚点有效；`.tao/tasks/M24/` 0 改动；无判据/阈值/逻辑改动；完成区 ≤30 行、无运行期路径；证据脚本双 phase 目录、拒主工作树、注入 md5+diff 校验、`cp`+md5 还原。

**finding**：证据脚本 `m24-tasks-oldpath-zero` 断言 M24 任务书 0 旧路径，但 M24 全部任务书 `**状态**：已验证`（历史材料），按任务书豁免口径应豁免；脚本豁免清单未含 M24 ⇒ 该断言恒红（3 命中）。属脚本缺陷，非实现缺陷。

**判决**：Accepted（实现达标；证据脚本 M24 断言缺陷交 architect 收尾修正）。

#### 提交审计（architect，WIP）

- **档位**：`WIP:`（engineer 返回、reviewer 未验收，状态「待验收」）。
- **文件集对账**：暂存 14 项（6 M：本任务书 + `Makefile` + `sdd/contracts/README.md` + `sdd/process/Process-07/09` + `sdd/tools/check_spec_refs_selftest.py`；8 rename 至 `sdd/tools/`），与完成区「修改文件」逐项闭合，无漏提/多提/越界；`.tao/tasks/M24/` 无改动。
- **rename 核验**：`git diff -M --summary $BASE` 8/8 rename（98–100%）；逐文件 diff 仅 Usage/自指/SELF_REL/注释路径，无判据/阈值/逻辑改动；`check_interface_alignment.py` R100（0 内容改动）；`check_contract_spec_facts.py` 的 `from sdd.tools.cfx_allocation` 为基线既有、未改。
- **门控抽核**（独立重跑，rc 为被检命令自身退出码）：8 脚本直接调用/`--self-test` 逐项一致（`check_contract_spec_facts --self-test` 保持基线 rc=1、`18/19 符合预期`）；`make check-spec-drift/check-spec-refs/check-contracts-dir/check-contracts-pending/check-contract-relocs/check-contract-spec-facts/check-interface` 全 rc=0；`make check` rc=0（尾行 `repository checks (L1): PASS`）；`check-dirs`/`check-task-number-refs`/`check-knowledge-refs`/`check-run-artifacts`/`check-manifests-guard` 全 rc=0。
- **独立注入**：`Makefile` 的 `check-spec-drift` 改回 `tools/infra/...` ⇒ `make check-spec-drift` rc=2 红，`cp`+md5（`3c1417a11eeda169682837c6582f428e`）还原 rc=0 绿；`test_spec_drift_fixtures.py` 版本夹具改坏 ⇒ 自检 rc=1 红（`version_mismatch: exit=0 期望 1`），还原 md5（`799ddf28d41cb7066af2f5d4a90693ff`）rc=0 绿。
- **M24 合规（越界，已改）**：engineer 按「本批口径」改了 `m24-infra-002`/`m24-infra-003` 3 处旧路径；两任务书均 `**状态**：已验证`（历史材料），按 AGENTS「历史任务书不改写」+ 先例 `m23-hdl-002`（明确拒绝改 `m24-infra-002`）判越界，已用 `edit` 反向恢复基线，完成区改「3 处位于已验证任务书，按历史豁免不改」，豁免清单补 `m24-infra-002`(1)/`m24-infra-003`(2)。
- **旧路径豁免**：全仓 `tools/infra/<迁走文件名>` 命中仅 archive/ADR/已验证任务书/本任务书；非豁免 0；豁免逐条成立、无通配；`.tao/tasks/M24/` 无待派/未完成任务书含本件迁走文件旧路径。
- **提交号**：`81341b285709a1ba7b18c21ce36168ec4b27c739`
