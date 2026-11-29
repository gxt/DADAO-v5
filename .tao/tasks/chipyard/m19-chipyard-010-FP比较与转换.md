# m19-chipyard-010: FP 比较/最小最大/转换的时序处理

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-008`、`m19-fpga-001`
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：已验证

## 背景

`m19-chipyard-008` 之后，FP 加减/乘已切段（7 拍）、FMA 9 级（10 拍）；50/100 MHz 仍未达，剩余关键路径是寄存器堆读地址锥（由 `m19-chipyard-009` 评估）。FP 比较/最小最大/转换/分类仍是**单周期组合**实现，尚未测量，属下一档：按 DDLN `E005` 的判据（先按功能角色，倍数只作校核）决定切段还是多周期路径约束。

用户 2026-11-29：目标 **100 MHz**，50/100 两档并测，100 MHz WNS ≥ 0 为通过。

## 目标

1. **先测**：对 `WumingCompareRecFN`（`ftcmp/focmp/ftmin/ftmax` 等）、`INToRecFN`/`RecFNToIN`（整数↔浮点、舍入）、`classifyRecFN`、`sclb` 分别做独立综合，给出每条指令的单独延迟（寄存器到寄存器，含布线）。
2. **按角色分类处理**：
   - 比较/最小最大：若 >10 ns 且属 FP 主路径 ⇒ 切段（2–3 级）；若 <10 ns 则保留单拍。
   - 转换/分类：频率低、一次性 ⇒ 若超周期 ≤2× 用 MCP（配 `-setup/-hold`），≥3× 切段；若 <10 ns 保留。
   - 缩放 `sclb`：同转换类。
3. `WumingCore` 按需要增加等待状态（`sFpCmp`/`sFpCvt`）或 MCP 约束；写回在 `done` 拍，多周期不采样中断。
4. 周期实测并记录（`ftcmp/focmp/ftmin/ftmax`、转换族、`sclb`）；`ftdiv/fodiv`、add/sub/mul、fma 不回归。

## 验收（逐条贴真实 rc）

1. 单条指令延迟表（独立综合）：每条的实际延迟与是否进入 SoC 关键路径。
2. 功能等价：改前 RTL 钉 oracle；比较的 NaN/±0/无序、转换的舍入/溢出/NaN、min/max 的 NaN 语义逐值相等。
3. 周期 trace：新旧对比；未改动指令不回归。
4. **可达 FAIL ≥2 路**：① 某条切段少一级 ⇒ 周期断言红；② 转换舍入语义改错 ⇒ 功能断言红；均 `cp`+md5+`touch` 还原重建回绿。
5. 综合：50/100 MHz 两档并测；**100 MHz WNS ≥ 0** 若仍未达，给出剩余路径（预期转向寄存器堆读锥，由 009/后续处理）与缺口。
6. `check-patch-tree`（私有树）chipyard 段 0；`check-component-changelog` rc=0；`check-gem5-decode` 不回归。
7. 不改其它指令语义、不改 spec/契约（周期由主会话批量更新）、版本未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-010` 的私有树，共享树只读；综合派 `server207/208`、`zzx-NF5280`（两档并行），跑完清临时目录；完成区不写具体 `.work/**` 路径。

## 完成区

