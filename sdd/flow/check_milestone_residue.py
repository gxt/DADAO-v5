#!/usr/bin/env python3
"""check-milestone-residue: milestone numbers and milestone-prefixed paths belong in the whitelist only.

Rule (see ``sdd/process/Process-04-里程碑归档规范.md`` §8):
  Outside the whitelist, no file body may carry a standalone milestone number
  ``M<nn>`` (1–23), and no path component may be a milestone-prefixed name
  (``M<nn>...``, ``m<nn>-...`` (two-digit prefix), ``milestones-m<nn>...``,
  ``issues-m<nn>...``).

Whitelist / scan roots / binary skipping: shared with
``sdd/flow/check_task_number_refs.py`` (Process-04 §8):
  exempt ``.tao/**``, ``**/changelog.md``, root ``README.md``,
  ``docs/TestReports/**``, ``docs/DDLN/**``, ``tdd/data/**``, ``AGENTS.md``,
  ``.opencode/**``, ``sdd/process/**``, ``*.patch`` and runtime segments.

Modes:
  * default       -> report only, rc=0;
  * ``--check``   -> rc=1 on any milestone-number or milestone-prefixed path hit;
  * ``--self-test`` -> clean / content-inject / filename-inject / exempt / binary, each able to fail.

Usage:
    python3 sdd/flow/check_milestone_residue.py [--root DIR] [--all] [PATH ...]
    python3 sdd/flow/check_milestone_residue.py --check [PATH ...]
    python3 sdd/flow/check_milestone_residue.py --self-test

Exit codes: 0 = report mode or --check clean; 1 = --check with hits;
2 = missing/empty scan root or bad usage.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import check_task_number_refs as task_gate  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

# Standalone milestone number (1–23); a leading/trailing ASCII word char excludes CM10 / M45 / M0 / M24.
M_NAME_RE = re.compile(r"(?<![A-Za-z0-9_])M(?:[1-9]|1[0-9]|2[0-3])(?![A-Za-z0-9_])")
# Milestone-prefixed file/dir names.
PATH_NAME_RES = (
    re.compile(r"(?<![A-Za-z0-9])M[0-9]{1,2}(?![0-9])"),
    re.compile(r"(?<![A-Za-z0-9_])m[0-9]{2,}-"),
    re.compile(r"(?:milestones|issues)-m[0-9]+"),
)


def _name_residue(component: str) -> bool:
    return any(rx.search(component) for rx in PATH_NAME_RES)


def _walk_names(root: Path, base: Path):
    """Yield relative paths (dirs and files) under *base* whose own name is a residue."""
    root = root.resolve()
    if base.is_file():
        rel = base.resolve().relative_to(root)
        if not task_gate.exempt_rel(rel) and _name_residue(rel.name):
            yield rel
        return
    if base.is_dir() and _name_residue(base.name):
        rel = base.resolve().relative_to(root)
        if not task_gate.exempt_rel(rel):
            yield rel
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        dpath = Path(dirpath)
        rel_dir = dpath.resolve().relative_to(root)
        keep = []
        for d in sorted(dirnames):
            if d in task_gate.EXEMPT_SEGMENTS:
                continue
            rel = rel_dir / d
            if task_gate._exempt_dir(rel):
                continue
            keep.append(d)
            if _name_residue(d) and not task_gate.exempt_rel(rel):
                yield rel
        dirnames[:] = keep
        for fn in sorted(filenames):
            rel = rel_dir / fn
            if task_gate.exempt_rel(rel):
                continue
            if _name_residue(fn):
                yield rel


def _content_hits(text: str) -> list[tuple[int, str, int]]:
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        n = len(M_NAME_RE.findall(line))
        if n:
            out.append((i, line.strip()[:120], n))
    return out


def scan(root: Path, scopes: list[str] | None = None):
    root = root.resolve()
    per_file: dict[str, list[tuple[int, str, int]]] = {}
    per_root: dict[str, int] = {}
    name_hits: list[str] = []
    missing: list[Path] = []
    scanned = 0
    if scopes:
        bases: list[tuple[str, Path]] = []
        for scope in scopes:
            base = (root / scope).resolve()
            if not (base.is_dir() or base.is_file()):
                missing.append(base)
                continue
            bases.append((scope, base))
    else:
        bases = []
        for name in task_gate.SCAN_ROOTS:
            base = root / name
            if not (base.is_dir() or base.is_file()):
                missing.append(base)
                continue
            bases.append((name, base))
    for key, base in bases:
        for rel, text in task_gate.iter_files(root, base):
            scanned += 1
            found = _content_hits(text)
            if found:
                per_file[rel.as_posix()] = found
                per_root[key] = per_root.get(key, 0) + sum(n for _, _, n in found)
        for rel in _walk_names(root, base):
            name_hits.append(rel.as_posix())
    total = sum(n for found in per_file.values() for _, _, n in found)
    return per_file, total, per_root, name_hits, missing, scanned


def report(per_file, per_root, total, name_hits, show_all) -> None:
    print("check-milestone-residue: milestone numbers / milestone-prefixed paths outside the whitelist")
    for name in task_gate.SCAN_ROOTS:
        n = per_root.get(name, 0)
        files = sum(1 for rel in per_file if rel.startswith(name))
        print(f"  {name}\tfiles={files}\toccurrences={n}")
    for name in sorted(set(per_root) - set(task_gate.SCAN_ROOTS)):
        files = sum(1 for rel in per_file if rel.startswith(name))
        print(f"  {name}\tfiles={files}\toccurrences={per_root[name]}")
    print(f"CONTENT\tfiles={len(per_file)}\toccurrences={total}")
    print(f"PATHS\tcount={len(name_hits)}")
    for rel in (name_hits if show_all else name_hits[:20]):
        print(f"  PATH {rel}")
    if not show_all and len(name_hits) > 20:
        print(f"  ... {len(name_hits) - 20} more paths (use --all)")
    ordered = sorted(per_file.items(), key=lambda kv: (-sum(n for _, _, n in kv[1]), kv[0]))
    for rel, found in (ordered if show_all else ordered[:20]):
        line_no, excerpt, _n = found[0]
        print(f"  HIT {rel}: {sum(n for _, _, n in found)}  e.g. L{line_no}: {excerpt}")


def run(root: Path, show_all: bool, check: bool, scopes: list[str] | None = None) -> int:
    per_file, total, per_root, name_hits, missing, scanned = scan(root, scopes)
    if missing:
        for base in missing:
            print(f"check-milestone-residue: missing scan root: {base}", file=sys.stderr)
        return 2
    if scanned == 0:
        print("check-milestone-residue: no files read under the scan roots", file=sys.stderr)
        return 2
    if total == 0 and not name_hits:
        print("check-milestone-residue: PASS (0 milestone-number hits / 0 milestone-prefixed paths)")
        return 0
    report(per_file, per_root, total, name_hits, show_all)
    if check:
        print("check-milestone-residue: FAIL (--check: move audit trail / historical names into the whitelist)")
        return 1
    print("check-milestone-residue: REPORT (exit 0; re-run with --check to fail on hits)")
    return 0


# ---------------------------------------------------------------------------
# Self-test: every branch must be able to fail.
# ---------------------------------------------------------------------------

def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _m(n: int) -> str:
    return "M" + str(n)


def _expect(root: Path, content: int, paths: int, label: str) -> bool:
    per_file, total, per_root, name_hits, _missing, _scanned = scan(root)
    ok = total == content and len(name_hits) == paths and sum(per_root.values()) == total
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}: content={total} paths={len(name_hits)} "
          f"(expected {content}/{paths}; files={sorted(per_file)}; paths={sorted(name_hits)})")
    return ok


def self_test() -> int:
    ok = True
    with tempfile.TemporaryDirectory(prefix="check-milestone-residue-") as td:
        root = Path(td)
        task_gate._roots(root)
        clean = "clean line\n"
        # Exempt paths/files carry milestone numbers or milestone-prefixed names.
        _write(root, ".tao/archive/" + _m(9) + "/README.md", _m(9) + "\n")
        _write(root, "docs/TestReports/" + _m(9) + "-hist.md", _m(9) + "\n")
        _write(root, "docs/DDLN/" + _m(10) + "-note.md", _m(10) + "\n")
        _write(root, "tdd/data/m" + "12-016.json", _m(12) + "\n")
        _write(root, "sdd/process/" + _m(11) + ".md", _m(11) + "\n")
        _write(root, "hdl/foo/changelog.md", _m(9) + "\n")
        _write(root, "README.md", _m(9) + "\n")
        _write(root, "AGENTS.md", _m(9) + "\n")
        _write(root, ".opencode/" + _m(9) + ".md", _m(9) + "\n")
        _write(root, "idl/x.patch", _m(9) + "\n")
        _write(root, "hdl/foo/blob.bin", "x\x00" + _m(9))
        (root / "docs/nonutf8.dat").write_bytes(b"\xff\xfe" + _m(9).encode())
        # Near misses: out-of-range, prefixed, single-digit lowercase prefix.
        _write(root, "kernel/near.c", "M45 M0 M24 CM10\n")
        _write(root, "toolchain/m6-clean.ll", clean)
        (root / "toolchain/codegen/m4").mkdir(parents=True, exist_ok=True)
        _write(root, "toolchain/codegen/m4/x.ll", clean)
        # Positional scope honours the whitelist.
        per_file, total, _pr, name_hits, _m2, _s = scan(root, [".tao"])
        ok &= total == 0 and not name_hits
        print(f"  [{'PASS' if total == 0 and not name_hits else 'FAIL'}] whitelisted positional scope: {total}/{len(name_hits)}")
        ok &= _expect(root, 0, 0, "clean tree (exempt + binary + near-miss)")

        print("self-test: inject one milestone number into sdd/flow/a.py -> content 1")
        _write(root, "sdd/flow/a.py", "see " + _m(9) + "\n")
        ok &= _expect(root, 1, 0, "content injection")
        rc = run(root, show_all=False, check=True)
        ok &= rc == 1
        print(f"  [{'PASS' if rc == 1 else 'FAIL'}] --check on content hit rc={rc} (expected 1)")
        rc = run(root, show_all=False, check=False)
        ok &= rc == 0
        print(f"  [{'PASS' if rc == 0 else 'FAIL'}] report mode rc={rc} (expected 0)")
        _write(root, "sdd/flow/a.py", clean)
        ok &= _expect(root, 0, 0, "content injection removed")

        print("self-test: inject M<nn>-prefixed file -> paths 1")
        _write(root, "sdd/flow/" + _m(10) + "-demo.md", clean)
        ok &= _expect(root, 0, 1, "uppercase milestone filename")
        rc = run(root, show_all=False, check=True)
        ok &= rc == 1
        print(f"  [{'PASS' if rc == 1 else 'FAIL'}] --check on filename hit rc={rc} (expected 1)")
        (root / "sdd/flow" / (_m(10) + "-demo.md")).unlink()
        ok &= _expect(root, 0, 0, "uppercase milestone filename removed")

        print("self-test: inject m<nn>-prefixed file -> paths 1")
        _write(root, "sdd/flow/m" + "12-demo.ll", clean)
        ok &= _expect(root, 0, 1, "lowercase m<nn>- filename")
        (root / "sdd/flow" / ("m" + "12-demo.ll")).unlink()

        print("self-test: inject milestones-m<nn> / issues-m<nn> files -> paths 2")
        _write(root, "sdd/contracts/milestones-m" + "12.md", clean)
        _write(root, "idl/issues-m" + "20.yaml", clean)
        ok &= _expect(root, 0, 2, "ledger filename residue")
        (root / "sdd/contracts" / ("milestones-m" + "12.md")).unlink()
        (root / "idl" / ("issues-m" + "20.yaml")).unlink()

        print("self-test: inject a milestone-prefixed directory -> paths 1")
        _write(root, "sdd/tools/" + _m(9) + "/clean.txt", clean)
        ok &= _expect(root, 0, 1, "milestone directory residue")
        (root / "sdd/tools" / _m(9) / "clean.txt").unlink()
        (root / "sdd/tools" / _m(9)).rmdir()

        print("self-test: content and filename hits combined -> content 1, paths 1")
        _write(root, "docs/b.md", _m(20) + "\n")
        _write(root, "docs/" + _m(11) + "-x.md", clean)
        ok &= _expect(root, 1, 1, "combined residue")
        _write(root, "docs/b.md", clean)
        (root / "docs" / (_m(11) + "-x.md")).unlink()
        ok &= _expect(root, 0, 0, "combined residue removed")

        print("self-test: inject into every remaining root -> one content hit each")
        base_total = 0
        for name in task_gate.SCAN_ROOTS:
            if name in ("sdd/flow", "docs"):
                continue
            if name in task_gate.FILE_ROOTS:
                with open(root / name, "a", encoding="utf-8") as fh:
                    fh.write(_m(9) + "\n")
            else:
                _write(root, f"{name}/hit.txt", _m(9) + "\n")
            base_total += 1
            ok &= _expect(root, base_total, 0, f"{name} counted")
        for name in task_gate.SCAN_ROOTS:
            if name in ("sdd/flow", "docs"):
                continue
            if name in task_gate.FILE_ROOTS:
                _write(root, name, clean)
            else:
                _write(root, f"{name}/hit.txt", clean)
            base_total -= 1
        ok &= _expect(root, 0, 0, "all roots reverted")
        rc = run(root, show_all=False, check=True)
        ok &= rc == 0
        print(f"  [{'PASS' if rc == 0 else 'FAIL'}] --check after restore rc={rc} (expected 0)")

    with tempfile.TemporaryDirectory(prefix="check-milestone-residue-scope-") as td:
        root = Path(td)
        task_gate._roots(root)
        _write(root, "docs/scope.md", _m(9) + "\n")
        _write(root, "docs/" + _m(9) + "-only.md", clean)
        per_file, total, _pr, name_hits, _miss, _s = scan(root, ["docs"])
        ok &= total == 1 and name_hits == ["docs/" + _m(9) + "-only.md"]
        print(f"  [{'PASS' if ok else 'FAIL'}] scoped dir: content={total} paths={name_hits}")

    with tempfile.TemporaryDirectory(prefix="check-milestone-residue-missing-") as td:
        root = Path(td)
        task_gate._roots(root)
        (root / "docs").rename(root / "docs-gone")
        rc = run(root, show_all=False, check=True)
        ok &= rc == 2
        print(f"  [{'PASS' if rc == 2 else 'FAIL'}] missing scan root rc={rc} (expected 2)")

    with tempfile.TemporaryDirectory(prefix="check-milestone-residue-empty-") as td:
        rc = run(Path(td), show_all=False, check=True)
        ok &= rc == 2
        print(f"  [{'PASS' if rc == 2 else 'FAIL'}] empty tree rc={rc} (expected 2)")

    print(f"check-milestone-residue self-test: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=ROOT, help="repo root (default: script's repo)")
    ap.add_argument("--all", action="store_true", help="list every hit file/path, not just the top 20")
    ap.add_argument("--check", action="store_true", help="fail (rc=1) on hits; default is report-only")
    ap.add_argument("--self-test", action="store_true", help="run the clean/inject/exempt/binary self-test")
    ap.add_argument("paths", nargs="*", metavar="PATH",
                    help="scan only these repo-relative paths (default: non-whitelist scan roots)")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    root = args.root.resolve()
    if not root.is_dir():
        print(f"check-milestone-residue: --root is not a directory: {root}", file=sys.stderr)
        return 2
    return run(root, show_all=args.all, check=args.check, scopes=args.paths or None)


if __name__ == "__main__":
    raise SystemExit(main())
