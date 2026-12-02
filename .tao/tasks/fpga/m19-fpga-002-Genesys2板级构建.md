# m19-fpga-002: Genesys2 板级构建（`fpga/` 目录 + 时钟/复位/约束 + bitstream）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-001`（资源/时序基线）、`m19-chipyard-017`（当前 RTL）
**可并行分片**：否
**预估**：6–10 h
**档位**：大改
**状态**：待开始

## 背景

Genesys2 上板的板级文件此前没有落点。用户 2026-12-02 定：仓库根建 `fpga/` 放板级内容，参考 `.cache/refs/vivado-risc-v`（**其代码允许复用**，MIT，需保留版权声明与来源 NOTICE）。

本任务只做**板级构建**：目录、约束、时钟/复位、wrapper、Vivado 流程、bitstream 生成与时序/DRC 验证。**不接板、不烧录**（硬件操作需用户在場）；TSI/UART 端口与放核链路属后续任务（chipyard 侧的 config fragment 单独立项，等 M20 chipyard 完成后再派）。

## 参考（可复用，保留 MIT 头与 NOTICE）

`.cache/refs/vivado-risc-v/board/genesys2/`：

- `Makefile.inc`：`BOARD_PART=digilentinc.com:genesys2:part0:1.1`、`XILINX_PART=xc7k325tffg900-2`、`CFG_DEVICE=SPIx4 -size 32`、`CFG_PART=s25fl256sxxxxxx0-spi-x1_x2_x4`
- `top.xdc`：系统差分时钟 `AD12/AD11`（LVDS，200 MHz）、复位 `R19`、风扇 `W19`、bitstream 配置项（`UNUSEDPIN pulldown`、`SPI_BUSWIDTH 4`、`CONFIGRATE 50`、`SPI_FALL_EDGE YES`、`CONFIG_VOLTAGE 3.3`、`CFGBVS VCCO`）
- `uart.xdc`：USB-UART `TXD=Y23`、`RXD=Y20`（LVCMOS33）——本任务只把引脚写进 XDC 备用，不接线
- 其顶层流程 `vivado.tcl`：`create_project -part` → `set_property BOARD_PART` → 加源文件 → 综合/实现/bitstream

**不照搬**其 Block Design（它是 RocketChip IP + MIG/DDR + SmartConnect）；Tiny 无 DDR/PCIe。时钟用原语 `IBUFDS + MMCME2_ADV`（chipyard `Series7MMCM` 同款），不用 `clk_wiz` IP。

## 目标

1. 新建仓库根 `fpga/`，内容：
   - `fpga/README.md`：目录说明、时钟树、引脚表、构建与烧录步骤、已知坑
   - `fpga/genesys2/Makefile.inc`：板级常量（值照抄参考）
   - `fpga/genesys2/genesys2.xdc`：时钟/复位/风扇/USB-UART 引脚 + bitstream 配置（从参考裁剪，文件头注明来源与 MIT）
   - `fpga/genesys2/top_genesys2.v`：`IBUFDS` → `MMCME2_ADV`（200 MHz → 目标频率，默认 50 MHz）→ BUFG；复位同步（`R19` + `mmcm_locked`）；`fan_en` 常 1；例化 `DigitalTop`；本任务**不接** UART/TSI
   - `fpga/genesys2/vivado.tcl`：非工程流——`read_verilog`（chipyard `make verilog CONFIG=WumingTinyConfig` 产物 + wrapper）、`read_xdc`、`synth_design`/`opt_design`/`place_design`/`route_design`、`report_*`、`write_bitstream`、`write_checkpoint`
   - `fpga/genesys2/program.tcl`：`open_hw_manager` + `program_hw_devices`（**只写脚本，不执行**）
   - `fpga/genesys2/NOTICE`：来源、MIT 声明、复用范围（板级常量与 XDC 引脚数据）
2. 构建脚本可从主控机把「私有树生成的 Verilog + `fpga/` 目录」打成载荷送到节点执行（`Process-07 §5c`：载荷不进主仓/共享源树、节点目录用完即清、只按自己进程组清理）。
3. 频率：**默认 50 MHz**；若同一流程可零成本再跑 100 MHz，附一次结果（不要求 WNS ≥ 0）。

## 验收（逐条贴真实 rc/输出）

1. `vivado.tcl` 端到端 **rc=0**，`*.bit` 存在（大小与生成时间），`write_checkpoint` 产物在。
2. **时序**（routed）：50 MHz `WNS ≥ 0` 且**余量 ≥ 0.5 ns**（带 shell 后与无 shell 的 +0.147 不同，如实报）；给 TNS / failing endpoints / 最坏路径起止点。
3. **DRC**：`report_drc` 无 critical（bitstream 生成前置）；bitstream 生成日志有 `write_bitstream Complete`。
4. **资源**：LUT/FF/BRAM/DSP 与 `m19-fpga-001` 基线（当前 RTL 为 LUT 70,961 / FF 37,171 / BRAM 68 / DSP 38）对比，shell（IBUFDS/MMCM/BUFG + 复位同步）新增应 < 1% LUT；超出须解释。
5. **可达 FAIL ≥2 路**（注入→红→`cp`+md5 还原→回绿）：
   - 把 XDC 时钟周期改到明显不可达（如 2.5 ns）⇒ WNS 红且 bitstream 仍能生成（证明判据可观测）
   - 把 `MMCME2_ADV` 的 `CLKFBOUT_MULT_F`/`CLKOUT0_DIVIDE_F` 改到 VCO 范围外（或把时钟引脚改成非法引脚）⇒ 实现/DRC 报错
6. **确定性**：同一输入连跑两次，WNS 差 < 0.5 ns、资源完全相同；两次 bitstream 的 md5 是否相同如实记录（不强制）。
7. 文件落点只在 `fpga/` 与本任务书；**不改** chipyard 补丁、`spec/`、契约、`Makefile`；不升版本号；**不接板、不烧录**。
8. `check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` 真实 rc=0。

## 约束

- 独立 `git worktree`（分支 `m19-fpga-002`）；**不提交 git**。
- Vivado 只在节点（`server207`/`server208`）执行，主控机无 Vivado；仓库修改只在主控机；载荷与节点目录按 §5c 处理，节点 `~/m19/<payload>/<freq>/` 用完即清。
- 复用参考代码必须保留 MIT 版权头，并在 `fpga/genesys2/NOTICE` 与 `fpga/README.md` 注明来源与复用范围。
- 引脚/器件常量**只能来自参考或板卡手册**，不得凭记忆写；不确定的（如 LED 引脚）宁可不接。
- 完成区 ≤30 行，不写具体 `.work/**` 路径。
