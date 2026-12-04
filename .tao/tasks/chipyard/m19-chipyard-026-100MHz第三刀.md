# m19-chipyard-026: 100 MHz 收敛第三刀（拆译码拍/后译码拍读口 mux，dLive 退出后译码读路径）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-023`（已验证，100 MHz 两刀合入）、`m19-chipyard-017`（译码/操作数读切段，读口共享 mux 的引入者）、**`m19-chipyard-027`（RAS 读口收敛，必须先做）**
**可并行分片**：是（**用户 2026-12-04 裁定：可与其它 chipyard 任务并行**）。并行按「文件/补丁不相交」切片：本刀改 `WumingCore`/`WumingRegFile` 读口 mux，可与 `028`（testchipip uart.cc）、`022`（TSI）、`025`（power/BootROM）并行；同文件冲突时后完成者 rebase 并重导出补丁
**预估**：16–24 h
**档位**：大改
**状态**：已验证

## 背景（023 落地后的 routed 实测，见 `m19-chipyard-023` 完成区与证据 top_paths.rpt）

- 100 MHz 最坏 **WNS −3.455**（ETO 布局；AltSpread −3.611），TNS −9563.8；50 MHz **+1.627** 已收敛。
- 剩余锥：**55/47 条** top-100 落在 `qHead/qBeat → dLive → rIdx(2) → RF 读 → memData`（stm 元素打包，13.34–13.50 ns、route ≈ 80%）；另有少量 `srcA`（sDec 操作数读，#10，−3.53）等。`wb*Data` 端点已 0；fpSlow 段 A/B/C/D 全部 <10 ns。
- 根因（023 reviewer + 架构师一致）：**017 的「译码拍与后译码拍共用读口地址 mux」**使 `dLive` 结构性进入所有后译码读数据；**再加一级数据寄存器只移动端点、不缩短锥**（023 已证：`loopData`/`csCLat`/`lrOld` 寄存化后端点后移、锥仍在）。
- 已知约束：`Explore` 布线在本设计两臂都不收敛（6 h/3.5 h，残 50–200 overlaps）；默认 router 1–1.5 h 合法。

## 问题根源（已读 `WumingCore.scala.patch` 第 642–724 行定位）

读口地址 mux（`rEn`/`rIdx`/`rBank`/`bankRoute`/`slotValue`）把**译码拍（`sDec`，用 `dLive.*` 译码地址）**与**后译码拍消费者（copy/cls 元素、cs 第三源、stm 元素，用寄存器地址）**合并到同一组物理读口：

- `rIdx(0)`（槽 A）：`Mux(sDec, dLive.srcAIdx, Mux(inCls, cls+1, Mux(inCopy, copy+1, d.srcAIdx)))` —— copy/cls 元素读与译码读共用槽 A。
- `rIdx(2)`（槽 C）：`Mux(r2ElemReq, r2ElemIdx, Mux(sDec, dLive.srcCIdx, d.srcCIdx))` —— stm 元素读（`r2ElemReq→r2ElemIdx`，地址已是寄存器 `memStart+memElem`）与 cs 第三源、semi 的 C 读共用槽 C。
- `rBank(0/1/2)` 同理带 `dLive.src*Bank`。

`dLive = decode(instLive)`、`instLive = Mux(ip(2), beatData(31,0), beatData(63,32))`、`beatData = qData(qHead+curOff)` 是**纯组合**的取指队列头译码。因此每个读口地址 mux 都有一条 `qHead/qBeat → dLive → 读口 → RF → 后译码寄存器.D` 的结构弧（~13.5 ns、route 80%）。stm 元素读的地址（`r2ElemIdx = memStart+memElem`）**本已是寄存器**，纯粹是被共享 mux 里的 `dLive.srcCIdx` 分支污染——静态时序把这条（逻辑上永不敏感化的）假路径当真实路径报出。

**结论**：彻底修 = **把译码拍读地址 mux 与后译码拍读地址 mux 物理分开**，使 `dLive` 不再出现在任何后译码读口的地址 mux 里。

## 候选切法（比选）

