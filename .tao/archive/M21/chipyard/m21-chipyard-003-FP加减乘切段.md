# m21-chipyard-003: FP 加减/乘切段 + FMA 舍入级再切（冲 100 MHz）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-002`、`m19-fpga-001`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：已验证

## 背景

按 `docs/DDLN/E-核芯设计/DD-E006-核芯设计--面积频率与延迟.md` 的单元角色判据（超周期倍数只作校核）：

- `m21-chipyard-002` 把 FP FMA 切成 7 段（8 拍）后，关键路径转到 **FP 加减 `WumingAddRecFN`（56–58 ns，142–143 级）**；FMA 自身 S6（舍入）单级 **11.54 ns**，把单级上限压到 ≈87 MHz。
- 目标 **100 MHz**（50 MHz 回退档），两档并测，**100 MHz WNS ≥ 0** 为通过判据。
- 用户 2026-11-29：按 DDLN D011 的判据，FP 加减/乘属「复用 + FP 主路径」⇒ **切段**，不用 MCP。

## 目标

1. **FP 加减**（`WumingAddRecFN`，`ftadd/ftsub/foadd/fosub`）切段：先按逻辑边界评估每级延迟（目标 ≤8 ns），预计 4–5 级；加 `sFpAdd` 等待状态，写回在 `done` 拍，多周期不采样中断。
2. **FP 乘**（`WumingMulRecFN`，`ftmul/fomul`）切段：预计 3–4 级；同一状态机口径。
3. **FMA S6（舍入）再切一级**：把 11.54 ns 降到 ≤8 ns，使 FMA 单级上限不再卡在 87 MHz。
4. 周期契约由主会话在定稿后批量更新（本任务只给实测值）。
5. 综合（Vivado 2025.1、`xc7k325tffg900-2`、`-directive runtimeoptimized`、DPI stub）：**50/100 MHz 两档并行**，**100 MHz WNS ≥ 0**；否则给出剩余关键路径、缺口 ns、所需改动。

## 验收（逐条贴真实 rc）