**测试结果**：`run.sh self` rc=0（两组 self-test PASS）；`run.sh static` rc=0（7 项：cvtW0=sFpCvt、execW0 排除 cvtOp、EXEC 进 sFpCvt、sFpCvt 不采样 `gewu.io.intr`/`intrAck`、末拍 `finish`、MCP setup/hold 均在）；`run.sh func` rc=0：`check_fpcvt` **31856 PASS/0 FAIL**（30 类 × 结构特殊值对 × 4 舍入方向 = **212 个镜像**；独立模型 `idl/tools/idl_fp.py` + **改前 RTL** `fpcvt_oracle.json`（sim md5 `b8da4eb9…`，pin 树 `sFpCvt` 计数 0）逐槽，新树 md5 `844d2981…`）；`run.sh cyc` rc=0：转换/`ftrnd`/`ftsclb` **22 条 1→2 拍**（实测），`ftcls/focls` **2**、比较/最小最大 **1**；`run.sh regress` rc=0：arith **11237**、fma **630**、008 周期 `add=1,foadd=7,fodiv=57,fofma=10,fomul=7,fosub=7,ftadd=7,ftdiv=28,ftfma=10,ftmul=7,ftsub=7` 均不回归。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingCore.scala.patch,WumingFPTimingHarness.scala.patch}`、`components/chipyard/series`、`components/chipyard/changelog.md`；新增 `tools/chipyard/fpcvt/{gen_fpcvt_probe.py,check_fpcvt.py,check_cycles.py,fpcvt_oracle.json,cycles_expect.json,cycles_design.json}`；本任务书。证据脚本为运行期证据目录内 `run.sh`/`inject.sh`。
**验收结果**：① **每单元延迟**（10 ns、routed，pin↔out 寄存器）：cmp ft/fo 3.40/4.95、min ft/fo 4.77/6.20、`WumingFPArith` 体 6.72、classify 5.63、I2F 6.21/10.34/4.84/8.10、F2I 7.58/7.99/9.11/9.35、F2F 12.52/14.48、`FpScale` 16.14/17.71、**`FPConvert` 15.10**、**`FpMisc` 18.49** ⇒ 比较/最小最大/分类 **<10 保留单拍**，转换族 0.48–1.85× ⇒ **2 拍 MCP**（`sFpCvt` + `set_multicycle_path 2/1`）。② **综合**（Vivado 2025.1、`xc7k325tffg900-2`、runtimeoptimized、DPI stub、207/208 并行）：50 MHz（server207，首跑）WNS **−16.119 ns**（TNS −404506.719；008 −16.885 ⇒ 改善 0.766）；100 MHz **干净复跑**（server208 `~/m19-chipyard-010-100b`，2026-11-30 04:13 起，`vivado.EXIT=0`、`seconds=11473`，`stdout.log` 末尾 `route_design completed successfully` + `M19_CHIPYARD010 FLOW_OK freq=100` + `Exiting Vivado`，`out/routed.dcp`/`timing_route.rpt`/`util_route.rpt` 齐）WNS **−25.059 ns**（TNS **−895422.438**、Design State Routed），与旧值相同——同一 payload/seed 的 `runtimeoptimized` 流程复现同一布局布线；LUT 97972、FF 35140、BRAM36 192、DSP 74。**披露旧 100 MHz 目录**：其 `out/` 三份报告生成于 02:53 且与本次一致，但 `logs/stdout.log` 在 02:30 被 01:35:54 启的第二个同任务实例截断（无 `FLOW_OK`/`Exiting`，`vivado.EXIT=0` 无法归因）；该实例已由 reviewer `pkill -9`，旧目录保留为 `collected/100-stale/`（含 `WHY.md`），`collected/100` 只放本次干净结果。**100 MHz 判据未达**：top-100 全为 `qHead/qBeat → rf`（worst 34.785 ns、90 级、逻辑 7.615/布线 27.170）；最坏一条经 `fpMisc/rndFo` 的被 `opt_design` 内联到 `rf/fcsr` 的副本（2 拍窗未覆盖）——单元本体 2 拍窗内可通过：50 MHz 经 fpMisc 的最坏路径 slack **+0.055**，删 MCP 后 **−19.945**（可观测性）；100 MHz 经 MCP 引脚的最坏 **−18.585**。剩余路径属 009/后续（`qHead/qBeat` 读/写控制锥）。③ **可达 FAIL ≥2**：`inject.sh stage`（`cvtOp=false`）⇒ cyc rc=1（22 条 1 拍），还原重建后 rc=0；`inject.sh sem`（RecFNToIN 的 RUP 改 false）⇒ func rc=1（104 FAIL）、cyc rc=0，还原重建后 func rc=0；两路均 `cp`+md5（源 md5 6feb5fb2/a97530f4，注入后同回）+`touch` 重建（sim md5 9d3bf48d→844d2981、3c0fa7ba→844d2981）。④ 门控：指定私有树 `m19-chipyard-010` 已收敛为 HEAD `92dc575`（父 = base `0acc1e1`）、`git status` 空、内容 == 任务补丁集；`apply_series.py --component chipyard --source <指定树>` rc=0（`already applied (base+1, matches patches)`）；`check-patch-tree`（`DADAO_SOURCE_ROOT` 只含指定 chipyard 树）rc=0（**12 集 467 patches**；chipyard 33 条实跑、0 problem），`--source-state chipyard` rc=0（`HEAD=92dc575 count=1 clean=True expected=1`）。注：从**主仓**跑 `private_source.sh chipyard m19-chipyard-010` 仍会拒绝，因为主仓 patch set 是 master（未含 010），与任务分支的指定树内容必然不同；以任务 worktree 的补丁集为准时 `apply_series` 已 rc=0。`check-component-changelog` rc=0、`check-gem5-decode` rc=0（263/263、391/391、30/30、2/2）。⑤ 不改 spec/契约、版本未升、未接板、未提交 git。
**新发现/坑**：① 转换族各 lane 均 ≤18 ns，但 SoC 里 `kind` 动态 ⇒ 10 路 mux 才是 15.10 ns；只量 lane 会低估。② 50 MHz 的 2 拍窗 40 ns 能盖住 `qHead→rf` 1 拍锥 + 单元；100 MHz 窗只有 20 ns，同一 34.8 ns 路径必然为负 ⇒ MCP 只能解决单元段，不能解决启动/目的锥。③ `opt_design` 会把 `WumingFpMisc` 的逻辑内联/复制到 `rf/fcsr`，`get_pins -of_objects [get_cells REF_NAME=…]` 的 `-through` 只覆盖原实例：100 MHz 全局最坏一条（经 `rf/fcsr/fpMisc/rndFo`）未被 MCP 覆盖，而“经 MCP 引脚”的最坏为 −18.585。若后续重跑，建议在 `opt_design` 之后（以及 `place_design` 后）重取单元/网络再补 MCP，或直接流水 `qHead/qBeat→rf` 锥。④ `ftcls` 是 2 拍（块 FSM，改前即如此），周期参考图必须用「128/64 长跑差分」而非 16 连发（短序列的取指气泡不可整除）。⑤ `ft2fo`/`it2fo`/`ut2fo` 的 immu6 是 **SBZ 必须 0**，动态 `0x20` 汇编器直接拒绝。
**遗留问题**：① **100 MHz WNS −25.059 未达**，剩余关键路径为 `qHead/qBeat → rf` 的既有读/写控制锥（100 MHz 34.785 ns），本任务范围外（009/后续）。② 转换族 MCP 在 100 MHz 只能覆盖原实例（经引脚最坏 −18.585），`opt_design` 内联副本未被覆盖（见坑③）；如 009 后仍不够，需在 opt 后补约束或将该族切段。③ 周期契约（`contracts/wuming-cycles.yaml`、`docs/core-wuming-cycle-model.md`、gem5）待主会话按 ISS-546 批量更新：转换族（含 `ftrnd/fornd`/`ft|fosclb`）2 拍。④ 未接板、未跑 shell；Vivado 仅到 route。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `WumingCore` 在 `sExec` 直接写回转换族，若只加 `sFpCvt` 而不同时排除 `execW0`/`cvtOp` 会双写或提前写 | ✅已修 | `execW0` 加 `!cvtOp`；写回经 `cvtW0 = state === sFpCvt`；fflags 同步移到 `sFpCvt` | `run.sh static` 7/7 PASS；`run.sh func` 31856 PASS |
| MCP 只写 `-setup` 漏 `-hold`（快角失效） | ✅已修 | flow.tcl 成对 `2 -setup` / `1 -hold`，并断言恰好 2 个单元 | 综合日志 `MCP cells=2 pins=132`；`inject`/`mcp_before` +0.055、删约束 −19.945 |
| 探针把 f2i 结果从 `rf5` 读（实际写 `rd5`）、f2f 模型返回 recFN 未解码、f2i 无符号宽度用了 `+32` | ✅已修 | `gen_fpcvt_probe` 为 cmp/f2i 单独发 `SIGUPD rd5`；`check_fpcvt` 对 f2f 调 `fn_from_recfn`、f2i 用 `abs(arg)`/`arg>0` | 先 pin 复测：ft2it/ft2fo/fo2ft 与模型 0 bad；全量 func 31856 PASS |
| 周期参考图用 16 连发 `add.uo {rd5,rd6}` 有依赖，差分成 9.25 拍/条且不可整除 | ✅已修 | 改 128/64 长跑差分 + 独立参考；`ftcls` 2 拍 | `run.sh cyc` 0 FAIL；注入 stage 22 FAIL |
| `inject.sh sem` 锚点漏了行首缩进/多写了 `\|\|`（`RUP` 条件是该式最后一行） | ✅已修 | 锚点改为带 6 空格的整行 | `inject sem` func rc=1（104 FAIL）、cyc rc=0，还原 rc=0 |
| 时间序证据 / 生成物误落在主仓工作树（`WumingCore` 补丁）而非任务 worktree | ✅已修 | 从 worktree HEAD 副本 `cp` 回主仓、把新补丁生成在 worktree；主仓 `git status` 空 | 主仓 `git status --porcelain -uall` 空；worktree `git status` 仅本任务文件 |

**自审判决**：20 单元延迟、31856 功能、周期、两路注入与还原、门控均逐条复验；比较/最小最大/分类实测 <10 ns 保持单拍，转换族按规则取 2 拍 MCP；**100 MHz WNS −25.059 未达**，剩余为 `qHead/qBeat→rf` 既有锥（34.785 ns，009/后续），另暴露 opt 内联副本逃逸约束的坑，已如实记录 ⇒ 可标「待验收」。

### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`/`inject.sh`；门控用 `make` 与仓库内脚本，逐条贴 rc）
- `run.sh self` rc=0（`clean=0 model=2 pin=1`、`clean=0 changed=1`）；`run.sh static` rc=0（7/7 PASS）
- `run.sh func` rc=0：`check_fpcvt: 31856 PASS, 0 FAIL`；现场统计 `parts=212`、`slots=15928 ×2 判据 = 31856`、`CLASSES=30`、`MODES=4`（覆盖 30 类 × 特殊值 × 4 舍入方向）
- `run.sh cyc` rc=0：`check_cycles(fpcvt): 0 FAIL`；22 条转换族逐条 `pre-change=1 design=2`、`ftcls/focls=2`、比较/最小最大 `=1`
- `run.sh regress` rc=0：arith **11237**、fma **630**、008 周期 `add=1,foadd=7,fodiv=57,fofma=10,fomul=7,fosub=7,ftadd=7,ftdiv=28,ftfma=10,ftmul=7,ftsub=7`
- `run.sh report`+`check`：50/100 MHz WNS **−16.119/−25.059**、TNS −404506.719/−895422.438、LUT 96985/97972、FF 35140；`check` 两条 WNS 判据 rc=1（100 MHz 未达，如实）。008 基线 −16.885/−26.874、FF 32293 ⇒ 改善 0.766/1.815，「改善幅度小」属实
- 单元表：证据目录内 `unit_report.py` 对原始 `worst.rpt` 复跑 rc=0、20 行逐值相同（cvt Data Path 15.087→15.10、misc 18.436→18.49、cmp ft 3.352→3.40、cls 5.585→5.63；口径 `10−slack` 已写在 `stages.md`）
- `make check-component-changelog` rc=0（11 文件×4=44 项）；`make check-gem5-decode` rc=0（263/263、391/391、30/30、2/2）
- `inject.sh stage` rc=0：`cvtOp=false` ⇒ `22 FAIL`/cyc rc=1；还原 md5 `6feb5fb2/a97530f4` 一致、重建 sim `9d3bf48d→844d2981`、回绿 rc=0
- `inject.sh sem` rc=0：`RecFNToIN` 的 RUP 改 false ⇒ `31752 PASS, 104 FAIL`/func rc=1、cyc rc=0；还原重建 sim `3c0fa7ba→844d2981`、回绿 rc=0 ⇒ 可达 FAIL ≥2 路成立

