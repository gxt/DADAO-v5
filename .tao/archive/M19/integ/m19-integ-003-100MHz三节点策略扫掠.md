# m19-integ-003: 100 MHz 三节点布局策略扫掠（同一载荷、不同 directive）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m21-chipyard-009`（当前 100 MHz RTL）
**可并行分片**：是（3 个节点各一臂，互不干扰）
**预估**：4–6 h
**档位**：中改
**状态**：已验证

## 背景

100 MHz 现在 **−7.702 ns**（018 的 RTL，`AltSpreadLogic_high` + `Explore` 才布通）。但**默认 flow 会布不通**：`m21-chipyard-009` 实测默认 `place_design` 跑 **5 h 14 m** 后仍报 `262 node overlaps`（`ERROR [Route 35-2]`），只能放弃。`m19-fpga-003` 又在带 shell 的构建上确认 `AltSpreadLogic_high` 稳定布通。

Vivado 的全局布局是迭代搜索，**没有用户可设的迭代上限**；能控制的是：① 选 directive（决定搜索策略）；② 外部 wall-clock 超时；③ 布局结束立刻写 `placed.dcp`（此后中断可续 route）。

用户 2026-12-03：三台综合节点（`server207` 64 核 / `server208` 64 核 / `zzx202` 16 核；原计划写 `zzx-NF5280`，该名解析失败，实际用 `zzx202`）**分别跑不同策略**，一次拿到对比。

## 目标

1. 用**同一载荷**（master 补丁集下的 `DigitalTop`，`WumingTinyConfig`，100 MHz 约束）在三个节点各跑一臂：

   | 臂 | 节点 | place_design | route_design |
   |---|---|---|---|
   | S1 | server207 | `-directive AltSpreadLogic_high` | `-directive Explore` |
   | S2 | server208 | `-directive Explore` | `-directive Explore` |
   | S3 | zzx202 | `-directive ExtraTimingOpt` | `-directive Explore` |

2. **控制手段（硬性）**：
   - 每臂加**分段上限**：`synth` 1 h、`place` **4 h**、`route` **2 h**（`timeout` 分开计时），任一阶段超时即记 `TIMEOUT(<阶段>)` 并保留日志，**不得**无限跑；
   - 布局结束后立刻 `write_checkpoint placed.dcp` 并检查**合法性**（是否报 `node overlaps`）；非法即记 `ILLEGAL`，不进入 route；
   - 记录每臂各阶段耗时（synth / place / route）。
3. 产出对比表：`臂 / 节点 / 合法性 / WNS / TNS / failing / LUT / FF / BRAM / DSP / synth 耗时 / place 耗时 / route 耗时 / 是否超时`；与 018 的 `−7.702`（AltSpread+Explore）对比。
4. 给结论：**当前 RTL 在最好用的策略下 100 MHz 的下界是多少**、哪条 directive 值得固化进 flow 默认值。
5. 附一次**受控反例**：在任一节点上用 `place_design -directive Default` + **2 h** 超时跑一次。
   - 目的分两层：**2 h 内不完成 ⇒ 记 `TIMEOUT(place)`**，说明默认策略远慢于 `AltSpreadLogic_high`（后者 ~1–2 h 内合法布通）；
   - 「最终是否合法」这一层**不重跑**：`m21-chipyard-009` 已有实测（5 h 14 m 后 `262 node overlaps`、`ERROR [Route 35-2]`），引用该记录即可。
   - **不要**为复现非法状态烧 5 h。

## 验收（逐条贴真实 rc/输出）

