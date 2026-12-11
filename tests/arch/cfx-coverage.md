# Gewu cfx 六列覆盖盘点（m22-integ-001）

> **历史快照，基线 `ebee64362`；不代表当前状态；当前以 `tests/data/cfx/cfx-register-matrix.tsv` / `contract-see §3` 为准。**
> 基线：`master` `ebee64362`（2026-12-09）；只读盘点，不改 RTL/QEMU/gem5/spec/用例/契约。
> 机器可读副本：`tests/arch/cfx-coverage.tsv`（12 个 cfx×平台 × 6 列 = 72 行，现场派生）。
> 复验：运行期证据目录内的 `run.sh` 全量校验每个「文件:行号」与矩阵行数。

## 口径

- **行**：Vast 10 个 cfx（0/2/3/4/5/15/32/61/62/63）+ Tiny 2 个 cfx（3/63），共 12 个「cfx×平台」。
- **列**：`spec` / `RTL` / `QEMU` / `gem5` / `tests-arch` / `board`，共 6 列。
- **状态**：只允许 `implemented` / `missing` / `n-a`。
- **证据**：`文件:行号:锚点`（该行必须含锚点）或 `absent:文件:锚点`（全文件 0 命中）；多引用用 `;` 分隔。
- **RTL** 列只判实现是否存在；**tests-arch** 列判是否有专属用例 id/载体（hmon 只作进入路径、smon 只作模式不算专属）。
- **Tiny 的 tests-arch 列**为 `n-a`：`tests/arch` 固定只测 Vast；Tiny 载体在 `tests/unit/gem5/tiny_hmon` 与 `tests/unit/host`。

## 结论摘要

- 共 **72 格**：`implemented` **57** / `missing` **13** / `n-a` **2**（现场按 TSV 统计）。
- 13 个 missing：Vast 板级 10（无 Vast FPGA 配置与 cfx 板级 runner）+ `tests/arch` 专属载体 3（cfx2 / cfx3 / cfx61）。
- RTL/QEMU/gem5 三引擎对 12 个 cfx 均有实现（含 cfx61 uart、cfx62 time=62）；缺口集中在**专属验证载体**与**板级**。
- 已知漂移现场复核：`cfxha 34 vs 62` 只在文档/自检常量中，功能路径已是 62（**已由 `m22-testcases-004` 订正为 62 并加自检钉死**）；`cfx61 无 RTL 用例`成立（实现有、载体无）；`Vast 无 FPGA/板级`成立。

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
| 1 | jmon | 64 | 不在 M22 范围（Vast 不实现，用户 2026-11-29 裁定） |

行数由 `awk` 对 `tests/data/cfx/cfx-register-matrix.tsv` 按 `cfxha` 现场统计；矩阵合计 756 数据行 + 3 行头/注释。

## 逐 cfx 明细

