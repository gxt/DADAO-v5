# m24-testcases-001: or.o/rem.so 单源 rd0 用例补齐（rd0 作源 D / 作除数）

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-11 指出两处单源 `rd0` 覆盖缺口（`rd0` 恒 0、只读，`spec/SimRISC-00` §1）：

- `tests/inst/04-arith-logic-octa/or.o_orrr_rd.S`：已有「`rd0` 作源 C」用例（点号 6），缺「**`rd0` 作源 D（rdHD）**」用例——无法区分两个源位各自读出 0。语义 `rdHB ← rdHC | rdHD`（`spec/SimRISC-04` §2.1）。
- `tests/inst/04-arith-logic-octa/rem.so_orrr_rd.S`：已有「`rd0` 作被除数」（点号 7）与「除数寄存器装 0」（点号 8/18），缺「**`rd0` 作除数（rdHD）**」用例。语义 `rdHB ← rdHC mod rdHD`，`rdHD == 0 ⇒ rdHB = rdHC`（`spec/SimRISC-04` §1.4 / §2.3 IDL）。

同类先例：`m20-testcases-070` 已给 `add/sub/mul` 双目的补齐单源 `rd0` 用例，本任务沿用同一写法。

## 目标 / 范围

只改下面两个 `.S` 加两个用例（点号顺延、fault 段同步顺延），不改宏、不改其它文件正文：

1. `or.o_orrr_rd.S`
   - 在点 14 之后、`__TEST_END` 之前插入（点 15）：
     `TEST_AR_ORRR 15, or.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0123456789ABCDEF, rd0, 0x0000000000000000, 0x0123456789ABCDEF`
   - 注释写明「rd0 作源 D（rdHD）读出 0：x | 0 = x；目的初值全 1 也被覆盖」。
   - fault 段 `TEST_FAULT_ALU3 15` → `16`（保持点号连续唯一）。
2. `rem.so_orrr_rd.S`
   - 在点 18 之后、`__TEST_END` 之前插入（点 19）：
     `TEST_AR_ORRR 19, rem.so, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0x0000000000000064, rd0, 0x0000000000000000, 0x0000000000000064`
   - 注释写明「rd0 作除数（rdHD）读出 0 ⇒ 被除数原样（÷0 定值，正被除数）」。
   - fault 段 `TEST_FAULT_ALU3 19` → `20`。
3. 重新生成入库数据（禁止手改）：
   - `make inst-signature-data`（更新 `tests/data/inst-signature/expected.tsv`、`inputs.sha256`）；
   - `python3 tools/infra/check_case_ledger.py --write`（更新 `tests/case-ledger.tsv`）。

期望值必须独立按 spec 手算（或用 `set.rd` 字面量表达），不得从 QEMU/gem5 实测反推；两个新用例各 1 个检查点，文件点号仍 ≤127。

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0（生成 == 入库）；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，`run_asm_suite` 现场统计的检查点数含新增 2 点）。
5. 两个镜像在 **qemu、gem5** 实跑 PASS（`DADAO_TEST_PROFILE=tiny python3 tests/ee-tiny/run_inst_tiny.py --books-root tests/inst --platforms qemu,gem5 --id or.o_orrr_rd --id rem.so_orrr_rd`）；chipyard 单例 <5 min 时同样实跑并记录，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：把任一新增期望改错（如 `or.o` 点 15 期望改 `0x0123456789ABCDEE`、`rem.so` 点 19 期望改 `0x65`）⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，并在主工作树执行时 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改：上述两个 `.S`、`tests/data/inst-signature/{expected.tsv,inputs.sha256}`、`tests/case-ledger.tsv`、本任务书；不碰 `spec/`、`.tao/contracts/`、宏层 `tests/inst/macros/`、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 段点号随链例顺延，`.faulttab` 索引不得留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
