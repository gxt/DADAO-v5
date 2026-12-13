# Digilent Genesys2 board constants (XC7K325T-2FFG900C).
#
# Values copied verbatim from vivado-risc-v board/genesys2/Makefile.inc
# (MIT, Copyright (c) 2021-2025 Eugene Tarassov); see ../NOTICE.
# Do not guess these: they select the board part, the FPGA part, and the
# SPI flash used by the generated bitstream.

BOARD_PART  ?= digilentinc.com:genesys2:part0:1.1
XILINX_PART ?= xc7k325tffg900-2
CFG_DEVICE  ?= SPIx4 -size 32
CFG_PART    ?= s25fl256sxxxxxx0-spi-x1_x2_x4

# Board oscillator: 200 MHz differential LVDS on AD12/AD11 (top.xdc).
SYS_CLK_MHZ ?= 200
# Default core clock produced by the on-chip MMCM.
TARGET_FREQ_MHZ ?= 50
