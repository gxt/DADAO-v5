# m24-testcases-011: 修正移位测试「分散位型/同位型」注释

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/` 与生成物）
**预估**：20 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-15 要求按 m24-testcases-010 同类问题全量检查 `tdd/inst/` 的移位测试注释。全量核查 `同位型`/`分散位型` 用法约定：`0x21212121`（每字节 `0x21`，全局位 0/5·8/13·16/21·24/29）称「分散位型」；`0x81818181`（每字节 `0x81`）在 `shr.so_orrr`/`shr.st_orrr` 中称「同位型」。以下 3 行把 `0x21212121`（或引用其用例）误写为「同位型」：

1. `tdd/inst/04-arith-logic-octa/shl.o_orrr_rd.S` 第 67 行：`[16] 迁移：同位型 << 7`（源 `0x21212121`，同文件第 63 行称「分散位型」）。
2. `tdd/inst/04-arith-logic-octa/shl.o_orrr_rd.S` 第 71 行：`[17] 迁移：同位型 << 31`（源 `0x21212121`）。
3. `tdd/inst/08-arith-logic-tetra/shr.st_orrr_rd.S` 第 71 行：`（与 shr.ut 同位型 15 的零扩展结果对照）`（`shr.ut` 第 15 点源为 `0x21212121`，第 58 行称「分散位型」）。

其余 `同位型` 出现处指向 `0x81818181` 用例（`shr.so_orrr` 16/17、`shr.st_orrr` 19、跨文件引用），不改。

仅注释文字错误，用例输入/期望/点号/fault 均不变。

## 目标 / 范围

只改上述 3 行注释：

1. `tdd/inst/04-arith-logic-octa/shl.o_orrr_rd.S:67`：`同位型` → `分散位型`
2. `tdd/inst/04-arith-logic-octa/shl.o_orrr_rd.S:71`：`同位型` → `分散位型`
3. `tdd/inst/08-arith-logic-tetra/shr.st_orrr_rd.S:71`：`shr.ut 同位型 15` → `shr.ut 分散位型 15`

注释不改行数，但改 `.S` 内容 ⇒ `make inst-signature-data` 重生成 `tdd/data/inst-signature/inputs.sha256`（对应 2 个文件哈希）；`expected.tsv`/`case-ledger.tsv` 预期不变。

## 验收标准

1. 3 行注释按要求改正；两文件 `--numstat` 各 `1 1`（`shl.o_orrr` 两行 2/2）；`grep -n "同位型"` 剩余命中均指向 `0x81818181` 用例。
2. `make inst-signature-data` 幂等；`check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make check-case-ledger` rc=0；`make validate-vectors` rc=0。
3. `make check-inst-asm` rc=0（275/275）。
4. `make check` 记录结果（既有基线红 `check-test-artifacts` 归因，非本任务引入）。
5. 证据脚本落运行期证据目录 `run.sh`：正例 rc=0、反例（还原一处旧注释 ⇒ 哈希/数据检查 FAIL）可达 FAIL、`cp`+md5 还原回绿、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树执行 rc=2；日志 basename 带任务号。
6. 完成区 ≤30 行、无运行期路径；任务书 `**状态**` 改 `待验收`。

## 约束

- 只改上述两个 `.S`、`tdd/data/inst-signature/inputs.sha256`（如重生成有变更）、本任务书；不改其它文件。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 26/26 通过（rc=0）；`make check` rc=2，仅既有基线红 `check-test-artifacts`（`.dadao/tests` 顶层未归属目录 `gem5-minor-cycles`、`m22-gem5-003`、`m22-gem5-004`，属他人运行期目录，未删、与任务无关）。
**修改文件**：`tdd/inst/04-arith-logic-octa/shl.o_orrr_rd.S`、`tdd/inst/08-arith-logic-tetra/shr.st_orrr_rd.S`、`tdd/data/inst-signature/inputs.sha256`、本任务书。
**验收结果**：三行注释精确匹配（行号不变）；两文件 `--numstat` 2/2 与 1/1；剩余 `同位型` 均指向 `0x81818181` 用例；`make inst-signature-data` 幂等（md5 不变，275 镜像 / 4807 槽）；`check_inst_sig.py --data-only` rc=0；`sha256sum -c inputs.sha256` 287/287 OK；`make check-case-ledger` rc=0（6019 条）；`make validate-vectors` rc=0（156/156）；`make check-inst-asm` rc=0（275/275）；`expected.tsv`/`case-ledger.tsv` 相对 BASE 无变化；`inputs.sha256` 仅 2/2 行哈希变化；反例注入（还原 `shl.o_orrr_rd.S` 第 67 行旧注释）⇒ `check_inst_sig --data-only` rc=1 与 `sha256sum -c` FAILED；`cp`+md5 还原回绿；主工作树执行 `run.sh` rc=2。
**新发现/坑**：无。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

改动仅 3 行注释 + 生成物 `inputs.sha256` 两行哈希 + 任务书状态/完成区，无逻辑改动。逐行核查：注释均为 `@@` 注释符内文字，不改测试指令/输入/期望/行号；`inputs.sha256` 仅对应两文件的哈希行；证据脚本覆盖正例/反例/还原/变更集/主工作树拒绝，且 `make check` 基线红归因不含本任务文件。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 反例/注释检查曾误判目标文件内 `shr.st_orrr_rd.S:74` 同名 `[19]` 用例注释 | ✅已修 | 改为逐命中校验其 `TEST_AR_` 源操作数为 `0x81818181`，且三处改动行不含 `同位型` | 运行期证据目录内 `run.sh` 重跑 26/26 通过 |
| 证据脚本断言标签误写「目标文件已无」与事实不符 | ✅已修 | 标签改为「剩余『同位型』均指向 0x81818181 用例」 | 运行期证据目录内 `run.sh` 重跑 26/26 通过 |

判决：所有 finding 已修，状态置「待验收」。

### architect 提交留痕

- 档位：`WIP:`（reviewer 未验收）
- 提交号：`1066d431d5f00c375acdfb003d44fa167b048b6f`
- 文件集对账：显式 staging 4 文件（2 个 `.S` + `inputs.sha256` + 本任务书），与完成区「修改文件」逐项一致；无越界、无未跟踪残留；diff 仅改注释文字（`shl.o_orrr_rd.S` 2/2、`shr.st_orrr_rd.S` 1/1 行数不变）+ 生成物哈希 2 行 + 任务书状态/完成区；剩余「同位型」仅 `shr.st_orrr_rd.S:74`（`[19]` 用例，源 `0x81818181`），符合不改范围；`check-manifests-guard` PASS。

### 第 1 轮 reviewer 验收

**重跑记录（全部本人执行，命令在本任务 worktree 仓库根、相对路径）**
- 文件集：`git show --stat 1066d431d` = 4 项（两 `.S` + `inputs.sha256` + 本任务书）；`git show --name-only --format= 9c5ff63ae` 仅本任务书；`BASE=$(git merge-base HEAD master)` = `7d1987dc1`，变更集（未提交 ∪ `$BASE..HEAD`）= 同 4 项、无越界；numstat：`shl.o_orrr_rd.S 2 2`、`shr.st_orrr_rd.S 1 1`、`inputs.sha256 2 2`。
- 注释：`shl.o_orrr_rd.S:67/71` 现为「分散位型 << 7 / << 31」、`shr.st_orrr_rd.S:71` 现为「与 shr.ut 分散位型 15 的零扩展结果对照」；行号未变、diff 只有 `@@` 注释行、数据行零改动；`grep -rn 同位型 tdd/inst` 剩 7 处，逐条核其 `TEST_AR_` 源或被引点均为 `0x81818181`（shr.so 16/17、shr.st 19、shr.uo→shr.so、shr.ut→shr.st 19），无 `0x21212121` 误标。
- 生成物（本人直跑）：`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0（275 镜像 / 4807 槽）；`sha256sum -c tdd/data/inst-signature/inputs.sha256` rc=0（287/287 OK）；`make check-case-ledger` rc=0（现场 6019 条）；`make validate-vectors` rc=0（156/156）；`make inst-signature-data` 幂等（生成物 md5 前后一致）；`expected.tsv`/`case-ledger.tsv` 相对 BASE 无变化。
- 汇编门控：本人直跑 `make check-inst-asm` rc=0，摘要 `run_asm_suite: 275/275 镜像通过（275 个 id；链例 + 故障链 646 例）`。
- 证据脚本：审阅运行期证据目录内 `run.sh`——断言均有可达 FAIL（精确行匹配、现场派生计数、变更集按未提交 ∪ `$BASE..HEAD`、注入段独立备份对账），非恒真；本人重跑第 1 次 `TOTAL: checks=26 fail=0`（脚本 `fail=0 ⇒ exit 0`），第 2 次 `RC=1`（仅 `make check` 段并发红，见下）；主工作树实跑 `rc=2` + `refusing to run in the main worktree`。
- 独立注入（`cp` 备份 + md5 对账，非采信脚本自测）：`shl.o_orrr_rd.S` md5 `911c564a…` → 改回旧注释 `e244bac0…` ⇒ `check_inst_sig --data-only` rc=1（`inputs.sha256:103 行不一致`）、`sha256sum -c` rc=1（`FAILED`）→ `cp` 还原 md5 `911c564a…` → 两者均 rc=0；`git status --porcelain -uall` 空，4 个目标文件 md5 与验收前快照逐个相同。
- `make check`：第 1 次 rc=2，唯一 `[FAIL]` = `check-test-artifacts`（测试根顶层未归属目录 `gem5-minor-cycles`/`m22-gem5-003`/`m22-gem5-004`，目录 mtime 12-13/12-14，他人运行期产物）；第 2 次 rc=2 红 = `check-milestones-fresh` `R1: m21-chipyard-058 有 worktree 但未列入「进行中」/「已验证」表`——主会话 20:42 并发立派该任务（`master` 559f13230 已含其台账行、本分支基线未含），属环境/并发干扰；两份日志的失败行均不点名本任务文件，本任务 diff 不触碰台账。
- L1：`python3 tools/infra/check_task_number_refs.py --root . --check` rc=0（0 hits）、`make check-knowledge-refs` rc=0、`make check-manifests-guard` rc=0、`make check-dirs` rc=0；任务书无运行期路径引用；完成区 9 行。

**约束核验**：只改两 `.S` + 生成物哈希 2 行 + 本任务书 ✅；未 commit/push（HEAD 仍 `9c5ff63ae`、工作树干净）✅；任务书状态 = 待验收 ✅；无运行期路径 ✅；未改契约/门控/断言、无凑绿 ✅。

**finding（不阻断）**：`run.sh` 对 `make check` 的归因判据写死「恰 2 行且为 check-test-artifacts」，基线被并发展进后会把并发红计成脚本失败（第 2 次 RC=1）；属环境/基线漂移，合并前 rebase 即消，建议判据只断言「失败行不含本任务文件」。

**判决：Accepted**——快检查全量本人重跑、`check-inst-asm` 275 镜像本人直跑、注入 → FAIL → `cp`+md5 还原 → 回绿均为本人真实输出；`make check` 两处红均非本任务引入（既有基线 + 并发立派）。

