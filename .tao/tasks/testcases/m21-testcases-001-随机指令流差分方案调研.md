# m21-testcases-001: 随机指令流差分方案调研（只调研，不实现）

**模块**：testcases
**项目里程碑**：M21
**依赖**：无（可独立并行；是 Minor/wuqing 接入**之前**要具备「随机生成合法指令流 + 多模型逐指令比对」的前置调研）
**可并行分片**：否（单一结论 + 单一任务书；内部按 TestRIG/DII/RVFI 三方向阅读可并行）
**预估**：3–4 h（无同类实测中位数、粗估；纯只读调研，不涉及构建/跑批）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（只读调研 + 读盘上契约）

## 背景

- 用户 2026-11-19 追加：接入 Minor/wuqing **之前**先具备「随机生成合法指令流 + 多模型逐指令比对」，否则流水线核差异会被定向向量掩盖。
- **TestRIG**（RISC-V International 官方）：QuickCheck 随机指令流，经 **DII 接口**喂两个实现，比对 **RVFI 式逐指令 trace**，不一致时自动收缩出最小反例。可借两点：① RVFI 式逐指令 trace 作比对载体（定位到哪条指令、哪个字段）；② 属性测试 + 自动收缩。
- 用户 2026-12-08 裁定 3：随机指令流差分**先调研分析，再决定**规模/形态/语言。
- 合法性约束来源必须从 `contracts/opcodes.yaml` + `contracts/legality_rules.yaml` 派生，**不照抄 RISC-V 约束**（DADAO 大端、四组寄存器、16 位立即数分片、cfx/cg 模型与 RISC-V 全不同）。

## 范围（只调研，不实现）

1. 评估 **TestRIG / DII / RVFI** 的可借鉴点与本项目落地成本。
2. 合法性约束来源从 `contracts/opcodes.yaml` + `contracts/legality_rules.yaml` 派生（不照抄 RISC-V 约束）。
3. 产出「调研结论 + 推荐方案 + 后续任务拆分（含预估）」。

## 接口规范

- 输入：`contracts/opcodes.yaml` + `contracts/legality_rules.yaml` + `idl/docs/trace-format.md` + TestRIG/DII/RVFI 公开资料（须有盘上/可溯源引用，不凭记忆）。
- 输出：调研结论文档**写死落点 `.tao/knowledge/m21-random-diff-research.md`** + 推荐方案 + 后续任务拆分（含逐件预估）。
- 约束：**不写生成器/执行器代码**；语言选择（Python vs Rust）只给结论不落地。

## 验收标准

1. 结论有盘上证据（TestRIG/DII/RVFI 的具体文件/接口引用）。
2. 合法性约束清单逐条溯源到 `contracts/opcodes.yaml` + `contracts/legality_rules.yaml`（不出现 RISC-V 约束原文照抄）。
3. 推荐方案含：**规模**（步数/例数）、**形态**（QuickCheck 属性 vs 直接随机 vs 覆盖驱动）、**语言**（Python vs Rust，含 >10⁷ 步/例或需并行 fuzz 的边界条件）、**比对模型组合**（谁做 golden）。
4. 后续任务拆分含逐件预估 + 依赖 + 可并行分片。
5. **注入 → FAIL → 还原 → 回绿（文档级，禁恒真）**：给结论文档的「合法性约束清单」**故意删/错一条**（如漏掉 `dst_rd0` 或把某 SBZ 规则改错）⇒ 逐条溯源校验 FAIL（清单与 `contracts/opcodes.yaml` + `legality_rules.yaml` 的 rule_refs 对不上）；`cp`+md5 还原 ⇒ 回绿。该断言证明「清单确实派生自契约」而非抄 RISC-V/凭记忆。

## 约束

只读调研，不写生成器/执行器代码；不改 `spec/`、`.tao/contracts/`、`contracts/`、`Makefile`；结论落盘到非运行期位置；不提交 git（或按主会话授权）。

## 待裁定

