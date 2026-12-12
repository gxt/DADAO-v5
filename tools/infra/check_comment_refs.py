#!/usr/bin/env python3
"""check-comment-refs: code / tests / tools / docs must not cite numeric section numbers.

Why (m20-infra-022, user 2026-12-02):
  Numeric section references (the section sign followed by a number) decay the
  moment a spec book is reordered, and force a repo-wide sweep for every
  renumbering.  Code comments, test assets, tools and engineering docs should
  point at the section **title** (e.g. ``DADAO-12「同步异常进入流程」``) or a
  stable anchor instead.

Scope / exemptions:
  The scan surface is fixed to ``components/``, ``sim/``, ``kernel/``,
  ``tests/``, ``tools/``, ``docs/`` and ``toolchain/``.  Normative sources
  (``spec/``, ``contracts/``, ``idl/``,
  ``.tao/contracts/``), decisions (``.tao/adr/``), task books
  (``.tao/tasks/``) and any ``archive/`` directory are not in that surface (or
  are skipped as history), so no exemption table is needed for them.

  Generated / generator-input docs are exempt as well: a ``docs/`` file whose
  first five lines carry the ``现场生成，勿手改`` marker, or that is listed in
  ``EXEMPT_DOCS`` (the cycle model is parsed by
  ``sim/tools/gem5/gen_wuming_cycles.py``: any edit invalidates
  ``contracts/wuming-cycles.yaml`` and the generated C++).  Such docs must be
  changed through their generator, never by hand; they are generated data and
  are outside phase B's hand-edit scope.

Modes:
  * default  -> report only: print per-directory totals + top hit files, rc=0;
  * ``--check`` -> same report, then rc=1 when hits remain (phase B closeout);
  * ``--classify`` -> inventory split into retitle / delete / keep buckets;
  * ``--self-test`` -> inject/remove a numeric ref and prove both directions.

Usage:
    python3 tools/infra/check_comment_refs.py [--root DIR] [--all]
    python3 tools/infra/check_comment_refs.py --check [--all]
    python3 tools/infra/check_comment_refs.py --classify
    python3 tools/infra/check_comment_refs.py --self-test

Exit codes: 0 = report/classify mode, or --check with no hits; 1 = --check
with hits; 2 = missing/empty scan root or bad usage.
"""

from __future__ import annotations

import argparse
import ast
import io
import os
import re
import sys
import tempfile
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# 目录归位后的扫描面：仿真器层（QEMU/gem5，`m23-sim-001`）、内核层
# （`m23-kernel-001`）与工具链层（`m23-toolchain-001`）各自从
# components/tests/tools 迁出，扫描面必须跟着走，否则同一批文件悄悄离开门控
# （静默缩小扫描面）。
SCAN_ROOTS = ("components", "sim", "kernel", "tests", "tools", "docs", "toolchain")

# Any directory component named this is exempt (archives are history).
EXEMPT_SEGMENTS = ("archive",)

SIGN = "\u00a7"
# Numeric section references, including the equivalent forms that used to slip
# through: the section sign, "N.M 节", "第 N 节", "ch.N" and "section N".
# Structural code/docs labels such as ``[section 1] loader`` are skipped by
# STRUCTURAL_RE (they name an image layout, not a document section).
TOKEN_RE = re.compile(
    SIGN + r"[0-9]{1,3}(?:\.[0-9]{1,3})*"
    r"|第\s*[0-9]{1,3}(?:\.[0-9]{1,3})*\s*节"
    r"|[0-9]{1,3}(?:\.[0-9]{1,3})+\s*节"
    r"|\bch\.\s*[0-9]{1,3}(?:\.[0-9]{1,3})*"
    r"|(?<!\[)\bsection\s+[0-9]{1,3}(?:\.[0-9]{1,3})*"
)
STRUCTURAL_RE = re.compile(
    r"^\s*(?:#|//|\*|@@)?\s*\[?section\s+\d+\s*\]?\s*[:：-]\s*\w+",
    re.IGNORECASE,
)

# Mechanical provenance tag, e.g. ``[DADAO-12 §N]``: delete rather than retitle.
TAG_RE = re.compile(r"\[[A-Za-z0-9._-]+\s*" + SIGN + r"[0-9]")

# Normative sources kept as-is (for the --classify inventory only; not scanned).
NORMATIVE_ROOTS = ("spec", ".tao/contracts", "contracts", "idl", ".tao/adr", ".tao/tasks", ".tao/archive")

# Generated/machine data kept as-is (phase B never hand-edits these).
GENERATED_PREFIXES = ("tests/data/",)
GENERATED_FILES = ("sim/gem5/decode-assertions.tsv",)
# Machine inputs kept verbatim (not comments; e.g. the toolchain matrix's
# workaround text carries a spec reference for humans, but is data).
MACHINE_FILES = ("kernel/tools/linux/toolchain_matrix.json",)

