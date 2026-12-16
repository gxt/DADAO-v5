// Genesys2 board wrapper for the chipyard Kaiwu-Vast `DigitalTop` with DDR3.
//
// The Vast FPGA configurations (`WumingVastFPGAConfig` and
// `WuqingVastFPGAConfig`) have the AXI4 external-memory port
// (`mem_axi4_0_*`, 64-bit data, 30-bit address, 4-bit ID) that the generator
// introduced, and PA `[0, 1 GiB)` must be
// backed by the board's DDR3.  This wrapper is the board shell:
//
//   mem_axi4_0 (64b @ clk_core)
//     -> axi_clock_converter  (50 MHz -> ui_clk 200 MHz, widths unchanged)
//     -> axi_dwidth_converter (64b -> 256b, the MIG S_AXI width)
//     -> mig_7series_0 S_AXI  (MIG PRJ from the reference: MT41J256M16-107,
//                              32-bit, 4:1, 800 MT/s, 200 MHz input, 1 GiB)
//     -> DDR3 pins
//
// The reference (`vivado-risc-v board/genesys2/riscv-2021.2.tcl`) puts a
// SmartConnect between the core and the MIG.  SmartConnect derives its
// interface widths from the block-design connections, so it cannot be
// instantiated from RTL with a fixed 64-bit slave and 256-bit master; the
// two single-purpose AXI IPs above perform the same two conversions with the
// widths stated in their configuration.  The MIG parameters, the DDR3 pin
// assignment and the `mem_reset_control` sequencer are the reference's.
//
// Clock tree:
//   AD12/AD11 200 MHz LVDS -> IBUFDS -> MMCME2_ADV (VCO 1000 MHz)
//     CLKOUT0 = 1000/FREQ_MHZ -> BUFG -> clk_core   (50 MHz, the core/AXI clock)
//     CLKOUT1 = 1000/5.000    -> BUFG -> clk_mig    (200 MHz, MIG sys_clk_i)
//
// Reset:
//   reset_phys = button (active low) | MMCM unlocked      (asynchronous)
//   `mem_reset_control` raises `mem_ok` only after the MIG PLL is locked, its
//   reset counter expired and `init_calib_complete` is high.  `reset_in =
//   reset_phys | ~mem_ok` therefore keeps the core, the TSI link and the SI
//   side of the clock converter in reset until the DRAM is calibrated.
//
// Host link: `uart_tsi_io_uart_txd` drives Y23, `uart_tsi_io_uart_rxd`
// samples Y20; UARTToSerial derives `div = 50_000_000 / 115200 = 434`.
//
// DigitalTop outputs are marked KEEP and the instance DONT_TOUCH; without
// both, opt_design trims the core (see ../README.md "Known pitfalls").

