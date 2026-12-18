#!/usr/bin/env python3
"""check-task-number-refs: task ids belong in the audit trail and historical exceptions only.

Rule (see ``AGENTS.md``「注释与出处」 and ``sdd/process/Process-04-里程碑归档规范.md``):
  Code, tools, tests and document bodies must not cite task ids
  (``m<NN>-<module>-<NNN>``, the legacy uppercase ``<MODULE>-<NNN>`` form, or
  ``ISS-m<NN>-<NNN>``).

Scope / whitelist (Process-04 §8):
  Non-whitelist roots = ``Makefile``, ``.gitignore``, ``.manifests.toml``,
  ``toolchain/``, ``sim/``, ``kernel/``, ``hdl/``, ``userland/``, ``firmware/``,
  ``sdd/flow/``, ``sdd/tools/``, ``sdd/contracts/``, ``sdd/data/``,
  ``sdd/spec/``, ``tdd/``, ``docs/``, ``idl/``.
  Whitelisted (exempt): ``.tao/**``, ``**/changelog.md``, root ``README.md``,
  ``docs/TestReports/**``, ``docs/DDLN/**``, ``tdd/data/**``, ``AGENTS.md``,
  ``.opencode/**``, ``sdd/process/**``, ``*.patch``, and runtime segments
  (``.git``/``.work``/``.cache``/``.dadao``/``.longrace``/``__pycache__``).
  Binary payloads (NUL byte or invalid UTF-8) are skipped.

Modes:
  * default       -> report only: per-root counts + sample hits, rc=0;
  * ``--check``   -> same report, rc=1 when hits remain;
  * ``--self-test`` -> clean / inject / exempt / binary branches, each able to fail.

Usage:
    python3 sdd/flow/check_task_number_refs.py [--root DIR] [--all] [PATH ...]
    python3 sdd/flow/check_task_number_refs.py --check [PATH ...]
    python3 sdd/flow/check_task_number_refs.py --self-test

Exit codes: 0 = report mode, or --check with no hits; 1 = --check with hits;
2 = missing/empty scan root or bad usage.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SCAN_ROOTS = (
    "Makefile",
    ".gitignore",
    ".manifests.toml",
    "toolchain",
    "sim",
    "kernel",
    "hdl",
    "userland",
    "firmware",
    "sdd/flow",
    "sdd/tools",
    "sdd/contracts",
    "sdd/data",
    "sdd/spec",
    "tdd",
    "docs",
    "idl",
)
FILE_ROOTS = ("Makefile", ".gitignore", ".manifests.toml")

EXEMPT_SEGMENTS = (".git", ".work", ".cache", ".dadao", ".longrace", "__pycache__")
EXEMPT_PREFIXES = (
    (".tao",),
    (".opencode",),
    ("docs", "TestReports"),
    ("docs", "DDLN"),
    ("tdd", "data"),
    ("sdd", "process"),
)
EXEMPT_ROOT_FILES = ("AGENTS.md", "README.md")
EXEMPT_NAMES = ("changelog.md",)
EXEMPT_SUFFIXES = (".patch",)

# Current task ids: m<NN>-<module>-<NNN[N]>, optional trailing task-class letter.
MODERN_RE = re.compile(r"\bm[0-9]{2,3}-[a-z][a-z0-9_]*-[0-9]{3,4}[a-z]?\b")
# Legacy uppercase ids from the pre-modern ledgers.  Leading-hyphen forms
# (e.g. a ``- <MODULE>-<NNN>`` list item) are hits too; the optional
# ``pre-``/``post-`` prefixes are part of the citation form.  ADR/ISS are not
# task-id prefixes and must not match.
LEGACY_RE = re.compile(
    r"(?:(?<=\bpre-)|(?<=\bpost-)|(?<![A-Za-z0-9_]))"
    r"(?:INFRA|SPEC|TESTCASES|LLVM|QEMU|INTEG|GEM5|USERLAND|LINUX|GOLDEN)"
    r"-[0-9]{3,4}[a-z]?\b"
)
# Milestone-scoped issue ids (``ISS-mNN-NNN``); plain ``ISS-123`` is allowed.
ISS_M_RE = re.compile(r"\bISS-m[0-9]{2,3}-[0-9]{3,4}[a-z]?\b")


def exempt_rel(rel: Path) -> bool:
    """True when *rel* (repo-relative) is in the Process-04 §8 whitelist."""
    parts = rel.parts
    if not parts:
        return True
    if any(p in EXEMPT_SEGMENTS for p in parts):
        return True
    if rel.as_posix() in EXEMPT_ROOT_FILES:
        return True
    if parts[0] in (".tao", ".opencode"):
        return True
    for prefix in EXEMPT_PREFIXES:
        if len(parts) >= len(prefix) and parts[:len(prefix)] == prefix:
            return True
    if rel.name in EXEMPT_NAMES or rel.suffix in EXEMPT_SUFFIXES:
        return True
    return False


def _read_text(path: Path) -> str | None:
    """UTF-8 text, or None for binary payloads (NUL / undecodable bytes)."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _exempt_dir(rel: Path) -> bool:
    if not rel.parts:
        return False
    if any(p in EXEMPT_SEGMENTS for p in rel.parts):
        return True
    if rel.parts[0] in (".tao", ".opencode"):
        return True
    for prefix in EXEMPT_PREFIXES:
        if len(rel.parts) >= len(prefix) and rel.parts[:len(prefix)] == prefix:
            return True
    return False


