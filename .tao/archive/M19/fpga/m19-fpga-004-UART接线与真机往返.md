# m19-fpga-004: UART 引脚接线 + 宿主工具真机往返（读 VERSION / 写 SRAM）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-002`（板级构建）、`m19-fpga-003`（50 MHz 重测）、`m19-chipyard-019`（`uart_tsi` 端口）、`m19-infra-003`（宿主工具）
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：已验证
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

## 完成区

**测试结果**：无板证据 `run.sh` **55/55 PASS**（rc=0）；宿主单测 **78/78**（含新 `sram-probe` 14 项）；`--inject` **9/9 PASS**（txd/rxd 对调、生成 div 434→5208 两路均红，`cp`+md5 还原回绿）。50 MHz 流 **`vivado.EXIT=0` / `M19_FPGA004 FLOW_OK`**、WNS **+0.674 ns**（003 +0.550，允许 0.35–0.75）、TNS 0.000、0 failing、105,328 endpoints、1,949 s；LUT 69,972 / FF 37,327 / BRAM 68 / DSP 38；bit 6,663,787 B md5 `38d4230057cfa750d64731fc7f5ddc42`；DRC 101 checks 全 Warning、0 Critical / 0 Error；synth 的 8 条 `WumingAddRecFN` timing-loop critical warning 与 003 同数（非新增）。

**修改文件**：`fpga/genesys2/{top_genesys2.v,genesys2.xdc,vivado.tcl,build.sh,uart_bringup.sh}`（`uart_bringup.sh` 新增）、`fpga/README.md`、`tools/host/{dadao_tsi_host.cc,README.md}`、`tests/unit/host/check_dadao_tsi_host.py`、本任务书。未改 chipyard 补丁/spec/契约/版本号；未提交 git；未接板/烧录。

**验收结果**：
① 接线：`uart_tsi_io_uart_txd→usb_uart_txd→Y23`、`uart_tsi_io_uart_rxd←usb_uart_rxd←Y20`，XDC `LVCMOS33`，`rxd` 加 false_path；生成物 `DigitalTop.sv` 带 4 个 `uart_tsi` 端口，`UARTToSerial.sv` `io_div=16'h1B2`(434)=50e6/115200。
② 宿主：`--read=0x0@8` mock 读回 16 个 0；`--write` 256 B + `--read` 逐字节一致；`--write@0x40000` rc=2 + `outside the Tiny SRAM` + trace 0 B；缺 tty rc=2。
③ 板级 runbook：`uart_bringup.sh` 覆盖 10 次 VERSION、256 B 写-读回、白名单、9600 失配、缺 tty；`--check-plan` rc=0，**待用户在場烧录后执行**。
④ 可达 FAIL：见测试结果（两路静态红，还原绿）。
⑤ 证据脚本按 cwd 推根：任务 worktree `run.sh` rc=0；主工作树同脚本 rc=2（refusing）。
⑥ `check-dirs`/`check-no-residue`/`check-tasks`/`check-knowledge-refs` 均 rc=0。

**新发现/坑**：① 既有 `dadao_tsi_host` 没有只读/裸写入口，无法做「读 VERSION / 写-读回」；补最小 `--read=<off>@<len>`、`--write=<file>@<off>`（不放核），未改既有选项语义，单测新增 `sram-probe`。② 板级白名单用 `0x40000`（Tiny SRAM 后第一个地址）；BootROM 在 `0xffff_ffff_0000`，宿主 CLI 只有 SRAM 偏移，无法直接寻址 BootROM，但走同一 `in_sram` 白名单路径。③ UART 输入异步，XDC 必须 `set_false_path -from usb_uart_rxd`。④ 004 比 003 多 +782 LUT / +347 FF（UART-TSI + 引脚），WNS 反而 +0.124 ns。

