# m19-chipyard-007: 流水化 FP FMA（HardFloat MulAddRecFN）+ 整数乘法

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-005`、`m19-fpga-001`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：已验证

## 背景（已按复核结论修正）

`m19-chipyard-005` 把组合除法改成迭代后，50 MHz WNS 从 −142.8 ns 改善到 **−43.1 ns**，关键路径离开除法，路径 145 级 / 63.2 ns。

**复核纠正了一处归因**：这条新关键路径**不是整数 `mul.*`**，而是 **FP FMA 的尾数乘**——`fpArith/fmaFo` 上的 `WumingMulAddRecFN_1`（3×DSP48E1），属于 **`ftfma`/`fofma`（B4，契约现为 1 拍）**。整数乘法是否也在热路径上，需本任务实测确认（可能在第二位）。

用户 2026-11-29：**目标是 100 MHz**，50/100 MHz 两档同时评测，100 MHz WNS ≥ 0 为通过判据。

## 目标

1. **流水化 FP FMA**：把 `MulAddRecFN`（64 位尾数乘 + 指数/规格化/舍入）拆成多级流水；级数按 100 MHz 收敛需要定（先给出每级延迟评估），目标单级 ≤ 10 ns（含布线余量）。
2. **整数乘法**：若综合显示 `mul.*` 也在关键路径，按同一口径流水化（DSP48 输入/输出寄存器 + 必要的部分积流水）；若不在，记录证据说明。
3. `WumingCore` 增加对应的等待状态（`sFma`/`sMul`），写回在 `done` 拍；多周期期间**不采样中断**（与 `sDiv`/`sSwym` 同口径）。
4. 周期：给出 `ftfma`/`fofma`（及必要时 `mul.*`）的新周期实测值；`ftdiv`/`fodiv` 等既有 FP 路径不回归。
5. 功能等价：改前 RTL 钉 oracle，覆盖 FP FMA 的 NaN/±∞/0/次正规/舍入模式（按 spec 07 册）与整数乘法全宽度；逐值相等。
6. 综合（Vivado 2025.1、`xc7k325tffg900-2`、`-directive runtimeoptimized`、DPI stub）：**50 与 100 MHz 两档并行评测**，**100 MHz WNS ≥ 0** 为通过；若仍不过，给出剩余关键路径、缺口 ns、还需什么改动（属本任务或后续）。

## 验收（逐条贴真实 rc）

1. 功能：`check_fma.py`/`check_mul.py`（或等价）全变体 × 特殊值/舍入模式，oracle 来自改前二进制（禁止同源自比）。
2. 周期 trace：新旧对比，逐指令；`ftdiv`/`fodiv` 不回归。
3. **可达 FAIL ≥2 路**：① 流水级数少一级 ⇒ 100 MHz WNS 变负或周期断言红；② 舍入/NaN 语义改错 ⇒ 功能断言红；均 `cp`+md5+`touch` 还原并重建回绿。
4. 综合 100 MHz WNS ≥ 0；50 MHz 同时为正；给 LUT/FF/DSP/BRAM。
5. 中断原子性：静态判据（Tiny 无中断源），不得写成行为验证。
6. `check-patch-tree`（私有树）chipyard 段 0；`check-component-changelog` rc=0；`check-gem5-decode` 不受影响。
7. 不改其它指令语义、不改 spec、版本号未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-007` 的私有树，共享树只读；综合可派 `server207/208`、`zzx-NF5280`（两档并行），跑完清临时目录；完成区不写具体 `.work/**` 路径。

## 完成区

