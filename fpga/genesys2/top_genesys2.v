// Genesys2 board wrapper for the chipyard `DigitalTop`.
//
// Clock tree (no Block Design, no clk_wiz IP):
//   AD12/AD11 200 MHz LVDS -> IBUFDS -> MMCME2_ADV (VCO 1000 MHz) -> BUFG
//   -> 50 MHz (default) or 100 MHz core clock.
// The MMCM parameterisation follows chipyard's `Series7MMCM` (PLLParameters:
// input frequency, one output, phase/duty) but is instantiated as the raw
// MMCME2_ADV primitive, as required for a non-project board build.
//
// Reset: R19 is active low (the vivado-risc-v reference inverts it to an
// active-high reset); it is combined with MMCM LOCKED and synchronized to the
// core clock (async assert, 3-stage sync release).
//
// Host link (m19-fpga-004): the chipyard `WumingTinyFPGAConfig` DigitalTop
// carries a testchipip TSI-over-UART port.  `uart_tsi_io_uart_txd` drives the
// board USB-UART TX pin (Y23) and `uart_tsi_io_uart_rxd` samples its RX pin
// (Y20); UARTToSerial derives `div = clockFreq / initBaudRate =
// 50_000_000 / 115_200 = 434` inside the generated RTL.
//
// Other FPGA-side I/O not used by this board-only build (the debug `uart_0`,
// TSI serial link, JTAG, debug) is tied off locally and kept off the pin list.

`timescale 1ns / 1ps

module top_genesys2 #(
    // Core clock frequency in MHz.  The VCO is held at 1000 MHz so that
    // FREQ_MHZ = 50 -> CLKOUT0 divide 20.000, 100 -> 10.000.
    parameter integer FREQ_MHZ = 50
) (
    input  wire sys_clk_p,     // AD12, 200 MHz LVDS
    input  wire sys_clk_n,     // AD11
    input  wire reset_btn_n,   // R19, active low push button
    output wire fan_en,        // W19, tie high to enable the fan
    output wire usb_uart_txd,  // Y23, TSI-over-UART TX to the host
    input  wire usb_uart_rxd   // Y20, TSI-over-UART RX from the host
);

    localparam real VCO_MHZ         = 1000.0;
    localparam real CLKOUT0_DIVIDE  = VCO_MHZ / FREQ_MHZ;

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
    // MMCM: 200 MHz input -> 1000 MHz VCO -> FREQ_MHZ output
    // ------------------------------------------------------------------
    wire mmcm_clkfb;
    wire mmcm_clkout0;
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
        .COMPENSATION       ("ZHOLD"),
        .DIVCLK_DIVIDE      (1),
        .REF_JITTER1        (0.010),
        .STARTUP_WAIT       ("FALSE")
    ) mmcm_adv_inst (
        .CLKFBOUT   (mmcm_clkfb),
        .CLKFBOUTB  (),
        .CLKOUT0    (mmcm_clkout0),
        .CLKOUT0B   (),
        .CLKOUT1    (),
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

    BUFG bufg_core (
        .I (mmcm_clkout0),
        .O (clk_core)
    );

    // ------------------------------------------------------------------
    // Reset: button (async assert) OR MMCM unlocked; 3-stage sync release
    // ------------------------------------------------------------------
    wire reset_in = (~reset_btn_n) | (~mmcm_locked);

    (* ASYNC_REG = "TRUE" *) reg [2:0] rst_sync = 3'b111;

    always @(posedge clk_core or posedge reset_in) begin
        if (reset_in)
            rst_sync <= 3'b111;
        else
            rst_sync <= {rst_sync[1:0], 1'b0};
    end

    wire reset_sync = rst_sync[2];

    // Fan is always on for this build.
    assign fan_en = 1'b1;

    // ------------------------------------------------------------------
    // chipyard DigitalTop (make verilog CONFIG=WumingTinyFPGAConfig)
    // ------------------------------------------------------------------
    // Keep the DigitalTop outputs alive: no board pins are assigned to them in
    // this build, and without KEEP synthesis would trim the whole core because
    // every output is dangling.  KEEP alone is enough here; the hierarchy is
    // still flattened like the m19-fpga-001 baseline flow.
    (* keep = "true" *) wire unused_cbus_clk;
    (* keep = "true" *) wire unused_cbus_rst;
    (* keep = "true" *) wire unused_jtag_tdo;
    (* keep = "true" *) wire unused_dmactive;
    (* keep = "true" *) wire unused_serial_in_ready;
    (* keep = "true" *) wire unused_serial_out_valid;
    (* keep = "true" *) wire [31:0] unused_serial_out_bits;
    (* keep = "true" *) wire unused_uart_txd;
    (* keep = "true" *) wire unused_uart_tsi_dropped;
    (* keep = "true" *) wire [3:0] unused_uart_tsi_state;
    (* keep = "true" *) wire unused_clock_tap;
    (* keep = "true" *) wire unused_wuming_success;

    (* dont_touch = "true" *) (* keep_hierarchy = "yes" *) DigitalTop dut (
        .auto_chipyard_prcictrl_domain_reset_setter_clock_in_member_allClocks_uncore_clock (clk_core),
        .auto_chipyard_prcictrl_domain_reset_setter_clock_in_member_allClocks_uncore_reset (reset_sync),
        .auto_cbus_fixedClockNode_anon_out_clock (unused_cbus_clk),
        .auto_cbus_fixedClockNode_anon_out_reset (unused_cbus_rst),
        .resetctrl_hartIsInReset_0               (reset_sync),
        .debug_clock                             (clk_core),
        .debug_reset                             (reset_sync),
        .debug_systemjtag_jtag_TCK               (clk_core),
        .debug_systemjtag_jtag_TMS               (1'b1),
        .debug_systemjtag_jtag_TDI               (1'b1),
        .debug_systemjtag_jtag_TDO_data          (unused_jtag_tdo),
        .debug_systemjtag_reset                  (reset_sync),
        .debug_dmactive                          (unused_dmactive),
        .debug_dmactiveAck                       (1'b0),
        .serial_tl_0_in_ready                    (unused_serial_in_ready),
        .serial_tl_0_in_valid                    (1'b0),
        .serial_tl_0_in_bits_phit                (32'h0),
        .serial_tl_0_out_ready                   (1'b0),
        .serial_tl_0_out_valid                   (unused_serial_out_valid),
        .serial_tl_0_out_bits_phit               (unused_serial_out_bits),
        .serial_tl_0_clock_in                    (clk_core),
        .uart_0_txd                              (unused_uart_txd),
        .uart_0_rxd                              (1'b1),
        .uart_tsi_io_uart_txd                    (usb_uart_txd),
        .uart_tsi_io_uart_rxd                    (usb_uart_rxd),
        .uart_tsi_io_dropped                     (unused_uart_tsi_dropped),
        .uart_tsi_io_tsi2tl_state                (unused_uart_tsi_state),
        .clock_tap                               (unused_clock_tap),
        .wumingSuccess                           (unused_wuming_success)
    );

endmodule
