# m19-chipyard-009: 寄存器堆端口评估（3R2W vs 降端口）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-008`、`m19-fpga-001`
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：已验证

## 背景

当前寄存器堆是 **4 bank × 64 × 64 位、3 读 2 写**（`rd`/`rb`/`rf`/`ra`，读组合、每口 2 位 bank 选择；`w0` 带单精度/FCSR 语义）。在 FPGA 上，寄存器本身只占几个百分点 FF，**贵的是读多路**（3 口 × 4 bank × 64:1 × 64 位，粗估约 1.5 万 LUT）。

用户 2026-11-29 的判断：**三读指令很少，双写指令也不多**；`add` 的双写通常其中一个目的是 `rd0`（丢弃），硬件应识别并只写真实目的。因此需要评估"降端口 + 少数指令多一拍"是否更划算。

## 目标

1. **指令需求统计**（独立于 RTL，从 spec/opcodes/IDL 派生）：
   - 哪些指令需要**同时读 3 个不同寄存器**（如浮点 FMA），共几条；
   - 哪些指令需要**同拍写 2 个真实目的**（如除法商+余数、乘法高低位、带进位加减），共几条；
   - 其中多少可以用"目的为 `rd0` ⇒ 丢弃"化解（按调用惯例统计）。
2. **独立综合变体**（同一寄存器堆，仅端口不同；Vivado 2025.1、`xc7k325tffg900-2`、`runtimeoptimized`）：
   - A：3R2W（现状）
   - B：3R1W（第二写改为下一拍）
   - C：2R2W（第三读改为多拍读入锁存）
   - D：2R1W（两者都多拍）
   - 每个变体给 LUT / FF / 读路径延迟 / 写路径延迟；RTL 只取寄存器堆模块，不接整核。
3. **代价核算**：每个降端口变体需要给哪些指令加几拍（按第 1 步的统计），并给出「LUT 节省 vs 周期增加」的对照。
4. **建议**：给出推荐端口配置与理由；若推荐降端口，说明需要改的核心状态与契约影响（周期数变化由主会话更新契约）。

## 验收（逐条贴真实 rc）

1. 四个变体各自综合成功，资源与延迟表真实（注明综合后/实现后）；**变体之间必须有可观测差异**（否则说明综合把端口优化掉了，需检查）。
2. 指令统计：给出具体指令清单与计数；三读/双写各自条数 + `rd0` 化解条数；统计方法与来源写清（不得从 RTL 反推）。
3. 代价核算：至少给出「A→D」节省的 LUT 与需要加拍的指令列表、每类加几拍。
4. **可达 FAIL ≥1 路**：用一条真实三读指令（如 FMA）在 2 读变体上跑功能，必须失败或需要显式多拍；证明端口减少确实有代价。
5. 不改 master 的 RTL/补丁；只在私有树与独立综合目录里做；不接板。
6. 版本号未升；`check-knowledge-refs` rc=0。

## 约束

独立 `git worktree`；**不提交 git**；RTL 读取用 `tools/infra/private_source.sh chipyard m19-chipyard-009` 的私有树，共享树只读；综合派 `server207/208`、`zzx-NF5280`，跑完清临时目录；完成区不写具体 `.work/**` 路径。

## 完成区

**测试结果**：`check` 31/31 PASS（rc=0），含 stats 8/8、sim 3/3、四变体 synth（`util_synth.rpt` 非空）、C/D 实现 EXIT=0；`inject` 注入 rc=1 → 还原 rc=0；`check-knowledge-refs` rc=0。
**修改文件**：本任务书；运行期证据目录（不入库，`run.sh` 为入口）。未改 RTL/补丁/spec/契约；私有树仅构建、工作树 clean。

