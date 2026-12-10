# Genesys2 programming script.
#
# usage:
#   vivado_lab -mode batch -nojournal -log program.log \
#          -source program.tcl -tclargs <bitfile>
#
# The JTAG `hw_target` name is not stable: the same board can enumerate as
# `.../Digilent/200300B18E35` (stale/ghost) and `.../Digilent/200300B18E35B`.
# Opening the first one can report "No devices detected" while the second
# works.  Never hard-code the serial: try every target, keep the first one
# whose device list contains an xc7k325t, and print the skipped ones.

set bitfile [expr {[llength $argv] > 0 ? [lindex $argv 0] : "out/top_genesys2_50mhz.bit"}]
if {![file exists $bitfile]} {
    puts "PROGRAM ERROR: bitstream not found: $bitfile"
    exit 2
}

open_hw_manager
catch {disconnect_hw_server}
connect_hw_server

set chosen_target ""
set chosen_dev ""
foreach target [get_hw_targets] {
    if {[catch {open_hw_target $target} err]} {
        puts "PROGRAM SKIP target $target: $err"
        catch {close_hw_target}
        continue
    }
    set devs ""
    catch {set devs [get_hw_devices]}
    foreach dev $devs {
        if {[string match "xc7k325t*" $dev]} {
            set chosen_target $target
            set chosen_dev $dev
            break
        }
    }
    if {$chosen_dev ne ""} {
        puts "PROGRAM TARGET: $target -> $chosen_dev"
        break
    }
    puts "PROGRAM SKIP target $target: no xc7k325t device (devs: $devs)"
    catch {close_hw_target}
}

if {$chosen_dev eq ""} {
    puts "PROGRAM ERROR: no openable hw_target with an xc7k325t device"
    catch {disconnect_hw_server}
    catch {close_hw_manager}
    exit 3
}

current_hw_device $chosen_dev
refresh_hw_device -update_hw_probes false $chosen_dev

set_property PROGRAM.FILE $bitfile $chosen_dev
program_hw_devices $chosen_dev
refresh_hw_device $chosen_dev
puts "PROGRAM OK: $bitfile -> $chosen_dev"
close_hw_target
disconnect_hw_server
close_hw_manager
