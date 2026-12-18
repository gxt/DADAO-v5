#!/usr/bin/env python3
"""Export a component worktree as a tree-shaped patch set.

See ``sdd/process/Process-01-组件补丁组织与构建编排.md`` (v5 spec, effective 2026-09-23):

* one patch per upstream file -- ``patches/<upstream-relative-path>.patch``
* patch bodies are **raw** ``git diff`` output (no mbox headers, no numbering)
* ``hdl/<name>/series`` lists every patch path (relative to ``patches/``),
  sorted lexicographically; it lives **outside** ``patches/`` so that the
  wholesale wipe below cannot destroy it, and so ``patches/`` stays a pure
  mirror of the upstream tree

E3: the export is the *net* difference between the pinned base commit and the
worktree (``git diff <base>``).  Before exporting, the E1 invariant is
validated -- the worktree must be **clean** and HEAD must be ``base + exactly
one commit``.  If it does not hold the export is refused.  Because the changes
are committed, ``git diff <base>`` already sees new files; the old
``git add -N`` (intent-to-add) trick is obsolete and no longer used.

 (idempotent write): patches are only rewritten when their content actually
changes, preserving mtimes and avoiding needless index/header refreshes.

Submodule patch sets (rev. 2026-11-09)
-------------------------------------------
``make-patch <component>`` also exports every declared
``[[component.submodule_patch]]`` set from the submodule worktree
(``<source>/<submodule path>``), with the same E1/E3 rules against the commit
pinned for that path in the component's ``[submodules]``.  The submodule
gitlink path itself is **not** exported as a top-level patch: it is not a
file change but the recorded submodule commit, and its content is the
submodule's own patch set.

Source-tree write ownership (user ruling 2026-11-28)
----------------------------------------------------------------------
The shared checkout ``<work_root>/source/<name>`` is written **only** by the
merge action (main session) or a single-writer node bootstrap.  A task exports
from its own private tree (``--source <path>`` or ``DADAO_SOURCE_ROOT``); the
patches it writes still land in the task branch.  Reading the shared tree for
export is refused with **rc=2** unless a non-empty
``DADAO_SHARED_SOURCE_OWNER`` token is set (self-attestation of sole write
ownership, not an identity check), because an export from a tree that another
writer may move is exactly the drift this rule removes.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import manifest_data
import submodule_patches

ROOT = Path(__file__).resolve().parents[2]
SHARED_OWNER_ENV = "DADAO_SHARED_SOURCE_OWNER"
SHA1 = re.compile(r"^[0-9a-f]{40}$")
INDEX_RE = re.compile(r"^index [0-9a-f]+\.\.[0-9a-f]+.*$", re.MULTILINE)


def load_manifest() -> dict:
    """组件表 + 工作区根（`manifest_data` 合并所有一级清单）。"""
    return {"component": list(manifest_data.load_components(ROOT).values()),
            "work_root": manifest_data.load_work_root(ROOT)}


def shared_source_root(manifest: dict) -> Path:
    """The one shared checkout root (``<work_root>/source``, default ``.work/source``)."""
    return ROOT / manifest.get("work_root", ".work") / "source"


def source_root(manifest: dict) -> Path:
    """Root this run reads: ``DADAO_SOURCE_ROOT`` override or the shared root."""
    override = os.environ.get("DADAO_SOURCE_ROOT")
    if not override:
        return shared_source_root(manifest)
    path = Path(override)
    return path if path.is_absolute() else ROOT / path


def refuse_shared_read(label: str, source: Path, shared_root: Path) -> bool:
    """True if exporting from *source* is allowed; print the refusal otherwise.

    A non-empty ``DADAO_SHARED_SOURCE_OWNER`` token means the caller attests to
    being the sole writer of this checkout (``main-session`` on the controller,
    ``node-single-writer`` in a node bootstrap); empty/whitespace means a task
    and is refused, because exporting from a tree another writer is moving is
    precisely how ``patch != worktree`` drift is introduced.
    """
    if source.resolve() != (shared_root / label).resolve():
        return True
    if os.environ.get(SHARED_OWNER_ENV, "").strip():
        return True
    print(
        f"make-patch: refusing to export from the shared source tree {source}: "
        "a task may not use it; set "
        f"{SHARED_OWNER_ENV}=<non-empty token> only if this process is the sole "
        "writer (merge action: main-session; node bootstrap: node-single-writer)",
        file=sys.stderr,
    )
    print(
        "make-patch: tasks must export from a private tree — run "
        f"`sdd/flow/private_source.sh {label} <task-id>` and point this tool "
        "at it with `--source <path>` (or DADAO_SOURCE_ROOT=<private source root>)",
        file=sys.stderr,
    )
    return False


def git(*args: str, cwd: Path, check: bool = True) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
    ).stdout


def _normalize_index(text: str) -> str:
    """Strip the ``index`` line for comparison.

    The ``index`` line contains blob hashes whose abbreviation length varies
    with ``core.abbrev``.  Stripping it lets us compare the actual diff content
    (headers + hunks) without false negatives from hash abbreviation changes.
    """
    return re.sub(r"^index [0-9a-f]+\.\.[0-9a-f]+.*\n", "", text, flags=re.MULTILINE)


def _index_new_hash(text: str) -> str | None:
    m = re.search(r"^index [0-9a-f]+\.\.([0-9a-f]+)", text, flags=re.MULTILINE)
    return m.group(1) if m else None


def _same_patch_body(old: str, new: str) -> bool:
    """True when the two patches describe the same change.

    The body comparison ignores the ``index`` line (abbreviation length varies),
    but the new-blob hash must still agree up to abbreviation: a hand-edited
    patch body can leave a *stale* full hash that no longer matches its content,
    and skipping the write would keep ``check-index-blobs`` red.
    """
    if _normalize_index(old) != _normalize_index(new):
        return False
    ho, hn = _index_new_hash(old), _index_new_hash(new)
    if ho is None or hn is None:
        return True
    return ho.startswith(hn) or hn.startswith(ho)


def changed_paths(source: Path, commit: str, skip_paths: frozenset[str]) -> list[str]:
    # E1 guarantees the worktree is clean and the changes are committed, so a
    # plain `git diff <base>` (against the worktree, which equals HEAD) already
    # includes newly created files.  No `git add -N` is needed (nor allowed).
    # Rename detection would emit only the new path and drop the deletion;
    # the tree-shaped patch model needs one patch per upstream path, so
    # renames are expressed as delete + create (`--no-renames`).
    out = git("diff", "--no-renames", "--name-only", commit, cwd=source)
    return [
        line
        for line in out.splitlines()
        if line.strip() and line not in skip_paths
    ]


def e1_violation(source: Path, commit: str) -> str | None:
    """Return a human-readable reason iff the E1 invariant does not hold."""
    porcelain = git("status", "--porcelain", cwd=source)
    if porcelain.strip():
        return "worktree is not clean (git status --porcelain):\n" + porcelain.rstrip()
    count = subprocess.run(
        ["git", "-C", str(source), "rev-list", "--count", f"{commit}..HEAD"],
        capture_output=True,
        text=True,
    )
    if count.returncode != 0:
        return f"cannot count commits {commit[:12]}..HEAD: {count.stderr.strip()}"
    value = count.stdout.strip() or "0"
    if value != "1":
        return f"HEAD is base+{value} (E1 requires exactly one commit on top of base)"
    return None


def export(
    source: Path,
    commit: str,
    rel_paths: list[str],
    patches_dir: Path,
) -> tuple[list[str], int]:
    """Export patches for *rel_paths* into *patches_dir*.

    Returns ``(series_entries, num_skipped_unchanged)``.
    : only writes when content differs from the existing file on disk.
    Comparison normalizes the ``index`` line to handle varying ``core.abbrev``.
    """
    skipped = 0
    written = 0
    for rel in rel_paths:
        body = git("diff", "--no-renames", commit, "--", rel, cwd=source)
        target = patches_dir / f"{rel}.patch"
        # idempotent write: compare before writing
        # Normalize index line for comparison (core.abbrev varies).
        if target.is_file() and _same_patch_body(target.read_text(), body):
            skipped += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body)
        written += 1
    series = sorted(f"{rel}.patch" for rel in rel_paths)
    print(f"make-patch: {written} written, {skipped} unchanged (skipped)")
    return series, skipped


def export_set(
    label: str,
    source: Path,
    base: str,
    patch_dir: str,
    patch_series: str,
    skip_paths: frozenset[str] = frozenset(),
    dry_run: bool = False,
) -> int:
    """Export one patch set (top level or one submodule) and return its size."""
    if not (source / ".git").exists():
        raise SystemExit(f"make-patch: {label}: missing source {source}; run make fetch")

    if subprocess.run(
        ["git", "-C", str(source), "merge-base", "--is-ancestor", base, "HEAD"],
    ).returncode != 0:
        raise SystemExit(
            f"make-patch: {label} HEAD does not descend from pinned commit "
            f"({base[:12]})"
        )

    # E3: refuse to export unless the E1 invariant holds (clean worktree,
    # head == base + exactly one commit). See sdd/process/Process-01.
    violation = e1_violation(source, base)
    if violation is not None:
        raise SystemExit(
            f"make-patch: {label}: {violation}; refusing to export (E1/E3)"
        )

    series_path = ROOT / patch_series
    patches_dir = ROOT / patch_dir

    paths = changed_paths(source, base, skip_paths)
    if not paths:
        print(f"make-patch: {label} has no changes against {base[:12]}")
        return 0

    if dry_run:
        for rel in sorted(paths):
            print(f"make-patch: {label}: would write {patch_dir}/{rel}.patch")
        return len(paths)

    # Remove stale patches (paths no longer changed).
    expected_names = {f"{rel}.patch" for rel in paths}
    if patches_dir.exists():
        for entry in sorted(patches_dir.rglob("*.patch")):
            rel_name = str(entry.relative_to(patches_dir))
            if rel_name not in expected_names:
                entry.unlink()
                print(f"make-patch: removed stale patch {rel_name}")

    patches_dir.mkdir(parents=True, exist_ok=True)
    series, _skipped = export(source, base, paths, patches_dir)
    series_path.write_text("\n".join(series) + "\n")
    print(f"make-patch: {label} wrote {len(series)} patches to {patches_dir}")
    print(f"make-patch: series {series_path}")
    return len(series)


def self_test() -> int:
    """Rename export self-check: delete + create patches, no rename metadata."""
    print("make_patch --self-test")
    ok = True

    def case(name: str, good: bool, detail: str = "") -> None:
        nonlocal ok
        ok &= good
        print(f"  {'PASS' if good else 'FAIL'}  {name}{(': ' + detail) if detail else ''}")

    with tempfile.TemporaryDirectory(prefix="make-patch-selftest-") as td:
        source = Path(td) / "source"
        source.mkdir()

        def git_run(*args: str) -> str:
            return subprocess.run(
                ["git", "-C", str(source), "-c", "user.name=t",
                 "-c", "user.email=t@example.invalid", *args],
                check=True, capture_output=True, text=True,
            ).stdout

        git_run("init", "-q")
        git_run("symbolic-ref", "HEAD", "refs/heads/master")
        (source / "old.txt").write_text("same content\n", encoding="utf-8")
        (source / "keep.txt").write_text("keep\n", encoding="utf-8")
        git_run("add", "old.txt", "keep.txt")
        git_run("commit", "-q", "-m", "base")
        base = git_run("rev-parse", "HEAD").strip()
        git_run("mv", "old.txt", "new.txt")
        git_run("commit", "-q", "-m", "rename")

        paths = changed_paths(source, base, frozenset())
        case("rename lists old and new paths",
             "old.txt" in paths and "new.txt" in paths, f"paths={paths}")

        patches_dir = Path(td) / "patches"
        series, _ = export(source, base, paths, patches_dir)
        old_patch = patches_dir / "old.txt.patch"
        new_patch = patches_dir / "new.txt.patch"
        old_text = old_patch.read_text(encoding="utf-8") if old_patch.is_file() else ""
        new_text = new_patch.read_text(encoding="utf-8") if new_patch.is_file() else ""
        case("old path patch deletes the file",
             "deleted file mode" in old_text and "--- a/old.txt" in old_text
             and "+++ /dev/null" in old_text)
        case("new path patch creates the file",
             "new file mode" in new_text and "--- /dev/null" in new_text
             and "+++ b/new.txt" in new_text)
        case("no rename metadata in exported patches",
             "rename from" not in old_text and "rename from" not in new_text
             and "similarity index" not in old_text and "similarity index" not in new_text)
        case("series lists both paths",
             series == sorted(["old.txt.patch", "new.txt.patch"]), f"series={series}")
    print("make_patch --self-test: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export a component worktree as a tree-shaped patch set."
    )
    parser.add_argument("component", nargs="?", help="component name from 组件清单")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="list the patches that would be written, without writing anything",
    )
    parser.add_argument(
        "--source", metavar="PATH",
        help="export from this component worktree instead of the source root's "
             "<component> (private tree; see sdd/flow/private_source.sh)",
    )
    parser.add_argument("--self-test", action="store_true",
                        help="run the rename export self-test")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.component:
        parser.error("the following arguments are required: component")

    manifest = load_manifest()
    components = {c.get("name"): c for c in manifest.get("component", [])}
    component = components.get(args.component)
    if component is None:
        known = ", ".join(sorted(n for n in components if n)) or "none"
        raise SystemExit(f"make-patch: unknown component {args.component!r} (known: {known})")

    commit = component.get("commit", "")
    if not SHA1.fullmatch(commit):
        raise SystemExit(
            f"make-patch: component {args.component} has no pinned commit; "
            "accept its baseline ADR first"
        )

    if args.source:
        source = Path(args.source).resolve()
    else:
        source = source_root(manifest) / args.component
    if not refuse_shared_read(args.component, source, shared_source_root(manifest)):
        return 2
    submodule_sets = submodule_patches.patch_sets(component)
    gitlinks = frozenset(entry["path"] for entry in submodule_sets)

    if component.get("patch_series"):
        export_set(
            args.component,
            source,
            commit,
            component["patch_dir"],
            component["patch_series"],
            skip_paths=gitlinks,
            dry_run=args.dry_run,
        )
    elif not submodule_sets:
        raise SystemExit(
            f"make-patch: {args.component} declares neither patch_series nor "
            "submodule_patch"
        )

    for entry in submodule_sets:
        sub_path = entry["path"]
        export_set(
            f"{args.component}:{sub_path}",
            submodule_patches.worktree(source, sub_path),
            submodule_patches.base_commit(component, sub_path),
            entry["patch_dir"],
            entry["patch_series"],
            dry_run=args.dry_run,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