- **T1**：是否先立 infra 任务定义「DII 等价接口 + 逐指令 trace 格式」（`discussing.md` 原待定项）——本调研应给出结论（是/否 + 理由），最终由用户裁定。
- **T2**：`contracts/opcodes.yaml` + `legality_rules.yaml` 的「合法性约束」在随机生成器里如何落到可执行生成规则（static/dynamic 检查、SBZ、保留槽、`dst_rd0` 等），本调研只给方案不实现。

## 完成区

**测试结果**：证据脚本（运行期证据目录内的 `run.sh`，在任务 worktree 根执行）**rc=0 / 43 项 PASS / 0 项 FAIL**：基线 doc-legality A1a–A9 全过；8 处文档注入（删行、改 fault、改 kind、改 instrs、删策略行、策略改 runtime、词表外 token、复制行）+ 1 处契约侧孤儿注入，**每处**都断言「doc md5 真的变了 → 校验器 rc=1 → FAIL 行点名该条 → `cp` 回写 md5 相等 → 回绿」；契约侧注入在独立最小树里做，未触碰真契约。实测摘要：删 `excp_ialign` 行 ⇒ A1a/A2 FAIL；`dst_rd0` fault→MALIGN ⇒ A3；`mreg_zero` 30→29 ⇒ A5；kind→dynamic ⇒ A4；删 `encode_onehot` 策略行 ⇒ A7；`dst_rd0` gen→runtime ⇒ A9；`derive` token ⇒ A8；复制行 ⇒ A1b；孤儿树 ⇒ A6。全程文档 md5 前后一致。
**修改文件**：`.tao/knowledge/m21-random-diff-research.md`（新增，结论落点）、`.tao/knowledge/.manifests.toml`（登记该文件）、本任务书（状态 + 完成区 + 自审）。
**验收结果**：
- 验收 1（盘上证据）过：文档 §2 逐条引契约/工具原文（`opcodes.yaml` 263 条、`legality_rules.yaml` 18 条、`rule_ref_exemptions.yaml` 4 条孤儿、`trace-format.md`、`four-way.md`、`inst_sweep.assemble`）；§8 列 TestRIG/RVFI-DII/RVFI/RISCOF 的 URL + 抓取日期（README blob `5d3cba6…`、QuickCheckVEngine `5e15965…`、RVFI-DII 8 B/88 B 包格式）。
- 验收 2（溯源）过：§4.1/§4.2 机器块与契约现场对账（A1a–A9，含孤儿集与豁免清单双向相等）；§4.5 列 DADAO≠RISC-V（四组 0 号寄存器、大端、6 位分片立即数、`rrrr` 双目的、`ldm/stm`、cfx、RAS）。
- 验收 3（四要素）过：规模 §6.2（三层 + 算式：RTL 2.4k cycles/s、gem5 1.5M inst/s）、形态 §6.1（属性驱动结构化随机 + 收缩；非纯随机/非覆盖驱动的理由）、语言 §6.3（Python + 换 Rust 三条量化判据）、golden §6.4（IDL = 语义 golden；RTL 是 M21 相对参考实现）。
- 验收 4（拆分）过：§7.1 共 9 件（约 40–56 h）+ 依赖图 + 并行分片；T1 结论 §7.3 = 不立「DII 等价接口」（自检薄层并进两件 producer，或 2 h 轻任务）。
- 门控：`make check-knowledge-refs` rc=0（0 具体 `.work/**` 引用、0 悬空互指）；`python3 tools/infra/check_manifests_guard.py` rc=0；`check_milestones_fresh --file .tao/knowledge/milestones-m21.md` **KNOWN-RED**（A1：本任务行仍在「待开始」表——台账归主会话写；另 R1 两条属 `m21-chipyard-025`/`m21-gem5-001` 既有在跑行，非本件）。
**新发现/坑**：
1. `legality[]` 文本**不能**机械映射规则（`lr.*` 的 `rdhb == rd0` 是 SBZ、refs=`encode_sbz`；`ft2fo` 的 `immu6 == 0` 亦 SBZ；同文本在 `ldm` 是 `mreg_zero` 反面）⇒ 生成器只能按 `rule_refs` 分派（§2.4）。
2. `swym 0` 是 4 B、架构无副作用的空操作（`spec/SimRISC-12 §2`）⇒ 镜像级「槽替换」等价取得 TestRIG 的删指令收缩，**不必**做 DII socket；`inst_sweep.assemble` 的 `.dd.t32` 可落非法/SBZ 编码。
3. 4 条 0 引用规则已由 `tools/spec/data/rule_ref_exemptions.yaml` 显式登记，可直接当「孤儿集」第二独立源做门控。
4. 新增 `.tao/knowledge/` 文档必须同步 `.tao/knowledge/.manifests.toml`（L1 `check-manifests-guard` 按目录清单双向断言，否则「多出文件」FAIL）。
**遗留问题**：
- 待用户裁定：`ra0` 是否允许作数据目的（`ld.o-ra`/`ldm.o-ra`/`rd2ra`；现契约无规则，但 `ra0` 承载 `RACNT/MRPTR`）——文档 §4.6 给三选项，本调研不发明规则。
- 待用户裁定：T1 选项 **A**（建议：不立接口任务，自检并入 `m21-gem5-003`/`m21-chipyard-025`）vs **B**（立 `m21-testcases-010`，2 h）。
- IDL 执行器与 QEMU `-d cpu` trace 的吞吐盘上无实测，已列为 `m21-testcases-002` 验收项，本调研不以估算充当证据。
- `clmul.o_rrrr_rd` 的 `dst_dual_same` 在契约 `legality_rules.yaml` 的 description 中漏列（D4 发现，reviewer finding），待另行登记 issue；本任务不改 `contracts/`。


