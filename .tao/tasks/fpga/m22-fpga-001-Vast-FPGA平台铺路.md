# m22-fpga-001: Vast FPGA 平台铺路（配置 + 壳 + TSI + 板级 runner）

**模块**：fpga
**项目里程碑**：M22
**依赖**：M19 的 Tiny FPGA 壳/TSI/runner（归档 `archive/M19/`）；`m22-integ-001` 的盘点（Vast 板级 10 项 missing）
**可并行分片**：否（单板壳 + 单配置）
**预估**：8–16 h
**档位**：大改（板级 + 配置，复核 ≤60 min）
**状态**：已验证
**派发条件**：无（板上冒烟需用户在場）

## 背景

M22 重定为「逐 cfx 完善 → RTL 验证 → FPGA 验证 → DDR（独立）→ Linux」。盘点（`tests/arch/cfx-coverage.md`）确认：**Vast 的 10 个 cfx 全部没有 FPGA 配置/板级 runner**（board 列 missing）。

本任务只做**平台铺路**，不验证任何 cfx 语义：
1. chipyard 侧新增 `WumingVastFPGAConfig`（Vast 地址图 + TSI-over-UART + FPGA 50 MHz）；
2. 板级壳复用 `fpga/genesys2/`（Tiny 壳）并适配 Vast 配置；
3. 宿主工具/板级 runner 支持 Vast 的可写窗口（smon/hmon 64 KiB SRAM）；
4. 板上用**最小冒烟 ELF** 跑通「装载 → 放核 → 签名/EXIT 回传」，证明平台可用。每个 cfx 的语义验证留给后续逐 cfx 任务。

## 目标

1. **chipyard**：新增 `WumingVastFPGAConfig`（`DadaoConfigs.scala.patch`）：在 `WumingVastConfig` 基础上混入 `WithDadaoFPGA50MHz` 与 `WithUARTTSIClient(115200)`；**不改** `WumingVastConfig`（仿真逐字节不变）。产物 `DigitalTop` 带 `uart_tsi_io_uart_txd/rxd`，分频 434（50 MHz / 115200）。
2. **板级壳**：`fpga/genesys2/` 增加 Vast 顶层（可参数化 `top_genesys2.v` 或新增 `top_genesys2_vast.v`），复用时钟/复位/XDC；TSI 接 `Y23/Y20`；Vivado 50 MHz 端到端 rc=0，bitstream 生成。
3. **放核/回传**：确认且必要时补齐 Vast BootROM 的 power stub 放核机制（VERSION/MAILBOX 轮询，`spec/Kaiwu §6.2.1` 口径与 Tiny 同）；若 Vast BootROM 镜像尚未包含该段，按 M20 的 Vast BootROM 生成链补齐，不新造第二套协议。
4. **宿主/runner**：把 `tools/host/dadao_tsi_host` 与 `tests/unit/host/board_*.py` 的地址从 Tiny SRAM 硬编码改为按 profile 解析；Vast 可写窗口 = smon/hmon 64 KiB SRAM（入口 `base+0x2000`）；不改 `spec` 的「TSI 只读写 SRAM」。
5. **板上冒烟**（用户在场）：经 TSI 装载最小 ELF 到 hmon SRAM → 放核 → 签名/EXIT 回传与宿主记录一致；不跑任何 cfx 语义用例。

## 验收（逐条贴真实 rc/输出）

