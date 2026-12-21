# Gewu cfx 六列覆盖盘点

> **历史快照：初版基线 `ebee64362`（2026-12-09），已按当前树刷新至 `909348be24a3fb3cabfe5c3f12bc0a54bee7a416`（2026-12-17）；当前实现以 `tdd/data/cfx/cfx-register-matrix.tsv` / `contract-see §3` 为准。**
> 演变：`ebee64362` 初版盘点 → 路径迁移到 `tdd/arch/` 并按当时树重算行号 → 本次按当前树逐格复核状态/证据/备注/汇总。
> 基线：`909348be2`（2026-12-17 刷新）；只读盘点，不改 RTL/QEMU/gem5/规范/用例/契约。
> 机器可读副本：`tdd/arch/cfx-coverage.tsv`（12 个 cfx×平台 × 6 列 = 72 行，现场派生）。
> 复验：运行期证据目录内的 `run.sh` 全量校验每个「文件:行号」与矩阵行数。

## 口径

- **行**：Vast 10 个 cfx（0/2/3/4/5/15/32/61/62/63）+ Tiny 2 个 cfx（3/63），共 12 个「cfx×平台」。
- **列**：`spec` / `RTL` / `QEMU` / `gem5` / `tests-arch` / `board`，共 6 列。
- **状态**：只允许 `implemented` / `missing` / `n-a`。
- **证据**：`文件:行号:锚点`（该行必须含锚点）或 `absent:文件:锚点`（全文件 0 命中）；多引用用 `;` 分隔。
- **RTL** 列只判实现是否存在；**tests-arch** 列判是否有专属用例 id/载体（hmon 只作进入路径、smon 只作模式不算专属）。
- **Tiny 的 tests-arch 列**为 `n-a`：`tdd/arch` 固定只测 Vast；Tiny 载体在 `sim/tests/unit/gem5/tiny_hmon` 与 `tdd/unit/host`。

## 结论摘要

- 共 **72 格**：`implemented` **68** / `missing` **2** / `n-a` **2**（现场按 TSV 统计）。
- 2 个 missing：Vast `cfx61 uart` 的 `tests-arch`（无 `arch-uart-*` 用例/载体）与 `board`（无 `board_cfx_run.py` 注册项）。
- RTL/QEMU/gem5 三引擎对 12 个 cfx 均有实现（含 cfx61 uart、cfx62 time=62）；缺口集中在 `cfx61 uart` 的专属验证载体与板级注册。
- 已知漂移现场复核：`cfxha 34 vs 62` 只在文档/自检常量中，功能路径已是 62（**已由订正为 62 并加自检钉死**）；`cfx61 无 RTL 用例`成立（实现有、载体无）；`Vast 无 FPGA/板级`**已不成立**（`WumingVastFPGAConfig` 与 `board_cfx_run.py` 落地，9 个 Vast cfx 已有板级注册项）。

## 寄存器矩阵现场行数

| cfxha | cfx | 矩阵行数 | spec 节 |
| --- | --- | --- | --- |
| 0 | umon | 64 | DADAO-12 §4.1 |
| 2 | smon | 64 | DADAO-12 §4.3 |
| 3 | hmon | 64 | DADAO-12 §4.4 |
| 4 | ptw | 72 | DADAO-12 §4.5 |
| 5 | cache | 67 | DADAO-12 §4.6 |
| 15 | hart | 85 | DADAO-12 §4.7 |
| 32 | pmem | 77 | DADAO-12 §4.8 |
| 61 | uart | 71 | DADAO-12 §4.10 |
| 62 | time | 65 | DADAO-12 §4.9 |
| 63 | power | 63 | DADAO-12 §4.11 |
| 1 | jmon | 64 | 不在范围（Vast 不实现，用户 2026-11-29 裁定） |

行数由 `awk` 对 `tdd/data/cfx/cfx-register-matrix.tsv` 按 `cfxha` 现场统计；矩阵合计 756 数据行 + 3 行头/注释。

## 逐 cfx 明细