### Vast cfx0 umon

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:457:cfx_umon` ; `spec/DADAO-12-SEE-主管系统运行环境.md:22:umon` ; `.tao/contracts/contract-see.md:56:cfx0/1/2/3/63` ; `tests/data/cfx/cfx-register-matrix.tsv:4:cfx_umon_` | matrix_rows=64 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:140:val umon` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:270:WumingCfxHa.umon` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` ; `tests/arch/umon/check_umon_rtl.py:2:cfx0` | WumingCfxHa=0 |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.h.patch:143:DADAO_CFXHA_UMON` ; `components/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tools/testcases/integ/cfx3/gen_probe.py:45:cfx_umon` ; `tools/testcases/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:225:monitorCfx` ; `tools/testcases/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tests/arch.yaml:24:arch-umon-001` ; `tests/arch/umon/rtl-coverage.yaml:1:cfx0` | arch-umon-001..013；arch-umon-011 在 RTL 记 gap（rtl-coverage.yaml） |
| `board` | missing | `absent:components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:WumingVastFPGAConfig` ; `fpga/README.md:3:WumingTinyFPGAConfig` ; `absent:tests/unit/host/board_common.py:vast` | fpga=none |

### Vast cfx2 smon

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:498:cfx_smon` ; `spec/DADAO-12-SEE-主管系统运行环境.md:24:smon` ; `.tao/contracts/contract-see.md:56:cfx0/1/2/3/63` ; `tests/data/cfx/cfx-register-matrix.tsv:124:cfx_smon_` | matrix_rows=64 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:141:val smon` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:282:WumingCfxHa.smon` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` ; `tests/arch/umon/check_cfx02_regs.py:2:cfx2` | WumingCfxHa=2 |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.h.patch:144:DADAO_CFXHA_SMON` ; `components/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tools/testcases/integ/cfx3/gen_probe.py:45:cfx_smon` ; `tools/testcases/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:225:monitorCfx` ; `tools/testcases/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | missing | `absent:tests/arch.yaml:arch-smon` ; `tests/arch/umon/check_cfx02_regs.py:2:cfx2` | 无 arch-smon 专属 id；仅 arch-umon-011（smon 模式）与未登记 cfx02 RTL 探针 |
| `board` | missing | `absent:components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:WumingVastFPGAConfig` ; `fpga/README.md:3:WumingTinyFPGAConfig` ; `absent:tests/unit/host/board_common.py:vast` | fpga=none |

### Vast cfx3 hmon

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:511:cfx_hmon` ; `spec/DADAO-12-SEE-主管系统运行环境.md:25:hmon` ; `.tao/contracts/contract-see.md:56:cfx0/1/2/3/63` ; `tests/data/cfx/cfx-register-matrix.tsv:184:cfx_hmon_` | matrix_rows=64 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:142:val hmon` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:229:WumingCfxHa.hmon` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` ; `tools/chipyard/excp/check_causeid.py:2:causeid` | WumingCfxHa=3 |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.h.patch:146:DADAO_CFXHA_HMON` ; `components/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tools/testcases/integ/cfx3/gen_probe.py:45:cfx_hmon` ; `tools/testcases/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:225:monitorCfx` ; `tools/testcases/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | missing | `absent:tests/arch.yaml:arch-hmon` ; `tools/chipyard/excp/check_causeid.py:2:causeid` | 无 arch-hmon 专属 id；hmon 只作进入路径被间接覆盖（Tiny hmon 已迁 tests/unit/gem5） |
| `board` | missing | `absent:components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:WumingVastFPGAConfig` ; `fpga/README.md:3:WumingTinyFPGAConfig` ; `absent:tests/unit/host/board_common.py:vast` | fpga=none |

### Vast cfx4 ptw

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:526:cfx_ptw` ; `spec/DADAO-12-SEE-主管系统运行环境.md:26:ptw` ; `.tao/contracts/contract-see.md:29:cfx_ptw` ; `tests/data/cfx/cfx-register-matrix.tsv:244:cfx_ptw_` | matrix_rows=72 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:145:val ptw` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:298:WumingCfxHa.ptw` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` ; `tests/arch/ptw/check_ptw_rtl.py:2:cfx4` | WumingCfxHa=4 |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.h.patch:455:DADAO_CFXHA_PTW` ; `components/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tools/testcases/integ/cfx3/gen_probe.py:46:cfx_ptw` ; `tools/testcases/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:46:CfxhaPtw` ; `tools/testcases/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tests/arch.yaml:123:arch-ptw-001` ; `tests/arch/ptw/rtl-coverage.yaml:1:cfx4` | arch-ptw-001..023；rtl-coverage.yaml 无 gap |
| `board` | missing | `absent:components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:WumingVastFPGAConfig` ; `fpga/README.md:3:WumingTinyFPGAConfig` ; `absent:tests/unit/host/board_common.py:vast` | fpga=none |

### Vast cfx5 cache

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:602:cfx_cache` ; `spec/DADAO-12-SEE-主管系统运行环境.md:27:cache` ; `.tao/contracts/contract-see.md:56:cfx5` ; `tests/data/cfx/cfx-register-matrix.tsv:304:cfx_cache_` | matrix_rows=67 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:147:val cache` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:311:WumingCfxHa.cache` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` ; `tests/arch/cache/check_cache_rtl.py:2:cfx5` | WumingCfxHa=5 |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.h.patch:456:DADAO_CFXHA_CACHE` ; `components/qemu/patches/target/dadao/cpu.c.patch:123:cache_cfx` ; `components/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tools/testcases/integ/cfx3/gen_probe.py:46:cfx_cache` ; `tools/testcases/integ/cfx3/run_probe.py:10:qemu` | probe=three-way;mask=cfx5-by-cache_cfx |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:51:CfxhaCache` ; `tools/testcases/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tests/arch.yaml:411:arch-cache-001` ; `tests/arch/cache/rtl-coverage.yaml:1:cfx5` | arch-cache-001..004；004 在 RTL 记 gap（cache-model=off） |
| `board` | missing | `absent:components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:WumingVastFPGAConfig` ; `fpga/README.md:3:WumingTinyFPGAConfig` ; `absent:tests/unit/host/board_common.py:vast` | fpga=none |

