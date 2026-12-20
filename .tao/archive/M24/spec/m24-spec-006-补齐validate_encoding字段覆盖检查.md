# m24-spec-006: 补齐 validate_encoding 字段覆盖检查

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（sdd 编码校验工具）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #65（局部复现）：`sdd/tools/validate_encoding.py` 没有实现文档所说的字段覆盖检查；现有 263 条编码数据无误。需补齐字段覆盖校验（如按 `sdd/data/opcodes.yaml` / 契约定义检查每条指令所有字段被覆盖、无遗漏/重叠/越界），并确保现有数据通过、负例/注入能失败。

## 目标 / 范围

1. 先读 `sdd/tools/validate_encoding.py`、相关规范/契约/数据（`sdd/data/opcodes.yaml`、编码契约/文档）确认文档承诺的字段覆盖检查口径；写能失败的本地负例/自测（例如人为遗漏某字段/越界字段在测试 fixture 上必须报错）。
2. 实现字段覆盖检查，保持现有 263 条数据通过；明确失败信息（文件/指令/字段）；不改 `opcodes.yaml` 数据与其它编码语义；不升 spec 版本号；如工具接入 Makefile 门控/自测需最小同步并记录。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：在测试 fixture/校验器临时副本制造字段遗漏或重叠使检查红，还原回绿；验证现有真实数据无 regression。
4. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`validate-encoding`/相关 spec 门控/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`sdd/tools/validate_encoding.py`（及必要测试/文档/任务书）；不改 `sdd/data/opcodes.yaml` 语义/其它组件；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：通过 39/39（运行期证据目录内的 `run.sh` 默认+注入，rc=0）；fixture 自测 7/7 通过（修复前 3/7，遗漏/覆盖缺口/越界/固定位占用为红）；真实数据 `validate_encoding: 263 条记录 OK`。
**修改文件**：`sdd/tools/validate_encoding.py`、`sdd/tools/test_validate_encoding_fixtures.py`（新增）、`.tao/tasks/M24/m24-spec-006-补齐validate_encoding字段覆盖检查.md`
**验收结果**：
- 字段布局检查：字段位域合法（[31:0]）、互不重叠、不占用 mask 固定位、覆盖 mask 未固定的全部 32 位；失败信息含文件/记录/指令/字段；原 263 条数据无 regression。
- 门控 rc=0：`validate-encoding`、`check-opcodes-repro`、`check-scope`、`check-rule-refs`、`check-legality-invariants`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`；证据脚本主工作树拒绝 rc=2；变更集=未提交∪`$BASE..HEAD` 仅声明文件。
- 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原）：字段遗漏/字段重叠/占用 mask 固定位各 rc=1（含指令/字段/文件），还原 md5 一致后均回 rc=0；源 `opcodes.yaml` md5 未变。
- `make -k check` 基线红逐行 diff 一致（基线 worktree 取 `$BASE`，现场计数与基线逐行 diff 一致，均 rc=2）：`check-patch-tree`（共享源码树，problem 数现场派生）、`check-isa-coverage`（LLVM 矩阵漂移）、`check-cfx-aliases`（DADAO-12 行号漂移）、`check-milestones-fresh`（m24-testcases-017 worktree 已建但台账待开始）、`check-temp-dirs`（陈旧临时目录）；均基线既有、与本任务无关（KNOWN-RED）。
**新发现/坑**：原 docstring 声称字段覆盖但实现仅有重叠检查，且 mask 位是固定位、字段应覆盖其补集；原重叠检查遇非法位范围先抛异常而非报字段错误，已交由范围校验统一报错；覆盖检查须同时判字段不占固定位与无遗漏。
**遗留问题**：`make -k check` 上述基线红未在本任务处理；建议立项清理陈旧临时目录并复核 LLVM 矩阵/共享源树/契约行号漂移。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`sdd/tools/validate_encoding.py`、`sdd/tools/test_validate_encoding_fixtures.py` 逐行复查。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 docstring 声称“覆盖 [mask] 中为 1 的位”与 mask 固定位语义相反 | ✅已修 | 改为“字段位域合法、互不重叠、不占 mask 固定位，且覆盖 mask 未固定全部 32 位”并修正重复编号 | 263 条真实数据 rc=0；遗漏/固定位注入各 rc=1 |
| F2 非法位范围在重叠检查中先抛 ValueError（traceback），未给字段级错误 | ✅已修 | `check_fields_non_overlapping` 跳过非法范围，交由字段范围检查报错；错误行加文件路径前缀 | fixture `out_of_range`：rc=1、含 `badfield`/`位范围超出边界`、无 traceback |
| F3 字段占用 mask 固定位无检查 | ✅已修 | 新增 `check_fields_coverage` 检测 `bits & fixed` 并报字段/位范围 | fixture `field_on_mask_fixed` 与固定位注入 rc=1 |
| F4 证据脚本/测试计数或断言恒真 | ✅已修 | 计数由 yaml/fixture/baseline 现场派生；基线取 `$BASE` 独立 worktree 并列 diff；注入含 md5 变更与还原对账、独立 phase 目录；各断言可达 FAIL | 运行期证据目录内 `run.sh` 39/39 PASS，默认+注入 rc=0 |

**判决**：所有 finding 已修，无未修项 → 状态置「待验收」。

### 第 1 轮 architect 提交（engineer 返回后首次提交）

**档位**：WIP（最新 reviewer 尚未验收，状态 `待验收`）。
**提交号**：`4f7a6ee8381b0811325cca229c1067020daefe8d`
**文件集对账**：显式 staging 恰 3 文件（`sdd/tools/validate_encoding.py`、`sdd/tools/test_validate_encoding_fixtures.py` 新增、本任务书），与完成区「修改文件」逐项一致，无漏提/多提/越界；运行期 `run.sh` 非版本库跟踪，未入提交。`sdd/tools/` 不在 `[gate].dir_guard_roots` 且无 `.manifests.toml`，非受管目录，无清单登记义务；`make check-manifests-guard` PASS（rc=0）。

### 第 1 轮 reviewer 验收

**判决**：Accepted（带 4 条非阻断 finding，见文末）。

**重跑记录**（仓库根执行，路径均仓库相对）：
- `python3 sdd/tools/validate_encoding.py sdd/data/opcodes.yaml` → `validate_encoding: 263 条记录 OK`，rc=0
- `python3 sdd/tools/test_validate_encoding_fixtures.py` → 7/7 PASS，rc=0；BASE 版校验器跑同一 fixture → 3/7，rc=1（遗漏/覆盖缺口/越界/固定位为红）
- `make validate-encoding`/`check-opcodes-repro`/`check-scope`/`check-rule-refs`/`check-legality-invariants`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard` → 全 rc=0
- `python3 sdd/flow/check_task_number_refs.py --check`、`python3 sdd/flow/check_milestone_residue.py --check` → 均 PASS rc=0
- 运行期证据目录内的 `run.sh`（默认+注入）→ `run.sh: PASS (39/39 checks)`，rc=0；主工作树执行 → `run.sh: refusing to run in the main worktree (...)`，rc=2
- 变更集（未提交 ∪ `$BASE..HEAD`）= 3 文件（validator、fixture 新增、任务书），0 unexpected；`opcodes.yaml` 未改（md5 `c74d7065…` 前后一致）
- `make -k check`：基线（`BASE`）与当前 failure 签名逐行 diff rc=0（两次重跑 24/24、27/27，均 rc=2）；目标为 `check-patch-tree`/`check-isa-coverage`/`check-cfx-aliases`/`check-milestones-fresh`/`check-temp-dirs`，与本任务无关
**独立注入**（非 engineer 数据注入点）：禁用 `check_fields_coverage` 的遗漏检测（cp+md5 备份/还原）→ fixture 5/7 rc=1；重跑 `run.sh` → `run.sh: FAIL (5/39 check(s))`，rc=1；还原 md5 `afaa399c…` 相等 → fixture 7/7 rc=0、`run.sh` 39/39 rc=0。
**快照对账**：注入前后 `git status --porcelain -uall` 均为空；`validate_encoding.py` md5 `afaa399c…`、`test_validate_encoding_fixtures.py` `4c0f6fec…` 前后一致；写入本记录后仅任务书 1 处修改（预期）。
**约束核验**：只改声明 3 文件；未改 `opcodes.yaml` 语义/其它组件/版本号；未 commit/push；完成区无运行期/宿主路径；代码注释无任务号/日期/辩解句；字段布局独立重算 263 条 0 bad，非法位范围/格式无 traceback，报错含文件/记录/指令/字段；自测 7 项非恒真，与契约表（mask 固定位=opcode/opx、字段覆盖补集）一致。
**非阻断 finding**：
- F1 完成区「当次 40 行/24 problem」与本次重跑（24→27 行、6→8 problem）不一致；共享树/临时目录动态、非门控读取值，建议收尾改「现场计数+diff 一致」措辞。
- F2 `check_fields_non_overlapping` 用 `f['name']`，字段缺 `name` 时 traceback（预存行为，非本任务「非法位范围/格式」验收面）；建议后续统一 `.get('name','?')`。
- F3 fixture 自测未接入 Makefile L1（任务为条件性要求）；建议后续纳入 `validate-encoding`/自测目标。
- F4 `run.sh` 基线 diff 含共享树动态计数，并发变更可能假红；本次两次均过，建议夜间关注。
**合并前置**：分支落后 master（merge-base `ad4e149…` / master `d36226f…`），合并前需 rebase 并重跑受影响门控。