**综合与 MCP（对原始报告复核）**
- 50 MHz：日志含 `FLOW_OK freq=50` 与 `Exiting Vivado`，`vivado.EXIT=0`
- 100 MHz：`vivado.EXIT=0`、`seconds=11585`（起于 23:41），`timing_route`/`worst_route`/`top_paths` 三份一致（−25.059、Design State Routed、02:53）；**但 stdout/vivado 日志止于 `Phase 5.2 Global Iteration 1`（02:30），无 `FLOW_OK`、无 `Exiting Vivado`**，且节点上有 **01:35:54 启动的第二个同任务流程实例**（其目录已被删、进程仍在运算）⇒「两档 FLOW_OK」不可复现、且违反「跑完清临时目录」；审查者已 TERM 该孤儿实例（当时 207/208 无 vivado），随后 04:11:20 另有会话手工拉起一次 100 MHz 重跑（`-100b` 目录、未走 `run.sh launch`、无 launch 日志，合成中 + 本地 watcher）——属在跑重试，审查者未动它，留 architect 判定
- MCP 逃逸**成立**：100 MHz 全局最坏 `qHead[0] → rf/ra_56[45]` −25.059、数据路径 34.785 ns、90 级、**requirement 10.000 ns（未被 MCP 覆盖）**，路径内含 `core/rf/fcsr/fpMisc/rndFo/*` 网（RTL 中 `WumingFpMisc` 仅在 core 层实例化 ⇒ 该层级只能来自 opt 后搬移）；经 MCP 引脚最坏 **−18.585**（完成区写 −18.575，取到的是第 2 行）；50 MHz 经引脚 +0.055（requirement 40 ns）→ 删约束 −19.945 ⇒ 约束可观测。判定：MCP 锚在 `opt_design` 前的实例引脚上、opt 后可被搬移副本绕过，**覆盖不可自证**；后续端口/路径方案须以「opt 后重取对象再补约束」或直接切段为前提（本次 100 MHz 本就不靠它：被覆盖的最坏亦 −18.585）

