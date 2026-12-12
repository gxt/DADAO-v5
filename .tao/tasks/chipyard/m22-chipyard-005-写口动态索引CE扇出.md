# m22-chipyard-005: wuming 写口「动态索引」CE 扇出（probe-first）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-004`（已验证）；probe 结果**必须**交 `m22-chipyard-006`（寄存器端口面）与 `m22-chipyard-010`（3R2W/复制阵列实现）
**可并行分片**：否（寄存器堆写口，单写者）
**预估**：4–8 h
**档位**：中改（probe-first，复核 ≤40 min）
**状态**：已验证
**派发条件**：`m22-chipyard-004` 合入后派单，作为重整链第一件

## 背景

`discussing.md`「写口『动态索引』造成的 CE 扇出（wuqing 与 wuming 同源）」记录：

- 把寄存器数组写成 `Vec(4)(Vec(64))` / `Vec(64)` 后用 `arr(grp)(idx) := data` 写，综合会把 `grp`+`idx` 的译码扇到**全部** bit 的 CE；一条指令只写一个 bank/一项，但物理上索引网仍跨整张表，route 占 85–95%。
- wuqing 已实测（`WuqingMdu.busy` 12.374 ns 等），并立 `m21-chipyard-039/040/041/042`（probe-first）。
- **wuming 同源**：`WumingRegFile` 的 `rd(rdWIdx)`/`rb`/`ra` 各 64×64、`rf(64×8×8)` 都是动态索引写；`m19` 时代未按此根因处理（当时 worst 是 `qHead→memData`），结构上同样有 4096 CE/bank 的潜在扇出。
- 修法（按 probe 选）：① 按 bank 拆独立写口，`grp` 先译成 per-bank enable，bank 内再 6→64；② 索引在 ID/WB 入口预译成一位热码并寄存，写口只做 `bank_en & onehot`；③ 物理上把各 bank 的 FF 放到自己的读口旁，索引网按 bank 复制、降 fanout。

## 目标（probe-first，不热就只记录）

1. **probe**：对 wuming 的写口做 `report_timing -to [get_cells -hier -filter {NAME =~ *rd*|*rb*|*rf*|*ra*|*WIdx*}]`，记录：
   - 最差路径的 `Data Path Delay`/route 占比/`FLAT_PIN_COUNT`/CE 扇出；
   - 是否进入 top-100 族；与 50/100 MHz 的 WNS 关系。
2. **判定**：若未进入热点族，只记录「wuming 当前写口未成为 worst」并**不改 RTL**；若热，按上面修法选一（优先 ② one-hot 预译，或 ① per-bank enable），并给前后对比。
3. **功能等价**：`run_arch` 代表集/`inst` 回归（写口语义不变：四组寄存器、`rf`、RAS）。
4. **资源/时序**：LUT/FF/BRAM/DSP、WNS/TNS；不改 ISA/ABI/spec。
5. **可达 FAIL ≥1 路**：把修好的写口改回动态索引 ⇒ 结构/时序断言红（或 probe 重新出现高扇出）；`cp`+md5 还原后绿。
6. **交接**：probe 结果（每 bank 的 CE 扇出、route 占比、是否热点、推荐修法）写入完成区，供 `m22-chipyard-006` 的端口面与 `m22-chipyard-010` 的 3R2W/复制阵列决策直接引用；不得只留在运行期日志。

## 验收（逐条贴真实 rc/输出）

