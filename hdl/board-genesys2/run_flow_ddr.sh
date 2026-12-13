#!/bin/bash
# Node-side runner for the DDR3/MIG board build.  Invoked from build.sh --ddr.
#
# usage: run_flow_ddr.sh <freq_mhz> <threads> [synth_dir] [place_dir] [route_dir] [top]
#
# Runs in the payload directory: filelist.f, the wrapper, the XDC, dpi_stubs.sv,
# mem_reset_control.v, mig_a.prj and vivado_ddr.tcl must be alongside this
# script.  Unlike run_flow.sh this is a Vivado *project* flow (the MIG and the
# AXI conversion IPs need out-of-context synthesis runs).
set -u
here=$(cd "$(dirname "$0")" && pwd)
freq=${1:-50}
threads=${2:-32}
synth_dir=${3:-runtimeoptimized}
place_dir=${4:-AltSpreadLogic_high}
route_dir=${5:-Explore}
top=${6:-top_genesys2_vast}

cd "$here" || exit 90
mkdir -p logs out
export XILINXD_LICENSE_FILE=/tools/Xilinx_lic/vivado_lic2037.lic
# shellcheck disable=SC1091
. /tools/Xilinx/2025.1/Vivado/settings64.sh

start=$(date +%s)
vivado -mode batch -nojournal -log "logs/vivado_ddr_${freq}mhz.log" \
       -source vivado_ddr.tcl \
       -tclargs "$freq" "$here/out" "$threads" "$synth_dir" "$place_dir" "$route_dir" 0 "$top" \
       > "logs/stdout_ddr_${freq}mhz.log" 2>&1
rc=$?
end=$(date +%s)
echo "$rc" > "logs/vivado_ddr_${freq}mhz.EXIT"
echo "$((end - start))" > "logs/seconds_ddr_${freq}mhz.txt"
exit $rc