### Vast cfx0 umon

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:459:cfx_umon` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:22:umon` ; `sdd/contracts/contract-see.md:56:cfx0/2/3/63` ; `tdd/data/cfx/cfx-register-matrix.tsv:4:cfx_umon_` | matrix_rows=64 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:108:val umon` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:201:WumingCfxHa.umon` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` ; `tdd/arch/umon/check_umon_rtl.py:2:cfx0` | WumingCfxHa=0 |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.h.patch:143:DADAO_CFXHA_UMON` ; `sim/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tdd/tools/integ/cfx3/gen_probe.py:45:cfx_umon` ; `tdd/tools/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:286:monitorCfx` ; `tdd/tools/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tdd/arch.yaml:24:arch-umon-001` ; `tdd/arch/umon/rtl-coverage.yaml:1:cfx0` | arch-umon-001..013；umon/rtl-coverage.yaml 记 011–013 signature |
| `board` | implemented | `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:139:WumingVastFPGAConfig` ; `hdl/README.md:153:WumingVastFPGAConfig` ; `tdd/unit/host/board_common.py:95:vast` ; `tdd/unit/host/board_cfx_run.py:235:arch-umon-vast-001` | fpga=vast;runner=board_cfx_run;case=arch-umon-vast-001 |

### Vast cfx2 smon

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:500:cfx_smon` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:24:smon` ; `sdd/contracts/contract-see.md:56:cfx0/2/3/63` ; `tdd/data/cfx/cfx-register-matrix.tsv:124:cfx_smon_` | matrix_rows=64 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:109:val smon` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:212:WumingCfxHa.smon` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` ; `tdd/arch/umon/check_cfx02_regs.py:2:cfx2` | WumingCfxHa=2 |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.h.patch:144:DADAO_CFXHA_SMON` ; `sim/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tdd/tools/integ/cfx3/gen_probe.py:45:cfx_smon` ; `tdd/tools/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:286:monitorCfx` ; `tdd/tools/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tdd/arch.yaml:420:arch-smon-001` ; `tdd/arch.yaml:428:arch-smon-002` ; `tdd/arch/smon/rtl-coverage.yaml:1:cfx2` ; `tdd/arch/smon/check_smon_rtl.py:2:cfx_smon` | arch-smon-001/002；smon/rtl-coverage.yaml 无 gap |
| `board` | implemented | `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:139:WumingVastFPGAConfig` ; `hdl/README.md:153:WumingVastFPGAConfig` ; `tdd/unit/host/board_common.py:95:vast` ; `tdd/unit/host/board_cfx_run.py:222:arch-smon-001` ; `tdd/unit/host/board_cfx_run.py:223:arch-smon-002` | fpga=vast;runner=board_cfx_run;case=arch-smon-001/002 |

### Vast cfx3 hmon

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:513:cfx_hmon` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:25:hmon` ; `sdd/contracts/contract-see.md:56:cfx0/2/3/63` ; `tdd/data/cfx/cfx-register-matrix.tsv:184:cfx_hmon_` | matrix_rows=64 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:110:val hmon` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:171:WumingCfxHa.hmon` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` ; `hdl/tools/chipyard/excp/check_causeid.py:2:causeid` | WumingCfxHa=3 |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.h.patch:146:DADAO_CFXHA_HMON` ; `sim/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tdd/tools/integ/cfx3/gen_probe.py:45:cfx_hmon` ; `tdd/tools/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:286:monitorCfx` ; `tdd/tools/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tdd/arch.yaml:401:arch-hmon-001` ; `tdd/arch.yaml:409:arch-hmon-002` ; `tdd/arch/hmon/rtl-coverage.yaml:1:cfx3` ; `tdd/arch/hmon/check_hmon_rtl.py:2:cfx_hmon` | arch-hmon-001/002；hmon/rtl-coverage.yaml 无 gap |
| `board` | implemented | `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:139:WumingVastFPGAConfig` ; `hdl/README.md:153:WumingVastFPGAConfig` ; `tdd/unit/host/board_common.py:95:vast` ; `tdd/unit/host/board_cfx_run.py:139:arch-hmon-001` ; `tdd/unit/host/board_cfx_run.py:140:arch-hmon-002` | fpga=vast;runner=board_cfx_run;case=arch-hmon-001/002 |