**门控与约束**
- `check-patch-tree`（`DADAO_SOURCE_ROOT`=本任务私有树）**rc=1**：3 problems（⑦ 脏、⑨×2）；`--source-state chipyard` **rc=1**（`M WumingCore.scala` + `?? WumingFPTimingHarness.scala`）；`private_source.sh chipyard m19-chipyard-010` **rc=1**（refusing：HEAD 非 base/base+1 匹配）
- 用 `private_source.sh` 另建收敛树后：`check-patch-tree` **rc=0**（12 集 467 patches OK、chipyard 段实跑非跳过）、`--source-state chipyard` OK base+1 clean；断言⑥亦证明指定树**内容**==补丁集 ⇒ 补丁集合格，但指定树的 base+1 簿记已失效
- 未改 spec/契约（本任务 commit 文件清单无 `spec/`、`contracts/`）、manifest 未动（版本未升）、未接板（Vivado 仅到 route）；共享树与主仓 `git status` 均空；DDLN E005 逐条成立（比较/最小最大/分类实测 <10 ns 保单拍，转换族 1.51–1.85× ≤2× 且冷/一次性 ⇒ 2 拍 MCP，无「为切段而切段」、无「该切却用 MCP」）；oracle 来自改前独立私树（sim md5 `b8da4eb9…`、该树 `sFpCvt` 计数 0）+ 独立模型 `idl/tools/idl_fp.py`（m17 既有，未被本任务改）双侧判据

