# m21-chipyard-006: 整数乘法的 DSP48 流水（消 rf 写回锥）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-005`、`m19-chipyard-011`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：已验证

## 背景（012 的 routed 实测）

`m21-chipyard-005` 把转换/缩放改成 4 级切段后，100 MHz routed WNS 从 −25.059 改善到 **−20.965**（50 MHz −13.435）；**转换族已离开 top 路径**。剩余 100 MHz 最坏路径：

- `qBeat_5_reg[0] → rf/ra_28_reg[59]`：**30.751 ns / 51 级**
- 链上 `core/alu/io_lo12__5..8` 为 **4×DSP48E1 级联** ⇒ **整数 ALU 的 64×64 乘法写回 rf**

`mul.*` 契约现为 **1 拍**（组合实现）。用户目标 100 MHz，需把乘法改为 DSP48 流水（延迟 3–4 拍、写回在 done 拍）。

## 目标

1. 把 `WumingALU` 的 64 位乘法（`mul.uo/so`、`mul.uw/sw` 等各宽度）改为 **DSP48 流水**：乘法器内部插寄存器（至少输入/输出级；64×64 需多片 DSP 级联时也要分段），目标单级 ≤8 ns。
2. `WumingCore` 增加 `sMul` 等待状态（或复用现有慢路径机制），写回在 `done` 拍，多周期不采样中断。
3. 周期：各宽度/符号的乘法新周期（预计 3–4，按实现实测）；`add/sub` 7、`fma` 10、`div` 28/57、转换族 5 不回归。
4. **`clmul.o` 是否同路径**：若综合显示它也在 rf 写回锥上，按同一口径处理；否则记录证据说明。

## 验收（逐条贴真实 rc）

