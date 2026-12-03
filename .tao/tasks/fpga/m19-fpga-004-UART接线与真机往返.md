# m19-fpga-004: UART 引脚接线 + 宿主工具真机往返（读 VERSION / 写 SRAM）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-002`（板级构建）、`m19-fpga-003`（50 MHz 重测）、`m19-chipyard-019`（`uart_tsi` 端口）、`m19-infra-003`（宿主工具）
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：待开始
**派发条件**：已解除（`m19-chipyard-019` 已合入，`DigitalTop` 带 `uart_tsi`）；板上步骤需用户在場

## 背景

宿主工具（`tools/host/dadao_tsi_host`）已有大端 TSI + semihosting，`uart:` 后端只做过「参数解析 + 打开失败」验证，**未与真实板卡通信**。TSI-over-UART 的物理层是 chipyard 纯 RTL（`UARTToSerial` + `TSIToTileLink`），不需要厂商 UART IP。

## 目标

1. `fpga/genesys2/top_genesys2.v`：接 `DigitalTop.uart_tsi`（`txd`→Y23、`rxd`←Y20），时钟频率参数与 `UARTParams.initBaudRate=115200` 对齐（50 MHz ⇒ 分频 434）。
2. `fpga/genesys2/genesys2.xdc`：补 UART 引脚约束（`LVCMOS33`）。
3. 生成 bitstream（50 MHz，flow 按 `m19-fpga-003` 固定值），**由用户在場烧录**；本任务只准备镜像与命令。
4. 板上验证（分层，逐级确认）：
   - 链路：宿主 `--transport=uart:<tty>:115200` 能连续读回 `VERSION`（8 B，初始 0）
   - 写：宿主向主 SRAM 写一段已知 pattern，再读回逐字节一致
   - 白名单：向 BootROM/hmon 地址写 ⇒ 宿主侧拒绝且总线上无事务
5. 记录真机日志（宿主侧 + 板上可观测信号）。

## 验收（逐条贴真实 rc/输出）

1. bitstream 生成 `EXIT=0`/`FLOW_OK`，WNS 与 `m19-fpga-003` 同量级（±0.2 ns）。
2. **用户在场烧录**后：读 `VERSION` 连续 N 次（N≥10）无错；写-读回 pattern（≥256 B）逐字节一致；白名单拒绝路径有宿主侧明确报错。
3. 失败可观测：拔掉/占用串口 ⇒ 宿主报错退出码非 0；波特率不匹配 ⇒ 读回失败（贴输出）。
4. **可达 FAIL ≥1 路**：把 `txd`/`rxd` 引脚对调（或把 `initBaudRate` 改 9600）⇒ 板上通信失败、宿主报错；还原后回绿。
5. 不改 spec/契约、不升版本号；`check-dirs`/`check-no-residue`/`check-tasks` rc=0。
6. 完成区 ≤30 行，不写具体 `.work/**` 路径。

## 约束

独立 `git worktree`；**不提交 git**；烧录/复位/上下电必须用户在場并由用户执行或确认；Vivado 只在节点执行；载荷按 §5c。