**判决：Needs Revision**（两项，均不需重跑综合）
1. **100 MHz 证据与收尾**：完成区「两档 FLOW_OK」在 100 MHz 日志中不可复现；改为可核验口径（`vivado.EXIT=0` + 三份 route 报告一致）并披露重复实例与日志截断，或重跑取干净日志（节点上 04:11:20 已有在跑的 `-100b` 重试，完成后按此回填即可）。
2. **指定私有树**：收敛（或删弃）后把 `check-patch-tree` 与 `--source-state chipyard` 的 rc 重跑贴在它上面；或改写完成区指明实际门控树并说明指定树状态。

**finding（不阻断，交 architect 收尾改）**：①「经 MCP 引脚最坏 −18.575」应为 −18.585；② changelog「1.0–1.85×」与 lane 实测 0.48–1.85× 不符；③ 任务临时目录与 50 MHz 的 launch 日志未收进证据 `logs/`（审查者收尾已清任务临时目录）；④ `check-temp-dirs`/`check-private-dirs` 当前红项均属他任务陈旧目录，非本任务。

### 返工处置（对第 1 轮 Needs Revision）

1. **100 MHz 干净复跑**：`server208:~/m19-chipyard-010-100b`（全新目录，未复用 `logs/out`），2026-11-30 04:13 起、100 MHz、runtimeoptimized、JOBS=32；`vivado.EXIT=0`、`seconds=11473`，`stdout.log` 末尾 `route_design completed successfully` + `M19_CHIPYARD010 FLOW_OK freq=100` + `Exiting Vivado`，`out/routed.dcp`/`timing_route.rpt`/`util_route.rpt` 齐。结果 **WNS −25.059 / TNS −895422.438**，与旧值相同（同 payload/seed 复现同一布局布线）。旧目录已移为 `collected/100-stale/` 并附 `WHY.md`，如实披露 01:35:54 第二实例造成的日志截断与 reviewer 的 `pkill -9`；`collected/100` 只保留干净结果。
2. **指定私有树收敛**：`m19-chipyard-010` 的旧 HEAD 是 010 前补丁集的 base+1，两个 010 文件为 `M`/`??`；已在**组件私有克隆**内把这两个文件 `git add` 后 `commit --amend --no-edit`（HEAD `3e65e74 → 92dc575`，父仍是 base `0acc1e1`），`git status` 空。指定树上：`apply_series --component chipyard --source <树>` rc=0（base+1 matches patches）；`check-patch-tree` rc=0（12 集 467 patches，chipyard 实跑 0 problem）；`--source-state chipyard` rc=0（clean=True，count=1）。主仓版 `private_source.sh` 的拒绝原因是主仓 patch set 仍是 master（未含 010），非指定树簿记问题。
3. **文档订正**：① 完成区三处「经 MCP 引脚最坏 −18.575」改为 **−18.585**（`mcp100_paths.rpt` 第 1 行；−18.575 是第 2 行）；② changelog 与完成区的「1.0/1.5–1.85×」改为 **0.48–1.85×**（lane 最小 4.84 ns、最大 `FpMisc` 18.49 ns）；③ 50 MHz 的 launch 记录已收进 `logs/launch-50.log`（host/dir/freq/threads/payload 校验/启动命令/Vivado 起始时刻/EXIT 与 FLOW_OK）。
4. 状态改回 **待验收**；reviewer 记录未改写，仅在本节追加处置。

