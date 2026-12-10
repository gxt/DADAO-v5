# Genesys2 board build - non-project Vivado flow.
#
# usage:
#   vivado -mode batch -nojournal -log logs/vivado.log \
#          -source vivado.tcl -tclargs <freq_mhz> <outdir> <threads> [synth_dir] [place_dir] [route_dir] [stop_stage]
#
# Default placement is `AltSpreadLogic_high`: at 100 MHz the plain `Default`
# placer leaves 262 node overlaps after 5 h and route_design aborts, while
# `AltSpreadLogic_high` places legally; at 50 MHz it is also the best measured
# directive (WNS +0.550 vs +0.138 Explore / +0.032 Default, m19-fpga-003).
#
# The script is run from the payload root, which contains:
#   filelist.f        generated netlist source list (chipyard gen-collateral)
#   <top>.v           board wrapper (this directory; default top_genesys2)
#   dpi_stubs.sv      synthesis stubs for the DPI-C simulation black boxes
#   genesys2.xdc      pin/clock constraints
#
# The top-level `FREQ_MHZ` parameter selects the MMCM output divider; the input
# oscillator is the fixed 200 MHz board clock.

set freq    [expr {[llength $argv] > 0 ? [lindex $argv 0] : 50}]
set outdir  [expr {[llength $argv] > 1 ? [lindex $argv 1] : "out"}]
set threads [expr {[llength $argv] > 2 ? [lindex $argv 2] : 32}]
set synth_directive [expr {[llength $argv] > 3 ? [lindex $argv 3] : "runtimeoptimized"}]
set place_directive [expr {[llength $argv] > 4 ? [lindex $argv 4] : "AltSpreadLogic_high"}]
set route_directive [expr {[llength $argv] > 5 ? [lindex $argv 5] : "Explore"}]
set stop_stage [expr {[llength $argv] > 6 ? [lindex $argv 6] : 0}]
# m22-fpga-001: the Vast wrapper is a separate top module; default keeps the
# Tiny flow byte-for-byte compatible (`--top` is optional).
set top_name [expr {[llength $argv] > 7 ? [lindex $argv 7] : "top_genesys2"}]

set here    [file dirname [file normalize [info script]]]
set part    "xc7k325tffg900-2"
set period  [expr {1000.0 / $freq}]

file mkdir $outdir
set_param general.maxThreads $threads

puts "M19_FPGA004 freq=${freq}MHz period=${period}ns threads=${threads}"
puts "M19_FPGA004 directives synth=${synth_directive} place=${place_directive} route=${route_directive}"

# ---------------------------------------------------------------------------
# Sources (chipyard `make verilog CONFIG=WumingTinyFPGAConfig` gen-collateral)
# ---------------------------------------------------------------------------
set fl {}
set fh [open "$here/filelist.f" r]
foreach line [split [read $fh] "\n"] {
    set line [string trim $line]
    if {$line ne ""} { lappend fl "$here/$line" }
}
close $fh
read_verilog -sv $fl

# ---------------------------------------------------------------------------
# Board pin + input clock constraints.  The MMCM output clock is derived
# automatically by Vivado (IBUFDS -> MMCME2_ADV -> BUFG).
# ---------------------------------------------------------------------------
read_xdc "$here/genesys2.xdc"

# ---------------------------------------------------------------------------
# Synthesis / implementation
# ---------------------------------------------------------------------------
puts "M19_FPGA004 top=${top_name} synth_design begin"
synth_design -top $top_name -part $part -generic FREQ_MHZ=$freq -directive $synth_directive
puts "M19_FPGA004 synth_design done"
report_utilization -file "$outdir/util_synth.rpt"
write_checkpoint -force "$outdir/synth.dcp"
if {$stop_stage == 1} {
    puts "M19_FPGA004 SYNTH_OK freq=${freq}"
    exit 0
}

opt_design
report_utilization -file "$outdir/util_opt.rpt"
if {$stop_stage == 2} {
    puts "M19_FPGA004 OPT_OK freq=${freq}"
    exit 0
}

# Bitstream configuration properties from the reference top.xdc.  They need an
# open design, hence they are applied here rather than in the pre-synth XDC.
set_property BITSTREAM.CONFIG.UNUSEDPIN     pulldown [current_design]
set_property BITSTREAM.GENERAL.COMPRESS      true     [current_design]
set_property BITSTREAM.CONFIG.SPI_BUSWIDTH   4        [current_design]
set_property BITSTREAM.CONFIG.CONFIGRATE     50       [current_design]
set_property BITSTREAM.CONFIG.SPI_FALL_EDGE  YES      [current_design]
set_property CONFIG_VOLTAGE                  3.3      [current_design]
set_property CFGBVS                          VCCO     [current_design]

place_design -directive $place_directive
route_design -directive $route_directive
puts "M19_FPGA004 route_design done"

# ---------------------------------------------------------------------------
# Reports + bitstream
# ---------------------------------------------------------------------------
report_clock_networks  -file "$outdir/clock_networks.rpt"
report_utilization     -file "$outdir/util_route.rpt"
report_utilization     -file "$outdir/util_route_hier.rpt" -hierarchical
report_timing_summary  -file "$outdir/timing_summary.rpt" -delay_type min_max \
                       -max_paths 20 -report_unconstrained
report_timing          -file "$outdir/worst_paths.rpt" -max_paths 10 \
                       -sort_by group -path_type full_clock_expanded
report_drc             -file "$outdir/drc.rpt"
write_checkpoint       -force "$outdir/routed.dcp"

set bitfile "$outdir/${top_name}_${freq}mhz.bit"
write_bitstream -force $bitfile
puts "M19_FPGA004 write_bitstream done $bitfile"

puts "M19_FPGA004 FLOW_OK freq=${freq}"