**测试结果**：功能 `check_fma` **630 PASS/0 FAIL**（ftfma/fofma 各 19 形状 × 4 舍入方向 = 76 向量 × 2 槽 = 152 槽、14 个 07 册镜像、8 项 `sFma` 中断原子静态判据；三方 = 独立 IEEE 模型 = **改前 RTL** 的 `fma_oracle.json`），`check_mul` **808 PASS/0 FAIL**（8 形式 × 40 向量 + 8 个乘册镜像）。周期（两条独立测法：退休差 / 芯内 trace，逐条相等）：`ftfma`/`fofma` **8 拍**（原 1）、`mul.uo`/`mul.uw` **1 拍**（不变）、`ftdiv`/`fodiv` **28/57**（与改前完全一致，不回归）。`run.sh func` rc=0、`run.sh cyc` rc=0。
**修改文件**：`components/chipyard/patches/.../wuming/common/{WumingFP,WumingCore,WumingFPUnitHarness}.scala.patch`、`components/chipyard/changelog.md`、`tools/chipyard/fp_unit/tb_fp_unit.cpp`；新增 `tools/chipyard/fma/{tiny_probe.py,ieee_fma.py,gen_fma_probe.py,check_fma.py,check_cycles.py,probe.lds,fma_oracle.json,cycles_expect.json}`、`tools/chipyard/mul/{gen_mul_probe.py,check_mul.py,mul_oracle.json}`；本任务书。
**验收结果**：① 私有树 `make verilog`+Verilator rc=0、`%Error`=0（sim md5 `6410a677…`，仅记录；oracle 用另一棵 **改前**私有树的 sim md5 `dd0a31aa…`）；② 7 级流水 S1 解包/指数、S2 精确尾数乘、S3 `place`、S4 窗口加减、S5 `normalise`、S6 舍入原语、S7 编码，`Latency=7`、`ftfma` 8 拍，算术逐位不变；`WumingFPArith` 删 FMA 组、`WumingFma` 包装（格式随操作锁存）、`WumingCore` 第 19 态 `sFma`；③ **每级延迟**（pipelined 单元单独 routed，10 ns 约束）：S1 **9.78**、S2 <7.2、S3 **7.95**、S4 <7.2、S5 **8.83**、S6 **11.54**（最深 ⇒ FMA 单级上限 ≈ 87 MHz，还需拆 S6）、S7 走端口；改前组合单元 40.294 ns / 125 级；④ 综合（Vivado 2025.1、`xc7k325tffg900-2`、`-directive runtimeoptimized`、DPI stub、207/208 并行、route rc=0）：**100 MHz WNS −46.431 ns**（TNS −1333561.5，53354/96972 端点）、**50 MHz WNS −37.874 ns**（TNS −901093.25，42278/96972）；50 MHz：LUT **101163**（49.64%）、LUTRAM 1342、FF **30290**（7.43%）、BRAM36 **192**、DSP **74**；100 MHz：LUT **102058**（50.08%）、FF 30290、BRAM36 192、DSP 74；⑤ 剩余关键路径**已不在 FMA**，而是组合双精 FP 加减 `WumingAddRecFN`（`fpArith/addFo` @50 MHz、`fpArith/subFo` @100 MHz）——50 MHz 57.922 ns / 142 级 / 59 CARRY4、100 MHz 56.157 ns / 143 级 / 56 CARRY4，其中 route 42.9–45.1 ns（76–78%）、logic 仅 12.8–13.3 ns；10 条路径的 cell 归属 48–50 个在 `fpArith`、其次 `rf`。所以 50 MHz 由改前的 −43.106 ns 改善到 **−37.874 ns**（最差路径 63.232 → 57.922 ns、LUT −1689、FF +1534），但这条 ~57 ns 的锥与频率无关地同时卡住两档；整数乘 standalone 13.18 ns（`mul.uo`/`clmul` 同锥）、不在 top-100 ⇒ 未流水化（按任务书「记录而非改」）；⑥ 单元 bench（`WumingFPUnitHarness` + `tb_fp_unit.cpp`，`WumingFPUnitEmit` elaborate rc=0、Verilator 模型 rc=0）：`fma ft/fo` 各 1545 向量 vs hardfloat 值/标志 diff 均为 0、vs IDL 精确模型 diff 0，`fma ovf` 96 向量全对，`TOTAL failed=0`；⑦ 可达 FAIL：少一级流水 ⇒ 周期红（`ftfma`/`fofma`=7，4 条断言）+功能绿；去窗口 sticky ⇒ 功能红（20 槽）+周期绿；均 `cp`+md5+`touch` 还原并**真重建**回绿（sim md5 回 `6410a677…`）；⑧ 门控：`check-patch-tree` rc=0（12 集 466 patches、私有树 apply 0 problem）、`--source-state` chipyard OK（base+1 clean）、`check-component-changelog` rc=0、`check-gem5-decode` rc=0（263/263、391/391、30/30、2/2）、`check-dirs`/`check-no-residue`/`check-tests-index`/`check-knowledge-refs`/`check-contracts-pending` rc=0。
**新发现/坑**：① **100 MHz 的拦路者不是乘法**：FMA 流水化后最差路径立刻变成**同一族**的组合双精加减 `WumingAddRecFN`（56.157 ns；`m19-chipyard-005` 的「唯一关键路径 = FMA」归因不完整——加减/乘/min/max 各 lane 与 FMA 同深，只是被 FMA 挡住）；② `WumingFPArith` 若保留 FMA 组，组合 FMA 仍会经 `MuxLookup` 挂在 `sExec` 的写回 mux 上（综合无法证明 `kind≠FMA`）⇒ 必须整组删；③ 舍入原语那一级（S6）11.54 ns 是 FMA 内最深的级，7 级不足以单方满足 100 MHz；④ 07 册有 5 个镜像（`fosub`/`fosgnj`/`fosgnn`/`fosclb`/`foscmp`）在**改前基线**的 chipyard 上就到不了 `SYS_EXIT`（跑满 `+max-cycles`）⇒ 不能当载体，`check_fma.py` 里写明；⑤ 操作纪律两坑：`run.sh launch` 复用节点目录并 `rm -rf`，会冲掉正在跑的同一频率记录（加 `DIRSUF`）；`pgrep -f <pattern>` 的模式出现在自己命令行里会**杀掉自己的 shell**（改成脚本内按 `/proc/<pid>/cmdline` 过滤）；⑥ `make_patch` 要求私树 HEAD=base+1，我的改动 commit 后成了 base+2 ⇒ 用 `git reset --soft` 压成一个 commit（只用 soft，工作树无损）。
**遗留问题**：① **100 MHz 判据未达（−46.431 ns，缺口 46.4 ns）**、50 MHz 亦未达（−37.874 ns）；根因是本任务范围外的组合 FP 加减 `WumingAddRecFN`（及同族 mul/min/max lane），需按同一口径流水化（建议 4–5 级、`sFpAdd` 等待态、周期契约同步）；② FMA 自身 S6（11.54 ns）> 10 ns，需再拆两级；③ 周期契约待主会话更新：`docs/core-wuming-cycle-model.md` 第 74 行 B4 行与 `contracts/wuming-cycles.yaml` 的 `ftfma_rrrr_rf`/`fofma_rrrr_rf` 仍记 1 拍（应为 8；B4 行已混装 add/sub/mul/min/max，需拆行）；④ 未接板、未跑 shell；Vivado 仅到 route；⑤ 本任务未提交 git、未改 spec、版本号未升。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 功能注入「去窗口 sticky」首轮**没被抓到**（20 槽里 0 红）——探针缺「加数整段低于对齐窗口」的形状，窗口 sticky 从不决定舍入 | ✅已修 | `ieee_fma.vectors` 增第 19 形状（`bias-(2·sig+10)`，ft/fo 各自算），探针 144→152 槽，重钉 oracle | 注入后 `check_fma` 20 FAIL（4 个舍入方向 × 2 格式的槽 + 2 个镜像）；还原后 630 PASS |
| `check_fma/check_mul` 跑 inst 镜像时用了探针的 `probe.lds` ⇒ 缺 `.faultpad/.faulttab`，镜像跑满 `+max-cycles` 挂死 | ✅已修 | `INST_LDS = tests/ee-tiny/tests_inst_tiny.lds` 传给 `P.build` | pin/check 由 30 min 超时降到 52 s / 55 s |
| `inject.sh` 不幂等：首轮在 rebuild 阶段失败后，第二轮 `cp $TARGET $BACKUP` 把**注入版**覆盖成备份，干净副本丢失 | ✅已修 | 增 `backup/WumingFP.clean.md5` 守卫 + `restore` 子命令；目标与 clean md5 不符时先拒绝/从备份还原 | 修复后：`make_patch` 报 `0 written, 32 unchanged`（内容与入库补丁逐字节相同）；两轮注入均 `restore-md5: OK` 且 sim md5 回 `6410a677…` |
| `run.sh` 从**主仓**取 `tools/chipyard/**`（新工具的代码在任务分支/worktree 里）⇒ `func` rc=2 | ✅已修 | `CODE=${PRIV%/.work/private/$TASK}`，工具从拥有私树的 worktree 取；证据仍落运行期目录 | `run.sh func` rc=0（630 + 808） |
| `run.sh all` 用 `|| echo "…ISSUE"` 吞掉失败 ⇒ 汇总恒为 0 | ✅已修 | `all` 聚合 rc、结尾 `ALL RESULT: rc=…` 并 `return rc` | `bash -n` 通过；`check` 红时 `all` 会返回非零 |
| `Tally` 只打印 FAIL ⇒ 原子性 8 项 PASS 在日志里不可见 | ✅已修 | `Tally.verbose`（只给 atomicity 打开） | `logs/check_fma.log` 有 8 行 `[PASS] atomicity …` |
| `top_paths.py` 按单行正则解析 Vivado `-path_type summary`，实际是「起点/终点/时序」三行块 ⇒ 输出空表 | ✅已修 | 改三行块解析 + 归属说明 | `top_paths.md` 列出 50/100 MHz 各 100 条、slack 区间与终点模块直方图 |
| `check_cycles.py` 参考镜像与测试镜像的 `set.rd/set.fo` 立即数不同（展开长度不同）⇒ 差值不是 16 的倍数；`add.uo` 也写成单目的非法形式 | ✅已修 | 全部镜像共用同一段 `SETUP`；`add.uo {rd5, rd8}, rd6, rd7` | pin 一次成功（56/16 整除），7 条周期逐条 PASS |
| pin 阶段读不到 `fma` trace（改前二进制没有该 trace）导致 pin 直接抛错 | ✅已修 | pin 容忍 fma trace 缺失（fma 的 pin 值取设计值 8），check 阶段**要求**存在 | pin 成功；check 的 4 条 `trace present` PASS |
| 自审怀疑 `io.start && io.isFo === isFo.B` 的结合性（会变成「无条件启动」） | ❌不修（已证正确） | 未改 | 生成物 `WumingFma.sv`：`.io_start(io_start & ~io_isFo)` / `(io_start & io_isFo)`，即 `&&` 结合的是括号后的比较；两格式周期实测都是 8 |
| 自写 IEEE 模型把「精确次正规」也置 UF（未带 NX） | ✅已修 | `ieee_fma._round_value`：`uf = 0 if exact else UF` | 8 条 FAIL 消失，630 PASS |

