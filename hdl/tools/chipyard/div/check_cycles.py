#!/usr/bin/env python3
"""check_cycles — div/rem instruction cost from the core's `+verbose` trace.

For each width the probe image runs `div.*`/`rem.*`; the core prints
`WumingCore: div ... width=<code> ... cycle=<start>` in `EXEC` and
`WumingCore: div-done ... width=<code> ... cycle=<done>` in `sDiv`.  The
instruction cost is `done - start + 1`: one `EXEC` start cycle plus `W`
restoring iterations (W = 8/16/32/64 by width code 0/1/2/3).  There is no
separate write-back cycle because `done` is also the write-back cycle.

Usage: check_cycles.py --log div.ub=path --log div.uw=path ...
       check_cycles.py --self-test
"""

from __future__ import annotations

import argparse
import re
import sys

WIDTH = {"0": 8, "1": 16, "2": 32, "3": 64}
START = re.compile(r"WumingCore: div ip=0x([0-9a-f]+) op=(\d+) width=(\d+) "
                   r"signed=(\d+) rem=(\d+) .* cycle=\s*(\d+)")
DONE = re.compile(r"WumingCore: div-done ip=0x([0-9a-f]+) width=(\d+) "
                  r"signed=(\d+) rem=(\d+) result=0x([0-9a-f]+) "
                  r"cycle=\s*(\d+)")


def parse(text):
    starts, dones = [], []
    for line in text.splitlines():
        m = START.search(line)
        if m:
            starts.append({"ip": m.group(1), "width": m.group(3),
                           "cycle": int(m.group(6))})
            continue
        m = DONE.search(line)
        if m:
            dones.append({"ip": m.group(1), "width": m.group(2),
                          "result": m.group(5), "cycle": int(m.group(6))})
    return starts, dones


def check_one(name, text):
    starts, dones = parse(text)
    fails = 0
    if not starts or len(starts) != len(dones):
        print("  [FAIL] %s: start/done count %d/%d"
              % (name, len(starts), len(dones)))
        return 1
    for idx, (s, d) in enumerate(zip(starts, dones)):
        if s["ip"] != d["ip"] or s["width"] != d["width"]:
            print("  [FAIL] %s[%d]: start/done mismatch ip %s/%s width %s/%s"
                  % (name, idx, s["ip"], d["ip"], s["width"], d["width"]))
            fails += 1
            continue
        want = WIDTH.get(d["width"])
        if want is None:
            print("  [FAIL] %s[%d]: bad width code %s"
                  % (name, idx, d["width"]))
            fails += 1
            continue
        actual = d["cycle"] - s["cycle"] + 1
        ok = actual == want + 1
        print("  [%s] %s[%d] width=%s expected=%d actual=%d (start=%d done=%d rc=%d)"
              % ("PASS" if ok else "FAIL", name, idx, d["width"], want + 1,
                 actual, s["cycle"], d["cycle"], 0 if ok else 1))
        fails += 0 if ok else 1
    return fails


def self_test():
    """Synthetic traces: a good pair passes, an off-by-one pair fails."""
    good = ("WumingCore: div ip=0x100 op=12 width=3 signed=0 rem=0 "
            "a=0x2 b=0x1 cycle= 10\n"
            "WumingCore: div-done ip=0x100 width=3 signed=0 rem=0 "
            "result=0x2 cycle= 74\n")
    bad = good.replace("cycle= 74", "cycle= 73")
    fails = 0
    if check_one("synthetic-good", good) != 0:
        fails += 1
    if check_one("synthetic-bad", bad) == 0:
        print("  [FAIL] synthetic off-by-one trace was not detected")
        fails += 1
    print("self-test: %d FAIL" % fails)
    return 0 if fails == 0 else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="append", default=[], metavar="NAME=PATH")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.log:
        ap.error("at least one --log NAME=PATH is required")
    fails = 0
    for spec in args.log:
        name, _, path = spec.partition("=")
        with open(path, encoding="utf-8", errors="ignore") as fh:
            fails += check_one(name, fh.read())
    print("check_cycles: %s" % ("PASS" if fails == 0 else "FAIL (%d)" % fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
