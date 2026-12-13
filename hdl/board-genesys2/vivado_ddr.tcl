# Genesys2 board build with DDR3/MIG - Vivado project flow.
#
# usage:
#   vivado -mode batch -nojournal -log logs/vivado_ddr.log -source vivado_ddr.tcl \
#          -tclargs <freq_mhz> <outdir> <threads> [synth_dir] [place_dir] \
#                   [route_dir] [stop_stage] [top]
#
# Why a project: the MIG (and the two AXI conversion IPs) are IP cores whose
# out-of-context synthesis runs need a Vivado project.  The rest of the build
# is the same netlist as the non-project flow (`filelist.f`, the board wrapper,
# `dpi_stubs.sv`).
#
# The MIG is parameterised entirely by `mig_a.prj` (the reference
# `vivado-risc-v` MIG PRJ copied verbatim: MT41J256m16XX-107, 32-bit, 4:1,
# 800 MT/s, 200 MHz input clock, 1 GiB, AXI 256-bit/30-bit/4-ID).  Its DDR3
# pin assignment is written into the top-level constraint file from the
# generated IP XDC, so the physical pins come from the MIG itself and not
# from a transcription.
#
# Placement/routing defaults are the measured board values
# (`AltSpreadLogic_high` / `Explore`); see ../README.md.

set freq    [expr {[llength $argv] > 0 ? [lindex $argv 0] : 50}]
set outdir  [expr {[llength $argv] > 1 ? [lindex $argv 1] : "out"}]
set threads [expr {[llength $argv] > 2 ? [lindex $argv 2] : 32}]
set synth_directive [expr {[llength $argv] > 3 ? [lindex $argv 3] : "runtimeoptimized"}]
set place_directive [expr {[llength $argv] > 4 ? [lindex $argv 4] : "AltSpreadLogic_high"}]
set route_directive [expr {[llength $argv] > 5 ? [lindex $argv 5] : "Explore"}]
set stop_stage [expr {[llength $argv] > 6 ? [lindex $argv 6] : 0}]
set top_name [expr {[llength $argv] > 7 ? [lindex $argv 7] : "top_genesys2_vast"}]

set here    [file dirname [file normalize [info script]]]
set part    "xc7k325tffg900-2"

file mkdir $outdir
set_param general.maxThreads $threads

puts "M22FPGA002 freq=${freq}MHz threads=${threads} top=${top_name}"
puts "M22FPGA002 directives synth=${synth_directive} place=${place_directive} route=${route_directive}"

# ---------------------------------------------------------------------------
# Project + sources
# ---------------------------------------------------------------------------
set projdir "$here/ddr_proj"
file delete -force $projdir
create_project -force ddr_proj $projdir -part $part
set_param general.maxThreads $threads

set fl {}
set fh [open "$here/filelist.f" r]
foreach line [split [read $fh] "\n"] {
    set line [string trim $line]
    if {$line ne ""} { lappend fl "$here/$line" }
}
close $fh
add_files -norecurse $fl
add_files -norecurse [list "$here/$top_name.v" "$here/dpi_stubs.sv" "$here/mem_reset_control.v"]
set_property top $top_name [get_filesets sources_1]
update_compile_order -fileset sources_1
puts "M22FPGA002 sources: [llength [get_files -of_objects [get_filesets sources_1]]] files"

# ---------------------------------------------------------------------------
# Constraints: board pins/clock + DDR3 pins generated below
# ---------------------------------------------------------------------------
add_files -fileset constrs_1 -norecurse "$here/genesys2.xdc"

# ---------------------------------------------------------------------------
# IP cores
# ---------------------------------------------------------------------------
create_ip -name mig_7series -vendor xilinx.com -library ip -version 4.2 \
          -module_name mig_7series_0
set mig_ipdir [get_property IP_DIR [get_ips mig_7series_0]]
file copy -force "$here/mig_a.prj" "$mig_ipdir/mig_a.prj"
set_property -dict [list \
    CONFIG.MIG_DONT_TOUCH_PARAM {Custom} \
    CONFIG.RESET_BOARD_INTERFACE {Custom} \
    CONFIG.XML_INPUT_FILE {mig_a.prj} \
] [get_ips mig_7series_0]

