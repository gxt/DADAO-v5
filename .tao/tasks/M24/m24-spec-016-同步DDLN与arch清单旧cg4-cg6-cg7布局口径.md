# m24-spec-016: 同步 DDLN 与 arch 清单旧 cg4/cg6/cg7 布局口径

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-spec-015` 交叉复核遗留（不阻断）；`m24-spec-014/015` 已合入
**可并行分片**：否（共享 `docs/DDLN/`、`tdd/arch/` 文档）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-spec-015` 交叉复核披露（遗留，不阻断）：`tdd/arch/vast-arch-inventory.md` 与 `tdd/arch/README.md` 部分段落仍描述 0.8.1-rc 时代更深布局——`cg15` 入口记录字段序（0.8.2 重排）、`cg4`/`cg6`/`cg7` 语义（0.8.1 改 cg4=同步现场、cg6=内部空间描述、cg7=配置计数+scratch；`docs/DDLN/README.md` C002 摘要与 `DD-C002 §4/§6` 仍写旧 cg4 配置计数/cg6 暂存/cg7 空间描述）。需要对照现行 `sdd/spec/DADAO-12`、`contract-see` 及测试载体文档同步现行描述，历史/ changelog 记录保留标注。

## 目标 / 范围

1. 对照现行 `sdd/spec/DADAO-12-SEE-主管系统运行环境.md`（§3 共有寄存器/§4 cfx 寄存器/§5.3 异步入口）与 `sdd/contracts/contract-see.md`（现行 cg4/cg5/cg6/cg7/cg15 字段与语义），逐项审计并同步：
   - `tdd/arch/README.md`、`tdd/arch/vast-arch-inventory.md` 中 cg4/cg5/cg6/cg7/cg15 旧布局/字段序/语义（例如 cg4 同步现场字段、cg6 内部空间描述、cg7 配置计数+scratch、cg15 入口记录字段序按现行 spec 核对）；
   - `docs/DDLN/C-资源管理/DD-C002` §4/§6 与 `docs/DDLN/README.md` C002 摘要的旧 cg4 配置计数/cg6 暂存/cg7 空间描述；
   - 全仓 grep 其它现行非 spec 文档中同类旧 cg4/cg6/cg7/cg15 布局描述（历史 milestone/changelog/归档/ADR 不改；若历史段保留须标历史）；**不改 `sdd/spec/`、`sdd/contracts/`**（如需 spec 修订另行用户授权，记任务书待裁定）。
