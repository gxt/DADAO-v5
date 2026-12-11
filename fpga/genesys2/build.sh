#!/bin/bash
# Package the chipyard WumingTinyFPGAConfig Verilog + this board directory into a
# self-checking payload and run the Genesys2 Vivado flow on a build node.
#
# The payload contains only generated Verilog, the board wrapper/XDC, the DPI
# stubs, the flow scripts and a manifest.  It is never unpacked into a source
# tree or a node git repository (Process-07 §5c).
#
# usage:
#   fpga/genesys2/build.sh --gen-dir <gen-collateral> [options]
#
# required:
#   --gen-dir DIR      chipyard gen-collateral directory, normally
#                      <private-chipyard>/sims/verilator/generated-src/
#                      chipyard.harness.TestHarness.WumingTinyFPGAConfig/gen-collateral
#
# options:
#   --freq N           core clock in MHz (default 50)
#   --node HOST        build node (default server207)
#   --threads N        Vivado maxThreads (default 32)
#   --out-dir DIR      local directory for the retrieved out/ tree
#   --place-dir D      place_design -directive (default AltSpreadLogic_high)
#   --route-dir D      route_design -directive (default Explore)
#   --synth-dir D      synth_design -directive (default runtimeoptimized)
#   --top NAME         board wrapper module/file (default top_genesys2;
#                      use top_genesys2_vast for WumingVastFPGAConfig)
#   --ddr              build the DDR3/MIG project flow (vivado_ddr.tcl) instead
#                      of the non-project flow; stages mig_a.prj,
#                      mem_reset_control.v and run_flow_ddr.sh
#   --keep             keep the node payload directory (default: remove it)
#
# The node directory is ~/m19/<payload-id>/<freq>/.  The payload id is the
# first 12 hex digits of the md5 of payload.manifest.
set -euo pipefail

ROOT=$(git rev-parse --show-toplevel) || exit 2
cd "$ROOT"

GEN_DIR=""
FREQ=50
NODE=${NODE:-server207}
THREADS=${THREADS:-32}
OUT_DIR=""
PLACE_DIR=""
ROUTE_DIR=""
SYNTH_DIR=runtimeoptimized
TOP=top_genesys2
KEEP=0
STAGE_ONLY=0
STAGE_DIR=""
DDR=0

while [ $# -gt 0 ]; do
    case "$1" in
        --gen-dir)   GEN_DIR=$2; shift 2;;
        --freq)      FREQ=$2; shift 2;;
        --node)      NODE=$2; shift 2;;
        --threads)   THREADS=$2; shift 2;;
        --out-dir)   OUT_DIR=$2; shift 2;;
        --place-dir) PLACE_DIR=$2; shift 2;;
        --route-dir) ROUTE_DIR=$2; shift 2;;
        --synth-dir) SYNTH_DIR=$2; shift 2;;
        --top)       TOP=$2; shift 2;;
        --ddr)       DDR=1; shift;;
        --keep)      KEEP=1; shift;;
        --stage-only) STAGE_ONLY=1; shift;;
        --stage-dir)  STAGE_DIR=$2; shift 2;;
        -h|--help)   sed -n '2,36p' "$0"; exit 0;;
        *) echo "build.sh: unknown argument: $1" >&2; exit 2;;
    esac
done

# The Vast shell instantiates the DDR3/MIG subsystem, so it only builds with
# the project flow.  Catch the mismatch here instead of at elaboration.
if [ "$TOP" = top_genesys2_vast ] && [ "$DDR" -eq 0 ]; then
    echo "build.sh: --top $TOP needs --ddr (the Vast shell instantiates the MIG)" >&2
    exit 2
fi
[ -n "$GEN_DIR" ] || { echo "build.sh: --gen-dir is required" >&2; exit 2; }
[ -d "$GEN_DIR" ] || { echo "build.sh: gen dir not found: $GEN_DIR" >&2; exit 2; }
case "$FREQ" in
    50|100) ;;
    *) echo "build.sh: --freq must be 50 or 100 (MMCM VCO is 1000 MHz)" >&2; exit 2;;
esac
# Placement default is AltSpreadLogic_high: the plain Default placer leaves
# 262 node overlaps at 100 MHz and route_design aborts, and at 50 MHz it is
# also the best measured directive (m19-fpga-003).  100 MHz is reported as a
# non-closing extra data point; it still needs the same place directive.
: "${PLACE_DIR:=AltSpreadLogic_high}"
: "${ROUTE_DIR:=Explore}"

HERE=$(cd "$(dirname "$0")" && pwd)
STAGE_ROOT="$ROOT/.work/fpga/m19-fpga-002"
mkdir -p "$STAGE_ROOT"
STAGE=$(mktemp -d "$STAGE_ROOT/stage.XXXXXX")
trap 'rm -rf "$STAGE"' EXIT

