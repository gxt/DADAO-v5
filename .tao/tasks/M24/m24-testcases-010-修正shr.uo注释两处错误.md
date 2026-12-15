# m24-testcases-010: 修正 shr.uo 测试注释两处错误

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/` 与生成物）
**预估**：20 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-15 复核 `shr`/`sub` 测试向量时指出两处注释错误：

1. `tdd/inst/04-arith-logic-octa/shr.uo_orri_rd.S` 第 46 行：「负数按逻辑右移 ⇒ 0x7FFF..F」有误；该点源为 `0x8000000000000000` 右移 1 位，逻辑右移高位补 0，期望 `0x4000000000000000`，注释应为「0x4000..0」。
2. `tdd/inst/04-arith-logic-octa/shr.uo_orrr_rd.S` 第 67 行：源值 `0x21212121`（每字节 `0x21`，全局位 0/5·8/13·16/21·24/29）在同文件第 63 行称「分散位型」，第 67 行误写「同位型」，应改为「分散位型」。

仅注释错误，用例输入/期望/点号/fault 均正确不变。

## 目标 / 范围

只改两个 `.S` 的注释文字：

1. `tdd/inst/04-arith-logic-octa/shr.uo_orri_rd.S` 第 46 行：
   `负数按逻辑右移 ⇒ 0x7FFF..F` → `负数按逻辑右移 ⇒ 0x4000..0`
2. `tdd/inst/04-arith-logic-octa/shr.uo_orrr_rd.S` 第 67 行：
   `同位型` → `分散位型`（该行其余文字不变）

注释改动不改行数，但改 `.S` 文件内容 ⇒ 须重生成：

- `make inst-signature-data`（更新 `tdd/data/inst-signature/inputs.sha256` 中对应哈希；`expected.tsv` 行号/期望不变）
- 若 `tdd/case-ledger.tsv` 依赖哈希则一并重生成 `python3 tools/infra/check_case_ledger.py --write`

## 验收标准

1. 两处注释文字与用户要求一致；diff 仅含这两行注释（外加所需生成物与任务书）。
2. `make inst-signature-data` 幂等；`check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（275/275）；`make validate-vectors` rc=0。
4. `make check` 结果记录（既有基线红项按基线红口径归因：运行期测试根未归属目录等，非本任务引入）。
5. 证据脚本按惯例落运行期证据目录 `run.sh`：正例 rc=0、反例可达 FAIL（如注释还原/哈希不符）、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树执行 rc=2。
6. 完成区 ≤30 行、无运行期/宿主路径；任务书 `**状态**` 与台账同步。

## 约束

- 只改上述两个 `.S`、生成物、本任务书；不改用例数据/宏/其它文件。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：通过 25/25（运行期证据目录内的 `run.sh` 全绿）；make check rc=2，仅既有基线红 `check-test-artifacts`（共享测试根顶层有未归属目录 gem5-minor-cycles、m22-gem5-003、m22-gem5-004，非本任务引入，未清理他人在用目录）。
**修改文件**：`tdd/inst/04-arith-logic-octa/shr.uo_orri_rd.S`（第 46 行注释改为 `0x4000..0`）；`tdd/inst/04-arith-logic-octa/shr.uo_orrr_rd.S`（第 67 行注释改为 `分散位型`）；`tdd/data/inst-signature/inputs.sha256`（对应两行哈希）；本任务书。
**验收结果**：`make inst-signature-data` 幂等（expected.tsv/case-ledger.tsv 未变，inputs.sha256 仅 2 行哈希变化）；`check_inst_sig.py --data-only` rc=0；`sha256sum -c inputs.sha256` 287/287 OK；`make check-case-ledger` rc=0；`make validate-vectors` 156/156 OK；`make check-inst-asm` 275/275 PASS；反例（还原注释）数据检查与哈希检查均 FAIL，cp+md5 还原后回绿；主工作树执行 `run.sh` 拒绝 rc=2。
**新发现/坑**：注释纳入 `inputs.sha256`，仅改注释亦须重生成；无其它。
**遗留问题**：无（基线红项已归因，属共享测试根未归属目录，与本次改动无关）。

## 审阅记录

#### 第 1 轮 reviewer 验收

