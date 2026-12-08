# m20-testcases-070: add.si 头注释订正 + add/sub/mul 双目的单源 rd0 用例补齐

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：2–3 h
**档位**：中改
**状态**：待开始（实现中）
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
