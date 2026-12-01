#!/usr/bin/env bash
# Build the DADAO Tiny host tool (M19 infra-003).
#
# Finds the chipyard runtime ($RISCV: include/fesvr + lib/libfesvr.a) and the
# chipyard source tree (testchipip UART reference sources), then links the
# tool into $HOST_BUILD_DIR (default: <repo>/.work/build/host).
# Never installs into a shared prefix and never edits the Makefile.
set -euo pipefail

ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || {
  echo "build.sh: not inside a git worktree" >&2
  exit 2
}
cd "$ROOT"
MAIN=$(git -C "$ROOT" worktree list --porcelain | awk '/^worktree /{print $2; exit}')

die() { echo "build.sh: ERROR: $*" >&2; exit 1; }

# --- locate $RISCV runtime -------------------------------------------------
riscv_candidates=()
[ -n "${RISCV:-}" ] && riscv_candidates+=("$RISCV")
riscv_candidates+=(
  "$ROOT/.work/conda/chipyard/riscv-tools"
  "$ROOT/.work/source/chipyard/.conda-env/riscv-tools"
  "$ROOT/.work/conda/chipyard"
)
if [ -n "$MAIN" ] && [ "$MAIN" != "$ROOT" ]; then
  riscv_candidates+=(
    "$MAIN/.work/conda/chipyard/riscv-tools"
    "$MAIN/.work/source/chipyard/.conda-env/riscv-tools"
    "$MAIN/.work/conda/chipyard"
  )
fi

RISCV_DIR=""
for cand in "${riscv_candidates[@]}"; do
  if [ -f "$cand/include/fesvr/memif.h" ] && [ -f "$cand/lib/libfesvr.a" ]; then
    RISCV_DIR="$cand"
    break
  fi
done
[ -n "$RISCV_DIR" ] || die "no \$RISCV runtime with include/fesvr/memif.h and lib/libfesvr.a (tried: ${riscv_candidates[*]}); set RISCV=..."

# --- locate chipyard source tree ------------------------------------------
chipyard_candidates=()
[ -n "${CHIPYARD_SRC:-}" ] && chipyard_candidates+=("$CHIPYARD_SRC")
chipyard_candidates+=("$ROOT/.work/source/chipyard")
if [ -n "$MAIN" ] && [ "$MAIN" != "$ROOT" ]; then
  chipyard_candidates+=("$MAIN/.work/source/chipyard")
fi

CHIPYARD_DIR=""
for cand in "${chipyard_candidates[@]}"; do
  if [ -f "$cand/generators/testchipip/uart_tsi/testchip_uart_tsi.cc" ] &&
     [ -f "$cand/generators/testchipip/src/main/resources/testchipip/csrc/testchip_tsi.cc" ] &&
     [ -f "$cand/generators/testchipip/src/main/resources/testchipip/csrc/testchip_htif.cc" ]; then
    CHIPYARD_DIR="$cand"
    break
  fi
done
[ -n "$CHIPYARD_DIR" ] || die "no chipyard source tree with testchipip UART sources (tried: ${chipyard_candidates[*]}); set CHIPYARD_SRC=..."

# --- build ----------------------------------------------------------------
HOST_BUILD_DIR=${HOST_BUILD_DIR:-"$ROOT/.work/build/host"}
mkdir -p "$HOST_BUILD_DIR"
OUT="$(cd "$HOST_BUILD_DIR" && pwd)/dadao_tsi_host"

CXX=${CXX:-g++}
"$CXX" -O2 -std=c++17 -Wall -Wextra \
  -I"$ROOT/tools/host" -I"$RISCV_DIR/include" \
  "$ROOT/tools/host/dadao_tsi_host.cc" \
  "$ROOT/tools/host/dadao_semi.cc" \
  "$ROOT/tools/host/dadao_memif.cc" \
  "$ROOT/tools/host/tsi_transport.cc" \
  -L"$RISCV_DIR/lib" -lfesvr -lpthread \
  -o "$OUT"

echo "RISCV=$RISCV_DIR"
echo "CHIPYARD_SRC=$CHIPYARD_DIR"
echo "dadao_tsi_host=$OUT"