create_ip -name axi_clock_converter -vendor xilinx.com -library ip -version 2.1 \
          -module_name axi_clock_converter_0
set_property -dict [list \
    CONFIG.PROTOCOL    {AXI4} \
    CONFIG.ADDR_WIDTH  {30} \
    CONFIG.DATA_WIDTH  {64} \
    CONFIG.ID_WIDTH    {4} \
    CONFIG.SI_CLK.FREQ_HZ [expr {$freq * 1000000}] \
    CONFIG.MI_CLK.FREQ_HZ {200000000} \
] [get_ips axi_clock_converter_0]

create_ip -name axi_dwidth_converter -vendor xilinx.com -library ip -version 2.1 \
          -module_name axi_dwidth_converter_0
set_property -dict [list \
    CONFIG.PROTOCOL      {AXI4} \
    CONFIG.ADDR_WIDTH    {30} \
    CONFIG.SI_DATA_WIDTH {64} \
    CONFIG.MI_DATA_WIDTH {256} \
    CONFIG.SI_ID_WIDTH   {4} \
    CONFIG.SI_CLK.FREQ_HZ {200000000} \
    CONFIG.MI_CLK.FREQ_HZ {200000000} \
] [get_ips axi_dwidth_converter_0]

foreach ip {mig_7series_0 axi_clock_converter_0 axi_dwidth_converter_0} {
    generate_target {synthesis instantiation_template} [get_ips $ip]
}
# Synthesise the MIG *globally*, not as an out-of-context checkpoint: its
# PHY/reset netlist is not safe to re-optimise at the top level (an OOC
# checkpoint trips Opt 31-67 "LUT input undriven" on the `rstdiv2_sync_r`
# reset synchroniser).  The two AXI conversion IPs are plain datapath wrappers
# and stay out of context.
set mig_xci [get_files -quiet "*/mig_7series_0.xci"]
if {$mig_xci eq ""} { error "M22FPGA002: mig_7series_0.xci not found" }
set_property generate_synth_checkpoint false $mig_xci
puts "M22FPGA002 IPs generated (MIG synthesised globally)"

# ---------------------------------------------------------------------------
# DDR3 pin constraints for the top-level ports, taken from the MIG's own
# generated XDC (IOSTANDARD + PACKAGE_PIN + the DCI properties it sets).
# ---------------------------------------------------------------------------
# The IP's generated outputs live in the project's `.gen` tree; `IP_DIR`
# points at the `.srcs` copy that holds the .xci.
set mig_outdir ""
if {[catch {set mig_outdir [get_property IP_OUTPUT_DIR [get_ips mig_7series_0]]}]} {
    set mig_outdir ""
}
set mig_xdc ""
if {$mig_outdir ne ""} {
    set mig_xdc [glob -nocomplain "$mig_outdir/mig_7series_0/user_design/constraints/mig_7series_0.xdc"]
}
if {$mig_xdc eq ""} {
    set mig_outdir [string map {".srcs" ".gen"} $mig_ipdir]
    set mig_xdc [glob -nocomplain "$mig_outdir/mig_7series_0/user_design/constraints/mig_7series_0.xdc"]
}
if {$mig_xdc eq ""} { error "M22FPGA002: generated MIG XDC not found under $mig_ipdir" }

set xf [open "$here/ddr3_pins.xdc" w]
puts $xf "# Generated by vivado_ddr.tcl from the MIG IP's own constraint file."
puts $xf "# Do not edit: the MIG PRJ is the single source of the DDR3 pin data."
set fh [open $mig_xdc r]
set copied 0
foreach line [split [read $fh] "\n"] {
    set t [string trim $line]
    if {[string match "set_property PACKAGE_PIN*" $t] ||
        [string match "set_property IOSTANDARD*" $t] ||
        [string match "set_property SLEW*" $t] ||
        [string match "set_property VCCAUX_IO*" $t]} {
        if {[string match "*ddr3_*" $t]} {
            puts $xf $t
            incr copied
        }
    }
}
close $fh
close $xf
puts "M22FPGA002 ddr3 pin constraints: $copied"
add_files -fileset constrs_1 -norecurse "$here/ddr3_pins.xdc"

