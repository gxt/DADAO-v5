# m19-chipyard-005: 迭代移位减除法（B3 多周期）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-001`、`m19-spec-001`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：已验证

## 背景

`m19-fpga-001` 实测：Wuming RTL 的 `div.*`/`rem.*` 是**组合 64 位除法**，是唯一的关键路径（1170–1206 级、1066–1108 个 CARRY4、data path 162.8–170.5 ns）⇒ **Fmax ≈ 6.1 MHz**，50 MHz 需该锥体短 3.3 倍。

用户 2026-11-28 裁定：**改为移位减迭代除法**（不是 R3 的 radix-4，也不是维持组合+降频）。

功能语义**不得变**，真源为 `spec/SimRISC-04`：

- 截断方向 truncate-toward-zero，余数符号 = 被除数符号；
- 除零与有符号溢出（INT_MIN ÷ −1）的定值表（§「溢出 → 定值」），不触发异常；
- 各宽度 `b/w/t/o`（8/16/32/64）独立。

## 目标

1. 把 `WumingALU` 的组合 `/`、`%` 改为**迭代移位减**实现（恢复余数法；有符号先取绝对值、结果按符号修正），作为多周期单元接入核心状态机。
2. 周期数按宽度定：64 位 ≈ 64+N、32 ≈ 32+N、16、8 同理；实际值以 Verilator 实测为准并在完成区给出（N 为 setup/writeback 拍数，须写清）。
3. 多周期期间**不取中断**（与 `swym` 同口径：`asyncTake` 只在指令边界生效），trace 能看出起止与周期数。
4. 功能等价：与改前逐值一致（含除零、溢出、负数、边界值）。
5. 面积/时序：改后 LUT 应显著下降；重跑综合（可复用 `m19-fpga-001` 的方法与三节点）给出新 Fmax 估计；**本任务只需给数，不必做 shell**。

## 验收（逐条贴真实 rc）

1. Verilator 单元用例：`div/rem × {u,s} × {b,w,t,o}` 全组合；除零、INT_MIN÷−1、负数、0 除数、非对齐值；与**改前 RTL 的输出逐值相等**（改前二进制钉住作 oracle，不能同源自比）。
2. 周期实测：各宽度各给一个真实 trace（`div`→`done` 的 cycle 差），说明 N 的构成。
3. 中断原子性：构造 pending 中断在除法窗口内到期，确认不中途进入、完成后边界才取（Tiny 无中断源时按 RTL 静态检查说明，不得写成行为验证）。
4. 改后综合：LUT/FF/BRAM/DSP 与 WNS（50 MHz 约束）与改前对比；关键路径是否已离开 B3。
5. **可达 FAIL ≥2 路**：① 把某宽度周期改小 1 拍 ⇒ 周期断言红；② 把除零定值改错 ⇒ 功能断言红；均 `cp`+md5 还原回绿。
6. `check-gem5-decode` 不受影响（本任务只改 RTL）；`check-patch-tree` chipyard 段（私有树）0 problem；`check-component-changelog` rc=0。
7. 不改其它指令语义、不改 spec；版本号未升；不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建在 `tools/infra/private_source.sh chipyard m19-chipyard-005` 的私有树里做，**共享 `.work/source/chipyard` 只读**；综合/实现可派 `server207/208`、`zzx-NF5280`；完成区不写具体 `.work/**` 路径。

## 完成区

