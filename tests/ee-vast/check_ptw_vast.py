#!/usr/bin/env python3
"""Oracle for `arch-ptw-vast-001` (m22-testcases-006, cfx4 PTW board probe).

The board payload (`tests/ee-vast/ptw_vast.S`) runs on the real Genesys2
board with the page tables DMA-seeded into DDR PA; the same body runs in the
chipyard simulator through `board_cfx_run.py --sim-preflight`, so this fixed
slot stream is the single cross-platform expectation (the simulator leg checks
the very same bytes).

The values are contract-level facts (DADAO-12 §2.2 / §4.5):

* page-table DMA seed and all status reads must report ``DONE`` (bit 1);
* the first access fills the TLB and maps VA 0x2000_0000 -> PA 0x20_0000
  (V1), the edited leaf (PA 0x21_0000) is visible only after an invalidate
  (V2) -- a hit does not re-read the PTE;
* ``clean`` writes the pending A / A+D bits back into the leaf PTE
  (``0x...FFE1`` -> ``0x...FFE9`` for a read, -> ``0x...FFED`` after a store);
  the PTE is read/edited through its identity-superpage VA alias so the CPU
  path is coherent with the PTW (which shares the cache port);
* a missing L1 entry raises ``PTWFAULT`` (``1<<15``) + ``MISSDGP`` (``1<<4``)
  with ``cause_info`` = the VA; a read on ``R=0`` raises ``NRPERM`` (``1<<12``);
* ``ptw_enable = 0`` raises ``CFXMEM`` (``1<<1``) and leaves the PTW detail
  register untouched; ``PTBR`` stores the byte address with ``[15:0]`` forced
  to 0, and ``PTBR = 0`` over a zero L1 entry faults instead of passing
  through.

Slot names are kept next to the values so a failure names the check.
"""
from __future__ import annotations

DONE = 1 << 1
BAD_DMA = 0xBAD00004
CFXMEM = 1 << 1
PTWFAULT = 1 << 15
MISSDGP = 1 << 4
NRPERM = 1 << 12
V1 = 0x1111222233334444
V2 = 0x5555666677778888
PTE_L1_L2 = 0x0000000000020001       # L1[1] -> L2 PA 0x2_0000
PTE_A_SEED = 0xD00000000020FFE1      # L2[0] -> PA 0x20_0000
PTE_A_READ = 0xD00000000020FFE9       # A=1, D=0
PTE_B = 0xD00000000021FFE1            # edited leaf (A=0, D=0)
PTE_B_READ_WRITE = 0xD00000000021FFED  # A=1, D=1
POISON = 0xA5A5A5A5A5A5A5A5
VA_LEAF = 0x20000000
VA_PERM = 0x20010000
VA_MISS = 0x40000000
PTBR_WRITTEN = 0x00010003
PTBR_MASKED = 0x00010000
END_MARKER = 0x00DD0003A5A50003

SLOTS = (
    ("L1 poison DMA status", DONE),
    ("L1 poison readback", POISON),
    ("L2 poison DMA status", DONE),
    ("L2 poison readback", POISON),
    ("L1 page-table DMA status", DONE),
    ("L1[1] read back through the DMA", PTE_L1_L2),
    ("L2 page-table DMA status", DONE),
    ("L2[0] read back through the DMA", PTE_A_SEED),
    ("seed data page A DMA status", DONE),
    ("seed data page B DMA status", DONE),
    ("ptw_enable readback after write 1", 1),
    ("first load VA 0x2000_0000 (miss -> fill)", V1),
    ("leaf PTE after read + clean (A=1, D=0)", PTE_A_READ),
    ("leaf PTE edit landed", PTE_B),
    ("load after edit without invalidate (hit)", V1),
    ("load after invalidate (new VA -> PA)", V2),
    ("leaf PTE after store + clean (A=1, D=1)", PTE_B_READ_WRITE),
    ("missing page cause_id", PTWFAULT),
    ("missing page cause_info", VA_MISS),
    ("missing page PTW detail", MISSDGP),
    ("permission cause_id", PTWFAULT),
    ("permission cause_info", VA_PERM),
    ("permission PTW detail", NRPERM),
    ("ptw_enable readback after write 0", 0),
    ("ptw_enable=0 cause_id", CFXMEM),
    ("ptw_enable=0 cause_info", VA_LEAF),
    ("ptw_enable=0 leaves PTW detail untouched", 0),
    ("PTBR readback (low 16 bits forced 0)", PTBR_MASKED),
    ("PTBR=0 zero L1 entry cause_id", PTWFAULT),
    ("PTBR=0 zero L1 entry cause_info", 0),
    ("PTBR=0 zero L1 entry PTW detail", MISSDGP),
    ("end marker", END_MARKER),
)

CASE = "arch-ptw-vast-001"


def expected(case: str, repo=None):  # noqa: ARG001 - registry interface
    if case != CASE:
        raise KeyError("check_ptw_vast: unknown case %r" % (case,))
    return [value for _name, value in SLOTS]


def unpack(raw: bytes):
    """Big-endian 8-byte slots from the board's SIGNATURE read."""
    if len(raw) < len(SLOTS) * 8:
        raise ValueError("signature too short: %d bytes" % len(raw))
    return [int.from_bytes(raw[i * 8:(i + 1) * 8], "big")
            for i in range(len(SLOTS))]


def check(got, expect=None):
    """Return a list of human-readable problems (empty = pass)."""
    if expect is None:
        expect = expected(CASE)
    problems = []
    for i, ((name, want), have) in enumerate(zip(SLOTS, got)):
        if i >= len(expect):
            break
        if have != want:
            problems.append("%s: expected %#x, got %#x" % (name, want, have))
    if len(got) < len(SLOTS):
        problems.append("signature has %d slots, expected %d"
                        % (len(got), len(SLOTS)))
    return problems


def main() -> int:
    import argparse
    from pathlib import Path
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--signature", help="file with the raw big-endian SIGNATURE")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        good = b"".join(v.to_bytes(8, "big") for v in expected(CASE))
        bad = bytearray(good)
        bad[8 * 15:8 * 16] = (0).to_bytes(8, "big")   # missing page not reported
        cases = [(good, 0), (bytes(bad), 1)]
        rc = 0
        for raw, want_rc in cases:
            problems = check(unpack(raw))
            print("selftest:", "PASS" if not problems else "FAIL", problems[:1])
            rc = rc or (0 if (want_rc == 0) == (not problems) else 1)
        return rc
    if not args.signature:
        ap.error("--signature or --selftest is required")
    raw = Path(args.signature).read_bytes()
    problems = check(unpack(raw))
    for line in problems:
        print("FAIL", line)
    print(CASE + ":", "PASS" if not problems else "FAIL")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