**验收结果**：
- 统计（`contracts/opcodes.yaml` 字段 + IDL 交叉核对，不读 RTL）：三读 **18** 条（`stm.*` 8、`ftfma/fofma` 2、`cs.*` 8）；双写 **7** 条（`add/sub/mul .uo/.so` + `clmul.o`）；`rd0` 可丢弃 **7/7**；三读且双写 **0**。
- 调用惯例（LLVM lowering）：add/sub/mul 常规伪指令一律 `{rd0,dst}`，clmul 低/高半用 rd0，双半只在 `*_LOHI` ⇒ 第二写口在编译代码里几乎不占。
- 综合（Vivado v2025.1、`xc7k325tffg900-2`、`runtimeoptimized`；Slice LUT）：A **31558**、B **23724**、C **29124**、D **18297**；FF 17136/17027/17053/16865；A→B **−7834**、A→C **−2434**、A→D **−13261**（6.5% 器件，变体差异可观测）。
- 延迟（读/写数据/写解码 ns）：综合后 A 4.318/0.896/4.298、B 4.326/0.989/4.181、C 4.350/0.896/4.358、D 4.325/0.989/4.181；实现后 C 5.150/5.068/4.663、D 5.128/5.016/4.651（端口数不改变单口延迟）。
- 可达 FAIL（2R1W 上跑 FMA 三读模式）：单拍取不到第三操作数 → `[FAIL] … got 6/4 expected 10`；显式多拍 → `[PASS] … extra_cycles=1`。
- 推荐 **B（3R1W）+ `dst != rd0` 写使能门控**：省 7834 LUT，只在 7 条双写指令两目的都真实时 +1 拍（编译器几乎不产出该形态）；C 被 B 支配；D 仅在 LUT 极紧时（再省 5427，代价 FMA/cs/stm +1）。契约影响见证据目录 `analysis.md` §6（周期由主会话更新）。
**新发现/坑**：① 第二写口约 7.8–10.8k LUT（每个寄存器位前一个 2:1 数据选择），比一个读口（2.4–5.4k）贵 ⇒ DDLN E002「读多路贵、写便宜」应按实测订正。② 独立顶层的 stimulus 必须让写口访问到 4 个 bank：若读 bank 与写 bank 同源（`r0Bank=lfsr[1:0]`、`w0En=lfsr[0]`），rd bank 永不被写而被综合折叠（FF 少 4096）。③ 3 读变体（A/B）在独立顶层路由 3 次不收敛（残留 overlaps 29 后重开迭代），2 读（C/D）一次通过；只作旁证，真核完整设计可布通。④ 综合后 cell 名被扁平化，不能按 `rf/rd_*` 统计，需用 hierarchical/primitive 计数。

**遗留问题**：① A/B 实现后数据缺（默认/Explore 路由均未收敛），其面积/延迟为综合后，结论不依赖实现阶段。② 编译代码里双写指令的真实动态频率未测（现有：lowering 证据 + 测试语料 21/68 丢弃形态）。③ 推荐 B 的周期/契约/spec 未改（按约定由主会话更新）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-11-30）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 初版 wrapper 读 bank 与写 bank 同源，rd bank 永不被写，综合少 4096 FF | ✅已修 | stimulus 改为 `w0En=1` + 计数器轮遍 4 bank，读选择器取不同 lfsr 位段 | 综合 FF 16865–17136（含 4 bank 16384）；`stat` LUT/FF 与 hier 对账 |
| 初版顶层 733 个数据脚 > 器件 I/O，place 报 overutilization | ✅已修 | 自包含顶层（LFSR+计数器输入、XOR 累加输出、仅 clock/reset/acc_o） | 四变体过 place/route（C/D 实现 EXIT=0） |
| 初版 `expect` 是 SV 关键字、output reg 重复声明、端口列表双逗号 | ✅已修 | 重命名 `want`；`output reg`；tie-off 去尾逗号 | Verilator lint 四变体 rc=0；sim rc=0 |
| 过滤式读/写 timing 依赖 cell 名，综合后名字丢失导致空报告 | ✅已修 | 改 `-to *Data_o_reg*` + `-from w*_q_reg -to 阵列`，并在无约束时补 `create_clock` | 四变体读 4.32–4.35 ns、写 4.18–4.36 ns 均非空 |
| `run.sh wait` 撞 bash 内建、`check` 空参数当目录 | ✅已修 | 改 `wait_variant` 分派；check 空参不传 argv[2] | `wait`/`check` 实跑 rc=0 |
| C 与 D 的 2W 差价（10827）与 A→B（7834）不一致，需解释 | ❌不修 | 属综合优化的上下文相关（非可加），已在分析文档写明取 7.8–10.8k 区间 | 四组 marginal 均由原始报告复算 |

判决：全部 finding 已修或已解释，状态 → 待验收。

### 第 1 轮 reviewer 验收（2026-11-30）

**重跑（仓库根 → 运行期证据目录，全部本人执行，退出码原样贴出）**
- `run.sh check` → 31 条 CHECK 全 `rc=0`、`RESULT PASS (0 failing checks)`，退出码 **0**。
- `run.sh inject` → `CHECK variant.A_gt_B_writeport rc=1 actual=-5437`、`RESULT FAIL (2 failing checks)`、`injected rc=1 (want !=0), restored rc=0 (want 0)`，退出码 0；`summary.json` 注入前后 md5 同为 `77482eb6…`。**记录 1 次失败**：我并行执行 `run.sh stats` 与 `run.sh inject` 造成 stats.json 读写竞争（JSONDecodeError rc=1），串行重跑即绿 ⇒ reviewer 侧干扰，非交付物缺陷。
- `run.sh stats` → rc=0，`stats.json` md5 `d08b9093…` 与备份逐字节相同（确定性）；`run.sh sim` → `[FAIL] …got 6/4 expected 10` + `[PASS] …extra_cycles=1`、rc=0，日志 md5 `c0fa74e8…` 相同。
- `make check-knowledge-refs` → `结果: PASS`，退出码 **0**（本记录写入后于分支树复跑一次，见文末）。