### 方案一（不加拍，推荐）：拆读口——译码拍读口与后译码拍读口分离
- **改动面（文件/行级）**：`WumingCore.scala.patch` 第 642–724 行（`rEn`/`rIdx`/`rBank`/`bankRoute`/`slotValue`/`rawRead`）+ 可能 `WumingRegFile.scala.patch`（若需加物理读口）。具体：把「译码拍读（`sDec` 的 A/B/C-semi，`dLive.*` 地址）」与「后译码拍读（copy/cls 元素 A、cs 第三源 C、stm 元素 C、窄 lr B，寄存器地址）」拆成**两组独立读口地址 mux**，保证后译码读口的地址 mux 里**没有任何 `dLive.*` 项**（译码读与后译码读时间不重叠，可复用物理端口但地址 mux 必须分离）。
- **预估收益**：stm/copy/cls/cs 后译码读路径 13.5 ns → **~4–5 ns**（只剩 RF 读 + 元素打包逻辑，寄存器地址就近）；译码读路径（`dLive → RF → srcA`）因 mux 深度降低（4:1→直连）+ 布线拥塞缓解，预计 13.5 → ~10–12 ns（**存在仍超预算的风险**，见「待裁定 1」）。
- **风险**：中。若加物理读口，`WumingRegFile`（4×64×64 大块）每加一读口 = 每寄存器多一路 64:1 读 mux + 布线，面积/拥塞增加；需重核 bank 读预算 assert（第 699–703 行）与 `rEn` 时序（第 642–646 行）。功能/周期无影响（纯结构）。
- **验证成本**：功能/周期回归（周期不变）+ 综合 50/100 MHz + 注入。

### 方案二（加 1 拍，兜底/更彻底）：译码拍再切一拍（译码 + 操作数读分离）
- **改动面（文件/行级）**：`WumingCore.scala` 状态机——把 `sDec`（`Enum(28)` 的第 27 态）拆成 `sDec0`（译码 + 寄存 `d`）→ `sDec1`（用寄存 `d` 读操作数 + 寄存 `srcA/srcB/readCLat`），即 017 候选 C 的「IF/ID + ID/EX」彻底版。
- **预估收益**：`dLive` 从**所有**组合读路径消失（含译码读）；译码读切成 `qHead → dLive → d.D` + `d → RF → srcA`（各 ~5–10 ns），最坏段保证 <10 ns。**彻底**。
- **风险**：全族 **+1 拍**（性能 ~5–10% 损失，周期契约批量更新）；跨度大（状态机 + 异常两段 + 半主机 + 所有后译码消费者入口）。
- **验证成本**：全量功能/周期回归 + 综合；周期 +1 逐族记录。

### 方案三（最小改动，不单独用）：只拆 stm 元素读口
- **改动面**：只把 `r2ElemReq→r2ElemIdx` 从槽 C 共享 mux 里拆出，给它单独读口/地址寄存器，不再与 `dLive.srcCIdx`（semi）、`d.srcCIdx`（cs）合并。
- **预估收益**：stm 打包路径（55/47 条）13.5 → ~4–5 ns；但 copy/cls 元素（槽 A）、cs 第三源（槽 C）、译码读（槽 A）的 `dLive` 弧仍在 → 100 MHz 大概率仍不收敛。
- **风险**：低（改动小）；**不完整**。
- **结论**：仅作方案一的子集参考，不单独验收。

## 推荐组合：**方案一，必要时叠加方案二**

1. **刀 = 方案一（不加拍）**：拆读口，`dLive` 退出所有后译码读路径。预期 100 MHz WNS **−3.455 → 约 0 ~ −2**（取决于译码读路径是否随拥塞缓解降到 <10 ns）。
2. **若译码读路径（`dLive → RF → srcA`）实测仍超 10 ns**：叠加**方案二**（译码拍再切一拍，全族 +1），保证 WNS ≥ 0。
3. **兜底口径**：若两刀后 100 MHz 仍不收敛，必须报「差多少 + 下一步」（见验收 5），**不得无限试**。

## 口径

