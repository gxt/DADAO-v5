# m24-testcases-001: or.o/rem.so 单源 rd0 用例补齐（rd0 作源 D / 作除数）

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tests/inst/` 与其生成物）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：运行期证据目录内的 `run.sh` 29/29 检查通过（FAIL=0），覆盖 L1 生成物、L2 全量 `.S`、qemu/gem5/chipyard 实跑与注入反例。
**修改文件**：
- `tests/inst/04-arith-logic-octa/or.o_orrr_rd.S`（点 15：rd0 作源 D；fault 15→16）
- `tests/inst/04-arith-logic-octa/rem.so_orrr_rd.S`（点 19：rd0 作除数；fault 19→20）
- `tests/data/inst-signature/expected.tsv`、`tests/data/inst-signature/inputs.sha256`（`make inst-signature-data` 生成）
- `tests/case-ledger.tsv`（`check_case_ledger.py --write` 生成）
- 本任务书

**验收结果**：
- `make validate-vectors` rc=0：156/156 M1 identities，275 `.S` 载体。
- `make inst-signature-data` rc=0（重生成前后 expected/inputs md5 不变：275 镜像 / 4743 槽）；`check_inst_sig.py --data-only` rc=0；`sha256sum -c inputs.sha256` 287/287 OK rc=0。
- `check_case_ledger.py --write` rc=0（md5 幂等）；`make check-case-ledger` rc=0（5955 条）。
- `make check-inst-asm` rc=0：275/275 镜像、646 例；or.o 检查点 15（120 B）、rem.so 检查点 19（152 B）。
- `run_inst_tiny.py --platforms qemu,gem5` rc=0：2/2 PASS；chipyard 2/2 PASS（单例约 9 s，<5 min）。
- `check-inst-headers` / `check-inst-macro-scope` / `check-tests-index` / `check-knowledge-refs` 均 rc=0。
- 注入：or.o 点 15 期望改 `0x0123456789ABCDEE`、rem.so 点 19 期望改 `0x65` ⇒ 各自 rc=1 且退出码 qemu=15/19；`cp`+md5 还原（md5 与起始快照一致）后回绿 rc=0。

**新发现/坑**：`run_inst_tiny` 的 `rc {'qemu': N}` 直接给出失败点号，适合做「注入→点名点号」断言；生成命令均幂等，可用 md5 前后对账判「入库 == `.S` 派生」。证据脚本注入阶段使用独立 phase 目录（默认段与 `inj/` 分离）。
**遗留问题**：无

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查两个 `.S`、生成物差异与证据脚本：

- 语义：or.o 点 15 `rd5=rd6|rd0`，rd5 初值全 1、rd6=`0x0123456789ABCDEF`、rd0 作源读出 0 ⇒ 期望 `0x0123456789ABCDEF`；rem.so 点 19 `rem.so rd5, rd6, rd0`，rd0 作除数读出 0 ⇒ 被除数 `0x64` 符号扩展原样。均按 `spec/SimRISC-04` §1.4/§2.1/§2.3 独立手算，未用实现实测反推。
- 宏参数序与 `TEST_AR_ORRR(pt, mnem, dst, dstinit, c, cval, d, dval, exp)` 一致；rd0 只作源 D，宏内 `<src>=rd0` 跳过装载，合法。
- 点号：链例 1..15（or.o）/ 1..19（rem.so），fault 顺延到 16/20；`run_inst_tiny` 的 `pts_ok` 与 `check-inst-asm` 故障链实跑均通过，无洞/无重复。
- 生成物：仅用 `make inst-signature-data` 与 `check_case_ledger.py --write` 产生；重生成 md5 幂等，`--data-only` 与 sha256 校验一致。
- 证据脚本：主工作树拒跑 rc=2；每项打印期望/实际/rc；计数现场派生（`.S` 数、sha 行数）；注入用独立 `inj/` phase 目录，`cp`+md5 还原，无 `git checkout/restore/stash`，无 `tee` 吞码。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 无未修 finding（自审未发现需修项） | — | — | 运行期证据脚本 29/29 PASS |

#### 第 1 轮 reviewer 验收

**重跑记录**（全部本人执行，rc 取被检命令自身；不采信完成区）：

1. `make validate-vectors` rc=0（156/156 M1 identities，275 .S 载体）；`check_inst_sig.py --data-only` rc=0（275 镜像 / 4743 槽）；`sha256sum -c inputs.sha256` rc=0（OK 数 287 == 现场行数 287）；`make check-case-ledger` rc=0（现场 5955 条）。
2. `make check-inst-asm` rc=0：`275/275 镜像通过（… 链例 + 故障链 646 例）`；其日志含 `or.o_orrr_rd.S chain 检查点 15 / {'qemu': 120} B`、`rem.so_orrr_rd.S … 检查点 19 / {'qemu': 152} B`。
3. `run_inst_tiny.py --platforms qemu,gem5 --id or.o_orrr_rd --id rem.so_orrr_rd` rc=0，2/2 PASS（`rc {'qemu': 0, 'gem5': 0}`）；chipyard 模拟器存在，单例实跑 rc=0，2/2 PASS（`{'chipyard': 120/152} B`）。
4. `check-inst-headers` / `check-inst-macro-scope` / `check-tests-index` / `check-knowledge-refs` 全 rc=0。
5. 证据脚本：审核通过（每条断言有可达 FAIL 路径；计数现场派生；注入用独立 phase 目录；`cp`+md5 还原；以 cwd 推仓库根并与 worktree 首项比对）。任务树重跑 rc=0，`29/29 检查通过；FAIL=0`；主工作树执行 rc=2 拒跑（`refusing to run in the main worktree`），且该次执行未在主树写入任何文件（主树唯一脏文件 mtime 早于本次执行）。
6. 独立注入（reviewer 用 sed 改 `.S` 期望，非脚本内机制）：or.o 点 15 期望改 `…CDEE` ⇒ rc=1 且 `rc {'qemu': 15}` 点名点 15；rem.so 点 19 期望改 `…65` ⇒ rc=1 且 `rc {'qemu': 19}` 点名点 19；`cp` 还原后 md5 与起始快照逐字节相等，各自回绿 rc=0 PASS；`git status` 恢复干净。全程未用 `git checkout/restore`。
7. 生成物非手改：`make inst-signature-data` 与 `check_case_ledger.py --write` 重跑 rc=0，`expected.tsv`/`inputs.sha256`/`case-ledger.tsv` md5 与起始快照全相等 ⇒ 入库数据确由 `.S` 派生。
8. 语义独立手算：or.o 15 = `0x0123456789ABCDEF | rd0(=0)` = `0x0123456789ABCDEF`（SimRISC-04 §2.1 全 64 位逐位或 + §2.3 IDL + SimRISC-00 §1 rd0 恒 0 只读）；rem.so 19 = `0x64 mod 0` ⇒ 除零定值 = 被除数 `0x64`（§1.4 定值表 + §2.3 IDL `b==0 ⇒ rd[rdHB]=a`）。与 `expected.tsv` 两行逐字节一致。
9. 点号：or.o 1..16、rem.so 1..20 连续、唯一、无洞、≤127，fault 顺延 16/20。

**约束核验**：`git show --stat cc75674e3` 共 6 文件，与完成区「修改文件」逐项一致（两个 `.S`、`expected.tsv`、`inputs.sha256`、`case-ledger.tsv`、本任务书）；`.S` diff 仅各插 1 例 + fault 顺延；`spec/`、`.tao/contracts/`、`tests/inst/macros/`、`components/`、`Makefile` 命中数 0；任务书与本审阅记录均无具体运行期路径（证据目录、临时目录、家目录、宿主绝对路径）；完成区所报数字（156/156、4743、287/287、5955、275/275、646、120/152 B、29/29）与本人实测逐项吻合。

**判决**：**Accepted** —— 验收标准 1–7 与全部硬约束在本人重跑下全部通过，无虚报、无凑绿、无越界改动。

