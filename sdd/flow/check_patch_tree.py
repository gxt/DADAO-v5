#!/usr/bin/env python3
"""Check a component's tree-shaped patch set against sdd/process/Process-01-组件补丁组织与构建编排.md.

Assertions (all fail-closed), applied to **every** patch set: the component's
own top-level set *and* each [[component.submodule_patch]] set :

  1. every patch contains exactly one ``diff --git`` entry
  2. target paths are globally unique across the patch set
     (this is what enforces "one file, one patch" and "a new file's patch is
     its final state")
  3. ``series`` and the ``patches/`` tree agree in both directions,
     and the series is sorted lexicographically
  4. the whole set applies cleanly to the pinned base commit (checked against a
     temporary index, so the caller's worktree is not touched); skipped with a
     notice when ``.work/source/<name>`` (resp. the submodule worktree) is absent
  5. ``patches/`` is a pure mirror of the upstream tree: every file under it is
     ``<upstream-relative-path>.patch`` (the manifest list lives outside
     ``patches/``, at the set's ``patch_series``)
  6. content consistency: after applying the full patch set to the base commit
     via a scratch index, every affected path's blob must equal the
     corresponding file in ``.work/source/<name>`` (resp. the submodule
     worktree); mismatch means the patches do not reproduce the worktree (e.g.
     hand-edited ``@@`` hunk headers).  As a sub-check, the same converged blob
     of every C/C++/Obj-C/Scala/Java path is scanned (strings and comments
     stripped) for ``{}``/``()``/``[]`` balance and nesting; this catches a
     source tree that was already structurally broken, which cannot be seen
     from the patch text or from "patch == worktree" (``ISS-left-008``).
  7. (E6) ``.work/source/<name>`` worktree is clean (``git status --porcelain``
     is empty)
  8. (E6) HEAD is the pinned base plus the **expected** number of commits
     (``git rev-list --count <base>..HEAD == expected``, ``expected = 1`` for a
     non-empty patch set, ``expected = 0`` for the legal empty first state --
     see the *empty patch set* note below)
  9. (E6) that commit's net diff (``git diff <base> HEAD``, per path with the
     ``index`` line normalized) equals the patch set, path by path
 10. (submodules only) the **component's** HEAD records the submodule HEAD as
     its gitlink -- i.e. the component's single local commit pins the patched
     submodule.  Without this the parent worktree can never be clean (⑦) and
     the submodule commit would be lost on the next checkout.

Assertion 6 compares the *patched index* against the *worktree*; assertion 9
compares the *HEAD commit* against the *patch set*.  Both are needed: 6 catches
patches that do not reproduce the worktree, 9 catches a local commit that does
not correspond to the patch set.

**Output contract（判据只认这两条，`ISS-518`）**：信息行（`<label>: N patch(es)`、
`source worktree absent; skipping …`、`empty patch set; …`、末尾
`N patch set(s), M patches OK`）走 **stdout**；问题行与 `N problem(s)` 汇总走
**stderr**，且 rc 非 0。外部判据（证据脚本）只能取 **rc** 或 `problem(s)` 行，
* *不得**把 stderr/stdout 合并后的总行数当问题数 —— 的
`patch_tree_judge` 曾把「源树缺失、skipping」计为问题而假红。

Empty patch set (legal first state, sdd/process/Process-01)
-------------------------------------------------------
A component may declare ``patch_dir``/``patch_series`` before its first patch
lands (user ruling 2026-11-13).  That first state is accepted only in the exact
shape ``series`` has zero non-comment entries and ``patches/`` holds no
``.patch`` file and at most one ``patches/.gitkeep``; the component itself must
not be ``patchless`` (``manifest_check.py`` keeps that pair mutually exclusive).
For such a set the E1 expectation is ``base+0`` (nothing is applied, so the
pinned base *is* the converged state), the ``.gitkeep`` is the sole exception
to assertion ⑤, and assertions ④/⑥ are skipped because there is nothing to
apply or compare.  Everything else is unchanged: as soon as the series has one
entry the expectation is ``base+1`` and ``.gitkeep`` becomes a failure.

Submodule sets are checked in the *submodule* repository (own base from the
component's ``[submodules]``), which is why assertion 4 works there: the
submodule index is an ordinary tree (the component's index would only carry a
gitlink, and ``git apply --cached`` on a gitlink path fails with "does not
exist in index").  The gitlink update lives only in the parent commit
(assertion 10).

``--source-state`` (E7) exposes assertions 7 and 8 plus the content comparison
of assertion 6 as a module self-check to be run before and after touching a
component: it prints HEAD / commit count / cleanliness and exits non-zero unless
the E1 invariant holds **and** the patch set, applied to the base in a scratch
index, reproduces the source worktree path by path.  State alone is not enough:
a clean ``base+1`` tree that is missing part of the master patch set used to
pass , so the content verdict is now part of E7. It takes an
optional component name (``--source-state <component>``) so a
merge replay can check just the component it touched.  ``DADAO_SOURCE_ROOT``
overrides the source root (private-tree checks); without it the root is exactly
``<work_root>/source``.  ``--self-test`` runs the built-in balance /
imbalance cases of the structural check and the rename export/consistency
cases (positive and negative, each with a reachable failure) and exits 0 iff
every case matches its expectation; it is not part of ``_locked-check``.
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
DIFF_GIT = re.compile(r"^diff --git a/(.+?) b/(.+)$")
#: ``@@ -<start>[,<count>] +<start>[,<count>] @@``; group 1/2 = the counts
#: (absent count means 1, RFC 19).
HUNK_HEADER = re.compile(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")
#: String/char literals and comments: their braces are not code structure, so
#: they are removed before any brace/paren/bracket count (ISS-left-008).
#: Order matters: raw strings and blocked comments must be consumed before the
#: plain quote/line-comment alternatives can see their delimiters.
_STRING_OR_COMMENT = re.compile(
    r'R"(?P<raw_delim>[^()\\\s]{0,16})\(.*?\)(?P=raw_delim)"'  # C++ raw string
    r'|"""(?:\\.|[\s\S])*?"""'                                 # Python/Scala/Java text block
    r'|"(?:\\.|[^"\\\n])*"'
    r"|'(?:\\.|[^'\\\n])*'"
    r'|//[^\n]*'
    r'|/\*.*?\*/',                                              # C-style block comment
    re.S,
)
#: Source extensions whose converged blob gets the cheap structural check.
STRUCTURE_SUFFIXES = frozenset({
    ".c", ".cc", ".cpp", ".cxx", ".c++",
    ".h", ".hh", ".hpp", ".hxx", ".h++", ".inc",
    ".m", ".mm",
    ".scala", ".java",
})
_BRACKETS = re.compile(r"[{}()\[\]]")
BRACKET_PAIRS = {")": "(", "]": "[", "}": "{"}
BRACKET_NAMES = {"{": "braces", "(": "parens", "[": "brackets"}

# Same normalization as sdd/flow/make_patch.py::_normalize_index.
INDEX_LINE = re.compile(r"^index [0-9a-f]+\.\.[0-9a-f]+.*$", re.MULTILINE)


def load_manifest() -> dict:
    """组件表 + 工作区根（`manifest_data` 合并所有一级清单）。"""
    return {"component": list(manifest_data.load_components(ROOT).values()),
            "work_root": manifest_data.load_work_root(ROOT)}


def source_root(manifest: dict) -> Path:
    """Shared root (``<work_root>/source``) or the ``DADAO_SOURCE_ROOT`` override.

    The override lets a private tree be checked with the same assertions as the
    shared one (relative values resolve against the repository root).  With no
    override the resolved path is byte-for-byte the pre- one.
    """
    override = os.environ.get("DADAO_SOURCE_ROOT")
    if override:
        path = Path(override)
        return path if path.is_absolute() else ROOT / path
    return ROOT / manifest.get("work_root", ".work") / "source"


def series_entries(series_path: Path) -> list[str]:
    return [
        line.strip()
        for line in series_path.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def patch_targets(patch: Path) -> tuple[int, list[str]]:
    """Return (number of diff --git entries, target paths)."""
    entries = 0
    targets: list[str] = []
    for line in patch.read_text(encoding="utf-8", errors="replace").splitlines():
        match = DIFF_GIT.match(line)
        if match:
            entries += 1
            targets.append(match.group(2))
    return entries, targets


def normalize_index(text: str) -> str:
    """Strip ``index`` lines so ``core.abbrev`` differences do not cause noise."""
    return INDEX_LINE.sub("", text)


def patch_integrity(patch: Path) -> list[str]:
    """Cheap structural self-check of one patch file (ISS-left-008).

    ``check-patch-tree`` proves "patch tree == source worktree"; it says nothing
    about the *patch* being well formed, so a source tree missing a closing line
    is exported faithfully and every assertion stays green (:
    ``} // namespace gem5`` was missing, brace count 544:543, rc=0).  Three
    checks, each derivable from the patch text alone (no source tree needed):

    * the file ends with a newline (a truncated write is the "missing tail" case);
    * every ``@@`` hunk's ``-``/``+`` line counts match the header (a dropped
      last line changes the count -- this is what catches a truncated hunk);
    * for a *new* file, the added C/C++ text has balanced braces/parens (the
      legal first state of a file cannot be half a definition).

    Returns the problem strings (empty = OK).
    """
    problems: list[str] = []
    try:
        raw = patch.read_bytes()
        text = raw.decode("utf-8", errors="replace")
    except OSError as exc:
        return [f"cannot read {patch}: {exc}"]
    if not raw.endswith(b"\n"):
        problems.append(f"{patch.name}: file does not end with a newline "
                        "(truncated write?)")

    lines = text.splitlines()
    i = 0
    new_file = False
    while i < len(lines):
        line = lines[i]
        if line.startswith("new file mode"):
            new_file = True
        match = HUNK_HEADER.match(line)
        if not match:
            i += 1
            continue
        old_n = int(match.group(1)) if match.group(1) else 1
        new_n = int(match.group(2)) if match.group(2) else 1
        i += 1
        body: list[str] = []
        while i < len(lines) and not lines[i].startswith("@@") \
                and not lines[i].startswith("diff --git"):
            body.append(lines[i])
            i += 1
        old_seen = sum(1 for b in body if b[:1] in (" ", "-"))
        new_seen = sum(1 for b in body if b[:1] in (" ", "+"))
        if old_seen != old_n or new_seen != new_n:
            problems.append(
                f"{patch.name}: hunk @@ -{old_n} +{new_n} @@ has "
                f"{old_seen}/{new_seen} lines (expected {old_n}/{new_n}) "
                "-- truncated or hand-edited hunk")

    if new_file:
        added = [line[1:] for line in lines
                 if line.startswith("+") and not line.startswith("+++")]
        body = "\n".join(added).replace("\\ No newline at end of file", "")
        # Strings, char literals and line comments may carry unbalanced braces
        # (`printf("{")`); they are not code structure, so drop them first.
        code = _STRING_OR_COMMENT.sub("", body)
        opens, closes = code.count("{"), code.count("}")
        if opens != closes:
            problems.append(
                f"{patch.name}: new-file patch has unbalanced braces "
                f"({opens}:{closes}) -- a truncated definition?")
    return problems


def code_structure_problems(path: str, content: str) -> list[str]:
    """Cheap structure self-check of one *converged* source file (ISS-left-008).

    ``content`` is the blob from the patch set's scratch index (not one patch's
    text and not the worktree), so this catches a source tree that was already
    broken when the patch was exported (: a missing
    ``} // namespace gem5``).  Strings, char literals, raw strings and
    ``//``/``/* */`` comments are removed first; then

    * each of ``{}``/``()``/``[]`` must have equal open/close counts, and
    * the brackets must nest (a close must match the innermost open; nothing may
      be left unclosed at EOF) -- a single stack pass, no parsing.

    Returns problem strings (empty = OK); each names ``path`` and the counts.
    """
    code = _STRING_OR_COMMENT.sub("", content)
    problems: list[str] = []
    for opener, closer in (("{", "}"), ("(", ")"), ("[", "]")):
        opens, closes = code.count(opener), code.count(closer)
        if opens != closes:
            problems.append(
                f"{path}: unbalanced {BRACKET_NAMES[opener]} ({opens}:{closes})"
            )
    if problems:
        return problems

    stack: list[tuple[str, int]] = []
    for match in _BRACKETS.finditer(code):
        char = match.group()
        if char in BRACKET_NAMES:
            stack.append((char, match.start()))
        elif stack and stack[-1][0] == BRACKET_PAIRS[char]:
            stack.pop()
        else:
            problems.append(
                f"{path}: mis-nested {BRACKET_NAMES[BRACKET_PAIRS[char]]} "
                f"close at char {match.start()}"
            )
            return problems
    if stack:
        opener, offset = stack[-1]
        problems.append(
            f"{path}: {len(stack)} unclosed {BRACKET_NAMES[opener]}; "
            f"last {opener} at char {offset}"
        )
    return problems


def structure_skip_notice(label: str, path: str) -> None:
    print(
        f"check-patch-tree: {label}: structure check skipped for {path} "
        "(unknown extension)"
    )


def git(*args: str, cwd: Path, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
        env=env,
    )


def source_state(source: Path, base: str) -> tuple[bool, int, str]:
    """Return ``(clean, commit_count, porcelain)`` for *source* against *base*.

    This is the shared E1/E7 primitive: assertions ⑦ and ⑧ and the
    ``--source-state`` self-check all read their verdict from here.
    """
    porcelain = git("status", "--porcelain", cwd=source).stdout
    clean = not porcelain.strip()
    count = git("rev-list", "--count", f"{base}..HEAD", cwd=source, check=False)
    count_value = int(count.stdout.strip() or "0") if count.returncode == 0 else -1
    return clean, count_value, porcelain


def expected_commit_count(entries: list[str]) -> int:
    """E1 expected ``base..HEAD`` commit count for one patch set.

    Single criterion for assertions ⑦⑧⑨ and ``--source-state`` (sdd/process/Process-01
    ): a non-empty patch set always converges to base+1; the legal empty
    first state applies nothing, so its pinned base *is* the converged state
    (``base+0``).  Do not grow a second rule next to this one.
    """
    return 1 if entries else 0


def expected_series_commits(series_rel: str | None) -> int:
    """E1 expected commit count, read from a manifest-declared *series path*.

    ``None`` (component without its own top-level set) ⇒ 1: only the commit
    that records the submodule gitlinks (assertion ⑩) is expected.  A *missing*
    series file is **not** the legal empty state ⇒ 1 (fail-closed;
    ``check_patch_set`` reports the missing file separately).
    """
    if not series_rel:
        return 1
    series = ROOT / series_rel
    if not series.is_file():
        return 1
    return expected_commit_count(series_entries(series))


def check_source_invariant(
    label: str, base: str, errors: list[str], source: Path, expected: int = 1
) -> None:
    """Assertions ⑦ (clean) and ⑧ (base + *expected* commits)."""
    clean, count, porcelain = source_state(source, base)
    if not clean:
        errors.append(
            f"{label}: assertion ⑦: worktree is not clean (git status --porcelain):\n{porcelain.rstrip()}"
        )
    if count != expected:
        errors.append(
            f"{label}: assertion ⑧: HEAD is base+{count} (expected base+{expected})"
        )


def check_commit_matches_patches(
    label: str,
    base: str,
    entries: list[str],
    patches_dir: Path,
    errors: list[str],
    source: Path,
    skip_paths: frozenset[str] = frozenset(),
) -> None:
    """Assertion ⑨: ``git diff <base> HEAD`` equals the patch set, per path.

    *skip_paths* are paths the component commit is *expected* to change without
    a patch: the submodule gitlinks recorded in assertion ⑩.
    """
    if source_state(source, base)[1] != expected_commit_count(entries):
        # ⑧ already reported the wrong count; a net diff comparison is only
        # meaningful at the expected commit count.
        return
    # Rename detection would report only the new path and hide the deletion;
    # the tree-shaped patch set represents a rename as delete + create.
    commit_paths = set(
        git("diff", "--no-renames", "--name-only", base, "HEAD", cwd=source).stdout.splitlines()
    ) - set(skip_paths)
    patch_paths = {entry[: -len(".patch")] for entry in entries}
    for extra in sorted(commit_paths - patch_paths):
        errors.append(
            f"{label}: assertion ⑨: {extra} changed by HEAD but absent from the patch set"
        )
    for missing in sorted(patch_paths - commit_paths):
        errors.append(
            f"{label}: assertion ⑨: {missing} in the patch set but not changed by HEAD"
        )
    for entry in entries:
        rel = entry[: -len(".patch")]
        if rel not in commit_paths:
            continue
        patch_text = normalize_index((patches_dir / entry).read_text(encoding="utf-8", errors="replace"))
        head_text = normalize_index(
            git("diff", "--no-renames", base, "HEAD", "--", rel, cwd=source).stdout
        )
        if patch_text != head_text:
            errors.append(
                f"{label}: assertion ⑨: {rel}: HEAD diff differs from {entry} "
                "(local commit does not match the patch set)"
            )


def check_submodule_pin(
    label: str,
    component_source: Path,
    sub_path: str,
    errors: list[str],
) -> None:
    """Assertion ⑩: the component commit records the submodule HEAD as gitlink."""
    if not (component_source / ".git").exists():
        return  # the caller already reported the missing component worktree
    recorded = git("rev-parse", f"HEAD:{sub_path}", cwd=component_source, check=False)
    if recorded.returncode != 0:
        errors.append(
            f"{label}: assertion ⑩: HEAD does not record a gitlink for {sub_path}"
        )
        return
    sub_source = component_source / sub_path
    if not (sub_source / ".git").exists():
        # A missing/uninitialised submodule worktree cannot be compared with the
        # gitlink: report it instead of letting `git -C` raise
        # CalledProcessError (fail-closed either way, but readable).
        errors.append(
            f"{label}: assertion ⑩: submodule worktree {sub_path} is absent "
            "(cannot compare with the recorded gitlink; run make fetch)"
        )
        return
    sub_head = git("rev-parse", "HEAD", cwd=sub_source).stdout.strip()
    if recorded.stdout.strip() != sub_head:
        errors.append(
            f"{label}: assertion ⑩: HEAD records {recorded.stdout.strip()[:12]} for "
            f"{sub_path} but the submodule HEAD is {sub_head[:12]} "
            "(component commit does not pin the patched submodule)"
        )


def content_consistency_problems(
    label: str,
    entries: list[str],
    patches_dir: Path,
    source: Path,
    base: str,
    *,
    structure: bool,
) -> list[str]:
    """Assertions ④ (applies cleanly) and ⑥ (content) against *base*.

    Applies the whole patch set to *base* in a scratch index (``GIT_INDEX_FILE``
    in a temporary directory, so the caller's worktree/index is untouched), then
    compares every affected path's blob with the file in *source*.  With
    *structure* the converged C/C++/… blob is also checked for bracket balance
    (ISS-left-008); ``--source-state`` passes ``False`` to stay a pure content
    check without per-file notices.

    Returns the problem strings (empty = OK); shared by ``check_patch_set``
    (assertions ④/⑥) and --source-state (E7), .
    """
    problems: list[str] = []
    with tempfile.TemporaryDirectory() as scratch:
        env = dict(os.environ)
        env["GIT_INDEX_FILE"] = str(Path(scratch) / "index")
        subprocess.run(
            ["git", "-C", str(source), "read-tree", base],
            env=env, check=True, capture_output=True,
        )
        args = ["git", "-C", str(source), "apply", "--cached", "--check"]
        args += [str(patches_dir / item) for item in entries]
        result = subprocess.run(args, env=env, capture_output=True, text=True)
        if result.returncode != 0:
            problems.append(
                f"assertion ④: patch set does not apply cleanly to base "
                f"{base[:12]}: {result.stderr.strip()}"
            )
            return problems  # skip ⑥ if patches don't apply

        # Re-apply with --cached (not just --check) to actually populate the index.
        subprocess.run(
            ["git", "-C", str(source), "read-tree", base],
            env=env, check=True, capture_output=True,
        )
        apply_args = ["git", "-C", str(source), "apply", "--cached"]
        apply_args += [str(patches_dir / item) for item in entries]
        apply_result = subprocess.run(
            apply_args, env=env, capture_output=True, text=True
        )
        if apply_result.returncode != 0:
            # Should not happen since --check passed above, but be defensive.
            problems.append(
                f"assertion ⑥: scratch apply failed: {apply_result.stderr.strip()}"
            )
            return problems

        affected_paths: list[str] = []
        for item in entries:
            patch = patches_dir / item
            if not patch.is_file():
                continue
            _count, targets = patch_targets(patch)
            affected_paths.extend(targets)

        # One `ls-files` + one `cat-file --batch` for the whole set: spawning
        # `cat-file` per path made the content check ~10 s on 12 sets
        # , so the blobs are fetched in a single process.
        listed = subprocess.run(
            ["git", "-C", str(source), "ls-files", "-s", "-z", "--", *affected_paths],
            env=env, capture_output=True,
        )
        blob_oids: dict[str, str] = {}
        for record in listed.stdout.split(b"\0"):
            if not record:
                continue
            meta, _, raw_path = record.partition(b"\t")
            fields = meta.split()
            if len(fields) == 3:
                blob_oids[raw_path.decode("utf-8", errors="surrogateescape")] = \
                    fields[1].decode("ascii")
        oids = sorted(set(blob_oids.values()))
        blobs: dict[str, bytes] = {}
        if oids:
            batch = subprocess.run(
                ["git", "-C", str(source), "cat-file", "--batch"],
                env=env,
                input="".join(f"{oid}\n" for oid in oids).encode("ascii"),
                capture_output=True,
            )
            data, pos = batch.stdout, 0
            for _oid in oids:
                newline = data.index(b"\n", pos)
                fields = data[pos:newline].split()
                pos = newline + 1
                if len(fields) != 3:
                    continue  # "<oid> missing"
                size = int(fields[2])
                blobs[fields[0].decode("ascii")] = data[pos:pos + size]
                pos += size + 1  # blob payload + trailing newline

        for target_path in affected_paths:
            work_file = source / target_path
            oid = blob_oids.get(target_path)
            if oid is None:
                problems.append(
                    f"assertion ⑥: cannot read :{target_path} from scratch index"
                )
                continue
            if not work_file.exists():
                problems.append(
                    f"assertion ⑥: {target_path} exists in patched index "
                    f"but missing from the source worktree"
                )
                continue
            idx_content = blobs[oid].decode("utf-8", errors="replace")
            if structure:
                if Path(target_path).suffix in STRUCTURE_SUFFIXES:
                    for problem in code_structure_problems(target_path, idx_content):
                        problems.append(f"assertion ⑥: {problem}")
                else:
                    structure_skip_notice(label, target_path)
            work_content = work_file.read_text(encoding="utf-8", errors="replace")
            if idx_content != work_content:
                problems.append(
                    f"assertion ⑥: {target_path}: patched-index blob "
                    f"differs from the source worktree (patch does not reproduce worktree)"
                )
    return problems


def check_patch_set(
    label: str,
    series_path: Path,
    patches_dir: Path,
    source: Path,
    base: str,
    errors: list[str],
    skip_paths: frozenset[str] = frozenset(),
) -> None:
    """All assertions for one patch set (top-level or one submodule's).

    *label* is ``<component>`` or ``<component>:<submodule path>``.  *base* is
    the component's pinned commit or the submodule's pinned commit.
    """
    if not series_path.exists():
        errors.append(f"{label}: missing series {series_path.relative_to(ROOT)}")
        return

    entries = series_entries(series_path)
    empty_set = not entries
    # An empty patch set is a *legal first state* (sdd/process/Process-01 , user
    # ruling 2026-11-13): the component is already a patched one, its first
    # patch has simply not landed yet.  Only this exact shape is accepted --
    # zero series entries, no `.patch` file, at most one `patches/.gitkeep`.
    # A stray patch (assertion ③ below), a `.gitkeep` next to a non-empty
    # series (assertion ⑤ below) and `patchless` (manifest_check.py) still fail.
    print(f"check-patch-tree: {label}: {len(entries)} patch(es)")
    if entries != sorted(entries):
        errors.append(f"{label}: series is not sorted lexicographically")

    # assertion 3 (forward): every listed patch exists, and no extra files.
    listed = set()
    for item in entries:
        patch = patches_dir / item
        if not patch.is_file():
            errors.append(f"{label}: series lists missing patch {item}")
            continue
        listed.add(patch.resolve())
    on_disk = {p.resolve() for p in patches_dir.rglob("*.patch")}
    for extra in sorted(on_disk - listed):
        errors.append(f"{label}: patch not listed in series: {extra.relative_to(ROOT)}")

    # assertion 5: patches/ is a pure mirror -- every file is `<upstream>.patch`.
    # Sole exception (sdd/process/Process-01): `patches/.gitkeep` keeps an *empty*
    # patch set tracked by git; it is legal only while the series has no entry.
    for path in sorted(patches_dir.rglob("*")):
        if not path.is_file() or path.name.endswith(".patch"):
            continue
        if empty_set and path.name == ".gitkeep" and path.parent == patches_dir:
            continue
        errors.append(
            f"{label}: non-patch file under patches/: {path.relative_to(ROOT)}"
        )

    # assertions 1 & 2.
    seen: dict[str, str] = {}
    for item in entries:
        patch = patches_dir / item
        if not patch.is_file():
            continue
        count, targets = patch_targets(patch)
        if count != 1:
            errors.append(
                f"{label}: {item} contains {count} diff --git entries (expected exactly 1)"
            )
        for target in targets:
            if target in seen:
                errors.append(
                    f"{label}: target path {target} touched by both {seen[target]} and {item}"
                )
            else:
                seen[target] = item
        # ISS-left-008: the patch must also be *well formed*; "patch == worktree"
        # says nothing about a source tree whose tail was already broken.
        for problem in patch_integrity(patch):
            errors.append(f"{label}: patch integrity: {problem}")
        expected_name = f"{targets[0]}.patch" if count == 1 else None
        if expected_name is not None and item != expected_name:
            errors.append(
                f"{label}: {item} does not match its target path (expected {expected_name})"
            )

    if not (source / ".git").exists():
        print(
            f"check-patch-tree: {label}: source worktree absent; "
            "skipping apply check and assertions ⑦⑧⑨"
        )
        return

    # assertions 7, 8, 9 (E6): HEAD/worktree state vs the patch set.
    expected = expected_commit_count(entries)
    check_source_invariant(label, base, errors, source, expected)
    check_commit_matches_patches(
        label, base, entries, patches_dir, errors, source, skip_paths
    )

    if empty_set:
        # Nothing to apply: ④ and ⑥ are vacuously satisfied at base+0, which
        # ⑦⑧⑨ have just asserted (clean worktree, no commit, empty net diff).
        print(f"check-patch-tree: {label}: empty patch set; assertions ④⑥ skipped")
        return

    # assertions 4 & 6: apply to the pinned base and compare content
    # (shared with --source-state).
    for problem in content_consistency_problems(
        label, entries, patches_dir, source, base, structure=True
    ):
        errors.append(f"{label}: {problem}")


def check_component(name: str, component: dict, errors: list[str], root: Path) -> int:
    """Check one component: its own patch set plus its submodule patch sets.

    Returns the number of patch sets whose series was found (for the summary).
    """
    source = root / name
    submodule_sets = submodule_patches.patch_sets(component)
    gitlink_paths = frozenset(entry["path"] for entry in submodule_sets)
    sets = 0

    if component.get("patch_series"):
        check_patch_set(
            name,
            ROOT / component["patch_series"],
            ROOT / component["patch_dir"],
            source,
            component["commit"],
            errors,
            skip_paths=gitlink_paths,
        )
        sets += 1
    elif not submodule_sets:
        errors.append(
            f"{name}: neither patch_series nor submodule_patch is declared"
        )

    for entry in submodule_sets:
        sub_path = entry["path"]
        label = f"{name}:{sub_path}"
        base = submodule_patches.base_commit(component, sub_path)
        check_patch_set(
            label,
            ROOT / entry["patch_series"],
            ROOT / entry["patch_dir"],
            submodule_patches.worktree(source, sub_path),
            base,
            errors,
        )
        check_submodule_pin(label, source, sub_path, errors)
        sets += 1
    return sets


def patch_count(component: dict) -> int:
    """Number of patches in every set of *component* (top level + submodules)."""
    series = [component["patch_series"]] if component.get("patch_series") else []
    series += [entry["patch_series"] for entry in submodule_patches.patch_sets(component)]
    total = 0
    for rel in series:
        path = ROOT / rel
        if path.exists():
            total += len(series_entries(path))
    return total


def source_state_verdict(
    label: str, source: Path, base: str, series_rel: str | None, patch_dir: str | None
) -> tuple[bool, int, bool, str, list[str], str]:
    """E1 + content verdict for one patch set .

    Returns ``(clean, count, expected, head, content_problems, porcelain)``.  Content is
    only compared when the state already holds (clean + ``base+expected``);
    the comparison is assertion ⑥'s scratch-index check with the structural
    scan disabled, so ``--source-state`` stays a pure content check.
    """
    clean, count, porcelain = source_state(source, base)
    expected = expected_series_commits(series_rel)
    head = git("rev-parse", "HEAD", cwd=source).stdout.strip()
    problems: list[str] = []
    if clean and count == expected and series_rel:
        series_path = ROOT / series_rel
        if not series_path.is_file():
            problems.append(f"assertion ⑥: missing series {series_rel}")
        else:
            entries = series_entries(series_path)
            if entries:
                problems = content_consistency_problems(
                    label, entries, ROOT / patch_dir, source, base, structure=False
                )
    return clean, count, expected, head, problems, porcelain


def report_source_state(
    label: str, source: Path, base: str, series_rel: str | None, patch_dir: str | None
) -> bool:
    """Print one ``--source-state`` verdict (state + content); return True if OK."""
    clean, count, expected, head, problems, porcelain = source_state_verdict(
        label, source, base, series_rel, patch_dir
    )
    ok = clean and count == expected and not problems
    print(
        f"check-patch-tree --source-state: {label}: {'OK' if ok else 'FAIL'} "
        f"HEAD={head[:12]} count={count} clean={clean} expected={expected} "
        f"content={'OK' if not problems else 'FAIL'}"
    )
    if not clean:
        print(f"check-patch-tree --source-state: {label}: dirty paths:")
        for line in porcelain.rstrip().splitlines():
            print(f"  {line}")
    for problem in problems:
        print(f"check-patch-tree --source-state: {label}: {problem}", file=sys.stderr)
    return ok


def run_source_state(enabled: list[dict], root: Path) -> int:
    """E7: report the E1 invariant (clean + base+expected + **content**) per component.

    : clean + count alone let a base+1 tree that lacks part of the
    master patch set pass (ics160 qemu: 66 vs 72 files), so the content check is
    now part of the verdict.  Problems are named on stderr; rc is non-zero.
    """
    failed = False
    for component in enabled:
        name = component["name"]
        if component.get("patchless"):
            # Reference-only component (ADR-0024 D1): no patch set, so the
            # "base + expected commits" E1 invariant does not apply.
            print(f"check-patch-tree --source-state: {name}: patchless; skipped")
            continue
        source = root / name
        if not (source / ".git").exists():
            print(f"check-patch-tree --source-state: {name}: source worktree absent; skipped")
            continue
        if not report_source_state(
            name,
            source,
            component["commit"],
            component.get("patch_series"),
            component.get("patch_dir"),
        ):
            failed = True
        for entry in submodule_patches.patch_sets(component):
            sub_path = entry["path"]
            label = f"{name}:{sub_path}"
            sub_source = submodule_patches.worktree(source, sub_path)
            base = submodule_patches.base_commit(component, sub_path)
            if not (sub_source / ".git").exists():
                print(
                    f"check-patch-tree --source-state: {label}: submodule worktree "
                    "absent; skipped"
                )
                continue
            if not report_source_state(
                label, sub_source, base, entry["patch_series"], entry["patch_dir"]
            ):
                failed = True
    return 1 if failed else 0


def rename_self_test() -> int:
    """Rename cases: check_commit_matches_patches sees delete + create paths."""
    print("check-patch-tree --self-test: rename consistency cases")
    ok = True
    with tempfile.TemporaryDirectory(prefix="patch-tree-rename-") as td:
        base_dir = Path(td)
        source = base_dir / "source"
        source.mkdir()

        def git_run(*args: str) -> str:
            return subprocess.run(
                ["git", "-C", str(source), "-c", "user.name=t",
                 "-c", "user.email=t@example.invalid", *args],
                check=True, capture_output=True, text=True,
            ).stdout

        git_run("init", "-q")
        git_run("symbolic-ref", "HEAD", "refs/heads/master")
        (source / "old.txt").write_text("line1\nline2\nline3\n", encoding="utf-8")
        git_run("add", "old.txt")
        git_run("commit", "-q", "-m", "base")
        base = git_run("rev-parse", "HEAD").strip()
        git_run("mv", "old.txt", "new.txt")
        (source / "new.txt").write_text("line1\nline2\nline3\nline4\n", encoding="utf-8")
        git_run("add", "new.txt")
        git_run("commit", "-q", "-m", "rename")

        paths = git_run(
            "diff", "--no-renames", "--name-only", base, "HEAD"
        ).splitlines()
        patches_dir = base_dir / "patches-ok"
        patches_dir.mkdir()
        entries = []
        for rel in sorted(paths):
            body = git_run("diff", "--no-renames", base, "HEAD", "--", rel)
            (patches_dir / f"{rel}.patch").write_text(body, encoding="utf-8")
            entries.append(f"{rel}.patch")
        errors: list[str] = []
        check_commit_matches_patches(
            "selftest", base, sorted(entries), patches_dir, errors, source
        )
        good = not errors and "old.txt.patch" in entries
        ok &= good
        print(f"  {'PASS' if good else 'FAIL'}  rename delete+create set accepted "
              f"(entries={sorted(entries)}, errors={errors})")

        # A rename-only set misses the old path and must be reported.
        patches_bad = base_dir / "patches-bad"
        patches_bad.mkdir()
        rename_body = git_run("diff", base, "HEAD")
        (patches_bad / "new.txt.patch").write_text(rename_body, encoding="utf-8")
        bad_errors: list[str] = []
        check_commit_matches_patches(
            "selftest", base, ["new.txt.patch"], patches_bad, bad_errors, source
        )
        good = any("old.txt" in e for e in bad_errors)
        ok &= good
        print(f"  {'PASS' if good else 'FAIL'}  rename-only set reported as missing "
              f"old path (errors={bad_errors})")
    return 0 if ok else 1


def run_self_test() -> int:
    """Built-in positive/negative cases for :func:`code_structure_problems`.

    Every negative case must produce a problem naming the file; every positive
    case must stay silent.  Each case is a distinct input, so a checker that
    always returns ``[]`` (or always fails) cannot pass all of them.
    """
    cases = [
        ("balanced-cpp", "selftest.cc",
         "namespace n {\nint f(int x) { return g(x, 1); }\n}\n", None),
        ("balanced-scala", "selftest.scala",
         'object A { def f(x: Int) = List(x) /* no braces here */ }\n', None),
        ("balanced-java", "selftest.java",
         "@Override\npublic void f() { if (x) { y(); } } // }\n", None),
        ("balanced-objc", "selftest.m",
         '@implementation A\n- (void)f { call(@"x"); }\n@end\n', None),
        ("string-and-char", "selftest.cc",
         'const char *s = "} ) ]"; char c = \'(\';\nint f() { return 0; }\n', None),
        ("raw-string", "selftest.cc",
         'auto s = R"({[)"; int f() { return 0; }\n', None),
        ("block-comment", "selftest.cc",
         "/* { ( [ */\nint f() { return 0; }\n", None),
        ("scala-text-block", "selftest.scala",
         'val s = """{ ( ["""\ndef f = 1\n', None),
        ("missing-close-brace", "selftest.cc",
         "namespace n {\nint f() { return 0; }\n", ["selftest.cc", "unbalanced braces"]),
        ("reversed-braces", "selftest.cc", "}{", ["selftest.cc", "mis-nested"]),
        ("extra-paren", "selftest.cc",
         "int f() { return g(1)); }\n", ["selftest.cc", "unbalanced parens"]),
        ("unclosed-bracket", "selftest.scala",
         "val a = Array[Int](1)\nval b = a[0\n", ["selftest.scala", "unbalanced brackets"]),
        ("truncated-definition", "selftest.java",
         "class A {\n  void f() {\n", ["selftest.java", "unbalanced braces"]),
    ]
    failed = 0
    for name, path, content, expected in cases:
        problems = code_structure_problems(path, content)
        if expected is None:
            ok = not problems
            detail = "no problem" if ok else f"unexpected: {problems[0]}"
        else:
            ok = bool(problems) and all(fragment in problems[0] for fragment in expected)
            detail = problems[0] if problems else "no problem (expected a failure)"
        print(f"check-patch-tree --self-test: {name}: {'PASS' if ok else 'FAIL'} ({detail})")
        if not ok:
            failed += 1
    print(
        f"check-patch-tree --self-test: {len(cases) - failed}/{len(cases)} "
        "case(s) as expected"
    )
    rename_rc = rename_self_test()
    print("check-patch-tree --self-test: " +
          ("PASS" if (failed == 0 and rename_rc == 0) else "FAIL"))
    return 1 if failed or rename_rc else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check component patch sets against sdd/process/Process-01."
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--source-state",
        nargs="?",
        const="",
        default=None,
        metavar="COMPONENT",
        help="only report the E1 invariant (clean + base+expected + content) "
             "for each component; with COMPONENT, only that component (and its "
             "submodules)",
    )
    modes.add_argument(
        "--self-test",
        action="store_true",
        help="run only the built-in structural-check cases (balanced and broken)",
    )
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    manifest = load_manifest()
    enabled = [c for c in manifest.get("component", []) if c.get("enabled")]
    if not enabled:
        print("check-patch-tree: no components enabled")
        return 0

    root = source_root(manifest)
    if args.source_state is not None:
        selected = enabled
        if args.source_state:
            selected = [c for c in enabled if c["name"] == args.source_state]
            if not selected:
                parser.error(
                    f"unknown or disabled component {args.source_state!r} for "
                    "--source-state"
                )
        return run_source_state(selected, root)

    errors: list[str] = []
    total = 0
    sets = 0
    for component in enabled:
        if component.get("patchless"):
            # Reference-only component (ADR-0024 D1): explicitly carries no v5
            # patch set, so there is no patch tree to inspect. The manifest gate
            # (manifest_check.py) rejects declaring patch_dir/patch_series here.
            continue
        total += patch_count(component)
        sets += check_component(component["name"], component, errors, root)

    for error in errors:
        print(f"check-patch-tree: {error}", file=sys.stderr)
    if errors:
        print(f"check-patch-tree: {len(errors)} problem(s)", file=sys.stderr)
        return 1
    print(f"check-patch-tree: {sets} patch set(s), {total} patches OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
