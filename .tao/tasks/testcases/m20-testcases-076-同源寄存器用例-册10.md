# m20-testcases-076: 同源寄存器用例补齐（册 10-arith-logic-byte）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-073`
**可并行分片**：是（与 074/075 文件不相交）
**预估**：1.5–2 h
**档位**：小改
**状态**：待开始
**执行环境**：本地

## 背景

`check_inst_same_source` 的 `reg` 缺口中，byte 册占 4 个：`div.sb_orrr_rd.S`、`div.ub_orrr_rd.S`、`rem.sb_orrr_rd.S`、`rem.ub_orrr_rd.S`（TEST_AR_ORRR：源 c,d）。

## 范围

1. 每文件补 **1 条** `c==d`（同寄存器同值）用例，取非 0、非边界特殊值（如 `0x5A` 符号/无符号同值）；期望：`div` 同值 ⇒ 1（按字节宽度写回），`rem` 同值 ⇒ 0；
2. 点数 ≤127，点号顺延、fault 段可顺延；
3. 只改这 4 个 `.S`；**不要**改 `tests/case-ledger.tsv`、`tests/data/inst-signature/*`。

## 验收

- `check_inst_same_source --check` 对本片 4 组不再报 `reg` 缺口；
- 4 个文件 `run_inst_tiny.py --platforms qemu,gem5,chipyard --only <id>` 实跑 PASS；
- 注入（改错期望）⇒ FAIL ⇒ `cp`+md5 还原回绿；证据 `run.sh` 正例 PASS；
- 变更集只含 4 个 `.S` + 任务书。

## 约束

不改 spec/契约/版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。
