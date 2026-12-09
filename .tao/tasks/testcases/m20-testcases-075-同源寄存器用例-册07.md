# m20-testcases-075: 同源寄存器用例补齐（册 07-floating-point）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-073`
**可并行分片**：是（与 074/076 文件不相交）
**预估**：2–3 h
**档位**：中改
**状态**：待开始
**执行环境**：本地

## 背景

`check_inst_same_source` 的 `reg` 缺口里，浮点册占 10 个：

- `07-floating-point/fofma_rrrr_rf.S`、`ftfma_rrrr_rf.S`（TEST_FP4：源 a,b,c —— 需 a==b 或 a==c 等「两个源相同」）
- `fomax_orrr_rf.S`、`fomin_orrr_rf.S`、`forem_orrr_rf.S`、`fosub_orrr_rf.S`、`ftmax_orrr_rf.S`、`ftmin_orrr_rf.S`、`ftrem_orrr_rf.S`、`ftsub_orrr_rf.S`（TEST_FP3：源 a,b）
- （`fosclb_orrr_rf.S`、`ftsclb_orrr_rf.S` 是 `note`（跨 bank），**不在本片**）

## 范围

1. 每个文件补 **1 条**「两源同寄存器、同值」用例（点数 ≤127，点号顺延、fault 段可顺延，保持 1..N 连续唯一）；
2. 期望值按 spec 手算并写注释（浮点特殊值规则须核：`max/min(x,x)=x`；`sub(x,x)=+0`（舍入模式相关须按用例 rm 写）；`rem(x,x)` 的符号/边界；`fma(a,a,c)` = `a*a+c` 按当前 rm 精确舍入；NaN/Inf 不在本例用）；
3. 只改这 10 个 `.S`；**不要**改 `tests/case-ledger.tsv`、`tests/data/inst-signature/*`。

## 验收

- `check_inst_same_source --check` 对本片 10 组不再报 `reg` 缺口；
- 每个改动文件 `run_inst_tiny.py --platforms qemu,gem5,chipyard --only <id>` 实跑 PASS；
- 注入（改错期望）⇒ 该点 FAIL ⇒ `cp`+md5 还原回绿；证据 `run.sh` 正例 PASS；
- 变更集只含 10 个 `.S` + 任务书。

## 约束

不改 spec/契约/版本号；不改驱动/宏；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。