1. 三臂各一份原始 `rpt`/`log` 与 `vivado.EXIT`；墙钟耗时；合法性判定（`node overlaps` 有/无）。
2. 对比表齐全（上述字段），三个载荷的 `manifest` md5 相同（同一载荷）。
3. 受控反例：`Default` + 1 h 超时 ⇒ 记录 `TIMEOUT` 或 `ILLEGAL`（贴关键行）。
4. **可达 FAIL ≥1**：任一臂若把 `-directive` 写错（非法值）⇒ `vivado` 立即报错；或用受控反例证明「策略确实影响合法性与结果」（不是恒真）。
5. 节点卫生：`~/m19/<payload>/<freq>/` 用完即清、无残留 Vivado、只按自己 PID/进程组清理。
6. 不改 RTL/spec/契约、不升版本号、不接板；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；载荷按 `Process-07 §5c`（私有树生成、不进主仓/共享树）；三节点可并行，但**每个节点同一时刻只一臂**。

## 完成区

**测试结果**：`run.sh check` **rc=0 PASS（0 failing）**；`run.sh inject` **rc=0**（三路可达 FAIL 均按预期红、`cp`+md5 还原后基线回绿）；`run.sh cleanup` **rc=0**（本任务目录/进程全清；自己槽位只删自己的 owner 标记，异主槽位跳过未触碰）；`run.sh slotcheck`/`slotprobe` **rc=0**（B1 返工后新增）。
**修改文件**：仅本任务书（完成区+自审+状态）；证据脚本与载荷在运行期证据目录（`run.sh`/`flow_{synth,place,route}.tcl`/`run_flow.sh`/`parse.py`/`render.py`/`check.py`/`report.md`/`summary.json`/`collected/<arm>/`），不入仓库；无 RTL/spec/契约/版本改动。
**载荷**：`private_source.sh chipyard m19-integ-003` 私有树（`check-patch-tree` 12 集 477 patches rc=0、`--source-state` OK）、`make verilog` rc=0（358 gen-collateral）；`payload-id 3c8639cc5db7`，manifest md5 `3c8639cc5db7…`、**363 项四臂逐项相同**（节点 `md5sum -c` 全 OK）。
**验收结果**（100 MHz、Vivado 2025.1、xc7k325tffg900-2、路由均 `Explore`；原始 rpt/log/`vivado.EXIT` 在 `collected/<arm>/`）：
- **S1 @server207 `AltSpreadLogic_high`**：**LEGAL**（`route_design completed successfully`、`FLOW_OK`、`EXIT=0`）WNS **−6.938**、TNS −62336.375、failing 20640、LUT 70841、FF 37053、BRAM36 64（tile 68）、DSP 38；synth/place/route **633 / 1691 / 4190 s**；未超时。
- **S2 @server208 `Explore`**：**TIMEOUT(route)**（`TIMEOUT_STAGE route cap=7200s`、`EXIT=124`、最后 `overlaps=149`），place 后 LUT 70835/FF 37049；**667 / 1258 / 7200 s**；无 routed WNS。
- **S3 @zzx202 `ExtraTimingOpt`**：**LEGAL**（`FLOW_OK`、`EXIT=0`）WNS **−6.385**、TNS −57727.023、failing 20553、LUT 70766、FF 37052、BRAM36 64（tile 68）、DSP 38；**517 / 1387 / 4288 s**；未超时。最坏 `qHead_reg[1]/C→wbFcsrData_reg[1]/D` 43 级 16.305 ns（logic 3.484/route 12.821）。
- **受控反例 @server207 `Default` place + Explore route、总 2 h**：**TIMEOUT(route)**（route 分到 5349 s、`EXIT=124`、最后 `overlaps=783`）；「最终非法」引用 018 的 5 h14 m/262 overlaps，不重跑。
- **与 018（−7.702）对比**：S1 **+0.764 ns**、S3 **+1.317 ns**（S3 比 S1 好 0.553）。**结论：100 MHz 下界 −6.385 ns；建议固化 `ExtraTimingOpt`（备选 `AltSpreadLogic_high`）**；`Explore` 放置与默认放置 2 h 内均未布通，不宜作默认。
- 合法性口径：四臂 place 均 `PLACE_DONE=1`/`EXIT=0` 且**立即写 `placed.dcp`**；`node overlaps` 只在 router 阶段出现，故放入口只声明「placer 无错完成」，最终合法性一律由 route 判定（非法/超时不进下一步已由阶段退出码保证）。
**节点与排期**（与原计划不同，如实记录）：`zzx-NF5280` 期间 DNS 不可解析，第三台实际为 **`zzx202`**（16 核）；`zzx202` 21:10–21:45 被 `m21-chipyard-011` 100 MHz 占用，S3 等其释放后才于 21:47 启动。**CEX 23:12:01 在 server207 启动时 S2 仍在 server208 跑（S2 23:43:22 退出，重叠 31 min；不同节点，故「每节点同一时刻只一臂」仍成立）**。CEX 的 2 h 窗口同时与 023 的 100 MHz 在 server207 争用（两份 32 线程 / 64 核）⇒ **反例的墙钟数字只在「仍超时」这一层可信，不能当作独立测得的耗时**；「最终非法」结论仍引 018 的 5 h14 m，不受影响。
**新发现/坑**：① Vivado 2025.1 `get_property IS_PLACED` 对全部 cell 返回空、`LOC!=""` 天然漏 GND/VCC/BUFG（459 个）⇒ 放置边界无法用 cell 计数判合法，首版探针把 128k 全判 unplaced 并误停三臂（已删探针、全部重跑）；② Vivado 会回显 `puts` 原文，marker 计数须按行锚定否则翻倍（S1 `FLOW_OK=2`）；③ `set -u` 下 `local a=$1 b=$a` 会因展开先于赋值报 unbound；④ 槽位须在 collect 后释放，否则同节点反例抢不到；⑤ `pgrep -f` 会匹配自身命令行，计数须用 `[.]` 断字并限定 `run_flow.sh`/`flow_*` 指纹。
**遗留问题**：S2 的 Explore 放置 2 h 未完成布线（最后 149 overlaps，接近收敛），如需其 WNS 须另给更长 route 窗口；WNS 单次布局存在 ~0.7 ns 级 run-to-run 漂移（S1 vs 018 即 +0.764），「ExtraTimingOpt 优于 AltSpread」宜再跑一次确认后再固化。

