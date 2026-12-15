#!/usr/bin/env python3
"""Oracle for `arch-umon-vast-001` (cfx0 umon board/RTL chain probe).

The board payload (`tdd/arch/umon/umon_rtl.S`) runs the hmon -> smon -> umon
chain on the real Genesys2 board (and in the chipyard simulator through
`board_cfx_run.py --sim-preflight`): smon builds the page table (identity
512 MiB superpage + 64 KiB umon page at VA 0x03ff_0000_0000), sets PTBR and
`ptw_enable`, copies the U-mode carrier into the umon reserved-area VA, and
enters U.  The U carrier checks the cfx0 user/supv mode rows, the shared
face, masks, the 16 MiB U stack and the 64 KiB MemRAS right above it, then the
S-mode epilogue appends `ptw_enable`, PTBR and the current run mode.

All values below are contract-level facts (DADAO-12, contract-see, Kaiwu) or
the probe's own input patterns.
"""
from __future__ import annotations

CASE = "arch-umon-vast-001"

OPEN_MASK = 0x7FFFFFFFFFFFFFF2
MASK_RESET = 0xFFFFFFFFFFFFFFF7
MASK_PAT = 0x0F1E2D3C4B5A6978
U_MAGIC = 0x554D4F4E00000001
SP_MAGIC = 0x53504B5F504F4B31
SLOW_MAGIC = 0x53504B5F4C4F5731
MRAS1_MAGIC = 0x4D454D5241535F31
MRAS16_MAGIC = 0x4D454D5241535F45
S_MARK = 0x00000000C0DE5A5A

SLOTS = (
    ("U-mode entry marker", U_MAGIC),
    ("U current run mode (user=0)", 0),
    ("cfx_umon cg4 rc0 cfx_id (0)", 0),
    ("cfx_umon cg15 rc2 async intr mask (all ones)", 0xFFFFFFFFFFFFFFFF),
    ("cfx_umon user row switch_run_mode (U->S return=2)", 2),
    ("cfx_umon user row cfxmem mask write/readback", MASK_PAT),
    ("cfx_umon user row cfxreg mask reset", MASK_RESET),
    ("cfx_umon supv row cfxtrap mask (allows cfx_smon)", OPEN_MASK),
    ("cfx_umon cg6 block 15 desc (no internal space=0)", 0),
    ("U stack top-8 readback (16 MiB stack)", SP_MAGIC),
    ("U stack low page readback", SLOW_MAGIC),
    ("U MemRAS first page readback (64 KiB)", MRAS1_MAGIC),
    ("U MemRAS last 8 B readback", MRAS16_MAGIC),
    ("S->U PTW mapping marker readback", S_MARK),
    ("smon ptw_enable readback", 1),
    ("smon PTBR readback (PA 0x1_0000)", 0x00010000),
    ("S-mode current run mode (supv=2)", 2),
    ("host signature slot 0 readback after copy", U_MAGIC),
)


def expected(case: str, repo=None):  # noqa: ARG001 - registry interface
    if case != CASE:
        raise KeyError("umon_oracle: unknown case %r" % (case,))
    return [value for _name, value in SLOTS]


def unpack(raw: bytes):
    if len(raw) < len(SLOTS) * 8:
        raise ValueError("signature too short: %d bytes" % len(raw))
    return [int.from_bytes(raw[i * 8:(i + 1) * 8], "big")
            for i in range(len(SLOTS))]


def check(got, expect=None):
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
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--signature")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        good = b"".join(v.to_bytes(8, "big") for v in expected(CASE))
        bad = bytearray(good)
        bad[8 * 7:8 * 8] = (0).to_bytes(8, "big")
        ok = True
        for raw, want_ok in ((good, True), (bytes(bad), False)):
            problems = check(unpack(raw))
            status = not problems
            print("selftest:", "PASS" if status == want_ok else "FAIL",
                  problems[:1])
            ok = ok and status == want_ok
        return 0 if ok else 1
    if not args.signature:
        ap.error("--signature or --selftest is required")
    problems = check(unpack(Path(args.signature).read_bytes()))
    for line in problems:
        print("FAIL", line)
    print(CASE + ":", "PASS" if not problems else "FAIL")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
