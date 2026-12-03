# m20-testcases-051: 寄存器复制最大元素边界（2n ≤ 64 ⇒ n ≤ 32，补 32 元素用例）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（spec 语义已锁定：`rd0` 恒 0、`rb0`=IP、`rf0`=FCSR，见 `spec/SimRISC-00` §2.1；合法性见 `spec/SimRISC-02` §1 + 附录 B，无需改 spec/契约）
**可并行分片**：否（三文件同属 `02-reg-copy`，且共用 `tests/inst` 写面，须与 `tests/inst` 其它写者串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min；rb0=IP 运行期核对 + 点号平移 + 注入反例）
**状态**：待验收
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

**测试结果**：`run.sh` 67 项全 PASS（rc=0）。三镜像 qemu 全绿：rd2rd 检查点 12 / 96 B、rb2rb 11 / 88 B、rf2rf 12 / 96 B（rc 全 0，字节流 = 8×检查点数）；`02-reg-copy` 全册 17/17 镜像通过（链例 + 故障链 48 例）。
**修改文件**：
- `tests/inst/02-reg-copy/rd2rd_orri_rd.S`（注释 2n≤64⇒n≤32、头计数 boundary 5/链例 12、新增 32 元素例点号 12、故障例 12..17→13..18）
- `tests/inst/02-reg-copy/rb2rb_orri_rb.S`（同上 + 文件专用宏 `__VERIFY_RB_MSTORE`；头计数 boundary 5/链例 11、新例点号 11、故障例 11..16→12..17）
- `tests/inst/02-reg-copy/rf2rf_orri_rf.S`（头 3 处「31 元」措辞改 32；头计数 boundary 4/链例 12；新例点号 10、overlap 10→11、rf0 11→12、故障例 12..17→13..18）
- `tests/case-ledger.tsv`（**生成物**：`check_case_ledger.py --write` 重生成；L1 门控要求，非手改）
**验收结果**：
- 32 元素部署：rd2rd `{rd32:rd63} ← {rd0:rd31}`（rd32==0、rd33=源首、rd63=源末）；rb2rb `{rb32:rb63} ← {rb0:rb31}`（rb32==IP、rb33..rb63 逐元素比 MSTORE）；rf2rf `{rf32:rf63} ← {rf0:rf31}`（rf32==同刻 rf0、rf33..rf63 逐元素比 MSTORE）。
- `rb0`=IP 捕获：复制紧邻前 `rb2rd {rd22}, {rb0}`、复制后 `rb2rd {rd23}, {rb32}`、`add.si rd22, 4`、`__VERIFY_EQ_RD 11`；无绝对地址字面量。
- 注入红：rd32 期望 0→1 ⇒ guest rc=12；IP 增量 4→8 ⇒ rc=11；rf32 读回 rf32→rf33 ⇒ rc=10（点号 = 新用例序号，证明断言可达 FAIL）。`cp`+md5 还原 ⇒ md5 相同、rc=0、字节流 == 交付态。
- 门控：check-tests-index / check-inst-macro-scope（含 --selfcheck 17 项，含 S2）/ check-case-ledger / validate-vectors 全 rc=0；`git diff` 仅上述 4 文件（+.tao 任务书）。
**新发现/坑**：
- **`ldm.o` 到 rb 段会覆盖保留寄存器**：`ldm.o {rb13:rb31}, [rb12, rd0]` 覆盖 rb29（SCRATCH 落点）/rb30（结果缓冲写指针）⇒ 后续 `st.o`/`SIGUPD` 地址错，guest 死在异常里（qemu rc=-2 超时、0 字节流）。修法：装载后按原值重装 rb29/rb30，并把 rb61/rb62 的期望写为 SCRATCH / `TEST_BUF + 8*__NCHECK`（首版漏了，靠 qemu 超时暴露）。
- 头注释计数原「boundary 3 / overlap 1」无对应 overlap 链例，属旧布局残留；本件按现场 section 改准（rd2rd/rb2rb 去掉空 overlap 桶，rf2rf 保留真 overlap 例）。
- `case-ledger.tsv` 的身份**含行尾 `@@` 注释**：改注释同样触发漂移，须 `--write` 重生成。
- 证据脚本首版 bug：`jq_rec` 漏 `rec[0]`、D 段把 suite rc（恒 1）当失败点号、还原态字节流错比注入态；已修（失败点号改读 JSON `platforms.qemu.rc`）。
**遗留问题**：无（`02-reg-copy.inc` 未改；spec/契约未改；rb2rb 新例复用 MSTORE/MSTORE+96 两段装载避开 base∈dest 的 ldm 合法性冲突）。
**复核**：第 1 轮 Accepted（2026-12-03；67/67、三注入 12/11/10、独立 IP 注入红/还原绿）

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-03）

