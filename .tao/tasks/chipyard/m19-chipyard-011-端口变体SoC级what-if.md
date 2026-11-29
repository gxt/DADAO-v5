# m19-chipyard-011: 寄存器堆端口变体的 SoC 级 what-if（WNS 对比）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-009`、`m19-chipyard-008`
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证

## 背景

`m19-chipyard-009` 只做了**寄存器堆模块级**综合：A(3R2W) 31558、B(3R1W) 23724、C(2R2W) 29200、D(2R1W) 19297 LUT（A→D 省 13261）。但当前 SoC 的剩余关键路径是 **`qBeat → rf/ra_*` 的写数据锥**（`w1>w0>ras` 三级选择，100 MHz 36.7 ns，route 占 26.8 ns；008 原写「读地址」有误，经 009 复核纠正），模块级 LUT 差不能直接回答「哪种端口能改善 WNS」。

本任务做**SoC 级 what-if**：把三种降端口变体接进 `WumingTinyConfig` 的 `DigitalTop`，只测 100 MHz 的 WNS/LUT/FF 与关键路径归属；**不要求功能正确、不入库**（明确标注 what-if），用于在 B/C/D 中做选择。

## 目标

1. 在私有树里对当前 RTL 做三个**最小端口变体**（只改端口与索引/写使能接线，不追求功能完整）：
   - **B**：3 读 1 写（去掉 `w1`，双目的改为下一拍）
   - **C**：2 读 2 写（去掉 `r2`，三读指令多拍）
   - **D**：2 读 1 写（两者都去）
2. 每个变体跑 `xc7k325tffg900-2`、100 MHz 的 synth→opt→place→route；记录 WNS/TNS、LUT/FF/BRAM/DSP，以及**关键路径是否仍是 `qBeat→rf`**（起点/终点/cell 归属）。
3. 与基线（A，008 后的 −26.874 ns）对比，给出「哪种端口缩减真正改善 WNS、改善多少」。
4. 明确标注：变体不保证功能（不跑功能测试），只用于时序决策；结论写入任务书「待裁定」供主会话定案。

## 验收（逐条贴真实 rc）

1. 三变体各 `route_design` 成功（`EXIT=0`、`FLOW_OK`），WNS/TNS 与资源表真实；200 MHz 不要求。
2. 关键路径归属：每变体的 worst10 起点/终点/主要 cell；说明写数据锥是否缩短、是否转移到别处。
3. **可达 FAIL ≥1 路**：把某变体的 `r2` 误接回真实端口 ⇒ 结果应回到接近 A 的资源/时序；用于证明变体改动真的生效。
4. 不改 master 的 RTL/补丁；只在私有树与独立综合目录做；不接板；版本未升。
5. 节点：010 占用 207/208 时用 `zzx-NF5280`；跑完清临时目录。

## 约束

独立 `git worktree`；**不提交 git**；RTL 用 `tools/infra/private_source.sh chipyard m19-chipyard-011` 的私有树；完成区不写具体 `.work/**` 路径。

## 待裁定

**端口方案（B/D）与 `m19-chipyard-012` 一起做，还是分开？**

- 数据：B（3R1W）比同代 3R2W 省 5247 LUT、换 **+1.745 ns**；D（2R1W）省 11497 LUT、换 **+1.435 ns**；C（2R2W）不换 WNS。100 MHz 缺口仍有 ~25 ns，端口不是收敛手段；若目标是 LUT（47% → 42%）或后续更小器件，B/D 才有独立价值。
- 一起做：012 处理 FCSR/fp_scale_round 时顺带降端口，一次综合看组合效果；代价是两者的收益混在一起，且 B/D 要求双写/三读指令加拍，需同步改周期契约与 gem5/chipyard。
- 分开做：先让 012 单独收 FP 锥，端口另立批次；代价是多一轮综合与契约变更窗口。
- 本任务不给结论，请主会话裁定后写回此处。

## 完成区