**自审判决**：功能/周期/原子/综合/注入逐条复验通过；无未修 finding（「`&&`/`===` 结合性」一条为已证正确的误判）；100 MHz 判据未达属**测得的事实**而非缺陷，已按任务书要求给出剩余关键路径与缺口。

### 第 1 轮 reviewer 验收

**判决：Accepted**（**100 MHz 目标未达成，须开后续任务**；证据与缺口分析成立，非假报）

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh` 及各门控；下列均为本人终端真实输出/退出码）：
- `run.sh func` rc=0：`check_fma: 630 PASS, 0 FAIL (… atomicity 8 static)`、`check_mul: 808 PASS, 0 FAIL`；`run.sh cyc` rc=0：`check_cycles: 0 FAIL (add=1, fodiv=57, fofma=8, ftdiv=28, ftfma=8, mul.uo=1, mul.uw=1)` ⇒ 两法（退休差/芯内 trace）一致、`ftdiv`/`fodiv` 28/57 与改前相同。
- oracle 来源非同源：改前私有树的 wuming 源码与 `m19-chipyard-005` 私树**逐字节相同**、与改后树不同，其 sim md5 = 两件 oracle 记录的 `dd0a31aa…`；本人 `--pin` 重钉 `fma_oracle.json`/`mul_oracle.json`，md5 与入库件**全等**（`6c381ad2…`/`317b2d1b…`）。
- `check_fma/check_mul/check_cycles --self-test` 均 rc=0（模型/oracle/镜像/原子 5 项、少一级 4 项、div 回归 1 项均有可达 FAIL）。
- `run.sh report` rc=0；`run.sh check` **rc=1**：`criterion 100MHz WNS >= 0 actual=-46.431 rc=1`、`criterion 50MHz WNS > 0 actual=-37.874 rc=1`。
- 原始报告独立复算：50 MHz WNS **−37.874**/TNS −901093.250/42278 of 96972；100 MHz **−46.431**/−1333561.500/53354；LUT 99821+1342=**101163**、100716+1342=**102058**；FF **30290**、BRAM36 **192**（tile 200 = 192×36+16×18）、DSP **74** ⇒ 与完成区逐项相同；对账 005：WNS −43.106→−37.874、LUT 102852→101163（−1689）、FF 28756→30290（+1534）、最差路径 63.232→57.922/142 级。
- 每级延迟自原始分阶段报告（10 ns 约束）复算：S1 10−0.223=**9.78**、S3 10−2.050=**7.95**、S5 10−1.167=**8.83**、S6 10−(−1.539)=**11.54**（最深）；改前组合 40.294 ns/125 级 ⇒ 7 级划分可复现；补丁文本核过 `Latency=7`、`start/done` 握手、`sFma` 在 `done` 拍写回且不采样中断。
- 关键路径：routed worst 前 10 条 **0 处 `MulAddRecFN`**，48–50 个 cell 全在 `fpArith/addFo|subFo`（`WumingAddRecFN_1`）；top-100 起点全为 `qHead/qBeat→rf`；整数乘 standalone 13.176 ns（`r_w` 即 `opWidth` 寄存）不在 top-100 ⇒ FMA 已离关键路径、整数乘「记录不改」有据。
- 注入三路均**本人执行**：少一级 → sim `c74bec4c…`、`cyc rc=1`（4 FAIL，ftfma/fofma=7）+ func rc=0；去窗口 sticky → `d8ffa27d…`、`func rc=1`（20 FAIL，model+oracle 同红）+ cyc rc=0；篡改 summary → `check rc=1`；三路均 `restore-md5: OK`、真重建回 `6410a677…`、func/cyc 回绿 rc=0。
- `make_patch`（私树）→ **`0 written, 32 unchanged`**（子树 0/2），补丁 md5 前后全等 ⇒ 入库补丁与私树内容一致（E3）。
- 门控（任务 worktree 内）：`check-patch-tree` rc=0（`DADAO_SOURCE_ROOT` 指私树时 chipyard 32 patches、⑦⑧⑨ 未跳过、12 集 466 OK）、`check-source-state` rc=0（chipyard OK HEAD=base+1 count=1 clean=True）、`check-component-changelog`/`check-dirs`/`check-no-residue`/`check-tests-index`/`check-knowledge-refs`/`check-contracts-pending` 均 rc=0、`check-gem5-decode` rc=0（263/263、391/391、30/30、2/2）。
- 单元 bench `TOTAL failed=0`；`spec/`、`.tao/contracts/`、`contracts/`、`manifests/` 自基线 diff **为空**（版本未升）；周期契约未改且 `ISS-546` 在册（007 定稿后主会话批量更新，期间以 RTL 实测为准）；节点与本机无 Vivado/Verilator 残留、节点任务目录已清。

**约束核验**：不改 spec ✓ 版本未升 ✓ 未接板 ✓ 周期契约未改（留主会话按 `ISS-546` 批量更新）✓ 独立 worktree ✓ 本人不提交 git（分支「（待验收）」提交与 005 同流）✓ 共享源树只读 ✓ 完成区无具体 `.work/**` 路径 ✓ 中断为**静态**判据（Tiny 无 `cfx_hart`/`TIMER`/`irq` 源，gen-collateral grep 0 命中）✓

**findings（不阻断，交 architect）**：① `tools/chipyard/mul/{check_mul.py,gen_mul_probe.py,mul_oracle.json}` 仍是**未跟踪文件**（完成区已列）——staging 须显式纳入，否则 squash 后即丢；② `check_cycles` 的 `add cycles` 断言两侧同写死 1，无可达 FAIL；③ `check_fma.py`/`gen_fma_probe.py` docstring 仍写「18 形状/72 向量」（实为 19/76）、`Tally` 注释「5 of them」（实 8）；④ `--self-test` 未覆盖原子性 8 项中 3 项「禁出现 token」（空 RTL 测不到，注入可触发）。

**结论**：验收命令块在本人重跑下全绿；**100 MHz 判据未达成（−46.431 ns，缺口 46.4 ns）、50 MHz 亦未达（−37.874 ns）**，根因是本任务范围外的组合 FP 加减 `WumingAddRecFN`（56–58 ns/142–143 级、route 占 76–78%）与 FMA 内 S6（11.54 ns > 10 ns），所需改动（加减 4–5 级流水 + `sFpAdd`、S6 再拆、周期契约同步）已给出且有据 ⇒ 判 **Accepted**，100 MHz 目标须由后续任务完成。