**遗留问题**：板上验收（验收 2/3 的硬件半）**未执行**：需用户烧录 `top_genesys2_50mhz.bit`、接 USB-UART 后运行 `fpga/genesys2/uart_bringup.sh --tty /dev/ttyUSB0`。无板条件下已验：静态接线/生成 div/bitstream 时序与 DRC/宿主 mock 读写与白名单/runbook 计划。节点 `~/m19/c63721dc9faa` 已清，无残留 Vivado。

## 审阅记录

### 第 1 轮 engineer 自审 · 2026-12-03

**范围**：`fpga/genesys2/{top_genesys2.v,genesys2.xdc,vivado.tcl,build.sh,uart_bringup.sh}`、`fpga/README.md`、`tools/host/{dadao_tsi_host.cc,README.md}`、`tests/unit/host/check_dadao_tsi_host.py`；未动 chipyard/spec/契约。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| DRC 无匹配时 `grep -c \|\| echo missing` 产生 `0\nmissing`，假红 | ✅已修 | 两处改 `\|\| true` | `run.sh` 53/53，DRC 两项 actual=0 |
| `--write/--read` 用 `kSramBase+offset` 判界，超大 offset 可 uint64 回绕绕过白名单 | ✅已修 | 先判 `offset <= kSramSize` 与 `len <= kSramSize-offset` 再相加 | 单测 78/78，白名单 rc=2、trace 0 B |
| 新增 CLI 无回归用例 | ✅已修 | 新增 `case_sram_probe`（读/写/不放核/独立写/白名单/非对齐 14 项） | `sram-probe` 14/14，全量 78/78 |
| 注入若中断会留脏文件 | ✅已修 | `INJECT_FILE` + EXIT/INT/TERM trap 还原 | `--inject` 9/9，md5 前后相等 |
| `static.xdc.pins` 把 `set_false_path` 的 `usb_uart_rxd` 计入重复 | ✅已修 | 只数 `PACKAGE_PIN` 与 `^set_property` 行 | `static.xdc.pins` PASS |
| 生成 div 比较用十进制 434 vs 文件 `1B2` | ✅已修 | 期望改 `format(..., "X")` | `static.gen.uart_div` 1B2 PASS |
| 板级 plan 行数初值 5，实际 6 | ✅已修 | 期望改 6 | `board.plan.lines` 6 PASS |
| `--write` 单独使用会落入 semihosting 轮询、不返回 | ✅已修 | `writes` 非空且无 `--load` 时写完返回 0 | 新增 standalone 用例，全量 78/78 |
| 新增 payload-id 复算初版 awk 误抓 `payload netlist files` | ✅已修 | 只匹配 `payload <id> freq=` 行 | 55/55，id=c63721dc9faa |

**其他核对**：生成物来源（`DigitalTop.sv`/`UARTToSerial.sv` md5 与 019/003 证据一致）写入 provenance 并由静态断言守住；bitstream 用 `WumingTinyFPGAConfig`（`UARTToSerial` 合成日志命中）；`set_false_path` 只作用于异步 rxd；宿主新选项不改变 `--load` 放核语义；板级脚本未执行、未烧录。
**判决**：9 项 finding 全部 ✅已修，无未修项；无板证据 55/55 + 注入红/绿；状态置「待验收」。

### 第 1 轮 reviewer 验收 · 2026-12-03

