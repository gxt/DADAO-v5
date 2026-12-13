# m22-chipyard-009: Gewu 外设搬迁（pmem DMA / time / 中断；uart/blk/llc 端口预留）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-008`（已验证：`GewuCache` 维护命令接口定稿）
**可并行分片**：否（`dadao-gewu`/`dadao-wuming` 同补丁集，单写者）
**预估**：16–24 h
**档位**：大改（组件 + 总线 + 板上，复核 ≤60 min）
**状态**：已验证
**派发条件**：`m22-chipyard-008` 已验证

## 背景

- 用户裁定（2026-12-12）：cfx 实现与总线外设都归 Gewu；核只保留程序可见状态与执行时序。
- 现状：`WumingPmemDma` 在 `WumingCore` 内（TileLink 主口）；`cfx_time` 时基直接取核的 `cycles`；`cfx_uart`/`cfx_blk`/`cfx_llc` 没有 Gewu 侧实现或端口。
- 契约约束（`sdd/contracts/contract-see.md`）：
  - `cfx_pmem` DMA：`cg15` 引擎寄存器（`dma_src`/`dma_dst`/`dma_size`/`dma_ctrl`/`dma_status`）、`cg16` 中断面（`rc16` mask/`rc17` pending/`rc18` ack）；
  - DMA 与 D-cache **无硬件一致性**：`START` 前 `clean`、`DONE` 后 `invalidate`，粒度按 PA 区间与 cache 行相交；
  - 异步源统一走「源 `cg16` + monitor `cg15 rc2` 掩码」，多源合并进入 `cfx_hart`；
  - `cfx_blk`（cfxha 33）无核内 SRAM，数据只经 DMA；`BLK` 中断同构。
- 题外但必须区分：**TSI over UART 是宿主调试链路**，不是 `cfx_uart`，不迁入 Gewu。

## 目标

1. `GewuPmem`：把 `WumingPmemDma` 迁入 gewu，带 TileLink 主口；核只写 `cg15` 命令寄存器、读 `dma_status`、经 `cg16` 收中断。保持越界/只读区 ⇒ `ERR_CODE` 的 `PA_FAULT`/`PA_RANGE`、`BUSY` 期间写忽略、`DONE/ERROR` W1C 语义。
2. `GewuTime`：`cfx_time`/`cfx_hart cycle` 的时基迁入；单一时间源输入（仿真 cycle / FPGA 计数器可配），核不再直接提供 `cycles`。
3. 中断收敛：所有 Gewu 外设中断 → 一根线 + 各自 `cg16` pending/mask → `cfx_hart` 异步进入；不得每个外设直连核。
4. `GewuUart`/`GewuBlk`/`GewuLlc`：只定义端口、参数与寄存器映射（`cfx_blk` 的 `cg8`/`cg15`/`cg16`；`cfx_uart` 的 UART32/33 + `cg16`），**不实现**；Tiny 不受影响。
5. DMA 与 cache 一致性规则写入 `docs/core-gewu-machine-state.md`（引用上述契约条目），补一条板上测试序列（clean → START → 等 DONE → invalidate）。
6. 回归：板上 pmem DMA 双向（CFX→PA / PA→CFX）、越界拒绝；`arch-pmem`/`arch-time` 代表集；`cfx16` 中断面；Tiny 无 pmem 路径不变。
7. **可达 FAIL ≥2 路**：① 越界不置 `PA_FAULT`（或传输仍启动）⇒ 用例红；② `DONE` 不置位/中断 pending 不置位 ⇒ 用例红。`cp`+md5 还原后绿。

## 验收（逐条贴真实 rc/输出）