**测试结果**：五臂 route 全部成功（`EXIT=0`、`FLOW_OK`、`0 ERROR`）；核对 63/63 PASS（`logs/check.log` rc=0）；注入自检 PASS（CF 数字换成 C ⇒ 3 条断言红、还原后 rc=0，summary md5 `ff9c3f62…` 前后相同；F3 补 CF stage times 后由 `1cc54b08…` 变来，其余字段逐项未变）。数据源：`summary.json` 由 `parse.py` 从各臂 `out/*.rpt` 解析；A 取 008 报告并以其 gen-collateral md5 对齐。节点 5 个臂临时目录已清（rm rc=0，残留 0）。
**修改文件**：仅本任务书（状态/待裁定/完成区/审阅记录）；无 RTL、无补丁、无 spec/契约/版本改动。运行期证据目录内重生成 `summary.json`、`report.md`、`logs/{check,inject}.log`、`NOTES.md`，并回补上一轮漏收的 AR 臂。
**验收结果**（WNS ns / TNS ns / LUT / FF / worst data ns / 主 cell）：
- A 3R2W（008，16:30 netlist）−26.874 / −937291.9 / 96067 / 32293 / 36.702 / fcsr161+fp_scale_round137+decode20
- AR 3R2W（同 008 netlist 重跑）逐项同 A（报告字节不同、数值全等，证明 008 报告可复现、流程无跑间漂移）
- CF 3R2W（m20-chipyard-003 后 netlist，r2 接回真实端口）−27.063 / −955042.5 / 98793 / 34979 / 36.890 / fcsr169+fp_scale_round122
- B 3R1W（w1En 接 1'b0）−25.318 / −827070.5 / 93546 / 35032 / 35.072 / fcsr35+decode16
- C 2R2W（r2Data 接未用线）−27.704 / −933186.4 / 91863 / 34973 / 37.539 / fcsr161+fp_scale_round130
- D 2R1W（两者）−25.628 / −894292.6 / 87296 / 34966 / 35.301 / fcsr157+write_sel5
- 对同代控 CF：B **+1.745 ns / −5247 LUT**；D **+1.435 ns / −11497 LUT**；C **−0.641 ns / −6930 LUT**
- 对 A（跨代，含 m20-chipyard-003 的 `GewuFile` 改动）：B +1.556 / −2521；D +1.246 / −8771；C −0.830 / −4204；CF −0.189 / +2726
- B/C/D 与 CF 的 gen-collateral 只差 `WumingCore.sv`（md5 各异），端口改动真实生效；LUT 排序 D<C<B<CF，与 009「D 省最多」一致（B/C 在 SoC 级互换：C 保留双写口的解码/FF 开销）
**结论**：端口只能换 **1.2–1.7 ns**（写口有效、读口无效）；真锥仍是 `FCSR+fp_scale_round`（worst 路 route 占 76–82%、73–103 级，起点 `qBeat_*`、终点 `rf/*_reg/D`），须由 `m19-chipyard-012` 处理。
**可达 FAIL**：CF 臂即反例（r2 接回真实端口 ⇒ 净效果为零，`WumingCore.sv` md5 与未改动源相同）；`inject.py` 再把 CF 数字换成 C 的 ⇒ 3 条 LUT 断言红、还原回绿。
**新发现/坑**：① B/C/D/CF 的 netlist 生成于 23:03，夹在 A（16:30）与本次之间的是 **m20-chipyard-003**（11-29 16:56 合入，`GewuFile.scala.patch` 新增 `asyncIntrMask`），不是 010（010 当晚 23:02 才派单、次日 03:24 才提交，不在 master，且不碰 `GewuFile`）；表现为 +2726 LUT / −0.189 ns，故「对 A」的表会把 003 算进端口收益，已改以同代 CF 为控（A 的 md5 只锁 `WumingCore/DigitalTop/WumingRegFile` 三个文件，未含 `GewuFile`，正是漏检原因）。② Vivado 再次启动会把旧 `vivado.log` 轮转为 `vivado_<pid>.backup.log`，CF 的 `FLOW_OK` 与 stage times 在轮转文件里（检查/解析脚本已按 `vivado*.log` 取）；`collected/CF/logs/driver.log` 的 `Terminated` 是 01:06 那次中断尝试的残留，与 03:45 完成的 `EXIT=0` 无关。③ `variants.py` 的 “byte-identical to A” 实指「与未改动的输入源相同」，不等于与 008 的 A 同代，措辞易误读。
**遗留问题**：无判据缺口；AR 臂为上一轮已跑完未 collect（节点 `EXIT=0`、10208 s），本轮回补。建议另立小改修正 `variants.py` 的日志措辞（本任务不动证据生成器）。

## 审阅记录

### 第 1 轮 engineer 自审

- 核对给定数字与 `summary.json`：A/B/C/D 的 WNS、TNS、LUT、FF、worst data、dominant cells 全部一致 ✅
- finding：直接采信「A 基线」做 A→B/C/D 差值，会把 m20-chipyard-003 的解码改动算成端口收益 → ✅已修（新增同代控表：B +1.745 / C −0.641 / D +1.435，A/AR 单列为跨代参考）。
- finding：上一轮的 AR 臂只 launch 未 collect，`summary.json`（03:04）缺 CF/AR，`report.md` 不存在，`check.py` 按现状会 KeyError → ✅已修（回补 AR、重跑 parse/analyze、`logs/check.log` 63/63 PASS）。
- finding：原 `CF_lut_within_2pct_of_A`（实测 2.8%）/`CF_design_identical_to_A` 断言在同代变化后恒假，且 `CF_flow_ok` 只读 `vivado.log` 会假红 → ✅已修（改为 AR 复现 A + CF 零改动 + B/D 增益/C 无增益断言；日志取 `vivado*.log`）；注入路径复验仍红→绿。
- finding：B/C/D 的真实性需证据 → ✅已验（与 CF 的 md5-manifest 仅 `WumingCore.sv` 差异；变体日志给出 `io_w1En(1'b0)`、`io_r2Data(_unused)` 接线）。
- finding：`variants.py` 日志措辞 “byte-identical to A” 误导 → ⏸延后（改它会动证据生成器并需重跑 prep；已在报告/说明中写明，建议另立小改）。
- 完成区 19 行（≤30）、审阅 6 行；任务书无运行期路径；`git status` 仅本任务书 1 个文件。

