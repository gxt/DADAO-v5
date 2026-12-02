# Genesys2 programming script - documented only, NOT executed by this task.
#
# usage (when a board is attached and the user is present):
#   vivado -mode batch -nojournal -log program.log \
#          -source program.tcl -tclargs <bitfile>
#
# Programming hardware is a user-present operation; m19-fpga-002 only builds
# the bitstream.

set bitfile [expr {[llength $argv] > 0 ? [lindex $argv 0] : "out/top_genesys2_50mhz.bit"}]
if {![file exists $bitfile]} {
    puts "PROGRAM ERROR: bitstream not found: $bitfile"
    exit 2
}

open_hw_manager
connect_hw_server
open_hw_target

set dev [lindex [get_hw_devices] 0]
current_hw_device $dev
refresh_hw_device -update_hw_probes false $dev

set_property PROGRAM.FILE $bitfile $dev
program_hw_devices $dev
refresh_hw_device $dev
puts "PROGRAM OK: $bitfile -> $dev"
close_hw_target
disconnect_hw_server
close_hw_manager