def iter_files(root: Path, base: Path):
    """Yield ``(rel, text)`` for readable non-exempt files under *base*."""
    root = root.resolve()
    if base.is_file():
        rel = base.resolve().relative_to(root)
        if exempt_rel(rel):
            return
        text = _read_text(base)
        if text is not None:
            yield rel, text
        return
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        dpath = Path(dirpath)
        rel_dir = dpath.resolve().relative_to(root)
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in EXEMPT_SEGMENTS and not _exempt_dir(rel_dir / d)
        )
        for fn in sorted(filenames):
            path = dpath / fn
            rel = path.resolve().relative_to(root)
            if exempt_rel(rel):
                continue
            text = _read_text(path)
            if text is not None:
                yield rel, text


def _hits(text: str) -> list[tuple[int, str, int]]:
    out: list[tuple[int, str, int]] = []
    for i, line in enumerate(text.splitlines(), 1):
        n = len(MODERN_RE.findall(line)) + len(LEGACY_RE.findall(line)) + len(ISS_M_RE.findall(line))
        if n:
            out.append((i, line.strip()[:120], n))
    return out


def scan(root: Path, scopes: list[str] | None = None):
    """Return (per-file hits, total occurrences, per-root counts, missing roots, files read)."""
    root = root.resolve()
    per_file: dict[str, list[tuple[int, str, int]]] = {}
    per_root: dict[str, int] = {}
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
        for name in SCAN_ROOTS:
            base = root / name
            if not (base.is_dir() or base.is_file()):
                missing.append(base)
                continue
            bases.append((name, base))
    for key, base in bases:
        for rel, text in iter_files(root, base):
            scanned += 1
            found = _hits(text)
            if found:
                per_file[rel.as_posix()] = found
                per_root[key] = per_root.get(key, 0) + sum(n for _, _, n in found)
    total = sum(n for found in per_file.values() for _, _, n in found)
    return per_file, total, per_root, missing, scanned


def report(per_file: dict[str, list[tuple[int, str, int]]], per_root: dict[str, int],
           total: int, show_all: bool) -> None:
    print("check-task-number-refs: task ids outside the Process-04 §8 whitelist")
    for name in SCAN_ROOTS:
        n = per_root.get(name, 0)
        files = sum(1 for rel in per_file if rel.startswith(name))
        print(f"  {name}\tfiles={files}\toccurrences={n}")
    for name in sorted(set(per_root) - set(SCAN_ROOTS)):
        files = sum(1 for rel in per_file if rel.startswith(name))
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
        print("check-task-number-refs: PASS (0 hits under the non-whitelist roots)")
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
        if name in FILE_ROOTS:
            _write(root, name, "clean\n")
        else:
            (root / name).mkdir(parents=True, exist_ok=True)
            _write(root, f"{name}/clean.txt", "clean\n")


def _sample_modern() -> str:
    return "m" + "20-foo-001"


def _sample_legacy() -> str:
    return "INFRA" + "-777t"


def _sample_golden() -> str:
    return "GOLDEN" + "-001t"


def _sample_hyphen_legacy() -> str:
    return "-" + "TESTCASES" + "-" + "041"


