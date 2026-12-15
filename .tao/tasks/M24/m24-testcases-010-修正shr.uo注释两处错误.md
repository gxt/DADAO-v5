# m24-testcases-010: 修正 shr.uo 测试注释两处错误

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/` 与生成物）
**预估**：20 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