### Vast cfx4 ptw

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:528:cfx_ptw` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:26:ptw` ; `sdd/contracts/contract-see.md:29:cfx_ptw` ; `tdd/data/cfx/cfx-register-matrix.tsv:244:cfx_ptw_` | matrix_rows=72 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:113:val ptw` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:223:WumingCfxHa.ptw` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` ; `tdd/arch/ptw/check_ptw_rtl.py:2:cfx4` | WumingCfxHa=4 |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.h.patch:453:DADAO_CFXHA_PTW` ; `sim/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tdd/tools/integ/cfx3/gen_probe.py:46:cfx_ptw` ; `tdd/tools/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/src/arch/dadao/node_cfx.hh.patch:47:CfxhaPtw` ; `tdd/tools/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tdd/arch.yaml:123:arch-ptw-001` ; `tdd/arch/ptw/rtl-coverage.yaml:1:cfx4` | arch-ptw-001..023；rtl-coverage.yaml 无 gap |
| `board` | implemented | `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:139:WumingVastFPGAConfig` ; `hdl/README.md:153:WumingVastFPGAConfig` ; `tdd/unit/host/board_common.py:95:vast` ; `tdd/unit/host/board_cfx_run.py:196:arch-ptw-vast-001` | fpga=vast;runner=board_cfx_run;case=arch-ptw-vast-001 |

