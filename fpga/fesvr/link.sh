#!/usr/bin/env bash
# m22-infra-001: relink a Verilator simulator against the local libfesvr.a.
#
# Why library order matters here: conda's libriscv.so also exports the fesvr
# symbols (it is linked from the same riscv-isa-sim objects), and the generated
# link line puts -lriscv before -lfesvr.  With that order the linker resolves
# load_elf/htif_t/memif_t from the shared library and never takes the static
# archive.  This script rebuilds the same link with:
#   * -L<build>/lib ahead of the conda -L (whose libfesvr.a wins), and
#   * -lfesvr ahead of -lriscv (the archive is scanned before the .so), and
#   * `-Wl,-u,<load_elf>` so even a simulator that does not call load_elf yet
#     defines it statically (a future SimDRAM-backed memory then binds to the
#     patched implementation, never to conda's).
# libriscv.so still supplies the riscv/ part (rpath unchanged), the conda
# install root and the shared chipyard tree are untouched, and the new binary
# goes under the build dir.  After the link, `nm` must show load_elf defined.
set -euo pipefail

ROOT=$(git rev-parse --show-toplevel) || exit 2
MAIN=$(git -C "$ROOT" worktree list --porcelain | awk '/^worktree /{print $2; exit}')
[ "$ROOT" != "$MAIN" ] || { echo "link.sh: refusing to run in the main worktree ($ROOT)" >&2; exit 2; }
cd "$ROOT"

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
die() { echo "link.sh: ERROR: $*" >&2; exit 1; }
usage() {
  cat <<'EOF'
usage: link.sh [--config NAME]... [--objdir DIR]
  --config NAME   Verilator config to relink (repeatable;
                  default: WumingVastConfig WumingTinyConfig)
  --objdir DIR    object directory of that config (only with a single --config)
env:
  DADAO_FESVR_LINK_TRACE=1   add `ld -t` to the real link (archive trace in link.log)
EOF
}

CONFIGS=()
OBJDIR_OVERRIDE=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --config) [ "$#" -ge 2 ] || die "--config needs a value"; CONFIGS+=("$2"); shift 2 ;;
    --objdir) [ "$#" -ge 2 ] || die "--objdir needs a value"; OBJDIR_OVERRIDE=$2; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; die "unknown argument: $1" ;;
  esac
done
[ "${#CONFIGS[@]}" -gt 0 ] || CONFIGS=(WumingVastConfig WumingTinyConfig)
if [ -n "$OBJDIR_OVERRIDE" ] && [ "${#CONFIGS[@]}" -ne 1 ]; then
  die "--objdir is only valid with exactly one --config"
fi

BUILD_DIR=${DADAO_FESVR_BUILD_DIR:-"$ROOT/.work/build/fesvr"}
[ -n "$BUILD_DIR" ] && [ "$BUILD_DIR" != "/" ] || die "invalid build dir: '$BUILD_DIR'"
SRC="$BUILD_DIR/src"
LIB="$BUILD_DIR/lib/libfesvr.a"
LIBDIR=$(dirname "$LIB")
OUT="$BUILD_DIR/link"
[ -f "$LIB" ] || die "no $LIB; run $HERE/build.sh first"
[ -f "$SRC/fesvr/elfloader.h" ] || die "no patched tree at $SRC; run $HERE/apply.sh and $HERE/build.sh"
mkdir -p "$OUT"

# load_elf is C++-mangled (and may carry an ABI tag): take the exact symbol
# from the archive instead of hard-coding a mangling.
LOAD_ELF_SYM=$(nm "$LIB" | awk '$2 == "T" && $3 ~ /^_Z8load_elf/ {print $3}' | sed -n '1p')
[ -n "$LOAD_ELF_SYM" ] || die "no defined load_elf in $LIB"

find_chipyard() {
  local cand
  local cands=()
  [ -n "${CHIPYARD_SRC:-}" ] && cands+=("$CHIPYARD_SRC")
  cands+=("$ROOT/.work/source/chipyard")
  [ "$MAIN" != "$ROOT" ] && cands+=("$MAIN/.work/source/chipyard")
  for cand in "${cands[@]}"; do
    if [ -d "$cand/sims/verilator/generated-src" ]; then
      printf '%s\n' "$cand"
      return 0
    fi
  done
  return 1
}
CHIPYARD=$(find_chipyard) || die "no chipyard source tree with sims/verilator/generated-src (tried \${CHIPYARD_SRC:-}, \$ROOT/.work/source/chipyard)"

