# m25-testcases-003: 修正 ret_riii_ra 弹栈判定注记

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（单向量文件与签名生成物）
**预估**：15–30 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-22 复核 `call`/`jump`/`ret` 测试向量时指出：`tdd/inst/06-control-flow/ret_riii_ra.S` 第 2 行注记「D1 计数 0 ⇒ RASUF」不准确，可改为「D1 RACNT > 0 且 ra63[63:48] == 0 ⇒ RASUF」。

真源：`sdd/spec/SimRISC-00-指令系统设计.md` §2.4.2（弹栈流程）：
- **D1** `RACNT > 0` 且 `ra63[63:48] == 0` → **RASUF**；
- **D4** `RACNT == 0` → D4a `MRPTR == 0` → RASUF / D4b 读 MemRAS 条目。
旧注记把 D1 写成「计数 0」会与 D4 的 `RACNT == 0` 混淆。

同类核对：`call_iiii_ra.S`/`call_rrii_ra.S`/`jump_iiii_rb.S`/`jump_rrii_rb.S`/`06-control-flow.inc` 未发现同一错误表述（本任务只改 `ret_riii_ra.S` 第 2 行，不顺手改其它文件）。

## 目标 / 范围

1. 只修改 `tdd/inst/06-control-flow/ret_riii_ra.S` 第 2 行「语义」注记：将 `D1 计数 0 ⇒ RASUF` 改为准确判据 `D1 RACNT > 0 且 ra63[63:48] == 0 ⇒ RASUF`（保留同段 D2/D3/D4 及既有正确说明；仅注释改动，不许改用例、编码、期望、检查点）。
2. 重生成入库数据（禁手改）：
   - `make inst-signature-data`（更新 `tdd/data/inst-signature/{expected.tsv,inputs.sha256}`；若仅注释变化，`expected.tsv` 应无变化，如实记录）；
   - `python3 tdd/tools/check_case_ledger.py --write`（如 `tdd/case-ledger.tsv` 有变化则更新）。
3. 不改宏、`tdd/inst.yaml`、`inventory.md`、其它 `.S`、spec/contracts/RTL。

## 验收标准

1. `ret_riii_ra.S` 第 2 行含 `D1 RACNT > 0 且 ra63[63:48] == 0 ⇒ RASUF`，不再含 `D1 计数 0`；其它行与 BASE 无 diff；其余 4 个 call/jump 文件未被改动。
2. 生成物按 `make inst-signature-data` / `check_case_ledger.py --write` 重生成并幂等；`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make check-vectors` rc=0；`make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（275/275 镜像）；受影响 `ret_riii_ra` 镜像在 `qemu`、`gem5`、`chipyard` 三平台实跑 PASS（`tdd/ee-tiny/run_inst_tiny.py --vectors tdd/inst/06-control-flow --id ret_riii_ra --platforms chipyard,qemu,gem5`；若平台不可用如实记录）。
4. 可达 FAIL 注入（独立 phase 目录；`cp`+md5 还原）：回退第 2 行为旧「D1 计数 0」措辞 ⇒ 文本断言 FAIL 并点名该行，还原后回绿且 md5 一致；`git diff --name-only` 非空确认。
5. 一键证据脚本落运行期证据目录内的 `run.sh`：默认段与注入段 rc=0；主工作树执行拒绝 rc=2；变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=$(git merge-base HEAD master)`）仅含声明文件。
6. 门控 rc=0：`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs`（基线红 `discussing.md` 悬空 `contract-uart.md` 按逐行 diff 归因）、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有红逐行归因）。完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；不 commit/push。

## 约束

- 允许改：`tdd/inst/06-control-flow/ret_riii_ra.S`（仅第 2 行）、`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`（若生成变化）、`tdd/case-ledger.tsv`（若生成变化）、本任务书；不改其它文件。
- 不 commit/push；注入还原禁 `git checkout/restore/stash`；临时目录与日志命名按 `AGENTS.md` §8；注释按 `AGENTS.md` §9。