1. probe 报告：写口路径的 `Data Path Delay`/route/`FLAT_PIN_COUNT`/CE 数；top-100 族是否包含。
2. 判定与处置：不热 ⇒ 只记录（不改 RTL）；热 ⇒ 修法 + 前后 WNS/资源对比。
3. 功能：`run_arch` 代表集/`inst` 回归 rc=0；写口语义不变。
4. 可达 FAIL（见目标 5）；注入/还原 `cp`+md5。
5. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-005`；补丁只 `make_patch`。
- 只做 wuming；wuqing 的 039–042 不在本任务范围。
- 不改 `spec/`/`contracts/`；不改 ISA/ABI 语义。
- 完成区不写具体运行期路径。

## 待裁定

- 修法选择（①/②/③）由 probe 决定；若 probe 显示不热，默认不改 RTL，只记录。
- 是否顺带把 `rf` 的 8×8 子结构一起处理；默认按 probe 决定。

## 完成区

**测试结果**：全绿。运行期证据目录内的 `run.sh` rc=0（sources/scope/static 43/probe 70/gates 8 段，`SUMMARY: PASS`）；`run.sh --inject` rc=0：跨 bank 写 ⇒ static 红（1 FAIL）；伪造写口热点（slack 0.050 / CE 单网 4096 / top-100 入 12 条）⇒ probe 红（4 FAIL）；两次 `cp`+md5 还原相等后回绿。
**修改文件**：本任务书；`components/**` 零变更（scope 断言 `components/chipyard/patches` 变更集为空），未改 `spec/`/契约，未提交 git。
**验收结果**：probe 复用前一任务交付的 50 MHz routed checkpoint（20 ns，RTL 与 master 等价），未开新综合轮次；按 `*/rf/<bank>_*_reg*`+`REF_NAME=~FD*` 取 cell、`FLAT_PIN_COUNT` 计扇出。
- 设计级：WNS **+0.150**（clk_pll_i/MIG-AXI，`cnt_read_reg[0]/CE`）；核组 `mmcm_clkout0` WNS **+0.440**；top-100（0.150–0.499）核组仅 2 条、**regfile 端点 0 条**。
- `rd`（4032 写行 + 64 虚拟行）：CE 网 63、单网最大 **65**、译码 LUT 63；写数据 **+13.088**（7.009 ns/0 级）、写使能 **+9.743**（10.021/2 级）。
- `rb`：写数据 **+14.843**（4.972/0 级）、写使能 **+8.936**（10.745/2 级）；虚拟 `rb0`(IP) **+1.184**（18.304 ns/34 级，`dcache/tagStore_7_6→rb_0`）。
- `rf`（4032 写行 + 28 虚拟行，FCSR 常量化 36 位）：CE 网 **504**（行×8 字节面）、单网最大 **9**；写数据 **+14.698**（5.316/0 级）、写使能 **+11.049**（8.729/1 级）；虚拟 `rf0` **+6.236**（13.666/6 级，`fpm/foSel→rf_0_0`）。
- `ra`：CE 网 63、单网最大 65；写数据 **+9.268**（10.355/4 级，`wbValid→ra_52`）、写使能 **+7.313**（12.238/5 级）。
- route 占 94.8–97.0%（与「动态索引 route 85–95%」同象），但级数 ≤5、写口路径最小余量 **+7.3 ns**（虚拟第 0 行另计）；索引网 `wbRdIdx` 65 / `wbRbIdx` 64 / `wbRfIdx` 190（已复制）/ `ras/wbRaEn` 65 载。
- **判定：不热 ⇒ 只记录、不改 RTL**（与「待裁定：由 probe 决定」一致）。
- **交 006**：① 端口面按 bank 独立写口（rd/rb 各 63 译码 LUT，rd/rb/ra 各 63 CE 网、单网最大 65；rf 行×8 面 504 网、单网 9）；② 第二 `rd` 写口（3R2W）按结构估算 <200 LUT（+63 译码 +64 CE-OR +64 位 D 2:1），50 MHz 无新增关键路径；③ 真正的寄存器堆时序项是**虚拟第 0 行**（`rb0` +1.184 / `rf0` +6.236，每拍由组合 IP/FCSR 锥直写数组 D），宜给专用寄存器或寄存 D 输入。
- **交 010**：① 四 bank 已独立、无跨 bank 索引网，「按 bank 复制降 fanout」已天然成立；② one-hot 预译无收益（CE 每行 1 LUT、写数据 0 级、写使能 1–5 级，全部起于 `wb*` 级寄存器）；③ 3R2W/复制阵列与现结构不冲突；按本实现实测延迟推算，升 100 MHz 时 regfile 内先受限 `ra` 使能 12.238 ns 与 `rd` 使能 10.021 ns。
- 功能：cfx5/chipyard 代表集 smoke（`arch-cache-001`，既有 master 等价仿真器，本任务零 RTL 变更）**rc=0**，bootrom 窗口一致（证据在运行期证据目录）。
**新发现/坑**：① 重开 routed dcp 的 `FANOUT` 为空，只能用 `FLAT_PIN_COUNT`；带 `[n]` 的 cell 用 glob `*/rf/<bank>_*_reg*`+`REF_NAME=~FD*` 比 `-regexp` 稳；② `timing_path` 的属性是 `ENDPOINT_PIN`/`STARTPOINT_PIN`（`END_POINT*` 不存在）；③ `rf` 综合后 4060 FF（第 0 行 28 位），不是 4096；④ 不排除第 0 行会把 `rb0` 的 IP 锥（+1.184）误当写口路径；⑤ `ra` 的 CE 网无 OUT 驱动脚，`ce_driver` 查询为空。
**遗留问题**：无 RTL 变更（写口语义未变），功能回归仅作冒烟；`rb0`/`rf0` 虚拟行路径交 006 处置；50 MHz 不设 WNS 门限（用户口径）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 首两轮 probe 分别因 `END_POINT_PIN`（属性不存在）与 `-regexp` 命名空间（`_reg[0-9]` 单字符）失败，未产出事实 | ✅已修 | 改用 `ENDPOINT_PIN`/`STARTPOINT_PIN` 与 glob `*/rf/<bank>_*_reg*`+`REF_NAME=~FD*`；`pget` 兜住属性异常 | 第三轮 `rc=0` / `PROBE_OK`，83 条事实；probe 组 70 PASS |
| F2 `rb`/`rf` 的「写数据路径」最大 slack 落在虚拟第 0 行（`rb0`=IP、`rf0`=FCSR，经 D 脚每拍写），会误判成写口热点 | ✅已修 | probe 按 `_0_reg`/`_0_<byte>_reg` 拆出 row0，另报 `path_row0_*`；写口数据路径只在 1..63 行上取 | `rb` 写数据 +14.843 vs row0 +1.184；`rf` +14.698 vs row0 +6.236 |
| F3 `rf` 综合后 4060 FF（第 0 行 28 位），按 4096 断言会假红 | ✅已修 | check 按实测记 4096/4096/4060/4096，并断言 `rows_ffs==4032`、`row0_ffs` 逐 bank | probe 组 `rf_ffs`/`row0_ffs` PASS |
| F4 高扇出普查在无 `NAME` 的层次网上 `lmap` 抛错（前轮 rc=1） | ✅已修 | 该段全部改走 `pget`，缺值跳过 | 第三轮打印 `hifan_nets_gt256=10079` 后 `PROBE_OK` |
| F5 断言可达 FAIL 与还原纪律 | ✅已处置 | `--inject` 两段：跨 bank 写（`rd` 由 `rb` 索引/使能驱动）与伪造热点事实；各自独立 phase 目录，`cp`+md5 还原 | static 红 1 FAIL / probe 红 4 FAIL；md5 `58a52079f3e6`、`5c3ff61744df` 还原相等后回绿 |
| F6 注释/任务号 | ✅已处置 | 证据脚本与 RTL 无任务号、无辩解型注释（本任务未改 RTL） | `git diff` 仅本任务书 |

**判决**：F1–F6 已修/已处置且有复验；probe 结论「不热、不改 RTL」与任务「待裁定」一致；状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑（均在任务 worktree 仓库根亲跑，真实退出码）**
- 运行期证据目录内的 `run.sh` → `PHASE sources/scope/static/probe/gates: rc=0`、`SUMMARY: PASS`、**EXIT=0**；static **43** PASS、probe **70** PASS、GATE **8** 项全 rc=0（patch-tree / source-state / changelog / index-blobs / dirs / no-residue / knowledge-refs / tasks）
- `run.sh --inject` → `INJECT cross-bank: static rc=1`（`FAIL static/rd_not_written_by_rb_index`）；`INJECT probe-hot: probe rc=1`（4 FAIL：top100_fact 12≠0、ce_max_load 4096、data_slack +0.050、slack_matches_raw）；两次 `cp`+md5 `58a52079f3e6 → equal`、`5c3ff61744df → equal` 后 restore rc=0；**EXIT=0**
- 主工作树执行 → `run.sh: refusing to run in the main worktree`，**EXIT=2**
- **reviewer 独立注入**（private 源树 `WumingRegFile.scala` 的 `when(io.rfWMask(i))` → `when(true.B)`，注入前 `cp`+md5 `58a52079f3e6…`）→ `run.sh` **EXIT=1**：`FAIL static/rf_write_is_byte_masked`、`PHASE static: rc=1`、`PHASE gates: rc=1`（`check-source-state` 报 chipyard dirty `WumingRegFile.scala`）；`cp` 还原 md5 相等 → `run.sh` **EXIT=0**、`SUMMARY: PASS`
- 功能冒烟 `arch-cache-001` 亲核 `rc=0` / `verdict=PASS`（`check_cache_rtl: PASS`）

**数据复核（原始产物，非完成区转述）**
- `top100.tsv` 亲查：100 行、slack 0.150–0.499、`mmcm_clkout0` 组 **2** 条（rank 76/84）、`/rf/(rd|rb|rf|ra)_` 端点 **0** 条；`core_group_wns.rpt` `Slack 0.440`；facts `design_wns=0.150 group=clk_pll_i`
- `ra_enable.rpt` 原文 `Slack (MET) : 7.313ns` / `Data Path Delay: 12.238ns (route 95.318%)` / `Logic Levels: 5`；其余 bank 由 check.py 对 `*_data/enable.rpt` raw↔fact 逐字段对拍全 PASS
- 与完成区逐项一致：rd 13.088/9.743、rb 14.843/8.936/虚拟 rb0 1.184、rf CE 504 网·单网 9·14.698/11.049/虚拟 rf0 6.236、ra 9.268/7.313、route 94.8–97.0%、写口最小余量 +7.3、rd/rb/ra CE 63 网·单网 65·译码 LUT 63、rf 4060 FF（row0 28）、索引网 65/64/190/65
- 方法核：`open_checkpoint routed.dcp` 取自 server207 上 004 交付的 50 MHz 流（目录名 = 004 bit payload `0dd7d652cb4d`，dcp mtime 18:52 早于 20:00 probe）；`mmcm_clkout0` PERIOD **20.000**；CE 扇出用 `FLAT_PIN_COUNT`（重开 dcp 的 FANOUT 为空）；分 bank `*/rf/<bank>_*_reg*` + `REF_NAME=~FD*`；**top-100 无 `-to` 过滤**、per-bank `-to` 取该 bank 的 D/CE pins ⇒ 不会漏 regfile 端点；`BASE=d4309dea8`，`components/chipyard` 对 master 无 diff ⇒ RTL 等价

**约束核验**：不改 RTL（scope PASS，变更集仅本任务书）✓；`components/**` 零变更 ✓；未提交（`git status` 仅本任务书 M，HEAD `d4309dea8`）✓；完成区 15 行 ≤30 ✓；完成区/审阅记录无 `.work/**`、家目录、宿主绝对路径 ✓；`check_task_number_refs` report rc=0、证据脚本无任务号形态 ✓

**交接评估（006/010）**：可执行、数据齐。按 bank 独立端口面有逐 bank 计数；regfile 内最紧路径确为虚拟第 0 行（rb0 +1.184 / rf0 +6.236，且不在 top-100），给专用寄存器/寄存 D 的建议有据；跨 bank 索引网无（12 项 static 断言 + watch 网 load 64–190）；one-hot 无收益由 0 级/1–5 级 + `wb*` 起点支撑；3R2W 不冲突成立。
**非阻断 finding**：F-a「第二 `rd` 写口 <200 LUT、50 MHz 无新增关键路径」是**结构推算**（63 译码 +64 CE-OR +64 位 2:1 = 191），无第二写口综合实测，006 落地须复测；F-b「route 94.8–97.0% 与 85–95% 同象」中 97.0 已超所述区间上限，措辞宜收紧；F-c 证据脚本输出前缀 `M22005` 属任务号压缩形，位于 `.work`（门控不扫），收尾时留意。

**判决：Accepted** —— 验收命令块在 reviewer 亲跑下全绿（含独立注入 → 红 → 还原 → 回绿），数据与原始报告逐项吻合，硬约束无违反；阻断项：无。
