# m24-testcases-006: cs.*（rd 变体）rd 源 rd0 用例补齐（5 文件）

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-testcases-001`（判据与写法）
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：1 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

按「每个 rd 源位要有孤立 rd0 用例」审计 `tests/inst`，`cs.*` 的 **rd 变体**目前只覆盖了「条件寄存器 = rd0」，未覆盖其余 rd 源位：

- `cs.eq`/`cs.ne`：比较操作数 B（`rdHB`）与赋值源 D（`rdHD`）都没有 rd0 用例；
- `cs.n`/`cs.z`/`cs.p`：赋值源 D（`rdHD`）没有 rd0 用例（条件 A=rd0 已覆盖）。

`cs.*` 的 **rf 变体**（`cs.n_rrrr_rf` 等）条件寄存器 rd0 已覆盖、候选在 rf 组，不在本任务。

## 目标 / 范围

只改 `tests/inst/02-reg-copy/` 下 5 个 `.S`，按语义补链例，点号插在 `__TEST_END` 之前、fault 段点号顺延。`TEST_CS1`/`TEST_CS2` 目前只在条件/比较操作数为 rd0 时跳过装载，赋值源 `\d` 仍无条件 `set.rd`；D=rd0 用例需给这两个宏的 `set.rd \d` 加 `.ifnc \d, rd0` 守卫（最小宏改动，等价于 `TEST_AR_*` 既有写法），并确认 `check-inst-macro-scope` 仍绿。其余宏/正文不改。

期望值按 `spec/SimRISC-02` 的 `cs` 语义独立手算（`cs.eq`：A==B ⇒ `rdHC = rdHD`，否则不变；`cs.ne`：A!=B ⇒ 赋值；`cs.n`：A<0 ⇒ `rdHB=rdHC` 否则 `rdHD`；`cs.z`：A==0 ⇒ `rdHC` 否则 `rdHD`；`cs.p`：A>0 ⇒ `rdHC` 否则 `rdHD`）：

1. `cs.eq`（2 条）：
   - B=rd0、A 非零 ⇒ 不相等 ⇒ 目的保持初值（测 B 读出 0）；
   - A=B 非零、D=rd0 ⇒ 赋值 0（测 D 写出 0）。
2. `cs.ne`（2 条）：
   - B=rd0、A 非零 ⇒ 不等成立 ⇒ 目的 = D（D 取非零，测 B 读出 0）；
   - A 与 B 为两个不同非零值、D=rd0 ⇒ 赋值 0（测 D 写出 0）。
3. `cs.n`/`cs.z`/`cs.p`（各 1 条）：D=rd0，条件取**不成立**（使选中 D），期望目的写 0；同时证明 D 的 rd0 被读。

注意 `cs.eq/ne` 的「不赋值」例必须给目的非零初值并与期望比较；`cs.*` 目的为 rd0 的 ILLI 故障例保持原样。

另需重生成入库数据（禁止手改）：
- `make inst-signature-data`（`expected.tsv`、`inputs.sha256`）
- `python3 tools/infra/check_case_ledger.py --write`（`tests/case-ledger.tsv`）

## 验收标准（逐条贴真实 rc / 输出）

1. `make validate-vectors` rc=0。
2. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
3. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
4. `make check-inst-asm` rc=0（275/275 镜像，检查点计数含新增 7 点）。
5. 本任务 5 个镜像在 **qemu、gem5** 实跑 PASS；chipyard 单例 <5 min 时同样实跑，超时记 `NOT-APPLICABLE` + 原因。
6. 可达 FAIL：抽 2 个文件（1 个「不赋值」、1 个「赋值 0」）把新增期望改错 ⇒ 对应镜像 rc=1 且退出码点名该点；`cp` 备份 + md5 对账还原后回绿（禁 `git checkout/restore`）。证据脚本固定写「运行期证据目录内的 `run.sh`」，主工作树执行 rc=2 拒跑。
7. `make check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 约束

- 只改上述 5 个 `.S`、必要时 `tests/inst/02-reg-copy/02-reg-copy.inc` 的 D 守卫（`TEST_CS1`/`TEST_CS2`）、3 个生成物与本任务书；不碰 `spec/`、`.tao/contracts/`、其它册、`components/`、`Makefile`。
- 点号唯一、连续、≤127；fault 点号顺延，`.faulttab` 不留洞。
- 不 commit、不 push；完成区不写运行期路径；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
