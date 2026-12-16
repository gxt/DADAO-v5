# M21 里程碑回顾

> **达成日**：2026-12-16 ｜ **范围**：M21「流水线（gem5 Minor + rtl-wuqing）」 ｜ **任务**：107 册全部「已验证」，open issue 0

## 1 目标与结果

M21 的定位是**流水线**：gem5 Minor 与 rtl-wuqing 两条线并行推进；用户 2026-12-14 重定「以清晰的流水线划分为目标」，**100 MHz 不作目标**（时序数据只作记录），50 MHz 作为最终上板目标（`m21-fpga-002`）。

- **rtl-wuqing**：按 Rocket 结构重整为五级流水线（s0/s1/s2+fq+IBuf、ID 单拍/第三源显式读拍/三档前推/scoreboard、MEM 拆分、WB 唯一提交点与 wbq、MDU 统一写回、Gewu 复用与异步中断边界）；275/275 签名与 wuming golden 一致、40/40 trace 零差；最终 50 MHz **WNS +2.215 / TNS 0 / failing 0**，LUT 94064 / FF 62726 / BRAM36 64（tile 68）/ DSP 38；板上 275/275 + fuzz 30/30；周期模型独立成册（`docs/core-wuqing-cycle-model.md`，275 镜像 537679 指令、总 span 3507716、CPI≈6.524）。
- **gem5 Minor**：`DadaoMinorCPU`/`DadaoFsMinorCPU` 接入 SE/FS，单发射宽度对齐为 1（`m21-gem5-015`）；功能对拍与完整度收口：FS semihosting pending-store 读/写可见性、LR/SC 走 LSQ、`statvfs` 重试、SE 未对齐 MALIGN / 取指 IALIGN、SE `ppoll/pselect6/linkat`、fork/exec 内存模型、信号投递与 SE 信号帧 2376/2248/2080、SE Minor `forkprobe/execmem` 的 `holdFetch` 修复、激活线程集吞吐（n1/n64 1.00×）；SE libc 330/0、FS 275×3 各 275/275。
- **testcases**：随机指令流差分五腿（IDL/QEMU/gem5/RTL/board）与规则派生；`FAULT_NAMES`/`classify_exit` 全域收缩与共享分类收口；musl `signal.h` ucontext/mcontext ABI 修复与 sigframe 探针几何更新（2248/2080/2048/2376）；fuzz 上板 30/30。
- **fpga**：wuqing 上板通道 + `tdd/inst` 275/275、板锁下沉；50 MHz fresh bit 重建并完成最终上板 275/275 + fuzz 30/30。

## 2 关键决策、缺陷与修复（代表性）

- **wuqing 架构裁定**：1A 第三源显式读拍；2A wbq 只作 WB 写口缓冲、WB 唯一提交点；3A Gewu 架构写/异常迁 WB；4A MDU 统一写回 + WB 退休；5A RAS 架构状态；6A 保留 040/041/042/044/047/048、退出 036/046；7 `sdd/` 不改不升版本；057 Gewu 复用接口（组合读/寄存提交/单 addr 口/intr 协议）；059 取消（保留 Rocket 式单拍 ID、100 MHz 长锥只记录）；045/059 直接删除，不留 cancelled 归档；F1 登记 S9/S11 不同源（S8/S10 同源）。
- **wuqing RTL 修复与结构整改**：前端 s0/s1/s2+fq+IBuf（050）；ID/EX 主干与冒险 Rocket 化（051）；MEM 拆分单次访存/迭代器/异常汇总（052）；WB 提交边界/wbq/MDU 统一写回（053）；Gewu 复用接入与异步中断边界（054）；MEM 辅助读口寄存边界（058，旧 50 MHz 族 100→0、S18=(1,6,3)）；MDU 发射判定与 fpSlow 启动分拍（061，0 拍）；收尾断言/定向覆盖与文档清理（060，022–025 关闭）。
- **gem5 Minor 缺陷**：semihosting store 可见性（010/014/019，SE 写方向由 019 修并补待裁定）、LR/SC LSQ（011）、`statvfs` syscallRetry（012）、SE MALIGN/IALIGN（013/022）、SE syscall（016）、fork/exec 内存模型（017）、信号投递/SE 信号帧（021）、吞吐与激活线程集（020）、pending-store 辅助收敛/fieldTraceRetry（023）、clone `holdFetch` 修 `ILLI`（024）、README 信号帧与 `CANCEL_GOT`（025）。
- **测试与工具链**：fuzz 规则/五腿与 known-diff 窄口径（008–016）；`signature.py fault_name` 与 4 driver 分类收口（003–007/017/018/020）；musl ucontext/mcontext ABI 类型修复（019）与 sigframe 几何断言（021）；板锁下沉与上板 runner `ps` 检查/锁 inode（fpga-001/002）；周期模型独立成册（062）。
- **已记录的实现偏差（待裁定，未改 RTL/生成器）**：① `WuqingMdu` 的 FP 加减乘等待走 `fpDivLatency`（`fpAddMulLatency=9` 仅声明未使用），最终 275 镜像实测 `ftadd/ftsub/ftmul` 最小 34、`foadd/fosub/fomul` 最小 63，与 div/root 同值；已记入 `docs/core-wuqing-cycle-model.md` §2.5 与 `discussing.md`。② `docs/gem5-minor-cycle-layering.md` 机器生成块中的 wuqing 状态行仍由 `sim/tools/gem5/gen_wuming_cycles.py` 输出「未标定」，本次仅在 §1 行改指针并在生成块后加注，未改生成器；已记入 `discussing.md`。

## 3 数字

- 任务：**107**（chipyard 59 / gem5 25 / testcases 21 / fpga 2）；全部「已验证」；归档流水冻结 107 条。
- issue：`issues-m21.yaml` **26** 条全部 closed（`closed_in: M21`），open **0**；归档快照 `.tao/archive/M21/issues-closed.md`。
- 频率/资源：最终 50 MHz WNS `+2.215` / TNS `0.000` / failing `0/172775` / LUT `94064` / FF `62726` / BRAM36 `64`（tile `68`）/ DSP `38`；100 MHz 不作目标（最终 061 记录 WNS −2.040，只记录）。
- 周期：275 镜像、537679 解码指令、总 span `3507716`、平均 CPI≈`6.524`；逐镜像 CPI 最小 6.327 / 中位 6.459 / 最大 12.756；S5–S18 新结构表（S5 12 / S6 1 / S7 1 / S12 10 / S13 13 / S14 71（窄 15/23/39）/ S15 (34,63) / S16 15 / S17 12 / S18 (1,6,3)）。
- 验证：`m21-fpga-002` 板上 275/275 + fuzz 30/30；`m21-testcases-019` libc 337 例 `pass=335 / known-fail=2 / blocked=0`；`m21-chipyard-060` run.sh 默认段 pass=40/40、注入段 pass=39/39；`m21-chipyard-062` run.sh pass=23/23（doc_checks 94/94）；L1 门控与归档门控见 README §3。
- L3：最近一次 L3 报告为 2026-12-10T202319Z（M20 收口），本归档未重跑 L3；`make check-milestone` 的 `check-l3-report` 因该报告缺新增成员（`inst:gem5-fs-minor` / `arch:gem5-fs-minor` / `linux:k6-interactive`）而 FAIL，待后续在 master 重跑；M21 线的功能证据以各任务运行期证据与板上实测为准。