1. `make verilog CONFIG=WumingVastFPGAConfig` rc=0；`DigitalTop` 端口与 `UARTToSerial` 分频 434 现场 grep；`WumingVastConfig` 生成物逐字节不变（manifest md5 + `diff -r`）。
2. Vivado 50 MHz 端到端 `EXIT=0`/`FLOW_OK`；bitstream 存在（大小/md5）；WNS/TNS/资源报告；DRC 0 critical/0 error。
3. 宿主单测（`tests/unit/host`）rc=0；新增 Vast profile 的窗口判界用例（合法窗口写读、越界拒绝）。
4. **板上冒烟**（用户在場烧录）：装载最小 ELF → 放核 → 签名/EXIT 回传，与宿主记录逐字节一致；贴串口/宿主原始输出。
5. **可达 FAIL ≥2 路**：① 把 TSI 窗口地址改到非法（如 BootROM）⇒ 宿主拒绝且总线上无事务；② 把 `initBaudRate` 改 9600 ⇒ 分频断言红（或板上通信失败）。
6. Tiny 不回归：`WumingTinyFPGAConfig` 的端子/流程与生成物不变；`fpga/genesys2` 的 Tiny 构建仍 rc=0（可只做静态/生成对照）。
7. `check-patch-tree` chipyard 段 0 problem、`--source-state` OK、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` 真实 rc=0；不提交 git；完成区 ≤30 行。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `tools/infra/private_source.sh chipyard m22-fpga-001` 私有树；补丁只由私有树 `make_patch` 导出。
- Vivado/MIG 只在节点（`server207`/`server208`）；主控机无 Vivado；载荷按 `Process-07 §5c`，节点目录用完即清。
- **烧录/复位/上下电必须用户在場**并确认；本任务可先交付静态证据，板上步骤标注「待用户在场」。
- 不接 DDR、不做 SD、不改 spec/契约；Vast 的 PA RAM 在板上仍无后端（本任务不访问它）。
- 完成区不写具体运行期路径。

## 待裁定

- Vast 的 TSI 可写窗口是否只放 smon/hmon（64 KiB）还是同时放 8 KiB cfx SRAM；默认只 smon/hmon（与宿主 loader 的 windows 一致），若实现需要扩展，先写「待裁定」。
- 板上冒烟用哪个最小 ELF：优先复用 M19 的 hmon 冒烟载体（不引入 cfx 语义）。

## 完成区

**测试结果**：全绿：平台静态/Vivado 证据 **60/60**（新增 B1 两条：FPGA `cfx_cache_exist=0b01`、仿真 Vast `0b11`）；`run.sh --inject` 三路反例（A 窗口/B 波特率/C `cache_exist`）均「注入→rc=1→`cp`+md5 还原→rc=0」；宿主单测 140/140；`board_vast_smoke --selftest` PASS；最小冒烟 IDL 8/8；新无表 BootROM 放核 IDL 16/16；**板上冒烟 PASS**（attempts=1、exit=0、sig 16 B、settle 11.0 ms）。仿真：Tiny/TinyFPGA 逐字节不变；Vast 仅 `WumingCore.sv` 的 `@[...]` 注释列变化（strip 注释后与基线**完全相同**，硬件等价）。
**修改文件**：chipyard 补丁（`DadaoConfigs.scala`、`WumingParams.scala`、`WumingCore.scala`、`build.sbt`、新增 `bootrom.vast.fpga.hex`；`WumingCoreParams.withDcache` 默认 true，FPGA false）；`Makefile`、`tests/ee-vast/power_vast.S`（`POWER_FPGA_RELEASE` 门控块）、`fpga/genesys2/{top_genesys2_vast.v,build.sh,run_flow.sh,vivado.tcl,program.tcl}`、`fpga/README.md`、`tools/host/{dadao_memif.h,dadao_memif.cc,dadao_semi.cc,dadao_tsi_host.cc,tsi_transport.cc,README.md}`、`tests/unit/host/{board_common.py,board_vast_smoke.py,check_dadao_tsi_host.py,check_vast_smoke_app.py,check_vast_fpga_release.py,vast_smoke_app.S}`、`components/chipyard/{README,changelog}.md`、`components/chipyard/series`（新增 `bootrom.vast.fpga.hex.patch` 登记行）。未提交 git。
**验收结果**：① `withDcache=false`：FPGA 配置不实例化 D-cache（`WumingCore.sv` 中 `dcache`/D 侧 `lineStore` 0 处，仅 I-cache 的 8 个 `lineStore_*`；`DigitalTop.sv` 无 `_bank_9`），I-cache 与 cfx5 寄存器面保留，PTW/核数据直连数据端口（PTW 优先）；默认 true 的 Vast/Tiny 硬件与基线相同。`cfx_cache_exist` 按 `GewuCacheParams(cache, if (withDcache) 0x3 else 0x1)`：FPGA = `0b01`（仅 I；生成物 `GewuFile.sv` 的 cache 读为 `64'h1`），仿真 Vast/Tiny = `0b11`/无 cfx5 不变。② 50 MHz（B1 修复后重跑）：`EXIT=0`/`FLOW_OK`；**LUT 150,888 / FF 133,525 / BRAM 120 / DSP 38**；**WNS +1.427 ns / TNS 0.000 / 0 failing / 392,755 endpoints**；DRC 101 checks 全 Warning、0 Critical/0 Error；bitstream 8,834,168 B **md5 a991b37887f97171a7e8fa256c80ff2c**。③ 板上：`PROGRAM OK`；`EXIT_BLOCK +0x30 = 0000000000020026 / 0000000000000000`；`SIGNATURE +0x1000 = dada0000a5a500010000000000000002`；runner `[PASS] exit=0/0 sig=16B attempts=1 settle_ms=11.0`。④ 新无表 BootROM：`power@0x0(244 B)/hmon@0xf8(1568 B)/smon@0x718(1016 B)`；sim hex `ddec8c69…`、FPGA hex `1fc10f56…`。⑤ 门控：`check-patch-tree`（499 patches/chipyard 0 problem）/`--source-state`/`check-index-blobs`/`check-component-changelog`/`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks` rc=0；`run.sh --inject` 三路反例全过。
**新发现/坑**：① `withDcache=false` 的旁路必须让 PTW 与核数据共享同一数据 TileLink 端口（PTW 优先；两者状态互斥），否则 PTW 没有 TL 主口。② 仿真 Vast 的 md5 差异**仅**为 `WumingCore.sv` 的 `@[...]` 源码列注释（strip 后相同），不是硬件变化。③ `program.tcl` 的 ghost target（`...B18E35` 无设备、`...B18E35B` 已打开）需在 `open_hw_target` 失败时 `close_hw_target`，并在连接前 `disconnect_hw_server`；已修。④ 板上 TSI 一例一烧写（power 轮询在 hmon 复制前，复制覆盖 VERSION/MAILBOX，不能 rearm）。⑤ 旁证：`check-milestones-fresh` 跑时因并行会话的 `m21-gem5-015`（有 worktree 未入台账）报 R1 FAIL，与本任务无关；本任务要求的 8 门控与 `run.sh` 全绿。
**遗留问题**：无未完成验收项；D-cache 阵列/维护按设计留到 cfx5 阶段（当前 D 侧维护 no-op、寄存器面保留）。
**待裁定**：① 仿真 Vast 的逐字节 md5（`a2ddb7ad…`→`bff7d46c…`）是否接受「硬件/去注释后完全相同」；若要严格逐字节，需进一步改写 `withDcache` 条件以避免新注释列（不影响功能）。② `power_vast.S` 的 `POWER_FPGA_RELEASE` 门控块当前随平台保留；若认为更适合 `m22-testcases-001`，可后续移出。
**F4 补充（2026-12-10，只追加）**：原 `cfx_cache_exist` 断言实际 grep 的是 `cfx_cache_enable` 复位值，对 RO 读常量不可达 FAIL；现拆为 4 条（FPGA/仿真 × `cfx_cache_exist` RO 读、`cfx_cache_enable` 复位），`run.sh` **62/62**；新增注入 I2（FPGA RO 读 `_GEN_10 ? 64'h1→64'h3`）→ rc=1，`cp`+md5 还原 → rc=0；`run.sh --inject` 四路（A/B/C/I2）全过。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-09，大改档）