2. 仅改文档/测试清单文字，不改代码/测试脚本/补丁/spec/contracts/版本/manifest 数据/历史记录；若发现文档与 spec/contract 真实语义不一致，以现行 spec/contract 为唯一真源；如有无法判定项列任务书「待裁定」不擅自改语义。
3. 验证：门控 `check_knowledge_refs`/`check_manifests_guard`/`check_dirs --strict-worktrees`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check-test-reports`/`make check`（L1；环境红线逐行归因）；证据脚本 `run.sh` 落运行期证据目录内（默认+注入≥2路：回退旧 cg4/cg6/cg7 或 cg15 字段序→检查/门控 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 验收标准

1. 指定文档与全仓现行非 spec 文档的 cg4/cg6/cg7/cg15 旧布局描述已按现行 `DADAO-12`/`contract-see` 同步；`DDLN README` 与 `DD-C002 §4/§6` 与 `tdd/arch` 清单一致；历史段处置有据。
2. 无 spec/contracts/源码/补丁/测试脚本/manifest/版本改动；门控/证据（默认+注入+主树拒绝 rc=2）合规；无越界；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`tdd/arch/README.md`、`tdd/arch/vast-arch-inventory.md`、`docs/DDLN/README.md`、`docs/DDLN/C-资源管理/DD-C002*.md`、其它发现的现行非 spec 文档（改前在任务书自审列出）、运行期证据/日志。
- 不改 `sdd/spec/`（含 Toolchain-01）、`sdd/contracts/`、代码/补丁/测试脚本/manifest 数据/版本/历史归档/changelog/ADR 正文；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 待裁定（需用户授权改册，本任务不改）

- 若发现需改 `sdd/spec/`/`sdd/contracts/` 的真实语义不一致/缺漏，仅登记待裁定，不越权改册。
- 本任务未发现需改 spec/contracts 项；旧探针脚本（`m18qemu008/009`、`integ049t` 等）与 `idl/tools/idl_qemu_state.py` 仍按 0.8.1-rc/旧编号，属脚本/代码范围，已登记为遗留、不改。

## 完成区

**测试结果**：证据默认段 10/10 PASS、注入 4/4 PASS（回退旧 cg4/cg6/cg7 或 cg15 字段序 ⇒ wording FAIL ⇒ `cp`+md5 还原回绿）、最终段 6/6 PASS，`RESULT: PASS` rc=0；门控全绿（无 KNOWN-RED，rebase 后 `check_knowledge_refs`/`make check` 转绿 rc=0）。
**修改文件**：`.tao/tasks/M24/m24-spec-016-同步DDLN与arch清单旧cg4-cg6-cg7布局口径.md`、`tdd/arch/README.md`、`tdd/arch/vast-arch-inventory.md`、`tdd/arch/PLAN.md`、`tdd/arch.yaml`、`tdd/arch/modes.yaml`、`tdd/arch/umon/README.md`、`tdd/arch/hart/README.md`、`tdd/arch/pmem/README.md`、`tdd/arch/cache/README.md`、`tdd/arch/ptw/README.md`、`tdd/arch/common/env-README.md`、`tdd/data/cfx/README.md`、`tdd/tools/arch/README.md`、`docs/DDLN/README.md`、`docs/DDLN/C-资源管理/DD-C002-资源管理--共有寄存器模型.md`、`hdl/chipyard/README.md`、`idl/docs/trace-format.md`、`sim/gem5/README.md`、`toolchain/tests/unit/llvm/lit/MC/DADAO/README-m5.md`。
**验收结果**：运行期证据目录内的 `run.sh`：`RESULT: PASS` rc=0（默认 `wording`/change-set/out-of-scope/门控全 PASS、4 路注入 FAIL→md5 还原→回绿；主树运行 rc=2）；`make check` L1 rc=0（含 `check_knowledge_refs`，rebase 后转绿）。
**新发现/坑**：根 `README.md` M10 摘要、`Makefile` 注释、`hdl/tools/chipyard/gewu_entry/tb_gewu_entry.cpp` 与旧探针脚本仍含旧口径，属历史/非文档/脚本，未改；`toolchain` LIT 脚本注释仍写旧 `cg7`，脚本不改。
**遗留问题**：旧探针脚本按 0.8.1-rc/旧编号迁移（`m18qemu008/009`、`integ049t/050t/051t`、`async_094t`，`tdd/tools/arch/README.md` 已标历史口径）；`tdd/arch/power/power_vast.py` docstring 仍写旧 `cg7 写`（测试脚本范围外）；未发现需改 `sdd/spec/`/`sdd/contracts/` 项。

## 审阅记录

### 第 1 轮 engineer 自审

- 范围：除任务书、`tdd/arch/README.md`、`tdd/arch/vast-arch-inventory.md`、`docs/DDLN/README.md`、`docs/DDLN/C-资源管理/DD-C002*.md` 外，自审补充并同步的现行非 spec 文档：`tdd/arch/{PLAN.md,arch.yaml,modes.yaml}`、`tdd/arch/{umon,hart,pmem,cache,ptw}/README.md`、`tdd/arch/common/env-README.md`、`tdd/data/cfx/README.md`、`tdd/tools/arch/README.md`、`hdl/chipyard/README.md`、`idl/docs/trace-format.md`、`sim/gem5/README.md`、`toolchain/tests/unit/llvm/lit/MC/DADAO/README-m5.md`；无 spec/contracts/源码/补丁/测试脚本/manifest 数据/版本/历史正文改动，未 commit/push。
- 语义核对（DADAO-12 §3.5–§3.8/§4.7/§5.3 + contract-see §3/§6.2/§6.3）：`cg4` 同步现场（rc0–rc3 入口 + rc4/rc5 cause）、`cg5` 出口意图 rc0–rc3、`cg6` 16 块空间描述、`cg7` 配置/计数 rc0–rc6 + scratch 窗口（N=2..16）、`cg15` 入口记录 `rc0/1/2/3/4/5 = prev mode/prev cfx/prev intr mask/async cause ip/src frame/pending`、monitor 掩码 `cg15 rc2` 与 `cg8` 当前字段序、CG 写权限均已核对。
- 历史段：`hdl/chipyard/README.md` 6 个 0.8.1 布局前段落标题加「历史：0.8.1 布局前」并注明现行布局；`tdd/tools/arch/README.md` 旧探针条目加「历史口径说明」并逐条标旧编号；根 README M10 摘要、changelog、归档、ADR 未改。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `sim/gem5/README.md` 写 `cg5 rc3` 复位全 1（旧字段序） | ✅已修 | 改 `rc2` 复位全 1 | wording check 默认/最终 rc=0 |
| F2 `toolchain` README 写 `cg7` 空间/`cg6 rc63`/`cg5 rc10` | ✅已修 | 改 `cg6` space/`cg7 rc61`/`cg5 rc3` | wording check 默认/最终 rc=0 |
| F3 `idl/docs/trace-format.md` 写 `async_mask = cg15 rc3` | ✅已修 | 改 `cg15 rc2` | wording check 默认/最终 rc=0 |
| F4 `hdl/chipyard/README.md` 现行段 `cg4`/`cg5` 字段序旧、历史段未标历史 | ✅已修 | 改现行段字段序；6 段标题加「历史：0.8.1 布局前」 | wording check（历史段扫描）+ 注入 PASS |
| F5 `hart/pmem/umon/...` README 旧 `cg15 rc3`/`cg5 rc8–rc11`/旧布局 | ✅已修 | 同步现行布局并加历史注记 | wording check + 4 路注入 PASS |

- 防造假：4 路注入均真改文件（md5 变、`git diff --name-only` 非空）→ wording FAIL → `cp`+md5 还原（md5 相等）→ 回绿；主树运行 `run.sh` 返回 rc=2、未写产物。
- 语法/格式：文档无任务号/宿主路径；完成区无运行期/宿主路径；`git diff --check` 无空白错误。
- 判决：所有 finding 已修，标 `待验收`，返回主会话等待独立复核。

### 第 1 轮 architect 提交 + 文件集审核

- 档位：**WIP**（最新 reviewer 尚未验收，状态 `待验收`）；不 merge/push/删 worktree/改主台账/共享源树。
- 提交 1：`0cfa50b563eafedfc16c4097648d6810ac3d4799`（`WIP: m24-spec-016 同步 DDLN 与 arch 清单旧 cg4/cg6/cg7 布局口径`，20 文件，+133/−93）。
- 文件集对账：显式 staging 20 文件，与完成区「修改文件」逐一吻合（任务书 + 4 核心文档 + 15 现行非 spec 文档），无漏提/多提/越界、无未跟踪文件；无 `sdd/spec/`/`sdd/contracts/`/源码/补丁/测试脚本/manifest 数据/版本/历史正文改动。
- 关键核验：cg4（同步现场 rc0–rc5，rc2=prev intr mask/rc3=cause ip）、cg5（出口意图 rc0–rc3，rc2 复位全 1）、cg6（16 块空间描述）、cg7（配置/计数 rc0–rc6 + scratch N=2..16）、cg15（入口记录 rc0–rc5，rc2=mask）、monitor `cg15 rc2`、`cfx_hart cg8` 全 RO 字段序，均与 `DADAO-12 §3.5–§3.8/§4.7/§5.3`、`contract-see §3/§6` 一致；`hdl/chipyard/README.md` 6 段历史标题标注「历史：0.8.1 布局前」合理；`tdd/arch.yaml`/`modes.yaml` 改动均为注释行（无 YAML 数据语义），`tdd/arch/README.md`「cg7 写→cg7 rc0 写」为精确化（cg7 rc0 cfx_id 为 RO，scratch 仍 RW），与 `power_vast.py` 现场一致。
- 门控：rebase 后 `check_knowledge_refs` 转绿（`91210171f` 已清 spec-015 任务书运行期路径）、`check_manifests_guard`/`check_dirs --strict-worktrees`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check-test-reports` rc=0、`make check` L1 全绿、`git diff --check` rc=0。
- finding：无阻断项；记录 1 项非阻断——`tdd/arch/power/power_vast.py` docstring 仍写「cg7 写 ⇒ CFXREG」（测试脚本，本任务不改，属已登记遗留，非实现缺陷）。

