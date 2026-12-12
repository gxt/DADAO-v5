#!/usr/bin/env python3
"""Path guard: validate install-dirs manifest + scan for symlink prefixes in versioned files.

Checks (all fail-closed):

  1. ``manifests/install-dirs.lock.toml`` exists, has all required keys,
     all values are relative paths, and child dirs are under ``sdk_dir``.
  2. Scans version-controlled scripts/build files for the symlink prefix
     ``/home/ubuntu/tao`` (must use real path or relative path instead).
  3. ``sim/tools/gem5/b7_ref.py`` loads its spec-exact primitives by **file path**
     (``tools/testcases/lib/fp_spec_*.py``); a stale path or a deleted module
     only blows up at run time, and ``check_b7.py`` is not in any make gate.
     Static assertion: every declared ``_load()`` target exists, imports, and
     exports the symbols ``b7_ref`` uses.
  4. Residue gate (``--residue``): detect unexpected untracked temp files
     matching ``*_tmp*``/``*_gate*``/``*.orig``/``*.rej`` patterns.

Exit code: non-zero on any violation.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "manifests" / "install-dirs.lock.toml"
REFS_MANIFEST = ROOT / "manifests" / "references.lock.toml"

REQUIRED_KEYS = ("sdk_dir", "host_toolchain_dir", "host_tools_dir",
                 "target_sysroot_dir", "picolibc_sysroot_dir",
                 "test_artifacts_dir", "images_dir")
CHILD_KEYS = ("host_toolchain_dir", "host_tools_dir", "target_sysroot_dir",
              "picolibc_sysroot_dir", "test_artifacts_dir", "images_dir")

# Patterns to scan for symlink prefix violations（工具链层 `toolchain/**/*.py` 随
# `m23-toolchain-001` 从 tools/tests 迁入，扫描面跟着走，防静默漏扫）。
SCAN_GLOBS = [
    "Makefile",
    "tools/**/*.py",
    "sim/**/*.py",
    "tests/**/*.py",
    "toolchain/**/*.py",
    "manifests/*.toml",
]

# The symlink prefix that must not appear in version-controlled files
SYMLINK_PREFIX = "/home/ubuntu/tao"


def check_manifest(errors: list[str]) -> None:
    """Validate the install-dirs lock file."""
    if not MANIFEST.is_file():
        errors.append(f"manifest not found: {MANIFEST}")
        return

    with MANIFEST.open("rb") as f:
        data = tomllib.load(f)

    for key in REQUIRED_KEYS:
        val = data.get(key)
        if val is None:
            errors.append(f"install-dirs.lock.toml: missing key {key!r}")
            continue
        if Path(val).is_absolute():
            errors.append(f"install-dirs.lock.toml: {key} must be relative, got {val!r}")

    sdk = data.get("sdk_dir", "")
    if sdk:
        for key in CHILD_KEYS:
            child = data.get(key, "")
            if child and not child.startswith(sdk.rstrip("/") + "/") and child != sdk:
                errors.append(
                    f"install-dirs.lock.toml: {key}={child!r} is not under sdk_dir={sdk!r}"
                )


def check_ref_paths(errors: list[str]) -> None:
    """Reference worktree paths must not live under the SDK dir."""
    if not REFS_MANIFEST.is_file():
        return
    if not MANIFEST.is_file():
        return

    with MANIFEST.open("rb") as f:
        sdk_dir = tomllib.load(f).get("sdk_dir", "")
    if not sdk_dir:
        return
    sdk_prefix = sdk_dir.rstrip("/") + "/"

    with REFS_MANIFEST.open("rb") as f:
        refs = tomllib.load(f).get("reference", [])

    for ref in refs:
        ref_path = ref.get("path", "")
        if ref_path == sdk_dir or ref_path.startswith(sdk_prefix):
            errors.append(
                f"references.lock.toml: {ref['id']} path={ref_path!r} "
                f"is under sdk_dir={sdk_dir!r} (ref worktrees must not live in SDK dir)"
            )


def check_symlink_prefix(errors: list[str]) -> None:
    """Scan version-controlled files for symlink prefix violations."""
    # Collect files from git to respect .gitignore
    result = subprocess.run(
        ["git", "ls-files"],
        capture_output=True, text=True, cwd=ROOT,
    )
    if result.returncode != 0:
        errors.append(f"git ls-files failed: {result.stderr.strip()}")
        return

    tracked = set(result.stdout.strip().splitlines())

    # Expand globs against tracked files
    files_to_check: set[Path] = set()
    for pattern in SCAN_GLOBS:
        for match in ROOT.glob(pattern):
            rel = match.relative_to(ROOT)
            if str(rel) in tracked and match.is_file():
                files_to_check.add(match)

    # Exclude this file — it defines SYMLINK_PREFIX as a constant
    self_path = Path(__file__).resolve()
    for fpath in sorted(files_to_check):
        if fpath.resolve() == self_path:
            continue
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            if SYMLINK_PREFIX in line:
                rel = fpath.relative_to(ROOT)
                errors.append(
                    f"{rel}:{lineno}: contains symlink prefix {SYMLINK_PREFIX!r}"
                )


# ---------------------------------------------------------------------------
# Static import targets of sim/tools/gem5/b7_ref.py (m13-testcases-046)
# ---------------------------------------------------------------------------
B7_REF = ROOT / "sim/tools/gem5/b7_ref.py"
B7_REF_MODULES = {
    "fp_spec_arith": ("classify", "encode", "floor_log2", "fma_expect"),
    "fp_spec_minmax": ("expect",),
    "fp_spec_rnd": ("expect",),
}
_B7_LOAD = re.compile(r'_load\("([\w.]+)",\s*ROOT\s*/\s*"([^"]+)"\)')


def check_b7_ref_imports(errors: list[str]) -> None:
    """Every module ``b7_ref`` declares must exist and export its symbols."""
    if not B7_REF.is_file():
        errors.append(f"b7_ref: missing {B7_REF.relative_to(ROOT)}")
        return
    declared = dict(_B7_LOAD.findall(B7_REF.read_text(encoding="utf-8")))
    for name, symbols in B7_REF_MODULES.items():
        rel = declared.get(name)
        if rel is None:
            errors.append(f"b7_ref: no _load() declaration for {name}")
            continue
        path = ROOT / rel
        if not path.is_file():
            errors.append(f"b7_ref: {name} path does not exist: {rel}")
            continue
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            errors.append(f"b7_ref: cannot import {rel}")
            continue
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except Exception as exc:  # noqa: BLE001 -- report, do not crash the gate
            errors.append(f"b7_ref: import of {rel} failed: {exc!r}")
            continue
        missing = [sym for sym in symbols if not hasattr(module, sym)]
        if missing:
            errors.append(f"b7_ref: {rel} is missing {missing}")


# ---------------------------------------------------------------------------
# Residue gate
# ---------------------------------------------------------------------------

# Patterns for unexpected temp/residue files
_RESIDUE_PATTERNS = ["*_tmp*", "*_gate*", "*.orig", "*.rej"]

# Directories that are allowed to contain untracked files
_RESIDUE_WHITELIST = [".tao/tasks", ".work"]


def check_residue(errors: list[str], root: Path | None = None) -> None:
    """Detect unexpected untracked temp files matching residue patterns.

    Uses ``git ls-files --others --exclude-standard`` to find untracked
    files, then matches against ``_RESIDUE_PATTERNS``.  Files under
    whitelisted directories are ignored.
    """
    scan_root = root if root else ROOT
    result = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard"],
        capture_output=True, text=True, cwd=scan_root,
    )
    if result.returncode != 0:
        errors.append(f"git ls-files --others failed: {result.stderr.strip()}")
        return

    untracked = result.stdout.strip().splitlines()
    if not untracked:
        return

    # Build whitelist prefixes relative to scan_root
    whitelist_prefixes = []
    for wdir in _RESIDUE_WHITELIST:
        if root:
            # In --root mode, no .tao/.work whitelist applies
            continue
        whitelist_prefixes.append(wdir + "/")

    for relpath_str in untracked:
        # Check whitelist
        is_whitelisted = False
        for prefix in whitelist_prefixes:
            if relpath_str.startswith(prefix):
                is_whitelisted = True
                break
        if is_whitelisted:
            continue

        # Check against residue patterns
        fname = Path(relpath_str).name
        for pattern in _RESIDUE_PATTERNS:
            # Simple glob-style matching using fnmatch
            import fnmatch
            if fnmatch.fnmatch(fname, pattern) or fnmatch.fnmatch(relpath_str, pattern):
                errors.append(f"residue: unexpected untracked file: {relpath_str}")
                break


def check_uartpty_links(errors: list[str]) -> None:
    """Repository root must not hold ``uartpty<N>`` symlinks.

    The testchipip UART bridge creates ``uartpty<N>`` in its process working
    directory.  A simulation started at the repository root therefore left the
    link in the tree (seen repeatedly); hiding it behind ``.gitignore`` is not
    allowed.  The bridge now honours ``DADAO_UARTPTY_DIR`` (default
    ``${TMPDIR:-/tmp}/dadao-uartpty``), so such a link at the root means a run
    either used an old simulator or deliberately set the directory to ``.``
    there.  Either way it is residue: report it (``iterdir`` also lists a
    dangling symlink).
    """
    try:
        entries = list(ROOT.iterdir())
    except OSError as exc:
        errors.append(f"cannot scan the repository root for uartpty links: {exc}")
        return
    for entry in entries:
        if entry.name.startswith("uartpty"):
            errors.append(
                f"uartpty residue in the repository root: {entry.name} "
                f"(a UART PTY link was written to the cwd; set "
                f"DADAO_UARTPTY_DIR to a directory outside the tree -- "
                f"m19-chipyard-028)"
            )


def _worktree_paths() -> list[Path]:
    result = subprocess.run(["git", "worktree", "list", "--porcelain"],
                            capture_output=True, text=True, cwd=ROOT)
    if result.returncode != 0:
        return []
    return [Path(line.split(" ", 1)[1]) for line in result.stdout.splitlines()
            if line.startswith("worktree ")]


def check_current_worktree_links(errors: list[str]) -> None:
    """ISS-389: refuse to build in a task worktree without the shared links.

    The other-worktree scan above is a *warning* by default because a broken
    tree may belong to another session.  This check is about **the tree make is
    running in**: a task worktree whose ``.work``/``.dadao`` are missing or are
    real directories would start a from-zero build (LLVM ~13 GB) into its own
    tmpfs.  It is wired as a prerequisite of every build/install target.
    """
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        errors.append("not inside a git worktree: "
                      + (result.stderr.strip() or "git rev-parse failed"))
        return
    current = Path(result.stdout.strip()).resolve()
    paths = _worktree_paths()
    if not paths:
        return
    main = paths[0].resolve()
    if current == main:
        return
    for name in (".work", ".dadao"):
        link = current / name
        target = main / name
        if not os.path.lexists(link):
            errors.append(
                f"{link}: missing shared link to the main worktree; fix with: "
                f"ln -s {target} {link} (ISS-389)")
            continue
        if not link.is_symlink():
            errors.append(
                f"{link}: real path, not a symlink; a task tree must not build "
                f"into its own copy -- move it aside and run: ln -s {target} {link} "
                f"(ISS-389)")
            continue
        resolved = Path(os.path.realpath(link))
        if resolved != Path(os.path.realpath(target)):
            errors.append(
                f"{link}: points to {resolved}, expected {target}; fix with: "
                f"ln -sfn {target} {link} (ISS-389)")

def _branch_of(tree: Path) -> str | None:
    """Worktree 的 HEAD 分支短名（detached 返回 None）。"""
    res = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                         capture_output=True, text=True, cwd=tree)
    if res.returncode != 0:
        return None
    name = res.stdout.strip()
    return None if name in ("", "HEAD") else name


def task_is_finished(tree: Path) -> bool:
    """任务 worktree 是否已收尾（`.tao/tasks/**/<branch>.md` 状态 = 已验证）。

    分支名即任务号（`AGENTS.md`「分支—提交—合并」）；找不到任务书或状态
    非「已验证」⇒ 视为在用任务，不判 ERROR（live writer 的 `.work` 由它自己的
    `/complete` 清）。刻意只认「已验证」：这是 `/complete` 必须清干净的状态。
    """
    branch = _branch_of(tree)
    if not branch:
        return False
    patterns = (f".tao/tasks/**/{branch}.md", f".tao/tasks/**/{branch}-*.md",
                f".tao/archive/**/{branch}*.md")
    for pattern in patterns:
        for task in Path(ROOT).glob(pattern):
            try:
                text = task.read_text(encoding="utf-8")
            except OSError:
                continue
            m = re.search(r"^\*\*状态\*\*：\s*(\S+)", text, re.MULTILINE)
            if m and m.group(1) == "已验证":
                return True
    return False


def check_task_worktree_links(errors: list[str], strict: bool = False) -> None:
    """ISS-389: a task worktree must symlink ``.work``/``.dadao`` to the main tree.

    A task worktree that has its **own** ``.work`` starts from an empty build
    tree: ``make check-*`` then rebuilds LLVM (13 GB) into it and fills tmpfs
    (``m12-chipyard-012``).  The mirror image is ``ISS-left-019`` (a worktree
    without the links, or a probe resolving through them, writes into the main
    tree).  ``git worktree list`` is the source of truth; the first entry is the
    main worktree (which legitimately owns the real directories).

    Default is a **warning** (``strict=False``): the listed worktrees may belong
    to another live session and cleaning them is that session's ``/complete``
    step, not a reason to turn L1 red for everyone.  ``--strict-worktrees``
    promotes only **finished** tasks (``状态：已验证`` in
    ``.tao/tasks/**/<branch>.md``) to ERROR — those must have been cleaned by
    ``/complete``; in-flight tasks stay warnings so L1 does not fight a live
    writer (``ISS-m20-057`` / ``ISS-389``).
    """
    result = subprocess.run(["git", "worktree", "list", "--porcelain"],
                            capture_output=True, text=True, cwd=ROOT)
    if result.returncode != 0:
        errors.append(f"git worktree list failed: {result.stderr.strip()}")
        return
    paths = [line.split(" ", 1)[1] for line in result.stdout.splitlines()
             if line.startswith("worktree ")]
    if len(paths) <= 1:
        return
    for raw in paths[1:]:
        tree = Path(raw)
        for name in (".work", ".dadao"):
            link = tree / name
            # lexists: a dangling symlink is still a link (its target may be
            # being created); a real directory/file is the violation.
            if not os.path.lexists(link) or link.is_symlink():
                continue
            message = (f"{tree}: {name} exists but is not a symlink to the main "
                       f"worktree's {name} (a task tree must not build into its "
                       f"own .work -- ISS-389)")
            # Strict only for tasks whose work is done (状态：已验证): a live
            # task's real .work is that session's to clean, not L1's to fail.
            if strict and task_is_finished(tree):
                errors.append(message)
            else:
                print(f"check-dirs: WARN {message}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--residue", action="store_true",
        help="Run residue gate: detect unexpected untracked temp files.",
    )
    parser.add_argument(
        "--root", type=str, default=None,
        help="Override scan root directory (default: repo root). Only used with --residue.",
    )
    parser.add_argument(
        "--strict-worktrees", action="store_true",
        help="task worktrees whose .work/.dadao is not a symlink are ERRORs "
             "(default: warning; the tree may belong to another session)",
    )
    parser.add_argument(
        "--require-current-links", action="store_true",
        help="refuse (rc=1) when the *current* worktree is a task worktree "
             "whose .work/.dadao are not symlinks to the main tree (ISS-389; "
             "used as the build/install prerequisite)",
    )
    args = parser.parse_args()

    errors: list[str] = []

    if args.require_current_links:
        check_current_worktree_links(errors)
    elif args.residue:
        root_override = Path(args.root).resolve() if args.root else None
        if root_override and not root_override.is_dir():
            print(f"ERROR: --root directory does not exist: {root_override}", file=sys.stderr)
            return 1
        check_residue(errors, root_override)
    else:
        check_manifest(errors)
        check_ref_paths(errors)
        check_symlink_prefix(errors)
        check_b7_ref_imports(errors)
        check_uartpty_links(errors)
        check_task_worktree_links(errors, strict=args.strict_worktrees)

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    if args.residue:
        print("check-no-residue: PASS")
    else:
        print("check-dirs: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
