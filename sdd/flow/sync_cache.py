#!/usr/bin/env python3
"""Push this checkout's ``.cache/`` to build nodes and verify the pinned commits.

Why
---
Nodes cannot reach the public internet reliably, so every component bare
repository (``.cache/<name>.git``) has to come from the master.  A one-off full
copy goes stale: when the master fetches a new component or commit the node
keeps the old objects, and a later ``make fetch`` on the node tries the network
and appears to hang instead of saying "cache is stale".

This tool fixes that in one command:

1. **incremental sync** -- ``rsync -a`` of ``.cache/`` (bare repositories are
   append-only, so the second run only moves the delta).  ``--delete`` is
   deliberately *not* used: a node may legitimately hold objects (or reference
   worktrees) the master does not, and silently deleting them is worse than a
   leftover file.  ``--dry-run`` prints the plan and writes nothing.
2. **per-commit verification** -- for every enabled component in
   first-level ``.manifests.toml`` components run
   ``git -C <cache>/<name>.git cat-file -e <commit>^{commit}`` on the node;
   any missing commit fails the node with a "cache stale, re-run sync" hint.
   The same check covers the submodule mirrors of a component that declares
   ``[submodules]``: for every required entry (``lite = true`` or
   ``dadao_extra = true``) the node must hold
   ``<cache>/submodules/<sanitized-path>.git`` with the pinned commit, because
   ``fetch.py`` refuses to clone those from GitHub on a build node.
3. **patch-set gitlink export + verification** -- ``apply_series.py`` commits
   the submodule patch set *locally*, so the component's applied tree (the
   shared ``<work_root>/source/<component>``) records a submodule gitlink that
   exists nowhere upstream.  Before rsyncing, each such recorded gitlink is
   exported from the submodule worktree into the local mirror
   (``refs/dadao/patched/<mirror>/<commit>``); the node-side check then also
   requires every recorded gitlink, so a node can ``git cat-file``/checkout the
   exact commit the patch set records instead of only the lock pin.  When the
   shared applied tree is absent the requirement is skipped with a printed note
   (a controller without ``make apply-series`` has nothing to export).

Node inventory
--------------
There is deliberately no built-in node list: ``--hosts a,b`` wins, then the
``DADAO_NODES`` environment variable; with neither the command fails and says
how to supply it.  Every transport uses ``ssh -o BatchMode=yes`` so a missing
key fails loudly instead of prompting.  ``--jobs`` bounds how many nodes are
processed at once.

``--repo`` is the **node-side** repository root (absolute, or starting with
``~/``); the node cache is derived as ``<repo>/.cache``.  A ``~/`` prefix is
resolved against the node's ``$HOME`` first, because rsync needs a real
absolute path on the remote side.  ``--local`` skips ssh and treats ``--repo``
as a local directory (self-test only); the local source cache is always this
checkout's own ``.cache/``.

Calling premise
---------------
Do not run ``make fetch`` on the master (or the node) while a sync is in
flight.  Object files that already exist are immutable, but a pack file being
written in place can be copied half-finished.  rsync reports such a run as a
partial transfer (rc 23/24); this tool keeps that non-zero and tells you to
re-run once ``fetch.py`` is idle -- it never hides it with ``--delete``.

Exit status is 0 only when every node synced and verified; the final summary
always prints ``host -> rc``.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manifest_data

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCAL_CACHE = REPO_ROOT / ".cache"
SSH_OPTS = ("-o", "BatchMode=yes", "-o", "ConnectTimeout=10")
RSYNC_SSH = "ssh " + " ".join(SSH_OPTS)
TRANSFERRED_RE = re.compile(r"Total transferred:\s*([\d,]+)\s+bytes")
# Namespace for the patch-set commits exported into a submodule mirror; one ref
# per commit keeps every historical record reachable (so ``git gc`` in the
# mirror never prunes a gitlink a node may still be asked for).
PATCHSET_REF_PREFIX = "refs/dadao/patched/"
# A dry run sends no file data, so rsync prints only the planned file size.
PLANNED_RE = re.compile(r"Total transferred file size:\s*([\d,]+)\s+bytes")
PARTIAL_RSYNC_CODES = {23, 24}  # partial transfer / vanished source files


class NodeError(Exception):
    """A node failed before or during the sync/verify round trip."""

    def __init__(self, message: str, rc: int = 1) -> None:
        super().__init__(message)
        self.rc = rc


def fail(message: str, rc: int = 2) -> None:
    print(f"sync_cache.py: ERROR: {message}", file=sys.stderr)
    raise SystemExit(rc)


def resolve_hosts(args: argparse.Namespace) -> list[str]:
    raw = args.hosts if args.hosts else os.environ.get("DADAO_NODES", "")
    hosts: list[str] = []
    for token in re.split(r"[,\s]+", raw or ""):
        if token and token not in hosts:
            hosts.append(token)
    if not hosts:
        fail(
            "no nodes given; pass --hosts a,b (or set DADAO_NODES). "
            "There is no built-in node list."
        )
    for host in hosts:
        if host.startswith("-"):
            fail(f"refusing host that looks like an option: {host}")
    return hosts


def require_repo(args: argparse.Namespace) -> None:
    repo = args.repo
    if not repo:
        fail("--repo PATH is required (the node-side repository root)")
    if repo != "~" and not repo.startswith("~/") and not repo.startswith("/"):
        fail(
            f"--repo must be absolute or start with '~/' (got {repo!r}); "
            "a relative path has no meaning on the node"
        )


def submodule_mirror_name(path: str) -> str:
    """Mirror directory name of a submodule path (must match ``fetch.py``)."""
    clean = path.strip("/")
    if not clean or clean != path:
        fail(f"invalid submodule path {path!r}")
    return clean.replace("/", "__")


def load_submodules() -> list[tuple[str, str, str]]:
    """``(path, mirror-name, commit)`` for every required submodule.

    Required = ``lite = true`` (upstream minimal build set) or
    ``dadao_extra = true`` (this repository's extras); the union must match
    ``fetch.py``'s selection exactly.
    """
    try:
        components = manifest_data.load_components(REPO_ROOT)
    except manifest_data.ManifestError as exc:
        fail(str(exc))
    found: list[tuple[str, str, str]] = []
    for comp in components.values():
        if not comp.get("enabled") or not comp.get("submodules"):
            continue
        for entry in comp["submodules"]:
            if not (entry.get("lite") or entry.get("dadao_extra")):
                continue
            path = entry.get("path", "")
            commit = entry.get("commit", "")
            if not path or not commit:
                fail(f"{comp['name']}: required submodule {path!r} has no path/commit")
            found.append((path, submodule_mirror_name(path), commit))
    return found


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def load_patchset_gitlinks() -> tuple[list[tuple[str, str, str, Path]], list[str]]:
    """``(path, mirror-name, commit, worktree)`` for every submodule patch set.

    The commit is the **recorded** gitlink of the shared applied tree
    (<work_root>/source/<component> -- by Process-01 that tree is the
    master patch set, and its component commit records each patched submodule
    HEAD).  Entries are only returned when the recorded object is really a
    commit in the submodule worktree; a missing shared tree or worktree yields
    a note instead of a requirement (nothing to export on a fresh controller).
    """
    try:
        components = manifest_data.load_components(REPO_ROOT)
        work_root = manifest_data.load_work_root(REPO_ROOT)
    except manifest_data.ManifestError as exc:
        fail(str(exc))
    found: list[tuple[str, str, str, Path]] = []
    notes: list[str] = []
    for comp in components.values():
        sets = comp.get("submodule_patch") or []
        if not comp.get("enabled") or not sets:
            continue
        name = comp.get("name", "")
        source = REPO_ROOT / work_root / "source" / name
        if not (source / ".git").exists():
            notes.append(
                f"patch-set: {name}: applied tree {work_root}/source/{name} "
                "absent; recorded gitlink requirements skipped"
            )
            continue
        for entry in sets:
            path = entry.get("path", "")
            if not path:
                fail(f"component {name!r}: submodule_patch entry has no path")
            worktree = source / path
            if not (worktree / ".git").exists():
                notes.append(
                    f"patch-set: {name}/{path}: submodule worktree absent; "
                    "recorded gitlink requirement skipped"
                )
                continue
            head = git(source, "rev-parse", "--verify", "--quiet", f"HEAD:{path}")
            commit = head.stdout.strip()
            if head.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", commit):
                notes.append(
                    f"patch-set: {name}/{path}: component HEAD records no "
                    "gitlink; requirement skipped"
                )
                continue
            if git(worktree, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
                fail(
                    f"{worktree}: recorded gitlink {commit} is not a commit in "
                    "the submodule worktree; run `make apply-series` first"
                )
            worktree_head = git(worktree, "rev-parse", "HEAD").stdout.strip()
            if worktree_head != commit:
                notes.append(
                    f"patch-set: {name}/{path}: submodule worktree HEAD "
                    f"{worktree_head[:12]} != recorded gitlink {commit[:12]} "
                    "(shared tree not clean; exporting the recorded commit anyway)"
                )
            found.append((path, submodule_mirror_name(path), commit, worktree))
    return found, notes


def export_patchset_gitlinks(
    entries: list[tuple[str, str, str, Path]],
    dry_run: bool = False,
    cache: Path | None = None,
) -> list[str]:
    """Export every recorded patch-set gitlink into the local submodule mirror."""
    cache = LOCAL_CACHE if cache is None else Path(cache)
    lines: list[str] = []
    for path, mirror_name, commit, worktree in entries:
        mirror = cache / "submodules" / f"{mirror_name}.git"
        if not mirror.is_dir():
            fail(
                f"missing submodule mirror {mirror}; run `make fetch` with "
                "submodules first"
            )
        ref = f"{PATCHSET_REF_PREFIX}{mirror_name}/{commit}"
        have = git(mirror, "cat-file", "-e", f"{commit}^{{commit}}")
        has_ref = git(mirror, "show-ref", "--verify", "--quiet", ref)
        if have.returncode == 0 and has_ref.returncode == 0:
            lines.append(
                f"patch-set {path} {commit}: already in submodules/{mirror_name}.git"
            )
            continue
        if dry_run:
            if have.returncode == 0:
                lines.append(
                    f"dry-run: would restore patch-set ref {ref} "
                    "(object already in mirror)"
                )
            else:
                lines.append(f"dry-run: would export patch-set {path} {commit} -> {ref}")
            continue
        if have.returncode == 0:
            update = git(mirror, "update-ref", ref, commit)
            if update.returncode != 0:
                fail(
                    f"cannot restore patch-set ref {ref} in {mirror}: "
                    f"{update.stderr.strip() or 'git update-ref failed'}"
                )
            action = "restored"
        else:
            push = git(worktree, "push", "--quiet", str(mirror), f"{commit}:{ref}")
            if push.returncode != 0:
                fail(
                    f"cannot export patch-set commit {commit} ({path}) to {mirror}: "
                    f"{push.stderr.strip() or 'git push failed'}"
                )
            action = "exported"
        if git(mirror, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
            fail(
                f"{ref} exists in {mirror} but object {commit} is missing (the "
                "mirror is corrupt): re-run the sync so rsync restores the "
                "object files, or delete the stale ref and re-run"
            )
        if git(mirror, "show-ref", "--verify", "--quiet", ref).returncode != 0:
            fail(f"patch-set ref {ref} missing in {mirror} after export")
        lines.append(f"{action} patch-set {path} {commit} -> {ref}")
    return lines


def load_components() -> list[tuple[str, str]]:
    try:
        merged = manifest_data.load_components(REPO_ROOT)
    except manifest_data.ManifestError as exc:
        fail(str(exc))
    components = []
    for comp in merged.values():
        if not comp.get("enabled"):
            continue
        if not comp.get("commit"):
            fail(f"enabled component {comp.get('name')!r} has no pinned commit")
        components.append((comp["name"], comp["commit"]))
    if not components:
        fail("no enabled component has a pinned commit; nothing to verify")
    return components


def ssh_argv(host: str, script: str) -> list[str]:
    return ["ssh", *SSH_OPTS, host, script]


def remote_home(host: str) -> str:
    """Ask the node for ``$HOME`` (read-only) so a ``~/`` path can be joined."""
    proc = subprocess.run(
        ssh_argv(host, 'printf %s "$HOME"'),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise NodeError(
            f"cannot read remote $HOME: {proc.stderr.strip() or 'ssh failed'}",
            rc=proc.returncode or 1,
        )
    home = proc.stdout.strip()
    if not home.startswith("/"):
        raise NodeError(f"remote $HOME is not absolute: {home!r}")
    return home


def cache_path(host: str, repo: str, local: bool) -> str:
    """Return the node cache directory derived from *repo* (absolute)."""
    if local:
        base = str(Path(repo).expanduser().resolve())
    elif repo == "~" or repo.startswith("~/"):
        home = remote_home(host)
        rest = repo[1:].lstrip("/")
        base = f"{home}/{rest}" if rest else home
    else:
        base = repo
    return base.rstrip("/") + "/.cache"


def sync_argv(host: str, dest: str, dry_run: bool, local: bool) -> list[str]:
    argv = ["rsync", "-a", "--stats"]
    if dry_run:
        argv.append("-n")
    if not local:
        argv += ["-e", RSYNC_SSH]
    target = dest if local else f"{host}:{shlex.quote(dest)}"
    return [*argv, f"{LOCAL_CACHE}/", target.rstrip("/") + "/"]


def ensure_dir(host: str, dest: str, local: bool) -> None:
    """Create the cache directory (rsync only creates its last component)."""
    argv = ["mkdir", "-p", dest]
    if not local:
        argv = ssh_argv(host, f"mkdir -p {shlex.quote(dest)}")
    proc = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise NodeError(
            f"cannot create remote cache directory: {proc.stderr.strip() or 'mkdir failed'}",
            rc=proc.returncode or 1,
        )


def run_sync(host: str, dest: str, dry_run: bool, local: bool) -> subprocess.CompletedProcess:
    return subprocess.run(
        sync_argv(host, dest, dry_run, local),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "LC_ALL": "C"},
    )


def transferred_bytes(stdout: str) -> int | None:
    match = TRANSFERRED_RE.search(stdout) or PLANNED_RE.search(stdout)
    return int(match.group(1).replace(",", "")) if match else None


def verify_script(
    dest: str,
    components: list[tuple[str, str]],
    submodules: list[tuple[str, str, str]],
    gitlinks: list[tuple[str, str, str]] | None = None,
) -> str:
    """Build the node-side check: one ``cat-file -e`` per required commit."""
    lines = [
        "set -u",
        f"cache={shlex.quote(dest)}",
        'if ! command -v git >/dev/null 2>&1; then',
        '  printf "FAIL git: not installed\\n"',
        "  exit 1",
        "fi",
        "fail=0",
    ]
    for name, commit in components:
        lines += [
            f'if [ ! -d "$cache"/{shlex.quote(name)}.git ]; then',
            f'  printf "FAIL {name}: missing bare repository\\n"',
            "  fail=1",
            f'elif git -C "$cache"/{shlex.quote(name)}.git cat-file -e '
            f"{shlex.quote(commit + '^{commit}')} 2>/dev/null; then",
            f'  printf "PASS {name} {commit}\\n"',
            "else",
            f'  printf "FAIL {name} {commit}: 缓存过期，请重新同步 (cache stale, re-run sync)\\n"',
            "  fail=1",
            "fi",
        ]
    for path, mirror_name, commit in submodules:
        repo = f'"$cache"/submodules/{mirror_name}.git'
        lines += [
            f'if [ ! -d {repo} ]; then',
            f'  printf "FAIL submodule {path}: missing bare mirror '
            f'.cache/submodules/{mirror_name}.git\\n"',
            "  fail=1",
            f'elif git -C {repo} cat-file -e '
            f"{shlex.quote(commit + '^{commit}')} 2>/dev/null; then",
            f'  printf "PASS submodule {path} {commit}\\n"',
            "else",
            f'  printf "FAIL submodule {path} {commit}: 缓存过期，请重新同步 '
            f'(cache stale, re-run sync)\\n"',
            "  fail=1",
            "fi",
        ]
    for path, mirror_name, commit in gitlinks or []:
        repo = f'"$cache"/submodules/{mirror_name}.git'
        lines += [
            f'if [ ! -d {repo} ]; then',
            f'  printf "FAIL patch-set {path}: missing bare mirror '
            f'.cache/submodules/{mirror_name}.git\\n"',
            "  fail=1",
            f'elif git -C {repo} cat-file -e '
            f"{shlex.quote(commit + '^{commit}')} 2>/dev/null; then",
            f'  printf "PASS patch-set {path} {commit}\\n"',
            "else",
            f'  printf "FAIL patch-set {path} {commit}: 补丁集记录的 gitlink '
            f'不在节点镜像（cache stale, re-run sync）\\n"',
            "  fail=1",
            "fi",
        ]
    lines.append('exit "$fail"')
    return "\n".join(lines) + "\n"


def run_verify(
    host: str,
    dest: str,
    components: list[tuple[str, str]],
    submodules: list[tuple[str, str, str]],
    local: bool,
    gitlinks: list[tuple[str, str, str]] | None = None,
) -> subprocess.CompletedProcess:
    script = verify_script(dest, components, submodules, gitlinks)
    argv = ["bash", "-c", script] if local else ssh_argv(host, script)
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace")


def process_host(
    args: argparse.Namespace,
    host: str,
    components: list[tuple[str, str]],
    submodules: list[tuple[str, str, str]],
    gitlinks: list[tuple[str, str, str]] | None = None,
) -> tuple[int, list[str]]:
    gitlinks = gitlinks or []
    lines: list[str] = []
    try:
        dest = cache_path(host, args.repo, args.local)
        lines.append(f"cache: {dest}")
        if args.verify_only:
            lines.append("verify-only: rsync skipped")
        else:
            if not args.dry_run:
                ensure_dir(host, dest, args.local)
            sync = run_sync(host, dest, args.dry_run, args.local)
            size = transferred_bytes(sync.stdout)
            size_text = f"{size}" if size is not None else "unknown"
            lines.append(f"rsync rc={sync.returncode} total_transferred={size_text} bytes")
            if sync.stderr.strip():
                lines += [f"rsync stderr: {line}" for line in sync.stderr.strip().splitlines()]
            if sync.returncode != 0:
                if sync.returncode in PARTIAL_RSYNC_CODES:
                    lines.append(
                        "partial transfer: sources changed while copying; "
                        "re-run once `make fetch` is idle (no --delete fallback)"
                    )
                lines.append("sync failed; verification skipped")
                return sync.returncode, lines
        if args.dry_run:
            lines.append(f"dry-run: would verify {len(components)} component(s):")
            lines += [f"  {name} {commit}" for name, commit in components]
            lines.append(
                f"dry-run: would verify {len(submodules)} required submodule(s):"
            )
            lines += [f"  {path} {commit}" for path, _mirror, commit in submodules]
            lines.append(
                f"dry-run: would verify {len(gitlinks)} patch-set gitlink(s):"
            )
            lines += [f"  {path} {commit}" for path, _mirror, commit in gitlinks]
            return 0, lines
        verify = run_verify(host, dest, components, submodules, args.local, gitlinks)
        lines += [line for line in verify.stdout.splitlines() if line.strip()]
        if verify.stderr.strip():
            lines += [f"verify stderr: {line}" for line in verify.stderr.strip().splitlines()]
        if verify.returncode != 0:
            lines.append("cache verification FAILED; re-run the sync on this node")
        return verify.returncode, lines
    except NodeError as exc:
        lines.append(f"ERROR: {exc}")
        return exc.rc or 1, lines
    except OSError as exc:
        lines.append(f"ERROR: {type(exc).__name__}: {exc}")
        return 127, lines


def parallel(
    args: argparse.Namespace,
    components: list[tuple[str, str]],
    submodules: list[tuple[str, str, str]],
    gitlinks: list[tuple[str, str, str]] | None = None,
):
    hosts = args.resolved_hosts
    workers = max(1, min(args.jobs, len(hosts)))
    results: dict[str, tuple[int, list[str]]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(process_host, args, host, components, submodules, gitlinks): host
            for host in hosts
        }
        for future in concurrent.futures.as_completed(futures):
            host = futures[future]
            results[host] = future.result()
    return [(host, *results[host]) for host in hosts]


def self_test() -> int:
    """Export self-check: prune-dropped ref is recreated while object exists."""
    print("sync_cache --self-test")
    ok = True

    def case(name: str, good: bool, detail: str = "") -> None:
        nonlocal ok
        ok &= good
        print(f"  {'PASS' if good else 'FAIL'}  {name}{(': ' + detail) if detail else ''}")

    with tempfile.TemporaryDirectory(prefix="sync-cache-selftest-") as td:
        base = Path(td)
        worktree = base / "worktree"
        cache = base / "cache"
        mirror = cache / "submodules" / "fixture__sub.git"
        mirror.parent.mkdir(parents=True)
        worktree.mkdir()

        def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
            return subprocess.run(
                ["git", "-C", str(cwd), *args], capture_output=True, text=True,
                check=check,
            )

        git(worktree, "init", "-q")
        git(worktree, "symbolic-ref", "HEAD", "refs/heads/master")
        (worktree / "seed.txt").write_text("patched\n", encoding="utf-8")
        git(worktree, "add", "seed.txt")
        git(worktree, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
            "commit", "-q", "-m", "patched")
        commit = git(worktree, "rev-parse", "HEAD").stdout.strip()
        subprocess.run(
            ["git", "init", "-q", "--bare", str(mirror)],
            check=True, capture_output=True,
        )
        entries = [("fixture/sub", "fixture__sub", commit, worktree)]
        ref = f"{PATCHSET_REF_PREFIX}fixture__sub/{commit}"

        lines = export_patchset_gitlinks(entries, cache=cache)
        created = git(mirror, "show-ref", "--verify", "--quiet", ref,
                      check=False).returncode == 0
        case("initial export creates ref and object",
             created and git(mirror, "cat-file", "-e", f"{commit}^{{commit}}",
                             check=False).returncode == 0,
             f"lines={lines}")

        again = export_patchset_gitlinks(entries, cache=cache)
        case("second export is idempotent (already in)",
             any("already in" in line for line in again), f"lines={again}")

        # Simulate fetch prune: ref removed but object still present.
        git(mirror, "update-ref", "-d", ref)
        recreated = export_patchset_gitlinks(entries, cache=cache)
        ref_back = git(mirror, "show-ref", "--verify", "--quiet", ref,
                       check=False).returncode == 0
        case("prune-dropped ref recreated while object exists",
             ref_back and any("restored" in line for line in recreated),
             f"ref_back={ref_back} lines={recreated}")

        # Object gone too: push from the worktree recovers it.
        git(mirror, "update-ref", "-d", ref)
        git(mirror, "gc", "--prune=now")
        recovered = export_patchset_gitlinks(entries, cache=cache)
        ref_again = git(mirror, "show-ref", "--verify", "--quiet", ref,
                        check=False).returncode == 0
        obj_again = git(mirror, "cat-file", "-e", f"{commit}^{{commit}}",
                        check=False).returncode == 0
        case("ref and object recovered after gc when absent",
             ref_again and obj_again and any("exported" in line for line in recovered),
             f"ref={ref_again} obj={obj_again} lines={recovered}")
    print("sync_cache --self-test: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--hosts", help="comma/space separated node list (default: $DADAO_NODES)")
    parser.add_argument("--repo", default="", help="node-side repository root (required; absolute or ~/...)")
    parser.add_argument("--dry-run", action="store_true", help="print the rsync plan and the components to verify; write nothing")
    parser.add_argument("--verify-only", action="store_true", help="skip rsync and only run the node-side verification")
    parser.add_argument("--jobs", type=int, default=8, help="parallel nodes (default: 8)")
    parser.add_argument("--local", action="store_true", help="treat --repo as a local directory instead of ssh (self-test only)")
    parser.add_argument(
        "--export-only", action="store_true",
        help="only export the recorded patch-set gitlinks of the applied tree "
             "into the local submodule mirrors (no --hosts/--repo needed)")
    parser.add_argument("--self-test", action="store_true",
                        help="run the patch-set export self-test")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.self_test:
        return self_test()
    if args.export_only:
        if not LOCAL_CACHE.is_dir():
            fail(f"local cache not found: {LOCAL_CACHE} (run `make fetch` first)")
        entries, notes = load_patchset_gitlinks()
        for note in notes:
            print(f"note: {note}")
        for line in export_patchset_gitlinks(entries, dry_run=args.dry_run):
            print(f"patch-set: {line}")
        print(f"export-only: {len(entries)} recorded gitlink(s); rc=0")
        return 0
    args.resolved_hosts = resolve_hosts(args)
    require_repo(args)
    if args.local and len(args.resolved_hosts) > 1:
        fail("--local writes one destination per label; pass a single host")
    if not LOCAL_CACHE.is_dir():
        fail(f"local cache not found: {LOCAL_CACHE} (run `make fetch` first)")
    components = load_components()
    submodules = load_submodules()
    patchset_entries, notes = load_patchset_gitlinks()
    for note in notes:
        print(f"note: {note}")
    for line in export_patchset_gitlinks(patchset_entries, dry_run=args.dry_run):
        print(f"patch-set: {line}")
    gitlinks = [(path, mirror, commit) for path, mirror, commit, _wt in patchset_entries]

    rows = parallel(args, components, submodules, gitlinks)
    worst = 0
    for host, rc, lines in rows:
        print(f"=== {host} rc={rc} ===")
        for line in lines:
            print(f"  {line}")
        if rc != 0:
            worst = 1
    print("host -> rc")
    for host, rc, _lines in rows:
        verdict = "PASS" if rc == 0 else "FAIL"
        print(f"  {host} -> {rc} ({verdict})")
    print(f"overall rc={worst}")
    return worst


if __name__ == "__main__":
    raise SystemExit(main())