## 4 教训（可执行口径）

1. **周期口径以最终交付源实测为准**：结构整改会改变延迟（055→060 有 44 个 id 差异、总 span 3501073→3507716）；文档/参数/实测三方须同源校验，历史数值只作历史（`docs/core-wuqing-cycle-model.md` §5）。
2. **断言必须可达 FAIL**：恒真/冗余断言会被后续注入检查抓出（022–025）；定向例与独立计数才能证明 kill/keep 路径（060）。
3. **结构判据优先于频率数字**：长组合锥一律寄存边界或 MCP；50/100 MHz 长锥只登记不宣称通过，MDU 发射判定与 fpSlow 启动分拍可在 0 拍内吸收。
4. **gem5 Minor 语义缺陷必须三引擎/四侧对拍**：未对齐/信号帧/半主机等以 kernel uapi/musl/spec 为真源；FS/SE 的 pending-store 可见性分别覆盖，修一处不代表另一处（010/012/014/019/023）。
5. **板上批跑必须板锁 + 编程前 `ps` 净**：`m21-testcases-006` 曾撞板；盘满事故导致标准位置 EXIT 缺失，保留续跑证据与合并 JSON 闭环（`m21-fpga-002`）。
6. **文档分册与引用一致**：微架构保留结构/频率/同源表，周期模型独立成册；文档正文禁运行期路径与任务号，引用以真源为准。

## 5 移交

- 后续里程碑：**M22**（Gewu cfx 完善 + RTL/FPGA 验证 → Linux）、**M23**（userland）、**M24**（仓库整理）继续推进；M21 的周期模型/微架构文档作为实现口径留存。
- 遗留待裁定（见 `.tao/knowledge/discussing.md`）：① `WuqingMdu` FP 加减乘等待是否改用独立参数/修 RTL；② `gem5-minor-cycle-layering.md` 生成器文案同步（不改 Minor 口径）；另：062 新增的 50/100 MHz 长锥（WB 写口预译码/RAS 读口/ID-Frontend 单拍）已登记未立任务。
- 活台账：`.tao/knowledge/milestones-m22.md`、`milestones-m23.md`、`milestones-m24.md`；issue：`.tao/knowledge/issues-m22.yaml`；本期归档快照：`.tao/archive/M21/issues-closed.md`。

## 附录 A：issue 逐条判定表（归档前遗留台账梳理）

| id | 动作 | 依据 |
| --- | --- | --- |
| ISS-m21-001 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-010 |
| ISS-m21-002 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-011 |
| ISS-m21-003 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-012 |
| ISS-m21-004 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-013 |
| ISS-m21-005 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-016 |
| ISS-m21-006 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-017 |
| ISS-m21-007 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-019 |
| ISS-m21-008 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-003 |
| ISS-m21-009 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-020 |
| ISS-m21-010 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-004 |
| ISS-m21-011 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-014 |
| ISS-m21-012 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-005 |
| ISS-m21-013 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-006 |
| ISS-m21-014 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-021 |
| ISS-m21-015 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-022 |
| ISS-m21-016 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-023 |
| ISS-m21-017 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-007 |
| ISS-m21-018 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-017 |
| ISS-m21-019 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-testcases-018 |
| ISS-m21-020 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-015 |
| ISS-m21-021 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-019 |
| ISS-m21-022 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-chipyard-060 |
| ISS-m21-023 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-chipyard-060 |
| ISS-m21-024 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-chipyard-060 |
| ISS-m21-025 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-chipyard-060 |
| ISS-m21-026 | 快照归档并从活台账移除 | closed_in: M21；resolved_by: m21-gem5-024 |
## 附录 B：随机指令流差分方案调研（原文归档）

> 原 `.tao/knowledge/m21-random-diff-research.md`（`m21-testcases-001` 产出，设计口径，不是实现判据）已删除；全文归档于此。活代码引用已改为直接描述设计口径（`tdd/fuzz/rules.py`、`tdd/fuzz/test_rules.py`）。以下原文标题层级已调整以置于本附录下。

### M21 随机指令流差分方案调研（只调研，不实现）

> **任务**：`m21-testcases-001`（结论落点固定为本文件）。
> **性质**：结论/设计口径（`.tao/knowledge/`），**不是实现判据**；判据仍在 `sdd/spec/` 与 `sdd/contracts/`。
> **输入**：`sdd/data/opcodes.yaml`、`sdd/data/legality_rules.yaml`、`sdd/data/machine.yaml`、`idl/docs/trace-format.md`、`idl/docs/four-way.md`、盘上 producer 现状 + TestRIG/RVFI-DII 公开资料（§8 逐条 URL 与抓取日期）。
> **边界**：不写生成器/执行器代码；不改 `sdd/spec/`、`sdd/contracts/`、`sdd/data/`、`Makefile`；语言选择只给结论。
> **机器可校验块**：§4.1、§4.2 的表由证据脚本按块解析、与契约现场对账（口径与注入实验见 §9）。

#### 1. 结论摘要

1. **形态**：属性驱动（property-based）**结构化随机** + 自动收缩，即 TestRIG 的「VEngine」形；**不做**均匀位随机（合法率过低）、**第一阶段不做**覆盖驱动（需要先有覆盖模型）。见 §6.1。
2. **注入方式**：**镜像级固定槽位**（每条指令占一个 4 B 槽，指令字由契约反编码得到，用 `.dd.t32` 直接落字），**不做** RVFI-DII 式 socket 注入。收缩 = 把指令槽替换成 `swym 0`（架构无副作用的空操作，`sdd/spec/SimRISC-12 §2`），布局与绝对地址不变。见 §5.1–§5.2。
3. **golden = IDL 执行器**（由 `idl/*.idl` 派生的可执行参考模型），QEMU / gem5 / wuming RTL 全部是 **DUT**。M21 台账里的「golden = wuming RTL」是**相对 Minor/wuqing 的参考实现**，不是 ISA 语义真值；两者必须分开写，否则 DUT 共模错误不可发现。见 §6.4。
4. **语言 = Python**（复用 `idl/tools` 的 trace 读写与差分、`sdd/data/*.yaml` 解析、`hdl/tools/chipyard/inst_sweep.py` 的 ELF 布局/装载）。换 Rust 的量化边界见 §6.3。
5. **规模** = 三层：L1 冒烟 20 例 × 200 步、L2 收尾 200 例 × 2×10³ 步、L3 里程碑 2×10³ 例 × 10⁴ 步（跨例累计 2×10⁷ 步）+ RTL 腿 200 例 × 10³ 步。见 §6.2。
6. **T1（是否先立「DII 等价接口 + 逐指令 trace 格式」infra 任务）**：**不立「DII 等价接口」**；trace 格式已存在（`idl/docs/trace-format.md`），缺的只是「producer 一致性自检」这一薄层，建议并进已有 producer 任务或单立 ≤2 h 的轻任务。理由见 §7.3。

#### 2. 盘上现状（事实，逐条带出处）

##### 2.1 逐指令 trace 格式已存在，生产者不全

