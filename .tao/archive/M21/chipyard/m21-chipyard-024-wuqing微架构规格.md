# m21-chipyard-024: wuqing 微架构规格（顺序流水线，参考 Rocket，只规格不实现）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`ADR-0069`（wuqing 微架构，Accepted 2026-12-10）；`docs/core-implementation-tiers.md §2`（wuqing 定义）
**可并行分片**：否（单一规格文档，单写者）
**预估**：4–6 h（无同类、粗估；纯设计文档，不涉及 RTL 编码）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：**不随本批派单**——wuqing 线规格先行，等 gem5 Minor 线（`m21-gem5-001..004`）推进、用户裁定 wuqing 线启动后再派。
**执行环境**：本地（只读设计）

## 背景

- `docs/core-implementation-tiers.md §2`：`dadao-wuqing` = 顺序流水线 / 单发射（IF-ID-EX-MEM-WB），尚无 RTL；后续可扩为顺序多发射（宽度参数化，不新建 generator）。
- 用户裁定（2026-12-08）：wuqing **参考 Rocket 流水线**（只结构参考，不复制代码）；首期只面向 Tiny，无 cache/MMU；频率保 50 MHz、冲 100 MHz。
- 用户拍板（2026-12-08）：**Minor 与 wuqing = 共享规格 + 各自实现 + 比值对时序**（`ADR-0068` D7 / `ADR-0069` D1）⇒ **本规格必须与 Minor 参数同源**（阶段/宽度/旁路/scoreboard/分支惩罚/SRAM 延迟/多周期单元延迟），作为 gem5 Minor 配置与 wuqing RTL 的共同约束。

## 范围（只出规格，不写 RTL）

1. 写出 **F1/F2/IBuf/ID/EX/MEM/WB 五级划分**（参考 Rocket 的 fetch1/fetch2/decode/execute/memory/writeback，逐级列职责、入/出寄存器、控制信号）；初版**关分支预测器**、**单发射宽度 1**（参数化，可扩多发射，`ADR-0069` D2）。
2. 列出 **DADAO 差异**（相对 Rocket 的结构差异，逐条写明语义来源）：
   - 四组寄存器：`rd`/`rb`/`rf` 为 **2R1W**、`ra` 为 **1R1W**（环形 + 隐藏 base，`ADR-0012` D7 第 5 条）；
   - `rrrr` 双目的（128 位双写）与 `ldm`/`stm` 多元素多写回的**写回队列**（一次退休多目的）；
   - **IP = 当前指令**（`rb0` 恒等于当前 IP，控制转移写 `rb0`/PC + npc，`advancePC` 语义）；
   - **大端**取指/访存；**16 位立即数**分片（`immu18`/`imms18`/`immu6` 等）；
   - **RAS 是架构状态**（`ra` 组 + `call`/`ret` 的硬件栈与 MemRAS，`spec/SimRISC-00 §2.4`）；
   - **Tiny 无 cache/MMU**（SRAM 主存，`contracts/machine.yaml`）；
   - **多周期单元 scoreboard**（除法/FP 除开方/乘等长延迟单元的发射-完成握手，参考 wuming 的 `WumingMul`/`WumingDiv`/`fpSlow` 形态）；
   - **首期含 FPU**（`rf` 组 + FP 运算单元，wuming 已实现，`ADR-0069` D5）；
   - **`cfx2rd`/`cfx2rc` 首期按 `ADR-0053` 组合读 + 由 wuqing 写回**（M22 request/done 握手后置，`ADR-0069` D3）。
3. 写清**与 Rocket 的对应关系**（哪一级对哪一级、哪些 Rocket 部件被替换/删除、哪些 DADAO 特有——只结构参考，不复制代码）。
4. 写清**频率预算**：50/100 MHz 下的关键路径与切段点（参照 M19 的 100 MHz 时序族收敛结论：`qHead→memData` 主族、译码/写回/入口切段）。

## 接口规范

