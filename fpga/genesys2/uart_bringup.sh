#!/bin/bash
# Genesys2 TSI-over-UART bring-up checks (m19-fpga-004).
#
# This script talks to a **programmed board**.  It must be run by the user
# with the board attached: program out/top_genesys2_50mhz.bit, connect the
# USB-UART cable, then run this script.  It never programs, resets or powers
# the board itself.
#
# usage:
#   fpga/genesys2/uart_bringup.sh --tty /dev/ttyUSB0 [options]
#
# options:
#   --tty DEV            USB-UART character device (required for a real run)
#   --host PATH          dadao_tsi_host binary (default: build.sh output)
#   --reads N            consecutive VERSION reads (default 10, must be >= 10)
#   --pattern-bytes N    write/read-back size in bytes (default 256, min 256)
#   --check-plan         validate the plan/host and print it; do not open a tty
#   -h, --help
#
# A real run holds `flock -w 900 .dadao/board.lock` (same inode as
# board_common.Board) for the whole TSI sequence.  A nested call (from
# burn_retry.sh) inherits DADAO_BOARD_LOCK_HELD=1 and skips re-locking.  On a
# bare burner set DADAO_BOARD_LOCK=/path/to/main/repo/.dadao/board.lock.
#
# Expected board state: freshly programmed/reset, main SRAM at 0xffff_ff00_0000
# (VERSION at +0x0 is 0), UARTToSerial at 115200 baud (div = 434 at 50 MHz).
set -u
ORIG_ARGS=("$@")

READS=10
PATTERN_BYTES=256
TTY=""
HOST=""
CHECK_PLAN=0

while [ $# -gt 0 ]; do
    case "$1" in
        --tty) TTY=${2:-}; shift 2 || { echo "uart_bringup: --tty needs a value" >&2; exit 2; };;
        --host) HOST=${2:-}; shift 2 || { echo "uart_bringup: --host needs a value" >&2; exit 2; };;
        --reads) READS=${2:-}; shift 2 || { echo "uart_bringup: --reads needs a value" >&2; exit 2; };;
        --pattern-bytes) PATTERN_BYTES=${2:-}; shift 2 || { echo "uart_bringup: --pattern-bytes needs a value" >&2; exit 2; };;
        --check-plan) CHECK_PLAN=1; shift;;
        -h|--help) sed -n '2,30p' "$0"; exit 0;;
        *) echo "uart_bringup: unknown argument: $1" >&2; exit 2;;
    esac
done

case "$READS" in ''|*[!0-9]*) echo "uart_bringup: --reads must be an integer" >&2; exit 2;; esac
case "$PATTERN_BYTES" in ''|*[!0-9]*) echo "uart_bringup: --pattern-bytes must be an integer" >&2; exit 2;; esac
[ "$READS" -ge 10 ] || { echo "uart_bringup: --reads must be >= 10" >&2; exit 2; }
[ "$PATTERN_BYTES" -ge 256 ] || { echo "uart_bringup: --pattern-bytes must be >= 256" >&2; exit 2; }
[ $((PATTERN_BYTES % 4)) -eq 0 ] || { echo "uart_bringup: --pattern-bytes must be 4-byte aligned" >&2; exit 2; }

# The board check may run on a burner host that has no repo checkout: in that
# case the caller must pass --host explicitly and we stay in the current dir.
# Keep the absolute script path: we `cd "$ROOT"` below, and a re-exec under
# flock must still find this script.
SELF=$(cd "$(dirname "$0")" && pwd -P)/$(basename "$0")
ROOT=$(git rev-parse --show-toplevel 2>/dev/null || true)
if [ -n "$ROOT" ]; then
    cd "$ROOT" || exit 2
fi
LOCK_PATH=${DADAO_BOARD_LOCK:-}
if [ -z "$LOCK_PATH" ] && [ -n "$ROOT" ] && [ -d "$ROOT/.dadao" ]; then
    LOCK_PATH="$ROOT/.dadao/board.lock"
