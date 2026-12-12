# m22-chipyard-005: wuming 写口「动态索引」CE 扇出（probe-first）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-004`（已验证）；probe 结果**必须**交 `m22-chipyard-006`（寄存器端口面）与 `m22-chipyard-010`（3R2W/复制阵列实现）
**可并行分片**：否（寄存器堆写口，单写者）
**预估**：4–8 h
**档位**：中改（probe-first，复核 ≤40 min）
**状态**：待开始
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
- 若 probe 显示热点、但修法与 `m22-chipyard-010` 的端口重构（`rd` 3R2W / 复制阵列）重叠：优先记录**分 bank 的定量数据与设计建议**，可不动 RTL，交主会话裁定；避免与 010 重复改同一结构。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
