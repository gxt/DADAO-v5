#!/usr/bin/env python3
"""Guard: the Node PTW A/D write-back must use the same data path as its read.

`node_tlb.cc` reads a leaf PTE through the CPU data port when a cache model is
present (a software PTE store is then visible as a dirty D-cache line), but
`writePteOr()` used to write the A/D update straight through `physProxy`.
That is asymmetric (`ISS-m20-420`): the pending software line can be written
back later and overwrite the A/D bits.

This is a **source-structure** guard for the one thing a behavioural arch leg
cannot observe today (the stale write-back self-heals on the next walk).  It
fails if `writePteOr` no longer routes the cache-present case through the CPU
data port, or if it drops the physProxy fallback (cache-model=off must stay
byte-identical).  `readPte` symmetry is checked too, so a future edit cannot
fix one side only.

Usage: check_pte_writeback.py [--source .work/source/gem5]
Exit: 0 both paths present as designed; 1 otherwise / file missing.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def function_body(text: str, name: str) -> str | None:
    """Text of the top-level ``<type>\\n<name>(...)...{...}`` function."""
    m = re.search(rf"^\s*{name}\s*\([^;]*?\)\s*\n?\s*\{{", text, re.MULTILINE)
    if not m:
        return None
    start = m.end() - 1
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=Path(".work/source/gem5"))
    args = parser.parse_args()
    source = args.source if args.source.is_absolute() else ROOT / args.source
    path = source / "src/arch/dadao/node_tlb.cc"
    if not path.is_file():
        print(f"check-pte-writeback: {path} is missing; run `make apply-series` first",
              file=sys.stderr)
        return 1
    text = path.read_text(encoding="utf-8")
    failures = 0
    for name in ("readPte", "writePteOr"):
        body = function_body(text, name)
        if body is None:
            print(f"FAIL {name}: function not found")
            failures += 1
            continue
        port = ("sendAtomic" in body) or ("sendFunctional" in body)
        fallback = "physProxy" in body
        if name == "readPte" and not port:
            print("FAIL readPte: no CPU data-port access")
            failures += 1
        if name == "writePteOr":
            if not port:
                print("FAIL writePteOr: A/D write-back does not use the CPU data port")
                failures += 1
            elif not fallback:
                print("FAIL writePteOr: physProxy fallback (cache-model=off) removed")
                failures += 1
            else:
                print("PASS writePteOr: data-port write + physProxy fallback")
        if name == "readPte" and port:
            print("PASS readPte: data-port read")
    if failures:
        print(f"check-pte-writeback: {failures} failure(s)")
        return 1
    print("check-pte-writeback: symmetric PTE read/write paths OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
