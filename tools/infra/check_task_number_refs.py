#!/usr/bin/env python3
"""check-task-number-refs: task ids belong in `.tao/**` and component changelogs only.

Rule (see `AGENTS.md`「注释与出处」):
  Code, tools, tests and document bodies must not cite task ids
  (``m<NN>-<module>-<NNN>`` or the legacy uppercase ``<MODULE>-<NNN>`` form).

Scope:
  ``toolchain/ sim/ kernel/ components/ userland/ firmware/ tools/ tests/
  docs/ fpga/ contracts/ manifests/ idl/ spec/``.
  Exempt: anything under ``.tao/`` (outside the roots anyway), any
  ``changelog.md``, ``.git`` / ``.work`` / ``.cache`` segments, and binary
  files (NUL byte in the first block).

Modes:
  * default       -> report only: per-root counts + sample hits, rc=0;
  * ``--check``   -> same report, rc=1 when hits remain;
  * ``--self-test`` -> inject / exempt / binary branches, each able to fail.

Self-test fixtures: synthetic task ids inside a ``--self-test`` function or a
fixture assignment are marked with a ``@gate-fixture`` comment; the marked
line span is skipped, unmarked lines are still hits.

Usage:
    python3 tools/infra/check_task_number_refs.py [--root DIR] [--all] [PATH ...]
    python3 tools/infra/check_task_number_refs.py --check [PATH ...]
    python3 tools/infra/check_task_number_refs.py --self-test

Exit codes: 0 = report mode, or --check with no hits; 1 = --check with hits;
2 = missing/empty scan root or bad usage.
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SCAN_ROOTS = (
    "toolchain",
    "sim",
    "kernel",
    "components",
    "userland",
    "firmware",
    "tools",
    "tests",
    "docs",
    "fpga",
    "contracts",
    "manifests",
    "idl",
    "spec",
)

EXEMPT_SEGMENTS = (".git", ".work", ".cache", "__pycache__")
EXEMPT_NAMES = ("changelog.md",)
# Self-test fixtures carry synthetic task ids; mark the enclosing function or
# assignment with this comment and the marked line span is skipped.
FIXTURE_MARKER = "@gate-fixture"

# Current task ids: m<NN>-<module>-<NNN[N]>, optional trailing task-class letter.
MODERN_RE = re.compile(r"\bm[0-9]{2,3}-[a-z][a-z0-9_]*-[0-9]{3,4}[a-z]?\b")
# Legacy uppercase ids from the pre-M12 ledgers.  The optional ``pre-``/``post-``
# prefixes are part of the citation form; ADR/ISS are not task-id prefixes and
# must not match.
LEGACY_RE = re.compile(
    r"(?:(?<=\bpre-)|(?<=\bpost-)|(?<![A-Za-z0-9_-]))"
    r"(?:INFRA|SPEC|TESTCASES|LLVM|QEMU|INTEG|GEM5|USERLAND|LINUX|GOLDEN)"
    r"-[0-9]{3,4}[a-z]?\b"
)


FIXTURE_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                 ast.Assign, ast.AnnAssign)


def _fixture_lines(rel: Path, text: str) -> set[int]:
    """Line span of Python nodes marked with ``FIXTURE_MARKER``.

    A node is marked when its first line carries the marker, or when the
    previous line is a marker-only comment (for triple-quoted assignments).
    """
    if rel.suffix != ".py":
        return set()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    src = text.splitlines()
    span: set[int] = set()

    def marked(lineno: int) -> bool:
        if 1 <= lineno <= len(src) and FIXTURE_MARKER in src[lineno - 1]:
            return True
        return (2 <= lineno <= len(src)
                and src[lineno - 2].lstrip().startswith("#")
                and FIXTURE_MARKER in src[lineno - 2])

    for node in ast.walk(tree):
        if isinstance(node, FIXTURE_NODES) and marked(node.lineno):
            end = getattr(node, "end_lineno", None) or node.lineno
            span.update(range(node.lineno, end + 1))
    return span


def _iter_files(root: Path, base: Path):
    if base.is_file():
        rel = base.relative_to(root)
        if any(p in EXEMPT_SEGMENTS for p in rel.parts) or base.name in EXEMPT_NAMES:
            return
        try:
            data = base.read_bytes()
        except OSError:
            return
        if b"\x00" not in data:
            yield rel, data.decode("utf-8", errors="replace")
        return
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in EXEMPT_SEGMENTS)
        for fn in sorted(filenames):
            path = Path(dirpath) / fn
            rel = path.relative_to(root)
            if any(p in EXEMPT_SEGMENTS for p in rel.parts):
                continue
            if fn in EXEMPT_NAMES:
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            if b"\x00" in data:
                continue
            yield rel, data.decode("utf-8", errors="replace")


def _hits(text: str, exempt: set[int] | None = None) -> list[tuple[int, str, int]]:
    out: list[tuple[int, str, int]] = []
    exempt = exempt or set()
    for i, line in enumerate(text.splitlines(), 1):
        if i in exempt or FIXTURE_MARKER in line:
            continue
        found = MODERN_RE.findall(line) + LEGACY_RE.findall(line)
        if found:
            out.append((i, line.strip()[:120], len(found)))
    return out


def scan(root: Path, scopes: list[str] | None = None):
    """Return (per-file hits, total occurrences, per-root counts, missing roots, files read)."""
    per_file: dict[str, list[tuple[int, str, int]]] = {}
    per_root: dict[str, int] = {}
    missing: list[Path] = []
    scanned = 0
    if scopes:
        bases = []
        for scope in scopes:
            base = (root / scope).resolve()
            if not (base.is_dir() or base.is_file()):
                missing.append(base)
                continue
            bases.append(base)
    else:
        bases = [root / name for name in SCAN_ROOTS]
        missing = [b for b in bases if not b.is_dir()]
        bases = [b for b in bases if b.is_dir()]
    for base in bases:
        key = (base.relative_to(root.resolve()).parts[0]
               if base.is_relative_to(root.resolve()) else base.name)
        for rel, text in _iter_files(root, base):
            scanned += 1
            found = _hits(text, _fixture_lines(rel, text))
            if found:
                per_file[rel.as_posix()] = found
                per_root[key] = per_root.get(key, 0) + sum(n for _, _, n in found)
    total = sum(n for found in per_file.values() for _, _, n in found)
    return per_file, total, per_root, missing, scanned


def report(per_file: dict[str, list[tuple[int, str, int]]], per_root: dict[str, int],
           total: int, show_all: bool) -> None:
    print("check-task-number-refs: task ids outside .tao/ and changelog.md")
    for name in SCAN_ROOTS:
        n = per_root.get(name, 0)
        files = sum(1 for rel in per_file if rel.split("/", 1)[0] == name)
        print(f"  {name}\tfiles={files}\toccurrences={n}")
    for name in sorted(set(per_root) - set(SCAN_ROOTS)):
        files = sum(1 for rel in per_file if rel.split("/", 1)[0] == name)
        print(f"  {name}\tfiles={files}\toccurrences={per_root[name]}")
    print(f"TOTAL\tfiles={len(per_file)}\toccurrences={total}")
    ordered = sorted(per_file.items(), key=lambda kv: (-sum(n for _, _, n in kv[1]), kv[0]))
    detail = ordered if show_all else ordered[:20]
    for rel, found in detail:
        line_no, excerpt, _n = found[0]
        hits = sum(n for _, _, n in found)
        print(f"  HIT {rel}: {hits}  e.g. L{line_no}: {excerpt}")
    if not show_all and len(ordered) > len(detail):
        print(f"  ... {len(ordered) - len(detail)} more files (use --all)")


def run(root: Path, show_all: bool, check: bool, scopes: list[str] | None = None) -> int:
    per_file, total, per_root, missing, scanned = scan(root, scopes)
    if missing:
        for base in missing:
            print(f"check-task-number-refs: missing scan root: {base}", file=sys.stderr)
        return 2
    if scanned == 0:
        print("check-task-number-refs: no files read under the scan roots", file=sys.stderr)
        return 2
    if total == 0:
        print("check-task-number-refs: PASS (0 hits under the scan roots)")
        return 0
    report(per_file, per_root, total, show_all)
    if check:
        print("check-task-number-refs: FAIL (--check: keep the audit trail in .tao/** or changelog.md)")
        return 1
    print("check-task-number-refs: REPORT (exit 0; re-run with --check to fail on hits)")
    return 0


# ---------------------------------------------------------------------------
# Self-test: every branch must be able to fail.
# ---------------------------------------------------------------------------

def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _roots(root: Path) -> None:
    for name in SCAN_ROOTS:
        (root / name).mkdir(parents=True, exist_ok=True)


def _sample_modern() -> str:
    return "m" + "20-foo-001"


def _sample_legacy() -> str:
    return "INFRA" + "-777t"


def _sample_golden() -> str:
    return "GOLDEN" + "-001t"


def _expect(root: Path, expected: int, label: str) -> bool:
    per_file, total, per_root, _missing, _scanned = scan(root)
    ok = total == expected and sum(per_root.values()) == total
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}: expected {expected}, got {total} "
          f"(roots sum {sum(per_root.values())}; files {sorted(per_file)})")
    return ok


def self_test() -> int:
    ok = True
    with tempfile.TemporaryDirectory(prefix="check-task-number-refs-") as td:
        root = Path(td)
        _roots(root)
        clean = "no ids here\n"
        for name in SCAN_ROOTS:
            _write(root, f"{name}/clean.txt", clean)
        # Exempt branches: changelog, .work/.cache/.git segments, binary payload.
        _write(root, "components/foo/changelog.md", f"fixed in {_sample_modern()}\n")
        _write(root, "tools/.cache/x.py", f"# {_sample_modern()}\n")
        _write(root, "tests/.work/y.txt", f"# {_sample_modern()}\n")
        _write(root, "docs/.git/z.md", f"# {_sample_modern()}\n")
        blob = root / "sim" / "blob.bin"
        blob.write_bytes(b"\x00\x01" + _sample_modern().encode() + b"\x00")
        # Non-matching near misses must not count.
        near = "ISS-123 ADR-0012 " + "m" + "20-foo-1 foo-001\n"
        _write(root, "kernel/near.c", near)
        ok &= _expect(root, 0, "clean tree (exempt + binary + near-miss)")

        print("self-test: inject a current-form id into tools/ -> 1")
        _write(root, "tools/a.py", f"# {_sample_modern()}\n")
        ok &= _expect(root, 1, "tools/ injection")
        rc = run(root, show_all=False, check=True)
        ok &= rc == 1
        print(f"  [{'PASS' if rc == 1 else 'FAIL'}] --check on injected tree rc={rc} (expected 1)")
        rc = run(root, show_all=False, check=False)
        ok &= rc == 0
        print(f"  [{'PASS' if rc == 0 else 'FAIL'}] report mode rc={rc} (expected 0)")

        print("self-test: inject the legacy form into docs/ -> 2")
        _write(root, "docs/b.md", f"see {_sample_legacy()}\n")
        ok &= _expect(root, 2, "docs/ injection")

        print("self-test: legacy GOLDEN prefix counts -> 3")
        _write(root, "docs/golden.md", f"see {_sample_golden()}\n")
        ok &= _expect(root, 3, "GOLDEN injection")
        _write(root, "docs/golden.md", clean)
        ok &= _expect(root, 2, "GOLDEN line removed")

        print("self-test: two ids on one line count as two occurrences -> 4")
        _write(root, "docs/two.txt", f"{_sample_modern()} and {_sample_legacy()}\n")
        ok &= _expect(root, 4, "two ids on one line")
        _write(root, "docs/two.txt", clean)
        ok &= _expect(root, 2, "two-id line removed")

        print("self-test: write the same id into a changelog -> still 2 (exemption)")
        _write(root, "components/foo/changelog.md", f"fixed in {_sample_modern()} and {_sample_legacy()}\n")
        ok &= _expect(root, 2, "changelog exemption")

        print("self-test: inject into each remaining root -> one hit each")
        roots_with_hits = ("spec", "manifests", "contracts", "idl", "fpga", "firmware", "userland", "toolchain", "sim", "kernel", "tests")
        base_total = 2
        for name in roots_with_hits:
            _write(root, f"{name}/hit.txt", f"{_sample_modern()}\n")
            base_total += 1
            ok &= _expect(root, base_total, f"{name}/ counted")
        for name in roots_with_hits:
            _write(root, f"{name}/hit.txt", clean)
            base_total -= 1
        ok &= _expect(root, 2, "all roots reverted")

        print("self-test: remove every injection -> 0 and --check rc=0")
        _write(root, "tools/a.py", clean)
        _write(root, "docs/b.md", clean)
        ok &= _expect(root, 0, "clean again")
        print("self-test: pre-/post- composite ids are citations -> 2")
        _write(root, "docs/prepost.md",
               f"pre-{_sample_legacy()} post-{_sample_golden()}\n")
        ok &= _expect(root, 2, "pre-/post- forms")
        print("self-test: pre-ADR / pre-ISS are not task ids -> 0")
        _write(root, "docs/prepost.md", "pre-ADR-003 pre-ISS-465\n")
        ok &= _expect(root, 0, "pre-ADR / pre-ISS")
        _write(root, "docs/prepost.md", clean)
        rc = run(root, show_all=False, check=True)
        ok &= rc == 0
        print(f"  [{'PASS' if rc == 0 else 'FAIL'}] --check after restore rc={rc} (expected 0)")

    with tempfile.TemporaryDirectory(prefix="check-task-number-refs-scope-") as td:
        root = Path(td)
        _roots(root)
        for name in SCAN_ROOTS:
            _write(root, f"{name}/clean.txt", clean)
        _write(root, "tools/scope.py", f"# {_sample_modern()}\n")
        _write(root, "docs/scope.md", f"# {_sample_modern()}\n")
        print("self-test: positional scope counts only the named directory -> 1")
        per_file, total, _per_root, _missing, _scanned = scan(root, ["docs"])
        ok &= total == 1 and list(per_file) == ["docs/scope.md"]
        print(f"  [{'PASS' if ok else 'FAIL'}] scoped dir: total={total} files={list(per_file)}")
        print("self-test: positional scope accepts a single file -> 1")
        per_file, total, _per_root, _missing, _scanned = scan(root, ["tools/scope.py"])
        ok &= total == 1 and list(per_file) == ["tools/scope.py"]
        print(f"  [{'PASS' if ok else 'FAIL'}] scoped file: total={total} files={list(per_file)}")
        _write(root, "docs/scope.md", clean)
        _write(root, "tools/scope.py", clean)
        _per_file, total, _per_root, _missing, _scanned = scan(root, ["docs", "tools/scope.py"])
        ok &= total == 0
        print(f"  [{'PASS' if total == 0 else 'FAIL'}] scoped restore: total={total}")

    with tempfile.TemporaryDirectory(prefix="check-task-number-refs-fixture-") as td:
        root = Path(td)
        _roots(root)
        for name in SCAN_ROOTS:
            _write(root, f"{name}/clean.txt", clean)
        marked = ("def self_test():  # " + FIXTURE_MARKER + "\n"
                  f"    fixture = \"{_sample_modern()}\"\n")
        _write(root, "tools/marked.py", marked)
        print("self-test: marked self-test body is exempt -> 0")
        ok &= _expect(root, 0, "fixture marker on the function")
        _write(root, "tools/marked.py", marked.replace("  # " + FIXTURE_MARKER, ""))
        print("self-test: the same fixture without the marker is a hit -> 1")
        ok &= _expect(root, 1, "unmarked fixture")
        _write(root, "tools/marked.py", clean)
        assignment = ("# " + FIXTURE_MARKER + "\n"
                      f"_FIXTURE = \"{_sample_modern()}\"\n")
        _write(root, "tools/marked.py", assignment)
        print("self-test: marker comment above an assignment is exempt -> 0")
        ok &= _expect(root, 0, "fixture marker above an assignment")

    with tempfile.TemporaryDirectory(prefix="check-task-number-refs-missing-") as td:
        root = Path(td)
        _roots(root)
        _write(root, "tools/a.py", f"{_sample_modern()}\n")
        (root / "spec").rmdir()
        print("self-test: missing scan root -> rc=2")
        rc = run(root, show_all=False, check=True)
        ok &= rc == 2
        print(f"  [{'PASS' if rc == 2 else 'FAIL'}] --check with a missing root rc={rc} (expected 2)")

    with tempfile.TemporaryDirectory(prefix="check-task-number-refs-empty-") as td:
        print("self-test: empty tree (no scan roots) -> rc=2")
        rc = run(Path(td), show_all=False, check=True)
        ok &= rc == 2
        print(f"  [{'PASS' if rc == 2 else 'FAIL'}] --check on empty tree rc={rc} (expected 2)")

    print(f"check-task-number-refs self-test: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=ROOT, help="repo root (default: script's repo)")
    ap.add_argument("--all", action="store_true", help="list every hit file, not just the top 20")
    ap.add_argument("--check", action="store_true", help="fail (rc=1) on hits; default is report-only")
    ap.add_argument("--self-test", action="store_true", help="run the inject/exempt/binary self-test")
    ap.add_argument("paths", nargs="*", metavar="PATH",
                    help="scan only these repo-relative paths (default: the 14 scan roots)")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    root = args.root.resolve()
    if not root.is_dir():
        print(f"check-task-number-refs: --root is not a directory: {root}", file=sys.stderr)
        return 2
    return run(root, show_all=args.all, check=args.check, scopes=args.paths or None)


if __name__ == "__main__":
    raise SystemExit(main())
