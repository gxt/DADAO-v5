# m25-testcases-003: 修正 ret_riii_ra 弹栈判定注记

**模块**：testcases
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（单向量文件与签名生成物）
**预估**：15–30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**新发现/坑**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
