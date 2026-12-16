// Board-build synthesis stubs for the two DPI-only simulation bridges.
// (Originally introduced for the FPGA payload; kept here so the FPGA payload is
// self-contained.)
//
// chipyard's WumingTile and WuqingTile instantiate WumingLoadMem (host-side
// +loadmem ELF streamer) and WumingSemi (DPI semihosting responder).  Their
// firtool wrappers
// contain the real TileLink logic (synthesizable), but each calls a DPI-C black
// box (WumingLoadMemBlackBox / WumingSemiBlackBox) that has no hardware
// equivalent.  Vivado cannot synthesize DPI-C imports, so this file supplies
// pin-compatible, purely combinational stubs for the black boxes only; the
// wrappers themselves are synthesized unchanged.
//
// This replaced the old MEM_BASE/BOOTROM/HMON parameter set with
// the flattened window table (`N_LOAD` + 4 x {BASE,SIZE,ENTRY}, `N_RO` + 8 x
// {BASE,SIZE}, PA pair); the stub must carry exactly the parameter names the
// generated `WumingLoadMem.sv` overrides, or `synth_design` aborts.
//
// LoadMem stub: never issues a TileLink request and reports done=1 at once, so
// the tile's `initDone` releases the core out of reset (the FPGA flow loads
// memory through its own boot path, not through the Verilator loader).
// Semi blackbox: HOST_MODE != 0 (Kaiwu-Tiny) keeps the inert stub, because the
// board forwards the semihosting trap through hmon firmware's tohost client
// (`sdd/spec/Kaiwu` section 6.4) answered by the TSI host.  HOST_MODE == 0
// (Kaiwu-Vast, `semiHostDirect`) is the board semihosting engine: the core
// lifts `trap cfx_hmon, 0x3FFxx` (rd16 service, rb16 argument, rd8 return)
// into the sSemi state, and this engine relays each request through a 5-word
// mailbox in the hmon mode SRAM (`base + 0x1800`) over its TileLink client:
//   +0x00 REQ = {0x53454d49, seq}   +0x08 OP   +0x10 ARG
//   +0x18 RESULT (host)             +0x20 ACK = REQ (host)
// The TSI host (`hdl/host`) polls the mailbox, serves the console/exit
// services and writes RESULT+ACK.  This mailbox is implementation-layer only:
// guest code still uses the contract-semihosting ABI and never sees it.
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
  generate
    if (HOST_MODE != 0) begin : g_tiny_stub
      assign resp_valid = 1'b0;
      assign resp_value = 64'h0;
      assign mem_valid  = 1'b0;
      assign mem_addr   = 64'h0;
      assign mem_write  = 1'b0;
      assign mem_wdata  = 64'h0;
    end else begin : g_vast_tsi
      localparam [63:0] SEMI_BASE = 64'h0000_0fff_0000_1800;
      localparam [63:0] OFF_REQ   = 64'h00;
      localparam [63:0] OFF_OP    = 64'h08;
      localparam [63:0] OFF_ARG   = 64'h10;
      localparam [63:0] OFF_RES   = 64'h18;
      localparam [63:0] OFF_ACK   = 64'h20;
      localparam [31:0] REQ_MAGIC = 32'h5345_4d49;
      localparam [12:0] POLL_GAP  = 13'd4096;

      function [63:0] bswap64;
        input [63:0] x;
        begin
          bswap64 = {x[7:0], x[15:8], x[23:16], x[31:24],
                     x[39:32], x[47:40], x[55:48], x[63:56]};
        end
      endfunction

      localparam [4:0] S_INIT_REQ_ISSUE = 5'd0;
      localparam [4:0] S_INIT_REQ_WAIT  = 5'd1;
      localparam [4:0] S_INIT_ACK_ISSUE = 5'd2;
      localparam [4:0] S_INIT_ACK_WAIT  = 5'd3;
      localparam [4:0] S_IDLE           = 5'd4;
      localparam [4:0] S_WR_OP_ISSUE    = 5'd5;
      localparam [4:0] S_WR_OP_WAIT     = 5'd6;
      localparam [4:0] S_WR_ARG_ISSUE   = 5'd7;
      localparam [4:0] S_WR_ARG_WAIT    = 5'd8;
      localparam [4:0] S_WR_REQ_ISSUE   = 5'd9;
      localparam [4:0] S_WR_REQ_WAIT    = 5'd10;
      localparam [4:0] S_RD_ACK_ISSUE   = 5'd11;
      localparam [4:0] S_RD_ACK_WAIT    = 5'd12;
      localparam [4:0] S_POLL_GAP       = 5'd13;
      localparam [4:0] S_RD_RES_ISSUE   = 5'd14;
      localparam [4:0] S_RD_RES_WAIT    = 5'd15;
      localparam [4:0] S_CLR_REQ_ISSUE  = 5'd16;
      localparam [4:0] S_CLR_REQ_WAIT   = 5'd17;
      localparam [4:0] S_CLR_ACK_ISSUE  = 5'd18;
      localparam [4:0] S_CLR_ACK_WAIT   = 5'd19;
      localparam [4:0] S_DONE           = 5'd20;

      reg [4:0]  state = S_INIT_REQ_ISSUE;
      reg [31:0] seq = 32'd0;
      reg [12:0] gap_cnt = 13'd0;
      reg [63:0] op_lat = 64'd0;
      reg [63:0] arg_lat = 64'd0;
      reg [63:0] tag_lat = 64'd0;
      reg [63:0] result_lat = 64'd0;
      reg        resp_valid_r = 1'b0;
      reg [63:0] resp_value_r = 64'd0;
      reg        mem_valid_r = 1'b0;
      reg [63:0] mem_addr_r = 64'd0;
      reg        mem_write_r = 1'b0;
      reg [63:0] mem_wdata_r = 64'd0;

      assign resp_valid = resp_valid_r;
      assign resp_value = resp_value_r;
      assign mem_valid  = mem_valid_r;
      assign mem_addr   = mem_addr_r;
      assign mem_write  = mem_write_r;
      assign mem_wdata  = mem_wdata_r;

      wire [31:0] next_seq = (seq == 32'hffff_ffff) ? 32'd1 : (seq + 32'd1);

      always @(posedge clock) begin
        if (reset) begin
          state        <= S_INIT_REQ_ISSUE;
          seq          <= 32'd0;
          gap_cnt      <= 13'd0;
          op_lat       <= 64'd0;
          arg_lat      <= 64'd0;
          tag_lat      <= 64'd0;
          result_lat   <= 64'd0;
          resp_valid_r <= 1'b0;
          resp_value_r <= 64'd0;
          mem_valid_r  <= 1'b1;
          mem_addr_r   <= SEMI_BASE + OFF_REQ;
          mem_write_r  <= 1'b1;
          mem_wdata_r  <= 64'd0;
        end else begin
          case (state)
            S_INIT_REQ_ISSUE: begin
              if (mem_taken) begin
                mem_valid_r <= 1'b0;
                state       <= S_INIT_REQ_WAIT;
              end
            end
            S_INIT_REQ_WAIT: begin
              if (mem_fire) begin
                mem_addr_r  <= SEMI_BASE + OFF_ACK;
                mem_write_r <= 1'b1;
                mem_wdata_r <= 64'd0;
                mem_valid_r <= 1'b1;
                state       <= S_INIT_ACK_ISSUE;
              end
            end
            S_INIT_ACK_ISSUE: begin
              if (mem_taken) begin
                mem_valid_r <= 1'b0;
                state       <= S_INIT_ACK_WAIT;
              end
            end
            S_INIT_ACK_WAIT: begin
              if (mem_fire) begin
                state <= S_IDLE;
              end
            end
            S_IDLE: begin
              if (req_valid && !resp_valid_r) begin
                op_lat       <= {56'd0, req_op};
                arg_lat      <= req_arg;
                seq          <= next_seq;
                tag_lat      <= {REQ_MAGIC, next_seq};
                mem_addr_r   <= SEMI_BASE + OFF_OP;
                mem_write_r  <= 1'b1;
                mem_wdata_r  <= bswap64({56'd0, req_op});
                mem_valid_r  <= 1'b1;
                state        <= S_WR_OP_ISSUE;
              end
            end
            S_WR_OP_ISSUE: begin
              if (mem_taken) begin
                mem_valid_r <= 1'b0;
                state       <= S_WR_OP_WAIT;
              end
            end
            S_WR_OP_WAIT: begin
              if (mem_fire) begin
                mem_addr_r  <= SEMI_BASE + OFF_ARG;
                mem_write_r <= 1'b1;
                mem_wdata_r <= bswap64(arg_lat);
                mem_valid_r <= 1'b1;
                state       <= S_WR_ARG_ISSUE;
              end
            end
            S_WR_ARG_ISSUE: begin
              if (mem_taken) begin
                mem_valid_r <= 1'b0;
                state       <= S_WR_ARG_WAIT;
              end
            end
            S_WR_ARG_WAIT: begin
              if (mem_fire) begin
                mem_addr_r  <= SEMI_BASE + OFF_REQ;
                mem_write_r <= 1'b1;
                mem_wdata_r <= bswap64(tag_lat);
                mem_valid_r <= 1'b1;
                state       <= S_WR_REQ_ISSUE;
              end
            end
            S_WR_REQ_ISSUE: begin
              if (mem_taken) begin
                mem_valid_r <= 1'b0;
                state       <= S_WR_REQ_WAIT;
              end
            end
            S_WR_REQ_WAIT: begin
              if (mem_fire) begin
                mem_addr_r  <= SEMI_BASE + OFF_ACK;
                mem_write_r <= 1'b0;
                mem_wdata_r <= 64'd0;
                mem_valid_r <= 1'b1;
                state       <= S_RD_ACK_ISSUE;
              end
            end
            S_RD_ACK_ISSUE: begin
              if (mem_taken) begin
                mem_valid_r <= 1'b0;
                state       <= S_RD_ACK_WAIT;
              end
            end
            S_RD_ACK_WAIT: begin
              if (mem_fire) begin
                if (mem_rdata == tag_lat) begin
                  mem_addr_r  <= SEMI_BASE + OFF_RES;
                  mem_write_r <= 1'b0;
                  mem_wdata_r <= 64'd0;
                  mem_valid_r <= 1'b1;
                  state       <= S_RD_RES_ISSUE;
                end else begin
                  gap_cnt <= POLL_GAP - 13'd1;
                  state   <= S_POLL_GAP;
                end
              end
            end
            S_POLL_GAP: begin
              if (gap_cnt == 13'd0) begin
                mem_addr_r  <= SEMI_BASE + OFF_ACK;
                mem_write_r <= 1'b0;
                mem_wdata_r <= 64'd0;
                mem_valid_r <= 1'b1;
                state       <= S_RD_ACK_ISSUE;
              end else begin
                gap_cnt <= gap_cnt - 13'd1;
              end
            end
            S_RD_RES_ISSUE: begin
              if (mem_taken) begin
                mem_valid_r <= 1'b0;
                state       <= S_RD_RES_WAIT;
              end
            end
            S_RD_RES_WAIT: begin
              if (mem_fire) begin
                result_lat  <= mem_rdata;
                mem_addr_r  <= SEMI_BASE + OFF_REQ;
                mem_write_r <= 1'b1;
                mem_wdata_r <= 64'd0;
                mem_valid_r <= 1'b1;
                state       <= S_CLR_REQ_ISSUE;
              end
            end
            S_CLR_REQ_ISSUE: begin
              if (mem_taken) begin
                mem_valid_r <= 1'b0;
                state       <= S_CLR_REQ_WAIT;
              end
            end
            S_CLR_REQ_WAIT: begin
              if (mem_fire) begin
                mem_addr_r  <= SEMI_BASE + OFF_ACK;
                mem_write_r <= 1'b1;
                mem_wdata_r <= 64'd0;
                mem_valid_r <= 1'b1;
                state       <= S_CLR_ACK_ISSUE;
              end
            end
            S_CLR_ACK_ISSUE: begin
              if (mem_taken) begin
                mem_valid_r <= 1'b0;
                state       <= S_CLR_ACK_WAIT;
              end
            end
            S_CLR_ACK_WAIT: begin
              if (mem_fire) begin
                resp_value_r <= result_lat;
                resp_valid_r <= 1'b1;
                state        <= S_DONE;
              end
            end
            S_DONE: begin
              if (!req_valid) begin
                resp_valid_r <= 1'b0;
                state        <= S_IDLE;
              end
            end
            default: begin
              state        <= S_IDLE;
              resp_valid_r <= 1'b0;
              mem_valid_r  <= 1'b0;
            end
          endcase
        end
      end
    end
  endgenerate
endmodule
