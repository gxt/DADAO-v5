#!/usr/bin/env python3
"""Apply each enabled component's tree-shaped patch set with ``git apply``.

See ``sdd/process/Process-01-组件补丁组织与构建编排.md`` (v5 spec, effective 2026-09-23).

``git apply`` is the only supported application path; authorship and commit
messages are deliberately **not** preserved inside the patches (the patch set
carries the change, not a history).  After a full application the tool does
commit locally (see below) so that the worktree stays clean and the checkout
satisfies the E1 invariant:

    .work/source/<name> is clean and sits at ``base + exactly 1 commit``.

E5 (apply side):

* accepting HEAD is relaxed to ``HEAD in {base, base+1 and that commit's content
  == patches}``; anything else is refused;
* after applying the patch set the tool runs ``git add -A`` and
  ``git commit -m "dadao: <component> patch series"``.  Identity and dates are
  **fixed** so the same patched tree yields the same gitlink on every machine
  author/committer = ``dadao <dadao@localhost>`` and
  both dates = the base commit's committer date.  Nothing is read from the
  local ``user.name``/``user.email`` or from the wall clock;
* re-running is idempotent: when HEAD is already ``base+1`` and its content
  matches the patch set, no second commit is produced;
* the local commit exists only to keep the worktree clean; it is **never**
  pushed upstream.

.x (per-patch idempotence): each patch is checked individually with
``git apply --check --reverse``.  If a patch is already applied, it is
skipped entirely (no ``git apply``, no mtime change).  Only patches that
are not yet applied get ``git apply``.

``patchless`` components (manifest flag, ADR-0024 D1) carry no patch set —
``manifest_check.py`` rejects ``patch_dir``/``patch_series`` for them — so
they are skipped explicitly (``component=<name>: patchless, skip``) instead
of raising ``KeyError``; same guard as ``check_patch_tree.py``.

``--component <name>`` restricts the run to the named
components (repeatable, manifest order preserved).  It exists so a gate can
touch **one** component (the K0 closure gate only re-applies ``linux``) without
writing the other source trees.  Without the flag the traversal is exactly the
one described above — same components, same order, same output.

Source-tree write ownership (user ruling 2026-11-28)
----------------------------------------------------------------------
The shared checkout ``<work_root>/source/<name>`` is written **only** by the
merge action (main session).  A task works in its own private tree instead
(``tools/infra/private_source.sh <component> <task-id>``) and points this tool
at it with ``--source <path>`` or ``DADAO_SOURCE_ROOT=<private source root>``.

Guard: when the target is the shared tree (the default root, regardless of how
it was reached) and ``DADAO_SHARED_SOURCE_OWNER`` is empty, the tool refuses
with **rc=2** and names the private-tree tool.  A non-empty token is the
caller's self-attestation that it is the sole writer of this checkout (the
merge action uses ``main-session``; a single-writer node bootstrap uses
``node-single-writer``); it is not an identity check.  Private targets are
never guarded.

Submodule patch sets (rev. 2026-11-09)
-------------------------------------------
A component may declare ``[[component.submodule_patch]]`` entries (see
``tools/infra/submodule_patches.py``).  For each of them this tool

1. applies that entry's series inside the submodule worktree
   (``<source>/<submodule path>``), whose base is the commit pinned for the
   same path in the component's ``[submodules]`` -- the submodule gets its
   **own** ``base+1`` local commit, exactly like a top-level component;
2. after all submodule sets are applied, records the resulting submodule HEADs
   as gitlink updates in the component's **own** local commit, so the parent
   worktree is clean too and ``git status`` does not report the submodule as
   modified.

Step 2 is what keeps the two invariants compatible: E1 for the component
requires a clean worktree, and a submodule commit necessarily moves the parent
gitlink.  Top-level and submodule patch sets therefore do not interfere: each
is applied, verified and committed in its own repository, and the parent only
records the resulting submodule commit.  When the component's patch set is
changed later, the documented E5 recovery ( 补注) applies to the *parent*:
``git reset --hard <base>``, then re-run this tool (the submodule commits are
already ``base+1`` and are skipped idempotently).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import manifest_data
import submodule_patches

ROOT = Path(__file__).resolve().parents[2]
SHARED_OWNER_ENV = "DADAO_SHARED_SOURCE_OWNER"
# Reproducible patch-set commit (ISS-m20-270): the same tree
# must produce the same gitlink hash on the controller and on every node.  The
# local git identity and the wall clock are host state, so freeze both.  The
# date is derived from the base commit (not an arbitrary constant), which makes
# the hash a pure function of ``(base, patch set)``.
PATCHSET_AUTHOR_NAME = "dadao"
PATCHSET_AUTHOR_EMAIL = "dadao@localhost"


def load_manifest() -> dict:
    """组件表 + 工作区根（`manifest_data` 合并所有一级清单）。"""
    return {"component": list(manifest_data.load_components(ROOT).values()),
            "work_root": manifest_data.load_work_root(ROOT)}


def shared_source_root(manifest: dict) -> Path:
    """The one shared checkout root (``<work_root>/source``, default ``.work/source``)."""
    return ROOT / manifest.get("work_root", ".work") / "source"


def source_root(manifest: dict) -> Path:
    """Root this run reads/writes: ``DADAO_SOURCE_ROOT`` override or the shared root.

    A relative override is resolved against the repository root, so the value is
    independent of the caller's cwd (Make always runs at the root).
    """
    override = os.environ.get("DADAO_SOURCE_ROOT")
    if not override:
        return shared_source_root(manifest)
    path = Path(override)
    return path if path.is_absolute() else ROOT / path


def refuse_shared_write(label: str, source: Path, shared_root: Path) -> bool:
    """True if writing *source* is allowed; print the refusal and return False otherwise.

    Any **non-empty** ``DADAO_SHARED_SOURCE_OWNER`` token allows writing the
    shared tree; the token is the caller's self-attestation "I am the only
    writer of this checkout", not an identity check (the controller's merge
    action uses ``main-session``; a single-writer node uses
    ``node-single-writer``).  Empty/whitespace means "a task"-and is refused.
    Comparison is by resolved path and covers the whole shared root: the root
    itself and **any** path below it (another component's checkout included) are
    refused, so a symlinked private tree that happens to land in the shared root
    is still refused.  Only the caller's own ``<root>/<label>`` used to be
    compared, which let ``--source <root>/<other-component>`` through
    (ISS-m20-011).
    """
    resolved_source = source.resolve()
    resolved_root = shared_root.resolve()
    if resolved_source != resolved_root and resolved_root not in resolved_source.parents:
        return True
    if os.environ.get(SHARED_OWNER_ENV, "").strip():
        return True
    print(
        f"apply-series: refusing to write the shared source tree {source}: "
        "a task may not write it; set "
        f"{SHARED_OWNER_ENV}=<non-empty token> only if this process is the "
        "sole writer (merge action: main-session; node bootstrap: node-single-writer)",
        file=sys.stderr,
    )
    print(
        "apply-series: tasks must use a private tree — run "
        f"`tools/infra/private_source.sh {label} <task-id>` and point this tool "
        "at it with `--source <path>` (or DADAO_SOURCE_ROOT=<private source root>)",
        file=sys.stderr,
    )
    return False


def git(
    *args: str,
    cwd: Path,
    check: bool = True,
    env: dict | None = None,
) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
        env=env,
    )


def commit_env(source: Path, base: str) -> dict:
    """Environment for the local patch-set commit (ISS-m20-270).

    Name/email are the fixed project identity and both dates are the base
    commit's committer date, so ``(base, tree)`` determines the hash.  Any
    failure to read the base date is a hard error: falling back to the wall
    clock would silently reintroduce the nondeterminism this exists to remove.
    """
    date = git("log", "-1", "--format=%cI", base, cwd=source).stdout.strip()
    if not date:
        raise SystemExit(
            f"apply-series: cannot read the committer date of base {base[:12]}; "
            "refusing to create a non-reproducible patch-set commit")
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": PATCHSET_AUTHOR_NAME,
        "GIT_AUTHOR_EMAIL": PATCHSET_AUTHOR_EMAIL,
        "GIT_AUTHOR_DATE": date,
        "GIT_COMMITTER_NAME": PATCHSET_AUTHOR_NAME,
        "GIT_COMMITTER_EMAIL": PATCHSET_AUTHOR_EMAIL,
        "GIT_COMMITTER_DATE": date,
    }


def worktree_clean(source: Path) -> bool:
    return not git("status", "--porcelain", cwd=source).stdout.strip()


def commit_count(source: Path, base: str) -> int:
    result = git("rev-list", "--count", f"{base}..HEAD", cwd=source, check=False)
    if result.returncode != 0:
        return -1
    return int(result.stdout.strip() or "0")


def read_series(patches_dir: Path, series_path: Path) -> list[Path]:
    """Read one series file into the ordered list of patch paths."""
    return [
        patches_dir / line.strip()
        for line in series_path.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def expected_tree(
    source: Path,
    base: str,
    patch_paths: list[Path],
    gitlinks: dict[str, str] | None = None,
) -> str:
    """Tree hash obtained by applying *patch_paths* to *base* in a scratch index.

    *gitlinks* (``{submodule path: commit}``) are recorded in the same scratch
    index with ``git update-index --cacheinfo 160000,...`` -- that is what the
    parent commit of a component with submodule patch sets must contain.
    """
    with tempfile.TemporaryDirectory() as scratch:
        env = dict(os.environ)
        env["GIT_INDEX_FILE"] = str(Path(scratch) / "index")
        git("read-tree", base, cwd=source, env=env)
        if patch_paths:
            git("apply", "--cached", *[str(p) for p in patch_paths], cwd=source, env=env)
        for path, commit in (gitlinks or {}).items():
            git(
                "update-index", "--add", "--cacheinfo", f"160000,{commit},{path}",
                cwd=source, env=env,
            )
        return git("write-tree", cwd=source, env=env).stdout.strip()


def head_matches_patches(
    source: Path,
    base: str,
    patch_paths: list[Path],
    gitlinks: dict[str, str] | None = None,
) -> bool:
    """True iff HEAD == base + 1 commit whose tree equals the patched base tree."""
    if commit_count(source, base) != 1:
        return False
    head_tree = git("rev-parse", "HEAD^{tree}", cwd=source).stdout.strip()
    return head_tree == expected_tree(source, base, patch_paths, gitlinks)



def _patch_added_paths(patches: list[Path]) -> list[str]:
    """Paths the series **creates** (``--- /dev/null`` + ``+++ b/<path>``).

    A failed earlier apply leaves these as untracked files; ``git apply`` then
    refuses with ``already exists`` and ``git add -A`` folds them into the
    commit, so the tree no longer equals the patch set.  We remove exactly
    these paths (and only when they are untracked) before applying -- a blanket
    ``git clean -fd`` would delete runtime build environments such as
    ``.conda-env`` (measured: 3.5 G conda env lost on 2026-11-28).
    """
    added: list[str] = []
    for patch in patches:
        new_file = False
        for line in patch.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("diff --git "):
                new_file = False
            elif line.startswith("--- /dev/null"):
                new_file = True
            elif line.startswith("+++ b/"):
                if new_file:
                    path = line[6:].strip()
                    if path and path not in added:
                        added.append(path)
                new_file = False
    return added


def apply_patch_set(
    label: str,
    source: Path,
    base: str,
    patches: list[Path],
    gitlinks: dict[str, str] | None = None,
) -> None:
    """Apply one series inside *source* (E5) and converge to ``base+1``.

    *label* is the name used in messages and in the commit subject:
    ``<component>`` for the top level, ``<component>/<submodule path>`` for a
    submodule patch set.  *gitlinks* is only ever non-empty for the parent of a
    component that declares submodule patch sets.
    """
    head = git("rev-parse", "HEAD", cwd=source).stdout.strip()
    if head == base:
        pass  # not applied yet; fall through to the per-patch loop
    elif head_matches_patches(source, base, patches, gitlinks):
        # E5 idempotence: already applied as base+1 with matching content.
        if not worktree_clean(source):
            raise SystemExit(
                f"apply-series: {label} HEAD is already base+1 and matches the "
                "patch set, but the worktree is dirty; refusing (E1/E2)"
            )
        print(f"apply-series: {label} already applied (base+1, matches patches); skipped")
        return
    else:
        raise SystemExit(
            f"apply-series: {label} HEAD ({head[:12]}) is neither base "
            f"({base[:12]}) nor base+1 matching the patch set; refusing to apply"
        )

    if not patches and not gitlinks:
        print(f"apply-series: {label} has an empty series")
        return

    # 先清掉「本补丁集新增、但上一次失败 apply 留下的」未跟踪文件。
    for rel in _patch_added_paths(patches):
        target = source / rel
        if not target.exists():
            continue
        tracked = git("ls-files", "--error-unmatch", "--", rel, cwd=source, check=False)
        if tracked.returncode == 0:
            continue  # 已被跟踪（base 里就有）⇒ 交给 reset/apply，不删
        print(f"apply-series: {label}: removing stale untracked {rel}")
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()

    # .x: per-patch idempotence
    skipped = 0
    applied = 0
    for patch in patches:
        # Check if already applied (reverse check)
        if git("apply", "--check", "--reverse", str(patch), cwd=source, check=False).returncode == 0:
            skipped += 1
            continue
        # Not yet applied: forward check then apply
        result = git("apply", "--check", str(patch), cwd=source, check=False)
        if result.returncode != 0:
            raise SystemExit(
                f"apply-series: {label}: patch does not apply cleanly: "
                f"{patch.relative_to(ROOT)}\n{result.stderr.strip()}"
            )
        git("apply", str(patch), cwd=source)
        applied += 1

    # E5: commit so the worktree ends clean at base+1.  Refuse to commit
    # anything that is not exactly the patch set (plus the recorded submodule
    # commits, for a component that carries submodule patch sets).
    git("add", "-A", cwd=source)
    staged_tree = git("write-tree", cwd=source).stdout.strip()
    want_tree = expected_tree(source, base, patches, gitlinks)
    if staged_tree != want_tree:
        git("reset", "-q", cwd=source)
        raise SystemExit(
            f"apply-series: {label}: worktree after applying patches does not "
            "equal the patch set; refusing to commit"
        )
    git("commit", "-q", "-m", f"dadao: {label} patch series", cwd=source,
        env=commit_env(source, base))

    print(
        f"apply-series: {label} {applied} applied, {skipped} skipped (already applied); "
        f"committed 'dadao: {label} patch series'"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="apply each enabled component's patch series (sdd/process/Process-01)")
    parser.add_argument(
        "--component", action="append", default=[], metavar="NAME",
        help="only process this component (repeatable); default = every enabled "
             "component, in manifest order",
    )
    parser.add_argument(
        "--source", metavar="PATH",
        help="apply into this component worktree instead of the source root's "
             "<component> (private replay; requires exactly one --component)",
    )
    args = parser.parse_args()

    manifest = load_manifest()
    enabled = [c for c in manifest.get("component", []) if c.get("enabled")]
    if not enabled:
        print("apply-series: no components enabled")
        return 0
    if args.component:
        known = [c["name"] for c in enabled]
        unknown = [name for name in args.component if name not in known]
        if unknown:
            # Never silently drop a requested component: an unknown/disabled
            # name is a caller error, not an empty selection.
            raise SystemExit(
                f"apply-series: --component {unknown} is not an enabled component "
                f"(enabled: {known})")
        wanted = set(args.component)
        enabled = [c for c in enabled if c["name"] in wanted]
    if args.source and len(enabled) != 1:
        parser.error("--source requires exactly one --component")

    shared_root = shared_source_root(manifest)
    root = source_root(manifest)
    single_source = Path(args.source).resolve() if args.source else None
    for component in enabled:
        name = component["name"]
        if component.get("patchless"):
            # Reference-only component (ADR-0024 D1): explicitly carries no v5
            # patch set, so there is nothing to apply.  `manifest_check.py`
            # rejects patch_dir/patch_series for this component, hence the
            # guards below must not read them.  Same handling as
            # check_patch_tree.py (`patchless; skipped`) — never silent.
            print(f"apply-series: component={name}: patchless, skip")
            continue
        base = component["commit"]
        source = single_source if single_source is not None else root / name
        if not refuse_shared_write(name, source, shared_root):
            return 2
        if not (source / ".git").exists():
            raise SystemExit(f"apply-series: missing source {source}; run make fetch")

        # Submodule patch sets first: the parent gitlink recorded below is the
        # submodule HEAD *after* its own series has been applied and committed.
        submodule_sets = submodule_patches.patch_sets(component)
        for entry in submodule_sets:
            sub_path = entry["path"]
            sub_source = submodule_patches.worktree(source, sub_path)
            if not (sub_source / ".git").exists():
                raise SystemExit(
                    f"apply-series: {name}: submodule {sub_path} is not checked "
                    "out; run make fetch"
                )
            apply_patch_set(
                f"{name}/{sub_path}",
                sub_source,
                submodule_patches.base_commit(component, sub_path),
                read_series(ROOT / entry["patch_dir"], ROOT / entry["patch_series"]),
            )

        gitlinks = {
            entry["path"]: git(
                "rev-parse", "HEAD",
                cwd=submodule_patches.worktree(source, entry["path"]),
            ).stdout.strip()
            for entry in submodule_sets
        }
        patches = (
            read_series(ROOT / component["patch_dir"], ROOT / component["patch_series"])
            if component.get("patch_series")
            else []
        )
        apply_patch_set(name, source, base, patches, gitlinks)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
