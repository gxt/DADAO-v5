# m22-testcases-007: cfx32 pmem 的 RTL/FPGA 验证

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-fpga-002`（已验证：Vast PA/DDR + pmem DMA 基本路径）、`m22-testcases-006`（已验证：board_cfx_run 注册表/ptw）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（寄存器/SRAM/DMA/中断面 + 板上，复核 ≤60 min）
**状态**：待开始
**派发条件**：无（与 cfx0/2 的 U/S 链无关）

## 背景

- **板上频率（用户 2026-12-14）**：本轮三个 cfx testcases 统一用 **50 MHz**（012 实测 WNS +1.515、Fmax 54.1）；若出现时延/时序导致的失败，再商讨 40/20 MHz。

按 M22「逐个 cfx、每个在 FPGA 上验证」，cfx4 已闭环；`m22-fpga-002` 的 `arch-ddr-001` 只覆盖了 pmem DMA 双向 + 越界，**不是完整的 cfx32 验证**。

现状：
- `cfx_pmem`（cfxha 32）：8 KiB SRAM、`cg8 rc0 pmem_exist`、`cg12/13/14` start/size/attr、`cg15 rc0–4` DMA 控制/状态、`cg16` 中断面（源 bit0）、`PA_FAULT`/`ERR_CODE`。
- `tdd/arch/pmem/` 已有 `arch-pmem-*` 与 RTL driver；板级 `board_cfx_run` 已支持 pmem DMA（`m22-fpga-002` 的 ddr case 借用了部分）。
- 已知坑：pmem SRAM 仅 8 KiB（偏移 `0x2000` 即 `CFXMEM`）；DMA 完成只能等 `DONE/ERROR`（粘滞）；DMA 与 D-cache 不保证一致（软件 `clean/invalidate`）。

## 目标

1. **cfx32 对账**：按 `DADAO-12 §4.8` 与 `Kaiwu §1.1` 核对寄存器面、8 KiB SRAM、DMA 控制/状态、`PA_FAULT`/`ERR_CODE`、`cg16` 中断面（mask/pending/ack）。
2. **RTL 验证**：`run_arch --cfx 32 --platforms qemu,chipyard` 逐槽一致（现有 `arch-pmem-*`）；补齐缺失槽（若发现缺口，按 spec 修）。
3. **板级**：`board_cfx_run.py` 注册表加 pmem case（独立于 ddr case）；板上验证：
   - SRAM 读写、越界 `CFXMEM`；
   - CFX→PA / PA→CFX DMA 双向逐字节；
   - `DONE`/`ERROR`、`PA_FAULT`/`ERR_CODE`；
   - `cg16` mask/pending/ack（至少 pending 置位/ack 清除的寄存器行为；不要求板上中断进入，若可做则加）；
   - 8 KiB 边界。
4. **可达 FAIL ≥2 路**：① DMA size 越界/SRAM 越界 ⇒ 红；② `cg16` pending/ack 语义改错 ⇒ 红；`cp`+md5 还原后绿。
5. **注册表回归**：power/hmon/time/hart/ddr/ptw 回归 PASS；`--list`/`--selftest` 覆盖。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 32 --platforms qemu,chipyard` rc=0；两平台签名逐字节；关键槽（exist/start/size/attr/DMA status/中断面）贴值。
2. 板上：`board_cfx_run.py --case arch-pmem-*`（新 attempt）rc=0；贴 `PROGRAM OK`、`EXITBLOCK`、签名/关系判据、DMA 逐字节。
3. 注册表回归与 `--list`/`--selftest`。
4. 可达 FAIL ≥2 路（见目标 4）；注入/还原 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后/基线红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-007`；补丁只 `make_patch`。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-007-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认。
- 不改 `sdd/spec`/ADR；不依赖 `+loadmem`（板上 DMA/核 store 播种）。
- 完成区不写具体运行期路径。

## 待裁定

- `cg16` 中断：板上是否做「异步进入 cfx_hart」还是只验寄存器 pending/ack；默认只验寄存器，若时间允许加中断。
- DMA 与 D-cache 一致性：若 cfx5 已启用 D-cache，DMA 前后是否强制 `clean/invalidate`（默认按 spec 软件负责）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