1. 功能等价：改前 RTL 钉 oracle；乘法全变体 × 边界/随机/负数/0/最大值逐值相等（`check_mul` 808 不回归并扩充）。
2. 周期 trace：各宽度乘法新旧对比；未改动指令不回归。
3. **可达 FAIL ≥2 路**：① 少一级流水 ⇒ 周期断言红；② 有符号结果符号修正改错 ⇒ 功能红；`cp`+md5+`touch` 还原重建回绿。
4. 综合：50/100 MHz 两档并测（207/208 并行，zzx 备用）；必须 `FLOW_OK` + `vivado.EXIT=0`；给 LUT/FF/BRAM/DSP 与 WNS；**100 MHz WNS ≥ 0 为通过**；否则给剩余锥与缺口。
5. `check-patch-tree`（干净私有树）chipyard 段 0、`--source-state` OK；不改 spec/契约（周期由主会话批量更新）；版本未升；不接板。
6. 节点跑完清临时目录、核对无残留 Vivado。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m21-chipyard-006` 的私有树，共享树只读；完成区不写具体 `.work/**` 路径。

## 合并顺序

`m19-chipyard-013`（端口重构）先合入或反之均可；两者都改 `WumingCore`，合并时保留 013 的端口布线/特殊 0 号外移与 012 的转换切段，以本任务的乘法流水为准。

## 完成区

**测试结果**：功能 `check_mul` 968 PASS / 0 FAIL（808 基线不回归 + 160 扩充）；周期 8 个 `mul.*` 形态全 = 6 拍（`add.uo` 仍 1 拍）；回归 arith 11237、fma 630、fpcvt 31856、arith-cycles（div 28/57、add/sub 7、fma 10）、fpcvt-cycles（转换族 5）全 0 FAIL；综合两档 `FLOW_OK`+`vivado.EXIT=0`，**但 WNS 判据未达**（见 6）。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingMul.scala.patch(新),WumingALU.scala.patch,WumingCore.scala.patch}`、`components/chipyard/series`；`tools/chipyard/mul/{check_mul.py,gen_mul_probe.py,check_mul_cycles.py(新),mul_oracle_ext.json(新),mul_cycles_expect.json(新)}`。
**验收结果**：
1. 流水 5 级（`WumingMul.Latency=5`，指令 6 拍，写回在 `done` 拍）：routed 100 MHz 实测（口径 = `DATAPATH_DELAY`，与 slack 分列不换算）S1 取操作数 19.559 ns（共享读锥，非乘法本级）、S2 2.824、S3 3.210、S4 2.160、S5 2.885 ns ⇒ **乘法算术各级 ≤3.3 ns**（原始输出见运行期证据目录内 `mul_depth/stage_delay2.stdout` 与 `mul_stage_slack.md`）。
2. 功能等价：改前 RTL 钉两份 oracle（808 项原样 + `vectors_ext` 的肢体进位/双负号向量），逐值等于整数算术与改前 oracle；8 张 `tests/inst` 镜像签名逐字节不变。
3. `clmul.o` 不在 rf 写回锥：改前 top-100 全是 mul 锥（4×DSP48E1）；改后 ALU 内 DSP=0、top-100 无 `alu/` 单元；clmul 仍在 `sSlow`（2 拍），故不流水化。
4. 综合（50/100 MHz 并行 207/208）：LUT 97112/97963、FF 38029/38028、BRAM36 192、**DSP 38**（012 为 74：ALU 四个 64×64 乘法占 52 DSP，现 16 DSP 全在 `*/imul/*`、ALU 0）。
5. 剩余锥：100 MHz 最坏 `qHead_reg[0] → rf/rb_21_reg[4]` 24.594 ns（logic 3.466 / route 21.128，47 级），经 `fpSlow/remFt/rounder`→`div`→`w0Data` mux→rf 写端口；次锥 `qHead → imul/c*_reg/A` 19.559 ns（读锥到 DSP 列）、`imul/v5_reg → rf/*/CE` 14.731 ns（`DATAPATH_DELAY`）。
6. 缺口：**100 MHz WNS −14.682（要求 ≥0）、50 MHz −5.711（要求 >0）**；相对 012 的 −20.965/−13.435 改善 6.283/5.724 ns，剩余缺口全部落在共享寄存器堆读写 mux 的布线（最坏路径 86% route），不是乘法算术。
7. 合并 013：保留其端口布线/特殊 0 号外移与 012 的转换切段，冲突点在 `WumingCore` 的 enum/写回 mux/状态机，取三者并集、以本任务乘法流水为准。
8. 仓库：补丁集 34 条（新增 `WumingMul`）在干净树重放后 633 blob 与私有树逐一致；`check-patch-tree` 0 problem、私有树 base+1 且干净、共享树未写（`--source-state` OK）；未改 spec/契约、版本未升、不接板；两节点已清临时目录、无残留 Vivado。
**新发现/坑**：① scalac 的 `::` 解构模式上限 22 项，第 23 个状态须单独声明（`val sMul = 22.U(5.W)`）；② Chisel `+` 不扩位，列和必须 `+&`（首版漏掉 ⇒ (−1)×(−1) 低半错，被扩充向量抓住）；③ 整镜像周期差分不能当周期断言（16 条指令镜像含 ±4 拍 store/fetch 量化），须用同一镜像的 exec cadence 或同一镜像改前/改后差；④ base 上 `tools/chipyard/fpcvt/{check_cycles.py,cycles_design.json}` 仍带 012 冲突标记（master `7e31d509d` 已修），证据脚本临时取 master 版、不改仓库。
**遗留问题**：100/50 MHz WNS 仍为负，缺口在共享 rf 读写 mux 布线（读锥 19.6 ns、写锥 24.6 ns、CE 扇出 14.9 ns），建议由 013 端口重构或后续任务收口。

## 审阅记录

### 第 1 轮 engineer 自审（逐行审查改动 + 重跑验收）

按「design（`WumingMul` 5 级/肢解/符号修正）→ ALU 移除乘法 → Core 等待状态与写回」逐行核对，并重跑 self/static/func/cyc/regress/patched/inject。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 列和用 Chisel `+` 丢进位（32 位宽截断），(−1)×(−1) 低半/高半错 | ✅已修 | 列和全部改 `+&` | `check_mul` 968 PASS；`mul.so_rrrr_rd` 检查点 4 回绿 |
| S3 的 `yb` 引用同拍刚注册的 `ya`（v2 拍捕获不到新值） | ✅已修 | 改 `yComb` 单拍组合式（`(col4+col5<<16)+col6<<32`） | func/cyc 全绿，S3 实测 3.301 ns |
| scalac `::` 解构上限 22 项，`Enum(23)` 编译失败 | ✅已修 | 第 23 态单独声明 `val sMul = 22.U(5.W)` | `make verilog` rc=0 |
| 周期断言用整镜像差分（16 条镜像多算 4 拍） | ✅已修 | 改「同一镜像 exec cadence」+ 同一镜像改前/改后对照 | `check_mul_cycles` 0 FAIL |
| 注入的 expected-FAIL 用宽泛 `mul.so` 匹配，命中异常行属弱证据 | ✅已修 | 改具体 `mul.so_rrrr_rd: sim rc=3`；另加 control（另一断言须绿） | `inject.sh sem` 输出 |
| static「sMul 不采样中断」误匹配注释文字 | ✅已修 | 改匹配 `intrAck :=`/`gewu.io.intr.valid` 代码模式 | `static` 15/15 PASS |
| `patched` 比对含 submodule gitlink（克隆间不可复现） | ✅已修 | 比对排除 mode 160000 | 633 blob 一致 |
| flow.tcl 用 `get_cells -below`（Vivado 无此选项），两次综合作废 | ✅已修 | 改按名字层次统计 DSP，重跑两档 | 两档 `FLOW_OK`+`EXIT=0` |
| S1「取操作数」级 routed 19.559 ns > 8 ns | ⏸延后 | 属共享 rf 读锥 + 到 DSP 列布线（88% route），加操作数寄存器只 +1 拍且不减主锥 | 实测见 `mul_depth/mul_stage_slack.md`；main WNS 是写锥 −14.682 |
| 主 WNS 仍为负（判据 ≥0 未达） | ⏸延后 | 非本任务范围（共享 rf 读写 mux 布线） | 结论写进「遗留问题」，建议 013/后续任务收口 |

**判决**：无未修 finding；状态「待验收」。

### 第 1 轮 reviewer 验收

**重跑（仓库根执行运行期证据目录内的 `run.sh`/`inject.sh`，以下均为本人终端真实输出+退出码）**
- `run.sh self` → SELF-TEST PASS×2，rc=0；`run.sh static` → 15/15 PASS，rc=0。
- `run.sh func` → `check_mul: 968 PASS, 0 FAIL (probe 8 classes + 8 ext classes, 8 inst images)`，rc=0。
- `run.sh cyc` → 8 个 `mul.*` 形 actual 全 6（trace==cadence==depth 三重）、`ref image (add.uo) unchanged expected=1 actual=1`、0 FAIL，rc=0。
- `run.sh regress` → arith 11237 PASS、fma 630 PASS、fpcvt 31856 PASS；arith-cycles `add=1, ftdiv=28, fodiv=57, ftfma=10, fo/ft add·sub=7`；fpcvt-cycles 转换族全 `expected=5 actual=5`；5 项 rc 全 0。
- `run.sh patched` → `633 blobs identical … PASS`，rc=0；`run.sh report` → 50/100 WNS −5.711/−14.682、LUT 97112/97963、FF 38029/38028、BRAM36 192、DSP 38，rc=0；`run.sh check` → 两档 `vivado.EXIT=0 FLOW_OK=yes PASS`、WNS 两判据 rc=1（缺口与锥已披露，按验收第 4 条允许路径放行）。原始 `.rpt` 直查：100 MHz WNS −14.682、50 MHz −5.711、器件 xc7k325t、`DSP48E1 total=38 under */imul/*=16 under */alu/*=0`；最坏路径 `qHead_reg[0]→rf/rb_21_reg[4]` Data 24.594（logic 3.466/route 21.128、47 级），路径内含 `fpSlow/remFt/rounder/`、`div/` 单元，top-100 摘要 0 处 `alu`、0 处 `imul`。
- `inject.sh stage` → 打印全 PASS（cyc `16 FAIL … now mul.*=5`、控制 func 绿、`restore md5 MATCH`、`working tree clean`、还原后回绿）**但 rc=1**；`inject.sh sem` → 打印全 PASS（func `mul.so_rrrr_rd: sim rc=3`、控制 cyc 绿、还原回绿）**但 rc=1**。
- reviewer 独立注入（S2 列和 `col3` 的 `+&`→`+`，与两路不同源）：重建后 `run.sh func` rc=1 真红 → `cp`+md5 对账+`touch` 还原、树净、重建后 `func` rc=0 回绿，sim md5 复原为 `c3ab8d459390e377c8169a35cc44588a`。
- 未重跑 `prep/launch/wait/collect`（会覆盖已采集报告且约 1 h），改为 `report`/`check` 重解析 + 上述原始报告直查。

**约束核验**：ALU 4 个 `*`（mulU128/mulS128/mulU/mulS）连同 4 个 `is()` 分支已删、全文无整数乘法式、`CLMUL128` 保留；`WumingMul` 5 级（16 个 16×16→列和→半和→合并→输出，`Latency=5`、`done=v5`），有符号修正 `yc=yComb−(a<0?b:0)−(b<0?a:0)` 数学与实现一致（968 项逐值过）；`execW0/w1En` 排除 `imulOp`，`sMul` 块内无 `intrAck`/`gewu.io.intr`，`done` 拍 w0=hi/w1=lo；两份 oracle 的 sim md5 分别为 007 期基线与改前 sim（改前 sim 内无 `mul-done ip=` 串），非同源自比；8 张 `tests/inst` 签名随 oracle 比对且本分支 `tests/` 0 diff；spec/契约、changelog、manifests 全 0 diff（未升版）、不接板；私有树 `check-source-state` base+1 clean rc=0，任务分支 + 私有树根 `check-patch-tree` chipyard 34 patches / 468 OK / 0 problem rc=0；两节点 `~m21-chipyard-006-*` 已无残留、014 无 Vivado 进程（现存 013/033 进程属他会话，未动）；合并处置（013 端口布线+特殊 0 号外移 ∪ 012 切段 ∪ 本件乘法，冲突点 = `WumingCore` enum/写回 mux/状态机）已写清。

**发现**
1. 【阻断·退出码】运行期证据目录内 `inject.sh` 退出码恒为 1：`run_round` 的 `rc` 取的是「目标检查」退出码（注入后本就应为 1），期望 FAIL 已确认的分支从未归零，末尾 `return $rc` ⇒ 打印全 PASS 仍 rc=1，退出码失去判别力（`run.sh all` 因此恒红）。改法：在 `if [ $rc -ne 0 ] && grep -q "$want" …` 的成立分支加 `rc=0`（或改用独立 verdict 变量）；预期 `inject.sh stage`/`sem` 打印不变且 rc=0，删掉期望行后仍 rc=1，随后重跑两路贴 rc。
2. 【非阻断·文档】运行期证据目录内阶段表「数据路径」列口径混用：S1=报告实测 19.559、S4/S5=DATAPATH_DELAY（2.001/2.160/3.250/3.637）、S2/S3=10−slack（4.111/3.301，真实 DATAPATH_DELAY 约 4.02/3.210），`done→rf 14.888` 在证据目录内查无原始出处（其 slack −5.112 可查）⇒ architect 收尾统一口径/补出处；结论（算术各级 ≤4.2 ns、S1 为共享读锥）不受影响。
3. 【基线红·非本件】`check-knowledge-refs` 在本分支 rc=1，唯一违规行来自 `m20-testcases-032` 任务书（分支 base 即含、本件未改该文件，错误集与 base 相同）；master 同门控 rc=0。

**判决：Needs Revision**——仅发现 1 需返工（修 `inject.sh` 退出码并重跑两路注入），其余验收项在本人重跑下全绿；发现 2/3 交 architect 收尾处置。

### 返工处置（第 1 轮 reviewer Needs Revision 之后）

只改运行期证据脚本与证据文档（`inject.sh`、`run.sh`、`mul_depth/*`），组件补丁/RTL/spec/契约未动，reviewer 记录未改，状态保持 `待验收`。

**发现 1【阻断·`inject.sh` 退出码恒 1】✅已修**
- 改动（`inject.sh` 的 `run_round`）：新增独立 `verdict=0`；目标检查的退出码只打印**不返回**（注入后本就该是 1）；只有五处置 `verdict=1`——期望 FAIL 未达成、控制检查红、还原 md5 不符、树不净、还原后未回绿；末尾 `return $verdict` 并打印 `VERDICT rc=…`。原有五条判定行原文不变（`target check rc=1 … PASS`、`control check … PASS`、`restore md5 … MATCH`、`working tree clean …`、`restored check rc=0 … PASS`）。
- 真实 rc：`inject.sh stage` **rc=0**、`inject.sh sem` **rc=0**（两路打印与之前逐行一致，仅多一行 `VERDICT`）。
- FAIL 路径可达（负控）：把期望串改成不存在的 `pipeline depth expected=99` 跑同一脚本 → 打印 `target check rc=1, expected FAIL '…99…' -> FAIL`、其余仍 PASS、`VERDICT rc=1`、**rc=1**。
- 顺带修同类缺陷：`patched`/`prep`/`launch`/`collect` 函数体内的 `set -e` 会泄漏给调用者，`all` 里取判据 rc 的 `crc=$?`（值为 1）会被 errexit 打断（首版 `all` 跑到 FLOW_OK 就静默退出）；`chain()`/`all()` 入口及综合腿之后加 `set +e`。
- `run.sh all` 真实 rc（`REUSE_COLLECTED=1`，未重跑约 2.5 h 的综合腿、只复用已采集报告；chain 内全部步骤从零重跑）：`CHAIN RESULT: rc=0`（self/static/func/cyc/regress/patched/inject 全绿）、`CRITERION RESULT: rc=1`（仅 `100MHz WNS >= 0` 与 `50MHz WNS > 0` 两条判据）、`ALL RESULT: rc=1`，进程 rc=1。

**发现 2【非阻断·阶段表口径混用 + 无出处数】✅已修**
- 新增 `mul_depth/stage_delay2.tcl`：`open_checkpoint` 后按「阶段寄存器组 → 下一级寄存器组」取 `DATAPATH_DELAY`（含 `SLACK`/`LOGIC_LEVELS`），原始输出 `mul_depth/stage_delay2.stdout`；`mul_depth/mul_stage_slack.md` 重写，口径写明「延迟 = `DATAPATH_DELAY`，与 `SLACK` 分列、互不换算（`10 − slack ≠ delay`）」。
- 实测（routed 100 MHz，`DATAPATH_DELAY`）：S2 乘积→列和 **2.824**、S3 列和→半和 **3.210**、S4 半和→合并 **2.160**、S5 →输出寄存器 **2.885**、`done→rf` 写使能 **14.731**（`v5_reg/C → rf/ra_44_reg[17]/CE`，slack −5.112）、S1 取操作数 19.559（展开报告 `mul_depth/mul_s1_detail.rpt`）。
- 完成区第 1 条由「4.111 / 3.301 / 2.001,2.160 / 3.250,3.637」订正为上列实测值（结论不变：算术各级 ≤3.3 ns）；第 5 条 `14.888` 订正为 **14.731**。

### 第 2 轮 reviewer 验收

**重跑（仓库根执行运行期证据目录内的 `inject.sh`/`run.sh`，均为本人终端真实输出+退出码）**
- `inject.sh stage` → 五条判定行原样（`target check rc=1 … PASS`、`control … PASS`、`restore md5=81c8e9d3… MATCH`、`working tree clean … PASS`、`restored check rc=0 … PASS`）+ 新增 `VERDICT rc=0`，**rc=0**；`inject.sh sem` 同样（目标 `mul.so_rrrr_rd: sim rc=3` 红、cyc 控制绿、还原回绿、`VERDICT rc=0`）**rc=0**。
- 负控（期望串改成不存在的 `pipeline depth expected=99`，跑同一脚本同一轮）：`expected FAIL '…99…' -> FAIL`、其余判定行仍 PASS、`VERDICT rc=1`、**rc=1** ⇒ FAIL 路径可达、退出码有判别力；临时副本已删。
- `REUSE_COLLECTED=1 run.sh all`：`CHAIN RESULT: rc=0`（self/static/func/cyc/regress/patched/inject 全绿，两路注入均 `VERDICT rc=0`）、`CRITERION RESULT: rc=1`（`RESULT FAIL (2 failing checks)`，`CHECK … rc=1` 恰好 2 条 = 100 MHz ≥0 与 50 MHz >0，FLOW 两档 PASS）、`ALL RESULT: rc=1`，进程 rc=1（`bash run.sh all >…; echo $?` 直取）；综合腿复用已采集报告（报告文件 mtime 未变），chain 全程 23.5 min。`run.sh check` 单跑 rc=1（同 2 条判据）。
- 代码核：`chain()` 入口 `set +e`、逐步 `X || rc=1`；`all()` 中 `flowcheck || frc=1` 与 `"$PYTHON" check.py … > log; crc=$?` 均直取被检命令退出码，`grep … || true` 只在取码之后做展示 ⇒ 无管道吞码；`inject.sh` 用独立 `verdict`（初值 0、五处失败置 1、末尾 `return $verdict`），`rc` 只打印不返回。
- 口径订正核：`mul_depth` 下 `stage_delay2.tcl`+`.stdout` 是真实 Vivado 会话（v2025.1、`open_checkpoint ./out/routed.dcp`、`STAGE DONE`），`DATAPATH_DELAY` 逐条 = S1 19.559 / S2 2.824 / S3 3.210 / S4 2.160 / S5 2.885 / `done→rf` 14.731（slack −5.112）/ 设计最坏 24.594（slack −14.682、47 级），与 `mul_s1_detail.rpt`、`mul_stage_from.rpt`、`worst_route.rpt` 及 `mul_depth.stdout`（yComb 3.210、yc 2.160）互证一致；`14.888` 在证据目录内已 0 处（仅存于第 1 轮 finding 原文与返工处置的订正说明）。
- 实现零改动核：`git diff 2ed601891 -- components/ tools/` **为空**（“未改实现”成立，`tools/` 亦无改动）；私有树 `WumingMul.scala` md5 仍 `81c8e9d3…`、sim md5 仍 `c3ab8d45…`、树净、HEAD base+1；分支+私有树根 `check-patch-tree` 34 patches / 468 OK rc=0、`check-source-state` base+1 clean rc=0。功能/周期/综合沿用第 1 轮，本轮 `all` 内 func 968 PASS、cyc 0 FAIL（8 形全 6、ref 1）、regress 5 项 rc=0 再次复现。
- 任务书核：状态仍 `待验收`；第 1 轮 reviewer 记录 20 行与我写入的原文**逐字节一致**（`diff` 为空），本轮只在末尾追加；相对 `2ed601891` 的改动 = 完成区第 1/5 条订正 + 两轮审阅记录，`components/`、`tools/` 0 diff。

**观察（不需处置）**：证据目录内 `mul_depth.stdout` 的 `-to io_lo_r` 最坏为 3.250 ns，与阶段表 S5 2.885（`from=out2 -to out`、按 slack 排序）查询口径不同，二者并存且 `.md` 已声明口径；“算术各级 ≤3.3 ns”在两口径下均成立。

**判决：Accepted**——第 1 轮唯一阻断项（`inject.sh` 退出码恒 1）已修复，并经我三路重跑证实（`stage`/`sem` rc=0、负控 rc=1）；`run.sh all` 判据链 rc 分层正确且无吞码；其余约束无违反，功能/周期/综合沿用第 1 轮实测。`check-knowledge-refs` 仍为 `m20-testcases-032` 基线红（本件未引入）。
