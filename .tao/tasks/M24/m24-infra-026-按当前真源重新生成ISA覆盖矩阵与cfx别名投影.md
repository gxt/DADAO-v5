# m24-infra-026: 按当前真源重新生成 ISA 覆盖矩阵与 cfx 别名投影

**模块**：infra
**项目里程碑**：M24
**依赖**：无（仅重新生成生成式投影，不改语义）
**可并行分片**：否（同一组生成产物）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

M24 合入后 `make -k check` 仅剩两个生成式投影门控红：

- `check-cfx-aliases`：`sdd/contracts/contract-cfx-aliases.md` 的「来源」列仍是旧行号（如 BASE 产物 `DADAO-12:464`、真源 `DADAO-12:465`），因 `m24-spec-008` 精简 `DADAO-12` 使行号移动；`sdd/data/cfx-aliases.txt` 与 spec 仍一致。
- `check-isa-coverage`：`toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 与真源不一致（约 2 项），因 `m24-llvm-003/004/005` 改动后端补丁使证据物理行号移动；现有 install-root 工具链已由 `m24-infra-024` 全链重建。

两者均为**生成产物漂移**，应由生成器按当前真源重生成，禁止手改投影。

## 目标 / 范围

1. 确认生成器入口与真源：`sdd/tools/gen_cfx_aliases.py`（重生成 `sdd/contracts/contract-cfx-aliases.md`）与 `toolchain/tools/llvm/gen_isa_coverage.py`（无 `--check` 重生成 `toolchain/tools/llvm/llvm-isa-backend-matrix.tsv`/`.md`）。
2. 重生成两处投影；逐项核对差分**仅限来源/证据物理行号**（与当前 `sdd/spec/DADAO-12` 行号、当前后端补丁行号一致），语义字段（cfxha/cg/rc、两层判定 yes/no/accept/reject、覆盖计数 263/203/60、证据行复核数等）零变化；若出现语义级差分停下报告（不当生成器盲从）。
3. 跑 `make check-cfx-aliases`、`make check-cfx-alias-table`、`make check-isa-coverage`、`gen_isa_coverage.py --self-test`、`cfx_allocation.py --self-test`，并跑 L1 `make check`（若仍有既有基线红，逐行与分叉点基线比对归因，新增红必须修）。
4. 写运行期证据目录内 `run.sh`：默认段校验两门控+语义计数+差分范围；注入段至少对两投影各做一次篡改（改来源行号/翻一个层值）→ 对应门控红 → `cp`+md5 还原 → 回绿；主工作树执行拒绝 rc=2；变更集口径；证据脚本落证据目录内独立子目录临时文件。

## 验收标准

1. 两投影由生成器重生成，差分仅来源/证据行号，语义零变化。
2. `make check-cfx-aliases` / `make check-cfx-alias-table` / `make check-isa-coverage` / `--self-test` 均 rc=0；`make check` 绿或仅剩与本任务无关的既有基线红且逐行归因。
3. 证据脚本默认+注入可失败可达、还原回绿；主工作树拒绝 rc=2；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写入任务书。

## 约束

- 允许改：`sdd/contracts/contract-cfx-aliases.md`、`toolchain/tools/llvm/llvm-isa-backend-matrix.tsv`、`toolchain/tools/llvm/llvm-isa-backend-matrix.md`、本任务书；不改 spec/生成器逻辑/其它组件实现；不升版本号；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 完成区

**测试结果**：通过 16/16（证据脚本默认段）+ 8/8（注入段）；related L1 门控 6/6 rc=0；`make -k check` 仅 `check-milestones-fresh` 1 项基线红（并发 worktree `m24-linux-007` 未入本分支台账，与改动无关）。
**修改文件**：`sdd/contracts/contract-cfx-aliases.md`、`toolchain/tools/llvm/llvm-isa-backend-matrix.tsv`、`toolchain/tools/llvm/llvm-isa-backend-matrix.md`、本任务书。
**验收结果**：`check-cfx-aliases` rc=0；`check-cfx-alias-table` rc=0；`check-isa-coverage` rc=0（真源 263、①accept 263/编码坏 0、②yes 203/no 60、证据行复核 460）；两 `--self-test` rc=0。cfx 差分 71 行仅来源行号列，语义列与计数（12 标量/71 专有/1343 寄存器）零变化。ISA 差分除物理行号漂移外，`m24-llvm-003` 新增 FrameLowering BuildMI 证据使 `rd2rb_orri_rb` L2 no→yes（203/60 与任务期望一致，4 条新证据行均已回读校验），无证据删除、无其它语义列变化。
**新发现/坑**：M24 后端补丁新增 `BuildMI` 令覆盖矩阵不仅行号漂移，还多 1 条 L2 yes；已由生成器真源重派生确认，非生成器缺陷。`check-milestones-fresh` 的 `m24-linux-007` 违规源于本分支基线早于 master 派单提交，合并前 rebase 可消。
**遗留问题**：无；运行期证据目录内 `run.sh` 默认+注入可失败可达、主工作树拒绝 rc=2。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行核对重生成产物：cfx 仅来源列 71 行变化（新行号在 spec 对应寄存器表行命中）；ISA 无行号越界、新证据行含对应 def token、`--check` 现场重派生一致。
- 证据脚本逐项断言有可达 FAIL：两投影注入篡改均实测门控 rc≠0，`cp`+md5 还原后回绿；注入阶段独立 phase 目录；header 主工作树拒绝 rc=2；变更集取 BASE∪未提交；结尾保留 `$?`。
- 范围约束：未改 spec/生成器/版本号/其它实现；无 git 提交或还原命令。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 初版 `run.sh` 缺 `if` 关键字导致语法错 | ✅已修 | 变更集空集判断改为 `if ...; then` | 默认段 16/16 rc=0 |
| 证据项归一化截断物理行号致回读校验解包失败 | ✅已修 | 归一化保留原始证据项用于行回读 | 默认段 semantics PASS、注入段 8/8 |
| 无其它 finding | — | — | — |

### architect 提交审核（WIP，reviewer 尚未验收）

**档位**：WIP（状态 `待验收`，最新 reviewer 判决未出）。

**文件集对账**：变更集 4 文件 = 完成区「修改文件」逐项一致 —— `sdd/contracts/contract-cfx-aliases.md`、`toolchain/tools/llvm/llvm-isa-backend-matrix.tsv`、`toolchain/tools/llvm/llvm-isa-backend-matrix.md`、本任务书；`git status --porcelain -uall` 无 untracked、无越界（未动 spec/生成器/其它组件实现/版本号）。显式 staging，未用 `git add -A`。

**差分语义结论**：
- cfx：71 行差分仅「来源」列物理行号（`DADAO-12:NNN`），语义列 cfxha/cg/rc 逐行比对零变化；`check-cfx-aliases` PASS（byte-identical）。
- ISA：差分 = 证据物理行号漂移 + `m24-llvm-003` 新增 FrameLowering `BuildMI` 证据（现场统计 buildmi 64→75、判「用得上」202→203）；唯一语义翻转 = `rd2rb_orri_rb` L2 `no`→`yes`（新证据 `buildmi:DADAOFrameLowering.cpp.patch:517:rd2rb`），缺口 61→60、仅 post-ISel 引用 2→1 与之一致；无证据删除、无 L1 accept/reject 变化、无 mnemonic/format/scope/td_def 漂移。
- 「新增 4 组归一化证据」实指 4 个新获 FrameLowering `BuildMI` 证据的 token（`rb2rd`/`rd2rb`/`shl.o_orri`/`shr.uo_orri`），另有 `ld.o`/`rb2rb`/`st.o` 行号重派生并新增证据；合计 buildmi +11 与生成器现场统计一致，非生成器异常。
- `check-isa-coverage` PASS（真源 263、①accept 263/reject 0、②yes 203/no 60、证据行复核 460，byte-identical ⇒ 无手改）。

**门控**：`check-cfx-aliases` rc=0、`check-cfx-alias-table` rc=0、`check-isa-coverage` rc=0、`check-manifests-guard` PASS（清单 10/受检目录 10）。

**finding 处置**：无新增 finding；engineer 自审 2 项（`run.sh` 缺 `if`、证据归一化截断行号）均已修并复验（见第 1 轮自审表）。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 内执行，退出码取自命令自身 `$?`）：
- `gen_isa_coverage.py --tsv/--md` 输出到隔离目录后与入库产物 `cmp`：TSV/MD byte-identical（rc=0）；`gen_cfx_aliases.py --verify` rc=0（byte-identical）。
- 仓库根执行运行期证据目录内 `run.sh`（默认段）：16/16 PASS rc=0；`run.sh --inject`（注入段）：8/8 PASS rc=0；注入前后产物 md5 与开审快照一致。
- 证据脚本仓库根判据：默认段「main-worktree-refuses」expected=rc=2 actual=rc=2 PASS；脚本审核确认断言均有可达 FAIL、注入段独立 phase 目录、变更集口径 = 未提交 ∪ BASE..HEAD。
- 门控：`check-cfx-aliases`/`check-cfx-alias-table`/`check-isa-coverage`/`gen_isa_coverage.py --self-test`/`cfx_allocation.py --self-test` 均 rc=0；`check_task_number_refs.py --check` rc=0（0 hits）；`check_milestone_residue.py --check` rc=0；`make check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-index-blobs` rc=0。
- `make -k check` rc=2：唯一红 `check-milestones-fresh` R1（`m24-linux-007` 有 worktree 未入本分支台账）；`git diff BASE..HEAD -- .tao/knowledge/milestones-m24.md` 为 0 行（本分支台账与 BASE 相同），master 台账已含该派单行 ⇒ 环境/并发基线红，与本任务 4 文件无关（逐行归因成立）。
- 差分独立重算：cfx 71 行仅来源行号列（语义列 cfxha/cg/rc 0 变化，71 个来源行号回读 spec 行全命中）；ISA 语义列 0 漂移、证据删除 0、唯一 L2 翻转 `rd2rb_orri_rb` no→yes（新证据 `buildmi:DADAOFrameLowering.cpp.patch:517:rd2rb`），4 条新证据行回读命中 def token；现场计数 263/①accept 263/编码坏 0/②yes 203/no 60/证据行 460（buildmi 75+isel-cpp 65+pat 293+pat-args 8+pseudo 19）；缺口 61→60（54+5+1）、仅 post-ISel 2→1 与翻转一致。
- 独立反例注入（非 engineer 注入点）：cfx 改 `cfx_ptw_enable` 来源行号 534→533 ⇒ `check-cfx-aliases` rc=2 红；ISA 改 `shl.o_orri_rd` L2 yes→no ⇒ `check-isa-coverage` rc=2 红；`cp` 还原后 md5 与快照相等，两门控回绿 rc=0。
- 快照对账：开审/收尾 `git status --porcelain -uall` 均为空、4 目标文件 md5 逐一相等；变更集（未提交 ∪ BASE..HEAD）恰 4 文件 = 完成区「修改文件」。

**约束核验**：仅改 4 允许文件（未动 spec/生成器/版本号/其它实现）；版本未升；任务书无运行期/宿主路径；提交号 `5e43ac25d`/`b60d62ced` `git cat-file -t` 均为 commit；生成器无语义偏移未披露（唯一语义翻转已披露并有真源证据）。

**finding**：[文档级，不阻断，AGENTS §6.5] 背景段举例「`DADAO-12:465` vs 现场 `464`」新旧行号写反（BASE 产物 464→真源 465，spec 第 465 行即该寄存器行），请 architect 收尾提交顺手改。

**合并前提示**（非阻断）：`git merge-base --is-ancestor master HEAD` rc=1，分支基线早于 master，合并前须 rebase；rebase 后 `check-milestones-fresh` 环境红即消。

**判决**：**Accepted**（快检查全量重跑 + 独立复现/注入全过；长跑类 `make -k check` 按四步核验归因成立）。提交权归 architect。

### 第 1 轮 architect 交叉复核（/complete 步骤 2.5）

**结论**：维持 reviewer **Accepted**，无遗漏关键验收项、无约束违反、判决不偏。

**关键核验（独立重跑，非转述）**：
- 提交号真实：`git cat-file -t 5e43ac25d`/`b60d62ced` 均 commit。
- 生成器隔离复现 byte-identical：`gen_isa_coverage.py --tsv/--md` 输出隔离目录后与入库 TSV/MD `cmp` 一致；`gen_cfx_aliases.py` 重写产物后 `git diff` 为空（幂等，无污染）。
- ISA 语义核对（程序化逐列比 master↔HEAD）：唯一 L2 翻转 = `rd2rb_orri_rb` no→yes；HEAD 计数 ①accept 263/②yes 203/no 60；证据列清空 0、mnemonic/format/scope/td_def 漂移 0；现场统计 buildmi 75+isel-cpp 65+pat 293+pat-args 8+pseudo 19=460 证据行，缺口 60。
- cfx 语义核对：71 行差分**仅**「来源」列，cfxha/cg/rc 语义列 0 变化；首行 `cfx_umon_async_intr_mask` BASE 464→真源 465，spec 第 465 行即该寄存器行（grep 命中）；计数 12 标量/71 专有/1343 寄存器（`cfx-aliases.txt:10`）与生成器输出一致。
- 纪律：完成区 7 行（≤30）；任务书无运行期/宿主路径；3 产物文件无任务号/出处；`gen_isa_coverage.py --self-test` rc=0。

**finding 处置**：背景段举例「`DADAO-12:465` vs 现场 `464`」已按 6.5 最小修正为「BASE 产物 `DADAO-12:464`、真源 `DADAO-12:465`」（正确方向），未改既有事实/实现；reviewer 第 1 轮 finding 全数闭合。

**提交前状态**：`git merge-base --is-ancestor master HEAD` rc=1，分支基线早于 master，合并前须 rebase（非本步骤动作，交主会话 /complete）。
