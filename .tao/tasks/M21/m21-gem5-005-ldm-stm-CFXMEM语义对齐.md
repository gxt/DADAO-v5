# m21-gem5-005: 多元素 `ldm/stm` 的 CFXMEM 语义对齐（gem5 vs wuming RTL）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-003`（Minor 功能对拍，验收中；003 合入并验证后再派本件）
**可并行分片**：否（同一 `components/gem5` 组件，共享 `inst.cc`/`exec/b1` 核心；与 `m21-gem5-006/007` 按根因独立但同组件单写者，串行/stacked）
**预估**：3–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + chipyard RTL 参照）

## 背景（003 证据）

`m21-gem5-003` 逐指令对拍在 `ldm`/`stm` 越界（guard 边界）场景下发现 gem5 与 wuming RTL 的 **CFXMEM 语义不一致**：

- gem5：**逐元素先写回**（先写 `elem0`），随后在 guard `0x…40000` 处报错；
- RTL：**整段预检**，`exc.info` = 基址 `0x…3fff8`（不是触发元素地址）；
- 记录位置：`ldm` pos704、`stm` pos886。

`DADAO-12 §精确异常 / 多元素内存指令例外` 已确认 `ldm.*`/`stm.*` **允许部分生效**、`excp_cause_ip` 仍指该指令、异常原因码与触发元素一致；但 `exc.info`（`excp_cause_info`）取值（基址 vs 触发元素地址）与**预检顺序**（整段预检 vs 逐元素推进）需按 `spec/SimRISC-01` 原文核对——003 只报了现象，未定哪侧错。

## 范围

1. 查 `spec/SimRISC-01`（`ldm`/`stm`）+ `DADAO-12`（多元素访存异常、`excp_cause_info` 字段）原文，确定 `ldm/stm` 越界时的：① `excp_cause_info` 语义（基址 / 触发元素地址 / 其它）；② 预检顺序（整段预检 vs 逐元素部分生效）。
2. 以 **spec + IDL 为语义 golden**，wuming RTL 为参考实现；判定 **gem5 还是 RTL 需改**，给出 trace diff + spec 引用证据。
3. 修 gem5（`inst.cc`/`exec/b1` 的 `ldm/stm` 异常投影与写回时序），或明确 RTL 错并另立 chipyard 任务。
4. 改后 `m21-gem5-003` 的 `ldm`/`stm` 对拍应 PASS；或**明确登记有意偏离**（需用户确认），不静默改。

## 接口规范

