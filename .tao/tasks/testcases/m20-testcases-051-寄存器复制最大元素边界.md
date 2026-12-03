# m20-testcases-051: 寄存器复制最大元素边界（2n ≤ 64 ⇒ n ≤ 32，补 32 元素用例）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（spec 语义已锁定：`rd0` 恒 0、`rb0`=IP、`rf0`=FCSR，见 `spec/SimRISC-00` §2.1；合法性见 `spec/SimRISC-02` §1 + 附录 B，无需改 spec/契约）
**可并行分片**：否（三文件同属 `02-reg-copy`，且共用 `tests/inst` 写面，须与 `tests/inst` 其它写者串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min；rb0=IP 运行期核对 + 点号平移 + 注入反例）
**状态**：待开始
**执行环境**：本地（qemu 单平台 `run_asm_suite --platforms qemu`；静态门控在本地）

## 背景（用户 2026-12-03 指出）

`tests/inst/02-reg-copy/` 三个文件把「最大合法元素个数」写错：

- 现有：`同组不许重叠 ⇒ 2n ≤ 63 ⇒ n ≤ 31`
- 正确：DADAO 每组 64 个寄存器（`rd0..rd63` / `rb0..rb63` / `rf0..rf63`），非重叠两段各 n 个 ⇒ 2n ≤ 64 ⇒ **n ≤ 32**；`immu6` 有效范围 1~63（`spec/SimRISC-02` §1）不构成更紧约束。

错误结论分布在头注释与边界例注释两处，均须改（「不得保留错误注释」）：

| 文件 | 头注释「最多 31 元素」 | 边界例注释「2n ≤ 63 ⇒ n ≤ 31」 | 现有 31 元素用例 |
|---|---|---|---|
| `rd2rd_orri_rd.S` | 第 6 行 | 第 77 行 | `{rd1:rd31} ← {rd32:rd62}` |
| `rb2rb_orri_rb.S` | 第 6 行 | 第 87 行 | `{rb1:rb31} ← {rb32:rb62}` |
| `rf2rf_orri_rf.S` | 第 9 行（另第 15/30 行「31 元口径」描述） | 第 137 行 | `{rf1:rf31} ← {rf32:rf62}` |

## spec 依据（不反推实现）

- `rd0` 固定为 0、只读，作源读出 0（`spec/SimRISC-00` §2.1）；目的为 `rd0` ⇒ ILLI（`dst_rd0`）。
- `rb0` 读出为**当前正在执行的指令的地址（IP）**、只读（`spec/SimRISC-00` §2.1）；目的为 `rb0` ⇒ ILLI（`dst_rb0`）。⇒ 32 元素布局里 `rb0` **只能作源**。
- `rf0` = FCSR，可作源读出完整 64 位（`spec/SimRISC-00` §2.3 / `spec/SimRISC-02` §1 注）；`rf2rf` 目的范围含 `rf0` ⇒ ILLI（`dst_rf0`）。
- 同组块复制（`rd2rd`/`rb2rb`/`rf2rf`）`immu6` = 1..63；任一起始 + `immu6` > 64 ⇒ ILLI；源/目的有任何交集 ⇒ ILLI（`mreg_range_overlap`，`spec/SimRISC-02` §1 + 附录 B）。非重叠两段 ⇒ 2n ≤ 64 ⇒ n ≤ 32。

**32 元素唯一布局**（64 寄存器恰好 32+32 非重叠；`rb0`/`rf0` 均不可作目的 ⇒ 只能落在源段）：

| 文件 | 源（含 0 号寄存器） | 目的 | 0 号寄存器核对 |
|---|---|---|---|
| `rd2rd` | `{rd0:rd31}` | `{rd32:rd63}` | `rd32 == 0`（rd0 恒 0） |
| `rb2rb` | `{rb0:rb31}` | `{rb32:rb63}` | `rb32 == IP`（运行期捕获，见下） |
| `rf2rf` | `{rf0:rf31}` | `{rf32:rf63}` | `rf32 == rf0`（先捕获再核） |

## 范围