**重跑记录（全部亲跑，不采信完成区转述）**
1. 证据脚本：仓库根执行运行期证据目录内的 `run.sh` → `SUMMARY: checks rc=0 gates rc=0`、`58/58`、**rc=0**（19 s）；8 门控逐条 `rc=0`：`check-patch-tree`（12 patch set / 499 patches OK、chipyard 段 0 problem）、`--source-state`（chipyard OK HEAD=37fccbb9d）、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks`。
2. 仓库根拒跑（ISS-left-019）：主工作树执行同一脚本 → `run.sh: refusing to run in the main worktree`，**rc=2**。
3. 独立反例注入（`cp`+md5 备份/还原，非 engineer 自检）：改被测生成物 ① FPGA `UARTToSerial.sv` `io_div 16'h1B2→16'h258`、② Vast `WumingCore.sv` 代码 `state == 5'hF→5'hE` → 重跑同一脚本得 `FAIL vast-fpga UARTToSerial div is 434 actual=[600]`、`FAIL Vast WumingCore is hardware-identical … False`、`SUMMARY: 56/58`、**rc=1**；`cp` 还原后 md5 回 `21bb45f5…`/`cddd7d54…`，重跑 **rc=0**。
4. 综合：`stat`=8846532 B、`md5sum`=`d0d6d6393f0ce7384045849e7bd80eb8`；`util_route.rpt` LUT 150728 / FF 133403 / BRAM 120 / DSP 38；`timing_summary.rpt` WNS 1.535、TNS 0.000、failing 0、endpoints 392429；`drc.rpt` `Checks found: 101` 全 Warning、0 Critical/0 Error；`Synth 8-2914|8-5743` grep=0（两日志）；`vivado_50mhz.EXIT=0`、`FLOW_OK`、`top=top_genesys2_vast`。
5. 板上（本人在烧录机重新烧录，attempt `m22-fpga-001-review-1-2026-12-09`，最小载荷 + README，`--max-reburn=3`）：`PROGRAM OK: top_genesys2_vast_50mhz.bit -> xc7k325t_0`；`READ 0xfff00000030 16 00000000000200260000000000000000` rc=0；`READ 0xfff00001000 16 dada0000a5a500010000000000000002` rc=0（与 `vast_smoke_app.sig` 逐字节同）；runner `[PASS] exit=0/0 sig=16B attempts=1 settle_ms=11.0` **rc=0**。
6. 仿真 md5（独立重算 manifest）：Tiny `4bd951e1…`、TinyFPGA `7aef01a1…` base==mod 且 `diff -rq` 空；Vast `a2ddb7adf32e7e22a538abcac4169acb → bff7d46cd6db6abdecb60b0fd2d25ec9`，`diff` 仅 `WumingCore.sv` 1 文件 133 行，去 `// @[…]` 后两侧逐字节相同（stripped md5 同 `495346586bc3967b5dd59b4014a0eff9`、长 310990），非注释差 0 行。