- 输入：`spec/SimRISC-01`、`DADAO-12`、`idl/docs/trace-format.md`（`exc` 字段 `cfx/cause/ip/info`）、`m21-gem5-003` 的对拍证据（pos704/886）。
- 输出：语义判定结论（哪侧错）+ 修复 + 003 对拍回归证据。
- 约束：不改 `spec/`、`.tao/contracts/`、版本号；语义 golden = spec/IDL，不从实现反推。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 逐条溯源 `spec/SimRISC-01` + `DADAO-12` 原文，明确 `ldm/stm` 越界时的 `excp_cause_info` 语义与预检顺序。
2. 判定结论有证据：trace diff（gem5 vs RTL 的 `exc` 字段逐字段）+ spec 引用，不凭猜测。
3. 修复后 003 的 `ldm`（pos704）/`stm`（pos886）对拍 PASS，或明确登记有意偏离（需用户确认）。
4. **注入**：把修复回退成错误语义（如把 `info` 改回错误值 / 改回逐元素写回）⇒ 003 对拍 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**`（+ 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1（已确认，2026-12-09 用户签认：gem5 正确、wuming RTL 错）**：`ldm/stm` 越界时 ① `excp_cause_info` = **触发元素被访问的地址**（不是块基址）：`DADAO-12 §3.5`「CFXMEM = 被访问的核内地址」、`contract-tlb` TLB-33、IDL 执行器 `_read/_write` 的 `Fault("CfxMem", info=addr)` 逐元素抛出；② 预检顺序 spec **两者皆允许**：`DADAO-12 §5`「多元素内存指令例外」+ `SimRISC-01 §1` 注明确「整段预检是允许的更强行为、软件不得依赖」，IDL golden 取逐元素部分生效。判定（已签认）：**gem5 与 IDL/QEMU 一致、不改；wuming RTL 报块基址 ⇒ RTL 错**。
- **T2（已建 `m21-chipyard-026`，commit `6fb439d18`；本件不改 `components/chipyard/**`）**：`WumingCore` 的 `memRangeLegalNow` 现只查首/末 beat（`dataGetLegal(beatOf(base)) && dataGetLegal(beatOf(end))`）且 `enterMemFault(memAddrNow)` 报块基址 ⇒ 改 ① 预检**逐元素**（每个元素的 `dataGetLegal`，覆盖 `guard_lo` 这类内部空洞）；② 失败时 `info` = **第一个失败元素的地址**（`memAddrNow + k << memWidth`），`stm` 同规则；③ 中途 `enterHmonMem(ip, memBeat)` 的 beat 地址同改元素地址。验收：本件 `compare_ldm_stm.py` 的 RTL 侧由 `KNOWN-DIFF` 转 `RTL aligned`（`ldm`/`stm` 两例变 PASS）。此规格已由 `m21-chipyard-026` 承接，待 005 验收后派。
- **T3（已确认，2026-12-09 用户签认）**：T2（`m21-chipyard-026`）落地前，003 的 `ldm`/`stm` 两例按「gem5/IDL/QEMU 对、RTL 错」登记 KNOWN-DIFF（证据脚本按指纹 fail-closed 判定），**不**把 gem5 改成 RTL 的基址语义，也不静默豁免 003 的其它失败行。

## 完成区

**测试结果**：运行期证据目录内 `run.sh --inject all` **rc=0（48 checks）**。基线两例：`ldm.o_rrri_rd` 故障 pc=`0xffffff00445c`、`stm.o_rrri_rd` pc=`0xffffff0045e0`（向量 `TEST_FAULT_M` 的 EA=`…3fff8` 例：`ldm.o` 点 27 / `stm.o` 点 36，2×8 B，第 2 个元素落 `…40000`）；`gem5 == IDL(golden) == QEMU` 的 `pc/insn/id/mn/dst/val/exc` 全等（info=`0xffffff040000` = 触发元素地址；`ldm` 的 `dst=['rd5']` = 元素 0 部分写回），RTL 两例 KNOWN-DIFF（info=`0xffffff03fff8` 块基址；`ldm` 无部分写回）。**self-check 12 项**：`trace-wr` 全量解析（`ldm` 1701/1701、`stm` 1800/1800）、给故障 pc 合成 `bank=rd idx= 5` / `idx=15` 写回 ⇒ 比较器 **FAIL 且命中 `dst=['rd5']`/`['rd15']`**、未改副本仍绿、合成「修好的 RTL」日志（info=元素地址 + golden 写回）⇒ **`PASS RTL aligned with golden`**（T2 验收口径可达）。注入「gem5 CFXMEM info ← 块基址」⇒ 两例 **FAIL 定位 `exc.info`**（`0x…3fff8` vs `0x…40000`）；`cp`+md5 还原（`6ba6c84d…`）⇒ 重建 ⇒ 回绿。
**修改文件**：仅本任务书（`components/gem5/patches/**` 0 改动：gem5 已符合 spec+IDL golden；错在 wuming RTL，按 T2 另立任务）
**验收结果**：语义判定见 T1（三条独立依据：spec 原文、IDL 可执行 golden、QEMU 第二实现）；四侧同一 ELF 实跑，故障记录逐字段比对（`compare_ldm_stm.py`，期望值由 `.S` 字面量 + gem5 `--dump-geometry` 现场派生，不写死地址）；RTL 侧 `exc.cfx`/`exc.info` 与写回 `dst`/`val` 均纳入比较，偏离只接受「info=基址 + 无部分写回」指纹（`trace-wr` 全量解析），其它差异 FAIL；T2 修好后「KNOWN-DIFF → RTL aligned」对 `ldm` 可达（写回按值比）。三方一致非同源自比（IDL=Python、QEMU/gem5=独立 C++）。
**新发现/坑**：① 003 的 pos704/886 是当时批次的记录序号、不可对号；本件以向量里唯一「部分生效」CFXMEM 例复现，pc/字段可复算（gem5 seq 2160/2342 仅随 producer 覆盖变化）。② Chisel `printf` 对 UInt 右对齐补空格（`idx= 5`）⇒ RTL 日志正则一律 `\s*`，否则单 digit 写回被静默丢弃（第 1 轮 F1 根因）。③ RTL 预检只查首/末 beat ⇒ 内部空洞（`guard_lo`）漏检、落到中途 `enterHmonMem(ip, memBeat)` 又报 beat 地址，follow-up 须一并改逐元素。④ 注入必须同时覆盖 load/store 两个返回点：首版只改 load 时 `stm` 假绿，被 `inject: stm … located` 断言抓到后改齐。⑤ RTL 仿真器的 WumingCore printf 走 **stderr**（stdout 只有 harness 行），解析须取 `.sim.err`。
**遗留问题**：① T2 的 chipyard follow-up 任务待 architect 建册；② T3 偏离待用户签认；③ 未逐形态跑 `ldm` 的 ra/rf/窄宽度越界（同一元素级 `FsTLB`/IDL 路径保证，未单出证据）；④ `stm` 的部分生效是内存副作用，trace 格式不含内存观测（`trace-format §2`），只按 IDL 语义声明。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 首版注入只改 load 返回点，`stm` 注入后仍 PASS（假绿） | ✅已修 | 注入改成在 `initiateElement` 里加 `rewriteMultiMemFault` lambda，load/store 两个返回点都过它 | `run.sh --inject all` 两例均 `FAIL located at exc.info` |
| 比较器取第一条 `TEST_FAULT_M`（每册 3 条 CFXMEM），选错对象 | ✅已修 | 按「基址在 SRAM 内且存在 k>0 的越界元素」现场选唯一「部分生效」例 | 两例均定位 `k=1`、EA=`0xffffff03fff8` |
| 期望 info 写死地址会随镜像/几何漂移 | ✅已修 | 期望值由 `.S` 字面量 + `--dump-geometry` 的 `sram_base/sram_size` 现场派生，并要求 golden 里恰有一条该 info 的 CFXMEM 记录 | 两例 `expected info=0xffffff040000` 由脚本打印 |
| RTL trace 从 stdout 读，0 条记录 | ✅已修 | WumingCore printf 在 stderr：解析 `<case>.sim.err`，并断言 `trace-retire` 数 >0 | RTL 记录数 2667/2723，`trace-retire` 命中故障 pc |
| KNOWN-DIFF 判定过宽（只要 info=基址就豁免） | ✅已修 | 仅当 `info==base` 且（`ldm`）该 pc 无 `trace-wr` 才记 KNOWN-DIFF；insn/cause/cause_ip 不符先判 FAIL | 注入期 gem5 info=基址仍 FAIL（它是 gem5 侧，不走 RTL 分支） |
| 基线混用共享 gem5.opt、注入用私有构建 | ✅已修 | 所有 phase 统一用私有树 `build/DADAO/gem5.opt`，注入/还原在同一构建谱系上 | `run.sh` 内 `GBIN=$PRIV/...`，注入二进制 md5 `fc2cfb48…`≠基线 |
| 注入「空注入」风险（anchor 未命中仍算通过） | ✅已修 | 注入脚本要求 3 个 anchor 各恰 1 次，失败即 rc≠0；另比对注入前后源 md5 + 二进制 md5 | 源 md5 `6ba6c84d…→bb18e8a1…`、二进制 `→fc2cfb48…` |
| `check_rc` 打印 `expected=rc=rc=0` 重复前缀 | ✅已修 | 传裸值而非 `rc=` 串 | 日志 `expected=0 actual=0` |
| 语义面：RTL 的 `info` 是否就是架构 `cg4 rc5` | ✅已核 | 读私有源 `enterHmon`：`excpInfo := info` 与 `excp`/`trace-retire` printf 同源；`enterHmonMem` 注释自称「cause_info is the accessed address」 | `WumingCore.scala` 2209/2244/3483 行 |
| 语义面：gem5 两条执行路径是否都逐元素部分生效 | ✅已核 | Minor 两阶段 `initiateElement`/`completeElement` 与 atomic 函数式 `executeB1` 均按元素递增、遇错即返回（先前元素已生效），与 IDL 循环同构 | `inst.cc`/`exec/b1.cc` 源码 + 实跑 `dst=['rd5']` |

**判决**：全部 finding 已修/已核；判定为「gem5 对、RTL 错」，`components/gem5/patches/**` 无改动，交独立复核。

#### 第 1 轮 reviewer 验收

**重跑（本人执行，仓库根；命令 + 真实输出/退出码）**
1. `bash 运行期证据目录内 run.sh --inject all` → **rc=0**，`RESULT: PASS (36 checks)`（11:26:53→11:31:38）。基线：`ldm` pc=0xffffff00445c / `stm` pc=0xffffff0045e0；IDL=QEMU=gem5 七字段全等、`info=0x0000ffffff040000`、`ldm` `dst=['rd5'] val=[0x0]`；RTL `info=0x0000ffffff03fff8` ⇒ 两例 KNOWN-DIFF；注入期两例 `FAIL gem5 == IDL … exc.info='0x0000ffffff03fff8' vs '0x0000ffffff040000'` + `located` PASS；`restore: inst.cc md5 6ba6c84d…` ⇒ 回绿。二进制 md5 `ab05869e`（基线）≠ `18a6b24a`（注入）。
2. **审查者独立注入**（不采信自检）：改私有树 `inst.cc` 的另一注入点（info ← 元素地址+宽度），源 md5 `6ba6c84d…→b43b6cbc…`、二进制 `ab05869e…→a638a593…` → `bash 运行期证据目录内 run.sh` **rc=1**，两例 `FAIL … exc.info='0x0000ffffff040008' vs '0x0000ffffff040000'` → `cp` 还原 md5 复归 `6ba6c84d…` → 重建 → **rc=0**（`RESULT: PASS (18 checks)`）。
3. 主工作树执行同一脚本 → **rc=2**：`run.sh: refusing to run in the main worktree`。
4. 门控：`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-index-blobs`/`check-private-dirs`/`check-writer-guards` 均 **rc=0**；`check-temp-dirs` **rc=2**，首轮 2 项 violation（`m23-spec-001-reviewer`、`check-install-tools`）、复跑仅剩 `m23-spec-001-reviewer`（该任务状态已验证），mtime 均早于本轮审查、非本任务。
5. `git status --porcelain -uall` 仅本任务书（+24/−9）；`components/**`、`spec/`、`.tao/contracts/` 0 改动；复跑后源 md5 复归 `6ba6c84d…`、无注入残留。

**溯源（本人读原文，非采信转述）**：`DADAO-12 §3.5`「`CFXMEM` = 被访问的核内地址」、`DADAO-12 §5` 多元素例外 +「整段预检是允许的更强行为、软件不得依赖」、`SimRISC-01 §1` 部分生效注、`contract-tlb` TLB-33、`idl/tools/idl_exec.py` 的 `_ldm/_stm` 逐元素 `Fault("CfxMem", info=addr)` 且先写后进下一元素 ⇒「info=触发元素地址、部分生效允许」成立。RTL 私有源 `memGetLegalNow` 只查首/末 beat、`enterMemFault(memAddrNow)` 报块基址、中途 `enterHmonMem(ip, memBeat)` 报 beat 地址 ⇒ 任务书 T2 四点（逐元素预检 / info=首失败元素地址 / `guard_lo` 内部空洞 / 中途 beat 地址）已写全。

**缺陷（阻断）F1：证据脚本「无部分写回」指纹对 `rd5` 不可达 FAIL**
- 根因：`compare_ldm_stm.py` 的 `WRITE_RE` 写 `idx=(\d+)`，而 RTL printf 是 `p" idx=${idx}"`（6 bit、单 digit 前补空格）。现场统计：基线 RTL 日志 `ldm.o_rrri_rd.sim.err`（运行期证据目录内）1701 条 `trace-wr` 中 **915 条**（`bank=rd` 418 条）不被解析。
- 复现（只在审查者临时副本追加行，未动仓库）：给故障 pc 追加 `bank=rd idx= 5` 合成部分写回 ⇒ 仍 `KNOWN-DIFF … no partial register write` / `RESULT: PASS`；同位置改 `idx=15` ⇒ `FAIL RTL deviation is the documented one … dst=['rd15']`。
- 影响① 完成区「偏离只接受 info=基址 + 无部分写回指纹，其它差异 FAIL」不成立：RTL 真写 `rd5` 也会被收成 KNOWN-DIFF（本例事实是 0 条写回——我按原始行 `grep -n "trace-wr pc=0xffffff00445c"` = 0 独立核实，故**当前判定不受影响**）。
- 影响② T2 验收「KNOWN-DIFF → RTL aligned」对 `ldm` 不可达：RTL 修好后写 `rd5`，`rtl["dst"]=[]` ≠ `want=['rd5']` ⇒ 必 FAIL。
- 修订：`WRITE_RE` 改 `idx=\s*(\d+)`（并核 `bank=` 空格），重跑 `run.sh --inject all` 仍 rc=0/36，并补一条「合成 `idx= 5` 写回 ⇒ 比较器 FAIL」的可达性证据；T2 验收口径随之可达。

**非阻断 findings**：F2 脚本 docstring 与 KNOWN-DIFF 文案写 `DADAO-12 §4` 多元素例外，实为 `§5`（任务书 T1 已写 `§5`）⇒ 改这两处字符串；F3 RTL 侧 `exc.cfx` 与写回 `val` 未纳入比较（当前该 pc 无写回，影响小）。

**待用户签认 / follow-up（非本件缺陷）**：T1 语义判定、T3 有意偏离登记（任务书已写清）；T2 chipyard follow-up 待 architect 建册；`check-tasks`「① 漏收尾 1」= 本任务完成区已填、状态待验收（`/complete` 前正常，报告型）；`check-temp-dirs` 红属其它会话。

**判决：Needs Revision** —— 仅 F1（证据脚本断言不可达 FAIL + T2 验收口径不可达）；语义判定「gem5 对、RTL 错」、gem5 0 改动、门控与「注入→FAIL→还原→回绿」链在本人重跑下全部复现。

#### 第 2 轮 reviewer 验收

**重跑（本人执行，仓库根；真实输出/退出码）**
1. `bash 运行期证据目录内 run.sh --inject all` → **rc=0**，`RESULT: PASS (48 checks)`（12:09:57→12:14:29）；`grep -c '^PASS'` = 74、`grep -c '^FAIL'` = 4（全部是注入期两例的 `exc.info` 断言：`'0x0000ffffff03fff8' vs '0x0000ffffff040000'` ×2 + `gem5 exc.info == first faulting element address` ×2，属预期）；`inject: … FAIL located at exc.info` 两例 PASS；`restore: inst.cc md5 back to baseline` = `6ba6c84d7b8a6fd949605e2bc9d7f440` ⇒ 还原回绿（基线/还原各 2 例 `RESULT: PASS (5 checks, 0 failed, 1 known-diff)`）；`inject: binary rebuilt` md5 `a29c6d50` ≠ 基线。48 = 基线 18 + self-check 12 + 注入 11 + 还原 7。
2. **self-check 12 项真实执行**（`grep -c '^PASS  selfcheck'` = 12）：每例 `trace-wr` 全解析、`fault pc/insn located`、合成 `idx= 5` ⇒ FAIL 命中 `dst=['rd5']`、`idx=15` ⇒ `dst=['rd15']`、未改副本回绿、合成「修好的 RTL」⇒ `PASS RTL aligned with golden`；phase 目录 `run-selfcheck/` 与 `run/`、`run-inj/`、`run-restore/` 分离。
3. **审查者独立复验（自己跑，不采信自检）**：直接调 `compare_ldm_stm.py` —— 现场统计 `trace-wr` **ldm 1701/1701、stm 1800/1800** 全解析；追加 `bank=rd idx= 5` ⇒ `FAIL RTL deviation is the documented one … dst=['rd5'] val=['0x1122334455667788']`（rc=1）、`idx=15` ⇒ `dst=['rd15']`（rc=1）、未改副本 ⇒ `KNOWN-DIFF / RESULT: PASS`（rc=0）；自建「修好的 RTL」日志（info 换成 `0x0000ffffff040000` + golden 写回）⇒ `PASS RTL aligned with golden … dst=['rd5'] val=['0x0000000000000000']`、`RESULT: PASS (6 checks, 0 failed, 0 known-diff)`（rc=0）⇒ **T2 验收口径可达**。
4. **F2/F3**：脚本内 `§4` 0 命中、两处均 `§5`（KNOWN-DIFF 输出也印 `§5 多元素例外`）；`core_ok` 增 `exc.cfx` 比对、`RTL aligned` 分支增 `val` 比对、`bad()` 打印 `val`；基线两例仍 PASS/KNOWN-DIFF。
5. **约束核验**：`git status --porcelain -uall` 仅本任务书（`git ls-files .work` = 0，证据脚本不入库）；`components/**`、`spec/`、`.tao/contracts/`、`idl/`、`tests/` **0 改动**；`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-index-blobs` 均 **rc=0**；私有树源 md5 复归 `6ba6c84d…`、注入 marker 0 命中；完成区与两轮自审未由本审查改动。

**非阻断 findings（文档级，交 architect 收尾改）**：F4 第 2 轮自审表引「日志 8 条 self-check，见 `run-round2.log` 41–48 行」——8 条属返工中间日志（44 checks），权威 `run-round2b.log` 与本次重跑均为 **12 条 / 48 checks**（完成区与 README 口径正确），建议把该行引用改成权威日志。

**待用户签认 / follow-up（非本件缺陷，沿第 1 轮）**：T1 语义判定、T3 有意偏离登记待用户签认；T2 chipyard follow-up 待 architect 建册；`check-tasks`「① 漏收尾 1」= 本任务完成区已填、状态待验收（`/complete` 前正常）。

**判决：Accepted（维持）** —— F1/F2/F3 全部闭环：`WRITE_RE` 改 `bank=\s*(\w+) idx=\s*(\d+)` 且 1701/1701、1800/1800 全解析、合成 `rd5`/`rd15` 写回均 FAIL 定位、`RTL aligned` 可达（我独立复现）；`§4→§5` 已改；`exc.cfx`+`val` 已纳入比较；`run.sh --inject all` rc=0 / 48 checks、注入 FAIL 定位 `exc.info`、`cp`+md5 还原回绿、self-check 12 项真实执行；四门控 rc=0、`components/**` 0 改动。语义判定不变：gem5 对、wuming RTL 错、gem5 侧 0 改动。

#### 第 2 轮 engineer 自审（F1–F3 返工）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| **F1（阻断）** `WRITE_RE` 用 `idx=(\d+)`，Chisel 实印 `idx= 5` ⇒ 单 digit 写回被丢（审查者实测 ldm 915/1701 条、`bank=rd` 418 条不解析），「无部分写回」指纹对 `rd5` 不可达 FAIL，T2「KNOWN-DIFF→RTL aligned」对 `ldm` 亦不可达 | ✅已修 | `WRITE_RE` 改 `bank=\s*(\w+) idx=\s*(\d+)`；`run.sh` 增 self-check phase：每例现场统计 `trace-wr` total==parsed、对故障 pc 合成 `bank=rd idx= 5` / `idx=15` 写回后比较器必须 FAIL 且命中 `dst=['rd5']`/`['rd15']`、未改副本回绿 | `trace-wr total=1701 parsed=1701`（`ldm`）、`1800/1800`（`stm`）；合成 `idx= 5` → `FAIL RTL deviation is the documented one … dst=['rd5'] val=['0x1122334455667788']`（修前同输入仍 KNOWN-DIFF/PASS）；`idx=15` → `dst=['rd15']`；control rc=0；`run.sh --inject all` **rc=0（48 checks）** |
| T2 验收口径「KNOWN-DIFF→RTL aligned」本身未证明可达（F1 的连带影响） | ✅已修 | self-check 增「合成修好的 RTL 日志」（`info` 替换为 golden 元素地址 + 追加 golden 写回集合）⇒ 比较器必须 `PASS RTL aligned with golden` | 两例 `PASS  RTL aligned with golden … dst=['rd5'] val=['0x0000000000000000']`、`RESULT: PASS (… 0 known-diff)` |
| **F2（文档）** docstring 与 KNOWN-DIFF 文案写 `DADAO-12 §4`，实为 `§5` | ✅已修 | `compare_ldm_stm.py` 两处字符串改 `§5` | 脚本内 `§4` 0 命中（仅注释引用旧正则）；基线文案打印 `§5 多元素例外` |
| **F3（可选）** RTL 侧 `exc.cfx` 与写回 `val` 未纳入比较 | ✅已修 | `core_ok` 增 `cfx` 比对（与 golden 的 cfx 相等）；`RTL aligned` 分支同时比 `dst`+`val`；`bad(...)` 打印 `val` | 基线两例仍 PASS/KNOWN-DIFF（`cfx= 3` 解析）；合成写回行的 `val=0x1122…` 出现在 FAIL 行 |
| 可达性证据不能只靠人工追加（评审要可复跑） | ✅已修 | self-check 写进 `run.sh`（phase 目录 `run-selfcheck/`，与 `run/`、`run-inj/`、`run-restore/` 分离），每次跑都执行 | 权威 `run-round2b.log`：**12 条 self-check 全 PASS / 48 checks**（与完成区/README 口径一致） |
| 旧权威日志（36 checks）含 F1 缺陷版本 | ✅已修 | 证据目录 `README.md` 重写索引：`run-round2.log` 为权威，`run-final.log` 标注「返工前现场」 | 旧日志保留不删（保留现场），索引注明版本差异 |

**判决**：F1/F2/F3 全部处置并实测；语义判定不变（gem5 对、RTL 错），`components/gem5/**` 与 `components/chipyard/**` 仍 0 改动；交独立复核。