`idl/docs/trace-format.md` 定义 JSONL 逐指令记录，字段固定顺序 `seq/pc/insn/id/mn/dst/val/exc`，`dst`/`val` 是**写回集合**（同值写回不列；`rb0`/`rd0` 永不列；顺序 `rd→rb→rf→ra`）。样例 `idl/docs/trace-sample.jsonl` 由脚本生成（禁手改）。

生产者矩阵（盘上事实）：

- **IDL**：`idl/tools/idl_exec_trace.py`（已有）。
- **QEMU**：`idl/tools/idl_qemu_trace.py`（已有，`-accel tcg,one-insn-per-tb=on -d cpu`）。
- **gem5**：只有 `ISA::traceInstruction` 的 PC/MODE 观测，**无字段级 trace**；由 `m21-gem5-003` 承担。
- **wuming RTL**：`WumingCore.scala` 已有 `exec`（`pc`/`insn`）、`wb-apply`（`dst` 名字 + `fcsr/ra0/rasop`）、`excp`（异常对象）三处 printf，**缺 `val`（写回值）与 `id`**，且「同值写回不列」需要写回前旧值通路——由 `m21-chipyard-025` 承担（方案 A 影子 RF / 方案 B 复用读口）。

⇒ 随机差分**不新增记录格式**，直接复用该格式；缺件是两个 producer 的补齐（已在 M21 排件）。

##### 2.2 现有差分是「签名槽」，不是逐指令

`idl/docs/four-way.md §1`：四方差分（IDL/QEMU/gem5/chipyard）判据 = 同一 ELF 的**签名槽流逐槽全等** + 退出码全等 + 与 `tdd/data/inst-signature/expected.tsv` 对账；**逐指令 trace 不参与判据**（红后归因用 `idl/tools/idl_check_trace.py`）。

含义：**现有载体是「定向例 + 收尾签名」**——只在程序末尾看结果，中间哪条指令写错被掩盖；随机流差分要补的正是「逐指令定位」这一层。

##### 2.3 合法性契约的机器结构（现场计数）

- `sdd/data/opcodes.yaml`：**263** 条 operation（`^- id:` 计数；`scope`：`m1` 156 + `fp` 65 + `m9` 34 + `m8` 7 + `m3` 1）。格式分布：`orrr` 116 / `orri` 58 / `rrii` 25 / `rrri` 19 / `rrrr` 17 / `riii` 12 / `rwii` 8 / `ciii` 3 / `iiii` 2 / `crrr` 2 / `oiii` 1。
- 每条带 `opc/mask/value` + `fields[]`（`name/bits/role/bank`）+ `legality[]`（表达式摘要）+ `rule_refs[]`（规则 id）+ `spec_cite` + `scope`。
- **有 `rule_refs` 的 247 条；无引用的 16 条**（`st.b`、`set.w`、10 条 `br.*`、2 条 `jump`、2 条 `call`）——这些指令要么不写显式目的字段（`br`/`jump`/`call` 的 IP 写回不走 `dst_rb0`），要么无对齐/零号寄存器约束。
- `sdd/data/legality_rules.yaml`：**18** 条规则（id/fault/kind/spec_cite/status/description）；其中 **14 条**被 `rule_refs` 引用，**4 条 0 引用**（`excp_ialign`/`excp_undi`/`excp_rasof`/`excp_rasuf`），由 `sdd/tools/data/rule_ref_exemptions.yaml` 显式登记为「动态/兜底规则」。
- `legality[]` 表达式共 **44** 种形态（最高频 `rdhb != rd0` 124 次、`rfhb != rf0` 38、`immu6 != 0` 30、`aligned(8)` 16、`immu6 == 1||2||4||8||16||32` 18……）。

##### 2.4 结论：`legality[]` 文本**不能**用于机械派生规则，`rule_refs` 才是权威通道

三个反例（同文本不同规则 / 同规则不同文本）：

- `lr.o.nn_orrr_rd`：`legality: [rdhb == rd0]`，`rule_refs: [encode_sbz]` —— 这里的 `rdhb` 是 **SBZ 字段**（`lr` 的数据目的是 `rdhc`，见 `dst_rd0` 描述），不是目的寄存器。
- `ft2fo_orri_rf`：`legality: [rfhb != rf0, immu6 == 0]`，`rule_refs: [dst_rf0, encode_sbz]` —— 同名表达式 `immu6 == 0` 在 `ldm.*` 上却是 `mreg_zero` 的**反面**形态（多寄存器个数不可为 0）。
- `ldm.ub_rrri_rd`：`legality` 只有 4 条，`rule_refs` 有 4 条但语义映射要靠字段角色（`rdhc` 是索引寄存器）才能读懂。

⇒ 生成器必须**按 `rule_refs` 分派规则**，`legality[]` 只当人读摘要与静态复审的辅助；任何「按表达式文本匹配规则」的实现都会把 `lr` 的 SBZ 误判成 `dst_rd0`。

##### 2.5 可复用的装载/转储件（复用优先）

`hdl/tools/chipyard/inst_sweep.py`（文件名保留历史名，现为库）已提供：

- `assemble(words, outdir, stem, tb)`：把**原始 32 位字**（`.dd.t32 0x%08x`）汇编链接成 ELF + flat 镜像——正好能落 SBZ 非零、`UNDI` 空白单元格、保留 `cfxha` 这类**汇编器会拒绝的编码**；
- `LDS`（`ENTRY = 0xFFFF_FF00_2000`、单 `PT_LOAD`）、`toolchain_bin()`、`dump_reg(bank, num)`、`dump_mem`；
- 注意：其 `enc_*` 是**手写编码函数**，任务书自述「生成的期望值不作判据」；随机生成器**不得复用 `enc_*`**（会造成第二张编码表），只复用布局/装载/转储三件。

##### 2.6 吞吐量（盘上实测，决定规模）

- gem5 SE（TimingSimpleCPU）：**1.5×10⁶ inst/s** 量级（20M 指令 13.1 s；见 `m20-gem5-003` 完成区）；gem5 FS 启动 Linux 326M 指令 / 232 s ≈ 1.4×10⁶ inst/s（`m20-gem5-021`）。
- Verilator RTL（`+verbose`）：**2.4×10³ – 8×10³ cycles/s**（`m20-chipyard-010` 2.4k、`m20-chipyard-002` 8k，两处不同配置的实测）。
- IDL 执行器、QEMU `-d cpu` trace 侧：**盘上无吞吐实测 ⇒ 待测**（列入第一个实现任务的验收，不得估算当证据）。

##### 2.7 机器几何（随机流的数据地址上界）

`sdd/data/machine.yaml` 的 `tiny`：BootROM `0xFFFF_FFFF_0000`（8 KiB，复位 PC）、RAM `0xFFFF_FF00_0000`（256 KiB）、hmon SRAM `(3<<42)|0x3FF_0000_0000`（8 KiB）；`ptw/cache/llc` 全 false，`run_modes: [hypv]`。

⇒ 随机流的**代码与数据都必须落在 RAM 窗口内**（可执行/可写），访问范围约束是「机器约束」而不是 legality 规则（§4.4）。

#### 3. 外部参照（TestRIG / RVFI-DII / RVFI / RISCOF）

##### 3.1 TestRIG 的架构骨架

