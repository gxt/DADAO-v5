#!/usr/bin/env python3
"""Reconcile `docs/core-gewu-structure-rocket.md` against the Gewu RTL and the
machine-state document.

The document is a design specification, not a copy of the RTL.  It carries
three machine-readable blocks:

  * module coverage: every Gewu module class in the `dadao-gewu` patch tree
    (plus the core-side `WumingMemUnit` and the reserved peripheral shells)
    must have a row with port/register/pipeline/MCP conclusions;
  * breakpoint table: both measured worst paths must have every cross-module
    hop, a concrete register/queue/cycle change and a reason;
  * split-task and sync tables: the 016–019 split and the chapters to sync in
    `docs/core-gewu-machine-state.md`.

Any mismatch is a hard failure (rc=1); the evidence script injects a removed
module row and removed breakpoint rows on each path to prove the check fails.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/core-gewu-structure-rocket.md"
STATE_DOC = ROOT / "docs/core-gewu-machine-state.md"
GEWU_PATCH_DIR = ROOT / "hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu"
WUMING_MEM_PATCH = (
    ROOT
    / "hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/"
    "WumingMemUnit.scala.patch"
)

MODULE_BEGIN = "<!-- GEWU-STRUCTURE-MODULES-BEGIN -->"
MODULE_END = "<!-- GEWU-STRUCTURE-MODULES-END -->"
BREAK_BEGIN = "<!-- GEWU-BREAKPOINTS-BEGIN -->"
BREAK_END = "<!-- GEWU-BREAKPOINTS-END -->"
SYNC_BEGIN = "<!-- GEWU-SYNC-BEGIN -->"
SYNC_END = "<!-- GEWU-SYNC-END -->"
SPLIT_BEGIN = "<!-- GEWU-SPLIT-BEGIN -->"
SPLIT_END = "<!-- GEWU-SPLIT-END -->"


def strip_md(s: str) -> str:
    return re.sub(r"[`*]", "", s).strip()


def patch_source(path: Path) -> str:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out = []
    for line in lines:
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            out.append(line[1:])
        elif line.startswith(" "):
            out.append(line[1:])
    return "\n".join(out)


def extract_block(text: str, begin: str, end: str, name: str, errors: list[str]) -> str:
    if begin not in text or end not in text:
        errors.append(f"missing block {name} ({begin} / {end})")
        return ""
    start = text.index(begin) + len(begin)
    stop = text.find(end, start)
    if stop < 0:
        errors.append(f"unterminated block {name}")
        return ""
    return text[start:stop]


def table_rows(block: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for raw in block.splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not cells:
            continue
        if all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells):
            continue
        if cells[0] in ("模块", "序号", "章节", "任务") or strip_md(cells[0]) in (
            "模块",
            "序号",
            "章节",
            "任务",
        ):
            continue
        rows.append(cells)
    return rows


def required_modules(errors: list[str]) -> set[str]:
    mods: set[str] = set()
    if not GEWU_PATCH_DIR.is_dir():
        errors.append(f"missing Gewu patch directory: {GEWU_PATCH_DIR}")
        return mods
    for patch in sorted(GEWU_PATCH_DIR.glob("*.scala.patch")):
        src = patch_source(patch)
        for name in re.findall(
            r"\bclass\s+([A-Za-z_]\w*)\b(?:(?!\bclass\b)[^{}])*?\bextends\s+Module\b",
            src,
            flags=re.DOTALL,
        ):
            mods.add(name)
    if not WUMING_MEM_PATCH.is_file():
        errors.append(f"missing core memory-unit patch: {WUMING_MEM_PATCH}")
    else:
        src = patch_source(WUMING_MEM_PATCH)
        for name in re.findall(
            r"\bclass\s+([A-Za-z_]\w*)\b(?:(?!\bclass\b)[^{}])*?\bextends\s+Module\b",
            src,
            flags=re.DOTALL,
        ):
            if name == "WumingMemUnit":
                mods.add(name)
    # Reserved peripheral shells are declared as IO/parameter types, not Module
    # subclasses; derive them from the same patch tree.
    periph = GEWU_PATCH_DIR / "GewuPeripherals.scala.patch"
    if periph.is_file():
        src = patch_source(periph)
        for name in re.findall(
            r"\bclass\s+(Gewu(?:Uart|Blk|Llc))(?:IO|Params|Layout)\b", src
        ):
            mods.add(name)
    if not mods:
        errors.append("no Gewu module classes discovered from the patch tree")
    return mods


def check_modules(text: str, errors: list[str], notes: list[str]) -> None:
    block = extract_block(text, MODULE_BEGIN, MODULE_END, "modules", errors)
    if not block:
        return
    rows = table_rows(block)
    seen: dict[str, list[str]] = {}
    for cells in rows:
        if len(cells) < 6:
            errors.append(f"module row has {len(cells)} cells, expected 6: {cells[0]}")
            continue
        name = strip_md(cells[0])
        if name in seen:
            errors.append(f"duplicate module row: {name}")
        seen[name] = cells
        if not all(cells[1:]):
            errors.append(f"module row has an empty conclusion cell: {name}")
        if not re.search(r"寄存|Decoupled|Valid|握手|组合|队列", cells[3]):
            errors.append(f"module row lacks port/register boundary conclusion: {name}")
        if not re.search(r"MCP|固定|拍|流水", cells[4]):
            errors.append(f"module row lacks pipeline conclusion: {name}")
        if not re.search(r"MCP|固定|无|同步|寄存器", cells[5]):
            errors.append(f"module row lacks MCP conclusion: {name}")
    required = required_modules(errors)
    missing = sorted(required - set(seen))
    for name in missing:
        errors.append(f"MISSING-MODULE {name}")
    allowed_extra = {"WumingCore", "WumingRas", "WumingTile"}
    for name in sorted(seen):
        if name.startswith("Gewu") and name not in required:
            errors.append(f"UNKNOWN-GEWU-MODULE {name}")
        elif name not in required and name not in allowed_extra:
            errors.append(f"UNKNOWN-MODULE {name}")
    notes.append(
        f"modules: required={len(required)} seen={len(seen)} missing={len(missing)}"
    )


def check_breakpoints(text: str, errors: list[str], notes: list[str]) -> None:
    block = extract_block(text, BREAK_BEGIN, BREAK_END, "breakpoints", errors)
    if not block:
        return
    parts = re.split(r"(?m)^#{2,4}\s*路径\s*(P[12])\b.*$", block)
    sections: dict[str, str] = {}
    for i in range(1, len(parts) - 1, 2):
        sections[parts[i]] = parts[i + 1]
    for path in ("P1", "P2"):
        if path not in sections:
            errors.append(f"missing breakpoint path section {path}")
    p1 = sections.get("P1", "")
    p2 = sections.get("P2", "")
    for token in ("21.613", "17.806", "1.917", "core/ras/memData", "memData_reg"):
        if token not in p1:
            errors.append(f"P1 missing measured endpoint/metric: {token}")
    for token in ("1.904", "ip_reg", "trapNum", "trapNum_7_reg", "CE"):
        if token not in p2:
            errors.append(f"P2 missing measured endpoint/metric: {token}")

    p1_pairs = [
        ("ptbr_reg", "GewuWalker"),
        ("GewuWalker", "GewuTlbAd"),
        ("GewuTlbAd", "GewuCache"),
        ("GewuCache", "GewuCacheRefill"),
        ("GewuCacheRefill", "WumingMemUnit"),
        ("WumingMemUnit", "memData_reg"),
    ]
    p2_pairs = [
        ("ip_reg", "excp"),
        ("excp", "trapNum"),
        ("escape", "redirect"),
    ]

    def check_path(name: str, section: str, pairs: list[tuple[str, str]]) -> None:
        rows = table_rows(section)
        if len(rows) < len(pairs):
            errors.append(f"{name} has {len(rows)} breakpoint rows, expected >= {len(pairs)}")
        row_texts = []
        for cells in rows:
            if len(cells) < 5:
                errors.append(f"{name} breakpoint row has {len(cells)} cells, expected 5")
                continue
            row_texts.append(cells)
            if not re.search(r"寄存器|Reg|Queue|Decoupled|Valid|拍|握手", cells[3]):
                errors.append(f"{name} breakpoint row has no register/cycle change: {cells[1]}")
            if not cells[4].strip():
                errors.append(f"{name} breakpoint row has empty reason: {cells[1]}")
        for a, b in pairs:
            if not any(a in " ".join(c) and b in " ".join(c) for c in row_texts):
                errors.append(f"{name} missing breakpoint hop: {a} -> {b}")
        notes.append(f"breakpoints: {name} rows={len(rows)} hops={len(pairs)}")

    check_path("P1", p1, p1_pairs)
    check_path("P2", p2, p2_pairs)


def check_sync(text: str, errors: list[str], notes: list[str]) -> None:
    block = extract_block(text, SYNC_BEGIN, SYNC_END, "sync", errors)
    if not block:
        return
    rows = table_rows(block)
    if len(rows) < 12:
        errors.append(f"sync table has {len(rows)} rows, expected >= 12")
    if not STATE_DOC.is_file():
        errors.append(f"missing machine-state document: {STATE_DOC}")
        return
    headings = []
    for line in STATE_DOC.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("#"):
            headings.append(strip_md(line.lstrip("#").strip()))
    for cells in rows:
        if len(cells) < 3:
            errors.append(f"sync row has {len(cells)} cells, expected 3")
            continue
        chapter = strip_md(cells[0])
        if not any(chapter in h or h in chapter for h in headings):
            errors.append(f"MISSING-SYNC-CHAPTER {chapter}")
        if not cells[1].strip() or not cells[2].strip():
            errors.append(f"sync row lacks sync point/direction: {chapter}")
    notes.append(f"sync: rows={len(rows)}")


def check_split(text: str, errors: list[str], notes: list[str]) -> None:
    block = extract_block(text, SPLIT_BEGIN, SPLIT_END, "split", errors)
    if not block:
        return
    for token in ("016", "017", "018", "019"):
        if not re.search(rf"(?<![0-9]){token}(?![0-9])", block):
            errors.append(f"split block missing task number {token}")
    if block.count("可达 FAIL") < 4:
        errors.append("split block must state reachable FAIL for every task 016–019")
    if "依赖" not in block:
        errors.append("split block missing dependency column")
    rows = table_rows(block)
    notes.append(f"split: rows={len(rows)}")


def check_forbidden(text: str, errors: list[str], notes: list[str]) -> None:
    if re.search(r"\.work/", text):
        errors.append("document contains a forbidden runtime work-tree path")
    if re.search(r"/tmp/|/home/|/mnt/|~/", text):
        errors.append("document contains a forbidden absolute/home path")
    if re.search(r"\bm[0-9]{2,3}-[a-z][a-z0-9_]*-[0-9]{3,4}[a-z]?\b", text):
        errors.append("document contains a task id")
    if re.search(
        r"(?:(?<=\bpre-)|(?<=\bpost-)|(?<![A-Za-z0-9_-]))"
        r"(?:INFRA|SPEC|TESTCASES|LLVM|QEMU|INTEG|GEM5|USERLAND|LINUX|GOLDEN)-[0-9]{3,4}[a-z]?\b",
        text,
    ):
        errors.append("document contains a legacy task id")
    if "rocket-chip" in text or "generators/" in text:
        errors.append("document contains a Rocket source-tree path")
    if re.search(r"[A-Za-z0-9_.-]+/[\w./-]*\.scala\b", text):
        errors.append("document contains a path-qualified Scala filename; use bare filenames")
    for name in ("NBDcache.scala", "ICache.scala", "PTW.scala", "TLB.scala", "CSR.scala"):
        if name not in text:
            errors.append(f"document does not cite Rocket file {name}")
    notes.append("forbidden-patterns checked")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--doc", type=Path, default=DOC)
    args = parser.parse_args()
    errors: list[str] = []
    notes: list[str] = []
    if not args.doc.is_file():
        print(f"ERROR: missing document: {args.doc}")
        return 1
    text = args.doc.read_text(encoding="utf-8", errors="replace")
    check_forbidden(text, errors, notes)
    check_modules(text, errors, notes)
    check_breakpoints(text, errors, notes)
    check_sync(text, errors, notes)
    check_split(text, errors, notes)
    for note in notes:
        print(f"note: {note}")
    if errors:
        for err in errors:
            print(f"ERROR: {err}")
        print(f"SUMMARY: FAIL failures={len(errors)}")
        return 1
    print("SUMMARY: PASS failures=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