### Vast cfx5 cache

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:604:cfx_cache` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:27:cache` ; `sdd/contracts/contract-see.md:56:cfx5` ; `tdd/data/cfx/cfx-register-matrix.tsv:304:cfx_cache_` | matrix_rows=67 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:115:val cache` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:233:WumingCfxHa.cache` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` ; `tdd/arch/cache/check_cache_rtl.py:2:cfx5` | WumingCfxHa=5 |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.h.patch:454:DADAO_CFXHA_CACHE` ; `sim/qemu/patches/target/dadao/cpu.c.patch:123:cache_cfx` ; `sim/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tdd/tools/integ/cfx3/gen_probe.py:46:cfx_cache` ; `tdd/tools/integ/cfx3/run_probe.py:10:qemu` | probe=three-way;mask=cfx5-by-cache_cfx |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/src/arch/dadao/node_cfx.hh.patch:52:CfxhaCache` ; `tdd/tools/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tdd/arch.yaml:471:arch-cache-001` ; `tdd/arch/cache/rtl-coverage.yaml:1:cfx5` | arch-cache-001..004；004 在 RTL 记 gap（cache-model=off） |
| `board` | implemented | `tdd/unit/host/board_cfx_run.py:246:cache` ; `tdd/unit/host/board_cfx_run.py:248:arch-cache-001` ; `tdd/unit/host/board_cfx_run.py:249:arch-cache-002` ; `tdd/unit/host/board_cfx_run.py:250:arch-cache-003` ; `tdd/arch/cache/cache_rtl.S:41:TBOARD` ; `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:139:WumingVastFPGAConfig` | fpga=vast;runner=board_cfx_run;case=arch-cache-001/002/003;004 无板级 cache-model=off 开关（rtl-coverage gap） |

### Vast cfx15 hart

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:650:cfx_hart` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:29:hart` ; `sdd/contracts/contract-see.md:60:cfx_hart` ; `tdd/data/cfx/cfx-register-matrix.tsv:364:cfx_hart_` | matrix_rows=85 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:117:val hart` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:244:WumingCfxHa.hart` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` ; `tdd/arch/hart/check_hart_rtl.py:2:cfx_hart` | WumingCfxHa=15 |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.h.patch:455:DADAO_CFXHA_HART` ; `sim/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tdd/tools/integ/cfx3/gen_probe.py:46:cfx_hart` ; `tdd/tools/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/src/arch/dadao/node_cfx.hh.patch:53:CfxhaHart` ; `tdd/tools/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tdd/arch.yaml:509:arch-hart-001` ; `tdd/arch/hart/check_hart_rtl.py:2:cfx_hart` | arch-hart-001..004；QEMU/gem5/RTL 三方 |
| `board` | implemented | `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:139:WumingVastFPGAConfig` ; `hdl/README.md:153:WumingVastFPGAConfig` ; `tdd/unit/host/board_common.py:95:vast` ; `tdd/unit/host/board_cfx_run.py:162:arch-hart-001` ; `tdd/unit/host/board_cfx_run.py:163:arch-hart-004` | fpga=vast;runner=board_cfx_run;case=arch-hart-001/004 |

### Vast cfx32 pmem

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:713:cfx_pmem` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:31:pmem` ; `sdd/contracts/contract-see.md:39:cfx_pmem` ; `tdd/data/cfx/cfx-register-matrix.tsv:424:cfx_pmem_` | matrix_rows=77 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:122:val pmem` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:254:WumingCfxHa.pmem` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` ; `tdd/arch/pmem/check_pmem_rtl.py:2:cfx32` | WumingCfxHa=32 |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.h.patch:456:DADAO_CFXHA_PMEM` ; `sim/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tdd/tools/integ/cfx3/gen_probe.py:46:cfx_pmem` ; `tdd/tools/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/src/arch/dadao/node_cfx.hh.patch:54:CfxhaPmem` ; `tdd/tools/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tdd/arch.yaml:574:arch-pmem-001` ; `tdd/arch/pmem/check_pmem_rtl.py:2:cfx32` | arch-pmem-001..003；板级 DDR 由 `arch-ddr-001` 覆盖 |
| `board` | implemented | `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:139:WumingVastFPGAConfig` ; `hdl/README.md:153:WumingVastFPGAConfig` ; `tdd/unit/host/board_common.py:95:vast` ; `tdd/unit/host/board_cfx_run.py:209:arch-pmem-vast-001` | fpga=vast;runner=board_cfx_run;case=arch-pmem-vast-001 |

### Vast cfx61 uart

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:823:cfx_uart` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:34:uart` ; `sdd/contracts/contract-see.md:62:UART` ; `tdd/data/cfx/cfx-register-matrix.tsv:484:cfx_uart_` | matrix_rows=71 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:124:val uart` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:276:WumingCfxHa.uart` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` | WumingCfxHa=61;carrier=none |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.h.patch:458:DADAO_CFXHA_UART` ; `sim/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tdd/tools/integ/cfx3/gen_probe.py:47:cfx_uart` ; `tdd/tools/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/src/arch/dadao/node_cfx.hh.patch:61:CfxhaUart` ; `tdd/tools/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | missing | `absent:tdd/arch.yaml:arch-uart` ; `tdd/arch/README.md:7:uart` | 无 arch-uart id、无 tdd/arch/uart 目录；仅三方矩阵探针覆盖 |
| `board` | missing | `absent:tdd/unit/host/board_cfx_run.py:cfx_uart` ; `absent:tdd/unit/host/board_cfx_run.py:arch-uart` ; `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:139:WumingVastFPGAConfig` | fpga=vast;runner 无 uart 注册项；无板上载体 |

### Vast cfx62 time

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:801:cfx_time` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:35:time` ; `sdd/contracts/contract-see.md:59:cfx_time` ; `tdd/data/cfx/cfx-register-matrix.tsv:544:cfx_time_` | matrix_rows=65 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:120:val time` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:266:WumingCfxHa.time` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` ; `tdd/arch/time/check_time_rtl.py:2:cfx_time` | WumingCfxHa=62 |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.h.patch:459:DADAO_CFXHA_TIME` ; `sim/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tdd/tools/integ/cfx3/gen_probe.py:47:cfx_time` ; `tdd/tools/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/src/arch/dadao/node_cfx.hh.patch:62:CfxhaTime` ; `tdd/tools/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tdd/arch.yaml:444:arch-time-001` ; `tdd/arch/time/check_time_rtl.py:2:cfx_time` | arch-time-001/002；编号 34→62 已订正（自检钉 62） |
| `board` | implemented | `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:139:WumingVastFPGAConfig` ; `hdl/README.md:153:WumingVastFPGAConfig` ; `tdd/unit/host/board_common.py:95:vast` ; `tdd/unit/host/board_cfx_run.py:149:arch-time-001` ; `tdd/unit/host/board_cfx_run.py:150:arch-time-002` | fpga=vast;runner=board_cfx_run;case=arch-time-001/002 |