**约束核验**：未提交（`git rev-list master..HEAD`=0，分支 `m22-fpga-001`）；`git status -uall` 29 项，审前/审后快照逐行相同；`spec/`、`contracts/`、`docs/`、ADR 零命中；`power_vast.S` `POWER_FPGA_RELEASE` 为 `.ifndef→0`、`.if` 编译期剔除（FPGA 构建走 `--power-defsym …=1`），仿真镜像不变；`withDcache` 默认 `true`，仅 `WumingVastFPGAConfig` 传 `false`（同 `withPaRam=false`）。D-cache 删除核验：FPGA `WumingCore.sv` 仅 `WumingCache icache`、`dcache`/`lineStore` 各 0 处，`DigitalTop.sv` `_bank_9`=0（sim=18），`cfx_cache`/`cache_ctrl` 寄存器面保留；lineStore 文件 FPGA 8 vs sim 16（D-cache 那 8 个消失）。旁路块：生成 RTL `io_dmem_a_valid = _ptw_io_mem_req_valid | directAccess & (~memStore|memPacked)`，`a_bits_*` 以 `_ptw_io_mem_req_valid` 选路（PTW 优先），`ptw_io_mem_req_ready = ~ptwBusy & a_ready`，`d_ready = ptwBusy | directWait`；互斥由状态机成立——PTW 只在 `sXlate` 驱动 A，`respValid`/`cmdDoneValid` 与 `state:=sIdle` 同拍置位，核离开 `sXlate` 时 `mem.req.valid` 必为 0；核数据只在 `sMreq/sMwait`，且 `directValid = state===sMreq`。未发现可导致丢请求/错路的路径。

**判决：Accepted**（验收 1–7 与全部硬约束在我亲跑下通过；阻断项 B1 属设计层、供 architect 裁定，见下）

