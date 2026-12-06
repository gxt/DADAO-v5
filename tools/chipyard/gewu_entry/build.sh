#!/usr/bin/env bash
# Build the m19-chipyard-043 entry-window bench.
#
#   bash tools/chipyard/gewu_entry/build.sh BUILDDIR SRC
#
# BUILDDIR  where the Verilator model and the executable are written
# SRC       the WumingVastConfig gen-collateral directory (it must contain
#           GewuFile.sv; `make verilog CONFIG=WumingVastConfig` produces it)
#
# The bench drives the *generated* GewuFile, so no Scala harness is needed.
set -u
set -o pipefail

ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
BUILD=${1:?usage: build.sh BUILDDIR SRC}
SRC=${2:?usage: build.sh BUILDDIR SRC}
HERE=$(cd "$(dirname "$0")" && pwd -P)
VERILATOR=${VERILATOR:-$ROOT/.work/conda/chipyard/bin/verilator}
SRC=$(cd "$SRC" 2>/dev/null && pwd -P) || {
    echo "build.sh: source dir $2 does not exist" >&2
    exit 2
}

if [ ! -x "$VERILATOR" ]; then
    echo "build.sh: verilator not found at $VERILATOR" >&2
    exit 2
fi
if [ ! -f "$SRC/GewuFile.sv" ]; then
    echo "build.sh: $SRC/GewuFile.sv is missing (run 'make verilog CONFIG=WumingVastConfig')" >&2
    exit 2
fi

mkdir -p "$BUILD"
cd "$BUILD" || exit 2
"$VERILATOR" --cc --exe --build -Wno-fatal -Wno-lint --top-module GewuFile \
    -Mdir "$BUILD/obj_dir" -o "$BUILD/VGewuFile" \
    --CFLAGS "-O2 -std=c++17" \
    "$SRC/GewuFile.sv" "$HERE/tb_gewu_entry.cpp"
rc=$?
if [ $rc -ne 0 ]; then
    echo "build.sh: verilator build failed (rc=$rc)" >&2
    exit $rc
fi
echo "build.sh: bench at $BUILD/VGewuFile"
