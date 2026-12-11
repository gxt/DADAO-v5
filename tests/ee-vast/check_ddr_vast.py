#!/usr/bin/env python3
"""Oracle for `arch-ddr-001` (m22-fpga-002 board DDR3/MIG self-check).

The expected signature is a fixed, spec-derived slot stream (see the header of
`tests/ee-vast/ddr_vast.S`): the payload runs on the real board, so there is no
simulator fixture to copy and no ELF symbol needed.  The values are the
contract-level facts:

* the page-table DMA that seeds the first-level table into DDR must complete
  (the body runs with translation off, so the table has to be placed by the
  DMA before the PTW can be enabled);
* pattern checks must report 0 mismatches;
* a completed DMA reports ``DONE`` (bit 1) and nothing else;
* a DMA whose target PA is outside `[0, 1 GiB)` is rejected at ``START`` with
  ``ERROR | PA_FAULT`` (bit 2 + bit 6 = 68), ``BUSY`` stays 0;
* a CPU store to PA ``1 GiB`` raises ``CFXMEM`` (``1 << 1``) with
  ``cause_info`` = the address.

Slot names are kept next to the values so a failure names the check, not just
the index.
"""
from __future__ import annotations

DONE = 1 << 1
ERROR = 1 << 2
PA_FAULT = 1 << 6
CFXMEM = 1 << 1
BAD_STORE_OK = 0xBAD00010
END_MARKER = 0x00DD0002A5A50002
PA_START_OF_NON_DDR = 0x40000000

SLOTS = (
    ("page-table DMA to PA 0x1_0000 status", DONE),
    ("VA/PA 0x0000_0000 1KiB pattern mismatches", 0),
    ("VA/PA 0x0020_0000 1KiB pattern mismatches", 0),
    ("VA/PA 0x2000_0000 1KiB pattern mismatches", 0),
    ("DMA CFX->PA status", DONE),
    ("DMA CFX->PA data mismatches", 0),
    ("DMA PA->CFX status", DONE),
    ("DMA PA->CFX data mismatches", 0),
    ("DMA CFX->PA 1GiB status", ERROR | PA_FAULT),
    ("CPU store 1GiB excp_cause_id", CFXMEM),
    ("CPU store 1GiB excp_cause_info", PA_START_OF_NON_DDR),
    ("end marker", END_MARKER),
)


def expected(case: str, repo=None):  # noqa: ARG001 - registry interface
    if case != "arch-ddr-001":
        raise KeyError("check_ddr_vast: unknown case %r" % (case,))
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
        expect = expected("arch-ddr-001")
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
    import sys
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--signature", help="file with the raw big-endian SIGNATURE")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        good = b"".join(v.to_bytes(8, "big") for v in expected("arch-ddr-001"))
        bad = bytearray(good)
        bad[8 * 7:8 * 8] = (0).to_bytes(8, "big")   # out-of-range DMA accepted
        cases = [(good, 0), (bytes(bad), 1)]
        rc = 0
        for raw, want_rc in cases:
            problems = check(unpack(raw))
            print("selftest:", "PASS" if not problems else "FAIL",
                  problems[:1])
            rc = rc or (0 if (want_rc == 0) == (not problems) else 1)
        return rc
    if not args.signature:
        ap.error("--signature or --selftest is required")
    from pathlib import Path
    raw = Path(args.signature).read_bytes()
    problems = check(unpack(raw))
    for line in problems:
        print("FAIL", line)
    print("arch-ddr-001:", "PASS" if not problems else "FAIL")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