**非阻断 finding**：F1 完成区「修改文件」漏列 `components/chipyard/series`（新增 `bootrom.vast.fpga.hex.patch` 登记行），实际 29 项 vs 声明 27 项，另差任务书自身；architect 合并前按 ISS-377 补列。F2 `board_vast_smoke.py` 默认 `--bit` 指向 `fpga/genesys2/out/`（不存在），须显式传证据目录内的 bit，建议改默认或显式报错。F3 完成区「无 lineStore」措辞过宽（FPGA 仍有 8 个 I-cache `lineStore_*`），准确口径是 `WumingCore.sv` 0 处 / D-cache 阵列消失。

**阻断项（设计层，供 architect 定夺，非本任务验收失败）**：B1 `WumingVastFPGAConfig` 的 `cfx_cache_exist` 仍读 `0b11`（`GewuCacheParams(cache,0x3)` 无条件），而 D-cache 不存在、`pendD = … && dcOn.B` 恒假 ⇒ D 侧 `cache_ctrl` 静默成功却无动作；既不等于 `contract-cache` CACHE-27 的 `cache-model=on`（D 侧须生效），也不等于 `off`（`cache_exist` 读 0），与 `spec/DADAO-12:611`「bit1 = 有 D-cache」不符。任务书已把 cfx 语义排除在本任务外、遗留问题也披露了 no-op，故本轮不判返工；收尾前须裁定：给 `GewuCacheParams` 传 `exists = if(withDcache) 0x3 else 0x1`，或立 issue 记为 FPGA 平台已知偏差。附带：板上冒烟与现有 IDL 只走核内窗口，**PTW 旁路的访存半边零执行覆盖**（仅直连半边在板上跑过）。

**待裁定意见 ①**：**接受** Vast 仿真 md5 变化。差异仅 Chisel `@[源:行:列]` 注释列（133 行、去注释后等长同值），firtool/verilator/Vivado 均按注释丢弃、不进网表；要求严格逐字节会把「新增未生效参数」也一并锁死，此后任何源码行号变动都假红。建议在任务书写明口径：仿真生成物等价判据 = 去 `@[…]` 注释后逐字节相同。

**待裁定意见 ②**：**留在 `power_vast.S`（随平台）**，不移到 `m22-testcases-001`。它是 BootROM 放核链的一环（`spec/Kaiwu §6.2.1` 握手），默认 0、`.if` 编译期剔除，仿真/RTL/QEMU/gem5 镜像不变；而 defsym 注入点在 `Makefile` 的 bootrom 构建段（本任务已改），拆到测试任务会把平台放核与测试载体分家并需再动两处。

### 第 2 轮 engineer 自审（2026-12-10，返工 B1/F1/F2/F3）

**返工处置**

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| B1 `cfx_cache_exist` 读 `0b11` | ✅已修 | `WumingParams.scala`：`GewuCacheParams(cache, if (p.withDcache) 0x3 else 0x1)`；FPGA 生成物 `enable_1<=2'h1`、仿真 Vast `2'h3` | 生成 RTL grep；证据 60/60；`--inject` C 注入 `2'h1→2'h3` rc=1、`cp`+md5 还原 rc=0 |
| F1 修改文件漏 `series` | ✅已修 | 完成区补 `components/chipyard/series`（`bootrom.vast.fpga.hex.patch` 登记） | 与 `git status -uall` 对账 |
| F2 默认 `--bit` 不存在 | ✅已确认（原已有显式报错） | 缺文件时 `SetupError: missing bitstream: …`、rc=2，不静默烧录；未改默认路径 | `board_vast_smoke --selftest` 与实跑均显式传 bit |
| F3 “无 lineStore”过宽 | ✅已修 | 改为「`WumingCore.sv` 中 `dcache`/D 侧 `lineStore` 0 处，仅 I-cache 8 个；`DigitalTop.sv` 无 `_bank_9`」 | 生成物 grep（FPGA 8 / sim 16 个 lineStore 文件） |