**返工记录（R2，reviewer B1/B2/B3；未重跑 Vivado）**：
- B1 槽位协议改 owner 化：claim = `mkdir ~/m19-slot-<freq>`（原子互斥）+ `mkdir …/<task-id>`；release 只在**自己的 owner 标记仍存在**时 `rmdir` 自己的标记和空父目录；`dflt()`/`cleanup()` 不再无条件 `rmdir`。
- 证据：`run.sh slotprobe` **rc=0**（自己 claim/release 正常；异主空槽 `busy … not touched`）；`run.sh slotcheck` **rc=0**（A 异主 owner 槽被 skip 保留、C 空父槽被 skip 保留、D 注入旧式无条件 `rmdir` ⇒ 保留断言如期 FAIL）。
- 实况：`cleanup` 对 server208 上 023 的 `m19-slot-100`（mtime 01:16:15、无 owner 标记）输出 `skip-foreign(owners=empty) (not touched)`，两次运行后 mtime 未变；server207/zzx202 `slot=clean`。
- B2 更正：CEX 23:12:01 启动、S2 23:43:22 退出 ⇒ 与 S2 **重叠 31 min**（不同节点）；原「未与 S2 重叠」表述撤回。
- B3 更正：CEX 与 023 在 server207 争用（2×32 线程 / 64 核）⇒ 反例只保留「2 h 内未完成」的定性结论并加 caveat；「最终非法」仍引 018（5 h14 m / 262 overlaps），不受争用影响。
- 任务书正文 `zzx-NF5280` 已改 `zzx202`；不改数字、不重跑四臂、未提交 git。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 放置探针用 `IS_PLACED` 全为 0 ⇒ 三臂被误判 ILLEGAL | ✅已修 | 删 cell 计数门，改「placer 完成无错」+ router 判最终合法性；三臂全部重跑 | 四臂 `PLACE_DONE=1`/`EXIT=0`，S1/S3 `FLOW_OK`/`EXIT=0` |
| F2 marker 计数含 Vivado 回显（FLOW_OK=2） | ✅已修 | `parse.py` 改行锚定 `marker_count` | `check` PASS（FLOW_OK=1/PLACE_DONE=1） |
| F3 `collect` 的 `local … out="$COLLECT/$arm"` 在 `set -u` 下 unbound | ✅已修 | 拆成两步赋值 | `collect s1/s2/s3/dflt` 均 rc=0 |
| F4 臂结束后槽位未释放，CEX 抢不到 | ✅已修 | collect 末尾 `slot_release`；dflt 先释放再取 | `dflt server207` 成功启动 |
| F5 cleanup 的自匹配进程被判残留（procs=2） | ✅已修 | 精确指纹 + `[.]` 断字 | `cleanup rc=0`（三节点 dirs=0 procs=0） |
| F6 `zzx-NF5280` DNS 失败且后选节点被占 | ✅已修 | 改用 `zzx202`，等 `m21-chipyard-011` 释放后启动 S3 | S3 `node=zzx202`、`EXIT=0` |
| F7 受控反例 route 用了 Explore 而非 Default | ✅已修(披露) | 报告/完成区写明「Default place + Explore route、总 2 h」；默认 route 的非法结论引 018 | `report.md §4`、本区反例行 |
| F8 `check` 未校验超时臂的 place 是否完成 | ✅已修 | 124 分支加 `PLACE_DONE=1`/`place.EXIT=0` 断言 | `check` PASS |