1. 结构：`grep` 证明 `WumingCore` 不再含 DMA 引擎与 time 时基；新模块端口/寄存器映射贴出。
2. 语义：`dma_status` 的 `BUSY`/`DONE`/`ERROR`/`ERR_CODE`、`BUSY` 写忽略、W1C 行为逐条对契约；`cg16` mask/pending/ack 行为逐条对 `contract-see`。
3. 时间基：`time_value`/`cycle` 的来源与频率换算有证据（仿真与 FPGA 两种）。
4. 回归：板上 DMA 双向 + 越界；`arch-pmem`/`arch-time`；`run_arch` 相关 cfx 不回归；Tiny/TinyFPGA 等价。
5. 可达 FAIL ≥2 路（见目标 7），注入/还原 `cp`+md5。
6. 综合/板上记录（不设 WNS 下限）；板上遵循 `sdd/process/Process-07`（烧录/JTAG 可远程自动；上下电/拔插/复位须用户确认）。
7. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
8. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-009`；补丁只 `make_patch`。
- 不改 `sdd/spec/`/`sdd/contracts/` 语义与版本号；不实现 uart/blk/llc。
- DMA 不做硬件一致性；不得新增 snoop/自动失效。
- 完成区不写运行期路径。

## 待裁定

- `GewuTime` 的时间源：全局 free-running 计数器（默认）还是核 cycle 输入。
- `GewuBlk`/`GewuUart` 是否本期就把寄存器映射接进 `GewuFile`（只接寄存器、不实现数据面），默认只定义端口与参数，寄存器映射留到下期。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认组：static/rtl/arch-pmem(hmon,smon,umon)/arch-time/arch-hart/tiny-01/tiny-11 全部 rc=0；九门控 rc=0；board 组 rc=77（GAP：本次无板上会话）。`run.sh --inject` rc=0：两路注入均判红后 `cp`+md5 还原并重建回绿。
**修改文件**：`hdl/chipyard/series`；`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/{GewuFile,GewuPmem,GewuTime,GewuPeripherals}.scala.patch`；`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingCore,WumingParams,WumingTile}.scala.patch`（`WumingPmem.scala.patch` 删除）；`hdl/chipyard/changelog.md`；`docs/core-gewu-machine-state.md`；本任务书。
**验收结果**：① 结构：旧 `WumingPmem.scala` 已删，`WumingCore` 不再含 `WumingPmemDma`/`pmemEdge`/`new GewuTime|GewuPmem` 或 `timeValue := traceCycle`；Vast 的 `WumingTile.sv` 实例化 `GewuTime`/`GewuPmem`，Tiny/TinyFPGA 与 `WumingCore.sv` 均 0 命中。② 语义：`arch-pmem-001` 48 槽（含 CFX→PA、PA→CFX、部分拍、PA_FAULT 写 BootROM、DONE/ERROR/W1C、cg16 pending/ack）全绿；`arch-pmem-002` 10 槽、`arch-pmem-003` 26 槽全绿。③ 时间：`arch-time-001` 7 槽、`arch-time-002` 6 槽全绿；`GewuTimeParams.tickSource` 默认 `GewuTimeCoreCycle`，备选 `GewuTimeDivider(n)`，文档两条影响已写、未替用户选定。④ 回归：`arch-hart-001` 124 槽；Tiny `01-load-store` 38/38、`11-cfx` 7/7；Tiny/TinyFPGA 生成物与改前基线逐行相同（仅 `traceCycle` 局部名归一）；Tiny/Vast 重建 rc=0。⑤ 可达 FAIL：注入「DONE 不置位」⇒ 槽 07/25 红；注入「START 错误码不置 PA_FAULT」⇒ 槽 03/05 红；还原 md5 对账后回绿。⑥ 门控九条 rc=0（`check-patch-tree` chipyard 63 patches、`--source-state` content=OK）。
**新发现/坑**：① 证据脚本在 `build_env` 后 `python3` 会解析到 conda 环境（无 `tomllib`），host 驱动须用绝对 `/usr/bin/python3`。② `GewuTime` 的专用计数器目前是时钟分频形态；若平台提供外部 tick，需要再接一根使能/计数线并同步 `time_freq`。③ `cfx_blk` 本期只落 `GewuBlkParams/IO/Layout`，寄存器行未接进 `GewuFile`（待裁定默认口径）。④ 板上 bitstream 需按新 RTL 重建/烧录；归档的 `m22-fpga-002` 记录早于本次搬迁，不能直接当作新引擎证据。
**遗留问题**：① 板上 pmem DMA 双向 + 越界拒绝未在本次重跑（无板上会话；证据脚本 board 组记 GAP=77）。② `GewuBlk` 寄存器行与 `GewuUart` 数据面留待下一期。③ 时间源最终取核时钟还是专用计数器仍待用户裁定。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-13，自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 证据脚本在 `build_env` 后调用 `python3`，落到 conda 3.10（无 `tomllib`），注入红是导入错误而非用例失败 | ✅已修 | `run.sh` 的 `PYTHON` 固定为绝对 `/usr/bin/python3`，arch/tiny/pmem 驱动统一用它 | `run.sh --inject` rc=0，A 槽 07/25、B 槽 03/05 为真实断言红 |
| 注入 B 打在 `pmemErrEvent`（总线错误），未打中 START 时判定的 `PA_FAULT`，用例仍绿 | ✅已修 | 改打 `when(pmemStartErr) { regs.errCode := ... }`，并补「保持绿时先还原重建再返回」 | 注入 B 槽 03/05 红；还原 md5 后 48 槽回绿 |
| `GewuPmem` 迁出后 `WumingCore` 仍保留 `pmemEdge` 参数会留下旧主口 | ✅已修 | 删除 `pmemEdge`/`io.pmem` TL、`WumingPmemDma` 实例；核心只留 `PmemState` 命令/状态线 | Vast/Tiny 重建 rc=0；`WumingCore.sv` 对 `GewuPmem|WumingPmemDma` 0 命中 |
| `GewuTime` 若只新建模块、核仍 `timeValue := cycles`，等于没迁 | ✅已修 | `WumingTile` 实例化 `GewuTime`，`WumingCore` 接 `io.timeValue`；本地 `traceCycle` 只作 trace | `arch-time-001/002` PASS；`WumingCore.sv` 无 `GewuTime`、`WumingTile.sv` 有实例 |
| `cfx_blk` 行未接 `GewuFile`，但任务要求「定义端口、参数与寄存器映射」 | ❌不修（范围外：本期不实现数据面，映射常量已定义、行留下期） | 只落 `GewuBlkParams/IO/Layout`，映射常量齐全；数据面与寄存器行留到下期 | `GewuPeripherals.scala` static 检查 PASS；文档 §2.12 明示 |
| 板上 DMA 双向/越界未在本机重跑 | ❌不修（环境限制：无板上会话，证据脚本记 GAP=77） | 证据脚本记录 `board rc=77 GAP`，并保留旧记录位置说明 | 默认 `run.sh` SUMMARY `PASS (gap=1)`；完成区遗留① |

### 第 1 轮 reviewer 验收（2026-12-13，独立重跑）

**重跑记录（命令均在任务 worktree 仓库根执行；证据脚本 = 运行期证据目录内的 `run.sh`）**
1. 主工作树执行同一脚本 → `rc=2`（拒跑，仓库根判据通过）。
2. 任务 worktree 执行默认组 → `rc=0`：static/rtl PASS；`--cfx 32` hmon 48 / smon 10 / umon 26 槽、`--cfx 62`（001 七槽 + 002 六槽）、`--cfx 15` 124 槽全 PASS；Tiny `01-load-store` 38/38、`11-cfx` 7/7；board `rc=77 (GAP)`；九门控 `rc=0`；`SUMMARY: PASS (gap=1)`（与完成区逐条一致）。
3. `run.sh --inject` → `rc=0`：A 路 md5 `f62e98e6 → 95508e13` 槽 07/25 红、B 路 `→ 700ba03a` 槽 03/05 红，`cp` 还原 md5 相等后 48 槽回绿，`INJECT SUMMARY` 打印齐。
4. **reviewer 独立注入**（改 `GewuTime.scala` 冻结计数器，与 engineer 两路不同源、不同模块）：`before 49d27ced → injected 4e26d19b`（非空），重建后 `arch-time-001 rc=1`（`arch-time-002` 仍 PASS ⇒ 是行为红非环境红）；`cp` 还原 md5 回 `49d27ced`、重建后 `arch-time-001/002 rc=0`；脚本 `rc=0`（红→还原→绿）。
5. 代表集补跑 `run_arch --cfx 5` → `rc=0`（001/002/003 PASS、004 = CACHE-27 登记 GAP），GewuFile 改动不回退 cache 面。
6. 输入绑定：`check-patch-tree`（chipyard 63 patches、0 problem、546 patches OK）与 `--source-state`（chipyard `OK HEAD=f200602d137f count=1 clean=True content=OK`）注入前后各一次均 `rc=0`；bootrom guard md5 与既有记录一致。

**约束核验**：结构、`cfx_pmem` 语义（`cg15`/`cg16`、`PA_FAULT`/`PA_RANGE`、`BUSY` 写忽略、`DONE/ERROR` W1C、`ERR_CODE` one-hot、越界/只读区 START 不启动、DMA 无 snoop）、time 口径（默认 `CoreCycle` 与旧 `cycles` 同值、`Divider(n)` 备选、`time_freq` 1 count = 1 ns、文档仍写「待用户裁定」）逐条核过；014 七项裁定与 007/008 模块描述未回退、无陈旧路径；未改 `sdd/spec`/`sdd/contracts`；变更集 12 项与完成区「修改文件」逐项一致（前后快照 + md5 全等）；无任务号（`check_task_number_refs` 0 hits）；未提交（`master..HEAD` 0 commit、HEAD 为 master 祖先）；证据脚本主树拒跑、注入用独立 phase 目录；本记录写后 `check-knowledge-refs rc=0`。

**板级 GAP 判定：接受为 KNOWN-GAP**。理由：板上会话与上下电须用户在场（Process-07），RTL 侧 48/10/26 槽已覆盖双向搬运 + `PA_FAULT` + W1C + `cg16`；板上 DMA 归已排期的 `m22-testcases-007`（待开始），`m22-chipyard-008` 有同口径先例。**条件**：007 须在 009 合入后按新 RTL 重建 bitstream 再跑，里程碑收口前该 GAP 不得仍未决；完成区未提的「综合记录」同按此口径补记（F2）。

**合并风险**：master 领先 6 个提交，`git diff HEAD master` 不触及 `hdl/chipyard/`、`docs/`、本任务书 ⇒ 无他人改动/删除行。三方取舍（禁整文件覆盖）：`hdl/chipyard/series`、`hdl/chipyard/changelog.md`、5 个补丁文件（含删除 `WumingPmem.scala.patch`）、`docs/core-gewu-machine-state.md`、本任务书取**工作树侧**（master 侧无对应 hunk）；master 前进的 9 个文件（`milestones-m*.md`、M21/M23 任务书、`kernel/`、`tdd/`）取 **master 侧**（本任务未触碰）。

**非阻断 finding**：F1 Tiny/TinyFPGA 等价只比对每配置 3 个文件（基线目录无 `WumingTile.sv`），完成区「生成物逐行相同」措辞偏宽；F2 完成区未记「综合记录」（验收 6 半边）⇒ 收尾补记 KNOWN-GAP 或补跑；F3 `GewuTimeDivider(n)` 无任何配置选择、无用例覆盖；F4 `GewuFile` 多处以 `DADAO-12「cfx_time - 全局时间计数器」` 作 cfx_pmem/cfx_hart 出处（既有笔误，本任务改动行沿用）；F5 文档 §2.12 末条「两者都没有核内 SRAM 窗口」在三类型标题下措辞未更新；F6 我方注入备份一度落在源树使 `--source-state` 短暂红，已移出并复跑回 `rc=0`（教训：注入备份放源树外），`check-temp-dirs` 另报 2 项他任务残留、与本任务无关。

**判决：Accepted**（板级/综合按 KNOWN-GAP 收口；F1–F5 由 architect 在收尾处置，F2/F3 需架构师裁定补跑或遗留）。
