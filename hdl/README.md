# hdl — 平台 RTL、板级与主机前端

`hdl/` 是硬件描述层：chipyard 参考平台（补丁树 + 子模块快照）、板级外壳、
主机前端，以及随平台走的探针/生成器/判据。

## Layout

```
hdl/
  README.md                 this file
  chipyard/                 chipyard reference platform (patches/ + series, submodules/, README/changelog)
  tools/
    chipyard/               per-feature probe carriers, generators and checkers
    lib/chipyard_engine.py  Verilator-harness run path (module name kept)
  board-genesys2/           Genesys2 board shell (pins/clock/reset, Vivado flows, bring-up)
  fesvr/                    patched fesvr (dual-endian + DADAO ELF) host front end
```

## Genesys2 board build

Board-level build for running the chipyard `WumingTinyFPGAConfig` RTL on a
Digilent Genesys2 (`XC7K325T-2FFG900C`).  `board-genesys2/` contains only the
board shell: pin/clock constraints, the clock/reset wrapper, the non-project
Vivado flow and the programming script.  It does not contain the CPU RTL.

Current scope: wire the chipyard TSI-over-UART port to the board
USB-UART pins, build the 50 MHz `WumingTinyFPGAConfig` bitstream, and provide
the user-present board bring-up checks.  Nothing is programmed by this task:
`uart_bringup.sh` is run by the user after programming.

### Board shell layout

```
board-genesys2/
  Makefile.inc            board/part/flash constants (from vivado-risc-v)
  genesys2.xdc            pin, clock and UART/TSI constraints
  top_genesys2.v          IBUFDS + MMCME2_ADV + BUFG + reset sync + Tiny DigitalTop
  top_genesys2_vast.v     clock tree + Vast DigitalTop + DDR3/MIG.
  mem_reset_control.v     MIG reset sequencer (alib of the reference board)
  mig_a.prj               MIG 7-series parameter file (reference, verbatim)
  vivado.tcl              non-project synth/opt/place/route/bitstream flow
  vivado_ddr.tcl          project flow for the DDR3 build (MIG + AXI IPs)
  run_flow.sh             node-side entry point, non-project flow
  run_flow_ddr.sh         node-side entry point, DDR3/MIG project flow
  build.sh                host-side payload packer / node dispatcher (--top/--ddr)
  uart_bringup.sh         user-present TSI-over-UART board checks
  program.tcl             open_hw_manager + program_hw_devices (not run here)
  NOTICE                  MIT source and reuse scope
```

## Clock tree

```
AD12/AD11 (200 MHz LVDS)
  -> IBUFDS
  -> MMCME2_ADV  (CLKFBOUT_MULT_F=5, DIVCLK_DIVIDE=1, VCO=1000 MHz)
  -> CLKOUT0_DIVIDE_F = 1000 / FREQ_MHZ  (50 -> 20.000, 100 -> 10.000)
  -> BUFG -> clk_core
  -> CLKOUT1_DIVIDE   = 5.000            (200 MHz, Vast DDR3 build only)
  -> BUFG -> clk_mig (MIG sys_clk_i)
```

No Block Design and no `clk_wiz` IP: the MMCM is the raw `MMCME2_ADV`
primitive, parameterised the same way as chipyard's `Series7MMCM`.  The top
parameter `FREQ_MHZ` is passed by `vivado.tcl` via `synth_design -generic`.
Default is **50 MHz**; `--freq 100` re-runs the same flow.

Reset: R19 is active low (the vivado-risc-v reference inverts it to an
active-high reset).  `reset_in = ~reset_btn_n | ~mmcm_locked` is synchronized
to `clk_core` with a 3-stage async-assert/sync-release chain.

## Pins (only values taken from the reference XDC / board manual)