## 审阅记录

#### 第 1 轮 engineer 自审

**审查范围**：`.tao/knowledge/m21-random-diff-research.md`（结论文档）、`check_doc_legality.py`/`run.sh`（证据脚本）、`.tao/knowledge/.manifests.toml`、本任务书。

**逻辑与边界复核**（自主逐行）：
- 清单计数全部**现场派生**（`rule_refs` 反查 `opcodes.yaml`），文档里的 18/147/30/… 不写死；`ops=263 / rules=18 / ops_with_refs=247 / orphans=4` 与契约独立对账一致。
- 规则来源只用 `rule_refs` + `legality_rules.yaml`：初版曾按 `legality[]` 文本映射规则，`lr.*`（`rdhb == rd0` 实为 SBZ）当场被证伪 ⇒ 该路径整体删除，改为与文档 §2.4 结论一致的单通道。
- 断言无恒真：A1a/A1b/A2/A3/A4/A5/A6/A7/A8/A9 各有一次注入证明可 FAIL（见完成区）。
- 证据脚本：非交互、逐项打印「检查名 + 期望/实际 + rc」、任一失败即退出非零、结尾不用 `tee` 吞码；主工作树运行 ⇒ rc=2（实测）；注入阶段各自独立 phase 目录（`inj-<name>` / `tree-<name>`），默认段现场不被覆盖。
- 文档纪律：无具体 `.work/**`、无宿主绝对路径（`check-knowledge-refs` rc=0）；`ADR-0004/0012/0015` 与 `contract-isa.md §1.6/§2.3/§2.4/§2.9` 引用均存在（该门控 0 悬空）。

**finding 与处置**：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 §6.2 RTL 腿预算写「100 例 ≈5–10 min」，与表内 200 例不符 | ✅已修 | 改为「200 例 ≈10–20 min/节点」 | `run.sh` rc=0 |
| F2 新增 knowledge 文件未登记目录清单 ⇒ L1 `check-manifests-guard` 报「多出文件」 | ✅已修 | `.tao/knowledge/.manifests.toml` 增 `m21-random-diff-research.md`（owner=testcases） | `check_manifests_guard.py` rc=0 |
| F3 校验器初版 A0a/A0b 用 `^- id:` 文本计数，对 YAML 重排版敏感（契约合法重格式会误红，且污染契约侧注入的归因） | ✅已修 | 删除 A0；溯源只走 A1a–A9；契约注入改用 `--repo-root` 最小树 | `tree/orphan` 只红 A1a/A2/A6/A7，A6 被点名 |
| F4 注入原设计在副本上做，不满足「`cp`+md5 还原」 | ✅已修 | 改为真文档注入 + `trap` 兜底还原 + 每次 md5 对账 | 9 个 phase 各 5 条 PASS，收尾 md5 与原始一致 |
| F5 A4/A8/A1b 起初无注入路径（不可达 FAIL） | ✅已修 | 增 `wrong-kind` / `bad-token` / `dup-row` 三处注入 | 分别红 A4 / A8 / A1b 并点名 |
| F6 「空注入」风险（改不到字节也判 FAIL） | ✅已修 | 注入后断言 doc md5 ≠ 原始 md5，相等即 FAIL | `inject/*/doc md5 changed` 全 PASS（9/9） |

