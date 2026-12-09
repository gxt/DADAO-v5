# m22-fpga-001: Vast FPGA 平台铺路（配置 + 壳 + TSI + 板级 runner）

**模块**：fpga
**项目里程碑**：M22
**依赖**：M19 的 Tiny FPGA 壳/TSI/runner（归档 `archive/M19/`）；`m22-integ-001` 的盘点（Vast 板级 10 项 missing）
**可并行分片**：否（单板壳 + 单配置）
**预估**：8–16 h
**档位**：大改（板级 + 配置，复核 ≤60 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