- 两类组件：**VEngine**（生成 1..N 条 DII 指令流、消费 RVFI 执行流、比对、归约）与**实现**（吃 DII 流、吐 RVFI 流），可让一个 VEngine 同时驱动两个实现并比较两条执行流（README）。
- 关键取舍：**直接指令注入**（绕过取指、ICache、分支预测），因此「删掉一条指令」不破坏布局 ⇒ 反例可自动缩到「几条指令」；代价是**每个实现都要改出注入端口**（`RVFI-DII.md`「Other TestRIG Requirements」：`EndOfTrace` 复位、64 KiB 内存固定映射 `0x80000000`）。

##### 3.2 RVFI-DII 包格式（硬事实，`RVFI-DII.md`）

- 指令包 **8 B**：`padding`、`rvfi_cmd`（0 = EndOfTrace（复位实现，含寄存器/内存/PC）、1 = Instruction）、`rvfi_time`（相对上一条的注入延迟，用于缩短反例时保持时序关系）、`rvfi_insn`（32 位指令字）。
- 执行包 **88 B**：`rvfi_intr`、`rvfi_halt`、`rvfi_trap`、`rvfi_rd_addr`、`rvfi_rs2_addr`、`rvfi_rs1_addr`、`rvfi_mem_wmask`、`rvfi_mem_rmask`、`rvfi_mem_wdata`、`rvfi_mem_rdata`、`rvfi_mem_addr`、`rvfi_rd_wdata`、`rvfi_rs2_data`、`rvfi_rs1_data`、`rvfi_insn`、`rvfi_pc_wdata`、`rvfi_pc_rdata`、`rvfi_order`（退休后的 INSTRET）。
- 报告要求：执行记录必须**保持到流水线末端**再报；`rd_addr`/`rd_wdata` 未用时为 0（即报**写意图**而非「值变化」）。

##### 3.3 VEngine 代码结构（QuickCheckVEngine）

模块树（抓取时的 submodule sha `5e15965`）：`src/RISCV/ArchDesc.hs`（扩展集布尔记录，选择可生成的指令子集）、`src/RISCV/RV64_I.hs`/`RV64_M.hs`…（逐扩展的指令编码 + 反汇编表 + 生成函数）、`src/QuickCheckVEngine/Templates/Gen*.hs`（按行为类的 trace 模板：`GenArithmetic`/`GenMemory`/`GenControlFlow`/`GenFP`/`GenTransExec`…）、`src/QuickCheckVEngine/Test.hs`（驱动与收缩）、`RVFI_DII.hs`（包编解码）。

编码方式是**位模式字符串**（如 `"0000001 rs2[4:0] rs1[4:0] 000 rd[4:0] 0110011"`），与本项目的 `mask/value + fields[].bits` 等价但不可直接搬（DADAO 的立即数是 6 位分片拼接，见 §4.5）。

##### 3.4 RVFI（Claire Wolf，riscv-formal）字段面

`rvfi_valid/order/insn/trap/halt/intr/mode/ixl` + rollback + 总线通道（`rvfi_bus_valid/insn/data/fault/addr/rmask/wmask/rdata/wdata`）；定位是**行为级、不可综合的绑定模块**，既供形式验证也供仿真出 trace。

##### 3.5 RISCOF / riscv-arch-test 是「签名法」，不是逐指令

官方 ACT 流程用 RISCOF 驱动 DUT 与参考模型，比较**签名（signature）**；这与本项目现有四方差分同形（§2.2）。⇒ 随机流差分是**另一层**能力，不是替代 ACT/RISCOF 形的定向例。

##### 3.6 可借鉴 / 不可照搬（逐条 + 落地成本）

**值得借**：

1. **比对载体 = 逐指令记录**（本项目已有，`idl/docs/trace-format.md`），比对到「哪条指令、哪个字段」；RVFI 的 `order`/`pc_rdata→pc_wdata`/mem `rmask/wmask` 是很好的字段参考。
2. **双流同时驱动 + 不一致即定位**（VEngine 形）：本项目对应「同一镜像跑两方 producer，按 `seq` 对齐」。
3. **收缩 = 删指令**：可用 §5.2 的「槽替换」在镜像层等价取得，**不需要**注入端口。
4. **按行为类分模板**（`GenMemory`/`GenControlFlow`…）：比「按 op 均匀抽」更容易造出可达的边界（本项目对应「按 `rule_refs`/寄存器组/位宽族分组」）。
5. **reset-per-trace + 固定初始态**：保证可复现；本项目用「固定种子 + 固定 prologue + 固定入口态」达成。

**不可照搬**：

1. **socket 注入协议**：需为 QEMU（TCG 入口）、gem5（自定义 CPU/事件）、RTL（取指级 + Verilator harness 驱动）、IDL（取指注入）各写一条注入通路，成本远高于收益（§5.1 的镜像级方案已覆盖收缩需求）。
2. **RVFI 的寄存器/CSR 面**：`mstatus/misa/mcause/mtval/mepc` 在 DADAO 不存在；DADAO 是**四组 64 位寄存器 + cfx 帧**（`cfx3 hmon`/`cfx63 power`），异常对象是 `cfx/cause/ip/info` 四元组。
3. **固定 64 KiB @ `0x80000000`**：Tiny 的几何是 BootROM `0xFFFF_FFFF_0000` + RAM `0xFFFF_FF00_0000` 256 KiB（§2.7）。
4. **「报写意图」与「报值变化」的差别**：RVFI 报 `rd_addr/rd_wdata`（未用为 0）；本项目 trace 报**值变化集合**（同值不列）。随机差分对这一点敏感（§5.4 建议可选扩展）。

#### 4. 合法性约束清单（从 `sdd/data/` 派生，不照抄 RISC-V）

##### 4.1 规则清单（机器可校验块 A）

派生口径：`id/fault/kind` 取 `sdd/data/legality_rules.yaml`；`instrs` = `sdd/data/opcodes.yaml` 中 `rule_refs` 含该 id 的 operation 条数（现场统计，不写死）。`spec_cite` 与 `description` **不在此复制**（避免第二真源），以契约原文为准。

<!-- BEGIN LEGALITY-TABLE -->
```text
id | fault | kind | instrs
dst_rd0 | ILLI | static | 147
dst_rd0_nonzero | ILLI | static | 1
dst_dual_same | ILLI | static | 7
dst_rb0 | ILLI | static | 11
dst_rf0 | ILLI | static | 40
mreg_zero | ILLI | static | 30
mreg_range_overflow | ILLI | static | 30
mreg_range_overlap | ILLI | static | 3
mreg_range_addr_overlap | ILLI | static | 8
excp_malign | MALIGN | dynamic | 32
excp_ialign | IALIGN | dynamic | 0
encode_sbz | ILLI | static | 30
encode_cfx_reserved | ILLI | static | 5
encode_onehot | ILLI | static | 21
excp_undi | UNDI | static | 0
encode_fp_root_n | ILLI | static | 2
excp_rasof | RASOF | dynamic | 0
excp_rasuf | RASUF | dynamic | 0
```
<!-- END LEGALITY-TABLE -->

##### 4.2 生成侧落地方式（机器可校验块 B）

`gen` = 主线（无异常流）的处置；`trap` = 异常流模式（§5.3）的处置。词表：`construct`（构造即合法，永不触发）/ `reject`（生成时重抽）/ `runtime`（故意触发，交给运行期异常路径）。

