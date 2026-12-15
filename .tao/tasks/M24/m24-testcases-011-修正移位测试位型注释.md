# m24-testcases-011: 修正移位测试「分散位型/同位型」注释

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/` 与生成物）
**预估**：20 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