# Generated / generator-input docs: exempt from the numeric-ref check because
# they are produced (or consumed) by a generator and must not be hand-edited.
# The marker is authoritative; the explicit list keeps the cycle model exempt
# even if its header wording changes.  Change them via the generator instead.
EXEMPT_DOC_MARKER = "现场生成，勿手改"
EXEMPT_DOCS = (
    "docs/core-wuming-cycle-model.md",
    "docs/TestReports/M14-K0-toolchain-gaps.md",
    "docs/TestReports/M13-三平台差分-矩阵.md",
    "docs/TestReports/M13-三平台差分矩阵.md",
    "docs/TestReports/M17-wuming-timing.md",
)
EXEMPT_DOC_HEAD_LINES = 5

# Historical records kept as-is (do not rewrite history).
HISTORY_NAMES = ("changelog.md",)


def _py_comment_lines(text: str) -> set[int]:
    """Line numbers of Python comments and docstrings (machine strings exempt)."""
    allowed: set[int] = set()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        tree = None
    if tree is not None:
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                body = getattr(node, "body", [])
                if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                        and isinstance(body[0].value.value, str):
                    allowed.update(range(body[0].lineno, body[0].end_lineno + 1))
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                allowed.add(tok.start[0])
    except (tokenize.TokenError, IndentationError):
        pass
    return allowed


def _allowed_lines(rel: Path, text: str) -> set[int] | None:
    if rel.suffix == ".py":
        return _py_comment_lines(text)
    return None


def _count_lines(text: str, allowed: set[int] | None) -> int:
    total = 0
    for i, line in enumerate(text.splitlines(), 1):
        if allowed is not None and i not in allowed:
            continue
        if STRUCTURAL_RE.match(line):
            continue
        total += len(TOKEN_RE.findall(line))
    return total


def _is_exempt_doc(rel: Path, text: str) -> bool:
    """True for generated/generator-input docs that must not be hand-edited."""
    if not rel.parts or rel.parts[0] != "docs":
        return False
    if rel.as_posix() in EXEMPT_DOCS:
        return True
    head = "\n".join(text.splitlines()[:EXEMPT_DOC_HEAD_LINES])
    return EXEMPT_DOC_MARKER in head


def _iter_files(root: Path, base: Path):
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d != ".git")
        for fn in sorted(filenames):
            path = Path(dirpath) / fn
            rel = path.relative_to(root)
            if any(p.lower() in EXEMPT_SEGMENTS for p in rel.parts):
                continue
            if rel.as_posix() in MACHINE_FILES:
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            if b"\x00" in data:  # binary asset, not a comment carrier
                continue
            text = data.decode("utf-8", errors="replace")
            if _is_exempt_doc(rel, text):
                continue
            yield rel, text


def _read(rel: Path, root: Path) -> str | None:
    path = root / rel
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data:
        return None
    return data.decode("utf-8", errors="replace")


def scan(root: Path) -> tuple[dict[str, int], int, int, list[Path], int]:
    """Return (per-file hits, total hits, total lines, missing roots, files read)."""
    hits: dict[str, int] = {}
    lines = 0
    scanned = 0
    missing: list[Path] = []
    for name in SCAN_ROOTS:
        base = root / name
        if not base.is_dir():
            missing.append(base)
            continue
        for rel, text in _iter_files(root, base):
            scanned += 1
            allowed = _allowed_lines(rel, text)
            n = _count_lines(text, allowed)
            if n:
                hits[rel.as_posix()] = n
                lines += sum(
                    1 for i, ln in enumerate(text.splitlines(), 1)
                    if (allowed is None or i in allowed) and not STRUCTURAL_RE.match(ln)
                    and TOKEN_RE.search(ln)
                )
    return hits, sum(hits.values()), lines, missing, scanned


def report(hits: dict[str, int], total: int, lines: int, show_all: bool) -> None:
    groups: dict[str, list[int]] = {}
    for rel, n in hits.items():
        parts = rel.split("/")
        key = "/".join(parts[:2]) if len(parts) > 2 else parts[0]
        g = groups.setdefault(key, [0, 0])
        g[0] += 1
        g[1] += n
    print("check-comment-refs: numeric section refs (rule: m20-infra-022)")
    for key in sorted(groups):
        files, occ = groups[key]
        print(f"  {key}\tfiles={files}\toccurrences={occ}")
    print(f"TOTAL\tfiles={len(hits)}\tlines={lines}\toccurrences={total}")
    ordered = sorted(hits.items(), key=lambda kv: (-kv[1], kv[0]))
    detail = ordered if show_all else ordered[:20]
    for rel, n in detail:
        print(f"  HIT {rel}: {n}")
    if not show_all and len(ordered) > len(detail):
        print(f"  ... {len(ordered) - len(detail)} more files (use --all)")


