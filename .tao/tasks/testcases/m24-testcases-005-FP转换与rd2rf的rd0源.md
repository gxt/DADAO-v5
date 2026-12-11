# m24-testcases-005: FP 整数→浮点转换 + rd2rf 的 rd0 源补齐（9 文件）

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-testcases-001`（判据与写法）
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

按「rd 源位要有 rd0 用例」审计 `tests/inst`，以下 9 个文件的 rd 源**完全没有 rd0 用例**（不是 C/D 分位问题，而是单源整体缺失）：

- 8 个整数→浮点转换：`io2fo`、`io2ft`、`it2fo`、`it2ft`、`uo2fo`、`uo2ft`、`ut2fo`、`ut2ft`（`orri`，源在 rd）
- `rd2rf`（`orri`，rd→rf 复制，源在 rd）

这些文件目前只用「普通寄存器装值 0」测零值，未测「寄存器号 = rd0（硬连零）」。

## 目标 / 范围

每个文件补 1 条链例，点号插在 `__TEST_END` 之前、fault 段点号顺延 1：

1. **8 个转换文件**：源寄存器用 `rd0`，期望 = **+0.0**（`fo` 目的 `0x0000000000000000`、`ft` 目的 `0x00000000`），无异常、FCSR 标志 0。
   - 现有 `TEST_FPCVT_I2F` 宏会无条件 `set.rd \src, \sval`；源为 rd0 时写 rd0 会 ILLI。最小改法：在该宏（`tests/inst/07-floating-point/07-floating-point.inc`）给 `set.rd` 加 `.ifnc \src, rd0` 守卫（与 `TEST_AR_*` 的既有写法一致）；改后需确认 `check-inst-macro-scope` 仍绿，并重生成入库数据（宏层在 `inputs.sha256` 内）。
   - 若守卫方案导致宏作用域/行数问题，也可在 `.S` 内手写该例（直接 `\mnem` + `__FP_CHECK`），但不得复制被测指令做期望。
2. **`rd2rf`**：补 `rd2rf {rfN:rfN}, {rd0:rd0}`（N 取未占用寄存器），用同组 `st.o` 落 SCRATCH 后 `__CHECK_MEM` 判 = 0；合法性已由 `contracts/opcodes.yaml` 确认（仅 `immu6 != 0`、`rdhc + immu6 <= 64`）。

期望值按 `spec/SimRISC-07`（浮点转换）/ `spec/SimRISC-02`（组复制）独立手算，不从实现实测反推。

另需重生成入库数据（禁止手改）：
- `make inst-signature-data`（`expected.tsv`、`inputs.sha256`）
- `python3 tools/infra/check_case_ledger.py --write`（`tests/case-ledger.tsv`）

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，检查点计数含新增 9 点）。
5. 本任务 9 个镜像在 **qemu、gem5** 实跑 PASS；chipyard 单例 <5 min 时同样实跑，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：至少抽 2 个文件（1 个转换、1 个 rd2rf）把新增期望改错 ⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，主工作树执行 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改上述 9 个 `.S`（必要时加 `tests/inst/07-floating-point/07-floating-point.inc` 的 rd0 守卫）、3 个生成物与本任务书；不碰 `spec/`、`.tao/contracts/`、其它册、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 点号顺延，`.faulttab` 不留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