## 完成区

**测试结果**：通过 21/21（默认段）+ 7/7（注入段）；主工作树执行拒绝 rc=2；失败原因：无（`make check` 既有红见验收结果）。
**修改文件**：tdd/inst/06-control-flow/ret_riii_ra.S（仅第 2 行）、tdd/data/inst-signature/inputs.sha256、本任务书；expected.tsv 与 tdd/case-ledger.tsv 重生成后无变化。
**验收结果**：文本断言第 2 行含 `D1 RACNT > 0 且 ra63[63:48] == 0 ⇒ RASUF`、不含 `D1 计数 0`，仅第 2 行与 BASE 有 diff，4 个 call/jump 文件未改动；`make inst-signature-data` rc=0（275 镜像/4809 槽）与 `check_case_ledger.py --write` rc=0 且重跑 md5 幂等；`check_inst_sig.py --data-only` rc=0，`sha256sum -c inputs.sha256` 287/287 OK，`make check-vectors`/`make check-case-ledger` rc=0；check-inst-headers/check-inst-macro-scope/check-tests-index/check-dirs/check-manifests-guard/check_task_number_refs/check_milestone_residue 均 rc=0；check-knowledge-refs 与 BASE 逐行 diff 一致（基线红 `discussing.md:15` 悬空 `contract-uart.md`）；`make check-inst-asm` rc=0（275/275 镜像，275 id，链例+故障链 654 例）；ret_riii_ra 三平台实跑 rc=0（18 检查点/144 B，chipyard/qemu/gem5 全 rc=0）；注入回退旧措辞 ⇒ 断言 rc=1 点名 `ret_riii_ra.S:2`，`cp`+md5 还原后 md5 一致且回绿；运行期证据目录内 `run.sh` 默认段/注入段 rc=0、`git diff --name-only` 非空、变更集仅声明文件；`make check` 基线红与 BASE 逐行一致（check-knowledge-refs）。`make -k check` 另有 check-musl-freshness 与 check-temp-dirs 既有红（FAIL 行与 BASE diff rc=0）。
**新发现/坑**：仅改 `.S` 注记仍会改 `inputs.sha256` 中该文件的 sha，须重生成；`expected.tsv`/`case-ledger.tsv` 不变。注入“回退旧措辞”内容恰等于 HEAD，单文件 `git diff --name-only` 为空属正常，按规则以全工作树 `git diff --name-only` 非空 + 备份 md5 变化证明注入生效。
**遗留问题**：无（未修 finding 0；本任务临时目录收尾已清理）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行核对 `ret_riii_ra.S` 第 2 行：仅将 D1 判据改为 `RACNT > 0 且 ra63[63:48] == 0 ⇒ RASUF`（真源 `sdd/spec/SimRISC-00 §2.4.2`），D2/D3/D4 与其余行未动，用例/编码/期望未改。
- 核对生成物：`inputs.sha256` 仅 ret_riii_ra.S 一行哈希变化；`expected.tsv` 与 `case-ledger.tsv` 无 diff；二次重生成 md5 幂等。
- 核对证据脚本：主工作树拒绝 rc=2 先于写盘；默认段/注入段 phase 目录独立；`cp` 备份 + md5 还原；变更集取未提交∪`$BASE..HEAD`；无效注入路径有可达 FAIL（实测 rc=1 并点名第 2 行）。
- 核对注释与范围：仅改允许文件；无新增辩解型/出处装饰注释；不 commit/push。
- 自审判决：无未修 finding，可标待验收。

### 第 1 轮 architect 提交与文件集审核（2026-12-22）

