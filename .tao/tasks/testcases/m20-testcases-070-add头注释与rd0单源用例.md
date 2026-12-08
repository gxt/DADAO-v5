# m20-testcases-070: add.si 头注释订正 + add/sub/mul 双目的单源 rd0 用例补齐

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：2–3 h
**档位**：中改
**状态**：已验证
**执行环境**：本地

## 背景（用户 2026-12-08 复核 add/and 系列时发现）

1. `tests/inst/04-arith-logic-octa/add.si_riii_rd.S` 第 4 行写「双目的用例高半 `__VERIFY_RD` + 低半 `__CHECK_RD`（两条断言共用点号）」，但 `add.si` 是**单目的**（`rd ← rd + SX(imms18)`，见 `spec/SimRISC-05-64位地址运算.md` §2；rd 形态见 `spec/SimRISC-04-64位数据运算.md`），该句是从双目的文件复制来的错误说法。主会话核查发现**同类错误共 9 个文件**（见下）。
2. `add.so`/`add.uo` 对「rd0 作源」只测了**两源同为 rd0** 的规范编码字（`0x51FC1000`/`0x50FC1000`），缺「只有一侧源是 rd0」的用例，无法区分「rd0 在 C/D 两个源位各自读出 0」是否都成立。

主会话另核：同族 `sub.so/sub.uo/mul.so/mul.uo` 也存在同一缺口（`cmp.*`、`clmul.o` 已有单源 rd0 用例，无需补）。

## 范围

### A. 头注释订正（只改注释，不改用例）

以下 9 个**单目的**文件第 4 行删去「； 双目的用例高半……（两条断言共用点号）」从句，与 `and.o_orrr_rd.S` 等正确写法对齐（`@@ 初值用 …、期望内联`）：

- `04-arith-logic-octa/add.si_riii_rd.S`
- `04-arith-logic-octa/cmp.ui_rrii_rd.S`、`cmp.si_rrii_rd.S`、`cmp.uo_orrr_rd.S`、`cmp.so_orrr_rd.S`
- `04-arith-logic-octa/rem.so_orrr_rd.S`、`rem.uo_orrr_rd.S`
- `04-arith-logic-octa/div.so_orrr_rd.S`、`div.uo_orrr_rd.S`

若在这 9 个文件里还发现 `__VERIFY_RD`/双目的真实用例（非注释），一并报出；不得改动任何期望值。

### B. 双目的单源 rd0 用例（每文件 2 条，共 12 条）

对 `add.so/add.uo/sub.so/sub.uo/mul.so/mul.uo` 各补 2 条 `TEST_AR_DUAL`：

- **C 源为 rd0、D 源非 0**；**C 源非 0、D 源为 rd0**；
- 目的两半初值取**非零**且与期望不同（证明结果确实被写），D 源取**非 0 非 1**（如 2 或 5），期望值按各自语义手算并在注释写明（so 有符号、uo 无符号，add 看进位、sub 看借位、mul 看乘积）；
- 点号顺延插入到正常用例段末尾、fault 段之前，并保持全文件点号唯一（fault 段点号可顺延）；
- 每文件用例数仍 ≤127。

## 验收

- `make validate-vectors` rc=0；
- 三个新增/改动文件（按平台）在 **qemu、gem5** 上实跑 PASS；chipyard 若单例 <5 min 也跑，超时则记 `NOT-APPLICABLE` 并说明；
- 新用例是**可达 FAIL** 的：把某条期望值或 rd0 初值改错 ⇒ 该点断言变红，`cp`+md5 还原后回绿（证据脚本放「运行期证据目录内的 `run.sh`」）；
- 头注释订正后 `grep -rn '双目的用例高半' tests/inst` 只剩真正双目的文件（add/sub/mul.so|uo、clmul.o 等）；
- 证据 `run.sh` 正例 PASS + 注入 FAIL；主工作树 rc=2（若脚本有该判据）。

## 约束

不改 `spec/`、契约、版本号；不改其它用例期望值；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 完成区

