#!/usr/bin/env python3
"""archive_evidence.py — retire a milestone's run evidence by age, mechanically.

Why (``ISS-464``, P2): the shared build tree and the run-evidence directory grow
without bound -- ``m14-qemu-004`` hit ENOSPC with ``.work`` at 95 G (24 G of it
``.work/evidence``) in the middle of a qemu build, and the task could only finish
after deleting ~23 G of M9-M13 evidence by hand.  ``clean_work.py`` only removes
the whole ``.work`` tree, so nothing retires *one milestone's* evidence.

What it does: every directory under the evidence root (``.work/evidence/<id>/``)
is attributed to a milestone by the task book that created it
(``.tao/tasks/**/<id>-*.md``, then ``.tao/archive/**``; ``**项目里程碑**: M<nn>``,
the same field the ledgers use).  Entries at or below ``--milestone`` are moved
into ``<archive-root>/<M<nn>>/<id>/`` -- never deleted, so a cited artifact keeps
a copy; entries without a task book are reported as ``unmapped`` and left alone
(fail closed: an unattributable directory might still be live).

Usage::

    python3 tools/infra/archive_evidence.py                 # report only (dry run)
    python3 tools/infra/archive_evidence.py --milestone M19 # move M19 and older
    python3 tools/infra/archive_evidence.py --milestone M19 --apply

``--evidence-root``/``--tasks-root``/``--archive-root`` exist so the evidence
script can drive the same code on a temp tree (the self-test below).

Exit: 0 = report/plan complete (also when there is nothing to archive);
      1 = a move failed; 2 = setup error (missing evidence root).
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EVIDENCE = ROOT / ".work" / "evidence"
DEFAULT_TASKS = ROOT / ".tao"
DEFAULT_ARCHIVE = ROOT / ".work" / "evidence-archive"

MILESTONE_RE = re.compile(r"^\*\*项目里程碑\*\*[:：]\s*(M\d+)\s*$", re.MULTILINE)


def milestone_of_task_book(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    match = MILESTONE_RE.search(text)
    return match.group(1) if match else None


def build_index(tasks_root: Path) -> dict[str, str]:
    """``{task id: milestone}`` from every task book under *tasks_root*."""
    index: dict[str, str] = {}
    for book in sorted(tasks_root.rglob("*.md")):
        milestone = milestone_of_task_book(book)
        if milestone is None:
            continue
        for candidate in _id_candidates(book.stem):
            index.setdefault(candidate, milestone)
    return index


def _id_candidates(stem: str) -> list[str]:
    """Every prefix of *stem* split on ``-`` that could be a task id.

    Ids are ``<module>-<NNN>`` (``GEM5-010t``) or ``m<nn>-<module>-<NNN>``
    (``m20-integ-009``); the evidence directory is named exactly like the id, so
    the first matching prefix is what the caller looks up.
    """
    parts = stem.split("-")
    sizes = (3, 2) if re.fullmatch(r"m\d+", parts[0]) else (2, 3)
    return ["-".join(parts[:size]) for size in sizes if len(parts) > size]


def plan(evidence_root: Path, index: dict[str, str],
         milestone: str | None) -> tuple[list[dict], list[dict]]:
    """Split the evidence directories into ``(to_archive, unmapped)``."""
    to_archive: list[dict] = []
    unmapped: list[dict] = []
    if not evidence_root.is_dir():
        return to_archive, unmapped
    for entry in sorted(evidence_root.iterdir()):
        if not entry.is_dir() or entry.is_symlink():
            continue
        found = index.get(entry.name)
        size = sum(p.stat().st_size for p in entry.rglob("*") if p.is_file())
        row = {"id": entry.name, "path": entry, "milestone": found, "bytes": size}
        if found is None:
            unmapped.append(row)
            continue
        if milestone is None or _at_or_below(found, milestone):
            to_archive.append(row)
    return to_archive, unmapped


def _at_or_below(found: str, limit: str) -> bool:
    return int(found[1:]) <= int(limit[1:])


def archive(rows: list[dict], archive_root: Path) -> int:
    failures = 0
    for row in rows:
        dest = archive_root / str(row["milestone"]) / row["id"]
        if dest.exists():
            print(f"  SKIP {row['id']}: {dest} already exists")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.move(str(row["path"]), str(dest))
        except OSError as exc:
            print(f"  FAIL {row['id']}: {exc}", file=sys.stderr)
            failures += 1
            continue
        print(f"  MOVED {row['id']} (M{row['milestone'][1:]}) -> {dest}")
    return failures


def self_test(tmp_root: Path) -> int:
    """Baseline + injections on a temp tree: every expectation can fail."""
    import tempfile

    bad = 0

    def verdict(name: str, ok: bool, detail: str) -> None:
        nonlocal bad
        bad += 0 if ok else 1
        print(f"[{'PASS' if ok else 'FAIL'}] self-test {name}: {detail}")

    tmp_root.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="archive-evidence-selftest-",
                                 dir=str(tmp_root)))
    try:
        tasks = root / ".tao" / "tasks"
        evidence = root / ".work" / "evidence"
        archive_root = root / ".work" / "evidence-archive"
        for task_id, milestone in (("m18-old-001", "M18"), ("m20-new-002", "M20")):
            book = tasks / "integ" / f"{task_id}-title.md"
            book.parent.mkdir(parents=True, exist_ok=True)
            book.write_text(f"# {task_id}\n\n**项目里程碑**：{milestone}\n",
                            encoding="utf-8")
            d = evidence / task_id
            d.mkdir(parents=True)
            (d / "run.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        (evidence / "UNMAPPED-001").mkdir()
        index = build_index(root / ".tao")

        rows, unmapped = plan(evidence, index, "M19")
        verdict("plan M18 <= M19", [r["id"] for r in rows] == ["m18-old-001"],
                f"rows={[r['id'] for r in rows]}")
        verdict("M20 not selected", "m20-new-002" not in [r["id"] for r in rows],
                f"rows={[r['id'] for r in rows]}")
        verdict("unmapped reported, not moved", [r["id"] for r in unmapped]
                == ["UNMAPPED-001"], f"unmapped={[r['id'] for r in unmapped]}")

        failures = archive(rows, archive_root)
        verdict("archive moves the directory",
                failures == 0 and (archive_root / "M18" / "m18-old-001").is_dir(),
                f"failures={failures}")
        verdict("archived copy kept its content",
                (archive_root / "M18" / "m18-old-001" / "run.sh").is_file(),
                "run.sh present")
        rows2, _ = plan(evidence, index, "M19")
        verdict("re-run is empty (idempotent)", rows2 == [], f"rows={rows2}")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(f"archive-evidence: --self-test {'PASS' if bad == 0 else 'FAIL'} "
          f"({bad} unexpected outcome(s))")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--evidence-root", default=str(DEFAULT_EVIDENCE),
                    help="run-evidence root (default: %(default)s)")
    ap.add_argument("--tasks-root", default=str(DEFAULT_TASKS),
                    help="task-book root used to attribute an entry (default: %(default)s)")
    ap.add_argument("--archive-root", default=str(DEFAULT_ARCHIVE),
                    help="where archived milestones go (default: %(default)s)")
    ap.add_argument("--milestone", default=None, metavar="M<nn>",
                    help="retire this milestone and older (default: report only)")
    ap.add_argument("--apply", action="store_true",
                    help="perform the moves (default: print the plan)")
    ap.add_argument("--self-test", action="store_true",
                    help="drive the same code on a temp tree with injections")
    args = ap.parse_args()

    if args.self_test:
        return self_test(Path("/tmp/opencode/m20-integ-009"))

    evidence = Path(args.evidence_root)
    if not evidence.is_dir():
        print(f"archive-evidence: no evidence root {evidence} "
              f"(nothing to archive)", file=sys.stderr)
        return 2
    if args.milestone is not None and not re.fullmatch(r"M\d+", args.milestone):
        print(f"archive-evidence: --milestone must be M<digits>, got "
              f"{args.milestone!r}", file=sys.stderr)
        return 2
    if args.apply and args.milestone is None:
        # Moving *every* mapped directory is never the intent: name the
        # milestone explicitly (a dry run without it is fine).
        print("archive-evidence: --apply needs --milestone M<nn>", file=sys.stderr)
        return 2

    index = build_index(Path(args.tasks_root))
    rows, unmapped = plan(evidence, index, args.milestone)
    total = sum(r["bytes"] for r in rows)
    print(f"archive-evidence: {len(rows)} entr(ies), {total / (1 << 20):.1f} MiB "
          f"<= {args.milestone or '(all mapped)'}; "
          f"{len(unmapped)} unmapped (left alone)")
    for row in rows:
        print(f"  {row['id']:28s} {row['milestone']:4s} "
              f"{row['bytes'] / (1 << 20):8.1f} MiB")
    for row in unmapped:
        print(f"  UNMAPPED {row['id']} (no task book with 项目里程碑: found)")
    if not args.apply:
        print("archive-evidence: dry run; pass --apply to move")
        return 0
    failures = archive(rows, Path(args.archive_root))
    if failures:
        print(f"archive-evidence: FAIL ({failures} move(s))", file=sys.stderr)
        return 1
    print("archive-evidence: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