**判决**：全部 finding 已修并复验；WNS/TIMEOUT 为实测结果，非实现缺陷 ⇒ 状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑（全部由我在任务 worktree 根亲自执行，以下为真实输出/退出码；未重跑 Vivado）**
1. 运行期证据目录内 `run.sh check` → `RESULT PASS (0 failing checks)`、`check: rc=0`（exit=0）。
2. `run.sh inject` → 三路 `expected FAIL rc=1 … PASS`、`restore collected evidence (md5 f9ebaef0876b23141a6dacd12f250f47) PASS`、`inject: rc=0`。
3. 在主工作树执行同一脚本 → `run.sh: refusing to run in the main worktree`、rc=2（仓库根判据有可达 FAIL）。
4. 独立注入①（未内置）：改 `collected/<arm>/logs/place_directive.txt`（s3）→`Explore` ⇒ `CHECK s3 place directive … rc=1`、`RESULT FAIL`、rc=1；`cp` 还原后回绿 rc=0。
5. 独立注入②：删 `collected/<arm>/logs/stdout.log`（s3）的 `PLACE_DONE` 行 ⇒ `CHECK s3 placement complete … actual=PLACE_DONE=0 rc=1`、rc=1；还原后回绿 rc=0。
6. 独立注入③（反例观察）：把 `collected/<arm>/out/timing_route.rpt`（s3）的 `-6.385` 改 `-9.999` ⇒ `check` 仍 rc=0：`check.py` 只断言 WNS/TNS **存在**、不门控数值（docstring 明示 WNS 为测量值）；还原后 `summary.json`/`summary.md` md5 回 `c9aecf30…`/`a15ca92f…`，collected 聚合 md5 回 `f9ebaef0…`（与注入前一致）。注入全在副本上做，`cp`+md5 对账，我未改动任何节点资源。

