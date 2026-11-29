# m20-integ-002: 三方 cfx/cg/rc 一致性实测与缺口关闭

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-integ-001`、`m20-qemu-001`、`m20-gem5-005`、`m20-chipyard-002`；W3 后、`m20-testcases-006` 前
**可并行分片**：否（跨三方实测/矩阵）
**预估**：4–8 h
**档位**：大改（跨平台）
**状态**：已验证

## 背景

`m20-integ-001` 定义了 cfx/cg/rc 预期矩阵；本任务在 QEMU/gem5/RTL 三方实现完成后，用统一探针逐行核对，发现“一方有、另两方没有”或访问属性/复位值不一致的静默缺口。**本任务不直接改引擎源码**；缺口登记后回派对应模块任务，避免跨组件写者冲突。

## 目标

1. 用统一探针在 QEMU/gem5/chipyard 上逐 cfx/cg/rc 检查：
   - 存在性：读/写成功或 `CFXREG`；
   - 访问属性：RO/RW/WO；
   - 复位值/关键字段；
   - 平台适用性（Tiny/Vast）。
2. 与 `m20-integ-001` 矩阵逐行比对；每个差异分类：
   - 实现缺口（回派 QEMU/gem5/RTL 任务）；
   - spec/契约需明确例外（写「待裁定」，不自行放宽）；
   - 探针自身问题（修探针/矩阵）。
3. 产出三方覆盖报告与差异清单；确认没有“一方静默有、另一方静默无”的行。

## 验收

1. 矩阵每一行都有三方实测结果或明确 `not applicable` 依据；差异数为 0，或每条差异有 owner/issue/任务号。
2. 探针可重复：同一输入重复运行结果一致；至少一条注入（改访问属性/缺行）可达 FAIL。
3. 不改三方引擎源码；只改探针/矩阵/报告与本任务书；缺口修复在对应模块任务完成后再复跑。
4. 门控：与 `tests/arch`/`check-arch` 相关目标真 rc；`check-patch-tree` 按分段披露。
5. 证据落运行期证据目录内 `run.sh`；RTL 长跑按节点/已有流程。

## 约束

独立 worktree（分支 = `m20-integ-002`）；不提交 git；不改 `spec/`、契约、引擎、内核、`Makefile`；术语 bank = 寄存器组。

## 待裁定

1. **Vast cfx1 `jmon`**：`contract-see §3`/矩阵要求 implemented；gem5 实测实现，QEMU 与 RTL 实测 `CFXREG`（`tests/arch/README.md` 记“本机未实现 cfx1”）。是补实现，还是把该 cfx 记为平台例外（须改契约/矩阵，不在本件自行放宽）？
2. **RTL mode rows**：Vast cfx3/cfx4 与 Tiny cfx3/cfx63 的 `cg0-cg2`、`cg3 rc12`（Tiny 另有 cfx3 `cg15 rc3`）实测 `CFXREG`，QEMU/gem5 通过（`GewuCfxParams.commonRows` 未开）。补 commonRows，还是确认 profile 例外？
3. **gem5 Tiny mode-row 复位值**：gem5 把 `cg0-cg2` 的 `switch_run_mode`/`excp_vector` 读成当前 hypv 行的 3 / hmon SRAM（BootROM）起始；DADAO-12 §3.1-§3.3 规定这三行复位 2/0（QEMU 符合矩阵）。修 gem5 还是记平台例外？

## 完成区

**测试结果**：`check_cfx_coverage.py` rc=0（753 行）；`gen_probe --self-check` rc=0（11 cfx/6342 槽）；统一探针 Vast+Tiny × QEMU/gem5/chipyard 共 6 组、每组 758 行/1057 采样点，fatal=0、accepted=477（4 类已登记缺口，逐条 owner/回派）；复位判定从 `results.json` 现场重算：分母 665 个「implemented 行×机型」（Vast 570 / Tiny 95），可断言 432 行 = 435 检查点（Vast 374/377、Tiny 58/58），n/a 233 = 非数值 112 + 动态 93 + RO pending 2 + 平台移交 26；注入 A（矩阵删行）rc=2、注入 B（RW→RO）rc=1，原件 md5 前后不变；运行期证据目录内 `run.sh`（全量、不复用 `results.json`）返回 `EVIDENCE: PASS`（含注入/还原对账）。
**修改文件**：`tests/data/cfx/cfx-register-matrix.tsv`（3 处 reset 精确化）、`tests/data/cfx/README.md`（报告入口 2 行）；新增 `tools/integ/cfx3/{gen_probe.py,run_probe.py,README.md}`、`tests/data/cfx/three-way-report.md`；本任务书。
**验收结果**：`run_probe: PASS diffs=477 accepted=477 fatal=0 record_divergence=0`，报告 6 组均 `PASS 758 / FAIL 0`；`check-patch-tree` rc=0（12 patch set/465 patches）；`run_arch --self-test` rc=1，与干净 master 日志逐行相同（6 项驱动 selfcheck 基线红）；`run_arch --level smoke --platforms qemu` rc=1，失败集（arch-umon-001/002/004/010）与 master 相同；`min_rom_probe_046t` rc=0；`ptw_carrier_tlb` rc=1，与 master 同一 `contract-see §6.1` 解析错（基线红）；`check-knowledge-refs` rc=0（0 具体运行期路径引用、0 悬空）；报告 md5 `6939903c…` 连续两次 `--from-json` 重出稳定；旧 schema 自测：删 `reset`/`points` ⇒ rc=2 且提示“旧 schema，需重跑探针”。
**新发现/坑**：① Vast `jmon`：gem5 有、QEMU/RTL 无；② RTL Vast cfx3/cfx4 的 `cg0-2`+`cg3 rc12` 未开 commonRows；③ RTL Tiny cfx3/cfx63 同类 + cfx3 `cg15 rc3`；④ gem5 Tiny 把 `cg0-cg2` 的 `switch_run_mode`/`excp_vector` 读成 3/向量（DADAO-12 规定 2/0，QEMU 符合）；⑤ 3 个 mask 的矩阵 reset「全1」须按定义位解释（保留位读 0）；⑥ QEMU/gem5 Vast 内核是 PA 0x100000 flat bin，RTL 是 ELF appEntry；⑦ `signature.parse` 上限 127 槽，探针自带整段输出；⑧ 交付源 cfx 因引擎而异（QEMU/gem5=hmon，RTL/Tiny=power），探针先归一化到 hmon/hypv。
**遗留问题**：4 类缺口未改引擎（本任务禁改）→ 回派（`ISS-m20-017`=QEMU jmon、`ISS-m20-018`=RTL mode rows、`ISS-m20-019`=gem5 Tiny 复位，已按 reviewer 证据在 master `88614cc0b` 登记；本分支不改台账）；arch self-test/smoke 与 ptw_carrier 基线红和 master 相同，未在本件修。

## 审阅记录

#### 第 1 轮 engineer 自审
- 逐行审阅 `gen_probe.py`/`run_probe.py`：分区自检把 reserved 行计入 4096 格；期望只来自矩阵 + `contract-see §6.1` + `DADAO-12`；每采样点固定 6 槽与汇编逐条对应；故障回落用自带 hmon handler，不依赖平台固件。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 注入 B 目标行不存在 → 空注入假绿 | ✅已修 | 改 `cfx_time cg7 rc62-63` scratch 行；`run.sh` 对空注入/rc 非 1 判 FAIL | 证据 `inject-access` rc=1，日志 2 条 DIFF |
| `accepted` 行仍计入行 FAIL | ✅已修 | `recompute_stats` 按最终分类重算 | 6 组均 `PASS 758/FAIL 0`，accepted 单列 |
| Tiny 签名地址多一个 0 → QEMU 挂死 | ✅已修 | `0xffffff030000`（RAM 内 0x30000） | Tiny g7/full QEMU 完成并出流 |
| 3 个 mask reset「全1」与“保留位读 0”冲突 | ✅已修 | 矩阵改 `0x1`/`0x1`/`0x3_0000_0000` | `check_cfx_coverage` rc=0；6 组复位全过 |
| 初版把 gem5 读回值当期望（从实现反推） | ✅已修 | 删 Tiny reset override，复位只取 DADAO-12 | QEMU tiny 58/58；gem5 12 处差异改列 gem5 缺口 |
| 已知差异不能静默放过 | ✅已修 | `ACCEPTED_DIFFS` 逐条 owner/ref，报告“结论”列 4 类 | 报告 4 类 + 477 条 accepted 明细 |

- 判决：全部 finding 已处置；状态置「待验收」。

#### 第 1 轮 engineer 返工（reviewer Needs Revision）
| 项 | 处置 | 改了什么 | 复验 |
|---|---|---|---|
| R1 报告计数错 | ✅已修 | 新增 `recompute_reset_stats`：从 `results.json` 的 `row[machine]=='implemented'` 过滤，按非数值>动态>RO>移交归类；`assertable+checkpoints` 派生；报告写明定义/分子分母/来源字段 | 报告 432 行/435 检查点、665 分母、n/a 112/93/2/26，与现场重算一致 |
| R1 回归：`ACCEPTED_DIFFS` 标注循环被误删 | ✅已修 | 新增幂等 `annotate_accepted`，`run()` 与 `--from-json` 都调用 | `--from-json` → fatal=0 accepted=477 |
| R2 漏列 README | ✅已修 | 修改文件清单补 `tests/data/cfx/README.md`（报告入口 2 行） | 清单与 `git status` 一致 |
| 观察：第 3 步失败仍读旧 JSON | ✅已修 | `run.sh` 用 `RC3` guard，失败即 FAIL 不读 `results.json`；加 `FORCE_STEP3_FAIL` 自检 | guard 测试 rc=1，日志“拒绝读取旧 results.json” |
| 观察：白名单过宽 | ✅已修 | hmon/ptw 收窄到 `cg0-2 rc{0,1,2,3,14,15}`/`cg3 rc12`；jmon 加局限注释 | `--from-json` 仍 477 accepted、0 fatal |
| reviewer Accepted 后补：REUSE 不校验旧 schema | ✅已修 | `validate_results_schema` + `--check-results`；`run.sh` reuse 先校验，recompute 失败不汇总旧 JSON | 正常 JSON rc=0；删 `reset`/`points` ⇒ rc=2“旧 schema，需重跑探针”；`--from-json` 同 |

#### 第 1 轮 reviewer 验收
- **重跑**：仓库根执行运行期证据目录内的 `run.sh` → `EVIDENCE: PASS`、10 项检查全 PASS、`rc=0`；`run_probe: PASS diffs=477 accepted=477 fatal=0 record_divergence=0`，报告 md5 与交付件一致；连跑两次结论相同（可重复）。
- **独立注入/还原**：删矩阵 1 行（md5 `29a0a7bc…`）→ 同一 `run.sh` `rc=1`、`EVIDENCE: FAIL`（check-coverage / gen-self-check / three-way-probe / restore-green 四项 FAIL，`cfxha 4 覆盖 4082 格 ≠ 4096`）；还原前复查注入件 md5 未变后 `cp -p` 回 → md5 回 `69460aa08806ad56489a7c8a9cb5ba57`、mtime 回 `06:05:39.728947088`，再跑 `run.sh` `rc=0` `EVIDENCE: PASS`；`git status --porcelain -uall` 注入前后逐行相同。
- **抽样复跑**（`run_probe.py --work-dir <运行期证据目录>/review --engines qemu,gem5,chipyard --machines vast,tiny --groups g0,g1,g6`，rc=0）：R0061 cfx1 `jmon` = vast qemu/chipyard `CFXREG`(4)+accepted、gem5 通过；R0181 cfx3 `cg0` = vast/tiny chipyard `CFXREG`、qemu/gem5 通过；R0608 cfx63 `cg0 rc15` = tiny chipyard `CFXREG` + tiny gem5 reset 差异；R0630 cfx63 `cg3 rc12` 同上 —— 与全量 `results.json` 逐槽相同、与报告一致（cfx63 无 cg15 行，cg 域 0–9/9-63，故抽 rc15/rc12）。
- **探针非恒真**：脚本内注入 A（矩阵缺行）rc=2、注入 B（RW→RO）rc=1（2 条 DIFF）均由我重跑复现；未分类差异一律 fatal（`accepted_diff` 白名单逐条带 owner/ref，未命中即 rc=1）。
- **差异口径**：`results.json` 477 条全 `accepted` 且 `owner`/`ref` 齐全；报告 37 行聚合清单由 JSON 现场重算逐行相同、合计 477；`ISS-m20-017/018/019` 已在 `issues-m20.yaml` 登记（master 提交 88614cc0b）并与 4 类缺口对应（QEMU jmon→017、RTL mode rows + RTL jmon→018、gem5 Tiny 复位→019）⇒「差异数 0 或每条有 owner/issue」成立。
- **矩阵 3 处 reset**：`spec/DADAO-12 §4.7/§4.8/§4.10` 明写「保留位读 0/写忽略」且定义位仅 bit0、bit32-33 ⇒ 期望 `0x1`/`0x1`/`0x3_0000_0000`；三引擎 vast 实测读回同值，其余全宽 `全1` 行未动 ⇒ 有 spec 依据，非为过测改期望。
- **红集归因（本件实跑 + 与干净 master 对照）**：`run_arch --self-test` rc=1（6 项 selfcheck）两树**逐行相同**；`--level smoke --platforms qemu` rc=1 失败集 `arch-umon-001/002/004/010` 两树日志相同；`ptw_carrier_tlb` rc=1（contract-see §6.1 解析错）两树相同；`min_rom_probe_046t` rc=0；`check-patch-tree` rc=0（12 patch set/465 patches）。
- **范围**：`git status -uall` = `tools/integ/cfx3/**`、`tests/data/cfx/three-way-report.md`、矩阵（3 行 / diff 6 行）、任务书 + `tests/data/cfx/README.md`；无 spec/契约/引擎/内核/Makefile 改动，分支无新提交；完成区 7 行、无运行期路径、无「银行」用法。
- **判决：Needs Revision**（其余核验全过，2 项须修）：
  1. **报告计数错**（数据文件计算不准）：`three-way-report.md`「可断言 752 个「行×平台」组合；不判 n/a 动态 162 / 移交 34 / 非数值 192」—— `run_probe.py` 的 reset 统计未按 `row[machine]=='implemented'` 过滤、也未含 dma-irq/uart-irq RO 排除。现场重算：实际断言 **432**（vast 374 + tiny 58；检查点 377+58），n/a 动态 93 / 移交 26 / 非数值 112 / RO 2，合计 665 = 570 + 95；该句与同报告「vast 377、tiny 58」自相矛盾（若 752 成立 tiny 应约 376）。修统计口径后重出报告。
  2. **完成区漏报**：`tests/data/cfx/README.md` 2 行改动未列入「修改文件」，补齐声明。
- 观察（不阻断）：`run.sh` 第 4/5 步在第 3 步失败时仍读上一次 `results.json` 判 PASS（总判定仍 FAIL）；`ACCEPTED_DIFFS` 按 cfx+cg 白名单较宽，同型回归会归到同一 owner/issue。

#### 第 2 轮 reviewer 验收
- **R1 统计（独立重算）**：自写脚本（不调 `run_probe` 的函数）从 `results.json` 重算，与 `results.reset`、报告三方逐字段一致（`INDEP_MATCH: True`）：`universe 1506 → implemented 665（Vast 570 / Tiny 95）、assertable 432 行（374/58）= checkpoints 435（377/58）、n/a 233 = 非数值 112（96/16）+ 动态 93（81/12）+ RO 2（2/0）+ 移交 26（17/9）`；432+233=665，与覆盖统计 377/58 同口径、无矛盾表述（全仓 grep `752`/`162` 仅剩第 1 轮审阅记录历史文本）。
- **定义/来源写清**：报告逐类给定义（`reset ∈ {—,HW,未定义,=exist,SRAM_start|platform}`、7 个动态类、`dma-irq/uart-irq 且 access=RO`、`HANDOFF_ROWS`）与来源字段 `rows.*.{vast,tiny,reset,class,access,points}`，并声明不与 `stats.reset_*`（按采样点）混用；我静态复核取值域、动态类清单、RO 恰为 pmem/uart `cg16 rc17` 两行，文字与数据一致。
- **生成代码真派生**：`recompute_reset_stats()` 由 `recompute_stats()` 调用（`run()` L620、`--from-json` L891），报告数字全部由 `%d` 格式化 `results.reset`，无写死值。
- **R2**：完成区「修改文件」已含 `tests/data/cfx/README.md`（报告入口 2 行），与 `git status` 一致。
- **观察 1 已修**：`FORCE_STEP3_FAIL=1 bash <运行期证据目录>/run.sh` → `rc=1`，日志 `FAIL results-fatal-diffs guard: three-way-probe 失败，拒绝读取旧 results.json`，且不再执行 recompute/summary 两步（guard 日志已留档）。
- **观察 2 已修**：`ACCEPTED_DIFFS` 的 hmon/ptw 收窄到 `cg0-2 × rc{0,1,2,3,14,15}`、`cg3 rc12`，jmon 保留 cfx 级并加「局限」注释；收窄后仍 `accepted=477 fatal=0`。
- **复跑 A（复用）**：`REUSE_RESULTS=1 bash <运行期证据目录>/run.sh` → `rc=0` / `EVIDENCE: PASS`，日志写明 `reason=仅改统计/分类/日志（引擎产物与矩阵未变） results_md5=35e76cb0… matrix_md5=69460aa0…`；`recompute` `fatal=0 accepted=477`；注入 A rc=2、注入 B rc=1；`matrix-unchanged` PASS。
- **复跑 B（全量，本 reviewer 自跑）**：`bash <运行期证据目录>/run.sh` → `rc=0` / `EVIDENCE: PASS`，`run_probe: PASS diffs=477 accepted=477 fatal=0 record_divergence=0`，10 项检查全 PASS（08:45–08:59 完成）。
- **报告 md5 两次一致**：连续两次 `--from-json` 重出、交付件 `three-way-report.md`、`run/report.md` 四者 md5 全为 `6939903cadfd11848c57a7a6d95cc444`。
- **回归（R1 曾误删标注循环）**：`run()` L589 直调 `annotate_accepted`、L620 `recompute_stats` 内 L685 再调一次（幂等：未命中即 `pop(accepted)`），`--from-json` L891 经 `recompute_stats` 同路；实测全量与 `--from-json` 均 `accepted=477 fatal=0`，重复 `--from-json` 不重复计数；477 条 `owner`/`ref` 无缺失。
- **范围/门控**：`git status -uall` 仍 7 条（任务书、矩阵 3 行、README 2 行、3 个新增），无 spec/契约/引擎/内核/Makefile 改动、无新提交；矩阵 md5 `69460aa0…` 全程不变；`check_cfx_coverage` rc=0、`gen_probe --self-check` rc=0、`check-knowledge-refs`（本记录写入后复跑）rc=0。
- **观察（不阻断）**：`REUSE_RESULTS=1` 只校验 `matrix_md5`、不校验 `rows.*` 是否含新字段 `reset/points`——我用返工前 schema 的 JSON 实测会静默产出「可断言 0 行 / 非数值 665」的错误报告；当前交付 JSON 已是新 schema，建议补一行字段存在性校验。
- **判决：Accepted**。

#### 第 2 轮补验（schema guard）
- **schema 校验可达**：正常 `results.json` → `--check-results` rc=0（`PASS (results-schema)`）；临时副本删 `rows.R0001.reset` 或 `rows.R0001.points` → `--check-results` 与 `--from-json` 均 rc=2，文案 `results.json 为旧 schema（缺 R0001.reset / R0001.points），需重跑探针`，且不写出 JSON/报告（fail-closed）。
- **REUSE 拒绝旧 schema**：`EVID_OVERRIDE=<临时证据目录> REUSE_RESULTS=1 bash <运行期证据目录>/run.sh`（副本矩阵 md5 同、仅删 `reset`）→ `rc=1`、`EVIDENCE: FAIL`，日志 `FAIL three-way-probe REUSE_RESULTS=1 的 results.json schema/矩阵 md5 不符` + `schema_rc=2` + 上述文案，并走 guard `拒绝读取旧 results.json`；真实证据目录的 `results.json`/`report.md`/`run.sh.log` 三件 `md5sum -c` 全 OK，未被触碰。
- **recompute 失败也 guard**：`--from-json` 先 `validate_results_schema`（缺字段 ⇒ rc=2），`run.sh` 按 `RECOMPUTE_RC` 判 `拒绝汇总旧 results.json` 并置 `FAIL=1`（代码路径逐行核对）。
- **终态一致性**：当前 `results.json` md5 = `9b07ab0853576bf5ec069572bd8478e1`（与 engineer 报值一致）；我用 `--from-json` 输出到临时目录（未覆盖交付报告）→ `rc=0`、`diffs=477 accepted=477 fatal=0 record_divergence=0`、`matrix_md5=69460aa0…`、owner/ref 0 缺失；我自写的独立重算 `INDEP_MATCH: True`（665 / 可断言 432 行 = 435 点 / n/a 233 = 112+93+2+26，Vast 570-374、Tiny 95-58）；重出报告 md5 = `6939903cadfd11848c57a7a6d95cc444` = 交付件 = `run/report.md`，且 `--from-json` 重写与原件逐字节相同。
- **md5 归因更正（文档级，不阻断）**：`35e76cb0… → 9b07ab08…` 不是“迟到的 REUSE 重写”——实测 `--from-json` 复用重写字节不变，该变化来自我第 2 轮的全量 `run.sh`（08:45–08:59，已记于第 2 轮记录）；数值本身与 engineer 报的一致。
- **范围/门控**：`git status -uall` 仍 7 条（含任务书），无 spec/契约/引擎/内核/Makefile 改动、无新提交；`check-knowledge-refs`（本记录写入后复跑）rc=0。
- **判决：维持 Accepted**。