### 第 2 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内 `run.sh`/`inject.sh`；门控用 `make` 与仓库内脚本，逐条贴 rc）
- `run.sh self` rc=0（`clean=0 model=2 pin=1` / `clean=0 changed=1`）；`run.sh static` rc=0（7/7 PASS）；`unit_report.py` rc=0（0 problem，20 行同值）
- `run.sh func` rc=0：`check_fpcvt: 31856 PASS, 0 FAIL`；`run.sh cyc` rc=0：`check_cycles(fpcvt): 0 FAIL`；`run.sh regress` rc=0：arith **11237**、fma **630**、008 周期 `add=1,foadd=7,fodiv=57,fofma=10,fomul=7,fosub=7,ftadd=7,ftdiv=28,ftfma=10,ftmul=7,ftsub=7`
- `run.sh report` rc=0、`run.sh check` rc=1（仅两条 WNS 判据 = 100 MHz 未达，如实）：50/100 MHz **−16.119/−25.059**、TNS −404506.719/−895422.438、LUT 96985/97972、FF 35140；`make check-component-changelog` rc=0（44 项）、`make check-gem5-decode` rc=0（263/263、391/391、30/30、2/2）
- **100 MHz 干净复跑**：`collected/100` 即 `-100b` 结果 —— `vivado.EXIT=0`、`seconds=11473`、`stdout.log` 末尾 `route_design completed successfully` + `M19_CHIPYARD010 FLOW_OK freq=100` + `Exiting Vivado`（三项各 grep=1）、`out/` 报告齐全（04:24–07:22）、`md5sum -c md5-reports.txt` rc=0，WNS 仍 **−25.059**；其 `design/flow.tcl` 与证据 `flow.tcl` md5 相同且含成对 MCP（`2 -setup`/`1 -hold`）
- **新旧对照**：`timing_route.rpt`、`top_paths.rpt` 去表头 `diff` 为空、util 行相同（LUT 97972/FF 35140）⇒「同一 payload/seed 复现同一布局布线」成立；`collected/100-stale/WHY.md` 如实披露 01:35:54 第二实例、日志截断、旧 `EXIT=0` 不可归因与 reviewer 的 `pkill`
- **指定私有树三条独立重跑均 rc=0**：`apply_series --component chipyard --source <指定树>` → `already applied (base+1, matches patches)`；`check-patch-tree`（`DADAO_SOURCE_ROOT`=该树）→ `12 patch set(s), 467 patches OK`（chipyard 33 条实跑、非 skip、0 problem）；`--source-state chipyard` → `HEAD=92dc575 count=1 clean=True`；树 `git status` 空、父 = base `0acc1e1`
- **主仓拒绝的解释成立**：主仓跑同一 `apply_series` **rc=1**（`HEAD (92dc575) is neither base nor base+1 matching the patch set`），主仓补丁集为 master（466、未含010）；换任务 worktree 的 467 补丁集即 rc=0 ⇒ 拒绝源于补丁集不同而非簿记损坏，010 合入 master 后自然恢复
- **实现未变 ⇒ 第 1 轮结论沿用**：`git diff 75094d5fb..f3485ed81 --stat` 仅任务书 + changelog 两文件；源 md5 `6feb5fb2/a97530f4`、sim md5 `844d2981` 未变；`run.sh`/`inject.sh` mtime 早于第 1 轮 ⇒ 两路注入（`22 FAIL`/`104 FAIL` → `cp`+md5+`touch` 重建回绿）继续成立；**MCP 逃逸在新报告复现**：最坏 −25.059、requirement **10.000 ns**、数据路径 34.785 ns、路径含 `rf/fcsr/fpMisc/rndFo` ×6