# ---- conda lib dir (display + the "not opened" assertion) ----------------
CONDA_LIB=""
for cfg in "${CONFIGS[@]}"; do
  if [ -n "$OBJDIR_OVERRIDE" ]; then
    objdir=$OBJDIR_OVERRIDE
  else
    objdir="$CHIPYARD/sims/verilator/generated-src/chipyard.harness.TestHarness.$cfg/chipyard.harness.TestHarness.$cfg"
  fi
  [ -f "$objdir/VTestDriver.mk" ] || die "no $objdir/VTestDriver.mk; build the $cfg simulator first (the link step reuses its objects)"
  if [ -z "$CONDA_LIB" ]; then
    raw_lib=$(grep -o -- '-L[^ ]*riscv-tools/lib' "$objdir/VTestDriver.mk" | sed 's/^-L//' | sed -n '1p')
    if [ -n "$raw_lib" ]; then
      target=$(awk '/^default:/{print $2; exit}' "$objdir/VTestDriver.mk")
      OLDROOT=${target%%/.work/*}
      [ -n "$OLDROOT" ] && [ "$OLDROOT" != "$target" ] || die "cannot derive the original build root from '$target'"
      CONDA_LIB=${raw_lib//"$OLDROOT"/"$ROOT"}
    fi
  fi
done
[ -n "$CONDA_LIB" ] && [ -d "$CONDA_LIB" ] || die "could not find the conda riscv-tools lib dir in VTestDriver.mk"
TRACE=${DADAO_FESVR_LINK_TRACE:-0}

# ---- relink every requested config --------------------------------------
for cfg in "${CONFIGS[@]}"; do
  if [ -n "$OBJDIR_OVERRIDE" ]; then
    objdir=$OBJDIR_OVERRIDE
  else
    objdir="$CHIPYARD/sims/verilator/generated-src/chipyard.harness.TestHarness.$cfg/chipyard.harness.TestHarness.$cfg"
  fi
  work="$OUT/$cfg"
  mkdir -p "$work"

  target=$(awk '/^default:/{print $2; exit}' "$objdir/VTestDriver.mk")
  [ -n "$target" ] || die "$objdir/VTestDriver.mk has no 'default:' target"
  OLDROOT=${target%%/.work/*}
  [ "$OLDROOT" != "$target" ] && [ -n "$OLDROOT" ] || die "cannot derive the original build root from '$target'"
  for mk in VTestDriver.mk VTestDriver_classes.mk; do
    sed "s|$OLDROOT|$ROOT|g" "$objdir/$mk" > "$work/$mk"
  done
  VR=$(sed -n 's/^VERILATOR_ROOT = //p' "$work/VTestDriver.mk")
  [ -d "$VR" ] || die "verilator root from VTestDriver.mk does not exist: $VR"
  rtarget=$(awk '/^default:/{print $2; exit}' "$work/VTestDriver.mk")

  echo "[link] config=$cfg objdir=$objdir"
  ( cd "$work" && make -n -B -f VTestDriver.mk VERILATOR_ROOT="$VR" \
      VPATH="$objdir:$VR/include" "$rtarget" ) > "$work/make-n.log" 2>&1 \
    || die "make -n failed for $cfg (see $work/make-n.log)"
  line=$(grep -F 'VTestDriver__ALL.a' "$work/make-n.log" | grep -F ' -o ' | tail -1)
  [ -n "$line" ] || die "no link line in $work/make-n.log"

  newsim="$work/simulator-chipyard.harness-$cfg"
  cmd=$(python3 - "$line" "$LIBDIR" "$newsim" "$TRACE" "$LOAD_ELF_SYM" <<'PY'
import shlex, sys
line, libdir, out, trace, sym = sys.argv[1:6]
tokens = shlex.split(line)
tokens = [x for x in tokens if x != "-lfesvr"]       # drop the late default
tokens.insert(1, "-L" + libdir)                      # our -L before conda's
if trace == "1":
    tokens.insert(1, "-Wl,-t")                       # real link archive trace
i = tokens.index("-lriscv")
tokens[i:i] = ["-Wl,-u," + sym, "-lfesvr"]           # archive before the .so
j = tokens.index("-o")
tokens[j + 1] = out
print("#!/usr/bin/env bash")
print("# generated by fpga/fesvr/link.sh")
print("exec " + shlex.join(tokens))
PY
)
  printf '%s\n' "$cmd" > "$work/link-cmd.sh"
  chmod +x "$work/link-cmd.sh"
  ( cd "$objdir" && "$work/link-cmd.sh" ) > "$work/link.log" 2>&1 \
    || die "relink failed for $cfg (see $work/link.log)"
  [ -x "$newsim" ] || die "relink produced no executable for $cfg"

  nm -C "$newsim" > "$work/nm.txt"
  grep -q ' T load_elf' "$work/nm.txt" \
    || die "relinked $cfg does not define load_elf (static libfesvr not taken)"
  echo "[link] library order: -lfesvr from $LIBDIR/libfesvr.a, before -lriscv (conda -L $CONDA_LIB)"
  echo "[link] config=$cfg simulator=$newsim size=$(stat -c %s "$newsim")"
  echo "[link] config=$cfg defined: load_elf=$(grep -c ' T load_elf' "$work/nm.txt") htif_t=$(grep -c ' T htif_t::' "$work/nm.txt") memif_t=$(grep -c ' T memif_t::' "$work/nm.txt")"
  if [ "$TRACE" = "1" ]; then
    grep -F "$LIBDIR/libfesvr.a" "$work/link.log" >/dev/null \
      || die "ld -t did not open $LIBDIR/libfesvr.a (see $work/link.log)"
    if grep -F "$CONDA_LIB/libfesvr.a" "$work/link.log" >/dev/null; then
      die "ld -t opened $CONDA_LIB/libfesvr.a; the -L/-l order is wrong (see $work/link.log)"
    fi
    echo "[link] config=$cfg ld -t: opened $LIBDIR/libfesvr.a only"
  fi
done

echo "[link] command lines: $OUT/<config>/link-cmd.sh"
echo "[link] symbols:      $OUT/<config>/nm.txt"
