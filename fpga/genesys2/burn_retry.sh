#!/bin/bash
# burn_retry.sh — program the Genesys2 bitstream and run the UART bring-up,
# retrying up to N times (default 3).  Stops and asks for a human decision when
# every attempt fails (user 2026-12-03: "自动重烧可以设个次数，比如 3 次").
#
# Why retry: the TSI receive path has no resync (ISS-548), so a single mis-framed
# byte or a wedged UART FSM strands the link until the FPGA is reconfigured.
# Re-programming is a full reconfiguration and is the only remote recovery.
#
# usage (on the burner, inside the attempt directory):
#   ./burn_retry.sh --bit top_genesys2_50mhz.bit --tty /dev/ttyUSB0 \
#                   [--host ./dadao_tsi_host] [--attempts N] [--log DIR]
#
# requires: vivado_lab (Vivado Lab Edition) on PATH, program.tcl next to the bit.
#
# exit: 0 = link verified; 2 = usage/input error; 3 = every attempt failed
#       (the caller must escalate to the user).
set -u

BIT=""
TTY=""
HOST="./dadao_tsi_host"
ATTEMPTS=3
LOGDIR=""

while [ $# -gt 0 ]; do
    case "$1" in
        --bit) BIT=${2:-}; shift 2 || exit 2;;
        --tty) TTY=${2:-}; shift 2 || exit 2;;
        --host) HOST=${2:-}; shift 2 || exit 2;;
        --attempts) ATTEMPTS=${2:-}; shift 2 || exit 2;;
        --log) LOGDIR=${2:-}; shift 2 || exit 2;;
        -h|--help) sed -n '2,20p' "$0"; exit 0;;
        *) echo "burn_retry: unknown argument: $1" >&2; exit 2;;
    esac
done

[ -n "$BIT" ] || { echo "burn_retry: --bit is required" >&2; exit 2; }
[ -f "$BIT" ] || { echo "burn_retry: bitstream not found: $BIT" >&2; exit 2; }
[ -n "$TTY" ] || { echo "burn_retry: --tty is required" >&2; exit 2; }
[ -f program.tcl ] || { echo "burn_retry: program.tcl not found (run from the attempt directory)" >&2; exit 2; }
[ -f uart_bringup.sh ] || { echo "burn_retry: uart_bringup.sh not found" >&2; exit 2; }
[ -x "$HOST" ] || { echo "burn_retry: host tool not executable: $HOST" >&2; exit 2; }
case "$ATTEMPTS" in ''|*[!0-9]*) echo "burn_retry: --attempts must be a positive integer" >&2; exit 2;; esac
[ "$ATTEMPTS" -ge 1 ] || { echo "burn_retry: --attempts must be >= 1" >&2; exit 2; }

LOGDIR=${LOGDIR:-logs}
mkdir -p "$LOGDIR" || exit 2

# Locate vivado_lab: PATH first, then the usual install roots (the burner keeps
# Vivado Lab under /tools/Xilinx/<version>/Vivado_Lab).
VIVADO_LAB=""
if command -v vivado_lab >/dev/null 2>&1; then
    VIVADO_LAB=$(command -v vivado_lab)
elif [ -n "${XILINX_VIVADO_LAB:-}" ] && [ -x "$XILINX_VIVADO_LAB/bin/vivado_lab" ]; then
    VIVADO_LAB="$XILINX_VIVADO_LAB/bin/vivado_lab"
else
    VIVADO_LAB=$(ls -d /tools/Xilinx/*/Vivado_Lab/bin/vivado_lab 2>/dev/null | sort -V | tail -1)
fi
[ -n "$VIVADO_LAB" ] && [ -x "$VIVADO_LAB" ] || {
    echo "burn_retry: vivado_lab not found (PATH, \$XILINX_VIVADO_LAB, /tools/Xilinx/*/Vivado_Lab)" >&2
    exit 2
}

stamp() { date '+%Y-%m-%d %H:%M:%S'; }

n=1
while [ "$n" -le "$ATTEMPTS" ]; do
    echo "=== attempt $n/$ATTEMPTS  $(stamp)"

    echo "--- program"
    if ! "$VIVADO_LAB" -mode batch -nojournal -log "$LOGDIR/program-$n.log" \
            -source program.tcl -tclargs "$BIT" > "$LOGDIR/program-$n.stdout" 2>&1; then
        echo "attempt $n: program failed (see $LOGDIR/program-$n.log)"
    elif ! grep -q 'PROGRAM OK' "$LOGDIR/program-$n.log"; then
        echo "attempt $n: program did not report PROGRAM OK"
    else
        echo "attempt $n: PROGRAM OK"

        echo "--- bring-up"
        if ./uart_bringup.sh --tty "$TTY" --host "$HOST" > "$LOGDIR/bringup-$n.log" 2>&1; then
            echo "attempt $n: LINK VERIFIED"
            tail -n 3 "$LOGDIR/bringup-$n.log"
            exit 0
        fi
        echo "attempt $n: bring-up failed (tail follows)"
        tail -n 5 "$LOGDIR/bringup-$n.log"
    fi

    n=$((n + 1))
done

cat >&2 <<EOF
burn_retry: all $ATTEMPTS attempts failed at $(stamp).
  logs: $LOGDIR/program-*.log, $LOGDIR/bringup-*.log
  next: ask the user (power cycle / cable check / new bitstream) -- do not keep retrying.
EOF
exit 3