<!-- BEGIN LEGALITY-STRATEGY -->
```text
id | gen | trap
dst_rd0 | construct | construct
dst_rd0_nonzero | construct | construct
dst_dual_same | construct | construct
dst_rb0 | construct | construct
dst_rf0 | construct | construct
mreg_zero | construct | construct
mreg_range_overflow | construct | construct
mreg_range_overlap | construct | construct
mreg_range_addr_overlap | construct | construct
excp_malign | construct | runtime
excp_ialign | construct | runtime
encode_sbz | construct | runtime
encode_cfx_reserved | construct | runtime
encode_onehot | construct | runtime
excp_undi | construct | runtime
encode_fp_root_n | construct | runtime
excp_rasof | construct | runtime
excp_rasuf | construct | runtime
```
<!-- END LEGALITY-STRATEGY -->

##### 4.3 逐条落地要点（18 条）

**目的寄存器族（按 bank 分，禁止「一个 rd0 规则套四组」）**

- `dst_rd0`（147）：单目的指令的目的字段（`rdha`/`rdhb`，视格式而定）取 `1..63`。三处例外必须按 `rule_refs` 分支处理：① `rrrr` 双目的 `add.uo/add.so/sub.uo/sub.so/mul.uo/mul.so/clmul.o`（7 条，见 `dst_dual_same`）允许其中一个为 `rd0`（但不同时）；② `ret rd0` 允许但 `imms18` 必须为 0（`dst_rd0_nonzero`）；③ `st*`/`stm*` 的 `rdha` 是**源**，读 `rd0`=0 合法。`lr` 的 `rdhb` 不属本规则（SBZ，见 `encode_sbz`）。
- `dst_rd0_nonzero`（1）：仅 `ret`；`rdha==rd0 ⇒ imms18==0`，否则任意 18 位有符号立即数。
- `dst_dual_same`（7）：`rrrr` 双目的的 `add.uo/add.so/sub.uo/sub.so/mul.uo/mul.so/clmul.o`（7 条，逐条见 `sdd/data/opcodes.yaml` 的 `rule_refs`；`clmul.o` 的 `legality` 与 `add.uo` 同形、同为 YAML anchor `&id001`）：不得同时 `rd0`，不得同为一个非 `rd0` 寄存器。
  > 注：`sdd/data/legality_rules.yaml` 的 `dst_rd0` description 把该例外写成 `add.uo/add.so/sub.uo/sub.so/mul.uo/mul.so`（六条），**漏列 `clmul.o_rrrr_rd`**（其 `legality` 与 `add.uo` 同形、`rule_refs` 同为 `dst_dual_same`）。这是**契约 description 自身的遗漏**，需另行登记 issue；本任务不改契约。
- `dst_rb0`（11）：以 `rb0` 为**显式目的** ⇒ ILLI。`rb0` 作源合法（读出 = **本条指令地址**，`sdd/spec/SimRISC-00` 明确「IP = 当前指令地址、无 ±4 偏移」），随机流里 `rb0` 作源是**有用**的定向压力（地址相关行为）。
- `dst_rf0`（40）：FP 指令的 rf **目的** `rf0`（FCSR）⇒ ILLI；`rf0` 作源合法。例外（`rf0` 作目的合法、且**不带**本引用）：`rd2rf`、`ld.t/ld.o/ldm.t/ldm.o`（按 FCSR 写掩码）、`set.w`。

**多寄存器窗口族**

- `mreg_zero`（30）：`immu6`（个数）≥1；**不适用**移位/扩展的 `immu6`（那是移位量）、`root` 的 `n`、单寄存器存取与 `set.w`。
- `mreg_range_overflow`（30）：起始 + `immu6` ≤ 64，**源与目的起始都检查**（如 `ldm`：`rdha+immu6≤64` 且 `rdhc+immu6≤64`）；不环绕、不截断。
- `mreg_range_overlap`（3）：同 bank 块赋值（`rd2rd`/`rb2rb`/`rf2rf`）源/目的范围**不得有交集**（含完全重合）；跨组指令结构性不可能重叠。
- `mreg_range_addr_overlap`（8）：**只 `ldm`**：地址寄存器（RD 形式 `rdhc`、RB 形式 `rbhb`）不得落在 `[start, start+immu6)`；`stm` **允许**该重叠（不写寄存器，行为确定）。
- 跨 bank 判据：上述四条都**按 bank 分别求值**（`rd`/`rb`/`ra`/`rf` 各 64 槽），生成器不得把「同组」判据套到跨组指令上（契约原文对跨组逐条写了「不适用」及理由：源与目的分属不同 bank）。

**异常族**

- `excp_malign`（32）：`.o` 8 B、`.t/.st/.ut` 4 B、`.w/.sw/.uw` 2 B、`.sb/.b/.ub` 无要求；多寄存器同宽度；**动态**，取决于运行期有效地址 ⇒ 主线靠「生成时对齐 + 地址在 RAM 窗口内」构造，异常流模式故意错位。
- `excp_ialign`（0，孤儿）：所有指令 4 B 对齐 ⇒ 槽位布局天然满足；异常流模式可跳向 `pc+2` 触发。
- `excp_rasof`/`excp_rasuf`（0，孤儿）：`call`/`ret` 深度相关；主线维护虚拟 `RACNT`（`ra0[53:48]`）保持平衡；异常流模式故意过深/过浅。
- `excp_undi`（0，孤儿）：QFC 主表/MISC 子表空白单元格与保留 `opx`（含 32 位全零字 `0x00000000`）⇒ UNDI；主线只从 263 条表内编码取字，天然不触发。

**编码族**

- `encode_sbz`（30）：SBZ 非零 ⇒ ILLI（`ADR-0004` D5.3 冻结）。具体位置：`fence` 的 `immu18[17:12]`；`swym` 的 `immu18[17:12]`（N 只用 12 位）；`escape` 的 `imms18` 必须为 0；移位量上界（`.b` >7、`.w` >15、`.t` >31）；`lr` 的 `rdhb`；精确转换 `ft2fo/it2fo/ut2fo` 的低 6 位。
- `encode_cfx_reserved`（5）：`cfxha ∈ {0..5, 15, 32, 61..63}`；保留段 `6–14/16–31/33–60` ⇒ ILLI。
- `encode_onehot`（21）：`rev.o/.t/.w/.b` 的 `k`（块内单元位数）= 2 的幂且 `k < S`（`S` = 64/32/16/8，排除恒等档）；取整/转换方向的 `immu6 ∈ {0x01,0x02,0x04,0x08,0x10,0x20}`（不含 0，无上界判据）。
- `encode_fp_root_n`（2）：`ftroot/foroot` 仅 `n=2`。

##### 4.4 机器几何约束（不属 legality 规则，但生成器必须满足）

`sdd/data/machine.yaml` 的 `tiny`：代码/数据地址必须落在 RAM `0xFFFF_FF00_0000 + [0, 256 KiB)`；访问宽度与对齐同时满足「不越出窗口」（越界/未映射的语义不在 18 条规则内，随机流不应把它们混进主线）。数据区与结果缓冲需要预留（结果 dump 与退出块），生成器须在布局阶段静态算出「数据上界」，不允许运行期才发现踩界。

##### 4.5 DADAO 与 RISC-V 的结构性差异（「不照抄」的具体清单）

