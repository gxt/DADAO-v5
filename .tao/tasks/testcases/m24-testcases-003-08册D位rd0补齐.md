# m24-testcases-003: 08 册二进制 rd 源 D 位 rd0 用例补齐（12 文件）

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-testcases-001`（判据与写法）
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

按「每个 rd 源位有一个孤立 rd0 用例（另一源非 rd0）」审计 `tests/inst`，本册 12 个二进制 `orrr` 文件只有「rd0 作源 C」，缺**孤立 D=rd0**：

`add.st`、`add.ut`、`cmp.st`、`cmp.ut`、`mul.st`、`mul.ut`、`rol.t`、`shl.t`、`shr.st`、`shr.ut`、`sub.st`、`sub.ut`

（本册 `div.st/ut`、`rem.st/ut` 已有除数为 rd0 用例，无需再补。）

## 目标 / 范围

只改 `tests/inst/08-arith-logic-tetra/` 下 12 个 `.S`，每个补 1 条 `TEST_AR_ORRR` 链例（C 非零、D=rd0），点号插在 `__TEST_END` 之前、fault 段点号顺延 1；不改宏、不改其它文件正文。

期望值按 `spec/SimRISC-04` 的 **tetra（32 位）** 语义独立手算，逐族规则：

- `add.st/ut`：`x + 0 = x`（结果按有符号/零扩展写满 64 位）
- `sub.st/ut`：`x − 0 = x`
- `mul.st/ut`：`x × 0 = 0`
- `cmp.st/ut`：`cmp(x, 0)` ⇒ 有符号 −1/0/1；无符号 0/1
- `shl.t` / `shr.st` / `shr.ut`：移位量为 0 ⇒ 结果 = 源值（按宽度语义）
- `rol.t`：循环量为 0 ⇒ 结果 = 源值

另需重生成入库数据（禁止手改）：
- `make inst-signature-data`（`expected.tsv`、`inputs.sha256`）
- `python3 tools/infra/check_case_ledger.py --write`（`tests/case-ledger.tsv`）

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，检查点计数含新增 12 点）。
5. 本任务 12 个镜像在 **qemu、gem5** 实跑 PASS；chipyard 单例 <5 min 时同样实跑，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：至少抽 2 个文件（含 1 个算术、1 个移位）把新增期望改错 ⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，主工作树执行 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改上述 12 个 `.S`、3 个生成物与本任务书；不碰 `spec/`、`.tao/contracts/`、宏层、其它册、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 点号顺延，`.faulttab` 不留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