def _bucket(rel_posix: str, line: str) -> str:
    if rel_posix.endswith(".patch"):
        return "keep-patch"
    if rel_posix.startswith(GENERATED_PREFIXES) or rel_posix in GENERATED_FILES or rel_posix.endswith(".tsv"):
        return "keep-generated"
    if rel_posix.rsplit("/", 1)[-1] in HISTORY_NAMES:
        return "keep-history"
    if TAG_RE.search(line):
        return "delete-tag"
    return "retitle"


def classify(root: Path) -> None:
    """Inventory split at hit-line level (a file may contribute to >1 bucket)."""
    stats: dict[str, list] = {}
    scanned_files = 0
    scanned_lines = 0
    scanned_occ = 0
    for name in SCAN_ROOTS:
        base = root / name
        if not base.is_dir():
            print(f"check-comment-refs: missing scan root: {base}", file=sys.stderr)
            raise SystemExit(2)
        for rel, text in _iter_files(root, base):
            scanned_files += 1
            allowed = _allowed_lines(rel, text)
            for i, line in enumerate(text.splitlines(), 1):
                if allowed is not None and i not in allowed:
                    continue
                if STRUCTURAL_RE.match(line):
                    continue
                found = TOKEN_RE.findall(line)
                if not found:
                    continue
                bucket = _bucket(rel.as_posix(), line)
                st = stats.setdefault(bucket, [set(), 0, 0])
                st[0].add(rel.as_posix())
                st[1] += 1
                st[2] += len(found)
                scanned_lines += 1
                scanned_occ += len(found)
    print("check-comment-refs: classification of in-scope hits (by hit line)")
    for key in ("retitle", "delete-tag", "keep-history", "keep-generated", "keep-patch"):
        files, lines, occ = stats.get(key, [set(), 0, 0])
        print(f"  {key}\tfiles={len(files)}\tlines={lines}\toccurrences={occ}")
    print(f"IN-SCOPE-TOTAL\tfiles={scanned_files}\tlines={scanned_lines}\toccurrences={scanned_occ}")
    # Normative/history trees kept verbatim.
    nf = nl = no = 0
    for rel_root in NORMATIVE_ROOTS:
        base = root / rel_root
        if not base.is_dir():
            continue
        for _rel, text in _iter_files(root, base):
            n = len(TOKEN_RE.findall(text))
            if n:
                nf += 1
                no += n
                nl += sum(1 for ln in text.splitlines() if TOKEN_RE.search(ln))
    print(f"  keep-normative\tfiles={nf}\tlines={nl}\toccurrences={no}")


def run(root: Path, show_all: bool, check: bool = False) -> int:
    hits, total, lines, missing, scanned = scan(root)
    if missing:
        for base in missing:
            print(f"check-comment-refs: missing scan root: {base}", file=sys.stderr)
        return 2
    if scanned == 0:
        print("check-comment-refs: no files read under the scan roots", file=sys.stderr)
        return 2
    if total == 0:
        print(f"check-comment-refs: PASS (0 hits in {'/'.join(SCAN_ROOTS)})")
        return 0
    report(hits, total, lines, show_all)
    if check:
        print("check-comment-refs: FAIL (--check: use section titles or stable anchors)")
        return 1
    print("check-comment-refs: REPORT (exit 0; re-run with --check to fail on hits)")
    return 0


# ---------------------------------------------------------------------------
# Self-test: prove both directions (inject => --check FAIL, remove => PASS).
# ---------------------------------------------------------------------------

def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _one(root: Path, expected: int) -> bool:
    hits, total, _lines, _missing, _scanned = scan(root)
    ok = total == expected
    print(f"  [{'PASS' if ok else 'FAIL'}] expected {expected} hits, got {total} ({sorted(hits)})")
    return ok