- **四组 64 槽寄存器**（`rd`/`rb`/`rf`/`ra`），每组各有 0 号寄存器且语义不同：`rd0` 恒 0 写丢弃、`rb0` = **IP（当前指令地址）**、`rf0` = **FCSR**、`ra0` = RAS 状态（`RACNT`/`MRPTR`）。RISC-V 只有 `x0` 一个零寄存器 ⇒ 规则集形态完全不同。
- **大端**（`sdd/spec/SimRISC-00`，`contract-isa.md §1.6`）：内存 dump 与立即数落槽都按大端，收缩/复现时字节序错误会被误判为 DUT 差异。
- **立即数按 6 位分片拼接**：`rrii` = `hc[5:0]`(高)+`hd[5:0]`(低) 共 12 位；`riii`/`oiii`/`ciii` = `hb`+`hc`+`hd` 共 18 位；`iiii` = 24 位；`rwii` 的 16 位立即数与 wyde-position（`wpN`）分开编码（`contract-isa.md §2.3`/`§2.4`）。契约把这些**压平成 `bits: '[17:0]'` 等连续位段**，生成器按 `fields[].bits` 直接落位即可（不要自己再分片）。
- **16 位立即数操作按 bank 拆分**（`set.zw/set.ow/set.w`、`or.w/andn.w`）+ wyde-position 选择 16 位槽：RISC-V 无对应概念。
- **rrrr 双目的**（`add/sub/mul` 的 `uo/so`）：一条指令写两组结果（含 128 位积的高/低半）⇒ 写回集合与「同值不列」判定比 RISC-V 复杂。
- **多元素访存 `ldm/stm` + 中断点部分生效**：地址寄存器与传送范围的重叠规则（`mreg_range_addr_overlap`）是 DADAO 特有。
- **cfx 异常模型**：`cfx3 hmon`/`cfx63 power` + `cg4` 入口帧 + 保留 `cfxha`；异常不是 `mcause/mtval` 四元组。
- **RAS 架构状态**：`call/ret` 改动 `ra0`/`ra63` 高位计数（`RACNT`、递归计数），RISC-V 的 `ra` 只是普通寄存器。

##### 4.6 待裁定（发现，不在本次发明规则）

**`ra0` 是否允许作数据目的 —— 已裁定（用户 2026-12-11）：合法，不改 `sdd/spec/`**。`ld.o-ra`、`ldm.o-ra`、`rd2ra` 的 RA 目的可以是 `ra0`，按现契约「写 `ra0` 合法」执行；不立 `dst_ra0` 规则、不改规范正文。语义后果（覆盖 `RACNT`/`MRPTR`，`ADR-0012` D7）由随机流自行构造与观察，生成器**不再排除** `ra0` 作目的，覆盖报表里按普通目的统计；若后续发现「写 `ra0` 后 RAS 行为不可定义」，再单独立规则（届时要改 spec，另走裁定）。

#### 5. 推荐方案的「载体与收缩」

##### 5.1 镜像级注入（替代 DII socket）

一条随机程序 = 固定布局镜像：

1. **槽位**：每条指令一个 4 B 槽（`ENTRY + 4*i`），用 `.dd.t32 <word>` 直接落字（复用 `hdl/tools/chipyard/inst_sweep.py` 的 `assemble`）⇒ 可落非法/SBZ/UNDI 编码（汇编器不会挡），也可落 `swym 0`。
2. **prologue**：用 `set.zw/set.ow/set.w` 与 `rd2ra` 等把各 bank 寄存器置成「种子派生的值」，数据区预填；地址全部**绝对常量**（Tiny 无 MMU，窗口固定）。
3. **主体**：随机流；控制流指令用**绝对槽号**计算目标（`immu18` 以本条 IP 为基，生成时已知槽地址）。
4. **epilogue**：把关心的寄存器/内存写到结果缓冲，`SYS_EXIT` 退出（退出码 = 例号哈希，便于 triage）。

与 DII 的差别：不能「凭空注入」，但**收缩**可用 §5.2 等价实现；且四方（IDL/QEMU/gem5/RTL）**都已支持跑 ELF 镜像**，零改模型。

##### 5.2 收缩 = 槽替换为 `swym 0`（不是删除）

`sdd/spec/SimRISC-12 §2`：`swym 0` 除 IP 自增外**无任何架构副作用**，总时延 1 拍，且单条 32 位指令。⇒

- 把第 *i* 条指令替换为 `swym 0`，**所有后续槽地址不变**、绝对数据地址不变、分支相对位移不变 ⇒ 无需重链接、无需重定位；
- 收缩算法 = 标准 delta-debugging（按块、按单条，自后向前），判据 = 「两方 trace 仍发散」；
- 局限（须写进收缩报告）：`swym 0` 不保留时序（周期类判据不参与功能比对，`cycle` 只是报告字段）；替换控制流指令会改变执行路径（这是收缩的正常语义）；被替换的指令若「删除后就不再发散」则该项不可约。

##### 5.3 两模式

- **主线（no-trap）**：静态规则构造 + 数据地址对齐且在窗口内 + RAS 平衡 ⇒ 期望「无异常」；出现任何 `exc` 即判「生成器/契约不一致」（红），这是很强的自检。
- **异常流（trap-mode）**：故意触发 ILLI/MALIGN/IALIGN/UNDI/RASOF/RASUF，需要异常处理继续：hmon 入口帧保存现场 → 记录 → 回到「下一条槽」继续。这要求 4 方对异常归并口径一致（`idl/docs/trace-format.md §3` E2：取指异常不出独立记录、归并到前一条），因此**第二阶段**再做，且先只对 IDL+QEMU 两方开。

##### 5.4 建议的可选 trace 扩展：`wr`（写意图）

现格式 `dst/val` 只列**值变化**的写回（`idl/docs/trace-format.md §1`）。随机差分对「写使能」敏感（WAW/旁路/同值写回是流水线常见缺陷），但架构上不可观测。建议按 `§4` 的「可新增字段」条款加可选 `wr: [{"r": "rd12", "v": "0x…"}]`（**无条件**列出本指令的写意图），缺省 = 未观测、不参与比对；这样既不改既有字段语义，又给 Minor/wuqing 一条更强的判据。RVFI 的 `rd_addr/rd_wdata`（未用为 0）正是这个口径。

#### 6. 推荐方案之「形态 / 规模 / 语言 / golden」

##### 6.1 形态

**属性驱动结构化随机**（QuickCheck 形）——生成单位是**指令对象**（`id` + 字段取值），不是裸 32 位整数：

- 选 `id`：按「族 × 位宽 × bank × scope」加权的分层抽样，保证每轮每族有配额（避免 116 条 `orrr` 淹没 2 条 `root`）；
- 取字段：按 `fields[].role/bank/bits` 生成候选值，再按该 op 的 `rule_refs` **逐条求解**（§4.2 的 `construct`/`reject`）；
- 反编码：`word = value | Σ(field << field.lo)`，与 `mask` 一致性自检（生成后必须能按 `opcodes.yaml` **解码回同一 `id`**——这就是「同一张表」的闭环，禁止另建编码表）；
- 属性（QuickCheck 意义上的 property）：① 解码闭环；② 静态 legality 全通过（用 `rule_refs` 派生的检查器复核，不复用生成逻辑）；③ 程序静态可判定性质（对齐、窗口、RAS 平衡）；④ 两方 trace 逐条相等。

