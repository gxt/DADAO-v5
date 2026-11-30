#!/usr/bin/env python3
"""check_arch_union.py -- assert three mode passes cover every arch.yaml case.

``run_arch.py --mode {hmon,smon,umon}`` filters the corpus: a case only runs
in a mode listed in ``tests/arch/modes.yaml``.  A single ``--level all`` pass
therefore reports 43/45 (m20-infra-014), not the full corpus.  This gate takes
the union of the three ``run.json`` files and compares it with the live index.

Usage: ``check_arch_union.py <work-root> <arch.yaml>``
Exit: 0 = union == index, 1 = missing/extra cases, 2 = unreadable input.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

MODES = ("hmon", "smon", "umon")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        sys.stderr.write("usage: check_arch_union.py <work-root> <arch.yaml>\n")
        return 2
    work, index = Path(argv[1]), Path(argv[2])
    try:
        want = {e["id"] for e in yaml.safe_load(index.read_text(encoding="utf-8"))}
    except (OSError, yaml.YAMLError, KeyError, TypeError) as exc:
        sys.stderr.write("check_arch_union: cannot read %s: %s\n" % (index, exc))
        return 2
    got: set[str] = set()
    for mode in MODES:
        p = work / mode / "run.json"
        if not p.is_file():
            continue
        try:
            got |= set(json.loads(p.read_text(encoding="utf-8")).get("cases", []))
        except (OSError, ValueError) as exc:
            sys.stderr.write("check_arch_union: cannot read %s: %s\n" % (p, exc))
            return 2
    missing, extra = sorted(want - got), sorted(got - want)
    print("check_arch_union: union=%d enumerated=%d missing=%s extra=%s"
          % (len(got), len(want), missing or "-", extra or "-"))
    return 0 if (want and got == want) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
