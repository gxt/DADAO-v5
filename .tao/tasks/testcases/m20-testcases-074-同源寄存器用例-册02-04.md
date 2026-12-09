# m20-testcases-074: 同源寄存器用例补齐（册 02-reg-copy + 04-arith-logic-octa）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-073`（检测器与清单）
**可并行分片**：是（与 075/076 文件不相交）
**预估**：2–3 h
**档位**：中改
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-09：`tests/inst` 很多双源指令缺「两个源寄存器相同」的用例。`check_inst_same_source` 给出 24 个 `reg` 缺口，本片负责其中 10 个：

- `02-reg-copy/`：`cs.eq_rrrr_rd.S`、`cs.ne_rrrr_rd.S`（TEST_CS2：源 a,b）；`cs.n_rrrr_rd.S`、`cs.p_rrrr_rd.S`、`cs.z_rrrr_rd.S`（TEST_CS1：源 tc,td）；`cs.n_rrrr_rf.S`、`cs.p_rrrr_rf.S`、`cs.z_rrrr_rf.S`（TEST_CS1_RF：源 tc,td）
- `04-arith-logic-octa/`：`clmul.o_rrrr_rd.S`（TEST_AR_DUAL：c,d）、`rol.o_orrr_rd.S`（TEST_AR_ORRR：c,d）

## 范围

1. 每个文件补 **1 条**「两源同寄存器、同值」用例（点数 ≤127，点号顺延、fault 段可顺延，保持 1..N 连续唯一）；
2. 期望值按各自语义手算并在注释写明，例：
   - `cs.*`：比较 0 次（a==b / tc==td）⇒ 对应条件为真/假按指令语义（`eq` ⇒ 真，`ne` ⇒ 假，`n/p/z` 同理），目的写入规则照现有用例；
   - `clmul.o`：`x ⊗ x`（GF(2) 多项式乘法）手算两半；
   - `rol.o`：`x rol x` 的移位量取寄存器低 6 位（按 spec 核对），手算旋转结果；
3. 只改这些 `.S`；**不要**改 `tests/case-ledger.tsv`、`tests/data/inst-signature/*`（主会话合并后统一重生成）。

## 验收

- `python3 tools/testcases/check_inst_same_source.py --check` 对这 10 个 (file,macro) 组不再报 `reg` 缺口（其余缺口仍可存在）；
- 每个改动文件用 `tests/ee-tiny/run_inst_tiny.py --platforms qemu,gem5,chipyard --only <id>` 实跑 PASS（chipyard 单文件约 1–2 s/点）；
- 抽样注入：改错一条期望 ⇒ 该点 FAIL，`cp`+md5 还原回绿（证据脚本 `run.sh` 正例 PASS + 注入 FAIL）；
- 变更集只含 10 个 `.S` + 任务书。

## 约束

不改 spec/契约/版本号；不改驱动/宏；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。