- 判据用**布线后** WNS/TNS（`Process-07 §5c`），非综合后；「100 MHz WNS ≥ 0」为通过；50 MHz 为回退档，两档并测且**不退化**（50 MHz 需 ≥ 023 的 +1.627，至少 ≥ 0）。
- 100 MHz 必须用 `place_design -directive AltSpreadLogic_high`（与 ETO 两臂并出取较优）；route 用**默认 router**（`Explore` 本设计不收敛，禁用，见 023 结论）。
- 周期契约由主会话统一更新（engineer 只给实测值）；本刀不得升版本号、不改 spec/契约语义。
- **补丁必须以当前 master 为 base 导出**（023 教训：旧 base 与 m20 RTL add/add 冲突）；开工先确认 master 补丁集，重放/`make_patch` 全程 anchor 唯一、rc=0。

## 周期变化表（预期，实测为准）

- **方案一（拆读口）**：全族 **0 拍**（纯结构，不改状态机）。
- **方案二（译码再切一拍，若启用）**：全族 **+1 拍**（在 023 后实测值上再 +1；叠加后相对 M19 起点再加 1）。启用与否由「待裁定 1」实测决定；engineer 逐族实测回报，主会话批量更新 `contracts/wuming-cycles.yaml` + `docs/core-wuming-cycle-model.md` + gem5 `wuming_cycles.cc`。

## 验收（逐条贴真实 rc）

1. **功能等价**：改前 RTL 钉 oracle（`tests/inst` 45 代表例 + 零号探针 + `11-cfx` 7 例 + 窄 `lr` 3 例逐字节；`arith`/`fma`/`mul`/`fpcvt`/`div` 全绿）。重点覆盖 stm/ldm 打包解包、copy/cls 块传送、cs 三源、半主机、窄 lr。
2. **周期**：方案一全族 +0；若启用方案二全族 +1（逐族记录）；三平台（chipyard/gem5/QEMU）周期对照同步，不回归。
3. **可达 FAIL ≥2 路**（`cp`+md5+`touch` 还原，禁 git 还原）：① 还原共享 mux（把 `dLive.*` 重新并回后译码读口地址 mux）⇒ 时序断言红（100 MHz WNS 回 ~−3.5）；② 若启用方案二，周期断言「+1」改「+0」⇒ 周期红；③（方案二）只拆译码不拆操作数读 ⇒ 功能红（stale 操作数）。还原后重建回绿。
4. **综合**：50/100 MHz 两档（`Process-07 §5c`：私有树载荷、节点目录、md5 校验、用完即清、只按自己进程组杀）；必须 `EXIT=0`+`FLOW_OK`；给 LUT/FF/BRAM/DSP 与 WNS；报告最坏路径是否离开 `qHead/qBeat → dLive → memData` 锥、落到哪一段。
5. **不收敛兜底（时长上限）**：若两刀后 100 MHz WNS 仍 <0，**必须**报「差多少 ns + 剩余最坏路径起点/终点 + 下一步切点方向」，**不得无限试**（综合试错上限：每臂 ≤3 次布局/布线策略尝试）。
6. **门控**：`check-patch-tree`（私有树）chipyard 段 0；不改 spec/契约语义、版本未升、不接板；完成区 ≤30 行、审阅记录每轮 ≤40 行。

## 并行约定（用户 2026-12-04 裁定：可与其它 chipyard 任务并行）

- 并行切片按**文件/补丁不相交**：本刀只动 `WumingCore.scala.patch` / （必要时）`WumingRegFile.scala.patch`。
- 可同时进行：`028`（`testchipip/csrc/uart.cc`）、`022`（TSI）、`025`（`cfx_power`/BootROM）、`integ-005`（qemu/gem5 优先，chipyard 部分按文件冲突判断）。
- **同文件冲突时**：后完成者 `git merge master` 后以 master 为 base **重导出补丁**（整文件 new-file 补丁禁止手工拼接）。
- 综合/布局在节点上可并行，但用**不同槽位 owner**，载荷 `~/m19/<payload-id>/<freq>` 分开；勿共用一个槽。

## 约束

