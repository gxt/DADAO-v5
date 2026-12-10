# m22-fpga-002: Vast DDR3/MIG 接入（与 Rocket 同构）

**模块**：fpga
**项目里程碑**：M22
**依赖**：`m22-chipyard-002`（Vast `MEM_AXI4` 端口，已验证）、`m22-infra-001`（fesrv/SimDRAM 链）
**可并行分片**：否（单板壳 + MIG）
**预估**：16–24 h
**档位**：大改（板级 DDR + 综合，复核 ≤60 min）
**状态**：待开始
**派发条件**：`m22-chipyard-002` 已验证

## 背景

用户 2026-12-10 裁定：DDR/MIG 与 Rocket `vivado-risc-v`/Genesys2 保持一致。参考做法（`board/genesys2/riscv-2021.2.tcl`）：

- Rocket `MEM_AXI4` → `DDR/S00_AXI` → `axi_smc_1`（SmartConnect）→ `mig_7series_0/S_AXI` → DDR3；
- MIG：`MT41J256M16-107`、32 位、4:1、800 MT/s、输入 200 MHz、1 GiB；
- `ui_clk` 200 MHz；`mem_reset_control` 用 `ui_clk_sync_rst`；
- `clk_wiz` 产生 100/200/125 MHz 与 AXI clock；
- 地址 `0x0–0x4000_0000` 映射到 MIG `memaddr`。

DADAO 侧：`m22-chipyard-002` 已把 Vast 的 PA RAM 改为 `ExtMem`/`MEM_AXI4`；本任务把它接到 MIG。

## 目标

1. **MIG 例化**：`fpga/genesys2` 增加 MIG 7-series IP（参数照参考：32 位、4:1、800 MT/s、200 MHz 输入、1 GiB）；`MEM_AXI4` 经 SmartConnect/异步桥接 `MIG/S_AXI`；地址 `0x0–0x4000_0000`。
2. **时钟/复位**：`clk_wiz`/MMCM 产生核时钟、`clock_200MHz`（MIG `sys_clk_i`）、`ui_clk`（200 MHz）；复位用 `ui_clk_sync_rst`；核时钟与 `ui_clk` 跨域。
3. **综合/实现**：50 MHz 端到端 rc=0；记录 LUT/FF/BRAM/DSP、WNS/TNS、DRC；bitstream。
4. **板上 DDR 自检**（`fire`，用户已授权无需在场）：MIG 校准完成、PA 读写 pattern 逐字节、越界 `[1 GiB, …)` 拒绝；随后用 `board_cfx_run.py` 做 cfx_pmem DMA 的板上验证（PA=DDR）。
5. **注入**：地址越界、校准未完成/时钟错误 ⇒ 可观测失败。

## 验收（逐条贴真实 rc/输出）

1. MIG 例化/综合 rc=0；bitstream 存在（大小/md5）；`report_drc` 0 critical/0 error；WNS/TNS/资源。
2. 板上：`PROGRAM OK`；MIG 校准 `init_calib_complete=1`；DDR pattern 读写 ≥1 KiB 逐字节；PA 低端、页表页、pmem DMA 目标各一段。
3. cfx_pmem DMA 板上验证：`board_cfx_run.py --case` 跑 pmem DMA，签名与仿真一致（PA=DDR）。
4. **可达 FAIL ≥2 路**：① 写 `[1 GiB, 1 GiB+4 KiB)` ⇒ 明确失败/拒绝；② MIG 校准超时判据改到不可达 ⇒ 流程红；均还原后绿。
5. 门控：`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；不改 spec/契约。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；MIG/Vivado 只在节点执行；载荷按 `Process-07 §5d`。
- 板级操作（烧录/复位/上下电）按用户授权可远程执行；自动重烧 ≤3 次。
- 不改核 RTL/地址图（由 `m22-chipyard-002` 定稿）；不改 cfx5/D-cache。
- MIG 参数只能来自参考或板卡手册，不凭记忆。
- 完成区不写具体运行期路径。

## 待裁定

- SmartConnect 是否保留（单 master 可省，但需时钟域/位宽转换；默认照参考保留）。
- `cfx_pmem` DMA 与核是否共用端口（默认共用 MIG 端口，经 MBUS/TLToAXI4）。
- MIG 资源/时序若 50 MHz 不收敛，是否降频或改布局策略。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
