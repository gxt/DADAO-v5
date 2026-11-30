# m19-chipyard-012: FP 转换/缩放的切段（替代 MCP），移出 rf 写数据锥

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-010`、`m19-chipyard-011`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：待验收

## 背景（011 的 SoC 级 what-if 数据）

`m19-chipyard-011` 把端口变体接进 `DigitalTop` 实测：

- A（3R2W，基线）：WNS **−26.874**、LUT 96067；worst 36.7 ns，dominant cells = **`fcsr_cone` 161 + `fp_scale_round` 137** + `decode_gewu` 20
- B（3R1W）：−25.318、LUT 93546（−2521）；worst 35.1，fcsr_cone 35
- C（2R2W）：−27.704（更差）、LUT 91863
- D（2R1W）：−25.628、LUT 87296（−8771）；worst 35.3，fcsr_cone 157 + write_sel

结论：降端口只能换来 **1.2–1.6 ns**，真正的锥是 **FCSR 逻辑 + FP 缩放/舍入（`fp_scale_round`）**——也就是 `m19-chipyard-010` 用 MCP 处理的那批转换/缩放逻辑。`opt_design` 把它们内联进 `rf/fcsr` 的写数据路径，MCP 锚在原实例上，副本逃逸，于是仍按单拍计时（requirement 10 ns）。

## 目标

1. 把转换/缩放族（`INToRecFN`/`RecFNToIN`/`F2F`/`sclb` 及 FCSR 舍入/标志更新）从 **MCP** 改为 **切段**（2–4 级，按实测每级 ≤8 ns），让它们不再以整块组合逻辑落在 rf 写数据锥上。
2. 若 FCSR 的舍入/标志逻辑本身就在写路径上，同样切段或把它移出写路径（在 done 拍单独更新）。
3. 保留 `m19-chipyard-010` 的功能语义（转换结果、舍入方向、NaN/溢出/标志），只改实现方式与周期。
4. 复测 50/100 MHz；若 100 MHz 仍不过，给出剩余锥（预期转向 `decode_gewu`/写选择）与缺口。
5. 端口方案（B 或 D）留作本任务之后的独立一步，不与本任务混做。

## 验收（逐条贴真实 rc）

1. 功能等价：改前（010 后）RTL 钉 oracle；转换族全特殊值 × 4 舍入方向逐值相等；`check_fpcvt` 不再回归。
2. 周期：转换族新周期（2 → 2+N）逐条记录；`add/sub/mul` 7、`fma` 10、`div` 28/57 不回归。
3. **可达 FAIL ≥2 路**：① 少一级 ⇒ 周期断言红；② 舍入/NaN 改错 ⇒ 功能红；`cp`+md5+`touch` 还原重建回绿。
4. 综合：50/100 MHz 两档并测；**100 MHz WNS ≥ 0** 为通过；否则给剩余路径与缺口。
5. 证据：100 MHz 必须有 `FLOW_OK` + `vivado.EXIT=0`（不接受截断日志）；节点孤儿进程清零。
6. `check-patch-tree`（干净私有树）chipyard 段 0、`--source-state` OK；不改 spec/契约；版本未升；不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-012` 的私有树，共享树只读；综合派 `server207/208`、`zzx-NF5280`（两档并行），跑完清临时目录并核对无残留 Vivado；完成区不写具体 `.work/**` 路径。

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查范围：`WumingCore.scala` 的 `sFpCvt`/`cvtCycle`/`cvtW0`/`fflags`，`WumingFP.scala` 的 `WumingFpCvtPipe`、`WumingRecFNToIN`、`WumingINToRecFN`、`WumingF2F`、`WumingFPConvert`、`WumingFpRound`、`WumingFpScale`、`WumingFpMisc`，以及证据脚本/工具改动。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 首版 3 级（2 内部+输出）实测 cvt 8.36 / misc 9.25 / sclb 9.04 ns，超 8 ns 目标 | ✅已修 | 全部 lane 加为 3 内部级+族输出（`Stall=4`）；I2F 加幅值/CLZ 级、sclb 加和/钳位级、FpRound 拆 place/round/encode、F2I/F2F 补输出级 | 单元综合 8.00/8.16/8.16；`check_fpcvt` 31856 PASS；周期 5 |
| 5 拍下 `check_cycles` 读 5.094（非整数） | ✅已修 | `check_cycles.py` 的 N1/N2 由 64/128 提到 256/512，消掉 6 拍填充偏移 | 现场 5.000，0 FAIL；self-test PASS |
| `WumingFPUnitHarness` 仍按 2 拍采样，未随 4 级流水改 | ⏸延后 | 不改（bench-only，不入 SoC，不在 L1/L2） | 已在「待裁定」记录，后续用该台需加 `Stall` 拍 |
| 010 不在本分支基线（任务说明与事实不符） | ⏸延后 | 把 010 代码/工具作为前置纳入，010 任务书未带 | `check-patch-tree` 467 patches OK、`--source-state` OK；已在「待裁定」提请裁定 |
| routed 50/100 MHz 采集（隧道恢复后补采） | ✅已修 | `run.sh wait/collect/report/check`（NODE_50=server207 / NODE_100=server208） | 两档 EXIT=0 + FLOW_OK；50 WNS −13.435、100 −20.965；top-100 全 qHead/qBeat |

