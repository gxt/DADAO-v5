#!/usr/bin/env python3
"""`check_node_tlb_plru.py` — DadaoNodeTlb replacement-policy probe (Vast FS).

Criterion source: the replacement policy is a model property, so the oracle is
Rocket's tree PLRU algorithm (`SetAssocLRU("plru")` / `PseudoLRU` in
`generators/rocket-chip/.../util/Replacement.scala`, `replacementEntry` in
`rocket/TLB.scala`), transcribed below into Python.  Never derived from a gem5
observation.

Probe shape: one Vast FS (hmon) guest image per run, built with the shared
`node_probe_prelude` emitters.  The body

  1. installs an L2 table of `ways + 1` normal pages, all in the same TLB set
     (stride keeps the set-index bit of every VA constant), and points L1[0]
     at it (`PTW` was already enabled by the prelude);
  2. invalidates the TLB, then touches pages 0..ways-1 in ascending order
     (the fill order is the way order because an invalid entry is chosen
     first), re-touches pages 1..ways/2-1, and finally touches page `ways`
     (exactly one eviction);
  3. optionally touches page `k` for k in 0..ways-1, then exits.

The replacement policy is observable through the data-TLB walk count
(`*.dtb.misses` in gem5's `stats.txt`): the final touch misses exactly when
page `k` was the evicted one.  `--baseline` (no final touch) gives the walk
count of the identical prefix, so the difference per candidate is 0 or 1 and
the candidate with 1 is the victim.  The victim must equal the tree-PLRU
prediction; the probe also refuses a schedule whose PLRU and LRU victims
coincide (that would not discriminate).

Exit codes: 0 all checks pass, 1 a check failed, 2 usage/missing pieces.

Usage:
  check_node_tlb_plru.py [--gem5 PATH] [--gem5-config PATH] [--source DIR]
      [--work-dir DIR] [--timeout N] [--quiet]

Two groups run: the `ways + 1` normal pages of one set (2 x 8 geometry), and
`super_entries + 1` superpages of the fully-associative array.  The geometry
(`NodeTlbSets` / `NodeTlbWays` / `NodeTlbSuperEntries` / `NodeTlbSetShift`) is
read from the gem5 source tree at run time, never hard-coded.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[3]

for _sub in (("tools", "testcases", "lib"), ("tools", "testcases", "arch"),
             ("tools", "infra"), ("tests", "shared"), ("tests", "arch")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("DADAO_TEST_PROFILE", "vast")
import node_probe_prelude as P  # noqa: E402

GEM5_DEFAULT = _REPO / ".work/source/gem5/build/DADAO/gem5.opt"
GEM5_CONFIG_DEFAULT = _REPO / ".work/source/gem5/configs/dadao/fs.py"
SOURCE_DEFAULT = _REPO / ".work/source/gem5"

PTW_HA = 4
TLB_CG = 12
TLB_CONTROL_RC = 0
OP_INVALID, SCOPE_ALL, ASID_ANY = 2, 0, 0x10

# Leaf/table PTE encoding (sdd/spec/DADAO-12 page-table walk).
PTE_P, PTE_SP = 1, 2
PTE_X, PTE_W, PTE_R = 0x20, 0x40, 0x80
PPN_MASK = 0x00FF_FFFF_FFFF_0000
SPPN_MASK = 0x00FF_FFFF_E000_0000
HSJU_HMON = 0x8            # hypv bit (run mode 3)
FRAGS_ALL = 0xFF

VA_BASE = 0x0020_0000      # region 0 (L1[0]), below every table/data page
TEST_PA_BASE = 0x2000_0000
L2_PA = 0x3E00_0000        # 64 KiB-aligned, region 1 (identity superpage)
PT_PA = P.PT_PA            # the prelude's L1 table (region 1)
SUPER_REGION_BASE = 4      # first L1 region the superpage probe maps


# ---------------------------------------------------------------------------
# Rocket PseudoLRU, transcribed from the Chisel source (independent oracle)
# ---------------------------------------------------------------------------

def _levels(n):
    bits = 0
    while (1 << bits) < n:
        bits += 1
    return bits


def plru_replace_way(state, nways):
    """`PseudoLRU.get_replace_way`: a node bit marks the older half."""
    if nways > 2:
        right = 1 << (_levels(nways) - 1)
        left = nways - right
        left_older = (state >> (nways - 2)) & 1
        left_state = (state >> (right - 1)) & ((1 << (left - 1)) - 1)
        right_state = state & ((1 << (right - 1)) - 1)
        assert left > 1, "power-of-two way counts only"
        sub = (plru_replace_way(left_state, left) if left_older
               else plru_replace_way(right_state, right))
        return (left_older << (_levels(nways) - 1)) | sub
    if nways == 2:
        return state & 1
    return 0


def plru_next_state(state, way, nways):
    """`PseudoLRU.get_next_state`: every node on the path points elsewhere."""
    if nways > 2:
        right = 1 << (_levels(nways) - 1)
        left = nways - right
        assert left > 1, "power-of-two way counts only"
        left_older = 0 if (way >> (_levels(nways) - 1)) & 1 else 1
        left_state = (state >> (right - 1)) & ((1 << (left - 1)) - 1)
        right_state = state & ((1 << (right - 1)) - 1)
        sub_way = way & ((1 << (_levels(nways) - 1)) - 1)
        left_new = left_state if left_older else \
            plru_next_state(left_state, sub_way, left)
        right_new = right_state if not left_older else \
            plru_next_state(right_state, sub_way, right)
        return ((left_older << (nways - 2)) |
                (left_new << (right - 1)) | right_new)
    if nways == 2:
        return 0 if way & 1 else 1
    return 0


# ---------------------------------------------------------------------------
# Geometry (from the gem5 source tree) and access schedule
# ---------------------------------------------------------------------------

def read_geometry(source: Path) -> tuple[int, int, int, int]:
    header = source / "src" / "arch" / "dadao" / "node_cfx.hh"
    try:
        text = header.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise SystemExit("check_node_tlb_plru: cannot read %s: %s"
                         % (header, exc))

    def value(name):
        m = re.search(r"^constexpr unsigned %s = (\d+);" % name, text,
                      re.MULTILINE)
        if m is None:
            raise SystemExit("check_node_tlb_plru: %s not found in %s"
                             % (name, header))
        return int(m.group(1))

    sets = value("NodeTlbSets")
    ways = value("NodeTlbWays")
    super_entries = value("NodeTlbSuperEntries")
    shift = value("NodeTlbSetShift")
    for name, count in (("NodeTlbSets", sets), ("NodeTlbWays", ways),
                        ("NodeTlbSuperEntries", super_entries)):
        if count < 2 or (count & (count - 1)):
            raise SystemExit("check_node_tlb_plru: %s=%d is not a "
                             "power-of-two way count" % (name, count))
    return sets, ways, super_entries, shift


def access_schedule(ways: int) -> list[int]:
    """Fill pages 0..ways-1, then re-touch the lower right half, then page
    `ways` (the single eviction).  Fills land in way order because an invalid
    entry is chosen first, so the touch order is the way order."""
    reshape = list(range(1, ways // 2))
    return list(range(ways)) + reshape + [ways]


def predict_victims(ways: int, schedule: list[int]) -> tuple[int, int]:
    """(tree-PLRU victim, LRU victim) over the same touch order."""
    state = 0
    last = {}
    for step, way in enumerate(schedule[:len(schedule) - 1]):
        state = plru_next_state(state, way, ways)
        last[way] = step
    plru = plru_replace_way(state, ways)
    lru = min(last, key=last.get)
    return plru, lru


# ---------------------------------------------------------------------------
# Guest image
# ---------------------------------------------------------------------------

def pte_leaf(pa):
    return ((HSJU_HMON & 0xF) << 60 | (pa & PPN_MASK) |
            ((FRAGS_ALL & 0xFF) << 8) |
            PTE_R | PTE_W | PTE_X | PTE_P)


def pte_super(pa):
    return ((HSJU_HMON & 0xF) << 60 | (pa & SPPN_MASK) |
            ((FRAGS_ALL & 0xFF) << 8) |
            PTE_R | PTE_W | PTE_X | PTE_SP | PTE_P)


def pte_table(pa):
    return (pa & PPN_MASK) | PTE_P


def _st64(seq, addr, value):
    seq.e(*P.load_rb(3, addr))
    seq.e(*P.load_rd(4, value))
    seq.e(P.st_o(4, 3, 0))


def _ld_va(seq, va, rd=5):
    seq.e(*P.load_rb(3, va))
    seq.e(P.ld_o(rd, 3, 0))


def _invalidate(seq):
    seq.e(*P.load_rd(9, OP_INVALID | (SCOPE_ALL << 2) | ASID_ANY))
    seq.e(P.cfx2rc(PTW_HA, TLB_CG, TLB_CONTROL_RC, 9))


def page_va(index: int, sets: int, shift: int) -> int:
    """All pages share the set index (VA[shift] & (sets - 1))."""
    stride = 1 << (shift + _levels(sets))
    return VA_BASE + index * stride


def super_va(region: int) -> int:
    """One byte offset inside 512 MiB superpage `region`."""
    return (region << 29) | 0x1000


def build_image(mode: str, ways: int, sets: int, shift: int,
                probe: int | None) -> bytes:
    """One raw boot ROM image; `probe` = the page touched after the eviction."""
    seq = P.Seq()
    if mode == "normal":
        for index in range(ways + 1):
            va = page_va(index, sets, shift)
            l2_index = (va >> shift) & 0x1FFF
            _st64(seq, L2_PA + l2_index * 8,
                  pte_leaf(TEST_PA_BASE + index * 0x10000))
        _st64(seq, PT_PA, pte_table(L2_PA))
    else:
        # Five superpages in five distinct L1 regions, same physical page.
        for index in range(ways + 1):
            _st64(seq, PT_PA + (SUPER_REGION_BASE + index) * 8,
                  pte_super(0))
    _invalidate(seq)

    for index in access_schedule(ways):
        _ld_va(seq, (page_va(index, sets, shift) if mode == "normal"
                     else super_va(SUPER_REGION_BASE + index)))
    if probe is not None:
        _ld_va(seq, (page_va(probe, sets, shift) if mode == "normal"
                     else super_va(SUPER_REGION_BASE + probe)))
    seq.e(*P.exit_seq(0))
    seq.e(P.jump_rel(0))
    return P.build_rom(seq.resolve())


# ---------------------------------------------------------------------------
# gem5 run and stats
# ---------------------------------------------------------------------------

def _misses(stats: Path) -> int:
    text = stats.read_text(encoding="utf-8", errors="replace")
    hits = re.findall(r"^(\S+\.dtb\.misses)\s+(\d+)", text, re.MULTILINE)
    if len(hits) != 1:
        raise SystemExit("check_node_tlb_plru: expected exactly one "
                         "`*.dtb.misses` counter, found %d in %s"
                         % (len(hits), stats))
    return int(hits[0][1])


def run_probe(gem5: Path, config: Path, image: bytes, work: Path,
              timeout: int) -> tuple[int, int | None, str]:
    work.mkdir(parents=True, exist_ok=True)
    rom = work / "rom.bin"
    rom.write_bytes(image)
    outdir = work / "gem5-out"
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [str(gem5), "--outdir", str(outdir), str(config),
           "--profile", "vast", "--bootrom", str(rom),
           "--semihost", "on", "--semihost-system", "native"]
    try:
        res = subprocess.run(cmd, cwd=str(_REPO), timeout=timeout,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True)
    except subprocess.TimeoutExpired:
        return None, None, "TIMEOUT"
    log = (res.stdout or "") + (res.stderr or "")
    stats = outdir / "stats.txt"
    misses = _misses(stats) if stats.is_file() and res.returncode >= 0 else None
    return (res.returncode & 0xFF if res.returncode >= 0 else None), misses, log


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gem5", default=str(GEM5_DEFAULT))
    ap.add_argument("--gem5-config", default=str(GEM5_CONFIG_DEFAULT))
    ap.add_argument("--source", default=str(SOURCE_DEFAULT),
                    help="gem5 source tree the geometry is read from")
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    gem5 = Path(args.gem5)
    config = Path(args.gem5_config)
    for path, what in ((gem5, "gem5.opt"), (config, "fs.py")):
        if not path.is_file():
            print("[FAIL] missing %s: %s" % (what, path))
            return 2

    sets, ways, super_ways, shift = read_geometry(Path(args.source))
    schedule = access_schedule(ways)
    predicted, lru_victim = predict_victims(ways, schedule)
    if predicted == lru_victim:
        print("[FAIL] non-discriminating normal-page schedule: PLRU and LRU "
              "both evict way %d" % predicted)
        return 2

    import tempfile
    work_root = Path(args.work_dir) if args.work_dir else \
        Path(tempfile.mkdtemp(prefix="node-tlb-plru-"))

    failures = 0
    checks = 0

    def report(name, expected_value, actual, extra=""):
        nonlocal failures, checks
        checks += 1
        ok = expected_value == actual
        if not ok:
            failures += 1
        print("[%s] %s: expected=%s actual=%s%s"
              % ("PASS" if ok else "FAIL", name, expected_value, actual,
                 "" if ok else " | " + extra[-300:].replace("\n", " ")))
        return ok

    super_predicted, super_lru = predict_victims(
        super_ways, access_schedule(super_ways))
    if super_predicted == super_lru:
        print("[FAIL] non-discriminating superpage schedule: PLRU and LRU "
              "both evict way %d" % super_predicted)
        return 2

    def run(mode, ways_n, probe) -> tuple[int | None, int | None]:
        tag = "%s-%s" % (mode, "base" if probe is None else "probe-%d" % probe)
        rc, misses, log = run_probe(
            gem5, config, build_image(mode, ways_n, sets, shift, probe),
            work_root / tag, args.timeout)
        report("run/%s exit" % tag, 0, rc, log)
        if misses is None:
            report("run/%s stats" % tag, "counter", "missing", log)
        return rc, misses

    if not args.quiet:
        print("normal: ways=%d sets=%d set-shift=%d; schedule=%s; "
              "tree-PLRU victim=%d, LRU victim=%d"
              % (ways, sets, shift, schedule, predicted, lru_victim))
        print("superpage: entries=%d; tree-PLRU victim=%d, LRU victim=%d"
              % (super_ways, super_predicted, super_lru))

    def sweep(mode, ways_n, expected_victim, label):
        _, base = run(mode, ways_n, None)
        if base is None:
            return None
        victims = []
        for index in range(ways_n):
            _, misses = run(mode, ways_n, index)
            if misses is None:
                continue
            delta = misses - base
            report("%s/delta/%d" % (label, index), True, delta in (0, 1),
                   "misses=%d base=%d" % (misses, base))
            if delta == 1:
                victims.append(index)
        report("%s/single-victim" % label, 1, len(victims),
               "victims=%s" % victims)
        observed = victims[0] if len(victims) == 1 else None
        report("%s/victim" % label, expected_victim, observed,
               "predicted=%d" % expected_victim)
        if not args.quiet:
            print("%s evicted page: %s" % (label, observed))
        return observed

    sweep("normal", ways, predicted, "normal")
    sweep("super", super_ways, super_predicted, "super")

    print("SUMMARY checks=%d failures=%d" % (checks, failures))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