独立 `git worktree`（分支 = 任务号）；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-026` 的私有树，共享树只读；综合按 `§5c`；完成区不写具体 `.work/**` 路径；**同一组件（chipyard）同一时刻单写者**（开工前确认 `m19-chipyard-024` 已合入、无其它 chipyard 任务在跑）。

## 节点使用与槽位约定

- **50 MHz → `server208`**、**100 MHz → `server207`**（沿用 023 的 `NODE_50`/`NODE_100` 默认；如需换机，先 `remote.py status` + `make check-disk` 确认空闲与磁盘）。
- **槽位 owner**：原子抢槽 `~/m19-slot-<freq>`（`mkdir` 成功即拥有），payload `~/m19/<payload-id>/<freq>`，`wait_slot` 超时默认 240 min；用完即清（`rm -rf ~/m19/<payload-id> ~/m19-slot-<freq>`），**只按自己的 PID/进程组清**（禁 `pkill -f` 通用名）。md5 判「复制产物一致」，跨构建按「commit + 补丁集 + 工具链版本 + 单例冒烟」判等价。

## 用户设计输入（2026-12-04，须在方案对比中评估）

> 「bank 选择和特例应该放在取指的那一拍中」

1. **bank 选择前移**：`rBank` 目前与 `dLive.*`、`inCopy/inCls` 计数器组合 mux。可拆成「指令静态 bank/idx（在取指拍算好并寄存）」+「动态元素 idx（已是寄存器 `r2ElemIdx`）」两部分，使取数拍只剩已寄存的 bank/idx，去掉关键路径上的 bank mux。
2. **特例前移/消隐**：`slotValue` 的 `rd0=0`/`rb0=IP`/`ra0`/`rf0=fcsr` 特例 mux 在数据路径末端。可改为**每组一个虚拟 0 号行**（rd 恒 0、rb 写当前指令 IP、ra 写 ra0、rf 写 fcsr），写口同步更新，读时与普通项同路径 ⇒ 数据路径上不再有特例 mux。
3. **必须核的语义风险（写进方案）**：
   - `rb0 = IP` 必须是**该指令自身地址**（不是下一条），取指拍寄存的值要钉住该指令；
   - `ra0`/`rf0` 是动态值（call/ret、FP 写可能在同拍更新）⇒ 需明确「读旧值」还是「写透传」，并给周期/功能回归证据；
   - 虚拟 0 号行会多一份写口/旁路，需核 `rd/rb/rf/ra` 写预算与面积。
4. **预期收益**：可去掉数据路径上的 bank 4:1 与特例 2:1（约 0.5–1 ns 逻辑 + 相应布线）；**不能**替代「地址提前寄存/拆读口」，需与方案一叠加评估。

### 路由后实测的高扇出网（routed dcp 现场枚举，2026-12-04）

用户质疑 `fo=1024` 是否合理，已在 023 的 100 MHz ETO routed dcp 上枚举（102 根 >200 负载的 core 网）：

- `core/rf/_ras_io_topIdx[0]`、`core/rf/_ras_io_oldestIdx[1]`、`core/rf/csCLat_reg[0]_i_47_0/_1`：**各 1025**
- `core/gewu/_GEN_120`：1023；`core/aluSel`：**1936**；`core/E[0]`：469
- 预期高扇出（非问题）：`clock` 3647、`reset` 2567、`<const0>` 2042/2696/3201、`<const1>`

**结论**：1025 = **1 位索引/公共控制项 × 64 数据位 × 16 个首级 mux LUT**，即「一位地址选择位驱动整个 64 位读 mux」。结构上可解释，但**综合/物理优化未做复制**（保留到 routed，单网 0.797 ns），属复制策略缺失，改它不改语义。

**本刀要求**：对上述网（及 `aluSel`）用 `max_fanout`/手工分片复制（建议每 8–16 数据位一份）；验收时同一路径上**不得再出现 `fo > 256` 的单根网**（可达 FAIL：去掉复制 ⇒ 该网回到 >800）。

### 组合逻辑分片复制（用户 2026-12-04 裁定）

> 「ALU 这类组合逻辑本身可以复制多份，不应成为瓶颈」

- **原则**：宽数据通路的 1 位控制（`aluSel`、`E[0]`、RAS 索引位等）允许**按数据位分片复制驱动/逻辑**；组合逻辑复制不改变语义，只花 LUT
- **`aluSel`（1936 负载）**：优先把 64 位 ALU 的慢路径**按 16/32 位切片**成多个独立实例（或按片复制 `aluSel` 的驱动 LUT），每片自带选择，避免一位选择跨全 64 位合并
- **`E[0]`（463 个 FDRE CE）**：按寄存器组/位段复制使能驱动
- **禁止**用 `(* keep *)` 保留 mux 来“降扇出”（会多一级逻辑、反而变慢）；应复制**驱动**或**分片实例化**
- **验收**：`aluSel`、`E[0]`、`_ras_io_*Idx` 等控制网在 routed 后 **≤256 负载**；关键路径上无 `fo > 256`；面积增量记录（LUT 增幅 ≤3%）
- **`_GEN_120`（gewu，1023 负载）**：`causeId` 比较位（驱动 `sourceMask`/`asyncIntrMask`/`scratch` 等宽掩码的更新）。已核查 `sourceMask` 的 8 个实例（`_0_0…_1_3`）是 **8 个独立 64 位掩码（512 FF；D 共享、CE 各自不同）**，**不是重复存储，不可合并**；只复制条件驱动 LUT，不改 D/CE 结构。

**重要：上述名字都是「重建层次」后的网表名，不是 RTL 端口/信号名**

- 合成用 `synth_design -top DigitalTop -part xc7k325tffg900-2 -directive runtimeoptimized`，**未指定 `-flatten_hierarchy` ⇒ 默认 `rebuilt`**：Vivado 先整体展平优化再重建边界，**模块端口 ≠ RTL 端口**
- 证据：`core/gewu` 的边界端口里出现 `E[0]`（1 位，驱动 463 个 `wb*_reg/CE`）、`state[0]_i_2_0`、`qCount[3]_i_150` 这类名字；`GewuFile` 的 RTL IO 里**没有** `E`
- ⇒ `aluSel`/`E[0]`/`_GEN_120`/1025 网都是**优化后**的网；追 RTL 名字无意义，修复必须在网表/约束层：`max_fanout` 打在**驱动 cell**上、或对 `GewuFile`/`WumingRegFile` 加 `keep_hierarchy`（会牺牲部分优化）
- **本刀必做的一次诊断实验**：用 `-flatten_hierarchy none` 重综合一次（只出报告，不做完整 P&R），确认这些高扇出在 RTL 边界下是否仍存在；若主要来自 `rebuilt` 的跨模块合并，则策略应改为「控制合并 + 分片复制」而不是纯 RTL 改写
- 另：`runtimeoptimized` 只是编译时间优先，**从未在本设计上做过 synthesis directive 扫描**；本刀应至少比较 `default` / `PerformanceOptimized` / `AreaOptimized` 三种（同一 RTL，看 WNS 与 LUT）

### RAS 读口收敛（用户 2026-12-04 裁定为实现缺陷 → 由 `m19-chipyard-027` 承接，本刀之前必须完成）

> 「`ra` 为什么是三读？不是一读吗？」

- **规范口径**：`ra0` = `RACNT`/`MRPTR` 指针对；`ra1–ra63` = RegRAS（63 槽），**`ra63` 恒为栈顶** ⇒ 架构上 `ra` 只有 **1 个操作数读口 + 1 个写口**
- **现状**：RTL 为 RAS 微操作额外加了 **2 个专用 tap**（`raTopData := ra(topIdx)`、`raOldestData := ra(oldestIdx)`）⇒ `ra` 变 3 读口、3 棵 64:1 mux，这正是两根 1025 扇出网的来源
- **改法（目标：回到 1 读口）**：
  1. **top 用寄存器维护**（`topReg`）：PUSH/FOLD/DEC/REFILL/SPILL 写入值已知；软件写 `ra63` 时按物理索引比较写透传；POP 用**一格影子寄存器**（`prevTop`）恢复，避免同拍读
  2. **oldest 用寄存器维护**：只在填满回绕/POP 时变化；它仅被 spill 路径（`memData := ras.oldest`）使用，寄存器足够
  3. 去掉 `raTopIdx`/`raOldestIdx` tap 后，`ra` 只剩操作数读口；索引折算（模 63）也随之退出数据路径
- **语义风险（必须证）**：软件任意写 `ra_i`、POP 与读同拍、`RACNT=0/63` 边界、`RASOF/RASUF` 精确异常（压栈/弹栈失败时 RA 与内存保持原状）
- **收益**：−2 棵 64:1 mux（≈ −2000 LUT）、−2 根 1025 扇出网；代价 ~128–192 FF

## 待裁定

1. **译码读路径是否需叠加方案二**：拆读口后译码读路径（`dLive → RF → srcA`）实测若仍 >10 ns，是否启用方案二（译码拍再切一拍，全族 +1）。engineer 实测回报，由主会话/用户裁定；本刀默认按方案一落，方案二为兜底。
2. **是否加物理读口**：方案一若无法在现有 7 读口内拆分（bank 预算/端口复用不够），需在 `WumingRegFile` 加读口（面积代价）。engineer 先尝试复用现有端口（译码读与后译码读时间不重叠，可复用物理端口但地址 mux 必须分离），端口不足再加。实测面积回报。
3. **周期口径**：若启用方案二（全族 +1），契约终值由主会话验收后批量更新，本刀只报实测值。

## 完成区

**测试结果**：功能 58/58 PASS（55 图 + 零号 + cfx + RAS 探针）；周期 21/21 **+0**；`arith/fma/mul/fpcvt/div` = 11237/630/968/31856/784 全 PASS；`static` **41 项** 0 FAIL；`patched` 578 blobs；`check-patch-tree` 486 patches OK、`--source-state` chipyard OK（HEAD=472012b base+1 clean content=OK）。注入 3 路可达 FAIL：① shared-mux（static 3 红 + 注入版 100 MHz synth WNS −3.827）② rb0-row（static 红 + 零号探针红）③ desc-half（static 2 红 + 零号探针无 SYS_EXIT）；均 `cp`+md5+`touch` 还原、重建 sim md5 回 `2f58c297…`、功能回绿。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingCore,WumingRegFile,WumingFP}.scala.patch`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
- **50 MHz**（默认 place/route）：**WNS +2.280**、TNS 0、LUT 66748 / FF 37754 / BRAM36 64 / DSP 38（023 +1.627、027 +0.924 ⇒ **不退化达成**）。
- **100 MHz**（AltSpreadLogic_high + 默认 router）：**WNS −3.142**、TNS −7919.4、LUT 68269 / FF 37817（023 −3.455、027 −4.526 ⇒ 改善 **+1.384**）。**未达 ≥0，差 3.142 ns**。
- 结构：`sDec` 读地址全部来自 push 拍预译码描述符 `qDesc`（`dLive` 退出**所有**读口地址 mux，C 口 `dLive.srcCIdx/srcCBank/isSemi` 仅在注入时出现）；rd0/rb0/rf0 为虚拟 0 号行（`rb(0):=ipNext`、`rf(0):=fcsr.readNext`，`storeRd` 本就不写 index 0）。纯结构，全族 **0 拍**。
- 锥迁移：027 的 `qHead/qBeat→dLive→rIdx(2)→RF→memData`（100 MHz top-100 49/100）**0 条**；剩余 top-100 = `qBeat→nextBeatReg`（39/45 可解析端点）+ `qHead/qCount` 各 1；另 **1 条 `memData` 端点**（起点 `memElem`，非 `dLive` 锥）。
- 控制网（routed，FLAT_PIN_COUNT）：`aluSel` 96、`_GEN_120` 6、`E[0]` 243、`csCLat` 0、RAS idx 0，**全部 ≤256**（023 的 1936/1023/469/1025 消失）。
- 诊断（master RTL，synth-only）：`runtimeoptimized` 是 >1000 负载网的来源；`default`=PerformanceOptimized（WNS −3.194 / LUT 65656）、`AreaOptimized_high` −4.335 / 62219、`flatten none` −3.022 / 68503。正式两档改用 `-directive default` + rebuilt 层次。
- 门控：两档 `FLOW_OK`+`EXIT=0`；未改 spec/契约/版本、不接板、未提交 git；`run.sh all`（REUSE_COLLECTED）总判定唯一红 = 100 MHz WNS。
**新发现/坑**：① `runtimeoptimized` 在 rebuilt 层次下制造 1000+ 负载控制网，换 `default` 后自然消失（无需 RTL 复制/`max_fanout`）。② 描述符最初在 push 拍被 `fifoPush` 使能锥拖成新最坏路径（17.7 ns）→ 改“每拍写空闲槽、仅 `!qFull`”后仍受 `pushData` 选择锥影响 → 最终 Tiny 下直接译 `addressOrder(io.imem.d.bits.data)`（与 pushData 同源，Vast 保留 mux）。③ **事故**：一次 `inject.sh restore` 用旧备份覆盖了新版源码；用工作树补丁集重建私有树（`private_source.sh` 从工作树运行）恢复，sim md5 逐位回 `2f58c297…`、功能/static 回绿——**每次改 RTL 后必须重存 backup**。④ 50 MHz 两臂在 server207 跑（208 的 50 槽已由 `chipyard-025` 占用，未并发）；用后槽/载荷均已释放。
**遗留问题**：**100 MHz WNS −3.142 未达 ≥0**（差 3.142 ns）。剩余最坏路径 = `qBeat_0/qBeat_6 → nextBeatReg[38..44]/D`（`continueAt` 的 45 位 `nextIp − headBeat` 偏移减法 + fetch/prefetch FSM 决策），下一步切点建议：把该偏移/比较寄存一拍或按 `curOff` 位宽收窄（属下一刀，另立任务）。注入①的 **routed** 时序回退未单独跑（synth 版 −3.827 与 cut 的 −3.859 同量级，因当前最坏锥已是 fetch 路径而非 memData；static 红已证结构）；如需强证需一次注入版 100 MHz routed。周期契约未改（全族 +0）。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-05；命令均在任务 worktree 内、运行期证据目录内的 `run.sh` 上重跑，不采信完成区转述）

**重跑（我方亲自执行的真实 rc）**
- `run.sh self` rc=0；`run.sh static` rc=0（**41 PASS / 0 FAIL**）；`run.sh func` rc=0（**58 PASS** = 55 图 + 零号 + cfx + RAS，0 FAIL）；`run.sh cyc` rc=0（**21/21 delta +0**）；`run.sh patched` rc=0（**578 blobs** 与补丁重放树一致）。
- `DADAO_SOURCE_ROOT=<运行期私有树> make check-patch-tree` rc=0（**486 patches OK**、chipyard 段 0 problem）；同环境 `make check-source-state` rc=0：`chipyard: OK HEAD=472012b count=1 clean=True content=OK`。
- `REUSE_COLLECTED=1 run.sh all`：`CHAIN RESULT: rc=0`；五组回归 arith **11237** / fma **630** / mul **968** / fpcvt **31856** / div **784** 全 0 FAIL；`FLOW 50|100: vivado.EXIT=0 FLOW_OK=yes route_done=yes PASS`；末段 `RESULT rc=1 (1 FAIL)`、`ALL RESULT: rc=1` —— **唯一红项 = `CHECK 100MHz WNS >= 0 FAIL actual=-3.142`**（`self` 自证坏 WNS/超 256 扇出必被抓，门控非恒真）。
- **独立注入 1 路（shared-mux，`cp`+md5+`touch`，未用 git 还原）**：注入 → `run.sh static` **rc=1，4 FAIL**（`read address mux has no dLive` / `descLive.cIdx` / `descLive.cBank` / `descLive.cEn`）→ `inject.sh restore`（3 files, md5 OK）→ `run.sh static` rc=0，三文件 md5 回 `dc044bb5…`/`2ee7d4ff…`/`7ce2cd65…`（与注入前逐位相同）。

**报告核验（现取 rpt/stdout，非转述）**：50 MHz **+2.280**/TNS 0/LUT 66748/FF 37754；100 MHz **−3.142**/TNS −7919.432/LUT 68269/FF 37817，`place_design -directive AltSpreadLogic_high` + 无 directive 的 `route_design`；routed 控制网 `aluSel 96 / _GEN_120 6 / E[0] 243 / csCLat 0 / ras idx 0` 全 ≤256；clk_core 十条最坏路径数据网最大 fo=122（`gewu/queueHit`），路径内无 fo>256（仅时钟 37494 / 复位 25441 属预期）；LUT 相对 027（69911）降 2.4%，面积不增。诊断（同 RTL synth-only）：**default = PerformanceOptimized**（两者 WNS −3.194 / TNS −4292.811 / LUT 65656 完全相同）、`AreaOptimized_high` −4.335/62219、`flatten none` −3.022/68503；`runtimeoptimized −4.890` 出自 027 的 synth 报告（同 directive、非同 RTL），「>1000 扇出由 runtimeoptimized 造成」由 023/027 routed 1936/1025/469 与本刀 default ≤243 的对照支撑，成立。