**判决**：finding 全部已修，无未修项；证据脚本 rc=0（43 PASS / 0 FAIL），任务状态置「待验收」。两处需用户裁定（`ra0` 作数据目的、T1 选项 A/B）已写进完成区「遗留问题」，不在本任务内自行决定。


#### 第 1 轮 reviewer 验收

**判决：Accepted**（4 条文档级 finding，交 architect 收尾时改，不返工；两处待裁定不算缺陷）。

**重跑记录**（命令均在任务 worktree 仓库根执行；证据 = 运行期证据目录内的 `run.sh` 与其同目录 `check_doc_legality.py`）：
1. `bash <运行期证据目录>/run.sh` ⇒ **rc=0**；`grep -c '^PASS '` = **43**、`grep -c '^FAIL '` = **14**（14 条全是注入期被点名的 FAIL 行）；尾行 `SUMMARY fails=0`、`final: doc md5=185515f6c1583bfc37f648563e097533 (original=185515f6c1583bfc37f648563e097533)` = 注入前快照。
2. 逐 phase 实录（我贴自己的输出）：`drop-row` md5 `185515f6…→cf515dbe…` → `FAIL A1a expected=18 actual=17` + `FAIL A2 missing=['excp_ialign']` rc=1 → `restore-md5: 185515f6…` → 回绿；`wrong-fault`→`FAIL A3 … dst_rd0: doc=MALIGN contract=ILLI`；`wrong-count`→`FAIL A5 … mreg_zero: doc=29 rule_refs=30`；`wrong-kind`→`FAIL A4 … mreg_zero: doc=dynamic contract=static`；`drop-strategy`→`FAIL A7 … missing=['encode_onehot']`；`wrong-gen`→`FAIL A9 … dst_rd0: static&instrs=147 却 gen=runtime`；`bad-token`→`FAIL A8 … dst_rb0:derive`；`dup-row`→`FAIL A1a actual=19` + `FAIL A1b ['mreg_range_overlap']`；`tree/orphan`→`FAIL A6 expected=[4 条豁免] actual=[5 条含 excp_testorphan]` rc=1。9 个 phase 全是「md5 真变 → 校验器 rc=1 → FAIL 点名 → `cp` 还原 md5 相等 → 回绿」，无恒真、无两支同果。
3. 同一脚本在主工作树执行 ⇒ `run.sh: refusing to run in the main worktree`、**rc=2**。
4. **独立注入**（非 engineer 自检）：把 §4.1 `dst_rf0 | ILLI | static | 40` 改 `39`（doc md5 `185515f6…→fa9e7f15…`）后重跑同一 `run.sh` ⇒ **rc=1**、`FAIL A5 instrs 逐条相等: … ['dst_rf0: doc=39 rule_refs=40']` 点名；`cp` 备份回写 md5 复等 `185515f6…` ⇒ 重跑 **rc=0 / 43 PASS / 0 FAIL**。
5. `python3 tools/infra/check_manifests_guard.py` ⇒ **rc=0**（`m21-random-diff-research.md` owner=testcases）；`make check-knowledge-refs` ⇒ **rc=0**（0 具体 `.work/**` 引用、0 悬空）；主工作树 `check_milestones_fresh --file .tao/knowledge/milestones-m21.md` ⇒ **rc=0 PASS**（本任务在「进行中」、派单 2026-12-08 21:54）；任务 worktree 同命令 rc=1（旧快照：A1 本任务 + R1 两件他任务），与完成区 KNOWN-RED 口径一致。

