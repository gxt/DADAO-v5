# fpga - Genesys2 board build

Board-level build for running the chipyard `WumingTinyConfig` RTL on a Digilent
Genesys2 (`XC7K325T-2FFG900C`).  This directory contains only the board shell:
pin/clock constraints, the clock/reset wrapper, the non-project Vivado flow and
the programming script.  It does not contain the CPU RTL.

Current scope (m19-fpga-003): build a bitstream and verify timing/DRC on the
post-`m19-chipyard-018` RTL.  No board is attached, nothing is programmed, and
the UART/TSI pins are still reserved (wiring is `m19-fpga-004`).

## Layout

```
fpga/
  README.md                 this file
  genesys2/
    Makefile.inc            board/part/flash constants (from vivado-risc-v)
    genesys2.xdc            pin, clock and reserved-UART constraints
    top_genesys2.v          IBUFDS + MMCME2_ADV + BUFG + reset sync + DigitalTop
    dpi_stubs.sv            synthesis stubs for the two DPI-C sim bridges
    vivado.tcl              non-project synth/opt/place/route/bitstream flow
    run_flow.sh             node-side Vivado entry point
    build.sh                host-side payload packer / node dispatcher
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
| `usb_uart_txd` | Y23 | LVCMOS33 | reserved, **not connected** |
| `usb_uart_rxd` | Y20 | LVCMOS33 | reserved, **not connected** |

The USB-UART lines stay commented in `genesys2.xdc`; an XDC property on a
non-existent top-level port is a Vivado error, and this build deliberately does
not bring UART out of `DigitalTop`.

## Build

The RTL payload is produced in a task-private chipyard tree (Process-07 §5c),
never in the shared source tree:

```sh
tools/infra/private_source.sh chipyard m19-fpga-002
# in that private tree:
make verilog CONFIG=WumingTinyConfig
```

Then, from the repository root:

```sh
fpga/genesys2/build.sh \
  --gen-dir <private-chipyard>/sims/verilator/generated-src/\
chipyard.harness.TestHarness.WumingTinyConfig/gen-collateral \
  --freq 50 --node server207 --threads 32
```

`build.sh` copies the synthesizable gen-collateral subset, the wrapper, XDC,
DPI stubs and flow scripts into a staging payload, writes `payload.manifest`
(md5 per file), ships it to `~/m19/<payload-id>/<freq>/` on the node, verifies
the checksums there, runs Vivado, retrieves `out/` and `logs/`, and removes the
node directory.  Nothing is written into the node's git repository.

Placement defaults to `AltSpreadLogic_high` and routing to `Explore`, the same
values in `vivado.tcl`, `run_flow.sh` and `build.sh`.  Both defaults are
measured, not guessed: in the `m19-chipyard-018` payload, 100 MHz with the
plain `place_design -directive Default` leaves **262 node overlaps**
(high-fanout reset-synchronizer and register-file nets) after 5 h 14 m and
`route_design` aborts, while `AltSpreadLogic_high` places legally and routes to
WNS -7.702 ns; at 50 MHz (this board build) it is also the best of the three
measured directives.  Override with `--place-dir` / `--route-dir` if needed.

50 MHz, routed, 104,369 endpoints, shell included, after `m19-chipyard-018`:

- `Default` / `Default` - WNS +0.032, TNS 0.000, 0 failing
- `Explore` / `Explore` - WNS +0.138, TNS 0.000, 0 failing
- `AltSpreadLogic_high` / `Explore` - WNS **+0.550**, TNS 0.000, 0 failing

The +0.550 ns margin clears the 0.5 ns target by 0.05 ns.  The worst path is
the writeback producer mux (`qBeat_7_reg[0] -> wbRaData_reg[4]/D`, 19.078 ns,
79% route), which is what `m19-chipyard-020` is meant to shorten.

Outputs: `top_genesys2_<freq>mhz.bit`, `routed.dcp`, `synth.dcp`,
`util_*.rpt`, `timing_summary.rpt`, `worst_paths.rpt`, `drc.rpt`,
`clock_networks.rpt`.

## Programming (not executed by this task)

```sh
vivado -mode batch -source fpga/genesys2/program.tcl \
       -tclargs out/top_genesys2_50mhz.bit
```

This requires a board, a JTAG cable and the user present.  The bitstream is
volatile (JTAG); SPI flash programming is intentionally not scripted here.

## Known pitfalls

- The two chipyard DPI-C bridges (`WumingLoadMem`, `WumingSemi`) are
  simulation-only black boxes; `dpi_stubs.sv` replaces the black boxes, while
  their firtool wrappers are synthesised unchanged.  The stub parameter list
  must track the generated wrapper, or `synth_design` aborts.
- **On-board semihosting must use the `tohost` channel, not the DPI path.**
  `dpi_stubs.sv` ties `WumingSemi.resp_valid` to 0, but `WumingCore` cannot
  leave its semihosting state (`sSemi`) without `io_semi_resp_valid`, so a
  DPI/host-style semihosting request **deadlocks on the FPGA**.  The board
  path is the `tohost`/`fromhost` polling channel in
  `spec/Kaiwu-测试机运行环境.md` §6.4, brought up by `m19-chipyard-019`
  (TSI port), `fpga-004` (pin/wiring) and `fpga-005` (tohost result path).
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
- The top-level `DigitalTop` outputs have no board pins in this build.  The
  outputs are marked `KEEP` and the `DigitalTop` instance is `DONT_TOUCH`;
  without both, `opt_design` removes the entire core (synthesis still reports
  ~73k LUTs, routed utilization then shows 0).  When the UART/TSI task brings
  real pins out, the tie-off/dont-touch workaround can be revisited.
- This directory must not acquire a version number or a board pin that is not
  in the reference XDC / board manual.  Unknown pins (for example LEDs) are
  left unconnected.