fi
if [ -z "$HOST" ]; then
    [ -n "$ROOT" ] || {
        echo "uart_bringup: --host is required outside a git worktree" >&2
        exit 2
    }
    HOST="$ROOT/.work/build/host/dadao_tsi_host"
fi
[ -x "$HOST" ] || { echo "uart_bringup: host tool not executable: $HOST (run tools/host/build.sh)" >&2; exit 2; }
command -v python3 >/dev/null 2>&1 || { echo "uart_bringup: python3 not found" >&2; exit 2; }

PLAN_TAG="reads=$READS pattern=$PATTERN_BYTES"
if [ "$CHECK_PLAN" -eq 1 ]; then
    echo "PLAN host=$HOST $PLAN_TAG"
    echo "PLAN version: $HOST --transport=uart:<tty>:115200 --read=0x0@8 (x$READS, expect 0000000000000000)"
    echo "PLAN write/read: $HOST --transport=uart:<tty>:115200 --write=<pattern>@0x10000 --read=0x10000@$PATTERN_BYTES"
    echo "PLAN whitelist: --write=<pattern>@0x40000 (expect rc=2 and an empty --trace)"
    echo "PLAN baud mismatch: --transport=uart:<tty>:9600 --read=0x0@8 --uart-timeout-ms=2000 (expect rc=2)"
    echo "PLAN missing tty: --transport=uart:/dev/dadao-no-such-tty:115200 (expect rc=2)"
    echo "PLAN lock=${LOCK_PATH:-unresolved} held=${DADAO_BOARD_LOCK_HELD:-0}"
    echo "PLAN lock_canonical=$(readlink -f "${LOCK_PATH:-/nonexistent}" 2>/dev/null || printf '%s' "${LOCK_PATH:-unresolved}")"
    exit 0
fi

[ -n "$TTY" ] || { echo "uart_bringup: --tty is required for a board run" >&2; exit 2; }
[ -c "$TTY" ] || { echo "uart_bringup: not a character device: $TTY" >&2; exit 2; }

# Board access starts here: hold the shared lock for the whole TSI sequence.
# burn_retry.sh already holds it and exports DADAO_BOARD_LOCK_HELD=1; taking
# the same flock again would deadlock a nested call.
[ -n "$LOCK_PATH" ] || {
    echo "uart_bringup: cannot resolve .dadao/board.lock; set DADAO_BOARD_LOCK" >&2
    exit 2
}
[ -d "$(dirname "$LOCK_PATH")" ] || {
    echo "uart_bringup: board lock directory missing: $(dirname "$LOCK_PATH") (set DADAO_BOARD_LOCK)" >&2
    exit 2
}
if [ "${DADAO_BOARD_LOCK_HELD:-0}" != "1" ]; then
    command -v flock >/dev/null 2>&1 || {
        echo "uart_bringup: flock not found (util-linux)" >&2
        exit 2
    }
    echo "uart_bringup: acquiring board lock $LOCK_PATH"
    DADAO_BOARD_LOCK_HELD=1 flock -w 900 -E 75 "$LOCK_PATH" "$SELF" "${ORIG_ARGS[@]}"
    rc=$?
    if [ "$rc" -eq 75 ]; then
        echo "uart_bringup: board lock busy for 900s: $LOCK_PATH" >&2
        exit 2
    fi
    exit "$rc"
fi

# Temp scratch: prefer the repo convention when it exists, else the system tmp
# (the burner host has no /tmp/opencode).
if [ -d /tmp/opencode ]; then TMPBASE=/tmp/opencode; else TMPBASE=${TMPDIR:-/tmp}; fi
TMP=$(mktemp -d "$TMPBASE"/m19-uart-bringup.XXXXXX) || exit 2
trap 'rm -rf "$TMP"' EXIT

python3 - "$TMP/pattern.bin" "$PATTERN_BYTES" <<'PY'
import sys
path, size = sys.argv[1], int(sys.argv[2])
with open(path, "wb") as fh:
    fh.write(bytes(i & 0xff for i in range(size)))
PY
PATTERN_HEX=$(python3 - "$TMP/pattern.bin" <<'PY'
import sys
print(open(sys.argv[1], "rb").read().hex())
PY
)