| signal | pin | I/O | note |
| --- | --- | --- | --- |
| `sys_clk_p` | AD12 | LVDS | 200 MHz system oscillator |
| `sys_clk_n` | AD11 | LVDS | |
| `reset_btn_n` | R19 | LVCMOS33 | push button, active low |
| `fan_en` | W19 | LVCMOS33 | tied high |
| `usb_uart_txd` | Y23 | LVCMOS33 | `DigitalTop.uart_tsi_io_uart_txd` (TSI TX) |
| `usb_uart_rxd` | Y20 | LVCMOS33 | `DigitalTop.uart_tsi_io_uart_rxd` (TSI RX) |

The TSI-over-UART physical layer is pure RTL from testchipip
(`UARTToSerial` + `TSIToTileLink`), brought out by the
`WumingTinyFPGAConfig` DigitalTop.  The generator uses
`div = FBUS clock / initBaudRate = 50_000_000 / 115_200 = 434`
(`UARTToSerial.sv`, `16'h1B2`).  `genesys2.xdc` also marks the asynchronous
`usb_uart_rxd` as a false path; `usb_uart_txd` is driven from the core clock.

## Build

The RTL payload is produced in a task-private chipyard tree (Process-07 §5c),
never in the shared source tree:

```sh
tools/infra/private_source.sh chipyard <task-id>
# in that private tree:
make verilog CONFIG=WumingTinyFPGAConfig
```

Then, from the repository root:

```sh
hdl/board-genesys2/build.sh \
  --gen-dir <private-chipyard>/sims/verilator/generated-src/\
chipyard.harness.TestHarness.WumingTinyFPGAConfig/gen-collateral \
  --freq 50 --node server207 --threads 32
```

`build.sh` copies the synthesizable gen-collateral subset, the wrapper, XDC,
DPI stubs and flow scripts into a staging payload, writes `payload.manifest`
(md5 per file), ships it to `~/m19/<payload-id>/<freq>/` on the node, verifies
the checksums there, runs Vivado, retrieves `out/` and `logs/`, and removes the
node directory.  Nothing is written into the node's git repository.

Placement defaults to `AltSpreadLogic_high` and routing to `Explore`, the same
values in `vivado.tcl`, `run_flow.sh` and `build.sh`.  Both defaults are
measured, not guessed: in the FPGA payload, 100 MHz with the
plain `place_design -directive Default` leaves **262 node overlaps**
(high-fanout reset-synchronizer and register-file nets) after 5 h 14 m and
`route_design` aborts, while `AltSpreadLogic_high` places legally and routes to
WNS -7.702 ns; at 50 MHz (this board build) it is also the best of the three
measured directives.  Override with `--place-dir` / `--route-dir` if needed.

50 MHz, routed, 104,369 endpoints, shell included, after place-and-route:

- `Default` / `Default` - WNS +0.032, TNS 0.000, 0 failing
- `Explore` / `Explore` - WNS +0.138, TNS 0.000, 0 failing
- `AltSpreadLogic_high` / `Explore` - WNS **+0.550**, TNS 0.000, 0 failing

The +0.550 ns margin clears the 0.5 ns target by 0.05 ns.  The worst path is
the writeback producer mux (`qBeat_7_reg[0] -> wbRaData_reg[4]/D`, 19.078 ns,
79% route), which is what the split is meant to shorten.

50 MHz, routed, `WumingTinyFPGAConfig` with the UART-TSI port wired to the
board pins (same `AltSpreadLogic_high` / `Explore` flow):

- WNS **+0.674**, TNS 0.000, 0 failing, 105,328 endpoints (flow 1,949 s)
- LUT 69,972 / FF 37,327 / BRAM 68 / DSP 38
- bitstream `top_genesys2_50mhz.bit`, 6,663,787 B, md5 `38d42300…`
- DRC: 101 checks, all Warning (0 Critical / 0 Error)

Relative to the 003 (`WumingTinyConfig`) run: +782 LUT / +347 FF / same BRAM
and DSP, and +0.124 ns WNS.  This is the UART-TSI logic plus the two real UART
pins; the timing stays in the same 003 band.

