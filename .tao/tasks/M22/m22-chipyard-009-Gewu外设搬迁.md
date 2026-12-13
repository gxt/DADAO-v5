# m22-chipyard-009: Gewu 外设搬迁（pmem DMA / time / 中断；uart/blk/llc 端口预留）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-008`（已验证：`GewuCache` 维护命令接口定稿）
**可并行分片**：否（`dadao-gewu`/`dadao-wuming` 同补丁集，单写者）
**预估**：16–24 h
**档位**：大改（组件 + 总线 + 板上，复核 ≤60 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