- **重跑记录（均本人执行，cwd=任务 worktree 仓库根）**：`git rev-parse HEAD`=`3ca9d47c667b17438031ea9a3e26a6569ec9ea82`；`BASE=$(git merge-base HEAD master)`=`72a801739359cc929f4eaa4e3e1840ca9f9fcb3a`；`git status --porcelain -uall` 前后两次均空（rc=0）。
- 文件集：`git diff --stat $BASE..HEAD` = 4 项（两个 `.S` + `inputs.sha256` + 本任务书）；`git show --stat 159f6b734ce412b6f0bc6f4e6025d025038bcde7` = 同 4 项；留痕 `3ca9d47c6` 仅任务书 +7 行；变更集 = 未提交 ∪ `$BASE..HEAD`，无越界、无未跟踪文件。
- 注释核对：`shr.uo_orri_rd.S:46` = `@@ 移位量 1：负数按逻辑右移 ⇒ 0x4000..0（可区分算术右移）`，与第 47 行数据 `0x8000000000000000, 1, 0x4000000000000000` 一致；`shr.uo_orrr_rd.S:67` = `@@ [16] 迁移：分散位型 >> 7…`，与第 63 行同源 `0x21212121`、第 68 行手算 `0x00424242` 一致。`git diff --numstat` 两文件各 `1 1`，行号未变；两文件内其余 `0x7FFF..F`/`同位型` 命中均为第 34/36/64/72 行既有正当对照，非本次改动。
- 生成物：`make inst-signature-data` rc=0 且三生成物 md5 复跑不变（幂等）；`check_inst_sig.py --data-only` rc=0；`sha256sum -c inputs.sha256` 287/287 OK rc=0，两 `.S` 现算 sha256 与清单行逐字节相同；`make check-case-ledger` rc=0；`make validate-vectors` rc=0（156/156 M1 identities）；`expected.tsv`/`case-ledger.tsv` 相对 `$BASE` diff 为空，`inputs.sha256` 仅 `2 2`。
- 汇编门控：`make check-inst-asm` rc=0，`run_asm_suite: 275/275 镜像通过`，且 `find tdd/inst -name '*.S'`=275 现场一致；两目标均 `[PASS] … qemu rc=0`。
- 证据脚本（审脚本 + 重跑 + 独立注入）：`run.sh` 233 行逐条审——各断言均有可达 FAIL 路径（精确行匹配、md5 前后对账、`wc -l`/`find` 现场计数、`numstat` 双侧、变更集 `comm` 差集），无恒真/两支同果；注入阶段独立目录 `inj/annot-revert`（不与默认 `run/` 混写）。重跑运行期证据目录内的 `run.sh` → `TOTAL: checks=25 fail=0`、`EXIT=0`（与完成区 25/25 一致）。
- **独立注入（我方，非 engineer 自检）**：`cp` 备份 `F1.bak`（md5 `53435cd527aa1b5419e91a9968ffaac2` 两侧相同）→ 把第 46 行改回 `0x7FFF..F` → `check_inst_sig.py --data-only` **rc=1**、`sha256sum -c` **rc=1（286/287，`shr.uo_orri_rd.S: FAILED`）** → `cp` 还原 → md5 相等 → 两检查回 **rc=0**；`git status` 复归空。
- `make check`：唯一红 = 既有基线 `check-test-artifacts`（共享测试根顶层未归属目录 `gem5-minor-cycles, m22-gem5-003, m22-gem5-004`，`make: *** Error 2`），日志中不含本任务两文件，非本任务引入；其余 L1 全绿。
- L1 抽核：`make check-task-number-refs` rc=0（0 hits）、`make check-knowledge-refs` rc=0（PASS 0 引用）、`make check-manifests-guard` rc=0（PASS）、`make check-dirs` rc=0；完成区 5 行 ≤30、无运行期路径；`run.sh` 主工作树拒跑实测 rc=2（`refusing to run in the main worktree`，仅执行一次）。
- **判决：Accepted**。未采信完成区，全部命令本人重跑；无 finding（未提交/未 push，提交由 architect 执行）。

### 第 1 轮 engineer 自审

- 逐行核对两处改动与任务书要求一致；`.S` 相对 BASE 各仅 1 行注释变更，行号/用例数据未动。
- `git diff` 确认生成物仅 `inputs.sha256` 两行哈希变化，`expected.tsv`/`case-ledger.tsv` 无变化。
- 注释无新增辩解型/任务号；完成区无运行期路径。
- 证据脚本：注入阶段独立 tag/目录、cp+md5 还原、变更集含未提交∪`$BASE..HEAD`、主工作树 rc=2 自检已实测。
- 处置：无 finding。

#### 提交审计（architect）
- 档位：WIP（任务状态「待验收」，reviewer 未验收）
- commit：`159f6b734ce412b6f0bc6f4e6025d025038bcde7`（WIP: m24-testcases-010 修正 shr.uo 两处注释错误；4 files，+19/-10）
- 文件集对账：完成区「修改文件」4 项（任务书 + 两个 `.S` + `inputs.sha256`）与 `git status -uall` 逐项一致，无漏提/多提/越界；无未跟踪文件。
- diff 性质：两个 `.S` 各仅 1 行注释文字变更（`0x7FFF..F`→`0x4000..0`、`同位型`→`分散位型`），行数不变；`inputs.sha256` 仅对应两行哈希重生成（已 `sha256sum` 对两文件复核一致）；无用例数据/宏/实现/门控/manifest 改动。
- 门控抽核：`make check-manifests-guard` rc=0（PASS）；`tdd/.manifests.toml` 为组件清单，本次仅内容改动（无增/删/改名），无需改清单。