### Vast cfx63 power

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:852:cfx_power` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:36:power` ; `sdd/contracts/contract-see.md:56:cfx_power` ; `tdd/data/cfx/cfx-register-matrix.tsv:604:cfx_power_` | matrix_rows=63 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:111:val power` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:183:WumingCfxHa.power` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` ; `tdd/arch/power/check_power_rtl.py:2:cfx_power` | WumingCfxHa=63 |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.h.patch:145:DADAO_CFXHA_POWER` ; `sim/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tdd/tools/integ/cfx3/gen_probe.py:47:cfx_power` ; `tdd/tools/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/src/arch/dadao/node_cfx.hh.patch:63:CfxhaPower` ; `tdd/tools/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tdd/arch.yaml:378:arch-power-001` ; `tdd/arch/power/check_power_rtl.py:2:cfx_power` | arch-power-001/002；power_ctrl 的 Tiny 保留面由 Tiny 载体覆盖 |
| `board` | implemented | `hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch:139:WumingVastFPGAConfig` ; `hdl/README.md:153:WumingVastFPGAConfig` ; `tdd/unit/host/board_common.py:95:vast` ; `tdd/unit/host/board_cfx_run.py:128:arch-power-001` ; `tdd/unit/host/board_cfx_run.py:129:arch-power-002` ; `tdd/unit/host/board_cfx_run.py:130:poweroff` | fpga=vast;runner=board_cfx_run;case=arch-power-001/002+halt |

### Tiny cfx3 hmon

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:513:cfx_hmon` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:25:hmon` ; `sdd/contracts/contract-see.md:56:cfx0/2/3/63` ; `tdd/data/cfx/cfx-register-matrix.tsv:184:cfx_hmon_` | matrix_rows=64 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:171:WumingCfxHa.hmon` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:183:WumingCfxHa.power` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:196:if (p.useVM) Seq` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` | Tiny=commonRows hmon/power |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.c.patch:64:DADAO_CFX_IMPL_TINY` ; `sim/qemu/patches/target/dadao/cpu.c.patch:151:DADAO_CFX_IMPL_TINY` ; `tdd/tools/integ/cfx3/gen_probe.py:45:cfx_hmon` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/configs/dadao/fs.py.patch:177:--profile` ; `sim/tests/unit/gem5/check_tiny_hmon.py:2:check_tiny_hmon` | probe=unit-gem5-hmon |
| `tests-arch` | n-a | `tdd/arch.yaml:6:vast` ; `tdd/arch/README.md:6:0/2/3/4/5/15/32/62/63` | tdd/arch=仅 Vast；Tiny 载体在 sim/tests/unit/gem5/tiny_hmon + tdd/unit/host |
| `board` | implemented | `hdl/README.md:21:WumingTinyFPGAConfig` ; `tdd/unit/host/board_inst_run.py:2:Genesys2` ; `firmware/tiny/cfx_hmon_tiny.S:1:cfx_hmon_tiny.S` ; `tdd/unit/host/check_board_rearm.py:4:BootROM` | runner=Tiny;cfx3=进入路径 |

