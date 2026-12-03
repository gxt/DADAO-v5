#!/usr/bin/env python3
"""Mechanical reconciliation: `WumingDecoder` sub-table bitmaps <-> contracts.

The DADAO decoder's `cellDefined(rows)` bitmap decides whether an otherwise
unhandled sub-opcode cell is a *defined but unimplemented* instruction (`ILLI`)
or a *reserved* slot (`UNDI`).  The bitmap is a pure function of
``contracts/opcodes.yaml`` (the only source of truth): row = ``ha[5:3]``,
bit = ``ha[2:0]``.

The RTL keeps one ``Seq`` per sub-table inside
``components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingDecoder.scala.patch``.
Until now nothing compared the two, which is how ``rfRows[2]``/``rfRows[3]``
stayed at ``0x7F`` while the contract defines all eight cells (``0xFF``;
`ISS-448`).  This tool derives every row from the contract and fails on any
mismatch; it also checks that each ``opc`` is mapped to exactly the table the
contract layout implies (0x41/0x42/0x43 share the tetra layout).

Exit status: 0 all bitmaps match; 1 any mismatch / unparsable input.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DECODER = (
    ROOT / "components/chipyard/patches/generators/dadao-wuming/"
    "src/main/scala/wuming/common/WumingDecoder.scala.patch"
)
DEFAULT_CONTRACT = ROOT / "contracts/opcodes.yaml"

# opc -> sub-table name.  The tetra layout is shared by the 16/32/64-bit
# forms (opc 0x41/0x42/0x43); the contract must agree on all three.
OPC_TABLE = {
    0x40: "octaRows",
    0x41: "tetraRows",
    0x42: "tetraRows",
    0x43: "tetraRows",
    0x44: "rfRows",
    0x47: "miscRows",
}

ROWS_RE = re.compile(r"^\+\s*val\s+(\w+Rows)\s*=\s*Seq\(([^)]*)\)")
CELL_RE = re.compile(r"^\+\s*0x([0-9A-Fa-f]{2})\.U\s*->\s*cellDefined\((\w+)\)")


def parse_decoder(path: Path) -> tuple[dict[str, list[int]], dict[int, str]]:
    tables: dict[str, list[int]] = {}
    mapping: dict[int, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = ROWS_RE.match(line)
        if m:
            values = [int(v.strip(), 16) for v in m.group(2).split(",") if v.strip()]
            if len(values) != 8:
                raise ValueError(
                    f"{path}: table {m.group(1)} has {len(values)} rows, expected 8")
            if not all(0 <= v <= 0xFF for v in values):
                raise ValueError(f"{path}: table {m.group(1)} has a value outside 8 bits")
            tables[m.group(1)] = values
            continue
        m = CELL_RE.match(line)
        if m:
            mapping[int(m.group(1), 16)] = m.group(2)
    return tables, mapping


def expected_tables(contract: Path) -> dict[str, list[int]]:
    data = yaml.safe_load(contract.read_text(encoding="utf-8"))
    rows: dict[int, list[int]] = {}
    for entry in data:
        if not isinstance(entry, dict) or "opc" not in entry or "ha" not in entry:
            continue
        try:
            opc = int(str(entry["opc"]), 16)
            ha = int(str(entry["ha"]), 16)
        except ValueError as exc:
            raise ValueError(f"{contract}: bad opc/ha in {entry!r}: {exc}") from exc
        if not 0 <= ha <= 0x3F:
            raise ValueError(f"{contract}: ha {ha:#x} is outside 6 bits")
        rows.setdefault(opc, [0] * 8)[ha >> 3] |= 1 << (ha & 0x7)
    tables: dict[str, list[int]] = {}
    for opc, table in OPC_TABLE.items():
        if opc not in rows:
            raise ValueError(f"{contract}: no entries for opc {opc:#04x} ({table})")
        want = rows[opc]
        if table in tables and tables[table] != want:
            raise ValueError(
                f"{contract}: opc {opc:#04x} does not share the {table} layout "
                "with the opc that already defined it")
        tables[table] = want
    return tables


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--decoder", type=Path, default=DEFAULT_DECODER)
    parser.add_argument("--contract", type=Path, default=DEFAULT_CONTRACT)
    args = parser.parse_args()

    try:
        tables, mapping = parse_decoder(args.decoder)
        want = expected_tables(args.contract)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(f"check-chipyard-decode: {exc}", file=sys.stderr)
        return 1

    failures = 0
    for opc, table in sorted(OPC_TABLE.items()):
        got = mapping.get(opc)
        if got != table:
            print(f"FAIL opc {opc:#04x}: maps to {got!r}, contract layout is {table!r}")
            failures += 1
        if table not in tables:
            print(f"FAIL table {table}: missing from the decoder bitmap block")
            failures += 1
            continue
        if tables[table] != want[table]:
            print(f"FAIL {table}: RTL {[hex(v) for v in tables[table]]} != "
                  f"contract {[hex(v) for v in want[table]]}")
            failures += 1
        else:
            print(f"PASS {table}: {[hex(v) for v in tables[table]]}")
    if failures:
        print(f"check-chipyard-decode: {failures} mismatch(es)")
        return 1
    print(f"check-chipyard-decode: {len(OPC_TABLE)} opc rows, "
          f"{len({v for v in OPC_TABLE.values()})} tables OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