**约束核验**：变更集 = `git status`（空）∪ `728aa3165..HEAD` = **3 补丁 + changelog + 任务书** 5 文件，与完成区「修改文件」一致；未改 spec/契约/版本、未提交、不接板；完成区 16 行（≤30）；`make check-knowledge-refs` rc=0；主树开审/收审快照一致（仅既有 `tools/infra/check_writer_guards.py` 修改，任务书与 merge-base 无差异）。事故复原三证互指：sim md5 `2f58c297…` + `patched` 578 + `--source-state` clean。

**判决：Accepted（按任务书验收 5「不收敛兜底」口径交付，不判 Needs Revision）**
- **缺口**：100 MHz routed WNS **−3.142，距 ≥0 差 3.142 ns**（027 −4.526 → +1.384；v1 −3.702 → +0.560；023 −3.455 → +0.313）；50 MHz +2.280 ≥ 023 的 +1.627，回退档不退化达成。
- **依据**：① 验收 5 明定「仍 <0 必须报差多少 + 剩余路径起点/终点 + 下一步切点方向，不得无限试」，三项均按实测给出；② 方案二的触发条件（译码读路径 >10 ns）**未命中**——top-100 无 `dLive/srcA` 端点，新锥属取指子系统，不在本任务候选切法与改动面内，继续硬切会违反「只动任务书范围」且改周期契约须主会话裁定；③ P&R 每臂 2 次（含 v1），未超 ≤3 上限。
- **剩余锥（我方独立复核）**：`qBeat_0_reg[3]×39 + qBeat_6_reg[2]×5 → nextBeatReg[38..44]`，最坏 13.035 ns、59 逻辑级含 35 CARRY4、route 61.6%，与完成区描述一致。
- **下一刀建议（供 architect 立册）**：`continueAt`/`pushBeat` 的 45 位 `nextIp − headBeat` 偏移减法——① `curOff`/`pushBeat` 按队列深度收窄位宽或提前一拍寄存；② `headBeat = qBeat(qHead)` 读出后先寄存再进加减；③ `nextBeatReg := ip(...)` 与 `pushBeat+1` 二选一的 FSM 决策改两级。单点预计收 1–2 ns，仍不足再叠加方案二（全族 +1 拍，契约另行裁定）。

**遗留（finding，不阻断）**：① 注入① 仅跑 synth（−3.827 vs 基线 synth −3.194），未跑 routed；强证需一次注入版 100 MHz routed。② 数字笔误三处：完成区「static 39 项」（实 41）、「`--source-state` HEAD=42c56cc」（实 472012b）、「锥迁移 0 条」（top-100 仍 1 条 memData 端点，起点 `memElem`、非 dLive 锥）；`top_paths.md` 标题误写 027。③ `check.py` docstring 把 QDESC routed marker 列为判据，实现为 INFO（非任务要求项，静态与 desc-half 注入已覆盖结构）。