**为什么不是纯位随机**：263 条 op 只覆盖 32 位空间的一小部分，且每族还叠加 `dst_rd0`/`mreg_*`/`encode_*` 约束，均匀抽样的合法率约 10⁻³ 以下（`UNDI`/`ILLI` 占绝大多数），全部算力会花在被拒的样本上，且必然漏掉「同一条 `orrr` 的不同 bank 变体」这类结构。

**为什么第一阶段不是覆盖驱动**：覆盖驱动需要先定义「覆盖点」（寄存器对、写回 bank、异常类型、窗口边界……）并维护覆盖数据库；在没有稳定生成器与稳定差分驱动前，先把覆盖做成报表（§7 的 007）而不是驱动。

##### 6.2 规模（每层给算式）

| 层 | 用途 | 例数 × 步数 | 跨例总步数 | 参与方 | 预算依据 |
|---|---|---|---|---|---|
| L1 | 冒烟/每次 `make check` | 20 × 200 | 4×10³ | IDL + QEMU | 逐例毫秒–秒级 |
| L2 | 任务收尾（L2 门控） | 200 × 2×10³ | 4×10⁵ | IDL + QEMU（gem5 抽 20 例） | IDL 待测；gem5 4×10⁵ 步 ≈ 0.3 s |
| L3 | 里程碑（L3，节点并行） | 2×10³ × 10⁴ | 2×10⁷ | IDL + QEMU + gem5 | gem5 2×10⁷ 步 ≈ 13 s（1.5×10⁶ inst/s） |
| L3-RTL | 里程碑的 RTL 腿（节点） | 200 × 10³ | 2×10⁵ | IDL + wuming RTL | RTL 2.4×10³ cycles/s ⇒ 10³ 步 ≈ 0.4 s/例 + 进程/装载开销 ⇒ 200 例 ≈ 10–20 min/节点 |

每例构成：prologue ≤ 8 条 + 主体 + epilogue ≤ 4 条 ⇒ 例长按「步数」计含 prologue。

单例上限不设 10⁷：**RTL 腿是绝对瓶颈**（10⁶ 步 ≈ 7 min/例），单例再长只能靠 IDL/QEMU/gem5 三方，价值有限；真要 >10⁷ 步/例，只在「长时间存活性/蓄意长链」类例子上开，且不进 L3 常规集。

##### 6.3 语言：Python（附换 Rust 的判据）

选 Python 的理由：生成器不是热循环（每例 10³–10⁴ 条，反编码是纯整数运算）；瓶颈在外部模型进程（RTL 2.4k cycles/s、gem5 1.5M inst/s）；`sdd/data/*.yaml` 解析、trace 读写/差分（`idl/tools/idl_trace_common.py`、`idl_check_trace.py`）、ELF 装载（`inst_sweep.assemble`）、批跑与 triage（`tdd/tools` 的既有驱动形态）全在 Python。

**换 Rust 的量化边界**（满足任一即重新评估，不满足不引入第二语言）：

1. **单例 >10⁷ 步**且生成+收缩占墙钟 >20%（Python 生成器按 5×10⁵ 指令/s 估算，10⁷ 步 ≈ 20 s/例，10³ 例 ≈ 5.6 h ⇒ 已属「需要重写生成内核」）；
2. **并行 fuzz**：需要 >10³ 例/s 的**生成侧**吞吐（当前设计 10²–10³ 例/轮、轮耗由模型决定，达不到这个量级）；
3. 收缩需要 >10⁵ 次重跑（IO/模型耗时主导，Rust 也救不了 ⇒ 不属于换语言的理由）。

结论：**第一阶段（L1–L3 含 RTL 腿）全 Python**；若 M22 之后要做「>10⁷ 步/例 × 10³ 例」的长跑 fuzz，再单独立件评估 Rust 生成内核（并保留 Python 驱动）。

##### 6.4 比对模型组合与「谁做 golden」

- **语义 golden = IDL 执行器**（`idl/tools/idl_exec.py` + `idl_exec_trace.py`）：由 `idl/*.idl` 派生，有 `idl/data/exec_anchor.toml` 的「依据锁」（正文 sha256 ↔ 实现函数），符合 Spec-first + Independent oracle；**期望值不从任何 DUT 反推**。
- **DUT**：QEMU（快、可作 L1/L2 主门控）、gem5（结构/时序，`m21-gem5-003` 补 trace producer）、wuming RTL（`golden = wuming RTL` 是**M21 对 Minor/wuqing 的参考实现**，不是 ISA 真值；它自己也要先与 IDL 对齐）。
- **比对组合（按层）**：L1/L2 = `IDL ↔ QEMU`；L3 = `IDL ↔ QEMU`、`IDL ↔ gem5`；L3-RTL = `IDL ↔ RTL` + `gem5 ↔ RTL`（仅作归因，不作真值）。
- **禁同源自比**：`id/mn` 两侧都由同一张 `opcodes.yaml` 译码（`trace-format.md §2.1` 已声明该字段证据力让位）⇒ 同一 `id` 相等**不能**当编码表正确性的证据；编码表正确性仍由 `tdd/data/inst-signature/expected.tsv` 的签名槽承担。
- **E1–E4 等价类**（`trace-format.md §3`）在随机流上同样适用，但 `rd8_skip`（semihosting）在随机流里应尽量不出现（主体不调 semihosting，只有 epilogue 调）⇒ 随机流的 `rd8_skip` 覆盖率应显著低于 60%，可作为「随机流确实没被 semihosting 污染」的旁证。

#### 7. 后续任务拆分（逐件预估 + 依赖 + 可并行）

##### 7.1 拆分

| 建议编号 | 内容 | 预估 | 依赖 | 可并行 |
|---|---|---|---|---|
| `m21-testcases-002` | 合法性派生 + 生成器骨架（`rule_refs`→字段约束、反编码、解码闭环、静态复审；单测覆盖 18 条规则与 44 种表达式形态） | 6–8 h | 无 | 与 003/004 的**前置**，不可并行 |
| `m21-testcases-003` | 固定槽位布局 + prologue/epilogue + `swym 0` 收缩（delta-debugging）+ 最小反例落盘复现 | 6–8 h | 002 | 与 004 并行（文件不交） |
| `m21-testcases-004` | IDL 侧批跑 + 逐指令差分驱动（复用 `idl_exec_trace.py`；按 `seq` 对齐；失败定位到 `seq`+字段；并行度按核数×3/4） | 4–6 h | 002 | 与 003 并行 |
| `m21-testcases-005` | QEMU 侧批跑 + 两方 driver（IDL↔QEMU；种子/清单/报表；接 L2 门控） | 4–6 h | 004 | 与 006/007 并行 |
| `m21-testcases-006` | trap-mode（ILLI/MALIGN/IALIGN/UNDI/RAS 定向触发 + 异常后继续 + E2 归并口径） | 8–12 h | 003、004 | 与 005 并行（不同文件） |
| `m21-testcases-007` | 覆盖/收敛报表（每 op 最小执行次数、每规则最小触发次数、收缩后长度直方图；先报表后门控） | 3–4 h | 004 | 与 005/006 并行 |
| `m21-testcases-008` | gem5 腿接入（`IDL↔gem5`，L3 批；复用 005 的 driver） | 3–4 h | 005 + gem5 trace producer（`m21-gem5-003`） | 与 007 并行 |
| `m21-testcases-009` | RTL 腿接入（`IDL↔RTL`，节点批；小规模、进程复用、`+verbose` 流解析） | 4–6 h | 005 + `m21-chipyard-025` | 与 008 并行 |
| （可选）`m21-testcases-010` | producer 契约一致性自检（T1 的薄层，见 §7.3） | 2 h | 无 | 任意 |