**测试结果**：通过 19/19（证据脚本 A1–A9、B×3 平台、C0–C5、D0）；无失败。`check-inst-asm` 275/275 镜像（链例+故障链 646 例）。
**修改文件**：
- 9 个单目的文件第 4 行删除双目从句（`add.si`、`cmp.{ui,si,uo,so}`、`rem.{so,uo}`、`div.{so,uo}`）；同批核对均无真实 `__VERIFY_RD`。
- 6 个双目的文件各补 2 条单源 rd0 用例并把故障例点号顺延 2：`add.so` 17/18（故障 19/20）、`add.uo` 16/17（18/19）、`sub.so` 15/16（17/18）、`sub.uo` 15/16（17/18）、`mul.so` 18/19（20/21）、`mul.uo` 17/18（19/20）。
- `tests/data/inst-signature/{expected.tsv,inputs.sha256}`（重生成：+12 槽、15 个 `.S` 哈希）与 `tests/case-ledger.tsv`（重生成）。
**验收结果**（逐条）：
1. `make validate-vectors` rc=0（275 载体）。
2. `make check-inst-asm` rc=0（275/275；新增/改动 6 镜像各 16–19 检查点全 PASS）。
3. qemu / gem5 / chipyard 三平台各 6/6 镜像 PASS（rc=0；chipyard 单例约 1.5 s，均实跑）。
4. 注入：`add.so` 点 17 期望低半 5→6、`mul.uo` 点 18 期望 0→1 ⇒ rc=1 且分别点名点号 17/18；`cp`+md5 还原 2/2 OK ⇒ rc=0、2/2 回绿。
5. `grep -rn '双目的用例高半' tests/inst` 仅剩 7 个真双目的文件（add/sub/mul.so|uo、`clmul.o`），9 个单目的文件 0 命中。
6. 证据脚本（运行期证据目录内的 `run.sh`）正例 PASS + 注入 FAIL 均符合预期，主工作树执行 rc=2 拒跑。
**新发现/坑**：`expected.tsv` 每个点号只记录最后一条（低半）断言的内联常量，高半由运行期 `__VERIFY_RD` 守护；派生的期望仍完全来自 `.S` 内联，不从引擎反推。头注释改动会改变 `inputs.sha256` 中该文件哈希，须一并重生成。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审
- 逐条复算 12 条新期望：`add.so/uo` 0+5=5、2+0=2；`sub.so` 0−5=−5（高全 1、低 …FB）、2−0=2；`sub.uo` 0−5 借位 1、低 …FB、2−0 借位 0/低 2；`mul.so/uo` 0×5=0、2×0=0。均按 `SimRISC-04`/`SimRISC-05` 语义独立手算，非实测反推。✅
- 目的两半初值均非零且与期望不同（全 1 或 0x1111…/0x2222…），可证明两半确被写；非 rd0 源取 5/2（非 0 非 1）；两源位分别独立为 rd0，覆盖 C/D 两侧读取 0。✅
- 点号连续性由 `check-inst-asm` 现场扫描确认（各文件链例 16–19 + 故障例 2，1..N 连续且 ≤127）；宏未改、其它期望值未动。✅
- `validate-vectors`/`check-case-ledger`/`inst-signature --data-only`/`check-tests-index`/`check-inst-headers`/`check-inst-macro-scope`/`check-inst-asm` 全 rc=0；三平台实跑 6/6。✅
- 证据脚本：注入段独立 tag/工作目录，`cp`+md5 还原（禁 `git checkout/restore`），注入非空由 md5+diff 双证；主工作树拒跑。✅
- 判决：无未修 finding。

### 第 1 轮 reviewer 验收（2026-12-08，中改档 ≤30 min）

**重跑（全部本人实测，rc 取被检命令自身退出码）**
- `make validate-vectors` rc=0（156/156、275 载体）；`tools/infra/check_case_ledger.py` rc=0（现场 5929 条）；`tools/testcases/inst/check_inst_sig.py --data-only` rc=0（275 镜像 / 4717 槽，生成==入库）；`check_tests_index.py`、`check_inst_headers.py`、`check_inst_macro_scope.py` 均 rc=0。
- `make check-inst-asm` rc=0：`run_asm_suite: 275/275 镜像通过（… 646 例）` + `check-inst-asm: PASS`。
- 运行期证据目录内的 `run.sh` 重跑 rc=0、`ALL PASS`：A1–A9、B qemu/gem5/chipyard 各 6/6、C0–C5、D0 共 19/19 全 PASS（与完成区「19/19」一致）。

**逐条核验**
- A 段：9 文件 `git diff` 各仅 1 行（第 4 行删双目从句，与 `and.o_orrr_rd.S` 第 4 行逐字一致）；9 文件 `grep '__VERIFY_RD\|TEST_AR_DUAL'` 无命中；`grep -rn '双目的用例高半' tests/inst` = 7 文件（add/sub/mul.so|uo + clmul.o），集合与真双目的文件一致。
- B 段手算 12 条全对：add.so 0+5=5、2+0=2；add.uo 进位 0 ⇒ (0,5)、(0,2)；sub.so 0−5=−5 ⇒ (全1, …FFFB)、2−0=2；sub.uo 借位 1 ⇒ (1, …FFFB)、借位 0 ⇒ (0,2)；mul.so/uo 0×5=0、2×0=0。C/D 位 = C=rd0/D=5 与 C=2/D=rd0（D 非 0 非 1）；目的初值 FF…/0x1111…/0x2222… 均非零且 ≠ 期望。
- 点号：6 文件 1..N 连续唯一（20/19/18/18/21/20），fault 段各顺延 +2 无重号/跳号，最大 21 ≤127。
- 生成物：`expected.tsv` +12 行（低半值与手算逐条一致）、`inputs.sha256` 15 个哈希与 `.S` 实际一致（`--data-only` 现场重派生 rc=0）、`case-ledger.tsv` +24/−12（12 新增 + 12 故障点号顺延，无既有期望被改）。
- 注入（本人独立复现）：**只改高半期望**（add.so 点 17 高 0→1、sub.so 点 15 高全1→0，低半不动）⇒ qemu rc=1、`rc {'qemu': 17}` / `{'qemu': 15}` 判红；`cp` + `md5 -c` 还原 2/2 OK 且 md5 与注入前快照相等 ⇒ 复跑 rc=0、2/2 镜像通过。**高半期望确被运行期 `__VERIFY_RD` 断言，非假绿**。
- 范围：变更 19 文件（任务书 + 15 个 `.S` + 3 个生成物），无 `spec/`、`.tao/contracts/`、版本号；主工作树 `git status -uall` 0 行；验收前后快照对账 `diff` rc=0、36 文件 md5 全 OK。

**判决：Accepted**（验收命令块在本人重跑下全绿，硬约束无违反；本判决仅证明工程师达标，终审由 architect 做）