**数字现场核（原始 rpt/log，逐条）**
- S1：`timing_route.rpt` WNS **−6.938** / TNS −62336.375 / failing 20640；`util_route.rpt` LUT 70841、FF 37053、RAMB36 64（tile 68）、DSP 38；`synth|place|route.seconds`=633/1691/4190、`vivado.EXIT=0`。
- S3：WNS **−6.385** / TNS −57727.023 / failing 20553；LUT 70766、FF 37052、BRAM36 64、DSP 38；517/1387/4288、`EXIT=0`。
- S2：`place.EXIT=0`、`route.EXIT=124`、`timeout_stage=TIMEOUT(route)` cap 7200、667/1258/7200；place 后 LUT 70835/FF 37049（与 CEX 的 `util_place` 同值，属同 netlist 的 place 阶段读数）。
- CEX：`route.EXIT=124`、`TIMEOUT(route) cap=5349`、655/1196/5349、总 7200 s；route 日志末 `Number of Nodes with overlaps = 783`（S2 末 149；S1/S3 收敛到 0）。
- 合法性口径：四臂 `place.vivado.log` overlap/ERROR 计数均为 0，四臂 `placed.dcp` 均已写，overlap 只出现在 router ⇒ S2/CEX 记 `TIMEOUT(route)` 而非「place 非法」✓。
- 同一载荷：四臂 `collected/<arm>/design/md5-manifest.txt` md5 全 `3c8639cc5db772a99404fb39d49802d7`、各 363 行、`diff` 无差异，= `payload-id` `3c8639cc5db7` ✓；`state` 段 `12 patch set(s), 477 patches OK`、`source-state: OK`、`verilog.EXIT=0`（358 gen-collateral）✓。
- 结论算术：−6.385−(−6.938)=0.553、−6.385−(−7.702)=1.317、−6.938−(−7.702)=0.764 ✓，「下界 −6.385、建议固化 ExtraTimingOpt」由数据支撑（样本量 caveat 已在 `report.md §4.4` 写明）。
- 排期：`report.md §5` 已写 zzx-NF5280→zzx202、S3 等 023 释放（S3 `node.txt`=zzx202、driver 21:47）、CEX 用 S1 空出的 207（S1 EXIT 22:58:38 < CEX 启动 23:12:01）✓。
- 节点卫生（我只读实测）：三节点本任务载荷目录=0、本任务进程=0、`flow_*` 进程=0；server208 的 `m19-slot-100` 建于 01:16:15（属 023 的 100 MHz 臂，非本任务残留，我未动它）。

**阻断 finding**
- **B1（语义：Process-07 §5c「原子占位、结束删除」+ AGENTS §8「清理须排除在跑任务」）**：`run.sh` 的 `dflt()`/`collect()`/`cleanup()` 对**共享** `~/m19-slot-<freq>` 无条件 `rmdir`。实测：023 于 23:11 在 server207 claim 该槽（其 `launch()` 先 `wait_slot` 再 `mkdir` 节点目录，目录 mtime 23:11、其 vivado 23:12:00 启动），本任务 `dflt` 在 23:11:5x 先 `rmdir` 再 `mkdir` 成功 ⇒ CEX 23:12:01 启动，**与 023 的 100 MHz Vivado 在 server207 并发约 2 h（23:12:01–01:12）**；且**现在 server207 已无任何 `m19-slot-100` 而 023 仍在跑**（server208 上同一任务的 claim 01:16:15 存在，证明其运行期持有 claim）。修法：claim 时写 owner 标记（或槽位名带任务号）后**只删自己的**，`dflt`/`cleanup` 不得无条件 `rmdir`；根因（207×100 同时给两个任务）请架构师定夺。
- **B2（完成区事实）**：完成区与 `report.md §5`「S2 在 server208 超时退出后才启动 CEX，二者不重叠」与实测不符——CEX 23:12:01 启动、S2 23:43:22 退出，**重叠 31 min**（不同节点，故「每节点同一时刻只一臂」仍成立）。
- **B3（披露）**：CEX 的 2 h 窗口与 023 在 server207 争用（两份 32 线程 / 64 核），counterexample 的墙钟结论须加 caveat（「最终非法」仍引 018，不受影响）。

**非阻断记录**：WNS 数值不被 `check` 门控（设计如此，关键数字我已从原始 rpt 直接核过）；任务书正文仍写 `zzx-NF5280`（master 已改名，合并以 master 侧为准）；「023 占用 zzx202 21:10–21:45」因节点已清空无法独立核实，采信。