**判决**：全部 finding 已修或已记录；routed 证据已补采，100 MHz 未达已在「遗留问题」明示；交 reviewer 独立复核。

## 待裁定

- **010 的基线位置**：分派说明称 master 含 010，实际本分支 master 只有 011 合入、`m19-chipyard-010` 分支仍未合。本分支把 010 的 `sFpCvt`、`WumingFPTimingHarness`、`tools/chipyard/fpcvt`、changelog/series 作为前置基线一并纳入（010 任务书未带），再改为 4 级流水。**012 已取代 010 的 MCP 实现**，请主会话定 010/012 的合并顺序（建议只合 012，010 记为被取代/作废）。
- `WumingFPUnitHarness`（M12 单元台，不入 SoC、不在 L1/L2）仍按组合语义在固定 2 拍采样；本任务未改它。若后续要跑该台，转换/取整/scaleB 的 op 需等 `WumingFpCvtPipe.Stall` 拍。

## 完成区

**测试结果**：功能 `check_fpcvt` **31856 PASS / 0 FAIL**（独立模型 + 改前 RTL `fpcvt_oracle.json`）；周期 `check_cycles(fpcvt)` **0 FAIL**（转换/取整/scaleB 实际 **5**，比较/最小最大 1、classify 2）；回归 `arith` 11237 PASS、`fma` 630 PASS、`arith check_cycles` 0 FAIL（add/sub/mul 7、fma 10、div 28/57）；两个 self-test PASS；注入 stage（Stall 4→3）func=1/cyc=1、sem（RUP）func=1/cyc=0，`cp`+md5+`touch` 重建还原后 func=0/cyc=0，sim md5 `0feaa987…` 复原。

**修改文件**：本任务书；`components/chipyard/{changelog.md,series}`；`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingCore,WumingFP}.scala.patch`；随 010 前置带入的 `.../WumingFPTimingHarness.scala.patch` 与 `tools/chipyard/fpcvt/*`（本任务改 `check_cycles.py` 的 N1/N2 64/128→256/512、`cycles_design.json` 2→5）。`spec/`、`contracts/`、版本号未动。

**验收结果**：独立单元综合（10 ns、routed）：`WumingFPConvert` 15.10→**8.00**、`WumingFpMisc` 18.49→**8.16**、`FpScale fo` 17.71→8.16、`RecFNToIN fo→64` 9.35→7.64，其余 ≤7.64；比较/classify 不变。SoC 50/100 MHz **routed**（两档 `vivado.EXIT=0`；stdout 有 `route_design completed successfully`、`M19_CHIPYARD012 FLOW_OK freq=50/100`、`Exiting Vivado`；`routed.dcp`/`timing_route.rpt`/`util_route.rpt`/`top_paths.rpt` 齐）：50 **WNS −13.435 / TNS −303499.969 / LUT 96172 / FF 37486 / BRAM 192 / DSP 74**；100 **WNS −20.965 / TNS −762622.438 / LUT 97647 / FF 37494 / BRAM 192 / DSP 74**。100 MHz 判据未达（缺口 20.965 ns）：worst path `qBeat_5→rf/ra_28` 30.751 ns / 51 级，链上 `core/alu/io_lo12__5..8` 为 4×DSP48E1 级联（整数 ALU 64×64 乘法写回）；两档 top-100 startpoint 全为 `qHead/qBeat`，**转换族已不在任何 top 路径**。

**新发现/坑**：① 5 拍指令在 64/128 镜像下 `check_cycles` 读 5.094（6 拍填充偏移 / 64），N1/N2 提到 256/512 后为 5.000；② 首版 3 级（2 内部分界+输出）实测 cvt 8.36 / misc 9.25 / sclb 9.04，4 级后 8.00 / 8.16 / 8.16；③ FpRound 的 `place` 级在首版 4 级里仍 9.09，需 `place`/round/encode 各占一级；④ `RegNext` 未定型宽度在 `place`/`msbIndex` 的 `getWidth` 抛 unknown，须显式 `Reg(UInt(w.W))`；⑤ 任务分派说 010 在 master 与事实不符（见待裁定）。

**遗留问题**：① **100 MHz WNS 未达 0**（−20.965，缺口 20.965 ns）⇒ 剩余锥为整数 ALU 乘法写回（4×DSP48E1 级联，非转换族），建议另立整数乘法切段任务；② `WumingFPUnitHarness` 未适配流水（见待裁定）；③ 010 合并顺序待裁。