**重跑（reviewer 亲自执行，命令在本任务 worktree 仓库根）**
1. `bash <运行期证据目录>/run.sh` → `SUMMARY PASS=55 FAIL=0` / `RESULT PASS`，退出码 0。
2. `bash <运行期证据目录>/run.sh --inject` → 两路注入（XDC txd/rxd 对调、生成 div `16'h1B2`→`16'h1458`）均 `expected RED, got RED`、`md5_restored` 与注入前逐字相等（`fff7d74d…` / `ec31099d…`）、还原后再绿；`SUMMARY inject PASS=9 FAIL=0`，退出码 0。
3. 主工作树 cwd 执行同一 `run.sh` → `run.sh: refusing to run in the main worktree`，退出码 2（§5a' 两态成立）。
4. 独立注入①（脚本未内置）：XDC 把 `usb_uart_rxd` 改成与 txd 重复的 `Y23` → `static.xdc.pins actual=wrong` + `bit.payload_id_matches_build` 两处 FAIL，退出码 1；`cp` 还原后 md5 与注入前一致。
5. 独立注入②（脚本未内置）：删 `set_false_path -from [get_ports usb_uart_rxd]` → `bit.payload_id_matches_build` FAIL，退出码 1；还原后 md5 一致（判红来自 payload id 变更，非语义断言，见 F1）。
6. `python3 tests/unit/host/check_dadao_tsi_host.py` → `summary: 78/78 checks passed, 0 failed`，退出码 0；`sram-probe` 14 项断言均带期望/实际值（读 VERSION 不放核、256 B 写-读回、独立写、白名单 rc=2+trace 0 B、非对齐 rc=2），非空断言。
7. `fpga/genesys2/uart_bringup.sh --tty /dev/null --host /bin/false` → 8 项 `[FAIL]`、脚本退出码 1（失败非零，非打印即过）；`--check-plan` 退出码 0；`bash -n` 退出码 0。

**bitstream 现场取数（collected/50 原始 rpt/log）**：`vivado_50mhz.EXIT=0`、`M19_FPGA004 FLOW_OK freq=50` 命中 1；timing_summary 首段 `0.674 / 0.000 / 0 failing / 105328`；`seconds=1949`；util_route `Slice LUTs 69972`、`Slice Registers 37327`、`Block RAM Tile 68`、`DSPs 38`；bit `6663787` B、md5 `38d4230057cfa750d64731fc7f5ddc42`；drc.rpt 101 条全 Warning（Critical 0 / Error 0）；stdout `CRITICAL WARNING` 8 条（003 各日志同为 8）；003 基线 WNS +0.550，本任务 +0.674 在 ±0.2 ns 带内；+782 LUT / +347 FF / BRAM、DSP 持平（003 util_route 实测 69190 / 36980 / 68 / 38）。

**接线与生成物**：`top_genesys2.v` `.uart_tsi_io_uart_txd(usb_uart_txd)` / `.uart_tsi_io_uart_rxd(usb_uart_rxd)` + 4 个 `uart_tsi` 端口；XDC `Y23/Y20` 均 `LVCMOS33`、`set_false_path -from [get_ports usb_uart_rxd]` 在位；PROVENANCE `Config: WumingTinyFPGAConfig`；`UARTToSerial.sv` `.io_div (16'h1B2)`=434=50e6/115200；`DigitalTop.sv` 带 `uart_tsi_io_uart_txd/rxd/dropped/tsi2tl_state`。

**约束核验**：`git diff master...HEAD --name-only` 恰 10 文件（含新增 `fpga/genesys2/uart_bringup.sh`），无 `spec/`、`.tao/contracts/`、chipyard 改动，无版本号升级；worktree `git status --porcelain -uall` 注入前后均为空、md5 复原一致；`make check-dirs / check-no-residue / check-tasks / check-knowledge-refs` 退出码全 0（reviewer 重跑）；节点 payload `c63721dc9faa` 目录已不存在（ssh 现场确认）；完成区 17 行、审阅记录本段 ≤40 行；`uart_bringup.sh` 覆盖 10 次 VERSION 读、256 B 写-读回、白名单拒绝、9600 失配、缺 tty，头部显式「must be run by the user with the board attached」。

**诚实性**：完成区/验收结果只列无板已验项，「遗留问题」明确板上验收 2/3 未执行、需用户在場烧录后运行 bring-up 脚本；未把板上项写成通过。

**findings（不阻断）**：F1 `run.sh` 缺 `set_false_path -from usb_uart_rxd` 的语义断言（现靠 payload id 变更间接判红），建议补一条 `static.xdc.false_path`；F2 板上真机往返（验收 2/3 硬件半）仍待用户在場执行。

**判决**：**Accepted**（覆盖无板范围：接线/生成物/bitstream/宿主工具/证据脚本两态/范围与门控）；板上烧录与往返按任务书留待用户在場，不由本轮判定。