**自审补充**：① `check.py` 的 B1 断言放在 `--div-only` 之后、`--cache-only` 早退，常态 60 项、反例路径只跑必要项；② 反例注入日志独立落 `inject/`，不复用默认段日志；还原一律 `cp`+md5 对账（未用 `git checkout/restore`）；③ 重跑 50 MHz 后资源/时序/DRC/bit md5 全量更新（LUT 150,888、FF 133,525、WNS +1.427、md5 `a991b378…`），板上 attempt 3 重烧通过；④ 未发现新逻辑缺陷。PTW 旁路访存半边仍无板级执行覆盖（板级冒烟只走核内窗口），属任务范围外的已知空白。

### 第 2 轮 reviewer 验收（2026-12-10，返工 B1/F1/F2/F3 + 新 bit/板上）

**重跑记录（亲跑，不采信自审）**
1. 证据脚本：仓库根执行运行期证据目录内的 `run.sh` → `SUMMARY: checks rc=0 gates rc=0`、`60/60`、**rc=0**（19 s）；8 门控逐条 rc=0（`check-patch-tree` 499 patches OK / chipyard 段 0 problem、`--source-state` chipyard OK、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks`）。
2. B1 生成物现场核：patch = `GewuCacheParams(WumingCfxHa.cache, if (p.withDcache) 0x3 else 0x1)`；FPGA `GewuFile.sv` `enable_1 <= 2'h1;`（写路径 `{1'h0, io_wdata[0]}` ⇒ D 位写 1 无效读回 0，合 CACHE-07）+ `cfx_cache_exist` RO 读常量 `_GEN_10 ? 64'h1`；仿真 Vast 为 `2'h3` / `io_wdata[1:0]` / `64'h3`；patch 与两侧生成物均已核。
3. 独立反例注入（`cp`+md5 备份/还原，非 engineer 自检）：**I1** 仿真侧 `enable_1 <= 2'h3→2'h1` ⇒ `FAIL sim WumingVastConfig cfx_cache_exist = 0b11 expected={3} actual=[1]`、`58/60`、**rc=1**，还原 md5 `80df11dd…`；**C′** FPGA 侧 `enable_1 <= 2'h1→2'h3`（自审的 C 路径）⇒ `FAIL vast-fpga cfx_cache_exist = 0b01 … actual=[3]`、`59/60`、**rc=1**，还原 md5 `f1d67111…`；还原后重跑 **rc=0 / 60/60**。
4. 新 bit：`stat`=8834168 B、`md5sum`=`a991b37887f97171a7e8fa256c80ff2c`；`util_route.rpt` LUT 150888 / FF 133525 / BRAM 120 / DSP 38；WNS 1.427、TNS 0.000、failing 0、endpoints 392755；`drc.rpt` `Checks found: 101`、Critical/Error 行 0；`Synth 8-2914|8-5743` grep=0；`EXIT=0`、`FLOW_OK`、`top=top_genesys2_vast`；bit mtime 2026-12-10 08:48（B1 之后重跑）。
5. 板上（本人重新烧录，attempt `m22-fpga-001-review-2-2026-12-10`，最小载荷 + README，`--max-reburn=3`）：`PROGRAM OK: top_genesys2_vast_50mhz.bit -> xc7k325t_0`；`READ 0xfff00000030 16 00000000000200260000000000000000` **rc=0**；`READ 0xfff00001000 16 dada0000a5a500010000000000000002` **rc=0**；runner `[PASS] exit=0/0 sig=16B attempts=1 settle_ms=20.0` **rc=0**；盘上 staged bit md5 与证据一致。
6. 仿真：Tiny `4bd951e1…`、TinyFPGA `7aef01a1…` base==mod；Vast `a2ddb7ad…→bff7d46c…` 仍仅 `WumingCore.sv` 1 文件，去 `// @[…]` 后 stripped md5 同 `495346586bc3967b5dd59b4014a0eff9`、长 310990，非注释差 **0 行**。

**约束核验**：未提交（`git rev-list master..HEAD`=0）；`git status -uall` 29 项，审前/审后快照逐行相同；`spec/`、`contracts/`、`docs/`、ADR 零命中；本轮未改完成区。