mkdir -p "$STAGE/gen-collateral" "$STAGE/logs" "$STAGE/out"
[ -f "$HERE/$TOP.v" ] || { echo "build.sh: no wrapper $HERE/$TOP.v" >&2; exit 2; }
if [ "$DDR" -eq 1 ]; then
    cp "$HERE/$TOP.v" "$HERE/dpi_stubs.sv" "$HERE/genesys2.xdc" \
       "$HERE/mem_reset_control.v" "$HERE/mig_a.prj" \
       "$HERE/vivado_ddr.tcl" "$HERE/run_flow_ddr.sh" "$STAGE/"
    chmod +x "$STAGE/run_flow_ddr.sh"
    FLOW_SCRIPT=run_flow_ddr.sh
else
    cp "$HERE/$TOP.v" "$HERE/dpi_stubs.sv" "$HERE/genesys2.xdc" \
       "$HERE/vivado.tcl" "$HERE/run_flow.sh" "$STAGE/"
    chmod +x "$STAGE/run_flow.sh"
    FLOW_SCRIPT=run_flow.sh
fi

# Copy the synthesizable gen-collateral subset.  TestHarness/testbench files,
# Verilator model memories, and the DPI-C black-box modules themselves are
# excluded; dpi_stubs.sv supplies pin-compatible replacements.
python3 - "$GEN_DIR" "$STAGE" "$TOP" <<'PY'
import glob
import os
import re
import shutil
import sys

gen_dir, stage, top = sys.argv[1], sys.argv[2], sys.argv[3]
drop = re.compile(
    r"^(TestHarness\.sv"
    r"|.*_TestHarness_UNIQUIFIED\.(sv|v)"
    r"|TestDriver\.v"
    r"|Sim(TSI|JTAG|UART)\.v"
    r"|ClockSourceAtFreqMHz\.v"
    r"|WumingLoadMem\.v|WumingSemi\.v"
    r"|chipyard\.harness\..*\.model\.mems\.v)$")
files = sorted(glob.glob(os.path.join(gen_dir, "*.sv")) +
               glob.glob(os.path.join(gen_dir, "*.v")))
sel = [f for f in files if not drop.match(os.path.basename(f))]
if not sel:
    sys.exit("build.sh: no .sv/.v files in %s" % gen_dir)
for f in sel:
    shutil.copy2(f, os.path.join(stage, "gen-collateral", os.path.basename(f)))
with open(os.path.join(stage, "filelist.f"), "w") as fh:
    for f in sel:
        fh.write("gen-collateral/%s\n" % os.path.basename(f))
    fh.write(top + ".v\n")
    fh.write("dpi_stubs.sv\n")
print("build.sh: payload netlist files: %d gen-collateral + 1 stub" % len(sel))
PY

# Payload identity.
(
    cd "$STAGE"
    find . -type f -not -name payload.manifest -print0 \
        | sort -z | xargs -0 md5sum > payload.manifest
)
PAYLOAD_ID=$(md5sum "$STAGE/payload.manifest" | cut -c1-12)
REMOTE="~/m19/$PAYLOAD_ID/$FREQ"

if [ -n "$STAGE_DIR" ]; then
    rm -rf "$STAGE_DIR"
    cp -a "$STAGE" "$STAGE_DIR"
    echo "build.sh: payload $PAYLOAD_ID staged locally at $STAGE_DIR"
    exit 0
fi

echo "build.sh: payload $PAYLOAD_ID freq=$FREQ node=$NODE"
ssh "$NODE" "mkdir -p $REMOTE"
tar -C "$STAGE" -cf - . | ssh "$NODE" "tar -C $REMOTE -xf -"
ssh "$NODE" "cd $REMOTE && md5sum -c payload.manifest >/dev/null" \
    || { echo "build.sh: payload checksum mismatch on $NODE" >&2; exit 3; }

if [ -n "$STAGE_DIR" ]; then
    rm -rf "$STAGE_DIR"
    cp -a "$STAGE" "$STAGE_DIR"
    echo "build.sh: staged payload copied to $STAGE_DIR"
    exit 0
fi

if [ "$STAGE_ONLY" -eq 1 ]; then
    echo "build.sh: staged at $NODE:$REMOTE (not run)"
    exit 0
fi

set +e
ssh "$NODE" "cd $REMOTE && ./$FLOW_SCRIPT $FREQ $THREADS '$SYNTH_DIR' '$PLACE_DIR' '$ROUTE_DIR' '$TOP'"
RC=$?
set -e

OUT_DIR=${OUT_DIR:-$ROOT/.work/fpga/m19-fpga-002/$PAYLOAD_ID/$FREQ}
mkdir -p "$OUT_DIR"
ssh "$NODE" "cd $REMOTE && tar -cf - out logs" | tar -C "$OUT_DIR" -xf -

if [ "$KEEP" -eq 0 ]; then
    ssh "$NODE" "rm -rf $REMOTE"
else
    echo "build.sh: kept $NODE:$REMOTE"
fi

echo "build.sh: vivado rc=$RC, results in $OUT_DIR"
exit $RC
