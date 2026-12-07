// Board-build synthesis stubs for the two DPI-only simulation bridges.
// (Originally introduced by m21-chipyard-005; kept here so the FPGA payload is
// self-contained.)
//
// chipyard's WumingTile instantiates WumingLoadMem (host-side +loadmem ELF
// streamer) and WumingSemi (DPI semihosting responder).  Their firtool wrappers
// contain the real TileLink logic (synthesizable), but each calls a DPI-C black
// box (WumingLoadMemBlackBox / WumingSemiBlackBox) that has no hardware
// equivalent.  Vivado cannot synthesize DPI-C imports, so this file supplies
// pin-compatible, purely combinational stubs for the black boxes only; the
// wrappers themselves are synthesized unchanged.
//
// `m20-chipyard-004` replaced the old MEM_BASE/BOOTROM/HMON parameter set with
// the flattened window table (`N_LOAD` + 4 x {BASE,SIZE,ENTRY}, `N_RO` + 8 x
// {BASE,SIZE}, PA pair); the stub must carry exactly the parameter names the
// generated `WumingLoadMem.sv` overrides, or `synth_design` aborts.
//
// LoadMem stub: never issues a TileLink request and reports done=1 at once, so
// the tile's `initDone` releases the core out of reset (the FPGA flow loads
// memory through its own boot path, not through the Verilator loader).
// Semi stub: resp_valid is tied 0 and no TileLink access is issued.  Tiny no
// longer enters the core's sSemi state on the board: the semihosting `trap`
// goes through the cfx_hmon vector and the firmware forwards it over
// tohost/fromhost (spec/Kaiwu-测试机运行环境.md section 6.4), answered by the
// TSI host.  The simulation-only mailbox responder (m19-chipyard-030) is stubbed
// here and never sees a request, so there is no DPI drain to wait for.
// LoadMem stub: no TileLink request, done=1 at once, simulation-only.

module WumingLoadMemBlackBox #(
    parameter [63:0] N_LOAD = 64'h0,
    parameter [63:0] N_RO = 64'h0,
    parameter [63:0] PA_BASE = 64'h0,
    parameter [63:0] PA_SIZE = 64'h0,
    parameter [63:0] LOAD0_BASE = 64'h0,
    parameter [63:0] LOAD0_SIZE = 64'h0,
    parameter [63:0] LOAD0_ENTRY = 64'h0,
    parameter [63:0] LOAD1_BASE = 64'h0,
    parameter [63:0] LOAD1_SIZE = 64'h0,
    parameter [63:0] LOAD1_ENTRY = 64'h0,
    parameter [63:0] LOAD2_BASE = 64'h0,
    parameter [63:0] LOAD2_SIZE = 64'h0,
    parameter [63:0] LOAD2_ENTRY = 64'h0,
    parameter [63:0] LOAD3_BASE = 64'h0,
    parameter [63:0] LOAD3_SIZE = 64'h0,
    parameter [63:0] LOAD3_ENTRY = 64'h0,
    parameter [63:0] RO0_BASE = 64'h0,
    parameter [63:0] RO0_SIZE = 64'h0,
    parameter [63:0] RO1_BASE = 64'h0,
    parameter [63:0] RO1_SIZE = 64'h0,
    parameter [63:0] RO2_BASE = 64'h0,
    parameter [63:0] RO2_SIZE = 64'h0,
    parameter [63:0] RO3_BASE = 64'h0,
    parameter [63:0] RO3_SIZE = 64'h0,
    parameter [63:0] RO4_BASE = 64'h0,
    parameter [63:0] RO4_SIZE = 64'h0,
    parameter [63:0] RO5_BASE = 64'h0,
    parameter [63:0] RO5_SIZE = 64'h0,
    parameter [63:0] RO6_BASE = 64'h0,
    parameter [63:0] RO6_SIZE = 64'h0,
    parameter [63:0] RO7_BASE = 64'h0,
    parameter [63:0] RO7_SIZE = 64'h0
) (
    input             clock,
    input             reset,
    output            valid,
    output            is_read,
    output     [63:0] addr,
    output     [63:0] data,
    output     [7:0]  mask,
    output            done,
    input             fire,
    input      [63:0] rdata
);
  assign valid   = 1'b0;
  assign is_read = 1'b0;
  assign addr    = 64'h0;
  assign data    = 64'h0;
  assign mask    = 8'h0;
  assign done    = 1'b1;
endmodule

module WumingSemiBlackBox #(
    parameter [63:0] MEM_BASE = 64'h0,
    parameter [63:0] MEM_SIZE = 64'h0,
    parameter [63:0] TOHOST   = 64'h0,
    parameter [63:0] FROMHOST = 64'h0,
    parameter integer HOST_MODE = 0,
    parameter integer POLL_INTERVAL = 8
) (
    input             clock,
    input             reset,
    input      [63:0] cycle,
    input             req_valid,
    input      [7:0]  req_op,
    input      [63:0] req_arg,
    input      [5:0]  req_ret,
    input      [63:0] req_pc,
    input      [63:0] req_cycle,
    output            resp_valid,
    output     [63:0] resp_value,
    output            mem_valid,
    output     [63:0] mem_addr,
    output            mem_write,
    output     [63:0] mem_wdata,
    input             mem_taken,
    input             mem_fire,
    input      [63:0] mem_rdata
);
  assign resp_valid = 1'b0;
  assign resp_value = 64'h0;
  assign mem_valid  = 1'b0;
  assign mem_addr   = 64'h0;
  assign mem_write  = 1'b0;
  assign mem_wdata  = 64'h0;
endmodule