1. **改注释**：三文件的**全部**「最多 31 元素 / 2n ≤ 63 ⇒ n ≤ 31」改为「最多 32 元素 / 2n ≤ 64 ⇒ n ≤ 32」；现有 31 元素边界例注释去掉「最大」措辞（改为「31 元素」，非法定上限）；`rf2rf` 第 15/30 行「31 元口径」描述同步改「32 元」。
2. **新增真正 32 元素边界用例**（按 spec 合法性，置于现有 31 元素例之后、`__TEST_END` 之前）：
   - `rd2rd`：源 `{rd0:rd31}`（`rd0` 恒 0，`rd1..rd31` 用 `set.rd` 已知值）、目的 `{rd32:rd63}`；核 `rd32 == 0`（`__CHECK_RD`）与 `rd63`（== `rd31` 已知值）。
   - `rb2rb`：源 `{rb0:rb31}`（`rb0` 只读=IP、不可 `set.rb`；`rb1..rb31` 用 `set.rb` 已知值）、目的 `{rb32:rb63}`；核 `rb33..rb63`（== 已知值，经 `st.o`+`__CHECK_MEM`/`__VERIFY_MEM`）与 `rb32 == IP`。`rb0`=IP 核对：复制**紧邻前**用 `rb2rd {rdX}, {rb0}` 捕获 IP，复制后 `rb2rd {rdY}, {rb32}` 读回，核 `rdY == rdX + 4`（每条指令 4 字节；用 `add`/`cmp`/`br` 判定，断言须可达 FAIL）。**不得硬编码绝对地址**。
   - `rf2rf`：源 `{rf0:rf31}`（`rf0`=FCSR 不可写，先 `rf2rd` 捕获其完整 64 位到 `rdX`；`rf1..rf31` 用 `set.fo` 或 `ldm.o` 从 MSTORE 装已知值）、目的 `{rf32:rf63}`；先核 `rf32 == rdX`（== 捕获的 rf0，`__VERIFY_EQ_RD`），再核 `rf33..rf63`（== 已知值 / MSTORE 偏移，复用 `__VERIFY_MEM_RF`/`__CHECK_MEM_RF`）。
3. **点号平移**：新增一个链例 ⇒ 后续用例点号 +1（各文件故障例 `TEST_FAULT_*` 首参点号、`__CHECK`/`__VERIFY` 点号、头注释「用例：encoding N / semantic N / boundary N / overlap N（链例 N + 故障例 N）」计数）必须同步改，保持「失败点号 = 用例序号」连续且唯一。
4. **不改**：不新增/删除 id；不改 `MSTORE`/`RDATA`/`SCRATCH` 数据单元语义；不改 `02-reg-copy.inc` 宏（除非 32 元素例确须且不破坏其它册用宏——优先用既有宏，若改须在完成区单独说明并证明不影响其它册）。

## 验收

1. `run_asm_suite` qemu 跑 `02-reg-copy` 三个镜像（`rd2rd_orri_rd`、`rb2rb_orri_rb`、`rf2rf_orri_rf`）全 PASS，贴真实 rc（至少 3 例，含新 32 元素边界例点号）；静态门控 `check-tests-index`、`check-inst-macro-scope` 等 rc=0（S2/RA0 无回归）。
2. 32 元素边界例断言真实可达 FAIL：把注释改回「2n ≤ 63 ⇒ n ≤ 31」或把某条断言期望改错（如 `rd32` 期望改非 0、`rb32` 增量改 8、`rf32` 期望改错值）⇒ 红；`cp`+md5 还原 ⇒ 绿（禁 `git checkout`/`restore`/`stash`）。
3. `git diff` 只含三个 `.S` + 本任务书；不改 `spec/`、契约、`02-reg-copy.inc`（若确须改 inc，完成区单独披露并证明不破坏其它册）。
4. 证据脚本固定名 `run.sh` 落运行期证据目录；完成区 ≤30 行、无运行期路径。

## 约束

- 独立 worktree（分支 `m20-testcases-051`）；不提交 git；还原一律 `cp`+md5；证据 `run.sh` 在运行期证据目录内。
- `tests/inst` 是共享写面，与 `m20-testcases-027`（B 阶段，改 `11-cfx`）及任何在跑的 `tests/inst` 写者串行；本件只改 `02-reg-copy/` 3 文件，无直接文件重叠。
- 禁改 spec/契约；`rb0` 语义以 `spec/SimRISC-00` §2.1（rb0=IP、只读）为准，不套用其它 ISA 的「0 号寄存器恒 0」经验。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