### Vast cfx15 hart

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:648:cfx_hart` ; `spec/DADAO-12-SEE-主管系统运行环境.md:29:hart` ; `.tao/contracts/contract-see.md:59:cfx_hart` ; `tests/data/cfx/cfx-register-matrix.tsv:364:cfx_hart_` | matrix_rows=85 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:149:val hart` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:326:WumingCfxHa.hart` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` ; `tests/arch/hart/check_hart_rtl.py:2:cfx_hart` | WumingCfxHa=15 |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.h.patch:457:DADAO_CFXHA_HART` ; `components/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tools/testcases/integ/cfx3/gen_probe.py:46:cfx_hart` ; `tools/testcases/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:52:CfxhaHart` ; `tools/testcases/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tests/arch.yaml:449:arch-hart-001` ; `tests/arch/hart/check_hart_rtl.py:2:cfx_hart` | arch-hart-001..004；QEMU/gem5/RTL 三方 |
| `board` | missing | `absent:components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:WumingVastFPGAConfig` ; `fpga/README.md:3:WumingTinyFPGAConfig` ; `absent:tests/unit/host/board_common.py:vast` | fpga=none |

### Vast cfx32 pmem

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:711:cfx_pmem` ; `spec/DADAO-12-SEE-主管系统运行环境.md:31:pmem` ; `.tao/contracts/contract-see.md:39:cfx_pmem` ; `tests/data/cfx/cfx-register-matrix.tsv:424:cfx_pmem_` | matrix_rows=77 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:157:val pmem` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:338:WumingCfxHa.pmem` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` ; `tests/arch/pmem/check_pmem_rtl.py:2:cfx32` | WumingCfxHa=32 |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.h.patch:458:DADAO_CFXHA_PMEM` ; `components/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tools/testcases/integ/cfx3/gen_probe.py:46:cfx_pmem` ; `tools/testcases/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:53:CfxhaPmem` ; `tools/testcases/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tests/arch.yaml:514:arch-pmem-001` ; `tests/arch/pmem/check_pmem_rtl.py:2:cfx32` | arch-pmem-001..003；DMA 后端属阶段 4（DDR）验收 |
| `board` | missing | `absent:components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:WumingVastFPGAConfig` ; `fpga/README.md:3:WumingTinyFPGAConfig` ; `absent:tests/unit/host/board_common.py:vast` | fpga=none |

### Vast cfx61 uart

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:810:cfx_uart` ; `spec/DADAO-12-SEE-主管系统运行环境.md:33:uart` ; `.tao/contracts/contract-see.md:61:UART` ; `tests/data/cfx/cfx-register-matrix.tsv:484:cfx_uart_` | matrix_rows=71 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:159:val uart` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:371:WumingCfxHa.uart` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` | WumingCfxHa=61;carrier=none |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.h.patch:459:DADAO_CFXHA_UART` ; `components/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tools/testcases/integ/cfx3/gen_probe.py:47:cfx_uart` ; `tools/testcases/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:54:CfxhaUart` ; `tools/testcases/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | missing | `absent:tests/arch.yaml:arch-uart` ; `tests/arch/README.md:7:uart` | 无 arch-uart id、无 tests/arch/uart 目录；仅三方矩阵探针覆盖 |
| `board` | missing | `absent:components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:WumingVastFPGAConfig` ; `fpga/README.md:3:WumingTinyFPGAConfig` ; `absent:tests/unit/host/board_common.py:vast` | fpga=none |