**独立复核（不采信完成区转述）**：契约计数复算 263/18/有 refs 247/无 refs 16/orphan 4、`legality[]` 44 形态及 top 频次（`rdhb != rd0` 124、`rfhb != rf0` 38、`immu6 != 0` 30、`aligned(8)` 16、onehot 18）逐项相符；§2.4 三反例实查（`lr.o.nn_orrr_rd` legality=`[rdhb == rd0]` refs=`[encode_sbz]`、`ft2fo_orri_rf`、`ldm.ub_rrri_rd`），`lr` 数据目的 `rdhc` 由 `dst_rd0`/`encode_sbz` description + `spec/SimRISC-12` + `spec/Toolchain-01` 佐证；§4.3 族计数与 `rule_refs` 反查一致（addr_overlap 8=仅 ldm、overlap 3、cfx_reserved 5、onehot 21、fp_root_n 2、dst_rb0 11、dst_rf0 例外 6 条）；`swym 0` 无副作用 1 拍、`rb0`=当前指令地址无 ±4、gem5 仅 `ISA::traceInstruction(pc,mode,control)`、`WumingCore` 三处 printf、吞吐（20M/13.15 s≈1.52M inst/s、326M/232 s、2.4k 与 8k cycles/s）与 §6.2 算式自洽；M21 台账确有 `golden=wuming RTL` 原文。外部引用实测一致：TestRIG README blob `5d3cba6236856c403130682a8b9bd96659b80125`、QuickCheckVEngine 子模块 `5e15965a819ca1be9f14d2e8e319e98fd89a557f` 与模块树（`ArchDesc.hs`/`RV64_*.hs`/`Templates/Gen*.hs`/`Test.hs`/`RVFI_DII.hs`）、`RVFI-DII.md` 5902 B/98 行/8 B 指令包/88 B 执行包/`EndOfTrace`/64KiB@`0x80000000`、RVFI 字段含 `rvfi_rollback_*` 与 `rvfi_bus_*`、RISCOF 1.23.4；Cambridge PDF 503 一条文档已如实标「未取全文」。

**约束核验**：只调研未写生成器/执行器；变更集仅 3 件（结论文档新增、`.manifests.toml` 只加一行 owner 无日期/任务号/缘由、本任务书状态+完成区+自审），未碰 `spec/`、`.tao/contracts/`、`contracts/`、`Makefile`；完成区 20 行 ≤30、自审 26 行 ≤40；`ra0` 未发明规则（表内无 `dst_ra0`，§4.6 给三选项）；快照对账：验收前后 `git status --porcelain -uall` 同为 3 行，三个文件 md5 逐项相同。

**finding（文档级，不阻断，交 architect 收尾改）**：
- D1 §2.2 把「逐指令 trace 不参与判据（红后归因用）」归到 `idl/docs/trace-format.md §3`；该句实际在 `idl/docs/four-way.md §1`（trace-format §3 讲的是 E1–E4 必须逐条计数）。→ 改引用为 `four-way.md §1`。
- D2 §3.1 把「Other TestRIG Requirements」标为 README；该节在 `RVFI-DII.md`（含 `EndOfTrace` 复位与 64KiB@`0x80000000`），README 全文无此节、无 `64 KiB`/`0x80000000`。→ 改为 `RVFI-DII.md`。
- D3 §7.2 依赖图 `{005 ← 006, 007}` 与 §7.1 表矛盾（006 依赖 003、004，表注「与 005 并行」）。→ 改 `{005, 006, 007}`。
- D4 §4.3 `dst_rd0`/`dst_dual_same` 枚举写 `add/sub/mul.*o`，漏 `clmul.o_rrrr_rd`（`dst_dual_same` 实为 7 条、`clmul.o` legality 与 `add.uo` 同形）；契约 description 自身也漏。→ 按 `rule_refs` 现场取 7 条或补 `clmul.o`，并登记契约 description 遗漏。

**仍待用户裁定（非缺陷）**：T1 = A（建议：不立「DII 等价接口」，producer 一致性自检并入 `m21-gem5-003`/`m21-chipyard-025`）vs B（立 `m21-testcases-010`，2 h）；`ra0` 是否允许作数据目的（`ld.o-ra`/`ldm.o-ra`/`rd2ra`）。