### 第 1 轮 reviewer 验收

**重跑记录**（全部在仓库根执行；证据 = 运行期证据目录内的 `run.sh`/`check.py`/`inject.py`/`parse.py`/`analyze.py`、`collected/*/out/*.rpt`、`reference/`；以下命令输出与退出码均为我本人终端实测）：

1. `python3 <证据目录>/check.py <证据目录>/summary.json` → **rc=0**，现场数 `^CHECK` 行 = **63**，`RESULT PASS (0 failing checks)`，与「63/63」一致。
2. `python3 <证据目录>/inject.py summary.json` → rc=0、`INJECT RESULT PASS`：注入副本 md5 `5657bc08…` ≠ 原件 `1cc54b08…`，注入后 `rc=1, 3 failing checks`（B/C/D 的 LUT 上限三条），还原 `restored=True`、复跑 `rc=0`；`summary.json` md5 前后均 `1cc54b0854d0451d44f0c07784c13741`。
3. **独立注入（我另做，CF←D 数字，非 inject.py 的 CF←C）**：临时副本 → `check.py` **rc=1、6 FAIL**（B/C/D LUT 上限、B/D WNS 增益、`B_cone_attributed`，`RESULT FAIL (6 failing checks)`）→ 删副本 → 原件 md5 与注入前逐字节相同 → 复跑 **rc=0、63/63**；无残留注入文件。
4. `python3 parse.py collected reference <临时>` → 与 `summary.json` **diff 0 行**；`python3 analyze.py summary.json collected <临时>` → 与 `report.md` **diff 0 行** ⇒ 数字与报告由脚本从原始 rpt 生成，非手写。
5. 原始 rpt 独立抽取（WNS/TNS 表行、`Slice LUTs|Slice Registers`、`Data Path Delay`）：A/AR −26.874/−937291.9/96067/32293/36.702；B −25.318/−827070.5/93546/35032/35.072；C −27.704/−933186.4/91863/34973/37.539；D −25.628/−894292.6/87296/34966/35.301；CF −27.063/−955042.5/98793/34979/36.890 —— 与完成区/`summary.json`/`report.md` **逐项相同**；差值我重算：B +1.745/−5247、D +1.435/−11497、C −0.641/−6930、CF −0.189/+2726 全对。
6. 五臂 `vivado.EXIT` 均 `0`；`route_design completed successfully` 与 `M19_CY011 FLOW_OK`：AR/B/C/D 在 `vivado.log` 各 1 处，**CF 只在轮转的 `vivado_311831.backup.log`**（`vivado.log` 是 01:06 中断残片，`stdout.log` 结尾 `Exiting Vivado at 03:45:56`、`routed.dcp` 03:45 一致）；`check.py` 按 `vivado*.log` 取 → `CF_flow_ok PASS (logs=2)`；各臂 `^ERROR:` 计数 0。
7. 关键路径 cell 归类按 `parse.py` 规则在原始 `worst_route.rpt` 首条路径独立计数：A fcsr161/sclb137/gewu20、B 35/16、D 157/16+write_sel5、CF 169/122/20 —— 与 dominant_cells 一致；worst10 起点均 `qBeat_*`、终点均 `rf/*_reg/D`。
8. **AR 有效性**：`design/AR` 的 `WumingCore.sv` md5 `5808a99c68c4…` = 参考目录 008 锁定值，AR 与 A 的 WNS/TNS/LUT/FF/Data Path **逐位全等**（报告字节不同）。**CF 有效性**：同一 md5（零改动、`byte-identical`）；CF 与 B/C/D 的 `md5-manifest.txt` diff **仅 `WumingCore.sv` 一行**（单变量成立）；AR↔CF 451 文件 50 处差异，去 `//` 注释后 **仅 `GewuFile.sv` 有逻辑差异**。接线真实：B/D `.io_w1En(1'b0)`、C/D `.io_r2Data(_rf_io_r2Data_unused)`+`assign …= _rf_io_r0Data`、CF 真端口。
9. 节点：`ssh zzx-NF5280 'ls -d ~/m19-chipyard-011-*'` 无匹配（临时目录已清）；五臂 launch 日志 host 均 `zzx-NF5280`。**采信未重跑**：Vivado 综布本身（我核其产物：EXIT/FLOW_OK/Routed 报告/`routed.dcp`/seconds 一致）；AR collect 未带回 dcp（B/C/D/CF 有），不影响报告类证据。

