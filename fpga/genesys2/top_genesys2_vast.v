// Genesys2 board wrapper for the chipyard Kaiwu-Vast `DigitalTop`.
//
// m22-fpga-001: the Vast FPGA configuration (`WumingVastFPGAConfig`) has a
// different top-level port set from the Tiny one: it keeps the TSI-over-UART
// client, but has no RISC-V debug module, no `uart_0` and no debug JTAG.  It
// does keep the (tied-off) serial-TL port and the clock/success taps.  A
// separate wrapper keeps both flows honest instead of `ifdef`-ing one file.
//
// Clock tree (identical to top_genesys2.v):
//   AD12/AD11 200 MHz LVDS -> IBUFDS -> MMCME2_ADV (VCO 1000 MHz) -> BUFG
//   -> 50 MHz (default) or 100 MHz core clock.
// Reset: R19 active low OR MMCM unlocked, 3-stage async-assert/sync-release.
//
// Host link: `uart_tsi_io_uart_txd` drives Y23, `uart_tsi_io_uart_rxd`
// samples Y20; UARTToSerial derives `div = 50_000_000 / 115200 = 434`.
//
// Everything else is tied off locally and kept off the pin list.  As in the
// Tiny wrapper, the DigitalTop outputs are marked KEEP and the instance
// DONT_TOUCH; without both, opt_design trims the whole core.

`timescale 1ns / 1ps

module top_genesys2_vast #(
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

    (* dont_touch = "true" *) (* keep_hierarchy = "yes" *) DigitalTop dut (
        .auto_chipyard_prcictrl_domain_reset_setter_clock_in_member_allClocks_uncore_clock (clk_core),
        .auto_chipyard_prcictrl_domain_reset_setter_clock_in_member_allClocks_uncore_reset (reset_sync),
        .serial_tl_0_in_ready                    (unused_serial_in_ready),
        .serial_tl_0_in_valid                    (1'b0),
        .serial_tl_0_in_bits_phit                (32'h0),
        .serial_tl_0_out_ready                   (1'b0),
        .serial_tl_0_out_valid                   (unused_serial_out_valid),
        .serial_tl_0_out_bits_phit               (unused_serial_out_bits),
        .serial_tl_0_clock_in                    (clk_core),
        .uart_tsi_io_uart_txd                    (usb_uart_txd),
        .uart_tsi_io_uart_rxd                    (usb_uart_rxd),
        .uart_tsi_io_dropped                     (unused_uart_tsi_dropped),
        .uart_tsi_io_tsi2tl_state                (unused_uart_tsi_state),
        .clock_tap                               (unused_clock_tap),
        .wumingSuccess                           (unused_wuming_success)
    );

endmodule