- 输入：`docs/core-implementation-tiers.md §2`、Rocket 流水线结构（`.cache/refs/**` 只读参考，不复制）、`docs/core-wuming-cycle-model.md`（多周期单元与 SRAM 延迟口径）、`ADR-0053`（Gewu 边界）、`ADR-0069`。
- 输出：**`docs/core-wuqing-microarch.md`**（与 `docs/core-wuming-cycle-model.md` 同层），含阶段划分、DADAO 差异、Rocket 对应、频率预算、与 Minor 参数同源表。
- 约束：只结构参考 Rocket，不复制代码；不改 `spec/`、`contracts/`、版本号；本件**只出规格，不写 RTL/generator**。

## 验收标准

1. 规格文档落 `docs/core-wuqing-microarch.md`，含 F1/F2/IBuf/ID/EX/MEM/WB 逐级职责 + 入出寄存器 + 控制信号。
2. DADAO 差异清单逐条溯源到 `spec/SimRISC-*` 或 `contracts/*`（不凭经验写）。
3. **与 Minor 参数同源表**：阶段数/发射宽度/旁路/scoreboard/分支惩罚/SRAM 延迟/多周期单元延迟逐项列出，并指明 Minor 配置（gem5 参数）与 wuqing RTL 参数**一一对应**（`ADR-0068` D7 的落地）。
4. 频率预算：50/100 MHz 目标 + 关键路径切段点（引用 M19 时序结论，不重测）。
5. **注入 → FAIL → 还原 → 回绿（文档级）**：故意把同源表某一行改得与 Minor 参数不一致（如 SRAM 延迟 4→5 或发射宽度 1→2）⇒ 同源校验 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只写规格文档（`docs/core-wuqing-microarch.md` + 本任务书）；不写 RTL/generator 代码；不改 `spec/`、`contracts/`、`Makefile`；Rocket 参考只读（`.cache/refs/**` 不写回、不复制代码）。

## 已确认（2026-12-10，`ADR-0069` D2–D5）

