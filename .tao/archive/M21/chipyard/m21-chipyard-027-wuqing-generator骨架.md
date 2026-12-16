# m21-chipyard-027: wuqing generator 骨架 + 参数面 + 空流水线 elaborate

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-024`（wuqing 规格 `docs/core-wuqing-microarch.md`，已验证）；`ADR-0069`（D1–D5 Accepted）
**可并行分片**：否（`dadao-wuqing` generator 单写者；是后续 028–032 的基底）
**预估**：8–12 h（粗估；骨架+参数+空级寄存器 3–4 h，Verilator harness 仿真通路（wuming LoadMem/Semi 复用、sim 构建与空载 `+loadmem`/`+semiout` 跑通）与三阶段证据/注入约 4–6 h，无同类基线取整）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景

`docs/core-wuqing-microarch.md`（`m21-chipyard-024` 产出）已冻结：§1.2 流水线骨架（F1/F2/IBuf/ID/EX/MEM/WB 7 个级寄存器点）、§1.3 参数表、§3 差异清单 W1–W13。本件只搭**空骨架**：新建 `dadao-wuqing` generator、参数面、`WuqingTinyConfig`、空级寄存器 + 级间总线，让 `elaborate`/verilog 生成先通过。参考 `dadao-wuming` 的 generator/config 形态（`components/chipyard/patches/generators/dadao-wuming/**`、`generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch` 的 `WumingTinyConfig`），**只结构参考、不复制代码**。

## 范围

1. 新建 **`generators/dadao-wuqing/`**（in-tree 补丁树；根 `build.sbt` 为准，generator 内 `build.sbt` 只作文档；sbt 项目名 `wuqing`、scala 包 `wuqing`），`build.sbt` 依 `rocketchip` + `gewu`（`ADR-0053` D2 单向依赖）+ `wuming`（T2a：只读复用 `WumingLoadMem`/`WumingSemi`，不复制核代码）。
2. **参数面 `WuqingParams`**：按 §1.3 初值——`issueWidth=1`、`bpEnable=false`、`fetchBeats=8`、`beatBytes=8`、`sramLatency=4`、`xbarLatency=4`、`wbqDepth=4`、`rasDepth=63`、`mulLatency=9`、`divLatency=67`、`fpDivLatency=(32,61)`、`fmaLatency=13`、`cfxLatency=3`、`ldLatency=8`；§6.2 第二拍占位 `idSecondCycle=0`/`wbSecondCycle=0`；§7 同源项占位 `stages=7`、`earlyMemIssue=false`、`redirectPenalty=4`、`wbToIdBypass=1`、`memToExBypass=false`、`blockModel=(1,5,2)`。
3. **空流水线 `WuqingCore`**：F1/F2/IBuf/ID/EX/MEM/WB 七个空级寄存器（`f1_ip`/`f2_inst`/`ib_head_*`/`id2ex_*`/`ex2mem_*`/`mem2wb_*`/`wb_*`）+ 级间总线连通（无执行逻辑、无写口、无访存）；`GewuFile` 端口壳实例化（PC/flush 留核内）。
4. **`WuqingTinyConfig`**：同构 `WumingTinyConfig`（Tiny 几何 `contracts/machine.yaml`：8 KiB BootROM + 256 KiB SRAM + 8 KiB hmon；Gewu 接入）。
5. `elaborate`/verilog 生成通过。
6. **Verilator harness 仿真通路**（T2a）：`WuqingTinyConfig` 的 `+loadmem` 装载与 `+semiout` 退出通路跑通；空载镜像（单 8 B `PT_LOAD`）经 `WumingLoadMem` 写入并回读校验，核在装载完成后 cease，仿真 rc=0、`+semiout` 文件建立。

## 接口规范

- 输入：`docs/core-wuqing-microarch.md` §1.2/§1.3、`ADR-0053`（Gewu IO）、`ADR-0069` D2/D3、wuming generator/config 形态。
- 输出：`generators/dadao-wuqing/build.sbt.patch`、`generators/dadao-wuqing/src/main/scala/wuqing/WuqingParams.scala.patch`、`.../WuqingCore.scala.patch`、`.../WuqingTile.scala.patch` + `build.sbt.patch` 增 `wuqing` 项目 + `DadaoConfigs.scala.patch` 增 `WuqingTinyConfig`。
- 约束：只结构参考 Rocket/wuming，不复制代码；不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. sbt 编译通过；`WuqingTinyConfig` `elaborate` + verilog 生成 **rc=0**（无时序违规、无 unresolved）。
2. 参数面与 §1.3/§7 逐项一致（现场 dump：`issueWidth=1`、`bpEnable=false`、`stages=7`、`blockModel=1/5/2`、延迟/beat 各值、`useVM=false`/`useCache=false`）。
3. 空流水线 7 个级寄存器 + 级间总线存在且连通（elaborate 后命名检查）；反向断言：无执行单元实例、`imem`/`dmem`/`semi` 请求恒 0（防止骨架阶段误写执行逻辑）。
4. `simulator-chipyard.harness-WuqingTinyConfig` 构建 **rc=0**；空载镜像 `+loadmem` 装载（3/3 word 回读一致）+ `+semiout` 退出通路 rc=0、`+semiout` 文件建立。
5. **注入**：把参数改错（如 `issueWidth=2` 或 `sramLatency=5`）⇒ 参数断言 FAIL；`cp`+md5 还原 ⇒ 回绿。验收断言固化为运行期证据目录 `run.sh`（现场计数、主工作树拒绝 rc=2、注入段独立 phase 目录）。

## 约束

只改 `components/chipyard/{patches/**,series,changelog.md}`（`generators/dadao-wuqing/**` + `build.sbt.patch` + `DadaoConfigs.scala.patch`）（+ 本任务书）；私有 chipyard 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：参数表第二拍开关——按建议实现（占位、初值 0），见范围 2。
- **T2/T2a**（计划级 reviewer 裁定）：仿真通路复用 `wuqing -> wuming` 的 `WumingLoadMem`/`WumingSemi`（只读，不复制核代码），已实现；无依赖环。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 总 rc=0（默认/还原/仿真段 111 PASS / 0 FAIL；注入段仅 `issueWidth` 断言 FAIL，为预期）：注入 `issueWidth=2` ⇒ 仅参数断言 FAIL（elaborate 仍 rc=0），`cp`+md5 还原后全绿；主工作树调用 rc=2。
**修改文件**：`components/chipyard/patches/build.sbt.patch`、`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`components/chipyard/patches/generators/dadao-wuqing/{build.sbt,src/main/scala/wuqing/WuqingParams,WuqingCore,WuqingTile}.scala.patch`（4 份）、`components/chipyard/series`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
- `make verilog CONFIG=WuqingTinyConfig` rc=0；dump：`stages=7 issueWidth=1 bpEnable=false fetchBeats=8 beatBytes=8 sramLatency=4 xbarLatency=4 wbqDepth=4 rasDepth=63 mulLatency=9 divLatency=67 fpDivLatency=32/61 fmaLatency=13 cfxLatency=3 ldLatency=8 blockModel=1/5/2 earlyMemIssue=false redirectPenalty=4 wbToIdBypass=1 memToExBypass=false idSecondCycle=0 wbSecondCycle=0 useVM=false useCache=false`；Gewu `cfx=3,63 monitor=0 runModeReset=3 runCfxReset=63`。
- 结构：`f1_ip f1_valid f2_ip f2_inst ib_head_* id2ex_* ex2mem_* mem2wb_* wb_*` 七级寄存器 + `GewuFile` 实例；反向断言无执行单元实例、`imem/dmem/semi` 请求恒 0。
- 仿真：`simulator-chipyard.harness-WuqingTinyConfig` 构建 rc=0；空载 8 B `PT_LOAD` 镜像 `+loadmem` 装载 3/3 word 回读一致、`+semiout` 建立（`console=+semiout file`）、仿真 rc=0（cease→`$finish`）。
- 补丁：`make_patch` 6 written / 34 unchanged，重跑 0 written / 40 unchanged；私有树 `apply_series` rc=0（base+1，含 4 份 wuqing 补丁）；`check-component-changelog`/`check-knowledge-refs` PASS、`check-tasks` rc=0。
**新发现/坑**：`dontTouch(io)`（rocket-chip `DontTouch` mixin）必须显式加在 `WuqingCore`，否则未用端口被 firtool 裁掉（Gewu/TL 端口壳消失、反向断言与结构检查失效）；`WumingLoadMem` 要求至少 1 个非空 `PT_LOAD`，Tiny 还校验 `e_machine=0x0DA0`/`e_flags=1`；qemu 式 `+semiout` 文件在 DPI `init` 即建立，空载也可见。
**遗留问题**：`check-patch-tree` ⑥ 红仅因共享树未重放本分支补丁（任务分支常态，合并侧 `replay_source` 后复核；①–⑤ 无结构问题）；骨架 cease=`bootEnable` 为占位，028 前端落地后替换为真实 retire/exception cease。预估 8–12 h 依据：骨架+参数 3–4 h、仿真通路与三阶段证据 4–6 h，无同类基线取整。

## 审阅记录

#### 第 1 轮 engineer 自审（返工，计划级 reviewer 意见）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 约束/范围补 series+changelog | ✅已修 | 约束改 `components/chipyard/{patches/**,series,changelog.md}`；`make_patch` 重写 series（37–40 行 4 份 wuqing）；changelog 增条目 | `check-component-changelog` PASS；`apply_series` 私有树 rc=0 |
| P0 仿真通路（T2a） | ✅已修 | `wuqing.build.sbt` 增 `dependsOn wuming`；Tile 实例化 `WumingLoadMem`/`WumingSemi`；核加 semi 端口、装载后 cease | sim 构建 rc=0；空载 `+loadmem` 3/3 回读、`+semiout` 建立、rc=0 |
| §7 同源参数 | ✅已修 | `stages=7`、`blockModel=(1,5,2)` 新增；`earlyMemIssue/redirectPenalty/wbToIdBypass/memToExBypass` 落参数并 dump | default/restore dump 逐项 PASS；注入段仅 issueWidth FAIL |
| run.sh 固化 + 反向断言 | ✅已修 | 证据目录 `run.sh`（四 phase、主工作树 rc=2、注入/还原）；增「无执行单元 + 三类请求恒 0」反向断言 | `run.sh` FAIL=0；主工作树调用 rc=2 |
| 预估 4–6 h → 8–12 h | ✅已修 | 预估行更新并写粗估依据 | 完成区记录依据 |
| 输出路径带 `.patch` | ✅已修 | 接口规范输出逐文件 `.patch` | make_patch 产物与 series 一致 |

判决：6 条 finding 全部 ✅已修，无未修项；状态与「待验收」对账一致。

#### 第 1 轮 reviewer 验收

**重跑记录**（命令均在任务 worktree 仓库根执行；下列为 reviewer 本机真实输出）
1. 运行期证据目录内 `run.sh`：`EXIT=0`、`=== summary: pass=111 fail=0 ===`；全文 `^FAIL` 仅 1 行＝注入段 `FAIL: param issueWidth (expected=1 actual=2)`。default/inject/restore 三相 `elaborate.EXIT=0`、`%Error` 0，dump `issueWidth` = 1/2/1。
2. 主工作树执行同一 `run.sh`：`rc=2`、`run.sh: refusing to run in the main worktree`。
3. **独立注入**（reviewer 改被测产物，非脚本自带段）：`sramLatency 4→5`（md5 `eac3d7ba…`→`b6d765ba…`）⇒ 重跑同脚本 `EXIT=1`、`FAIL: param sramLatency (expected=4 actual=5)`（default/inject/restore 三处）、`summary: pass=109 fail=2`；`cp`+md5 还原（回 `eac3d7ba…`）再跑 ⇒ `EXIT=0`、`pass=111 fail=0`。
4. 仿真段：`[WumingLoadMem] verify: 3/3 word(s) byte-identical`、`console=+semiout file`、`Verilog $finish`；harness 二进制 mtime 为本轮重建（非沿用旧产物）。
5. 门控：`check-knowledge-refs`/`check-tasks`/`check-component-changelog`/`check-index-blobs`（373 new-file OK）均 rc=0；`check-patch-tree`（`DADAO_SOURCE_ROOT` 指运行期私有 chipyard 树）rc=0「504 patches OK」；默认共享树同门控 rc=2「12 problem(s)」＝⑥6+⑨6，读 `check_patch_tree.py` 证实根因＝共享树未重放本分支补丁＋HEAD 未提交（④「对 base 干净应用」通过）。
6. `make_patch --dry-run --source <运行期私有树>` rc=0、`would write` 40 条；`patches/` 全部 `.patch` 与 `series` 逐行 `diff` 无差异（40=40）。
7. `make check-milestones-fresh` rc=2（7 VIOLATION）：027–032 未入台账三表。**基线红**——6 件任务书由基线提交 `68b256542` 建立且台账无行，另 1 条 R1 是派单时未移「进行中」；台账不在本任务改动面（约束禁改）⇒ 转主会话补行，不计入本判决。

**约束核验**
- 改动面：`git status --porcelain -uall` 9 项与完成区「修改文件」逐项一致（5 改＋4 新）；`spec/`、`contracts/`、`.tao/contracts/` 0 改动；验收前后快照 md5 同为 `c55cd171…`（reviewer 未改仓库文件）。
- 参数面：与 `docs/core-wuqing-microarch.md` §1.3/§7 逐项一致（`stages=7 issueWidth=1 bpEnable=false fetchBeats=8 beatBytes=8 sramLatency=4 xbarLatency=4 wbqDepth=4 rasDepth=63 mul/div=9/67 fpDiv=32/61 fma=13 cfx=3 ld=8 blockModel=1/5/2 earlyMemIssue=false redirectPenalty=4 wbToIdBypass=1 memToExBypass=false id/wbSecondCycle=0 useVM/useCache=false`）；Gewu `cfx=3,63 monitor=0 runModeReset=3 runCfxReset=63`。
- 结构：生成 `WuqingCore.sv` 中七级寄存器与总线逐名命中（`f1_ip/f1_valid/f2_ip/f2_inst/ib_head_*/id2ex_*/ex2mem_*/mem2wb_*/wb_*`）；`GewuFile` 实例在核内、`io.redirect` 由核驱 PC/flush（ADR-0053 D3/D4）；反向断言真实：无 `Wuming{ALU,Decoder,RegFile,Mul,Div,FP*,Cache,Ptw}` 实例、`io_imem/dmem/semi_a_valid = 1'h0`。
- T2a：4 份 wuqing 补丁内无 `class/object Wuming` 定义，仅 `import wuming.common.{WumingLoadMem, WumingSemi, …}`；`wuqing dependsOn(rocketchip, gewu, wuming)`、`gewu dependsOn(rocketchip)` 单向无环，未复制核代码。
- 任务书：完成区实测 11 行（≤30）、自审 12 行（≤40）、全文无运行期目录/绝对路径；范围与约束已含 `series`＋`changelog.md`；`series` 新增 4 行与 4 份新补丁一致；changelog 增 027 条目。
- 边界：任务树 `.work`/`.dadao` 为主工作树软链；日志名 `<任务号>-<purpose>.log`；证据四相 `phase-default/inject/restore/sim` 目录互不复用（无注入复用默认段）；`JOBS=32`。

**判决**：验收标准 1–5 在 reviewer 自己的重跑下全部通过（111/111、注入→FAIL→`cp`+md5→回绿、独立注入同样 FAIL），约束无违反 ⇒ **Accepted**（架构师终审）。非阻断遗留 2 条：① 骨架 cease=`bootEnable` 占位，028 替换（任务书已记）；② 台账缺 027–032 行致 `check-milestones-fresh` 基线红，收尾前须主会话补行。
