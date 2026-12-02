# m19-chipyard-019: Tiny FPGA config 带出 `uart_tsi` 端口（chipyard 侧）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-002`（板级 wrapper 与 XDC）、`m19-infra-003`（宿主工具）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始
**派发条件**：等 M20 的 chipyard 任务完成后再派发（用户 2026-12-02）

## 背景

TSI-over-UART 的物理层在 chipyard **纯 RTL**（testchipip `UARTToSerial`：`UARTRx`/`UARTTx` + `div = clockFreq / initBaudRate`；`SerialWidthAdapter`；`TSIToTileLink`），**不需要任何厂商 UART IP**。要让 FPGA 顶层能接到 USB-UART 引脚，需要：

1. Tiny 的 FPGA 配置混入 `WithUARTTSIClient(115200)`（`UARTTSIClientKey`），使 `DigitalTop` 暴露 `uart_tsi` 端口（`UARTTSIPort`，见 `iobinders/IOBinders.scala` 的 `CanHavePeripheryUARTTSI` 分支）
2. 端口频率参数与实际时钟一致（`UARTToSerial(tlbus.dtsFrequency, …)`，100 MHz ⇒ 分频 868）

本任务只做 chipyard 侧配置与端口导出，**不改 `fpga/` 板级文件**（接线在后续任务），**不接板**。

## 目标

1. 在 `components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch` 增加一个 FPGA 专用 Tiny 配置（如 `WumingTinyFPGAConfig`）：在现有 `WumingTinyConfig` 基础上混入 `WithUARTTSIClient(115200)`；**不改**仿真用的 `WumingTinyConfig`（避免影响 Verilator harness 与既有回归）。
2. `make verilog CONFIG=<新配置>` 产物中确认：
   - `DigitalTop` 顶层出现 `uart_tsi_0_uart_txd` / `uart_tsi_0_uart_rxd`（或等价命名）端口
   - `UARTToSerial` 实例存在，`div` 常数与时钟频率、115200 匹配（100 MHz ⇒ 868；50 MHz ⇒ 434）
3. 生成物与既有配置的差异仅限新增端口与 UART-TSI 逻辑；Tiny 其余结构（LUT/BRAM 量级、地址图、CLINT/PLIC 仍为 0）不变。
4. 不升版本号；不改 `spec/`、契约。

## 验收（逐条贴真实 rc/输出）

1. `make verilog CONFIG=<新配置>` 真实 rc=0；在生成物中 grep 到 `uart_tsi` 端口与 `UARTToSerial` 实例（贴命中行）。
2. `grep` 生成的 `div` 常数与期望值一致（给实际值与算式）。
3. 既有 `WumingTinyConfig` / `WumingVastConfig` 生成物**逐字节不变**（对比 md5）。
4. 资源影响：新配置相对 `WumingTinyConfig` 的 LUT/FF/BRAM 增量（综合或 `firrtl` 计数），说明 UART-TSI 逻辑（收发器 + 队列 + TL 主口）的量级。
5. **可达 FAIL ≥1 路**：把 `initBaudRate` 改成与宿主不一致的值（如 9600）⇒ 第 2 条的 `div` 断言红；`cp`+md5 还原后回绿。
6. 私有树 `check-patch-tree` chipyard 段 0 problem、`--source-state` base+1 clean、`check-component-changelog`、`check-index-blobs` 真实 rc=0。
7. 不改 `fpga/`、不接板、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-019` 的私有树，共享树只读；**不提交 git**。

## 后续（不在本任务内）

`m19-fpga-004`：`fpga/genesys2/top_genesys2.v` 接 `uart_tsi` → `Y23/Y20`、`m19-fpga-002` 的 XDC 补 UART 引脚、宿主 `uart:` 后端真机往返（读 `VERSION`、写 payload）。
`m19-fpga-005`：`power` 固件实现 `VERSION`/`MAILBOX` 轮询放核（spec §6.2.1 已冻结），端到端跑通「装载 → 放核 → semihosting 结果回传」。