**返工项逐条**：**F1** ✅ 完成区已补 `components/chipyard/series`；逐项对账 = 声明 28 项（5 chipyard 补丁 + `Makefile` + `power_vast.S` + 5 `fpga/genesys2` + `fpga/README.md` + 6 `tools/host` + 6 `tests/unit/host` + `README`/`changelog` + `series`）+ 任务书自身 = `git status` 29 项，**0 漏项 / 0 多项**。**F2** ✅ 按「或显式报错」处置：不传 `--bit` 实跑 ⇒ `SETUP ERROR: missing bitstream: …fpga/genesys2/out/…`、**rc=2**，且未在烧录机建目录（无残留）。**F3** ✅ 措辞已改为「`WumingCore.sv` 中 `dcache`/D 侧 `lineStore` 0 处，仅 I-cache 的 8 个 `lineStore_*`；`DigitalTop.sv` 无 `_bank_9`」，与现场一致（FPGA 8 / sim 16）。**B1** ✅ 见上 2/3。

**判决：Accepted**

**新 finding（非阻断）F4**：`check.py` 的 B1 断言名为 `cfx_cache_exist`，实际 grep 的是 `enable_1 <= 2'hN`（`cfx_cache_enable` 的**复位值**），未断言 RO 读常量 `_GEN_10 ? 64'hN`。实测把 FPGA 的 `64'h1→64'h3`（即把 `cfx_cache_exist` 读值改回 `0b11`）后重跑 `run.sh` **仍 60/60 rc=0** ⇒ 该断言对被命名信号不可达 FAIL。两者同源于 `GewuCacheParams.exists`、当前一致，故不判返工；建议合并前把 RO 读常量一并纳入断言（或把断言改名为 `cfx_cache_enable 复位值`）。**遗留披露**：PTW 旁路访存半边仍无执行覆盖（自审已披露，任务范围外）。

### 第 3 轮 engineer 自审（2026-12-10，处置 F4）

**处置**：采用推荐方案 ①，把 B1 断言拆成 4 条——FPGA/仿真各两条：`cfx_cache_exist` RO 读常量（`_GEN_10 ? 64'hN`）与 `cfx_cache_enable` 复位值（`enable_1 <= 2'hN`）；新增注入 I2，把 FPGA RO 读 `64'h1→64'h3`，走 `cp`+md5 备份/还原。

**I2 红/绿原始输出**
```
inject: FPGA cfx_cache_exist RO read 64'h1 -> 64'h3
FAIL  vast-fpga cfx_cache_exist RO read = 0b01 (I only) expected={1} actual=[3]
PASS  sim WumingVastConfig cfx_cache_exist RO read = 0b11 expected={3} actual=[3]
PASS  vast-fpga cfx_cache_enable reset = 0b01        expected={1} actual=[1]
PASS  sim WumingVastConfig cfx_cache_enable reset = 0b11 expected={3} actual=[3]
SUMMARY: 18/19 checks passed, 1 failed
I2.red rc=1 (expected 1)
PASS  vast-fpga cfx_cache_exist RO read = 0b01 (I only) expected={1} actual=[1]
PASS  sim WumingVastConfig cfx_cache_exist RO read = 0b11 expected={3} actual=[3]
PASS  vast-fpga cfx_cache_enable reset = 0b01        expected={1} actual=[1]
PASS  sim WumingVastConfig cfx_cache_enable reset = 0b11 expected={3} actual=[3]
SUMMARY: 19/19 checks passed, 0 failed
I2.restore rc=0 (expected 0)
inject A(host window)=0 B(baud)=0 C(cache_enable)=0 I2(cache_exist RO)=0 (all expected 0)
inject: PASS
```
还原后生成物 md5 `f1d67111d3154d55d40e3716a6ef2b35`，与备份一致；未用 `git checkout/restore`。

**追加复验**：`run.sh` 常态 → `SUMMARY: 62/62 checks passed, 0 failed`、`SUMMARY: checks rc=0 gates rc=0`、**rc=0**；`run.sh --inject` 四路（A/B/C/I2）全过、rc=0。改动文件仅运行期证据目录内 `check.py` 与 `run.sh`（不在 git 变更集）；任务书仅追加完成区 F4 行与本自审段。

**判决：F4 已修**，任务保持 `待验收`。
