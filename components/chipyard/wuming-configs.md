# Wuming 配置（Tiny / Vast / FPGA）

> 来源：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala`。
> 本文只描述**配置类**（`CONFIG=<name>`）的结构、参数与差异，不重复各 cfx 的寄存器语义；cfx 细节见 `spec/` 与 `contracts/`，变更历史见 `components/chipyard/changelog.md`。

## 1. 实例化方式

- chipyard 通过 Java 反射按 `CONFIG=<类名>` 实例化，因此每个对外配置类必须有**无参构造**（Scala 默认参数不满足这一点）。
- 名称被 `Makefile`、仿真脚本、FPGA 流程与回归引用；改名视为破坏性变更。
- 所有 profile 最终都混入 `chipyard.config.AbstractConfig`（带来 TSI punch-through、默认 IO binder 等）。

## 2. 继承关系

Tiny 线：

- `WumingTinyBaseConfig(traceField: Boolean)`
  - `WumingTinyConfig`（`traceField = false`）
  - `WumingTinyTraceConfig`（`traceField = true`，仿真专用逐指令现场 trace）
- `WumingTinyFPGAConfig` = `WithDadaoFPGA50MHz` + `WithUARTTSIClient(115200)` + `WumingTinyConfig`

Vast 线：

- `WumingVastBaseConfig(withPaRam: Boolean, bootROMImage: String)`
  - `WumingVastConfig`（`withPaRam = true`，仿真）
  - `WumingVastFPGAConfig` = `WithDadaoFPGA50MHz` + `WithUARTTSIClient(115200)` + `WumingVastBaseConfig(withPaRam = true, fpga 镜像)`

两条线的共同点：`WithBootROM`（复位向量 = ROM 起始）、`WithWumingCeaseSuccess`、`WithTraceGenSuccess`、`AbstractConfig`。

## 3. Tiny 专属组成

- `WithDadaoTinyAddressMap`：
  - BootROM 为**固定固件镜像**（不追加 chipyard DTB）；
  - `ExtMem` / `ExtTLMem` 都为空（Tiny 没有 DRAM）；
  - 主存是 256 KiB TL SRAM；hmon 是独立的 8 KiB SRAM；
  - `dtsEnabled` 让 DTS 仍声明 `memory` 节点。
- `WithDadaoIncoherentCoherence`：把 `AbstractConfig` 默认的 inclusive L2 换成 pass-through coherence root（Tiny 无 cache、无外部内存、单 tile）。
- `WithDadaoNoAtomicNoInterrupts`：去掉 TileLink atomics、RISC-V CLINT、PLIC（DADAO 的 `lr/sc` 是核内保留，定时器/中断走 cfx_hart/cfx_uart/cfx_pmem）。
- `WithNoCustomBootPin`：没有 CLINT 的 boot handshake，从固定 BootROM 启动。
- `WumingCoreParams` 注入：`loadWindows`（仅主 SRAM，入口 `sramBase + 0x2000`）、`loadReadOnly`（BootROM 与 hmon SRAM）、`hmonBase/Size`、`bootromBase/Size`、`semiMailbox`（`sramBase + 0x110` / `+0x118`）、`traceField`。

Tiny 地址图（`WumingTinyAddressMap`）：

- BootROM：`0xffff_ffff_0000`，8 KiB；
- 主 SRAM：`0xffff_ff00_0000`，256 KiB；
- hmon SRAM：`0x0fff_0000_0000`，8 KiB；
- 应用入口：`0xffff_ff00_2000`。

## 4. Vast 专属组成

- `WithDadaoVastAddressMap(withPaRam)`：
  - BootROM 64 KiB，不追加 DTB；
  - **PA RAM `[0, 1 GiB)` 是 AXI4 `ExtMem` 端口**（仿真绑 `SimDRAM`，FPGA 绑 DDR3/MIG），不再有 TileLink PA-RAM slave；
  - CLINT / PLIC / PRCI / tile-reset 控制迁到高地址（避开 PA RAM）；
  - 九个核内 cfx SRAM 挂在 MBUS：smon/hmon 各 64 KiB，ptw/cache/hart/pmem/uart/time/power 各 8 KiB；
  - `cfx0`（umon）没有核内 SRAM 窗口（内存窗口顶部的 64 KiB 是 VA 保留区）。
- 一致性根：`withPaRam = true` 时用 Rocket inclusive LLC（`capacityKB = 256`，`ctrlAddr = None`）；broadcast manager 不能承载 AXI4 ExtMem 的响应。
- 关闭 RISC-V 外设与宿主调试：`WithNoBootAddrReg`、`WithNoCustomBootPin`、`WithNoUART`、`WithNoDebug`、`WithNoBusErrorDevices`、`WithSerialTLTiedOff`（装载走 tile 自己的 `+loadmem=`）。
- `WumingVastParams` 注入：九个 SRAM 窗口 + BootROM + PA RAM（无默认值，缺一即 elaborate 失败）；loader 窗口 = smon/hmon（入口 `base + 0x2000`），U 态载体用 umon 保留区（VA，经页表）；BootROM 与七个 8 KiB 窗口对宿主只读。

Vast 地址图（`WumingVastAddressMap`）：

- BootROM：`0xffff_ffff_0000`，64 KiB；
- PA RAM：`0x0`，1 GiB（AXI4）；
- smon：`0x0bff_0000_0000`，64 KiB；
- hmon：`0x0fff_0000_0000`，64 KiB；
- ptw：`0x13ff_0000_0000`，8 KiB；
- cache：`0x17ff_0000_0000`，8 KiB；
- hart：`0x3fff_0000_0000`，8 KiB；
- pmem：`0x83ff_0000_0000`，8 KiB；
- uart：`0xf7ff_0000_0000`，8 KiB；
- time：`0xfbff_0000_0000`，8 KiB；
- power：`0xffff_0000_0000`，8 KiB。

## 5. FPGA 变体

- `WithDadaoFPGA50MHz`：六个总线统一到 50 MHz（与板级壳 `top_genesys2*.v` 的 `FREQ_MHZ = 50` 对应）；`UARTToSerial` 的 8N1 分频由**总线上报频率**派生（`freqHz / 115200`），所以频率常量与板级壳必须一致。
- `WithUARTTSIClient(initBaudRate = 115200)`：把 TSI-over-UART 客户端接到 front bus，端口 punch 到 `DigitalTop`。
- Vast FPGA 的 BootROM 内容用 `bootrom.vast.fpga.img`（带 `VERSION`/`MAILBOX` 轮询），其余与仿真 profile 同构。
- DDR3/MIG、AXI 时钟转换、MMCM 属于板级壳（`fpga/genesys2/`），不在配置类内；MIG 的 `sys_clk_i` 固定 200 MHz，降核心频率不影响 DDR。

## 6. 选择指南

- 只跑 Tiny 功能/回归（Verilator、inst、arch）：`WumingTinyConfig`。
- 需要逐指令现场 trace：`WumingTinyTraceConfig`（仿真加 `+trace-field=1`）。
- Tiny 上板（Genesys2）：`WumingTinyFPGAConfig`。
- Vast 仿真（PTW/cache/DDR 模型、Linux 前置）：`WumingVastConfig`。
- Vast 上板（cfx 验证、DDR3/MIG）：`WumingVastFPGAConfig`。

## 7. 维护规则

- 改地址图/容量时，同步检查：`Wuming*Params` 注入、loader 窗口与只读窗口、DTS 节点、`spec/Kaiwu` 与 `contracts/machine.yaml`。
- 改 FPGA 频率时，同步改 `WithDadaoFPGA50MHz` 与板级壳的 `FREQ_MHZ`；否则 UART 分波特率错误。
- 新增 profile 的最小检查：无参构造、地址图完整、loader 窗口不重叠、`check-patch-tree` 0 problem、`check-component-changelog` 有记录。
- 本文不含各 cfx 寄存器语义；不要在此复制 `contracts/` 内容。

## 8. 与 wuqing 配置的边界

wuqing 的 Tiny/FPGA 配置（`WuqingTinyFPGAConfig` 等）与本文的 Wuming 配置是两套独立类；共享的是地址图 fragment 与 `WithDadaoFPGA50MHz` 这类板级公共项。wuqing 的参数面见其微架构规格文档，不在本文重复。