- 五级 F1/F2/IBuf/ID/EX/MEM/WB；初版**关分支预测器**、**单发射宽度 1**（参数化，可扩多发射）——D2。
- Gewu 边界：`cfx2rd`/`cfx2rc` 首期**按 `ADR-0053` 组合读 + 由 wuqing 写回**；M22 request/done 握手后置——D3。
- 频率：保 50 MHz、冲 100 MHz；100 MHz 切段沿用 M19 结论（`qHead→memData` 主族、译码/写回/入口切段）——D4。
- 首期只 Tiny（无 cache/MMU）、**含 FPU**（`rf` 组 + FP 运算单元，wuming 已实现）——D5。
- （多周期单元 scoreboard 复用 wuming `WumingMul`/`WumingDiv`/`fpSlow` 形态 vs 流水线重写，属规格内设计决策，非用户裁定。）

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 4 项 + 门控 86 项全 PASS（rc=0）；`--inject` 段 14 项全 PASS（rc=0）——S8 注入 4→5、S2 注入 1→2 均 rc=1 且 FAIL 行精确落在被注入行（`expected='4' actual='5'` / `expected='1' actual='2'`），`cp`+md5 还原后 md5 与备份逐字节相等、复跑回绿（rc=0）。主工作树 rc=2、非 git 目录 rc=2。
**修改文件**：`docs/core-wuqing-microarch.md`（新增）、`docs/README.md`（核实现文档索引补一行，reviewer F-c，**文档索引必要越界**）、本任务书；运行期证据目录内的 `run.sh`/`check.py`（不入库）。未改 `spec/`、`contracts/`、`.tao/contracts/`、`Makefile`。未提交 git。
**验收结果**：
1. 五级划分：§2.1–2.7 逐级列出职责 / 入口寄存器 / 出口寄存器 / 控制信号 + DADAO 要点，门控 `doc/stage-subsections` 按顺序取到 `F1,F2,IBuf,ID,EX,MEM,WB`。
2. 差异清单：§3 的 W1–W13 逐条带语义来源，门控逐条判「有来源」+ 来源文件存在（`spec/SimRISC-00/01/03/04/06/07/11/12`、`spec/DADAO-21`、`contracts/machine.yaml`、`docs/core-wuming-cycle-model.md`、`ADR-0012/0053/0054/0069`）+ 13 个必覆盖关键字。
3. 同源表：§7 的 S1–S18 逐行给「共享值 / Minor 参数 / wuqing 参数 / 校验源」；15 行门控（值 + RTL 参数名 + Minor 参数名三向），3 行设计口径显式 SKIP 并打印原因。
4. 频率预算：§6 引 `m21-chipyard-023` 合并实测（100 MHz −1.569 / 50 MHz +3.165 / LUT 68551 / FF 37858 / BRAM36 64 / DSP 38）与 `qHead→memData` 11.233 ns 主族，逐级给切段点；未重测。
5. 注入/还原：见「测试结果」，两种注入均按任务书给的口径（SRAM 4→5、宽度 1→2）。
门控：`make check-knowledge-refs` rc=0（0 具体 `.work/**` 引用、0 悬空）。
**新发现/坑**：① `ADR-0012` **无 D7.5 子号**——环形缓冲+隐藏基准是 D7 第 5 条（正文逐条编号），任务书与 `ADR-0069` D1 的「D7.5」是简写；本册按「D7 第 5 条」引用，建议后续把简写统一。② **S2 发射宽度未对齐**：gem5 `BaseMinorCPU` 上游默认 decode/execute 宽 2、issue/commit 2，`DadaoMinorCPU` 未覆盖 ⇒ Minor 实际 2，与 `ADR-0069` D2「单发射宽度 1」冲突，已登记 §7.2 并转为未决项。③ `contracts/wuming-cycles.yaml` 的 `memory_system` 块是唯一机器可读访存参数源，`se.py` 从它读、无手抄常量 ⇒ S8–S11 两侧由同一份数据驱动，可机械判。④ `fetch1LineWidth` 是取指行宽（64 B），不是取指缓冲深度；S11 只能作结构对应（8 beat = 8×8 B），不门控等价。⑤ 门控脚本首版两处缺陷（正则交替未分组、把 `spec/SimRISC-00` 当整文件名）在默认段当场红出来才修，说明「文档级门控」也必须先跑一遍再交付。
**遗留问题**：① **S2 对齐**（改 `components/gem5/patches/**` 把宽度/issue/commit 设 1 并补同源断言）——不在本件范围，已立 `m21-gem5-015`；② `docs/README.md` 的核实现文档索引已由 architect 收尾补一行（reviewer F-c，文档索引必要越界）；③ S5–S7（旁路/分支惩罚）Minor 侧无独立参数，只作设计口径、未门控；④ wuqing 逐指令拍数待 RTL 标定（§9 第 3 项）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| §5.1 把「读口预算」挂到同源项 S5–S7（S5–S7 实为惩罚/前推） | ✅已修 | 改为「端口见 W1、前推见 S6/S7」 | 默认段 86 项全 PASS（S5–S7 仅 SKIP 说明） |
| W4 引用了不存在的「W17」 | ✅已修 | 改指 W1 的 1W/bank + §5.2 | 门控 `diff/sources-exist` 与行解析全 PASS |
| §5.2 写「`sc` 目的 2 个」，实际 `sc` 只写 `rdHB` 状态 | ✅已修 | 改 1 个并注 `rdHB=rd0` ⇒ ILLI（`SimRISC-12 §1`） | 与 spec 原文逐字对照；门控无回归 |
| 第三源读拍位置自相矛盾（§2.4「EX 侧第二拍」vs §5.1 `ex_stall`） | ✅已修 | 统一为「ID 第二拍读」，§2.5/§6.2 同步改 | 全文 grep「第三源」只剩一处口径 |
| §4.2「EX/MEM 旁路选择位」与 §5.1「不做 MEM→EX 前推」矛盾 | ✅已修 | 改为「EX 输入选择位，只用 WB→ID 一档」 | 与 S7 行「EX/MEM→EX 前推 off」一致 |
| §5.5 用删除线 +「否定」表达否定式，易读错 | ✅已修 | 改直述「Gewu 不驱 PC/flush」 | — |
| 门控脚本 `adr/d2-stage-names` 正则未分组（交替只匹配末项），首次跑红 | ✅已修 | 加 `(?:…)` 分组 | 修前 `actual=[]`、修后 `actual=[F1..WB]`（7 项） |
| 门控脚本 `diff/sources-exist` 把 `spec/SimRISC-00` 当整文件名，首次跑红 | ✅已修 | 无扩展名 token 按 glob 前缀解析 | 修前 9 项 missing、修后 0 |
| §7.1 写「脚本对 Minor 侧打印 SKIP」，脚本实际用 `minor/C-table-zero` 断言 | ✅已修 | 改准为「Minor 表值 0 由分层册单独断言」 | 门控该项 PASS |
| `docs/README.md` 索引未加本册（越界） | ❌不修（登记遗留） | 任务书限定文件集 = 规格 + 任务书 | 遗留问题 ② |
| S2 发射宽度 Minor 侧实际 2（上游默认） | ⏸延后（不在本件范围） | 登记 §7.2 + 遗留问题 ① | 门控 S2 只比「共享值 vs ADR」，未假装两侧已同值 |

