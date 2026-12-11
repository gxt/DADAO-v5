# m24-testcases-002: 04 册二进制 rd 源 D 位 rd0 用例补齐（12 + shr.so_orri）

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-testcases-001`（同一判据与写法已验收）
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-testcases-001` 给 `or.o` 补了「`rd0` 作源 D」、给 `rem.so` 补了「`rd0` 作除数」。按同一判据（每个 rd 源位有一个**孤立 rd0** 用例：另一源非 rd0）全量审计 `tests/inst` 后，本册确认 13 个缺口：

- 二进制 `orrr`（C/D 两源）缺**孤立 D=rd0**：
  `and.o`、`xor.o`、`xnor.o`、`cmp.so`、`cmp.uo`、`div.so`、`ext.so`、`ext.uo`、`shl.o`、`shr.so`、`shr.uo`、`rol.o`
- 单源 `orri` 缺**源 C=rd0**：`shr.so_orri`

其中 `cmp.so`/`cmp.uo` 目前只有「两源同 rd0」用例，无法区分 C/D 两个源口是否接反。

## 目标 / 范围

只改 `tests/inst/04-arith-logic-octa/` 下 13 个 `.S`，每个补 1 条链例（`TEST_AR_ORRR` / `TEST_AR_ORRI`），点号插在 `__TEST_END` 之前、fault 段点号顺延 1；不改宏、不改其它文件正文。

期望值必须按 `spec/SimRISC-04` 独立手算（C 取非零值），逐文件规则：

- `and.o`：`x & 0 = 0`
- `xor.o`：`x ^ 0 = x`
- `xnor.o`：`~(x ^ 0) = ~x`
- `cmp.so`：`cmp(x, 0)` ⇒ x>0 为 1、x<0 为 −1、x=0 为 0
- `cmp.uo`：`cmp(x, 0)` ⇒ x≠0 为 1、x=0 为 0
- `div.so`：`x / 0` ⇒ 全 1（`0xFFFF_FFFF_FFFF_FFFF`，§1.4 定值表）
- `ext.so`：`hd=0` ⇒ `rdHB[0]=rdHC[0]`、其余位按 `rdHC[0]` 符号扩展（源 bit0 为 1 ⇒ 全 1，否则 0）
- `ext.uo`：`hd=0` ⇒ 结果 = `rdHC[0]`（零扩展）
- `shl.o` / `shr.so` / `shr.uo` / `rol.o`：移位/循环量为 0 ⇒ 结果 = 源值（按各自宽度语义）
- `shr.so_orri`：源 C=rd0 ⇒ `0 >> imm = 0`

另需重生成入库数据（禁止手改）：
- `make inst-signature-data`（`expected.tsv`、`inputs.sha256`）
- `python3 tools/infra/check_case_ledger.py --write`（`tests/case-ledger.tsv`）

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，检查点计数含新增 13 点）。
5. 本任务 13 个镜像在 **qemu、gem5** 实跑 PASS；chipyard 单例 <5 min 时同样实跑，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：至少抽 2 个文件（含 1 个二进制、1 个移位）把新增期望改错 ⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，主工作树执行 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改上述 13 个 `.S`、3 个生成物（`tests/data/inst-signature/{expected.tsv,inputs.sha256}`、`tests/case-ledger.tsv`）与本任务书；不碰 `spec/`、`.tao/contracts/`、宏层、其它册、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 点号随链例顺延，`.faulttab` 不留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