`timescale 1ns / 1ps

module top_genesys2_vast #(
    // Core clock frequency in MHz.  The VCO is held at 1000 MHz so that
    // FREQ_MHZ = 50 -> CLKOUT0 divide 20.000, 100 -> 10.000.
    parameter integer FREQ_MHZ = 50
) (
    input  wire        sys_clk_p,     // AD12, 200 MHz LVDS
    input  wire        sys_clk_n,     // AD11
    input  wire        reset_btn_n,   // R19, active low push button
    output wire        fan_en,        // W19, tie high to enable the fan
    output wire        usb_uart_txd,  // Y23, TSI-over-UART TX to the host
    input  wire        usb_uart_rxd,  // Y20, TSI-over-UART RX from the host

    // DDR3 (MIG pin selection from `mig_a.prj`)
    output wire [14:0] ddr3_addr,
    output wire [2:0]  ddr3_ba,
    output wire        ddr3_cas_n,
    output wire [0:0]  ddr3_ck_n,
    output wire [0:0]  ddr3_ck_p,
    output wire [0:0]  ddr3_cke,
    output wire [0:0]  ddr3_cs_n,
    output wire [3:0]  ddr3_dm,
    inout  wire [31:0] ddr3_dq,
    inout  wire [3:0]  ddr3_dqs_n,
    inout  wire [3:0]  ddr3_dqs_p,
    output wire [0:0]  ddr3_odt,
    output wire        ddr3_ras_n,
    output wire        ddr3_reset_n,
    output wire        ddr3_we_n
);

    localparam real VCO_MHZ         = 1000.0;
    localparam real CLKOUT0_DIVIDE  = VCO_MHZ / FREQ_MHZ;
    // 200 MHz MIG input: 1000 / 5 = 200.
    localparam real CLKOUT1_DIVIDE  = 5.000;

    // ------------------------------------------------------------------
    // Differential input clock
    // ------------------------------------------------------------------
    wire sys_clk_ibuf;

    IBUFDS #(
        .DIFF_TERM   ("FALSE"),
        .IOSTANDARD  ("LVDS")
    ) ibufds_sys_clk (
        .I  (sys_clk_p),
        .IB (sys_clk_n),
        .O  (sys_clk_ibuf)
    );

    // ------------------------------------------------------------------
    // MMCM: 200 MHz input -> 1000 MHz VCO -> FREQ_MHZ core + 200 MHz MIG
    // ------------------------------------------------------------------
    wire mmcm_clkfb;
    wire mmcm_clkout0;
    wire mmcm_clkout1;
    wire mmcm_locked;
    wire mmcm_reset = ~reset_btn_n;

    MMCME2_ADV #(
        .BANDWIDTH          ("OPTIMIZED"),
        .CLKFBOUT_MULT_F    (5.000),
        .CLKFBOUT_PHASE     (0.000),
        .CLKIN1_PERIOD      (5.000),
        .CLKOUT0_DIVIDE_F   (CLKOUT0_DIVIDE),
        .CLKOUT0_DUTY_CYCLE (0.500),
        .CLKOUT0_PHASE      (0.000),
        .CLKOUT1_DIVIDE     (CLKOUT1_DIVIDE),
        .CLKOUT1_DUTY_CYCLE (0.500),
        .CLKOUT1_PHASE      (0.000),
        .COMPENSATION       ("ZHOLD"),
        .DIVCLK_DIVIDE      (1),
        .REF_JITTER1        (0.010),
        .STARTUP_WAIT       ("FALSE")
    ) mmcm_adv_inst (
        .CLKFBOUT   (mmcm_clkfb),
        .CLKFBOUTB  (),
        .CLKOUT0    (mmcm_clkout0),
        .CLKOUT0B   (),
        .CLKOUT1    (mmcm_clkout1),
        .CLKOUT1B   (),
        .CLKOUT2    (),
        .CLKOUT2B   (),
        .CLKOUT3    (),
        .CLKOUT3B   (),
        .CLKOUT4    (),
        .CLKOUT5    (),
        .CLKOUT6    (),
        .DO         (),
        .DRDY       (),
        .LOCKED     (mmcm_locked),
        .PSDONE     (),
        .CLKFBIN    (mmcm_clkfb),
        .CLKIN1     (sys_clk_ibuf),
        .CLKIN2     (1'b0),
        .CLKINSEL   (1'b1),
        .DADDR      (7'h0),
        .DCLK       (1'b0),
        .DEN        (1'b0),
        .DI         (16'h0),
        .DWE        (1'b0),
        .PSCLK      (1'b0),
        .PSEN       (1'b0),
        .PSINCDEC   (1'b0),
        .PWRDWN     (1'b0),
        .RST        (mmcm_reset)
    );

    wire clk_core;
    wire clk_mig;

    BUFG bufg_core (
        .I (mmcm_clkout0),
        .O (clk_core)
    );

    BUFG bufg_mig (
        .I (mmcm_clkout1),
        .O (clk_mig)
    );

    // Fan is always on for this build.
    assign fan_en = 1'b1;

    // Asynchronous reset sources: button (active low) or the board PLL not
    // locked.  Declared before the sequencer that consumes it.
    wire reset_phys = (~reset_btn_n) | (~mmcm_locked);

    // ------------------------------------------------------------------
    // MIG reset sequencer (reference `mem_reset_control`)
    // ------------------------------------------------------------------
    wire mig_ui_clk;
    wire mig_ui_clk_sync_rst;
    wire mig_mmcm_locked;
    wire mig_init_calib_complete;
    wire mig_aresetn;
    wire mig_sys_rst;
    wire mem_reset;
    wire mem_ok;

    mem_reset_control mem_reset_control_0 (
        .clock             (clk_mig),
        .clock_ok          (mmcm_locked),
        .mmcm_locked       (mig_mmcm_locked),
        .calib_complete    (mig_init_calib_complete),
        .ui_clk_sync_rst   (mig_ui_clk_sync_rst),
        .sys_reset         (reset_phys),
        .mem_reset         (mem_reset),
        .aresetn           (mig_aresetn),
        .ui_clk            (mig_ui_clk),
        .mem_ok            (mem_ok)
    );

    // ------------------------------------------------------------------
    // Reset: button (async assert) OR MMCM unlocked OR DRAM not calibrated;
    // 3-stage sync release.  `mem_ok` is in the `ui_clk` domain, so it only
    // ever *asserts* the core reset asynchronously here.
    // ------------------------------------------------------------------
    wire reset_in   = reset_phys | (~mem_ok);

    (* ASYNC_REG = "TRUE" *) reg [2:0] rst_sync = 3'b111;

    always @(posedge clk_core or posedge reset_in) begin
        if (reset_in)
            rst_sync <= 3'b111;
        else
            rst_sync <= {rst_sync[1:0], 1'b0};
    end

    wire reset_sync   = rst_sync[2];
    wire reset_core_n = ~reset_sync;

    // ------------------------------------------------------------------
    // DigitalTop MEM_AXI4 nets (64-bit data, 30-bit address, 4-bit ID)
    // ------------------------------------------------------------------
    wire [3:0]  dut_mem_awid, dut_mem_arid, dut_mem_bid, dut_mem_rid;
    wire [29:0] dut_mem_awaddr, dut_mem_araddr;
    wire [7:0]  dut_mem_awlen, dut_mem_arlen;
    wire [2:0]  dut_mem_awsize, dut_mem_arsize;
    wire [1:0]  dut_mem_awburst, dut_mem_arburst;
    wire [3:0]  dut_mem_awcache, dut_mem_arcache, dut_mem_awqos, dut_mem_arqos;
    wire [2:0]  dut_mem_awprot, dut_mem_arprot;
    wire [0:0]  dut_mem_awlock, dut_mem_arlock;
    wire        dut_mem_awvalid, dut_mem_awready;
    wire [63:0] dut_mem_wdata, dut_mem_rdata;
    wire [7:0]  dut_mem_wstrb;
    wire [1:0]  dut_mem_bresp, dut_mem_rresp;
    wire        dut_mem_wlast, dut_mem_wvalid, dut_mem_wready;
    wire        dut_mem_bvalid, dut_mem_bready;
    wire        dut_mem_arvalid, dut_mem_arready;
    wire        dut_mem_rvalid, dut_mem_rready, dut_mem_rlast;

    // ------------------------------------------------------------------
    // chipyard DigitalTop (make verilog CONFIG=WumingVastFPGAConfig)
    // ------------------------------------------------------------------
    // Keep the unused outputs alive so opt_design cannot trim the core.
    (* keep = "true" *) wire unused_serial_in_ready;
    (* keep = "true" *) wire unused_serial_out_valid;
    (* keep = "true" *) wire [31:0] unused_serial_out_bits;
    (* keep = "true" *) wire unused_uart_tsi_dropped;
    (* keep = "true" *) wire [3:0] unused_uart_tsi_state;
    (* keep = "true" *) wire unused_clock_tap;
    (* keep = "true" *) wire unused_wuming_success;
    (* keep = "true" *) wire unused_mbus_clock;

    (* dont_touch = "true" *) (* keep_hierarchy = "yes" *) DigitalTop dut (
        .auto_chipyard_prcictrl_domain_reset_setter_clock_in_member_allClocks_uncore_clock (clk_core),
        .auto_chipyard_prcictrl_domain_reset_setter_clock_in_member_allClocks_uncore_reset (reset_sync),
        .auto_mbus_fixedClockNode_anon_out_clock (unused_mbus_clock),
        .uart_tsi_io_uart_txd                    (usb_uart_txd),
        .uart_tsi_io_uart_rxd                    (usb_uart_rxd),
        .uart_tsi_io_dropped                     (unused_uart_tsi_dropped),
        .uart_tsi_io_tsi2tl_state                (unused_uart_tsi_state),
        .serial_tl_0_in_ready                    (unused_serial_in_ready),
        .serial_tl_0_in_valid                    (1'b0),
        .serial_tl_0_in_bits_phit                (32'h0),
        .serial_tl_0_out_ready                   (1'b0),
        .serial_tl_0_out_valid                   (unused_serial_out_valid),
        .serial_tl_0_out_bits_phit               (unused_serial_out_bits),
        .serial_tl_0_clock_in                    (clk_core),
        .clock_tap                               (unused_clock_tap),
        .wumingSuccess                           (unused_wuming_success),
        .mem_axi4_0_aw_ready                     (dut_mem_awready),
        .mem_axi4_0_aw_valid                     (dut_mem_awvalid),
        .mem_axi4_0_aw_bits_id                   (dut_mem_awid),
        .mem_axi4_0_aw_bits_addr                 (dut_mem_awaddr),
        .mem_axi4_0_aw_bits_len                  (dut_mem_awlen),
        .mem_axi4_0_aw_bits_size                 (dut_mem_awsize),
        .mem_axi4_0_aw_bits_burst                (dut_mem_awburst),
        .mem_axi4_0_aw_bits_lock                 (dut_mem_awlock),
        .mem_axi4_0_aw_bits_cache                (dut_mem_awcache),
        .mem_axi4_0_aw_bits_prot                 (dut_mem_awprot),
        .mem_axi4_0_aw_bits_qos                  (dut_mem_awqos),
        .mem_axi4_0_w_ready                      (dut_mem_wready),
        .mem_axi4_0_w_valid                      (dut_mem_wvalid),
        .mem_axi4_0_w_bits_data                  (dut_mem_wdata),
        .mem_axi4_0_w_bits_strb                  (dut_mem_wstrb),
        .mem_axi4_0_w_bits_last                  (dut_mem_wlast),
        .mem_axi4_0_b_ready                      (dut_mem_bready),
        .mem_axi4_0_b_valid                      (dut_mem_bvalid),
        .mem_axi4_0_b_bits_id                    (dut_mem_bid),
        .mem_axi4_0_b_bits_resp                  (dut_mem_bresp),
        .mem_axi4_0_ar_ready                     (dut_mem_arready),
        .mem_axi4_0_ar_valid                     (dut_mem_arvalid),
        .mem_axi4_0_ar_bits_id                   (dut_mem_arid),
        .mem_axi4_0_ar_bits_addr                 (dut_mem_araddr),
        .mem_axi4_0_ar_bits_len                  (dut_mem_arlen),
        .mem_axi4_0_ar_bits_size                 (dut_mem_arsize),
        .mem_axi4_0_ar_bits_burst                (dut_mem_arburst),
        .mem_axi4_0_ar_bits_lock                 (dut_mem_arlock),
        .mem_axi4_0_ar_bits_cache                (dut_mem_arcache),
        .mem_axi4_0_ar_bits_prot                 (dut_mem_arprot),
        .mem_axi4_0_ar_bits_qos                  (dut_mem_arqos),
        .mem_axi4_0_r_ready                      (dut_mem_rready),
        .mem_axi4_0_r_valid                      (dut_mem_rvalid),
        .mem_axi4_0_r_bits_id                    (dut_mem_rid),
        .mem_axi4_0_r_bits_data                  (dut_mem_rdata),
        .mem_axi4_0_r_bits_resp                  (dut_mem_rresp),
        .mem_axi4_0_r_bits_last                  (dut_mem_rlast)
    );

    // ------------------------------------------------------------------
    // AXI: 64b @ clk_core -> 64b @ ui_clk -> 256b @ ui_clk -> MIG S_AXI
    // ------------------------------------------------------------------
    wire [29:0] cc_awaddr, cc_araddr;
    wire [7:0]  cc_awlen, cc_arlen;
    wire [2:0]  cc_awsize, cc_arsize;
    wire [1:0]  cc_awburst, cc_arburst;
    wire [3:0]  cc_awid, cc_arid, cc_awcache, cc_arcache, cc_awqos, cc_arqos;
    wire [2:0]  cc_awprot, cc_arprot;
    wire [0:0]  cc_awlock, cc_arlock;
    wire        cc_awvalid, cc_awready, cc_wvalid, cc_wready, cc_wlast;
    wire [63:0] cc_wdata;
    wire [7:0]  cc_wstrb;
    wire [3:0]  cc_bid, cc_rid;
    wire [1:0]  cc_bresp, cc_rresp;
    wire        cc_bvalid, cc_bready, cc_arvalid, cc_arready, cc_rvalid, cc_rready, cc_rlast;
    wire [63:0] cc_rdata;

    axi_clock_converter_0 u_axi_cc (
        .s_axi_aclk    (clk_core),
        .s_axi_aresetn (reset_core_n),
        .s_axi_awid    (dut_mem_awid),
        .s_axi_awaddr  (dut_mem_awaddr),
        .s_axi_awlen   (dut_mem_awlen),
        .s_axi_awsize  (dut_mem_awsize),
        .s_axi_awburst (dut_mem_awburst),
        .s_axi_awlock  (dut_mem_awlock),
        .s_axi_awcache (dut_mem_awcache),
        .s_axi_awprot  (dut_mem_awprot),
        .s_axi_awregion(4'h0),
        .s_axi_awqos   (dut_mem_awqos),
        .s_axi_awvalid (dut_mem_awvalid),
        .s_axi_awready (dut_mem_awready),
        .s_axi_wdata   (dut_mem_wdata),
        .s_axi_wstrb   (dut_mem_wstrb),
        .s_axi_wlast   (dut_mem_wlast),
        .s_axi_wvalid  (dut_mem_wvalid),
        .s_axi_wready  (dut_mem_wready),
        .s_axi_bid     (dut_mem_bid),
        .s_axi_bresp   (dut_mem_bresp),
        .s_axi_bvalid  (dut_mem_bvalid),
        .s_axi_bready  (dut_mem_bready),
        .s_axi_arid    (dut_mem_arid),
        .s_axi_araddr  (dut_mem_araddr),
        .s_axi_arlen   (dut_mem_arlen),
        .s_axi_arsize  (dut_mem_arsize),
        .s_axi_arburst (dut_mem_arburst),
        .s_axi_arlock  (dut_mem_arlock),
        .s_axi_arcache (dut_mem_arcache),
        .s_axi_arprot  (dut_mem_arprot),
        .s_axi_arregion(4'h0),
        .s_axi_arqos   (dut_mem_arqos),
        .s_axi_arvalid (dut_mem_arvalid),
        .s_axi_arready (dut_mem_arready),
        .s_axi_rid     (dut_mem_rid),
        .s_axi_rdata   (dut_mem_rdata),
        .s_axi_rresp   (dut_mem_rresp),
        .s_axi_rlast   (dut_mem_rlast),
        .s_axi_rvalid  (dut_mem_rvalid),
        .s_axi_rready  (dut_mem_rready),

        .m_axi_aclk    (mig_ui_clk),
        .m_axi_aresetn (mig_aresetn),
        .m_axi_awid    (cc_awid),
        .m_axi_awaddr  (cc_awaddr),
        .m_axi_awlen   (cc_awlen),
        .m_axi_awsize  (cc_awsize),
        .m_axi_awburst (cc_awburst),
        .m_axi_awlock  (cc_awlock),
        .m_axi_awcache (cc_awcache),
        .m_axi_awprot  (cc_awprot),
        .m_axi_awregion(),
        .m_axi_awqos   (cc_awqos),
        .m_axi_awvalid (cc_awvalid),
        .m_axi_awready (cc_awready),
        .m_axi_wdata   (cc_wdata),
        .m_axi_wstrb   (cc_wstrb),
        .m_axi_wlast   (cc_wlast),
        .m_axi_wvalid  (cc_wvalid),
        .m_axi_wready  (cc_wready),
        .m_axi_bid     (cc_bid),
        .m_axi_bresp   (cc_bresp),
        .m_axi_bvalid  (cc_bvalid),
        .m_axi_bready  (cc_bready),
        .m_axi_arid    (cc_arid),
        .m_axi_araddr  (cc_araddr),
        .m_axi_arlen   (cc_arlen),
        .m_axi_arsize  (cc_arsize),
        .m_axi_arburst (cc_arburst),
        .m_axi_arlock  (cc_arlock),
        .m_axi_arcache (cc_arcache),
        .m_axi_arprot  (cc_arprot),
        .m_axi_arregion(),
        .m_axi_arqos   (cc_arqos),
        .m_axi_arvalid (cc_arvalid),
        .m_axi_arready (cc_arready),
        .m_axi_rid     (cc_rid),
        .m_axi_rdata   (cc_rdata),
        .m_axi_rresp   (cc_rresp),
        .m_axi_rlast   (cc_rlast),
        .m_axi_rvalid  (cc_rvalid),
        .m_axi_rready  (cc_rready)
    );

    wire [29:0]  dw_awaddr, dw_araddr;
    wire [7:0]   dw_awlen, dw_arlen;
    wire [2:0]   dw_awsize, dw_arsize;
    wire [1:0]   dw_awburst, dw_arburst;
    wire [3:0]   dw_awcache, dw_arcache, dw_awqos, dw_arqos;
    wire [2:0]   dw_awprot, dw_arprot;
    wire [0:0]   dw_awlock, dw_arlock;
    wire         dw_awvalid, dw_awready, dw_wvalid, dw_wready, dw_wlast;
    wire [255:0] dw_wdata, dw_rdata;
    wire [31:0]  dw_wstrb;
    wire [1:0]   dw_bresp, dw_rresp;
    wire         dw_bvalid, dw_bready, dw_arvalid, dw_arready, dw_rvalid, dw_rready, dw_rlast;

    axi_dwidth_converter_0 u_axi_dw (
        .s_axi_aclk    (mig_ui_clk),
        .s_axi_aresetn (mig_aresetn),
        .s_axi_awid    (cc_awid),
        .s_axi_awaddr  (cc_awaddr),
        .s_axi_awlen   (cc_awlen),
        .s_axi_awsize  (cc_awsize),
        .s_axi_awburst (cc_awburst),
        .s_axi_awlock  (cc_awlock),
        .s_axi_awcache (cc_awcache),
        .s_axi_awprot  (cc_awprot),
        .s_axi_awregion(4'h0),
        .s_axi_awqos   (cc_awqos),
        .s_axi_awvalid (cc_awvalid),
        .s_axi_awready (cc_awready),
        .s_axi_wdata   (cc_wdata),
        .s_axi_wstrb   (cc_wstrb),
        .s_axi_wlast   (cc_wlast),
        .s_axi_wvalid  (cc_wvalid),
        .s_axi_wready  (cc_wready),
        .s_axi_bid     (cc_bid),
        .s_axi_bresp   (cc_bresp),
        .s_axi_bvalid  (cc_bvalid),
        .s_axi_bready  (cc_bready),
        .s_axi_arid    (cc_arid),
        .s_axi_araddr  (cc_araddr),
        .s_axi_arlen   (cc_arlen),
        .s_axi_arsize  (cc_arsize),
        .s_axi_arburst (cc_arburst),
        .s_axi_arlock  (cc_arlock),
        .s_axi_arcache (cc_arcache),
        .s_axi_arprot  (cc_arprot),
        .s_axi_arregion(4'h0),
        .s_axi_arqos   (cc_arqos),
        .s_axi_arvalid (cc_arvalid),
        .s_axi_arready (cc_arready),
        .s_axi_rid     (cc_rid),
        .s_axi_rdata   (cc_rdata),
        .s_axi_rresp   (cc_rresp),
        .s_axi_rlast   (cc_rlast),
        .s_axi_rvalid  (cc_rvalid),
        .s_axi_rready  (cc_rready),

        .m_axi_awaddr  (dw_awaddr),
        .m_axi_awlen   (dw_awlen),
        .m_axi_awsize  (dw_awsize),
        .m_axi_awburst (dw_awburst),
        .m_axi_awlock  (dw_awlock),
        .m_axi_awcache (dw_awcache),
        .m_axi_awprot  (dw_awprot),
        .m_axi_awregion(),
        .m_axi_awqos   (dw_awqos),
        .m_axi_awvalid (dw_awvalid),
        .m_axi_awready (dw_awready),
        .m_axi_wdata   (dw_wdata),
        .m_axi_wstrb   (dw_wstrb),
        .m_axi_wlast   (dw_wlast),
        .m_axi_wvalid  (dw_wvalid),
        .m_axi_wready  (dw_wready),
        .m_axi_bresp   (dw_bresp),
        .m_axi_bvalid  (dw_bvalid),
        .m_axi_bready  (dw_bready),
        .m_axi_araddr  (dw_araddr),
        .m_axi_arlen   (dw_arlen),
        .m_axi_arsize  (dw_arsize),
        .m_axi_arburst (dw_arburst),
        .m_axi_arlock  (dw_arlock),
        .m_axi_arcache (dw_arcache),
        .m_axi_arprot  (dw_arprot),
        .m_axi_arregion(),
        .m_axi_arqos   (dw_arqos),
        .m_axi_arvalid (dw_arvalid),
        .m_axi_arready (dw_arready),
        .m_axi_rdata   (dw_rdata),
        .m_axi_rresp   (dw_rresp),
        .m_axi_rlast   (dw_rlast),
        .m_axi_rvalid  (dw_rvalid),
        .m_axi_rready  (dw_rready)
    );

    // ------------------------------------------------------------------
    // DDR3 MIG controller.  The `axi_dwidth_converter` master has no ID
    // ports (its MI side carries one ID), so the MIG ID inputs are tied to
    // zero; per-direction ordering is preserved, which is all a single
    // master needs.
    // ------------------------------------------------------------------
    (* keep = "true" *) wire [3:0] mig_bid_unused;
    (* keep = "true" *) wire [3:0] mig_rid_unused;
    (* keep = "true" *) wire [11:0] mig_device_temp_unused;

    mig_7series_0 u_mig (
        .ddr3_addr              (ddr3_addr),
        .ddr3_ba                (ddr3_ba),
        .ddr3_cas_n             (ddr3_cas_n),
        .ddr3_ck_n              (ddr3_ck_n),
        .ddr3_ck_p              (ddr3_ck_p),
        .ddr3_cke               (ddr3_cke),
        .ddr3_ras_n             (ddr3_ras_n),
        .ddr3_reset_n           (ddr3_reset_n),
        .ddr3_we_n              (ddr3_we_n),
        .ddr3_dq                (ddr3_dq),
        .ddr3_dqs_n             (ddr3_dqs_n),
        .ddr3_dqs_p             (ddr3_dqs_p),
        .ddr3_cs_n              (ddr3_cs_n),
        .ddr3_dm                (ddr3_dm),
        .ddr3_odt               (ddr3_odt),
        .init_calib_complete    (mig_init_calib_complete),
        .ui_clk                 (mig_ui_clk),
        .ui_clk_sync_rst        (mig_ui_clk_sync_rst),
        .mmcm_locked            (mig_mmcm_locked),
        .aresetn                (mig_aresetn),
        .app_sr_req             (1'b0),
        .app_ref_req            (1'b0),
        .app_zq_req             (1'b0),
        .app_sr_active          (),
        .app_ref_ack            (),
        .app_zq_ack             (),
        .s_axi_awid             (4'h0),
        .s_axi_awaddr           (dw_awaddr),
        .s_axi_awlen            (dw_awlen),
        .s_axi_awsize           (dw_awsize),
        .s_axi_awburst          (dw_awburst),
        .s_axi_awlock           (dw_awlock),
        .s_axi_awcache          (dw_awcache),
        .s_axi_awprot           (dw_awprot),
        .s_axi_awqos            (dw_awqos),
        .s_axi_awvalid          (dw_awvalid),
        .s_axi_awready          (dw_awready),
        .s_axi_wdata            (dw_wdata),
        .s_axi_wstrb            (dw_wstrb),
        .s_axi_wlast            (dw_wlast),
        .s_axi_wvalid           (dw_wvalid),
        .s_axi_wready           (dw_wready),
        .s_axi_bid              (mig_bid_unused),
        .s_axi_bresp            (dw_bresp),
        .s_axi_bvalid           (dw_bvalid),
        .s_axi_bready           (dw_bready),
        .s_axi_arid             (4'h0),
        .s_axi_araddr           (dw_araddr),
        .s_axi_arlen            (dw_arlen),
        .s_axi_arsize           (dw_arsize),
        .s_axi_arburst          (dw_arburst),
        .s_axi_arlock           (dw_arlock),
        .s_axi_arcache          (dw_arcache),
        .s_axi_arprot           (dw_arprot),
        .s_axi_arqos            (dw_arqos),
        .s_axi_arvalid          (dw_arvalid),
        .s_axi_arready          (dw_arready),
        .s_axi_rid              (mig_rid_unused),
        .s_axi_rdata            (dw_rdata),
        .s_axi_rresp            (dw_rresp),
        .s_axi_rlast            (dw_rlast),
        .s_axi_rvalid           (dw_rvalid),
        .s_axi_rready           (dw_rready),
        .sys_clk_i              (clk_mig),
        .device_temp_i          (12'h000),
        .device_temp            (mig_device_temp_unused),
        .sys_rst                (mig_sys_rst)
    );

endmodule