# Once the MIG's CMT column is fixed, the board oscillator's IBUFDS cannot share
# a clock region with this shell's MMCM; the reference board applies the same
# override to its clk_wiz input (board/genesys2/top.xdc:
# `CLOCK_DEDICATED_ROUTE BACKBONE` on clk_wiz_0/clk_in1).  Without it the
# placer aborts with Place 30-575 / "IO Clock Placer failed".
set cf [open "$here/ddr_clock.xdc" w]
puts $cf "# Generated by vivado_ddr.tcl (see the comment there)."
puts $cf "set_property CLOCK_DEDICATED_ROUTE BACKBONE \[get_nets sys_clk_ibuf\]"
close $cf
add_files -fileset constrs_1 -norecurse "$here/ddr_clock.xdc"
puts "M22FPGA002 board clock route constraint written"


# ---------------------------------------------------------------------------
# Synthesis
# ---------------------------------------------------------------------------
puts "M22FPGA002 synth_design begin"
set_property STEPS.SYNTH_DESIGN.ARGS.DIRECTIVE $synth_directive [get_runs synth_1]
launch_runs synth_1 -jobs $threads
wait_on_run synth_1
set progress [get_property PROGRESS [get_runs synth_1]]
set status   [get_property STATUS   [get_runs synth_1]]
puts "M22FPGA002 synth_1 progress=$progress status=$status"
if {$progress ne "100%"} { error "M22FPGA002: synthesis failed ($status)" }
open_run synth_1
report_utilization -file "$outdir/util_synth.rpt"
write_checkpoint -force "$outdir/synth.dcp"
close_design
if {$stop_stage == 1} {
    puts "M22FPGA002 SYNTH_OK freq=${freq}"
    exit 0
}

# ---------------------------------------------------------------------------
# Implementation
# ---------------------------------------------------------------------------
set_property STEPS.OPT_DESIGN.ARGS.DIRECTIVE   Default            [get_runs impl_1]
set_property STEPS.PLACE_DESIGN.ARGS.DIRECTIVE $place_directive   [get_runs impl_1]
set_property STEPS.ROUTE_DESIGN.ARGS.DIRECTIVE $route_directive   [get_runs impl_1]

puts "M22FPGA002 impl begin"
if {$stop_stage == 2} {
    launch_runs impl_1 -to_step opt_design -jobs $threads
    wait_on_run impl_1
    set progress [get_property PROGRESS [get_runs impl_1]]
    set status   [get_property STATUS   [get_runs impl_1]]
    puts "M22FPGA002 impl_1 (opt) progress=$progress status=$status"
    # A run stopped at opt_design reports progress=40%; only the step status
    # tells success from failure.
    if {[string first "opt_design Complete" $status] < 0} {
        error "M22FPGA002: opt_design failed ($status)"
    }
    puts "M22FPGA002 OPT_OK freq=${freq}"
    exit 0
}
launch_runs impl_1 -to_step route_design -jobs $threads
wait_on_run impl_1
set progress [get_property PROGRESS [get_runs impl_1]]
set status   [get_property STATUS   [get_runs impl_1]]
puts "M22FPGA002 impl_1 progress=$progress status=$status"
if {$progress ne "100%"} { error "M22FPGA002: implementation failed ($status)" }

open_run impl_1
set_property BITSTREAM.CONFIG.UNUSEDPIN     pulldown [current_design]
set_property BITSTREAM.GENERAL.COMPRESS      true     [current_design]
set_property BITSTREAM.CONFIG.SPI_BUSWIDTH   4        [current_design]
set_property BITSTREAM.CONFIG.CONFIGRATE     50       [current_design]
set_property BITSTREAM.CONFIG.SPI_FALL_EDGE  YES      [current_design]
set_property CONFIG_VOLTAGE                  3.3      [current_design]
set_property CFGBVS                          VCCO     [current_design]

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
puts "M22FPGA002 write_bitstream done $bitfile"

puts "M22FPGA002 FLOW_OK freq=${freq}"
