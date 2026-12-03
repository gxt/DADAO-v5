# Genesys2 board constraints for top_genesys2.
#
# Pin/board data derived from vivado-risc-v board/genesys2/{top,uart}.xdc
# (MIT, Copyright (c) 2021-2025 Eugene Tarassov); see ../NOTICE.  The
# clock-wizard-specific constraints of the reference are replaced by the
# IBUFDS + MMCME2_ADV instance in top_genesys2.v.
#
# This is a non-project flow: this file is read with `read_xdc` before
# `synth_design`.  Port names below must match top_genesys2.v exactly.

# ---------------------------------------------------------------------------
# System differential clock: 200 MHz LVDS oscillator (board manual / top.xdc)
# ---------------------------------------------------------------------------
set_property -dict { PACKAGE_PIN AD12 IOSTANDARD LVDS } [get_ports sys_clk_p]
set_property -dict { PACKAGE_PIN AD11 IOSTANDARD LVDS } [get_ports sys_clk_n]
create_clock -period 5.000 -name sys_clk [get_ports sys_clk_p]

# ---------------------------------------------------------------------------
# Reset push button (active low: reference inverts R19 to an active-high reset)
# and fan enable.
# ---------------------------------------------------------------------------
set_property -dict { PACKAGE_PIN R19 IOSTANDARD LVCMOS33 } [get_ports reset_btn_n]
set_property -dict { PACKAGE_PIN W19 IOSTANDARD LVCMOS33 } [get_ports fan_en]

# The reset button is asynchronous to sys_clk; it only feeds the reset
# synchronizer in top_genesys2.v.
set_false_path -from [get_ports reset_btn_n]

# ---------------------------------------------------------------------------
# USB-UART pins: TSI-over-UART host link (m19-fpga-004).
# usb_uart_txd is DigitalTop.uart_tsi_io_uart_txd (UARTToSerial TX), and
# usb_uart_rxd feeds uart_tsi_io_uart_rxd.  Both are 3.3 V LVCMOS33 on the
# Genesys2 USB-UART bridge (vivado-risc-v board/genesys2/uart.xdc).
# ---------------------------------------------------------------------------
set_property -dict { PACKAGE_PIN Y23 IOSTANDARD LVCMOS33 } [get_ports usb_uart_txd]
set_property -dict { PACKAGE_PIN Y20 IOSTANDARD LVCMOS33 } [get_ports usb_uart_rxd]

# The UART receiver oversamples an asynchronous line; it is not timed against
# the core clock.
set_false_path -from [get_ports usb_uart_rxd]

# ---------------------------------------------------------------------------
# Bitstream / configuration properties (verbatim from the reference top.xdc).
# Defined as a procedure because `current_design` does not exist when this file
# is read before synthesis; vivado.tcl calls it after opt_design.
# ---------------------------------------------------------------------------
# These are the reference values.  In this non-project flow they are applied
# by vivado.tcl after opt_design (current_design does not exist when this file
# is read before synthesis), so they are listed here for reference only.
#   BITSTREAM.CONFIG.UNUSEDPIN     pulldown
#   BITSTREAM.GENERAL.COMPRESS      true
#   BITSTREAM.CONFIG.SPI_BUSWIDTH   4
#   BITSTREAM.CONFIG.CONFIGRATE     50
#   BITSTREAM.CONFIG.SPI_FALL_EDGE  YES
#   CONFIG_VOLTAGE                  3.3
#   CFGBVS                          VCCO