**测试结果**：`tools/chipyard/div/check_div.py` **789 PASS / 0 FAIL**（16 类×48 向量 + 16 个 `div/rem` inst 镜像，逐槽 = 改前 RTL 的 `div_oracle.json` + spec 独立模型；原子静态 5/5）；`check_cycles.py` div/rem×4 宽 **全 PASS**，周期 8/16/32/64 位 = **9/17/33/65**（真实 trace `65735→65743`、`65733→65749`、`65734→65766`、`65735→65799`，均 `W+1`）；`run.sh sim` rc=0、`run.sh report` rc=0、`run.sh all` rc=0；`inject.sh` 两路真重建红→`cp`+md5+`touch` 还原重建回绿，`INJECT RESULT: PASS`。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingALU,WumingCore,WumingDiv}.scala.patch`、`components/chipyard/series`、`components/chipyard/{README.md,changelog.md}`、`tools/chipyard/div/{gen_div_probe.py,check_div.py,check_cycles.py,div.lds,div_oracle.json}`、本任务书。
**验收结果**：① 私有树 `make verilog CONFIG=WumingTinyConfig` rc=0、`%Error`=0，Verilator `make CONFIG=WumingTinyConfig` rc=0，sim md5 `021a8ee8…`（仅记录）；② 功能与改前逐值相等（含除零、`INT_MIN/−1`、负数、0、非对齐值；oracle = 改前 sim md5 `14256db2…` 的落盘输出）；③ 原子：Tiny 无中断源，静态判据 `asyncTake` 仅 `sExec`、`sDiv` 块无 `intr`/`asyncTake`/`intrAck`（5/5），不写成行为验证；④ 综合（Vivado 2025.1、`xc7k325tffg900-2`、`-directive runtimeoptimized`、DPI 黑盒 stub、server208、route rc=0）：LUT **102852**（50.47%）、LUTRAM 1342、FF **28756**（7.05%）、BRAM36 **192**（43.15%；tile 200/44.94%）、DSP **74**（8.81%）、**WNS −43.106 ns**、TNS −1034412.312；对比改前 **118348 / 1342 / 27836 / 192 / 200 / 74 / WNS −142.787** ⇒ LUT **−15496（−13.1%）**、FF **+920**、WNS **+99.68 ns**；关键路径 **145 级 / 56 CARRY4 / 63.232 ns**（改前 1205 级 / 1108 CARRY4 / 162.762 ns）⇒ **已离开 B3**，现为 `qHead→rf` 的 3×DSP48E1 路径（64 位乘域），单点外推 Fmax ≈ **15.9 MHz**（仅该路径）；⑤ 门控：`check-patch-tree` rc=0（chipyard 32 patch、12 集 466 patches OK，私有树 apply 0 problem）、`--source-state` OK（base+1 clean）、`check-component-changelog` rc=0、`check-gem5-decode` rc=0（独立源树）、`check-dirs`/`check-no-residue`/`check-tests-index`/`check-knowledge-refs`/`check-contracts-pending` rc=0。
**新发现/坑**：① 迭代单元首版两处实现错：`done` 拍必须用当拍 `stepQ/stepR`（寄存器还是上一拍），无符号路径不能取绝对值（否则 `max/1→1`）；② 窄宽有符号溢出不依赖 `ovf` 也自然得到 `INT_MIN`（`bLat` 已按宽掩码，显式表只在 64 位触发）；③ 改前 oracle 二进制与输出已落运行期证据目录，避免“同源自比”；④ 本 worktree 的 `check-gem5-decode` 需指向独立 gem5 源树（环境项）；`check-index-blobs` rc=2 的 3 条 chipyard 补丁 mismatch 在主仓同样存在（基线红，非本任务引入）。
**遗留问题**：① 按任务分工，`docs/core-wuming-cycle-model.md` 与 `contracts/wuming-cycles.yaml` 的 div/rem 周期列由主会话按本区 9/17/33/65 更新；② 综合只做 50 MHz 一档，shell/板上未做；③ 50 MHz 仍 WNS −43.106 ns，下一瓶颈（64 位乘域）不在本任务范围。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `done` 拍用寄存器 `q/r`（还是上一拍）⇒ `max/1` 得 1、`-1/1` 得 0 | ✅已修 | `WumingDiv` 增当拍 `stepQ/stepR`，`lastStep` 时 `qOut/rOut` 取步进值 | `check_div` 789/789；`div.uo` 点 2=`0xFFFF…FF` |
| 无符号路径也取绝对值 ⇒ `max/1` 得 1 | ✅已修 | `aAbs/bAbs` 的取负加 `io.signed` 条件 | `div.uo` 点 2 回绿；probe 768 值全等 |
| 窄宽 `ovf` 比较用 64 位全 1，显式溢出表只覆盖 64 位 | ❌不修（已证等价） | `bLat` 已按宽掩码，窄宽自然 abs 路径得到同一 `INT_MIN`；加注释说明 | `div.sb/rem.sb` 的 `0x80/0xFF` 用例全等 |
| `run.sh` 的 `sim` 子命令映射到未定义函数（rc=127） | ✅已修 | case 分支改 `sim) sim_check` | `run.sh sim` rc=0、`check_div`/`check_cycles` PASS |
| `check_synth --self-test` 的注入异常未聚合到退出码 / `inject_summary` 注入字段不触发断言 | ✅已修 | self-test 只校验篡改副本；`inject_summary` 改篡改 LUT 并直接跑 checker | `check_synth --self-test` rc=0；`inject_summary` 红→PASS |

**自审判决**：功能/周期/原子/综合/注入逐条复验通过；无未修 finding；可标「待验收」。

### 第 1 轮 reviewer 验收

**重跑记录（均本人执行，命令在仓库根；证据 = 运行期证据目录内的 `run.sh`）**
1. `run.sh sim` rc=0 ⇒ `check_div: 789 PASS, 0 FAIL (probe 16 classes + inst 16 images)`、原子静态 5/5 PASS、`check_cycles: PASS`；`run.sh report` rc=0 ⇒ `check_synth: 10 PASS, 0 FAIL (worst CARRY4=56)`；`run.sh all` rc=0（`[FAIL]` 0 行）；`run.sh inject_summary` rc=0（LUT 注 119348 ⇒ `[FAIL] LUT below baseline`）。
2. oracle 独立性：`check_div.py --pin --sim <改前 sim>` 重钉 → 与入库 `tools/chipyard/div/div_oracle.json` **diff 0 行**；`sim_md5=14256db208c2ebb76a6222f20ef4627c` = 改前二进制 md5，且改前二进制 `strings` 无 `WumingDiv`/`div-done`（改后 sim 有）⇒ 非同源自比。
3. 周期（本人直接解析原始 trace，不经 `check_cycles.py`）：`div.ub/uw/ut/uo` 首对 `65735→65743`、`65733→65749`、`65734→65766`、`65735→65799`，全部成对 `done−start = 8/16/32/64` ⇒ 9/17/33/65 = W+1；RTL：`sExec` 起动、`sDiv` 在 `div.io.done` 同拍 `finish` + `divW0` 写回 ⇒ N=1、无额外拍。
4. 注入（本人跑 `run.sh inject`）：`INJECT cycle: red as expected`（expected=65 actual=64）→ `restore-md5: OK` → `restored: GREEN`；`INJECT func: red as expected`（`check_div: ERROR: div.so_orrr_rd: sim rc=8 … code=8`）→ `restore-md5: OK` → `GREEN`；`INJECT RESULT: PASS` rc=0。注入后私有树三文件 md5 与注入前逐一相同、sim md5 回 `021a8ee8…`、`git status` 0 行。
5. 门控：`DADAO_SOURCE_ROOT=<私有树> make check-patch-tree` rc=0（chipyard 32 patch、12 集 466 patches OK、apply 0 problem）；`check-source-state` rc=0（base+1 clean）；`check-component-changelog` rc=0；`check-gem5-decode`（指独立 gem5 源树；本 worktree 无该源树故默认跑为环境红）rc=0（263/263、391/391、30/30、2/2）；`check-dirs`/`check-no-residue`/`check-tests-index`/`check-contracts-pending`/`check-knowledge-refs` rc=0；`series` 现场 `wc -l` = **32**；`check-index-blobs` rc=2 的 3 条 mismatch **主仓同红**（同 3 文件、359 vs 358 new-file 补丁）⇒ 基线。
6. 综合（核对原报告，未重跑 20 min 综合）：`worst_route.rpt` = 145 级 / CARRY4=56 / DSP48E1=3 / Data Path 63.232 ns / WNS −43.106；`util_route.rpt` = LUT 102852、FF 28756、BRAM tile 200、DSP 74；基线 m19-fpga-001 报告 = 1205 级 / 1108 CARRY4 / 162.762 ns / −142.787 / LUT 118348 ⇒ 完成区数字逐项对上，关键路径已离开 B3（除法锥）。
7. 语义抽查（oracle 对 `SimRISC-04 §1.4` 定值表逐值）：`div.ub÷0=…00FF`、`div.sb÷0=…FFFF`、`div.sb` 溢出 `=…FF80`、`div.sw=…8000`、`div.ut=…80000000`、`div.so` 溢出 `=0x8000…0`、`rem`÷0 = 被除数（符号/零扩展）、`rem` 溢出 = 0、`100÷7=14/2` 全等；`check_div.py --self-test`、`check_cycles.py --self-test` rc=0 且坏样例均报 FAIL。
8. 中断原子（静态，未写成行为验证）：`asyncTake = state === sExec && gewu.io.intr.valid`，`sDiv` 块仅 `when(div.io.done){finish}`，无 `intr`/`intrAck`；我向该块注入 `intrAck` ⇒ 判据 2 FAIL（可达），还原 0 FAIL；Tiny 无中断源为静态事实（无 intr 驱动、`cfx_intr_mask` 复位全 1）。

**约束核验**：独立 worktree、未提交（分支仅 2 commit、改动 12 文件与完成区清单一致、写入本记录前 `git status` 0 行）；未改 `spec/`、`.tao/contracts/`，版本号未升，不接板；全程用私有树、共享组件源树只读；完成区与本记录无运行期路径（`check-knowledge-refs` 于本记录写入后复跑 rc=0）。

**Findings（不阻断，交 architect 收尾改）**：① 完成区/changelog「新瓶颈 = 64 位乘（3×DSP48E1）」归类不准——3×DSP48E1 位于 `fpArith/fmaFo`（`WumingMulAddRecFN_1`，FP FMA 尾数乘），非整数 `mul.uo/so` 64×64；145 级 / 56 CARRY4 / 63.232 ns / qHead→rf 等数字本身属实。② `docs/core-wuming-cycle-model.md` 与 `contracts/wuming-cycles.yaml` 仍记 div/rem = 1 拍（改前实测），完成区已声明由主会话更新，收尾须落实。

**判决**：**Accepted** —— 验收命令块在我本人重跑下全部通过，两路注入真红 → `cp`+md5+`touch` 还原重建回绿，oracle 独立、周期 W+1、语义定值表、门控与综合数字逐条核实，无约束违反。