### Tiny cfx63 power

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:852:cfx_power` ; `sdd/spec/DADAO-12-SEE-主管系统运行环境.md:36:power` ; `sdd/contracts/contract-see.md:56:cfx_power` ; `tdd/data/cfx/cfx-register-matrix.tsv:604:cfx_power_` | matrix_rows=63 |
| `rtl` | implemented | `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:171:WumingCfxHa.hmon` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:183:WumingCfxHa.power` ; `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:196:if (p.useVM) Seq` ; `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1381:readOk` | Tiny=commonRows hmon/power |
| `qemu` | implemented | `sim/qemu/patches/target/dadao/cpu.c.patch:64:DADAO_CFX_IMPL_TINY` ; `sim/qemu/patches/target/dadao/cpu.c.patch:151:DADAO_CFX_IMPL_TINY` ; `tdd/tools/integ/cfx3/gen_probe.py:47:cfx_power` | probe=three-way |
| `gem5` | implemented | `sim/gem5/patches/src/arch/dadao/node_cfx.cc.patch:58:kCfxhaMap` ; `sim/gem5/patches/configs/dadao/fs.py.patch:177:--profile` ; `sim/tests/unit/gem5/check_tiny_hmon.py:2:check_tiny_hmon` | probe=unit-gem5-hmon |
| `tests-arch` | n-a | `tdd/arch.yaml:6:vast` ; `tdd/arch/README.md:6:0/2/3/4/5/15/32/62/63` | tdd/arch=仅 Vast；Tiny 载体在 sim/tests/unit/gem5/tiny_hmon + tdd/unit/host |
| `board` | implemented | `hdl/README.md:21:WumingTinyFPGAConfig` ; `tdd/unit/host/board_app_run.py:2:Genesys2` ; `firmware/tiny/cfx_power_tiny.S:1:cfx_power_tiny.S` ; `tdd/unit/host/check_tiny_power_handshake.py:2:power` | runner=Tiny;cfx63=启动握手 |

## 已知漂移现场复核

### 1. `tdd/arch/time` 的 cfxha 34 vs spec 62（已订正）

- **结论：文档/自检常量漂移，功能路径已是 62。**
- 功能路径：`tdd/arch/run_arch.py:47` 的 `DIR_CFX` 把 `time` 映射为 **62**；`tdd/arch/time/time_oracle.py:77` 从 spec cfxha 表现场解析（得 62）；载体的 `cfx_time` 是汇编别名，`sdd/data/cfx-aliases.txt:21` = 62。
- 漂移面（已订正）：`tdd/arch/time/`、`tdd/arch/{README,PLAN}.md`、`run_arch.py`、`modes.yaml`、`common/platform.py`、`expected-divergences.yaml`、`tdd/arch.yaml` 的文档/注释统一为 62；`time_oracle.facts` 加「spec §1 cfxha == `contract-cfx-aliases` 行」交叉校验，两个自检显式钉 `cfxha=62`；合成 trace 改用 `ha=62`（旧实现用 34 且 `cfx_hart rc=2`，自检本身是红的）。

### 2. `cfx61 uart` 无 RTL 用例

- **结论：成立。** RTL 实现存在（`WumingParams.scala.patch:160` `val uart: Int = 61`、`:372` `id = WumingCfxHa.uart`），但 `tdd/arch` 无 `uart/` 目录、无 `check_*uart*`、`tdd/arch.yaml` 无 `arch-uart-*`（`grep -c` = 0）。
- QEMU/gem5/RTL 只在三方矩阵探针（`tdd/tools/integ/cfx3/gen_probe.py:47`）覆盖 cfx61 的寄存器面，未进 `tdd/arch` 的逐槽判据；板级 `board_cfx_run.py` 无 uart 注册项。
- 建议归属：**阶段 1**（建 `arch-uart-*` 专属用例，覆盖 cg8/cg16/cg32/cg33 + 异步源）+ **阶段 2**（RTL 承载 `check_uart_rtl.py`）+ 板级注册。

### 3. Vast FPGA 配置与板级 runner（已落地）

- **结论：旧快照「无 FPGA 配置/无板级 runner」已不成立。** `WumingVastFPGAConfig` 在 `WumingConfigs.scala.patch:139`（由 `DadaoConfigs.scala.patch` 拆出），`hdl/README.md:153` 记录 Vast 板级构建；`board_common.py:95` 支持 `profile=vast`；`board_cfx_run.py` 的 `REGISTRY` 注册 9 个 cfx（power/hmon/time/hart/cache/ddr/ptw/pmem/smon/umon，其中 ddr 非 cfx）。
- 仍缺：仅 `cfx61 uart` 无 `board_cfx_run.py` 注册项（`cfx_uart` 0 命中）；对应 `board=missing`。`cfx5 cache` 已注册 `arch-cache-001/002/003`（`arch-cache-004` 无 `cache-model=off` 的板级开关，不纳入）。