判决：无未修 finding（越界/范围外两项已登记），状态转「待验收」。

#### 第 1 轮 reviewer 验收

**重跑（我本人执行，命令在任务 worktree 仓库根、相对路径）**
- 运行期证据目录内 `run.sh`：默认段 `RESULT: PASS (4 checks, 0 failed)`，其中门控 `RESULT: PASS (86 checks, 0 failed)`，`EXIT=0`；`--inject` 段 `RESULT: PASS (14 checks, 0 failed)`，`EXIT=0`（两段日志分别落 `run/` 与 `inj/`，目录不复用）。
- 注入 FAIL 行我复核原文：`gate-sram.log` = `[FAIL] same-source/S8 … expected='4' actual='5'`、`gate-width.log` = `[FAIL] same-source/S2 … expected='1' actual='2'`，两份还原日志均 `PASS (86 checks, 0 failed)`；注入前后规格稿 md5 均 `16fa2546fb8700aa17531e3f0ebad6a7`（逐字节相等）。
- **独立注入（非 engineer 自检）**：`cp` 备份 → 把 S13 共享值 9→10 → 直接跑 `check.py` ⇒ `CHECK_EXIT=1`、`[FAIL] same-source/S13 … expected='9' actual='10'`、`RESULT: FAIL (86 checks, 1 failed)`；`cp` 还原后 md5 复等 `16fa2546…`、复跑 `CHECK_EXIT=0`、`RESULT: PASS (86 checks, 0 failed)`。
- 主工作树执行 `run.sh` ⇒ `refusing to run in the main worktree`，`EXIT=2`；非 git 目录执行 ⇒ `EXIT=2`（仓库根判据实测有效）。
- `make check-knowledge-refs` ⇒ `结果: PASS (0 具体 .work/** 引用; 0 悬空…)` `rc=0`；`make check-dirs` ⇒ `check-dirs: PASS` `rc=0`（本记录写入后已复跑，同为 rc=0）。