- 档位：`**状态** = 待验收`（reviewer 尚未判决）⇒ **WIP 提交**；分支 `m25-testcases-003`，**未 push**。
- 提交号：`ca563bd5b274ff6fb52e0b2eb82632c707ecddcb` — `WIP: m25-testcases-003 修正 ret_riii_ra 弹栈判定注记（待验收）`，3 文件 / +22 −9。
- 文件集对账（`git diff --cached --name-only` ↔ 完成区「修改文件」）：**逐项一致，无漏提/多提/越界**——3 文件（`tdd/inst/06-control-flow/ret_riii_ra.S`、`tdd/data/inst-signature/inputs.sha256`、本任务书）；`expected.tsv` 与 `tdd/case-ledger.tsv` 无变化（`git status --porcelain` 对该二文件为空）；未暂存/未跟踪为 0。
- 内容核验：`ret_riii_ra.S` 仅第 2 行注释改动（`git diff` 单行 +1 −1），判据 `D1 RACNT > 0 且 ra63[63:48] == 0 ⇒ RASUF` 与 `sdd/spec/SimRISC-00 §2.4.2` D1 一致；旧措辞 `D1 计数 0` 已清除；`inputs.sha256` 仅 ret_riii_ra.S 一行哈希变化（新哈希与 `sha256sum` 实测一致）。
- 门控：check-manifests-guard rc=0 · check-task-number-refs rc=0 · `sha256sum -c inputs.sha256` 独立重算 287/287 OK · check-knowledge-refs 基线红（悬空 `discussing.md:15 contract-uart.md`，不在本变更集、与 BASE 逐行一致，预存非本任务引入）。

### 第 1 轮 reviewer 验收（2026-12-22）

**重跑记录（全部为 reviewer 亲自执行的真实输出/退出码）**
- 变更集：`git diff --name-status $BASE..HEAD` = 3 文件（ret_riii_ra.S、inputs.sha256、本任务书），`git status --porcelain -uall` 0 行；`git diff` 该 .S 单行 +1 −1 仅第 2 行；第 2 行含新判据、`grep -rn "D1 计数 0" tdd/` 命中 0；4 个 call/jump 文件与 BASE 无 diff；新判据与 `sdd/spec/SimRISC-00-指令系统设计.md` §2.4.2 D1 原文逐字一致；`sha256sum` 实测该 .S = inputs.sha256 新条目（唯一变更行）。
- 证据脚本：审读运行期证据目录内 `run.sh`/`check.py`——断言均有可达 FAIL、计数现场统计、变更集取未提交 ∪ `$BASE..HEAD`、默认段与注入段 phase 目录独立、还原走 `cp`+md5。`run.sh` 默认段 rc=0（PASS=21 FAIL=0）；`run.sh --inject` rc=0（PASS=7 FAIL=0；注入期 `check.py text` rc=1 并点名 `ret_riii_ra.S:2`，还原后 md5 一致）；在主工作树执行 `run.sh` 实测 `refusing to run in the main worktree` **rc=2**。
- 独立注入（reviewer 自选路径，非 engineer 的第 2 行回退）：给 `jump_iiii_rb.S` 追加一行 ⇒ `check.py text` **rc=1**、`FAIL jump_iiii_rb.S unchanged vs BASE`；`cp` 还原后 md5 与注入前一致、`git status` 0 行。
- 生成物与门控（均 rc=0）：`make inst-signature-data`、`check_case_ledger.py --write`、重跑前后 3 文件 md5 不变（幂等）、`check_inst_sig.py --data-only`、`sha256sum -c inputs.sha256`（OK=287 non-OK=0）、`make check-vectors`、`make check-case-ledger`、check-inst-headers / check-inst-macro-scope / check-tests-index / check-dirs / check-manifests-guard / `check_task_number_refs.py --check` / `check_milestone_residue.py --check` / check-run-artifacts。
- 长跑证据（不复跑全量）：`make check-inst-asm` rc=0（275/275 镜像、275 id、链例+故障链 654 例）；`run_inst_tiny --id ret_riii_ra --platforms chipyard,qemu,gem5` rc=0（18 检查点、三平台各 144 B、rc 全 0）。输入绑定：本任务变更仅 1 行注释 + 对应 sha 条目，签名数据与当前树一致。
- `make check` rc=2，唯一红 `check-knowledge-refs`（悬空 `discussing.md:15 contract-uart.md`）；`make -k check` rc=2，另红 `check-musl-freshness`(2 项)、`check-temp-dirs`(2 项)。基线归因（reviewer 自跑）：在主工作树（HEAD = BASE 9c51c140f、status 干净）跑同两门控，`[FAIL]` 行 `diff` rc=0；`check-knowledge-refs` 以 BASE 快照抽取重跑 base_rc=cur_rc=1、两份日志 `diff` rc=0。
- 快照对账：验收前/后 `git status --porcelain -uall` 均 0 行；4 个目标文件 md5 前后一致（ret_riii_ra.S 4eb33f2b、inputs.sha256 67611d5f、expected.tsv 03c16d9a、case-ledger.tsv 60108f58）。