### Vast cfx62 time

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:788:cfx_time` ; `spec/DADAO-12-SEE-主管系统运行环境.md:34:time` ; `.tao/contracts/contract-see.md:58:cfx_time` ; `tests/data/cfx/cfx-register-matrix.tsv:544:cfx_time_` | matrix_rows=65 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:155:val time` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:358:WumingCfxHa.time` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` ; `tests/arch/time/check_time_rtl.py:2:cfx_time` | WumingCfxHa=62 |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.h.patch:460:DADAO_CFXHA_TIME` ; `components/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tools/testcases/integ/cfx3/gen_probe.py:47:cfx_time` ; `tools/testcases/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:55:CfxhaTime` ; `tools/testcases/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tests/arch.yaml:384:arch-time-001` ; `tests/arch/time/check_time_rtl.py:2:cfx_time` | arch-time-001/002；编号 34→62 已订正（`m22-testcases-004`，自检钉 62） |
| `board` | missing | `absent:components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:WumingVastFPGAConfig` ; `fpga/README.md:3:WumingTinyFPGAConfig` ; `absent:tests/unit/host/board_common.py:vast` | fpga=none |

### Vast cfx63 power

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:839:cfx_power` ; `spec/DADAO-12-SEE-主管系统运行环境.md:35:power` ; `.tao/contracts/contract-see.md:56:cfx_power` ; `tests/data/cfx/cfx-register-matrix.tsv:604:cfx_power_` | matrix_rows=63 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:143:val power` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:247:WumingCfxHa.power` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` ; `tests/arch/power/check_power_rtl.py:2:cfx_power` | WumingCfxHa=63 |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.h.patch:145:DADAO_CFXHA_POWER` ; `components/qemu/patches/target/dadao/cpu.c.patch:60:DADAO_CFX_IMPL_VAST` ; `tools/testcases/integ/cfx3/gen_probe.py:47:cfx_power` ; `tools/testcases/integ/cfx3/run_probe.py:10:qemu` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:56:CfxhaPower` ; `tools/testcases/integ/cfx3/run_probe.py:10:gem5` | probe=three-way |
| `tests-arch` | implemented | `tests/arch.yaml:360:arch-power-001` ; `tests/arch/power/check_power_rtl.py:2:cfx_power` | arch-power-001/002；power_ctrl 的 Tiny 保留面由 Tiny 载体覆盖 |
| `board` | missing | `absent:components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch:WumingVastFPGAConfig` ; `fpga/README.md:3:WumingTinyFPGAConfig` ; `absent:tests/unit/host/board_common.py:vast` | fpga=none |

### Tiny cfx3 hmon

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:511:cfx_hmon` ; `spec/DADAO-12-SEE-主管系统运行环境.md:25:hmon` ; `.tao/contracts/contract-see.md:56:cfx0/1/2/3/63` ; `tests/data/cfx/cfx-register-matrix.tsv:184:cfx_hmon_` | matrix_rows=64 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:229:WumingCfxHa.hmon` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:247:WumingCfxHa.power` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:260:if (p.useVM) Seq` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` | Tiny=commonRows hmon/power |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.c.patch:64:DADAO_CFX_IMPL_TINY` ; `components/qemu/patches/target/dadao/cpu.c.patch:151:DADAO_CFX_IMPL_TINY` ; `tools/testcases/integ/cfx3/gen_probe.py:45:cfx_hmon` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/configs/dadao/fs.py.patch:176:--profile` ; `tests/unit/gem5/check_tiny_hmon.py:2:check_tiny_hmon` | probe=unit-gem5-hmon |
| `tests-arch` | n-a | `tests/arch.yaml:6:vast` ; `tests/arch/README.md:6:0/2/3/4/5/15/32/34/63` | tests/arch=仅 Vast；Tiny 载体在 tests/unit/gem5/tiny_hmon + tests/unit/host |
| `board` | implemented | `fpga/README.md:3:WumingTinyFPGAConfig` ; `tests/unit/host/board_inst_run.py:2:Genesys2` ; `firmware/tiny/cfx_hmon_tiny.S:1:cfx_hmon_tiny.S` ; `tests/unit/host/check_board_rearm.py:4:BootROM` | runner=Tiny;cfx3=进入路径 |

### Tiny cfx63 power