### 交叉复核（architect，/complete 步骤 2.5）

**复核判决**：Accepted 维持（无阻断项，不返工）。

**关键核验**：
- 提交号真实存在：`4f7a6ee8381b0811325cca229c1067020daefe8d`、`0e4bcc2c8f11aa6bc0a40e96cc133cc4136551a7` 均 `git cat-file -t` = commit。
- 重跑复验：`validate_encoding.py sdd/data/opcodes.yaml` → 263 条 OK rc=0；fixture 自测 7/7 PASS rc=0，与 reviewer 记录一致。
- 变更集（未提交 ∪ `$BASE..HEAD`）= 3 文件（validator、fixture、任务书），与完成区「修改文件」逐项一致；`opcodes.yaml` 不在变更集。
- `check_task_number_refs.py --check` rc=0；`sdd/tools/` 不在 `dir_guard_roots` 且无 `.manifests.toml`，非受管目录，无清单义务；代码/注释无任务号/日期/辩解句，未升版本号。

**4 条 finding 处置**：
- F1 文档措辞 → 已修：完成区该句改「现场计数与基线逐行 diff 一致」措辞，去除硬编码动态计数（40 行/24 problem 等）。
- F2 `f['name']` traceback → 后续项，不阻断、不改实现（预存行为，非本任务验收面）。
- F3 fixture 未接入 Makefile L1 → 后续项，不阻断（任务为条件性要求）。
- F4 `run.sh` 基线 diff 含共享树动态计数 → 后续项，夜间关注。