Outputs: `top_genesys2_<freq>mhz.bit`, `routed.dcp`, `synth.dcp`,
`util_*.rpt`, `timing_summary.rpt`, `worst_paths.rpt`, `drc.rpt`,
`clock_networks.rpt`.

## Kaiwu-Vast board build

The Vast FPGA configuration (`WumingVastFPGAConfig`) has no debug module, no
`uart_0` and no JTAG; the wrapper is `top_genesys2_vast.v` and the top-level
port set is `sys_clk_{p,n}` / `reset_btn_n` / `fan_en` / `usb_uart_{txd,rxd}` /
`ddr3_*` (`genesys2.xdc` covers the first five; the DDR3 pins are constrained
by the MIG's own selection, see below).  PA `[0, 1 GiB)` is the AXI4 `MEM_AXI4`
port, backed on this board by DDR3.  The nine core-internal SRAMs are kept.
Both L1 caches are `GewuCache` instances of 8 ways x 128 sets x 64 B = 64 KiB
per side; `cfx5` maintenance drives both arrays (`cfx_cache_exist = 0b11`), and
the coherence root is the pass-through (`WithDadaoIncoherentCoherence`, no
system LLC).  The single FPGA configuration uses the Linux k0 BootROM image
(`bootrom.vast.linux.fpga.img`); its `hmon_k0` also dispatches the legacy cfx
board payload at `hmon + 0x2000` when that window is populated, so Linux marker
and cfx board tests share one bitstream.  The old `bootrom.vast.fpga.img` is
historical only and referenced by no configuration.

```sh
# private chipyard tree (Process-07 §5c)
make verilog CONFIG=WumingVastFPGAConfig
hdl/board-genesys2/build.sh --gen-dir <...>/WumingVastFPGAConfig/gen-collateral \
  --top top_genesys2_vast --freq 50 --ddr --node server207 \
  --out-dir <evidence>/vivado/50
```

The bitstream is `top_genesys2_vast_50mhz.bit`.  The boot image is the
`bootrom.vast.linux.fpga.hex` resource: **flat, no-index-table** layout
(power/hmon/smon flat segments, 8-byte aligned), the `VERSION`/`MAILBOX`
release poll at the hmon window, and the `power -> hmon_k0 -> smon_k0 -> kernel`
chain plus the `hmon+0x2000` legacy board-payload dispatch (`make build-bootrom`
builds it).  The ROM itself is the same `DadaoSparseBootROM`/`SparseTLROM`
path as the simulation profile; the new image is only a few KiB of nonzero
content, so the sparse ROM materialises ~512 words instead of a 64 KiB mux.

Board smoke (user present): load `tdd/unit/host/vast_smoke_app.S`'s flat
image into hmon `+0x2000`, release, then read `EXIT_BLOCK` (`+0x30`) and
`SIGNATURE` (`+0x1000`):

```sh
python3 tdd/unit/host/board_vast_smoke.py --remote <board> --board-dir <dir> \
  --bit <bitstream> --image vast_smoke_app.bin --expect-sig vast_smoke_app.sig
```

## DDR3 / MIG

`MEM_AXI4` (64-bit data, 30-bit address, 4-bit ID, `clk_core` 50 MHz) is the
`WumingVastFPGAConfig`'s PA `[0, 1 GiB)` port.  The board binds it to the
Genesys2 DDR3 through the same controller the reference Rocket design uses:

```
mem_axi4_0 --(64b @ 50 MHz)--> axi_clock_converter_0  (50 -> ui_clk 200 MHz)
           --(64b @ 200 MHz)--> axi_dwidth_converter_0 (64 -> 256 bit)
           --(256b @ ui_clk)--> mig_7series_0 S_AXI --> DDR3 pins
```

* **MIG parameters** come from `mig_a.prj`, the reference
  `board/genesys2/riscv-2021.2.tcl` PRJ copied verbatim: `MT41J256m16XX-107`,
  32-bit, 4:1 PHY, 800 MT/s (1250 ps), 200 MHz input clock, 1 GiB, AXI
  256-bit / 30-bit address / 4-bit ID, `BANK_ROW_COLUMN` mapping.  The DDR3 pin
  selection (71 pads) and the I/O standards also come from that file; the flow
  writes `ddr3_pins.xdc` for the top-level ports out of the MIG's own generated
  XDC, so no pin is transcribed by hand.
* **Clocks**: the 200 MHz board oscillator feeds the MMCM; `CLKOUT0` is the
  50 MHz core clock, `CLKOUT1` (divide 5.000) is the 200 MHz MIG `sys_clk_i`.
  `ui_clk` is the MIG's 200 MHz user clock.  The reference shell's
  `clk_wiz` 100/125 MHz outputs exist for its Ethernet/SD peripherals, which
  this machine does not have; the raw MMCM covers core + MIG.
* **Reset**: `mem_reset_control` (the reference module) releases the MIG
  `aresetn` in the `ui_clk` domain and raises `mem_ok` only after
  `init_calib_complete`.  The core/TSI reset is
  `reset_btn | ~mmcm_locked | ~mem_ok`, so nothing issues an AXI transaction
  before calibration; removing that term makes the calibration gate
  unreachable (the evidence script's injection).
* **No SmartConnect**: the reference uses a SmartConnect between the core and
  the MIG, but its interface widths are inferred from block-design
  connections, so it cannot be instantiated from RTL with a 64-bit slave and a
  256-bit master.  The two single-purpose AXI IPs do the same clock and width
  conversion with explicit parameters.  The width converter's MI side carries
  one ID, so the MIG `s_axi_*id` inputs are tied to zero (per-direction
  ordering is all a single master needs).
* **Flow**: the IPs need a Vivado **project** (`vivado_ddr.tcl`); the netlist
  input is the same `filelist.f`.  `build.sh --ddr` stages `mig_a.prj`,
  `mem_reset_control.v`, `vivado_ddr.tcl` and `run_flow_ddr.sh` and runs the
  project flow; placement/routing defaults stay `AltSpreadLogic_high` /
  `Explore`.
* **The MIG is synthesised globally, not out of context.**  An OOC MIG
  checkpoint is re-optimised at the top level and `opt_design` aborts with
  `Opt 31-67` (a LUT in the PHY's `rstdiv2_sync_r` reset synchroniser loses its
  driver).  `set_property generate_synth_checkpoint false` on the MIG `.xci`
  keeps its netlist in the top-level synthesis; the two AXI conversion IPs stay
  OOC.
* **Every AXI channel must be connected, read IDs included.**  The first
  version left `s_axi_rid`/`m_axi_rid` off both converters; writes still looked
  fine, but the first read from DDR deadlocked the whole bus (the UART TSI link
  stopped answering too).  The board DDR self-check covers both read and write
  directions; the evidence script checks the ID connections.
* **The board clock needs `CLOCK_DEDICATED_ROUTE BACKBONE`.**  With the MIG's
  CMT column fixed, the 200 MHz IBUFDS cannot share a clock region with this
  shell's MMCM and the placer stops with `Place 30-575` / "IO Clock Placer
  failed".  The flow writes that override (the reference board applies the same
  one to its `clk_wiz` input).

Board DDR self-check (no user needed; the runner re-programs up to 3 times):

```sh
python3 tdd/unit/host/board_cfx_run.py --case arch-ddr-001 \
  --remote fire --board-dir <task>-1-<date> --bit <bitstream> \
  --json-out <evidence>/board/board.json
```

`tdd/ee-vast/ddr_vast.S` runs as the delivered platform state
(`cfx_hmon`/hypv, translation off, so addresses are PAs) and checks: 1 KiB
patterns at PA 0, 1 MiB and 512 MiB; `cfx_pmem` DMA CFX->PA and PA->CFX over
0x800 B with element-by-element comparison; a DMA whose target is
`0x4000_0000` rejected at `START` with `ERROR | PA_FAULT`; and a CPU store to
the same PA raising `CFXMEM` (cause id/cause info captured by an hmon fault
handler that then `escape`s back).  `tdd/ee-vast/check_ddr_vast.py` is the
oracle for the 11 signature slots.

## Programming (not executed by this task)

```sh
vivado_lab -mode batch -source hdl/board-genesys2/program.tcl \
       -tclargs out/top_genesys2_vast_50mhz.bit
```

The bitstream is volatile (JTAG); SPI flash programming is intentionally not
scripted here.  `board_vast_smoke.py` programs and re-programs the bitstream
automatically (up to three attempts) and reports `DESYNC`/`TIMEOUT`/`PASS`.

## Board bring-up (user present)

After programming and pressing reset, connect the Genesys2 USB-UART port and
run the read/write checks (the link must be free, no `picocom`/`minicom`):

```sh
hdl/host/build.sh
hdl/board-genesys2/uart_bringup.sh --tty /dev/ttyUSB0
```

The script expects a freshly reset board and checks, in order:

1. `VERSION@0x0` read 10 times through `--transport=uart:<tty>:115200`; all
   eight bytes must be zero (initial value before any release write).
2. Write a 256-byte pattern at `0x10000` with `--write`, read it back with
   `--read`, compare byte-for-byte (`--write` does not release the core).
3. Write at `0x40000` (first address past the 256 KiB Tiny SRAM; BootROM/hmon
   are outside the same whitelist): host rc=2, explicit `outside the Tiny
   SRAM`, and the `--trace` file has zero bytes (no TSI transaction started).
4. Baud mismatch at 9600: host rc=2 with a receive timeout.
5. Missing tty: host rc=2 with an explicit open error.

`uart_bringup.sh --check-plan` validates the host binary and prints the plan
without opening a serial device; that is the only mode exercised without a
board.

## Known pitfalls

- The two chipyard DPI-C bridges (`WumingLoadMem`, `WumingSemi`) are
  simulation-only black boxes; `dpi_stubs.sv` replaces the black boxes, while
  their firtool wrappers are synthesised unchanged.  The stub parameter list
  must track the generated wrapper, or `synth_design` aborts.
- **On-board semihosting differs by profile, with the same guest ABI.**
  Tiny keeps the hmon-forwarded `tohost`/`fromhost` channel
  (`sdd/spec/Kaiwu-测试机运行环境.md` §6.4, `dpi_stubs.sv` `HOST_MODE != 0`
  stays inert).  Vast FPGA (`HOST_MODE == 0`, `semiHostDirect`) uses the
  hardware engine in `dpi_stubs.sv`: it relays the core's `sSemi` request
  through a 5-word mailbox in hmon mode SRAM (`+0x1800`) over its TileLink
  client, and the TSI host (`hdl/host`, `--semihost-vast`) answers with
  console/exit services.  The guest still executes the unified
  `trap cfx_hmon, 0x3FF00` call; the mailbox is implementation-layer only.
  A board build without the Vast engine leaves `resp_valid` at 0 and the
  core stays in `sSemi` (the host reports its idle timeout).
  `WumingLoadMem` is likewise simulation-only: its stub never issues a
  TileLink request and only releases `initDone`.
- At 100 MHz the plain `Default` placer does not converge (measured on the
  chipyard payload): it reports 262 node overlaps and `route_design` aborts
  after ~5 h.  That is why the flow default is `AltSpreadLogic_high`; do not
  "simplify" it back to `Default`.
- `make verilog` says "Nothing to be done" if `generated-src/...` already
  exists.  Remove that directory and `.classpath_cache/chipyard.jar` before a
  rebuild when the RTL/patch set changed.
- `synth_design` with the default directive can spend hours in "Start Timing
  Optimization" on this design; `build.sh`/`vivado.tcl` default to
  `runtimeoptimized`.
- The reference `top.xdc` constrains `clk_wiz_0/clk_in1`; that path does not
  exist here.  The board clock is constrained at `sys_clk_p` and the MMCM
  output clock is derived automatically.
- Apart from the UART-TSI pins, the `DigitalTop` outputs have no board pins.
  The unused outputs are marked `KEEP` and the `DigitalTop` instance is
  `DONT_TOUCH`; without both, `opt_design` removes the entire core (synthesis
  still reports ~73k LUTs, routed utilization then shows 0).  Only the real
  `usb_uart_txd`/`usb_uart_rxd` pins escape the tie-off workaround.
- This directory must not acquire a version number or a board pin that is not
  in the reference XDC / board manual.  Unknown pins (for example LEDs) are
  left unconnected.

## 烧录机约定（用户 2026-12-03）

烧录机只做「下载 bitstream + 跑板上验证」，**磁盘有限**：

1. **只传最小载荷**：`<name>.bit`、`program.tcl`、`uart_bringup.sh`、一个说明本次判据的 `README`。
   不传仓库、源码树、`.dcp`、综合/实现报告、日志。
2. **目录**：烧录机家目录固定 `~/fpga/`；每次烧录前新建子目录
   **`<任务名>-<第几次尝试>-<日期>`**，把本次载荷拷进去，从该目录执行。
3. 换 bitstream 必须新建 attempt 子目录，**不得覆盖**上一次；`bit` 与脚本的 md5 写进该子目录的 `README`。
4. 烧录/复位/上下电须用户在場；`hw_server` 地址按烧录机实际填写，不入库。

### 组装载荷（主控机侧）

```bash
TASK=<task>; ATTEMPT=1; DATE=$(date +%F)
STAGE=/tmp/opencode/$TASK/burn-$ATTEMPT        # 唯一允许的临时目录
mkdir -p "$STAGE"
cp <证据目录>/collected/50/out/top_genesys2_50mhz.bit "$STAGE"/
cp hdl/board-genesys2/program.tcl hdl/board-genesys2/uart_bringup.sh "$STAGE"/
( cd "$STAGE" && md5sum * > README.md5 && printf 'task=%s attempt=%s date=%s\n' \
    "$TASK" "$ATTEMPT" "$DATE" > README )
# 传输（示例；目标 = 烧录机）：
# ssh <burner> "mkdir -p ~/fpga/$TASK-$ATTEMPT-$DATE" && scp "$STAGE"/* <burner>:~/fpga/$TASK-$ATTEMPT-$DATE/
```

### 板级已知行为：UART 失配会「锁死」TSI 链路

`uart_bringup.sh` 的 `baud_mismatch` 一项会故意用错误波特率向板子发字节。TSI 接收路径**没有重同步**，这些乱帧会让链路卡死：此后任何事务都超时，**必须重新烧录 bitstream** 才能恢复（2026-12-03 实测：烧后跑一遍 10/10 PASS，不重烧再跑一遍 7/3 FAIL）。

- 该负例必须放在最后（脚本已如此），且跑完后**不要**继续用同一块板子做其它测试；
- 真正的负载装载（几十 KiB）在同速率下是通的（256 B 写-读回逐字节一致），但**任何一次失步都要重烧**——这条已登记为 issue。

### 烧录与重试策略（用户 2026-12-03）

- **烧录 / JTAG 重配置可远程自动执行**；只有**上下电**与**物理拔插**需要用户在場。
- **自动重烧上限 3 次**：链路验证失败 ⇒ 自动重新烧录并重跑，最多 3 次；仍失败则**停止并找用户**（电源/线缆/新 bitstream）。
- 实现：`burn_retry.sh --bit <bit> --tty /dev/ttyUSB0 [--attempts 3]`；退出码 `3` 表示「需用户介入」，不要继续重试。
- 重烧也是 `ISS-548`（TSI 失帧无法重同步）的唯一远程恢复手段。