| 列 | 状态 | 证据（文件:行号:锚点） | 备注 |
| --- | --- | --- | --- |
| `spec` | implemented | `spec/DADAO-12-SEE-主管系统运行环境.md:839:cfx_power` ; `spec/DADAO-12-SEE-主管系统运行环境.md:35:power` ; `.tao/contracts/contract-see.md:56:cfx_power` ; `tests/data/cfx/cfx-register-matrix.tsv:604:cfx_power_` | matrix_rows=63 |
| `rtl` | implemented | `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:229:WumingCfxHa.hmon` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:247:WumingCfxHa.power` ; `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:260:if (p.useVM) Seq` ; `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:1539:readOk` | Tiny=commonRows hmon/power |
| `qemu` | implemented | `components/qemu/patches/target/dadao/cpu.c.patch:64:DADAO_CFX_IMPL_TINY` ; `components/qemu/patches/target/dadao/cpu.c.patch:151:DADAO_CFX_IMPL_TINY` ; `tools/testcases/integ/cfx3/gen_probe.py:47:cfx_power` | probe=three-way |
| `gem5` | implemented | `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:49:kCfxhaMap` ; `components/gem5/patches/configs/dadao/fs.py.patch:176:--profile` ; `tests/unit/gem5/check_tiny_hmon.py:2:check_tiny_hmon` | probe=unit-gem5-hmon |
| `tests-arch` | n-a | `tests/arch.yaml:6:vast` ; `tests/arch/README.md:6:0/2/3/4/5/15/32/34/63` | tests/arch=仅 Vast；Tiny 载体在 tests/unit/gem5/tiny_hmon + tests/unit/host |
| `board` | implemented | `fpga/README.md:3:WumingTinyFPGAConfig` ; `tests/unit/host/board_app_run.py:2:Genesys2` ; `firmware/tiny/cfx_power_tiny.S:1:cfx_power_tiny.S` ; `tests/unit/host/check_tiny_power_handshake.py:2:power` | runner=Tiny;cfx63=启动握手 |

## 已知漂移现场复核

### 1. `tests/arch/time` 的 cfxha 34 vs spec 62（已订正：`m22-testcases-004`）

- **结论：文档/自检常量漂移，功能路径已是 62。**
- 功能路径：`tests/arch/run_arch.py:47` 的 `DIR_CFX` 把 `time` 映射为 **62**；`tests/arch/time/time_oracle.py:76` 从 spec cfxha 表现场解析（得 62）；`tests/arch/time/check_time.py:35` 的 `--cfx-access` 用 **62**；载体的 `cfx_time` 是汇编别名，`contracts/cfx-aliases.txt:20` = 62。
- 漂移面：`tests/arch/run_arch.py:5`、`:859`、`tests/arch/README.md:6`、`tests/arch/time/{README.md:1,check_time.py:2,time_oracle.py:2,time_oracle.py:19,check_time_rtl.py:2,check_time_rtl.py:26,expected.yaml:14,time_rtl.S:1}`、`tests/arch/modes.yaml:233` 仍写 34。
- 额外 weaken：`tests/arch/time/check_time_rtl.py:333/341` 的自检用合成 `ha=34` 并 `trace_facts(tmp,34,15)`，因此自检**不会**抓到 34→62 漂移。
- 建议：另立「文档订正」修编号（低风险，不改语义）；阶段 1 之前顺手清理，避免后续按 cfxha 拆任务时误取 34。
- **处置（`m22-testcases-004`）**：`tests/arch/time/`、`tests/arch/{README,PLAN}.md`、`run_arch.py`、`modes.yaml`、`common/platform.py`、`expected-divergences.yaml`、`tests/arch.yaml` 的文档/注释统一为 62；`time_oracle.facts()` 加「spec §1 cfxha == `contract-cfx-aliases` 行」交叉校验，两个自检显式钉 `cfxha=62`；合成 trace 改用 `ha=62`（旧实现用 34 且 `cfx_hart rc=2`，自检本身是红的）。

### 2. `cfx61 uart` 无 RTL 用例

- **结论：成立。** RTL 实现存在（`WumingParams.scala.patch:159` `val uart: Int = 61`、`:371` `id = WumingCfxHa.uart`），但 `tests/arch` 无 `uart/` 目录、无 `check_*uart*`、`tests/arch.yaml` 无 `arch-uart-*`（`grep -c` = 0）。
- QEMU/gem5/RTL 只在三方矩阵探针（`tools/testcases/integ/cfx3/gen_probe.py:47`）覆盖 cfx61 的寄存器面，未进 `tests/arch` 的逐槽判据。
- 建议归属：**阶段 1**（建 `arch-uart-*` 专属用例，覆盖 cg8/cg16/cg32/cg33 + 异步源）+ **阶段 2**（RTL 承载 `check_uart_rtl.py`）。

### 3. Vast 无 FPGA 配置与板级 runner

- **结论：成立。** chipyard 只有 `WumingTinyFPGAConfig`（`DadaoConfigs.scala.patch:261`），全树无 `WumingVastFPGAConfig`；`WumingVastConfig`（同文件 `:457`）是仿真配置。
- `fpga/README.md:3` 明确板级只构建 Tiny；`tests/unit/host/board_{common,inst_run,app_run}.py` 全为 Tiny/Genesys2（`board_common.py` 无 `vast` 命中）。
- 建议归属：**阶段 3**（新增 Vast FPGA 配置带 TSI + 复用 M19 runner + 每 cfx 板级探针）。

## 其他现场发现

- **QEMU 的 `cfx_impl_mask` 不含 cfx5**（`cpu.c.patch:60` 只列 0/2/3/4/15/32/61/62/63），但 cfx5 由 `cache_cfx` 单独放行（`:123` + `helper.c.patch:2100`）。这是**有意设计**（cfx5 有独立寄存器面），不是缺口；但它意味着用 `cfx_impl_mask` 泛判 cfx5 会得到“未实现”，后续任务不要据此把 cfx5 判成缺失。
- `tests/arch` 无 `arch-smon-*` / `arch-hmon-*`：cfx2 只在 `arch-umon-011` 的 smon 模式与未登记 `cfx02_regs.S` 中出现；cfx3 hmon 只作所有用例的进入路径。两者都缺**专属**寄存器/异常面用例。
- `tests/arch` 的 RTL 承载注册集是 cfx4/5/15/32/62/63（`run_arch.py:383-385`）；cfx0 的 `check_umon_rtl.py` 存在但只接 fence（`arch-umon-011` 记 gap）；cfx2 的 `check_cfx02_regs.py` 未登记进 `arch.yaml`。
- Tiny 的 tests-arch 为 `n-a` 是设计使然：Tiny cfx3 在 `tests/unit.yaml:1359`（`unit-gem5-hmon-001`）与 `tests/unit/host` 覆盖，cfx63 在 `tests/unit/host/check_tiny_power_handshake.py` 与板级 BootROM 覆盖。

## 缺口清单与建议归属

| # | 缺口 | 影响 cfx | 建议归属 |
| --- | --- | --- | --- |
| G1 | Vast 无 FPGA 配置、无 cfx 板级 runner（10 格 board=missing） | 全部 Vast 0/2/3/4/5/15/32/61/62/63 | 阶段 3 |
| G2 | `arch-uart-*` 专属用例缺失（tests-arch=missing，且无 RTL 载体） | Vast 61 | 阶段 1 + 阶段 2 |
| G3 | `arch-smon-*` 专属用例缺失（仅模式/未登记 RTL 探针） | Vast 2 | 阶段 1 |
| G4 | `arch-hmon-*` 专属用例缺失（仅进入路径间接覆盖） | Vast 3 | 阶段 1（低优先） |
| G5 | `arch-umon-011` 的 S/U RTL 腿记 gap（cfx0 cg6 与 QEMU 未同口径） | Vast 0 | 阶段 2 |
| G6 | `arch-cache-004` 的 `cache-model=off` RTL 腿记 gap（RTL 无开关） | Vast 5 | 阶段 2 |
| G7 | cfx_time 文档/自检仍写 cfxha 34（功能路径 62） | Vast 62 | **已修**：`m22-testcases-004`（编号订正 + 自检钉 62） |
| G8 | `check_cfx02_regs.py` / `check_cfx5_*.py` / `pmem.S` 等 RTL 探针未登记进 `tests/arch.yaml` | Vast 2/5/32 | 阶段 2（随 cfx 用例补齐登记） |
| G9 | `cfx_pmem` DMA 的 DDR 后端未接（当前 SRAM/PA 模型） | Vast 32 | 阶段 4（独立） |

## 复验

- 运行期证据目录内的 `run.sh`：全量校验 72 行的证据锚点、矩阵行数、列完备性与 scope（从任务书现场解析）；并内置「注入错误证据→红→`cp`+md5 还原→绿」。
- 只读门控：`make check-dirs` / `check-no-residue` / `check-knowledge-refs` / `check-tasks`。

## 不适用范围

- 本盘点不改任何实现、测试用例、契约或 `cfx-register-matrix.tsv` 的生成脚本；发现的问题只登记，不在本任务修。
- `qemu_user` / linux-user 不在六列范围（无 cfx 寄存器面）。
- 旧快照 `tests/arch/vast-arch-inventory.md` 保留不动；本文件按任务书「新建、旧文件保留为历史快照」处理。
