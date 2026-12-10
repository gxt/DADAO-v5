#!/bin/bash
# Node-side runner for one board build.  Invoked from build.sh or ssh.
#
# usage: run_flow.sh <freq_mhz> <threads> [synth_dir] [place_dir] [route_dir] [top]
#
# Runs in the payload directory: filelist.f, the wrapper, the XDC, dpi_stubs.sv
# and vivado.tcl must be alongside this script.
set -u
here=$(cd "$(dirname "$0")" && pwd)
freq=${1:-50}
threads=${2:-32}
synth_dir=${3:-runtimeoptimized}
place_dir=${4:-AltSpreadLogic_high}
route_dir=${5:-Explore}
top=${6:-top_genesys2}

cd "$here" || exit 90
mkdir -p logs out
export XILINXD_LICENSE_FILE=/tools/Xilinx_lic/vivado_lic2037.lic
# shellcheck disable=SC1091
. /tools/Xilinx/2025.1/Vivado/settings64.sh

start=$(date +%s)
vivado -mode batch -nojournal -log "logs/vivado_${freq}mhz.log" \
       -source vivado.tcl \
       -tclargs "$freq" "$here/out" "$threads" "$synth_dir" "$place_dir" "$route_dir" 0 "$top" \
       > "logs/stdout_${freq}mhz.log" 2>&1
rc=$?
end=$(date +%s)
echo "$rc" > "logs/vivado_${freq}mhz.EXIT"
echo "$((end - start))" > "logs/seconds_${freq}mhz.txt"
exit $rc