def self_test() -> int:
    ok = True
    with tempfile.TemporaryDirectory(prefix="check-comment-refs-") as td:
        root = Path(td)
        _write(root, "components/a.py", f"# see {SIGN}5.4 for the rule\n")
        _write(root, "tests/b.S", f"# {SIGN}2.2\n")
        _write(root, "tools/c.py", "# no numeric ref here\n")
        _write(root, "toolchain/e.py", "# toolchain tree, no numeric ref\n")
        _write(root, "sim/gem5/z.py", "# simulator tree, no numeric ref\n")
        _write(root, "kernel/k.py", "# kernel tree, no numeric ref\n")
        _write(root, "docs/d.md", f"see {SIGN}3\n")
        # The next two trees are outside the fixed scan surface (not evidence);
        # docs/archive exercises the archive-segment exemption.
        _write(root, "spec/s.md", f"{SIGN}9.9 spec keeps numbers\n")
        _write(root, ".tao/contracts/e.md", f"{SIGN}4.4 contract keeps numbers\n")
        _write(root, "docs/archive/z.md", f"{SIGN}1 history\n")
        # Generated docs are exempt: marker in the head, or explicit list.
        _write(root, "docs/TestReports/gen.md", f"<!-- {EXEMPT_DOC_MARKER} -->\n{SIGN}5.4\n")
        _write(root, "docs/core-wuming-cycle-model.md", f"{SIGN}2 generator input\n")

        print("self-test: baseline with 3 hits (docs/archive + generated docs exempt)")
        ok &= _one(root, 3)
        print("self-test: non-exempt hand doc still counted (inject -> 4)")
        _write(root, "docs/hand.md", f"{SIGN}4 hand-authored\n")
        ok &= _one(root, 4)
        _write(root, "docs/hand.md", "hand-authored, title only\n")
        ok &= _one(root, 3)
        print("self-test: remove one hit -> still 2")
        _write(root, "docs/d.md", "see the section title\n")
        ok &= _one(root, 2)
        print("self-test: remove all hits -> PASS (0)")
        _write(root, "components/a.py", "# see the title\n")
        _write(root, "tests/b.S", "# no ref\n")
        ok &= _one(root, 0)
        print(f"self-test: toolchain/ is inside the scan surface (inject {SIGN}7.2 -> 1)")
        _write(root, "toolchain/g.py", f"# see {SIGN}7.2\n")
        ok &= _one(root, 1)
        _write(root, "toolchain/g.py", "# title only\n")
        ok &= _one(root, 0)
        print(f"self-test: sim/ is inside the scan surface (inject {SIGN}7.3 -> 1)")
        _write(root, "sim/gem5/h.py", f"# see {SIGN}7.3\n")
        ok &= _one(root, 1)
        _write(root, "sim/gem5/h.py", "# title only\n")
        ok &= _one(root, 0)
        print(f"self-test: re-inject {SIGN}5.4 -> FAIL (1)")
        _write(root, "components/a.py", f"# see {SIGN}5.4 again\n")
        ok &= _one(root, 1)
        rc = run(root, show_all=False, check=True)
        ok &= rc == 1
        print(f"  [{'PASS' if rc == 1 else 'FAIL'}] --check on injected tree rc={rc} (expected 1)")
        rc = run(root, show_all=False, check=False)
        ok &= rc == 0
        print(f"  [{'PASS' if rc == 0 else 'FAIL'}] report mode on injected tree rc={rc} (expected 0)")
        print("self-test: remove injection -> PASS (0)")
        _write(root, "components/a.py", "# see the title again\n")
        rc = run(root, show_all=False, check=True)
        ok &= rc == 0
        print(f"  [{'PASS' if rc == 0 else 'FAIL'}] --check on clean tree rc={rc} (expected 0)")

    with tempfile.TemporaryDirectory(prefix="check-comment-refs-forms-") as td:
        root = Path(td)
        root.mkdir(parents=True, exist_ok=True)
        print("self-test: equivalent forms (6.1 节 / section 6 / ch.6) count; string literal does not")
        _write(root, "toolchain/e.py", "clean\n")
        _write(root, "components/a.py",
               "# see 6.1 节\n# see section 6\n# see ch.6\n"
               f'S = "{SIGN}9.9 in a string literal"\n')
        ok &= _one(root, 3)
        _write(root, "components/a.py", "clean\n")
        ok &= _one(root, 0)

    with tempfile.TemporaryDirectory(prefix="check-comment-refs-empty-") as td:
        print("self-test: empty tree (no scan roots) -> rc=2")
        rc = run(Path(td), show_all=False, check=True)
        ok &= rc == 2
        print(f"  [{'PASS' if rc == 2 else 'FAIL'}] --check on empty tree rc={rc} (expected 2)")

    print(f"check-comment-refs self-test: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=ROOT, help="repo root (default: script's repo)")
    ap.add_argument("--all", action="store_true", help="list every hit file, not just the top 20")
    ap.add_argument("--check", action="store_true", help="fail (rc=1) on hits; default is report-only")
    ap.add_argument("--classify", action="store_true", help="print retitle/delete/keep inventory buckets")
    ap.add_argument("--self-test", action="store_true", help="inject/remove a numeric section ref and check both directions")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    root = args.root.resolve()
    if not root.is_dir():
        print(f"check-comment-refs: --root is not a directory: {root}", file=sys.stderr)
        return 2
    if args.classify:
        classify(root)
        return 0
    return run(root, show_all=args.all, check=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
