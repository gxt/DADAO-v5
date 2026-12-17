# m24-testcases-012: 修正 aip.si 测试注释两处偏移值

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/` 与生成物）
**预估**：20 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-17 复核 `aip`/`cmp`/`sub` 测试向量时指出：

- `tdd/inst/05-arith-addr/aip.si_riii_rb.S` 第 26 行与第 63 行注释写「IP 低 12 位 = 0x320」有误；`aip.si` 槽位区从 `ENTRY+0x200` 起每槽 4 B，槽 8 在段内偏移 `0x200 + 8*4 = 0x220`（同文件第 65 行 `__CHECK_MEM 9` 也是 `ENTRY + 0x220 + 0x1000`），IP 低 12 位应为 `0x220`。两处 `0x320` 应改为 `0x220`。

仅注释错误，用例输入/期望/点号/fault 均正确不变。

## 目标 / 范围

只改 `tdd/inst/05-arith-addr/aip.si_riii_rb.S` 两行注释：

1. 第 26 行：`IP 低 12 位 = 0x320` → `IP 低 12 位 = 0x220`
2. 第 63 行：`IP 低 12 位 = 0x320` → `IP 低 12 位 = 0x220`

注释改动不改行数，但改 `.S` 内容 ⇒ 须 `make inst-signature-data` 重生成 `tdd/data/inst-signature/inputs.sha256` 对应哈希；`expected.tsv`/`case-ledger.tsv` 预期不变。

## 验收标准

1. 两处注释改为 `0x220`；`--numstat` 为 `2 2`；数据行未动。
2. `make inst-signature-data` 幂等；`python3 tdd/tools/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK；`make check-case-ledger` rc=0；`make validate-vectors` rc=0。
3. `make check-inst-asm` rc=0（275/275）。
4. `make check` 记录结果（既有基线红按基线红口径归因，非本任务引入）。
5. 证据脚本落运行期证据目录 `run.sh`：正例 rc=0、反例（还原一处旧注释 ⇒ 哈希/数据检查 FAIL）可达 FAIL、`cp`+md5 还原回绿、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树执行 rc=2；日志 basename 带任务号。
6. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`。

## 约束

- 只改该 `.S`、`tdd/data/inst-signature/inputs.sha256`（如重生成有变更）、本任务书；不改其它文件。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