**约束核验**：仅声明 3 文件 ✓；仅第 2 行 ✓；call/jump、宏、inst.yaml、inventory、spec/contracts/RTL 未动 ✓；生成物重生成且幂等 ✓；注入用 `cp`+md5、未用 checkout/restore ✓；完成区 ≤30 行且无运行期/宿主路径 ✓；状态=待验收 ✓；分支两个留痕提交号与 `git cat-file -t` 对账均为 commit、未 push ✓；改动注释无任务号/日期/辩解型 ✓。

**判决：Accepted**（供架构师终审）。无阻断 finding；1 条文档级提示：完成区把 `make -k check` 的两条既有红并入句末，措辞偏挤，可在收尾提交顺手断句。

### 第 1 轮 architect 交叉复核（终审）

- 变更集：`git diff --name-status $BASE..HEAD` = 3 文件（ret_riii_ra.S、inputs.sha256、本任务书），与完成区「修改文件」逐项一致；worktree 未提交仅本任务书 1 文件。
- 判据：`ret_riii_ra.S` 仅第 2 行 +1/-1，新判据 `D1 RACNT > 0 且 ra63[63:48] == 0 ⇒ RASUF` 与 `sdd/spec/SimRISC-00 §2.4.2` D1 原文逐字一致；`grep "D1 计数 0" tdd/` 命中 0；4 个 call/jump 文件与 BASE 无 diff；`inputs.sha256` 仅 ret_riii_ra.S 一行哈希变化且实测 `sha256sum` 匹配（b439cb386…de5e）。
- 生成物幂等：`make inst-signature-data` + `check_case_ledger.py --write` 重跑 md5 不变（expected.tsv/case-ledger.tsv 无变化，与完成区一致）。
- 门控独立重跑（architect 亲自执行，均 rc=0）：check-vectors、check-case-ledger、check-inst-headers、check-inst-macro-scope、check-tests-index、check-dirs、check-manifests-guard、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`check_inst_sig.py --data-only`（275 镜像/4809 槽）、`sha256sum -c inputs.sha256`（全 OK）。
- 基线归因：`check-knowledge-refs` rc=2 悬空 `discussing.md:15 contract-uart.md`，主工作树（master）同门控同红，属预存非本任务引入。
- 长跑证据（输入绑定 + 抽样）：本任务变更仅 1 行注释 + 对应 sha 条目；`check-inst-asm` 日志 PASS（275/275）；三平台 JSON `ret_riii_ra.S` ok=true（18 检查点、chipyard/qemu/gem5 rc 全 0、各 144 B）。
- 注入与还原：证据 `inject-text-check.log` 见 3 项 FAIL 并点名 `ret_riii_ra.S:2`，`inject-restore-check.log` 全 PASS；`cp`+md5 还原路径合规（无 checkout/restore）。
- 文档断句（reviewer 提示项）：完成区末句已断为两句（`make check` 与 `make -k check` 分列），未改结论主体、未改 reviewer 记录。
- 判决：确认 reviewer **Accepted**，无阻断 finding，可提交。