def _sample_iss() -> str:
    return "ISS-" + "m20" + "-001"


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
        # Exempt branches: changelog, whitelist prefixes, .work/.cache/.git segments, binary payload.
        _write(root, "hdl/foo/changelog.md", f"fixed in {_sample_modern()}\n")
        _write(root, "sdd/flow/.cache/x.py", f"# {_sample_modern()}\n")
        _write(root, "tdd/.work/y.txt", f"# {_sample_modern()}\n")
        _write(root, "docs/.git/z.md", f"# {_sample_modern()}\n")
        _write(root, "docs/TestReports/hist.md", f"see {_sample_modern()}\n")
        _write(root, "docs/DDLN/hist.md", f"see {_sample_modern()}\n")
        _write(root, "tdd/data/hist.json", f'{{"id": "{_sample_modern()}"}}\n')
        _write(root, "sdd/process/rule.md", f"see {_sample_modern()}\n")
        _write(root, "AGENTS.md", f"see {_sample_modern()}\n")
        _write(root, "README.md", f"see {_sample_modern()}\n")
        _write(root, "idl/example.patch", f"+see {_sample_modern()}\n")
        _write(root, "hdl/foo/blob.bin", "x\x00" + _sample_modern())
        (root / "docs/nonutf8.dat").write_bytes(b"\xff\xfe" + _sample_modern().encode())
        # Non-matching near misses must not count.
        near = "ISS-123 ADR-0012 " + "m" + "20-foo-1 foo-001\n"
        _write(root, "kernel/near.c", near)
        # Positional scope honours the whitelist too.
        per_file, total, _pr, _m, _s = scan(root, ["sdd/process"])
        ok &= total == 0 and not per_file
        print(f"  [{'PASS' if total == 0 and not per_file else 'FAIL'}] whitelisted positional scope: total={total}")
        ok &= _expect(root, 0, "clean tree (exempt + binary + near-miss)")

        print("self-test: inject a current-form id into sdd/flow/ -> 1")
        _write(root, "sdd/flow/a.py", f"# {_sample_modern()}\n")
        ok &= _expect(root, 1, "sdd/flow/ injection")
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

        print("self-test: milestone-scoped issue id counts -> 3")
        _write(root, "docs/iss.md", f"see {_sample_iss()}\n")
        ok &= _expect(root, 3, "ISS-mNN-NNN injection")
        _write(root, "docs/iss.md", clean)
        ok &= _expect(root, 2, "ISS line removed")

        print("self-test: two ids on one line count as two occurrences -> 4")
        _write(root, "docs/two.txt", f"{_sample_modern()} and {_sample_legacy()}\n")
        ok &= _expect(root, 4, "two ids on one line")
        _write(root, "docs/two.txt", clean)
        ok &= _expect(root, 2, "two-id line removed")

        print("self-test: write the same id into a changelog -> still 2 (exemption)")
        _write(root, "hdl/foo/changelog.md", f"fixed in {_sample_modern()} and {_sample_legacy()}\n")
        ok &= _expect(root, 2, "changelog exemption")

        print("self-test: inject into every remaining root -> one hit each")
        base_total = 2
        for name in SCAN_ROOTS:
            if name in ("sdd/flow", "docs"):
                continue
            if name in FILE_ROOTS:
                with open(root / name, "a", encoding="utf-8") as fh:
                    fh.write(_sample_modern() + "\n")
            else:
                _write(root, f"{name}/hit.txt", f"{_sample_modern()}\n")
            base_total += 1
            ok &= _expect(root, base_total, f"{name} counted")
        for name in SCAN_ROOTS:
            if name in ("sdd/flow", "docs"):
                continue
            if name in FILE_ROOTS:
                _write(root, name, clean)
            else:
                _write(root, f"{name}/hit.txt", clean)
            base_total -= 1
        ok &= _expect(root, 2, "all roots reverted")

        print("self-test: remove every injection -> 0 and --check rc=0")
        _write(root, "sdd/flow/a.py", clean)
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
        print("self-test: leading-hyphen legacy ids count -> 2")
        _write(root, "docs/hyphen.md",
               f"{_sample_hyphen_legacy()} and -{_sample_legacy()}\n")
        ok &= _expect(root, 2, "leading-hyphen legacy forms")
        _write(root, "docs/hyphen.md", clean)
        ok &= _expect(root, 0, "leading-hyphen line removed")
        rc = run(root, show_all=False, check=True)
        ok &= rc == 0
        print(f"  [{'PASS' if rc == 0 else 'FAIL'}] --check after restore rc={rc} (expected 0)")

    with tempfile.TemporaryDirectory(prefix="check-task-number-refs-scope-") as td:
        root = Path(td)
        _roots(root)
        _write(root, "sdd/flow/scope.py", f"# {_sample_modern()}\n")
        _write(root, "docs/scope.md", f"# {_sample_modern()}\n")
        print("self-test: positional scope counts only the named directory -> 1")
        per_file, total, _per_root, _missing, _scanned = scan(root, ["docs"])
        ok &= total == 1 and list(per_file) == ["docs/scope.md"]
        print(f"  [{'PASS' if ok else 'FAIL'}] scoped dir: total={total} files={list(per_file)}")
        print("self-test: positional scope accepts a single file -> 1")
        per_file, total, _per_root, _missing, _scanned = scan(root, ["sdd/flow/scope.py"])
        ok &= total == 1 and list(per_file) == ["sdd/flow/scope.py"]
        print(f"  [{'PASS' if ok else 'FAIL'}] scoped file: total={total} files={list(per_file)}")
        _write(root, "docs/scope.md", clean)
        _write(root, "sdd/flow/scope.py", clean)
        _per_file, total, _per_root, _missing, _scanned = scan(root, ["docs", "sdd/flow/scope.py"])
        ok &= total == 0
        print(f"  [{'PASS' if total == 0 else 'FAIL'}] scoped restore: total={total}")

    with tempfile.TemporaryDirectory(prefix="check-task-number-refs-missing-") as td:
        root = Path(td)
        _roots(root)
        _write(root, "sdd/flow/a.py", f"{_sample_modern()}\n")
        (root / "Makefile").unlink()
        print("self-test: missing file scan root -> rc=2")
        rc = run(root, show_all=False, check=True)
        ok &= rc == 2
        print(f"  [{'PASS' if rc == 2 else 'FAIL'}] --check with a missing file root rc={rc} (expected 2)")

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
    ap.add_argument("--self-test", action="store_true", help="run the clean/inject/exempt/binary self-test")
    ap.add_argument("paths", nargs="*", metavar="PATH",
                    help="scan only these repo-relative paths (default: non-whitelist scan roots)")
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