### 第 1 轮 reviewer 验收

**重跑记录**（任务 worktree 根执行；证据脚本为运行期证据目录内的 `run.sh`）：
- 仓库根执行运行期证据目录内的 `run.sh`（工程师 4 路注入）：`RESULT: PASS`，rc=0；默认段 `wording/change-set/out-of-scope/check_knowledge_refs/check_manifests_guard/check_dirs/check_task_number_refs/check_milestone_residue/check_test_reports/make_check_L1` 全 `PASS`；注入 4 路 `expected_rc=nonzero actual_rc=1`→md5 还原→`post-restore-* PASS`；最终段全 `PASS`。
- 主树拒绝：主工作树执行同一脚本，输出 `run.sh: refusing to run in the main worktree`，rc=2。
- 门控逐项：`check_knowledge_refs` rc=0、`check_manifests_guard` rc=0、`check_dirs --strict-worktrees` rc=0、`check_task_number_refs --check` rc=0、`check_milestone_residue --check` rc=0、`make check-test-reports` rc=0、`make check` L1 rc=0（日志尾部 `repository checks (L1): PASS`）。
- 变更集口径：`git merge-base HEAD master`=`91210171f...`，`git diff --name-only $BASE..HEAD`=20 文件，与完成区「修改文件」逐项一致；`git status --porcelain -uall` 空（复核前）。
- YAML 注释-only：`yaml.safe_load` 对比 `tdd/arch.yaml`/`tdd/arch/modes.yaml` 的 `$BASE` 与 `HEAD`，`parsed-equal=True`。
- `git diff --check $BASE..HEAD` rc=0；`make check-run-artifacts` rc=0。
- 独立反例注入（非工程师点位）：改 `docs/DDLN/README.md` 的 `cg4 同步异常现场`→`cg4 身份与计数`，运行期 `run.sh` rc=1，`FAIL check=wording` + `VIOLATION: docs/DDLN/README.md missing current clause: '`cg4` 同步异常现场'`，`FAIL check=final-wording`；`cp`+md5 还原（前后 md5 相等 `bfbe699e...`），再跑 `run.sh` rc=0（`PASS check=wording`、`PASS check=final-wording`、`RESULT: PASS`）。