合计约 **40–56 h**（含可选的 `m21-testcases-010`；只估实现，不含 RTL 侧 producer 与本调研）。

##### 7.2 依赖图

`002 → {003, 004} → {005, 006, 007} → {008, 009}`；`010` 独立。串行理由只有一条：`003/004` 共用 002 的生成器接口（同文件树），其余均按文件/组件切片。

##### 7.3 T1 回答（是否先立「DII 等价接口 + 逐指令 trace 格式」infra 任务）

**不立「DII 等价接口」。** 理由：

1. **trace 格式已存在**（`idl/docs/trace-format.md`，含字段语义、E1–E4 等价类、M20 复用约定、`cycle`/`mem` 可选扩展条款），M21 已排了两件 producer 补齐（`m21-gem5-003`、`m21-chipyard-025`）——「接口」事实上已经是「producer 把观测投影成该 JSONL」。
2. **DII 的核心价值是「注入」，本方案用槽位替换取得同等收缩能力**（§5.2），而注入端口要为 4 个实现各写一条（QEMU TCG 入口 / gem5 CPU 事件 / RTL 取指级 + harness / IDL 取指），成本与风险远大于收益。
3. 真正缺的是**一致性自检**：新增 producer 必须能证明「同一镜像产出的记录满足格式不变量」（`dst` 排序、`rb0/rd0` 不列、同值不列、`seq` 连续、滚动分片、入口态缺 `cfx_regs` 显式失败）。这层只要一份 ≤2 h 的检查脚本 + 一行指针，**建议并进 `m21-gem5-003`/`m21-chipyard-025` 的验收条款**；若用户希望独立成件，即 §7.1 的 `m21-testcases-010`。

⇒ 给用户的选项：**A（建议）** 不立接口任务，自检并入两件 producer；**B** 立 `m21-testcases-010`（2 h）独立收口。

#### 8. 参考（URL + 抓取日期 2026-12-08）

1. TestRIG 仓库 README（`CTSRD-CHERI/TestRIG`，`master`；抓取时 README blob `5d3cba6236856c403130682a8b9bd96659b80125`）：<https://github.com/CTSRD-CHERI/TestRIG>
2. TestRIG `RVFI-DII.md`（同仓 `master`，98 行/5.76 KB；8 B 指令包 + 88 B 执行包 + EndOfTrace 复位 + 64 KiB@`0x80000000`）：<https://github.com/CTSRD-CHERI/TestRIG/blob/master/RVFI-DII.md>
3. QuickCheckVEngine（TestRIG submodule，抓取时 sha `5e15965a819ca1be9f14d2e8e319e98fd89a557f`；模块树 `src/RISCV/ArchDesc.hs`、`src/RISCV/RV64_*.hs`、`src/QuickCheckVEngine/Templates/Gen*.hs`、`Test.hs`）：<https://github.com/CTSRD-CHERI/QuickCheckVEngine>
4. RVFI 规范（riscv-formal / YosysHQ 文档：`rvfi_valid/order/insn/trap/halt/intr/mode/ixl` + 总线通道）：<https://yosyshq.readthedocs.io/projects/riscv-formal/en/latest/rvfi.html>
5. RVFI 在核文档中的形态（OpenHW `cv32e40x`：行为级、不可综合的绑定模块，既供形式验证也供仿真出 trace）：<https://docs.openhwgroup.org/projects/cv32e40x-user-manual/en/latest/rvfi.html>
6. Joannou 等，《Randomized Testing of RISC-V CPUs Using Direct Instruction Injection》，IEEE Design & Test 41(1):40–49（2023/2024 在线）：<https://ieeexplore.ieee.org/document/10083100>；开放存取副本（Cambridge Apollo，抓取时 PDF 直链返回 503/`application/pdf`，未取全文，只采信其摘要页与 §3.1 引用的 TestRIG 自述）：<https://www.repository.cam.ac.uk/items/39da5f1b-a435-4e3c-a205-39e35f80a640>
7. RISCOF 文档（签名法 ACT 流程，1.23.4）：<https://riscof.readthedocs.io/en/latest/intro.html>
8. `riscv-arch-test` 仓库（ACT 测试与工具链前置）：<https://github.com/riscv/riscv-arch-test>

盘上真源（不复制、按需读取）：`sdd/data/opcodes.yaml`、`sdd/data/legality_rules.yaml`、`sdd/data/machine.yaml`、`idl/docs/trace-format.md`、`idl/docs/four-way.md`、`idl/README.md`、`sdd/tools/data/rule_ref_exemptions.yaml`、`sdd/tools/check_rule_refs.py`、`hdl/tools/chipyard/inst_sweep.py`、`sdd/spec/SimRISC-12`（`swym`）、`sdd/spec/SimRISC-00`（`rb0`/格式）、`ADR-0004`（D5.3 SBZ）、`ADR-0012`（D7/D10）、`ADR-0015`（零号寄存器作源）。

#### 9. 本文件的机器校验与注入实验（证据脚本口径）

运行期证据目录内的 `run.sh`（校验器 `check_doc_legality.py` 同目录）做三件事，且**任一失败即非零退出**：

1. **逐条溯源**（A1a–A9）：解析 §4.1/§4.2 两个块的表格，与 `sdd/data/legality_rules.yaml` + `sdd/data/opcodes.yaml` **现场派生**的
   `id / fault / kind / instrs` 逐行比对；规则 id 集合双向相等（多/少都红）、表内无重复 id；`instrs == 0` 的集合与
   `sdd/tools/data/rule_ref_exemptions.yaml` 的豁免集**双向相等**（第二独立源，防「清单照着契约抄一半」）；
   策略块 id 集合与规则集合双向相等、token ∈ 词表、`kind=static 且 instrs>0` 的策略不得为 `runtime`。
2. **注入 → FAIL**（8 处文档注入 + 1 处契约注入，各自独立 phase 目录）：删一行 / 改 `fault` / 改 `kind` / 改 `instrs` /
   删策略行 / 策略改 `runtime` / 词表外 token / 复制一行；契约侧注入在**独立最小树**里加一条「0 引用且未登记豁免」的规则。
   每处 `cp` 备份 + md5 对账（注入必须真的改了字节），断言校验器 rc≠0 且 FAIL 行点名被改的那一条。
3. **还原 → 回绿**：从备份 `cp` 回写、md5 逐一相等、再次运行 rc=0（`git status`/`git diff` 干净**不作**还原证据）；契约侧注入改的是临时树，不触碰真契约。

该实验证明「§4 的清单确实派生自盘上契约」——抄 RISC-V 约束或凭记忆写的清单不可能同时满足逐行计数与孤儿集双向断言。