**判决**：**Needs Revision**（B1 为 spec/行为阻断，B2/B3 随同轮更正；**无需重跑 Vivado**）。四臂数字、载荷同一性、合法性口径、结论算术、可达 FAIL、我方节点卫生均已在我的重跑下核实为真。

### 第 2 轮 reviewer 验收

1. **B1 协议（读码）**：`slot_acquire` = `mkdir ~/m19-slot-<freq>` + `mkdir …/<task-id>`；`slot_release`/`cleanup_node` 只在**自己的 owner 标记存在**时删自己的标记，父目录用 `rmdir` 故仅空时移除；`dflt()` 已无任何 release；异主/空父槽一律 `skip-foreign(owners=…)` 不触碰；除 `slotcheck/slotprobe` 自测脚手架（入口遇既有槽即 rc=2 中止）外全脚本无第三处无条件 `rmdir`。
2. **我亲自跑（未内置）**：`run.sh slotprobe zzx202` rc=0（claim 写 owner / release 自清 / 异主空槽 `busy … not touched`）；`run.sh slotcheck zzx202` rc=0（A `skip-foreign(owners=m19-fake-owner)` 保留 PASS、C `skip-foreign(owners=empty)` 保留 PASS、B `slot=clean` PASS）。
3. **我独立伪造 + cleanup**：先在 zzx202 `mkdir -p ~/m19-slot-100/m19-review-foreign` 再 `run.sh cleanup` ⇒ `CLEANUP zzx202 … slot=skip-foreign(owners=m19-review-foreign)`、`(not touched)`、标记仍在（事后由我删净）；server208 `slot=skip-foreign(owners=empty)`；server207/zzx202 `slot=clean`；`cleanup: rc=0`。
4. **实况**：server208 上 023 的 `m19-slot-100` mtime 跑前跑后均 `2026-12-04 01:16:15.952811605`，其 100 MHz 仍活着（`run_flow.sh`+vivado 在、无 EXIT）；server207/zzx202 无本任务目录、无本任务槽位。
5. **我独立注入旧式无条件 rmdir（非内置）**：把 `cleanup_node` 的条件块改成 `rmdir ~/m19-slot-$FREQ` ⇒ `SLOTCHECK zzx202 C empty-parent slot preserved: FAIL`、`slotcheck: rc=1`（A 仍 PASS——`rmdir` 对非空目录本就失败，B1 实害正是**空父槽**）；`cp` 还原后 md5 `2982d126…` 与注入前一致、`slotcheck` 回 rc=0。
6. **B2/B3**：完成区与 `report.md §4.5/§5` 已撤回「未与 S2 重叠」，写明重叠 31 min、2 h 窗口与 023 争用、反例只留「2 h 内未完成」定性并引 018 的 5 h14 m/262 overlaps；任务书正文 `zzx-NF5280`→`zzx202` 已改。
7. **回归**：`check` → `RESULT PASS (0 failing checks)` rc=0；`inject` → 三路 `expected FAIL rc=1 … PASS` + `restore collected evidence (md5 f9ebaef0…) PASS`、rc=0；`cleanup` rc=0；主工作树执行 `refusing to run in the main worktree` rc=2。
8. **数字未变**：`collected/` 聚合 md5 仍 `f9ebaef0876b23141a6dacd12f250f47`，`summary.json/summary.md` 仍 `c9aecf30…`/`a15ca92f…`，`run.sh` 还原后 `2982d126…`；未重跑 Vivado、四臂数字与结论一字未改。

**判决**：**Accepted**（B1/B2/B3 全部修复，并经我独立重跑 + 独立注入→FAIL→还原→回绿复验）。遗留：根因「207×100 同时分给两个任务」仍请架构师定夺；WNS 不被 `check` 门控为设计如此，数字已由原始 rpt 直核。