## 其他现场发现

- **QEMU 的 `cfx_impl_mask` 不含 cfx5**（`cpu.c.patch:60` 只列 0/2/3/4/15/32/61/62/63），但 cfx5 由 `cache_cfx` 单独放行（`:123` + `helper.c.patch:2103`）。这是**有意设计**（cfx5 有独立寄存器面），不是缺口；但它意味着用 `cfx_impl_mask` 泛判 cfx5 会得到“未实现”，后续任务不要据此把 cfx5 判成缺失。
- `tdd/arch` 现有专属 `arch-smon-001/002` 与 `arch-hmon-001/002`（各自寄存器/异常面）；cfx2 另有未登记 `check_cfx02_regs.py`，cfx61 uart 仍无专属用例。
- `tdd/arch` 的 RTL 承载注册集是 cfx3/4/5/15/32/62/63（`run_arch.py:382-387`）；cfx0 的 umon RTL 探针（`check_umon_rtl.py` / `check_mode_env_rtl.py` / `check_fence_rtl.py`）按需直跑，未接入 `run_arch` chipyard 后端；cfx61 uart 无载体。
- Tiny 的 tests-arch 为 `n-a` 是设计使然：Tiny cfx3 在 `tdd/unit.yaml:1360`（`unit-gem5-hmon-001`）与 `tdd/unit/host` 覆盖，cfx63 在 `tdd/unit/host/check_tiny_power_handshake.py` 与板级 BootROM 覆盖。

## 缺口清单与建议归属

| # | 缺口 | 影响 cfx | 建议归属 |
| --- | --- | --- | --- |
| G1 | Vast 板级：9 个 cfx 已有 `board_cfx_run.py` 注册项；仅 cfx61 uart 无注册项 | Vast 61 | **已大部分修**：cfx5 cache 已补，余 uart 注册项 |
| G2 | `arch-uart-*` 专属用例缺失（tests-arch=missing，且无 RTL/板级载体） | Vast 61 | 阶段 1 + 阶段 2 + 板级 |
| G3 | `arch-smon-*` 专属用例缺失（仅模式/未登记 RTL 探针） | Vast 2 | **已修**：`arch-smon-001/002` |
| G4 | `arch-hmon-*` 专属用例缺失（仅进入路径间接覆盖） | Vast 3 | **已修**：`arch-hmon-001/002` |
| G5 | `arch-umon-011` 的 S/U RTL 腿记 gap | Vast 0 | **已修**：`umon/rtl-coverage.yaml` 记 signature |
| G6 | `arch-cache-004` 的 `cache-model=off` RTL 腿记 gap（RTL 无开关） | Vast 5 | 阶段 2 |
| G7 | cfx_time 文档/自检仍写 cfxha 34（功能路径 62） | Vast 62 | **已修**：（编号订正 + 自检钉 62） |
| G8 | `check_cfx02_regs.py` / `check_cfx5_*.py` / `pmem.S` 等 RTL 探针未登记进 `tdd/arch.yaml` | Vast 2/5/32 | 阶段 2（随 cfx 用例补齐登记） |
| G9 | `cfx_pmem` DMA 的 DDR 后端未接（当前 SRAM/PA 模型） | Vast 32 | **已修**：DDR3/MIG 与 `arch-ddr-001` 板级覆盖 |

## 复验

- 运行期证据目录内的 `run.sh`：全量校验 72 行的证据锚点/absent 0 命中、md↔tsv 逐行一致与汇总现场重算；并内置「注入坏行号/锚点→红、注入失效 absent→红、`cp`+md5 还原→绿」。
- 只读门控：`make check` / `check-comment-refs` / `check-knowledge-refs` / `check-task-number-refs`。

## 不适用范围

- 本盘点不改任何实现、测试用例、契约或 `cfx-register-matrix.tsv` 的生成脚本；发现的问题只登记，不在本任务修。
- `qemu_user` / linux-user 不在六列范围（无 cfx 寄存器面）。
- 旧快照 `tdd/arch/vast-arch-inventory.md` 保留不动；本文件按任务书「新建、旧文件保留为历史快照」处理。