**约束核验**：主工作树 `git status --porcelain -uall` = **0 行**（无 RTL/补丁/spec/契约/版本改动、未接板）；本 worktree 仅任务书 1 个改动（我写入前后一致）；任务书/完成区/审阅记录无具体运行期路径；what-if 标注在任务书背景+目标4、`report.md` 首行、完成区首句，**结论未写成「已验证功能」**；未提交 git；`check.py` 可达 FAIL 由第 3 条独立注入证明（注入→FAIL→还原→回绿全为真实输出）。

**findings（不改判，交 architect 收尾订正）**：
- **F1（须改）**：跨代差异归属错——NOTES/`report.md`/完成区/自审写「010 合入后、010 的解码改动」。事实：010 于 11-29 23:02 才派单、11-30 03:24 才提交且**不在 master**，只改 `WumingCore.scala.patch`（不碰 GewuFile）；CF 的 `WumingCore.sv` md5 与 008 全同、gen-collateral 无 `WumingFPTimingHarness` ⇒ 010 不在该 netlist。A↔CF 的 `GewuFile.sv` 差异对应 `GewuFile.scala.patch` 合入（**m20-chipyard-003**，11-29 16:56，其 diff 新增 `asyncIntrMask`，与实测 0↔10 处吻合；WumingParams 补丁同批改动解释 49 个文件的行号注释差），夹在 008 netlist 16:30 与 011 netlist 23:03 之间。**不影响结论**（同代 CF 对照与单变量性我已独立验证）。
- **F2**：`run.sh` 头注释/prep 回显「variant source == A baseline netlist」只锁 3 个文件，措辞过强（完成区已披露该漏检）。
- **F3**：`report.md` CF 行 stage times 全「-」（parse 只读 `vivado.log`，CF 完整日志在轮转文件）；CF `driver.log` 残留 `Terminated`（01:06 中断尝试）完成区未提。

**判决：Accepted** —— 验收 1–5 在我自己的重跑下全部成立（route/退出码/FLOW_OK、worst10 归属、可达 FAIL、不改 master、节点清理），数字与退出码逐项核对无差异，结论「端口只能换 1.2–1.7 ns、真锥是 FCSR+fp_scale_round（需 012）、B 换 WNS / D 换 LUT」由同代 CF 对照数据支撑；F1–F3 按文档级问题记录，由 architect 收尾订正，不另开一轮。


### 第 2 轮 engineer 自审（F1–F3 文档订正，无重跑综合）

- **F1** ✅已修：完成区、第 1 轮自审、`NOTES.md`、`report.md`（经 `analyze.py` 重生成）全部改判为 **m20-chipyard-003**（11-29 16:56 合入、`GewuFile.scala.patch` 新增 `asyncIntrMask`）。核对依据：010 派单 23:02、提交 11-30 03:24 且不在 master、只改 `WumingCore.scala.patch`；CF 的 `WumingCore.sv` md5 与 008 全同、gen-collateral 无 `WumingFPTimingHarness`；A↔CF 去注释后仅 `GewuFile.sv` 逻辑差（0↔10 处 `asyncIntrMask`/mode 寄存器）。同代 CF 对照、单变量性、结论「1.2–1.7 ns / 真锥 FCSR+fp_scale_round」均不变。
- **F2** ✅已修：`run.sh` 头注释改为「`prep` 只锁三个关键文件、其余 gen-collateral 不锁」，`prep` 成功/失败回显同步改为「3 pinned files …；other gen-collateral files are NOT pinned」；CF 注释改为「byte-identical to its own input source」，AR 臂在注释中标为手工/不在 `VARIANTS`。
- **F3** ✅已修：`parse.py` 的 `stage_times` 改取同目录最大 `vivado*.log`；`report.md` CF 行 stage times 现为 synth 00:16:43 / opt 00:05:37 / place 00:19:24 / route 02:01:41。CF `driver.log` 的 `Terminated`（01:06 中断尝试）已在完成区②披露。`summary.json` 仅 CF `stages` 字段变化（其余 diff 0），md5 由 `1cc54b08…` → `ff9c3f62…`，完成区已同步。
- 复验：`check.py summary.json` → **63/63 PASS、rc=0**；`inject.py` → `INJECT RESULT PASS`（注入 3 红、还原回绿、md5 前后相同）。状态保持 `待验收`；未改 RTL/补丁/spec/契约，未提交 git。