**约束核验**
- 变更集仅 2 项：`git status --porcelain -uall` = `M .tao/tasks/chipyard/m21-chipyard-024-…md` + `?? docs/core-wuqing-microarch.md`，与完成区「修改文件」逐项对账一致；`git status --porcelain -- spec contracts .tao/contracts Makefile components` 为空。未提交。
- 规格稿无 `.work/`、`/home/`、`/tmp/`、`/mnt/` 路径（门控 `doc/no-runtime-path`、`doc/no-host-path` 均 PASS + 我 grep 复核）；完成区 15 行 ≤30、自审 19 行 ≤40。
- 内容抽查：五级 7 个级寄存器点逐级有职责/入出寄存器/控制信号（门控取到 `F1,F2,IBuf,ID,EX,MEM,WB`）；W1–W13 逐条有来源且来源文件存在，我另抽 W1/W3/W4/W5/W6/W7/W9/W12/W13 与 `SimRISC-00/01/03/04/06/11/12`、`machine.yaml`、`m19-chipyard-013`（标题即「rd/rf/rb 2R1W、ra 1R1W」）、`m16-gem5-018`（rb0=当前 IP 的坑）原文对上；§6 的 100 MHz −1.569 / TNS −1277.536、50 MHz +3.165 / TNS 0、LUT 68551 / FF 37858 / BRAM36 64 / DSP 38、`qHead→memData` 11.233 ns（2.752/8.481、27 级、CARRY4=3）与 `m21-chipyard-023` 完成区逐字一致，未重测。
- Rocket 对应只结构参考、无代码复制：我到 `.cache/submodules/generators__rocket-chip.git` 实核 `IBuf.scala:31 require(decodeWidth == 1)`、`RocketCore.scala ex_reg_rs_bypass/bypass_sources/id_ex_hazard/take_pc`、`Frontend.scala s1_pc/s2_pc`、`AMOALU.scala`、`CSR.scala` 均真实存在。
- S5–S7 SKIP 打印原因（设计口径、Minor 无独立参数），非静默跳过。

**判决：Accepted**（文档级 finding 6 条，见下，按 2026-10-22 口径不阻断，交 architect 收尾处置）
1. **S2 发射宽度 Minor 实为 2**：我实测 `BaseMinorCPU.py` 的 `decodeInputWidth/executeInputWidth/executeIssueLimit/executeCommitLimit` 默认全 2，`DadaoMinorCPU` 补丁只设 `predictBranches`/`executeAllowEarlyMemoryIssue`，`se.py` 无覆盖 ⇒ 与 `ADR-0069` D2「宽度 1」不一致。**可接受**：表内已标 ⏳、`校验源` 明写「门控：`ADR-0069` D2」（不假装比过 Minor 现场值），§7.2 + 新发现② + 遗留① 三处登记。**follow-up：architect 立「Minor 宽度/issue/commit=1」任务**（改 `components/gem5/patches/**` + 补同源断言）并落 `discussing.md`/台账。
2. **S1 未标未对齐**：共享值 7（级寄存器点）vs Minor 单元格「内建 5 段」，而 §7 读法称「共享值 = 两侧都必须取的值」；单元格如实写 5、§1.2 已讲清计数基准，但 §7.2 未登记 ⇒ 建议收尾补一句「S1 两侧计数基准不同，非同值项」。
3. **S13–S17 的 Minor 侧「非访存表值 N」是分层册 T1 口径**：我核 `extraExecLatency` 在仓库内仅 `cpu/simple/timing.cc` 调用，`src/cpu/minor/**` 无调用点，`ADR-0068` D5② 仍标未定 ⇒ 建议与 S2 并列在 §7.2 注明「口径承载、Minor 流水级未重标」。
4. **W12 源引用错节**：`spec/SimRISC-11 §3` 是「退出指令」，`cfx2rd`/`cfx2rc`（只连 rd 组、CFXREG）正文在 **§4 寄存器传输指令**；内容本身正确，仅节号错。
5. **`docs/README.md` 未索引本册**（工程师按文件集约束未改，已登记遗留②）⇒ architect 收尾补一行。
6. **`ADR-0012` 无 D7.5 子号**：我核 D7 为「第 1–7 条」，第 5 条即「环形缓冲 + 隐藏基准索引」⇒ 本册引「D7 第 5 条」正确，任务书/`ADR-0069` D1 的「D7.5」是简写，收尾统一即可。

采信项：`contracts/wuming-cycles.yaml`、`docs/core-wuming-cycle-model.md`、`ADR-0069`/`ADR-0068`/`ADR-0053`/`ADR-0054`/`ADR-0012` 原文；gem5 源默认值（我直接读 `.work/source/gem5/src/cpu/minor/BaseMinorCPU.py`）。未采信 engineer 完成区转述——上列数字/退出码全部来自我自己的终端。
