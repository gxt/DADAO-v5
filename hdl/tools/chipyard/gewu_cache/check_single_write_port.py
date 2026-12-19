#!/usr/bin/env python3
"""Check the emitted GewuCacheArray has one data-array write port per bank.

Usage: check_single_write_port.py PATH.sv | PATH_TO_GEN_COLLATERAL_DIR
Exit code 0 = pass, 1 = violation.
"""
from pathlib import Path
import re
import sys


def _module_defs(text):
    return list(re.finditer(r"^module\s+(\w+)\s*\((.*?)\);",
                            text, re.M | re.S))


def _module_body(text, match):
    end = text.find("\nendmodule", match.end())
    return text[match.end():end] if end > 0 else ""


def check(path):
    p = Path(path)
    if p.is_dir():
        files = sorted(set(p.glob("*data_array*.sv")) | set(p.glob("GewuCacheArray*.sv")))
        if not files:
            return ["no data-array or GewuCacheArray SV files in %s" % p]
        text = "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in files)
    else:
        text = p.read_text(encoding="utf-8")

    fails = []
    banks = []
    arrays = []
    for m in _module_defs(text):
        name = m.group(1)
        if "data_array" in name:
            banks.append(m)
        elif name.startswith("GewuCacheArray"):
            arrays.append(m)

    if not banks:
        fails.append("no data array bank module found")
    for m in banks:
        ws = sorted({int(x) for x in re.findall(
            r"\bW(\d+)_(?:addr|en|clk|data|mask)\b", m.group(2))})
        if ws != [0]:
            fails.append("data bank %s has write ports %r (want [0])"
                         % (m.group(1), ws))

    if not arrays:
        fails.append("module GewuCacheArray not found")
    for m in arrays:
        name, ports = m.group(1), m.group(2)
        if "io_lineWrite" in ports:
            fails.append("%s still has io_lineWrite port" % name)
        if "io_write_beatMask" not in ports:
            fails.append("%s lacks io_write_beatMask port" % name)
        body = _module_body(text, m)
        inst = re.findall(r"\b\w*data_array\w*\s+(\w+)\s*\(", body)
        if len(inst) != 8:
            fails.append("%s instantiates %d data bank(s) (want 8)"
                         % (name, len(inst)))
        if re.search(r"\.W1_(?:addr|en|clk|data|mask)\b", body):
            fails.append("%s connects a second write port (W1_*)" % name)
    return fails


def main():
    if len(sys.argv) != 2:
        print("usage: check_single_write_port.py PATH.sv | DIR", file=sys.stderr)
        return 2
    fails = check(sys.argv[1])
    for f in fails:
        print("FAIL " + f)
    if fails:
        print("RESULT single_write_port=FAIL (%d)" % len(fails))
        return 1
    print("RESULT single_write_port=PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