PASS=0
FAIL=0
check() {
    name=$1; expected=$2; actual=$3
    if [ "$expected" = "$actual" ]; then
        echo "[PASS] $name expected=$expected actual=$actual rc=0"
        PASS=$((PASS + 1))
    else
        echo "[FAIL] $name expected=$expected actual=$actual rc=1"
        FAIL=$((FAIL + 1))
    fi
}

# Run one host command; stdout -> $OUT_FILE, stderr -> $ERR_FILE, rc -> $RC.
run_host() {
    : > "$TMP/out"; : > "$TMP/err"
    "$HOST" "$@" > "$TMP/out" 2> "$TMP/err"
    RC=$?
    OUT=$(cat "$TMP/out")
    ERR=$(cat "$TMP/err")
}

echo "uart_bringup: tty=$TTY host=$HOST $PLAN_TAG"

# 1. Consecutive VERSION reads.  A freshly reset Tiny SRAM has VERSION == 0.
version_ok=1
for i in $(seq 1 "$READS"); do
    run_host --transport="uart:$TTY:115200" --read=0x0@8 --uart-timeout-ms=5000
    line=$(printf '%s\n' "$OUT" | awk '/^READ /{print; exit}')
    hex=$(printf '%s\n' "$line" | awk '{print $4}')
    if [ "$RC" -ne 0 ] || [ "$hex" != "0000000000000000" ]; then
        version_ok=0
        echo "[FAIL] version.read[$i] rc=$RC line='$line' err='$ERR'"
        break
    fi
done
check "version.read_x$READS" "all 0000000000000000 rc=0" \
      "$([ "$version_ok" -eq 1 ] && echo 'all 0000000000000000 rc=0' || echo 'mismatch')"

# 2. Raw SRAM write + read-back (no release).
run_host --transport="uart:$TTY:115200" --write="$TMP/pattern.bin@0x10000" \
         --read="0x10000@$PATTERN_BYTES" --trace="$TMP/write.trace"
line=$(printf '%s\n' "$OUT" | awk '/^READ /{print; exit}')
hex=$(printf '%s\n' "$line" | awk '{print $4}')
check "write_readback.rc" 0 "$RC"
check "write_readback.bytes" "$PATTERN_HEX" "$hex"

# 3. Whitelist: a write at 0x40000 (first address past the 256 KiB Tiny SRAM;
#    BootROM/hmon are likewise outside the whitelist) must fail before any
#    transfer and leave the trace empty.
run_host --transport="uart:$TTY:115200" --write="$TMP/pattern.bin@0x40000" \
         --trace="$TMP/whitelist.trace"
check "whitelist.rc" 2 "$RC"
check "whitelist.message" 1 "$(printf '%s' "$ERR" | grep -c 'outside the Tiny SRAM')"
check "whitelist.trace_bytes" 0 "$(wc -c < "$TMP/whitelist.trace" 2>/dev/null || echo missing)"

# 4. Baud mismatch: the RTL runs at 115200, so 9600 must not return a word.
run_host --transport="uart:$TTY:9600" --read=0x0@8 --uart-timeout-ms=2000
check "baud_mismatch.rc" 2 "$RC"
check "baud_mismatch.timeout" 1 "$(printf '%s' "$ERR" | grep -c 'timed out')"

# The mismatch test deliberately pushes mis-framed bytes into the board's UART.
# The TSI receive path has no resync, so those bytes wedge the link: every later
# transaction times out until the FPGA is re-programmed.  This is a property of
# the current design (tracked as an issue), not a script bug -- but it means the
# negative test must stay terminal and the caller must reprogram afterwards.
echo "uart_bringup: NOTE: after baud_mismatch the board's TSI link is wedged;" \
     "re-program the bitstream before any further run."

# 5. No board/tty: explicit open failure, no silent success.
run_host --transport="uart:/dev/dadao-no-such-tty:115200" --read=0x0@8
check "missing_tty.rc" 2 "$RC"
check "missing_tty.open_error" 1 "$(printf '%s' "$ERR" | grep -c 'cannot open')"

echo "uart_bringup: PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
