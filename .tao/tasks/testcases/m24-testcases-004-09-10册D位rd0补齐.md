# m24-testcases-004: 09/10 册二进制 rd 源 D 位 rd0 用例补齐（18 文件）

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-testcases-001`（判据与写法）
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：3–4 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

按「每个 rd 源位有一个孤立 rd0 用例（另一源非 rd0）」审计 `tests/inst`，本任务 18 个二进制 `orrr` 文件缺**孤立 D=rd0**：

- **09 册（wyde，2）**：`cmp.sw`、`cmp.uw`（现有用例只有「两源同 rd0」，无法区分 C/D 源口）
- **10 册（byte，16）**：`add.sb`、`add.ub`、`cmp.sb`、`cmp.ub`、`div.sb`、`div.ub`、`mul.sb`、`mul.ub`、`rem.sb`、`rem.ub`、`rol.b`、`shl.b`、`shr.sb`、`shr.ub`、`sub.sb`、`sub.ub`

其中 `div.sb`、`div.ub`、`rem.sb`、`rem.ub` 正是「rd0 作除数」缺失（与 `m24-testcases-001` 的 `rem.so` 同一个坑）。

## 目标 / 范围

只改上述 18 个 `.S`（09 册 2 个、10 册 16 个），每个补 1 条 `TEST_AR_ORRR` 链例（C 非零、D=rd0），点号插在 `__TEST_END` 之前、fault 段点号顺延 1；不改宏、不改其它文件正文。

期望值按 `spec/SimRISC-04` 的**wyde（16 位）/ byte（8 位）**语义独立手算，逐族规则：

- `add.*`：`x + 0 = x`（按有符号/零扩展写满 64 位）
- `sub.*`：`x − 0 = x`
- `mul.*`：`x × 0 = 0`
- `cmp.*`：`cmp(x, 0)` ⇒ 有符号 −1/0/1；无符号 0/1
- `div.*`：`x / 0` ⇒ §1.4 定值表（`div.sb/sw/st/so` 全 1；`div.ub` 0xFF、`div.uw` 0xFFFF、`div.ut` 0xFFFFFFFF、`div.uo` 全 1，均零扩展写满）
- `rem.*`：`x mod 0` ⇒ 被除数（有符号符号扩展 / 无符号零扩展写满 64 位，§1.4 定值表）
- `shl.*` / `shr.*`：移位量为 0 ⇒ 结果 = 源值（按宽度语义）
- `rol.b`：循环量为 0 ⇒ 结果 = 源值

另需重生成入库数据（禁止手改）：
- `make inst-signature-data`（`expected.tsv`、`inputs.sha256`）
- `python3 tools/infra/check_case_ledger.py --write`（`tests/case-ledger.tsv`）

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，检查点计数含新增 18 点）。
5. 本任务 18 个镜像在 **qemu、gem5** 实跑 PASS；chipyard 单例 <5 min 时同样实跑，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：至少抽 3 个文件（1 个 cmp、1 个 div/rem、1 个移位）把新增期望改错 ⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，主工作树执行 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改上述 18 个 `.S`、3 个生成物与本任务书；不碰 `spec/`、`.tao/contracts/`、宏层、其它册、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 点号顺延，`.faulttab` 不留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