1. 功能等价：改前 RTL 钉 oracle；FP 加减/乘覆盖 NaN/±∞/0/次正规/4 舍入方向/两格式；FMA 回归；逐值相等（禁止同源自比）。
2. 周期 trace：`ftadd/ftsub/ftmul/…` 新旧对比；`ftfma`/`fofma`、`ftdiv`/`fodiv` 不回归。
3. **可达 FAIL ≥2 路**：① 某 lane 少一级 ⇒ 周期断言红；② 舍入/NaN 语义改错 ⇒ 功能断言红；均 `cp`+md5+`touch` 还原并重建回绿。
4. 综合：**100 MHz WNS ≥ 0**、50 MHz 同时为正；给 LUT/FF/DSP/BRAM 与关键路径归属。
5. 中断原子性：静态判据（Tiny 无中断源），不得写成行为验证。
6. `check-patch-tree`（私有树）chipyard 段 0；`check-component-changelog` rc=0；`check-gem5-decode` 不受影响。
7. 不改其它指令语义、不改 spec、版本号未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m21-chipyard-003` 的私有树，共享树只读；综合可派 `server207/208`、`zzx202`（两档并行），跑完清临时目录；完成区不写具体 `.work/**` 路径。

## 完成区

**测试结果**：`run.sh self` rc=0（两组 self-test 均 PASS）；`run.sh func` rc=0：`check_arith` **11237 PASS/0 FAIL**（6 类 × 117 对 × 4 舍入方向 = 24 个 ≤124 向量镜像（702 对 / 2808 向量）；独立模型 + **改前 RTL** `arith_oracle.json`，sim md5 `0aeebfb3…`）、`check_fma` **630 PASS**（FMA 回归）、`check_mul` **808 PASS**（整数乘回归）；`run.sh cyc` rc=0：`ftadd/ftsub/foadd/fosub/ftmul/fomul` **7** 拍（原 1）、`ftfma/fofma` **10** 拍（原 8）、`ftdiv/fodiv` **28/57**（不回归），退休差与芯内 trace 两法逐条相等；`run.sh unit` rc=0：`TOTAL failed=0`（add/sub/mul 各 3995 向量、fma 5370 向量，vs hardfloat + 精确 oracle；measured latency 仅列 div/rem）。
**修改文件**：`components/chipyard/patches/.../wuming/common/{WumingFP,WumingCore,WumingFPUnitHarness}.scala.patch`、`components/chipyard/changelog.md`、`tools/chipyard/fp_unit/tb_fp_unit.cpp`；新增 `tools/chipyard/arith/{ieee_arith.py,gen_arith_probe.py,check_arith.py,check_cycles.py,arith_oracle.json,cycles_expect.json}`；本任务书。证据脚本为运行期证据目录内 `run.sh`/`inject.sh`。
**验收结果**：① 综合（Vivado 2025.1、`xc7k325tffg900-2`、`-directive runtimeoptimized`、DPI stub、207/208 并行，两档 `FLOW_OK`）：**100 MHz WNS −26.874 ns**（TNS −937291.938）、**50 MHz WNS −16.885 ns**（TNS −423230.094；改前 −37.874，改善 20.99 ns）；LUT 96067/94952、LUTRAM 1342、FF **32293**（007 为 30290）、BRAM36 192、DSP 74。② **100 MHz 判据未达（缺口 26.874 ns）**：top-100 全部为 `qHead/qBeat → rf`（100 MHz worst 36.702 ns、104 级、44 CARRY4，logic 9.91/route 26.79；端点 `rf/ra_13_reg`，cell 全在 `gewu`+`rf/fcsr` 的读地址/索引锥）。**cell 级归属只核到 worst 10**（`worst_route.rpt`：这 10 条无任何 `WumingAddRecFN`/`WumingMulRecFN`/`WumingMulAddRecFN`/`fpArith`）；top-100 的 startpoint/slack 与 worst 10 同族（`qHead/qBeat→rf`，slack 带宽仅约 0.1–0.2 ns），据此**推断** top-100 亦无 FP 单元，未逐条做 cell 归属 ⇒ 剩余路径属本任务范围外（007 的 top-100 起点同样是 qHead/qBeat→rf）。③ 每级延迟（独立 10 ns 约束、routed）：add 6 级 S1 8.82 / **S2 9.56** / 舍入 A2 8.15（余 <7.6）；mul 6 级最深 **7.52**（乘积专用规格化后）；fma 9 级 S1 **9.41**、S3 **9.19**、S4 8.31、S5 8.27、舍入 A2 8.01（原 S6 **11.54 → <7.3/8.01**）。④ 可达 FAIL：少一级流水 ⇒ func rc=1 + cyc rc=1；舍入/NaN 语义改错 ⇒ func rc=1、cyc rc=0；两路均 `cp`+md5+`touch`（注入时补丁态 `2e384ded…`）真重建后回绿（func/cyc rc=0，sim md5 `48c78add…`）。F4 订正仅改注释：最终源 `a97530f…`，备份已刷新，重建后 sim md5 仍 `48c78add…`，func/cyc 复跑 rc=0。⑤ 中断原子性为**静态判据**：`sFma` 由 `check_fma` 的 8 项 atomicity 静态断言覆盖；`sFpAdd`/`sFpMul` 另由补丁文本核对覆盖（两个等待态均不采样 `gewu.io.intr`、不置 `intrAck`，只在 `done` 后 `finish`），**未作行为验证**（Tiny 无中断源）。⑥ 门控：`check-patch-tree` rc=0（12 集 466 patches、私有树 apply 0 problem）、`check-component-changelog` rc=0、`check-gem5-decode` rc=0（263/263、391/391、30/30、2/2）、`check-dirs`/`check-no-residue`/`check-tests-index`/`check-knowledge-refs`/`check-contracts-pending` rc=0。⑦ 不改 spec/契约、版本号未升、未接板、未提交 git。
**新发现/坑**：① 100 MHz 的新拦路者是**既有** `qHead/qBeat → rf` 读地址/解码锥（36.7 ns，与 FP 无关）；FP 加减/乘/FMA 已全部离开 top-100。② `SIG_BEGIN` 的槽地址是 12 位有符号偏移（≤255 槽/镜像）⇒ 探针必须按 ≤124 向量分片。③ 组合用户与流水用户必须共用同一舍入原语：`split=0` 保持旧语义、`split=2` 才插寄存器；否则转换/除法语义会变。④ 两个归一化尾数之积的 MSB 只有 `2s-2/2s-1` 两个位置，S3 可用常数移位取代 106 位 CLZ（mul S3 8.72→<6.2）。⑤ 单元 bench 的 add/mul 走 `slowStart/done` 后，`tb_fp_unit.cpp` 的 `is_slow` **和** `has_hf` 都要纳入 25–27/29–31，且 `io.hfValid` 要拉高，否则 hardfloat 侧恒为 0。⑥ 钉 oracle 必须用**未改动的**独立私树（本次 `m21-chipyard-003-pin`）：在原私树里边编译边改源码会使 pre-change 构建失败。⑦ `inject.sh` 的 clean 备份原先只在首次生成：同一证据目录再跑注入时，`save_clean` 会把手工改过的源树还原到陈旧中间版（F4）。已改为：源 == clean 时每次刷新备份，源 != clean 时拒绝注入并提示先 `restore`。
**遗留问题**：① 100 MHz WNS 未达（−26.874），剩余关键路径是 `qHead/qBeat→rf` 读地址/解码锥，需在后续任务（009/010）流水/重定时该锥或改写 rf 读地址选择；本任务范围内再加流水级不会改变该路径。② add S2（9.56）、FMA S1/S3（9.41/9.19）在单元级 10 ns 约束下略超 8 ns 目标，但均不在 SoC 关键路径上；如后续复查需要，可在 add 的 place/add 与 FMA 的 S1、S3 各再插一级（会再 +1/+2 拍）。③ 周期契约（`contracts/wuming-cycles.yaml`、`docs/core-wuming-cycle-model.md`、gem5 周期模型）待主会话按 ISS-546 批量更新：add/sub/mul 7、fma 10。④ 未接板、未跑 shell；Vivado 仅到 route。


## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| pre-change oracle 没有独立树：在原私树里一边编译一边改源码，首轮 `make verilog` 在 16:01 编译到半改的 `WumingCore` 而失败 | ✅已修 | 新建 `m21-chipyard-003-pin` 私树（manifest base + 入库补丁）专门钉 oracle；改动的树另建 | pin sim md5 `0aeebfb3…`；`check_arith --pin` 与 `check_cycles --pin` rc=0，pre-change 周期 1/1/8/28/57 |
| `SIG_BEGIN` 1096 槽超出 12 位有符号偏移（`st.o` 8688 outside imms12） | ✅已修 | 探针按 31 对/镜像分片（≤124 向量），24 个镜像；`gen_arith_probe` 增 `parts()` | pin + check 全部镜像跑通；11237 PASS |
| 模型把 `ftsub` 当 `add` 且 ft 高半写入用错（`PRESET>>32` 未左移）⇒ 首轮 1917 FAIL 全是模型错、非 RTL 错 | ✅已修 | `CLASSES` 的 ftsub/fosub 用 `sub` op；`high_half=PRESET` | 重跑 11237 PASS/0 FAIL；oracle 未变（只比 observed slots） |
| 舍入级切一刀后 A 半仍 9.45 ns（>8） | ✅已修 | `split: Int` 改为 0/2 两级内部寄存器：A1 对齐+drop、A2 掩码+增量、B pegging/编码 | add/fma 的 A2 8.15/8.01，A1/B 均低于报告截断；FMA 原 S6 11.54→两半 |
| mul 的 106 位 CLZ+变长移位使 S3 8.72 ns | ✅已修 | `WumingFPAlu.normaliseProduct`：积的 MSB 只有 `2s-2/2s-1`，常数移位 | mul 全级最深 7.52 ns |
| 单元 bench 的 add/mul 改握手后 hardfloat 侧恒 0（`hf=0`，43575 假 FAIL） | ✅已修 | `tb_fp_unit.cpp` 的 `has_hf` 纳入 25–27/29–31；`io.hfValid` 对 add/mul 拉高 | `run.sh unit` rc=0、`TOTAL failed=0`；add/mul 各 3995 向量 hf/oracle diff=0 |
| 编译期两处笔误：`roundMagUp` 重复定义、`rf.io.w0Data` 括号多 2 个 | ✅已修 | stage B 改名 `roundMagUpB`；重写 w0Data mux 并做括号配平 | `make verilog` rc=0（scala 编译 + firtool）；后续 sim/unit 均基于该构建 |
| 写回优先级：`d.isFpArith` 的组合路径会遮住 `fpaW0/fpmW0` | ✅已修 | 引入 `fpPipeOp`，组合 arith 条件改 `!fpPipeOp`；w0 data/idx/bank/ft 加 add/mul 分支 | 周期 trace 与退休差 7 拍一致；功能 11237 PASS |
| `inject.sh` 的「少一级」锚点还停在 5 级版本（v5/v6 改名） | ✅已修 | 锚点改为 `v6 := v5`（add 专用，带 `subR` 上下文） | 注入 stage ⇒ func/cyc rc=1；还原重建后 rc=0 |
| `top_paths.md` 标题沿用 007 | ✅已修 | 标题改 008 | 重跑 `run.sh report` rc=0 |

**自审判决**：功能（11237+630+808）、周期（7/10/28/57）、单元 bench（failed=0）、两路注入与还原、门控均逐条复验通过；add S2/FMA S1/S3 单元级 8.3–9.6 ns 已如实记录但不在 SoC 关键路径；**100 MHz WNS ≥0 未达成（−26.874）**，剩余路径（qHead/qBeat→rf 读地址锥）在本任务范围外，已给出缺口与所需改动 ⇒ 可标「待验收」。

### 第 1 轮 reviewer 验收（2026-11-29）

**重跑记录（reviewer 亲跑；命令在仓库根执行，证据取运行期证据目录内的 `run.sh`/`inject.sh`）**

1. `run.sh self` rc=0；`run.sh func` rc=0 = `check_arith 11237 PASS/0 FAIL` + `check_fma 630` + `check_mul 808`；`run.sh cyc` rc=0 = add/sub/mul **7**、fma **10**、ftdiv/fodiv **28/57**，11 条 `trace==retired` 全 PASS；`run.sh unit` rc=0 = `TOTAL failed=0`（add/sub/mul 各 3995、fma 5370，hf/oracle diff=0）。
2. oracle 独立性：`arith_oracle.json` 的 sim md5 `0aeebfb3…` == pin 私树 sim；pin 树 `WumingFP/WumingCore` 无 `WumingFpAdd/sFpAdd`（改前），改后树有；模型 = 入库 `idl/tools/idl_fp.py` ⇒ 三方不同源，非同源自比。
3. 覆盖：`gen_arith_probe` 6 类 × **117 对**（完成区写 114，见 F1）× 4 舍入方向 = 24 个镜像、2808 向量；`11237 = 4×2808 + 5`（模型+oracle 逐槽 + 5 条指令签名）现场吻合。
4. 综合（reviewer 独立解析运行期证据目录内 `collected/*/out/*.rpt`）：100 MHz WNS **−26.874** / TNS −937291.938、50 MHz **−16.885** / −423230.094；LUT 96067 / 94952、LUTRAM 1342、FF **32293**、BRAM36 192、DSP 74；对账 007 = −46.431 / −37.874 / LUT 102058 / FF 30290；`run.sh check` rc=1（两档判据均未达，如实披露）。
5. 剩余路径：`worst_route` 10 条全 `qBeat_3_reg[1] → core/rf/ra_*|rd_*`，**36.702 ns**（logic 9.910 / route 26.792）、**104 级**、**CARRY4=44**，cell 全在 `core/gewu` + `core/rf/fcsr`、FP 单元 pin 0；`top_paths` 100 条起点全 `qBeat_3_reg`、终点全 `rf`、slack 仅差 0.108 ns ⇒「再加 FP 流水级不改 WNS」**成立**（该锥不含 FP 单元，加级只缩短 FP 路径）。
6. 分级延迟（stage 报告复算 `10−slack`）：add S1 8.815 / S2 **9.555** / A2 8.148；mul S1 6.676 / A2 7.515；fma S1 **9.413** / S3 **9.195** / S4 8.308 / S5 8.268 / A2 8.012；三份报告 200 行截断阈 7.56 / 6.19 / 7.15 ⇒「<7.6 / <6.2 / <7.3」自洽；007 S6 11.54 见 007 stage 记录。
7. 注入（reviewer 亲跑两路）：`inject.sh stage` ⇒ `func rc=1` + `cyc rc=1`（8 FAIL，ftadd=6）；`inject.sh sem` ⇒ `func rc=1`（`SYS_EXIT code=9` = qNaN 用例）+ `cyc rc=0`；两路 `restore-md5 OK`、`run.sh rebuild` rc=0 后 `func/cyc rc=0`。
8. 门控：私有树 `check-patch-tree` rc=0（12 集 466 patches、chipyard 32）、`check-source-state chipyard` `clean=True expected=1`；`check-component-changelog`/`check-dirs`/`check-no-residue`/`check-tests-index`/`check-knowledge-refs`/`check-contracts-pending` rc=0；`check-gem5-decode` rc=0（263/263、391/391、30/30、2/2）。
9. 快照对账：主仓与任务 worktree 的 `git status --porcelain -uall` 与验收前逐行相同（均空）；私有树 `git status` 空（HEAD `b9bf238`），pin 私树同样干净。

**约束核验**：功能 / 周期 / 综合 / 注入 / 门控逐条 ✓；不改 spec 与契约（`wuming-cycles.yaml` 仍 `cycles: 1`、`ISS-546` 在册，留主会话批量更新）✓；版本未升 ✓；未接板 ✓；完成区未写运行期路径 ✓；共享源树只读 ✓；reviewer 未提交 git ✓。

**findings（不阻断，交 architect 收尾订正）**

- F1 完成区与 changelog 的「6 类 × 114 对」实为 **117 对/类**（702 对、2808 向量；`11237 = 4×2808+5` 与 117 吻合），数字笔误。
- F2 中断原子性引 `check_fma` 的 8 项只覆盖 `sFma`；`sFpAdd/sFpMul` 经 reviewer 静态核补丁成立（`is(sFpAdd)/is(sFpMul)` 只读 `fpa/fpm.io.done`，不引用 `gewu.io.intr`/`intrAck`），引用需改指静态核。
- F3 「top-100 无 FP 单元」的 cell 级证据只到 worst10，11–100 靠同起点 + slack 聚集推断（结论成立，粒度需注明）。
- F4 `inject.sh` 的 clean 备份不刷新：重跑会把源树还原到陈旧中间版（仅注释差异 `2e384ded` vs 补丁态 `a97530f4`）；reviewer 已 cp 回补丁态 + `run.sh rebuild` rc=0（sim md5 `48c78add…`）+ 复跑全绿，建议脚本还原后与 HEAD 对账。

**判决：Accepted** —— 验收项除频率目标外全部在 reviewer 自己的重跑下复现；**100 MHz WNS −26.874（50 MHz −16.885）未达**，剩余为 `qHead/qBeat → rf` 读地址/解码锥（与 FP 无关），缺口 26.874 ns 与所需改动（009/010 流水/重定时该锥）已给出，按任务书允许路径放行；architect 终审。
