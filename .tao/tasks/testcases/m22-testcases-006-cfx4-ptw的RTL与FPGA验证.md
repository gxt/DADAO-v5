# m22-testcases-006: cfx4 ptw 的 RTL/FPGA 验证（DDR 之后的第一个 cfx）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-fpga-002`（Vast PA/DDR + pmem DMA 已验证）、`m22-testcases-003`（`board_cfx_run.py` 注册表）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（板上页表/PTW + 注册表，复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景

按 M22「逐个 cfx、每个在 FPGA 上验证后再下一个」，DDR/PA 已通（`m22-fpga-002`），下一个是 **cfx4 ptw**。它是第一个真正依赖 PA/DDR 的 cfx：

- `cfx_ptw`（cfxha 4）：PTBR、`ptw_enable`、TLB 命中/填充/失效、页表步进、A/D 回写、`PTWFAULT`；
- M22 已知坑（`m22-fpga-002`）：`cfx_ptw_ptbr` 存**字节地址**（低 16 位强制 0）；页表放 PA 0 会被 pattern 覆盖（PTBR 64 KiB 对齐 ⇒ 放 PA `0x1_0000`）；板上无 `+loadmem`，PA 只能「DMA 播种页表 → PTBR → `ptw_enable`」自举；`ptw_enable=0` 时内存窗口按 spec 恒 `CFXMEM`。
- `tests/arch/ptw/` 已有 `arch-ptw-*` 用例与 RTL driver；板级未验证。

## 目标

1. **cfx4 对账**：按 `DADAO-12 §4.5` 与 `Kaiwu §1.1`（Vast ptw 8 KiB SRAM）核对 RTL 寄存器面/PTBR/`ptw_enable`/TLB/步进/A-D/`PTWFAULT`；缺口按 spec 修（不扩大语义）。
2. **RTL 验证**：`run_arch --cfx 4 --platforms qemu,chipyard` 逐槽一致（含 ptw 现有用例）；页表在 PA（仿真 TLRAM/SimDRAM）。
3. **板级**：`board_cfx_run.py` 注册表加 ptw case；板上用 `cfx_pmem` DMA 把页表播到 PA `0x1_0000` → 写 PTBR（字节地址）→ `ptw_enable=1` → 访问 VA 窗口，验证：
   - TLB 缺失→填充→命中；VA→PA 转换正确；
   - A/D 回写；`PTWFAULT`（缺失页/权限）；
   - `ptw_enable=0` ⇒ `CFXMEM`；
   - 越界/非法 PTBR 拒绝；
   签名与仿真逐字节（或关系判据）。
4. **可达 FAIL ≥2 路**：① PTBR 写成 PPN（左移）⇒ 转换错/红；② 页表项权限改错 ⇒ `PTWFAULT` 不触发；`cp`+md5 还原后绿。
5. **注册表回归**：power/hmon/time/hart/ddr 回归 PASS；`--list`/`--selftest` 覆盖。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 4 --platforms qemu,chipyard` rc=0；两平台签名逐字节；关键槽（PTBR/`ptw_enable`/TLB/PTWFAULT）贴值。
2. 板上：`board_cfx_run.py --case arch-ptw-*`（新 attempt）rc=0；贴 `PROGRAM OK`、`EXITBLOCK`、签名/关系判据；页表播种与 DMA 路径。
3. 注册表回归与 `--list`/`--selftest`。
4. 可达 FAIL ≥2 路（见目标 4）；注入/还原 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后/基线红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-006`；补丁只 `make_patch`。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-006-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；用户已授权无需在场。
- 不改 spec/ADR、不改 cfx5/D-cache；不依赖 `+loadmem`（板上用 DMA 播种）。
- 完成区不写具体运行期路径。

## 待裁定

- 板级 ptw 签名用「固定签名」还是「关系判据」（VA→PA 关系 + TLB 命中计数）；默认按现有 `check_ptw_rtl.py` 的槽定义。
- 页表播种用 `cfx_pmem` DMA 还是核 store；默认 DMA（`m22-fpga-002` 已验证）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