**重跑记录（reviewer 亲自执行，worktree 根）**：
- 运行期证据目录内 `run.sh`：**67 项全 PASS，rc=0**。A 段注释口径（三文件「2n ≤ 64」各 ≥1、旧口径残留 0、32 元复制语句 3 条在场、IP 捕获在场）、A8–A10 点号 12/11/12 连续 + 故障例 6；C 段三镜像 qemu rc=0（检查点 12/11/12，字节 96/88/96 = 8×检查点）；D 段三注入各红到新例点号（rd32→rc=12、IP 4→8→rc=11、rf32→rf33→rc=10）+ `cp`/md5 还原回绿、字节流 == 交付态；F 段全册 **17/17 镜像通过（48 例）rc=0**。
- 独立注入（reviewer 自做，非脚本 D 段）：`rb2rb` 的 `add.si rd22, 4` → `8`（md5 `5a4af764…`→`9c1918dd…`）⇒ 重跑 **[FAIL] rc {'qemu': 11} / suite rc=1**；`cp` 还原 md5 回 `5a4af764…`（相等）⇒ 重跑 **rc=0 PASS 11 检查点 / 88 B**。
- 门控：`check-tests-index`（total=514）rc=0、`check-arch-self-test` rc=0、`check-asm-prose` rc=0、`check-case-ledger`（5902 条现场身份）rc=0、`git diff --check` rc=0；`check-linux-switch-last` **S2 4/4 rc=0**、`check-linux-ra0` **RA0 22/22 rc=0**（无回归）。
- `case-ledger.tsv`：`check_case_ledger.py --write` 重生成后 md5 `71c01b70…` 与交付态**逐字节相同** ⇒ 确系生成物非手改。
- 证据脚本审核：主工作树实跑**拒绝 rc=2**；注入各用独立 phase 目录（inj-*/restored-*）；断言均有可达 FAIL 路径、无恒真。

**约束核验**：① 注释三处均 `2n ≤ 64 ⇒ n ≤ 32`，全目录 grep 无 `2n ≤ 63`/`最多 31 个元素` 残留 ✓；② 布局合 `spec/SimRISC-02 §1`：三例目的起始 32 ≠ 0 号、源/目的区间 [0,31]∩[32,63]=∅、32+32=64 ≤64、immu6=32 ∈1..63 ✓；③ `rb32==IP+4` 经 `rb2rd {rd22},{rb0}` 捕获 → 复制 → 读回 → `add.si rd22,4` → `__VERIFY_EQ_RD 11`，无绝对地址字面量；`rf0` 先 `rf2rd` 捕获再比 ✓；④ 变更集仅 3 个 `.S` + `case-ledger.tsv` + 本任务书（B4 PASS），未动 spec/契约/`.inc` ✓；⑤ 未提交 git ✓。

**判决：Accepted**（engineer 达标；终审归 architect）。

### 第 1 轮 engineer 自审（2026-12-03）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 rb2rb 新例 `ldm.o {rb13:rb31}` 覆盖 rb29/rb30（保留）⇒ guest 超时 | ✅已修 | 装载后 `set.rb rb29, SCRATCH` / `set.rb rb30, TEST_BUF+8*__NCHECK`；rb61/rb62 期望随之写成这两常量 | qemu 由 rc=-2 转 rc=0；证据 D2 注入红/还原绿 |
| F2 rb2rb 源初值若用 `ldm.o {rb1:rb31}`，base rb12 落在 dest 内（合法性冲突） | ✅已修 | 拆两段（`{rb1:rb11}` + `{rb13:rb31}`，第二段 base=MSTORE+96）避开 base∈dest | 汇编通过 + qemu 绿 |
| F3 头注释计数与现场 section 不符（rd2rd/rb2rb 的 overlap 桶无对应链例） | ✅已修 | 按现场改 boundary 5 / 链例 12、11；rf2rf boundary 4 / 链例 12 | A8–A10 现场派生计数与「点号 1..N 连续」全 PASS |
| F4 rf2rf 新例 rf0 期望若钉字面量会绑定硬件 FCSR 位型 | ✅已修 | 运行期 `rf2rd` 捕获 rf0、复制后 `__VERIFY_EQ_RD 10` 比 rf32 | C 段 rf2rf rc=0；D3 改读回 rf33 ⇒ rc=10 |
| F5 证据脚本自身不含可达 FAIL（首版 jq/rc 语义错） | ✅已修 | `jq_rec` 取 `hits[0]`；D 段断 suite rc≠0 且 guest rc=失败点号；还原态与交付态比字节流 | 重跑 67 项全 PASS；3 处注入均红到新例点号 |