**约束核验**：状态 **待验收** ✓；第 1 轮记录逐字未改（仅追加 `返工处置`）✓；完成区/新发现/遗留三处 `−18.575` 已改 **−18.585**（仅审阅记录保留历史引用）✓；changelog 倍数改 **0.48–1.85×** ✓；`logs/launch-50.log` 已入证据（文件自陈 reconstructed，host/dir/freq/threads/payload md5/启动命令/起始时刻齐）✓；两节点已无本任务目录与 vivado 进程 ✓；未改 spec/契约、manifest 未动（版本未升）、未接板、未提交 git、主仓 `git status` 空 ✓。

**判决：Accepted** —— 第 1 轮两项阻断均按口径闭环，其余结论在实现未变前提下逐条复跑成立（综合判据「100 MHz WNS ≥ 0」仍未达，属任务书已声明的遗留，不阻断本任务）。

**finding（不阻断）**：① 完成区与 `WHY.md` 写 100b「04:13 起」，按 `seconds=11473` + `Exiting 07:22:11` 推算为 **04:10:58**（进程 04:11:20），差约 2 min；② 100 MHz 的 MCP 报告（−18.585）只落在 `collected/100-stale/mcp/`（旧 checkpoint），因新旧报告逐行相同可沿用，建议完成区注明落点或在新 checkpoint 补一次 `report_timing -through`；③ `top_paths.md` 标题仍为 `m19-chipyard-008 …`（`top_paths.py` 硬编码旧任务名，`run.sh report` 每次覆盖手工标题）；④ 本地任务临时目录由 reviewer 收尾清除。