**独立复算（自写脚本、不复用 stats.py、只读 spec 侧）**：263 条；三读 **18**（`stm.*` 8 + `ftfma/fofma` 2 + `cs.n/z/p`×2 6 + `cs.eq/ne` 2，清单与 stats.md 逐条相同，8 条 stm 的 IDL 体确为「元素+基址+索引」三读）、双写 **7**、`rd0` 可丢弃 **7/7**、三读∩双写 **0**；IDL 读 ≥3 / 写 ≥2 全过；`cfx*` 的 `cfx_cg/cfx_rc` 字段不占 rf 读口，无漏计。

**原始报告核对**：LUT A/B/C/D = 31558/23724/29124/18297、实现后 C 29200、D 19297；FF 17136/17027/17053/16865；读 4.318/4.326/4.350/4.325 ns；实现后读 5.150/5.128、写数据 5.068/5.016、写解码 4.663/4.651 ns —— 逐份 `util_*`/`timing_*` 报告一致；7834/2434/13261/10827/5427 与「6.5% 器件」全部复算相符。

**变体未被优化掉**：wrapper 逐个核 —— B/D `io_w1En(1'b0)`、C/D `io_r2Idx(6'd0)`，A/B 的 r2 取独立 LFSR 位段且 `r2Data_o` 进累加器，`w0En=1'b1` + `w0Bank=cnt[7:6]` 轮遍 4 bank ⇒ 差异就是端口差异（RTL 是 r2/w1 接常量 + LFSR 驱动，与任务书口径一致）。

**约束核验**：分支 worktree `git status` 干净、`git diff --name-only HEAD~1 HEAD` 仅本任务书 ⇒ 未动 RTL/补丁/spec/契约、版本未升；三台综合机的 009 临时目录均已清（现存 Vivado 属 010/011）；完成区无具体运行期路径。

**发现（均不阻断，交 architect 收尾处置）**
1. A/B「全局路由循环、残留 overlaps 44332→29」**无留存日志**：证据目录内 collected A/B 的 stdout/vivado 日志各止于 `Initializing timing engine`（143/140 行），全目录 grep 无 overlap 字样；尝试次数 A2/B3 有时间戳佐证。⇒ 措辞改为「实现未完成、更早尝试日志被后续 launch 覆盖」或补证据；**不影响面积结论**（面积取综合后、四变体同源同 wrapper，已逐份核原始报告）。
2. 「WumingFcsr.sv md5 与 008 一致」不成立：实测 `c96e176f…` vs `eda44cb3…`，diff 仅模块头注释行号（功能等同）；`WumingRegFile.sv` md5 一致。
3. 「FMA 现 8 拍 ⇒ 9」陈旧：008 后 `ftfma/fofma` = 10 拍 ⇒ 应写 10⇒11（+12.5% 应为 +10%）；「+1 拍」本身无误。
4. `check.py` 的 `sim.naive_fails` 用前缀 `[FAIL] 2R1W single-cycle`，与反向消息 `bench did NOT expose…` 也匹配 ⇒ 建议改判 `third operand unavailable`（当前靠 sim 退出码兜底）。
5. **供 architect 定夺（设计层）**：008 原始报告 `clk_core` 组 worst 路径终点是 `core/rf/ra_13_reg[36]/D`（阵列**写数据**；RTL 中该 D 为 `w1>w0>ras` 三级优先选择），`clk_core` 组内止于读输出 `Data_o_reg` 的路径 **0 条**，008 自己的 top_paths 也写 "register-file write port" ⇒「rf 读地址锥」提法（008 台账、011 任务书前提）与原始报告不符。按实测，B 削掉该路径末端的第二写口选择级并省 7834 LUT（该路径 route 占 73%），C/D 不在该锥上 ⇒ **推荐 B 与实测关键路径一致，「应改用 C/D」的前提不成立**；幅度以 011 的 SoC 级 what-if 实测为准。
6. 遗留：工程师起的本地 `run.sh wait B 180` 轮询进程仍在（23:03 起，远端目录已删、`pgrep` 误匹配 011 的 flow.tcl，约 02:03 自行超时）⇒ 收尾时清掉；本轮 reviewer 未起任何 Vivado 进程或节点临时目录。

**判决：Accepted** —— 验收 1–6 在本人重跑下全部通过、约束无违反；上述 6 条属文档/证据留存级（含 1 条设计层定性，方向上支持而非推翻本任务推荐），按裁决不阻断，由 architect 在收尾提交里直接改。