**约束核验**：
- 无 `sdd/spec/`、`sdd/contracts/`、源码、补丁、测试脚本、manifest 数据、版本、历史正文改动；无越界。
- 提交号核对：`0cfa50b56`、`91210171f`、`21fd6449f` 均存在（`git cat-file -t` 均 commit）。
- 任务书无运行期/宿主路径；完成区 ≤30 行。
- 证据脚本仓库根判据：以 `git rev-parse --show-toplevel` vs 主工作树首项比较，主树执行拒绝 rc=2；注入阶段独立日志/备份，`cp`+md5 还原。

**finding（非阻断，均为既有/范围外或记录滞后）**：
- `sim/gem5/README.md:601` 的 cg6「Vast 块值：umon/smon/hmon 各 64 KiB」与 `contract-see` 的「`cfx0`（umon）的 cg6 16 块全 `exists=0`（64 KiB 属内存窗口保留区）」不一致；属现行文档既有块值口径错误，非本任务旧 bank 布局范围，建议另案修正。
- `hdl/chipyard/README.md:721` 的「cg6 ...仅 block 0 有内容，其余 exists=0」与同文件 `:152`「cfx0 ... cg6 16 块全 `exists = 0`」及 `tdd/arch/README.md:174`「power ... 块 1（power SRAM）」不一致；同上，建议另案修正。
- 完成区「测试结果/验收结果」仍写 `check_knowledge_refs`/`make check` KNOWN-RED、`7/7 + 2 KNOWN-RED`，与本次实测（两者 rc=0）及 architect 记录不一致；属 rebase 前记录滞后，建议收尾提交时更新为 post-rebase 绿灯。
- `tdd/arch/PLAN.md` 的 `integ049t` 行写「cg6 空间描述」，但该探针脚本仍按旧 `cg7` 编号（`tdd/tools/arch/README.md` 已标历史）；建议补「脚本仍旧 cg7」注记。

**判决**：Accepted（无阻断 finding；上述 4 项为文档级/范围外遗留，建议 architect 收尾提交时处理）。

### 交叉复核 + 提交前审核（architect，`/complete` 步骤 2.5）

- **复核判决**：确认 reviewer Accepted；`git diff master...HEAD`（20 文件）+ 未提交 diff（reviewer 记录 + 本复核修正）核对无遗漏关键验收项、无约束违反；无越界。
- **finding 1–4 处置**（均已按现行 `Kaiwu §3`/`contract-see §3` 块值事实收口）：
  1. `sim/gem5/README.md` cg6「umon/smon/hmon 各 64 KiB」→「smon/hmon 各 64 KiB」，补「umon 无内部空间（16 块全 `exists=0`，其 64 KiB 属内存窗口顶部保留区）」。
  2. `hdl/chipyard/README.md:721`「仅 block 0 有内容，其余 `exists=0`」→「块值按 cfx 而定：power 块 0 = BootROM、块 1 = SRAM，umon 16 块全 `exists=0`，其余已实现 cfx 块 0 = SRAM」。
  3. 完成区「测试结果/验收结果」由 rebase 前「7/7 + 2 KNOWN-RED」改为 rebase 后现场「默认段 10/10 PASS、门控全绿 rc=0」；删除已消除的 `check_knowledge_refs` 基线红表述。
  4. `tdd/arch/PLAN.md` `integ049t` 行「cg6 空间描述」→「cg6 空间描述（脚本仍旧 cg7 编号）」（保留 wording 检查所需「cg6 空间描述」串）。
- **复验**：改后重跑运行期证据目录内 `run.sh`（默认 + 4 路注入）`RESULT: PASS` rc=0（默认 10/10、注入 4/4、最终 6/6 全 PASS，`check_knowledge_refs`/`make_check_L1` 均转绿）；`git diff --check` rc=0；变更集仍 20 文件、无越界。
