#!/usr/bin/env python3
"""L1 gate: repository-root entries must be git-tracked or runtime-whitelisted
(m20-infra-038).

背景：2026-12-04 一条远端同步脚本把 `mkdir $HOST:$PATH` 当成本地路径执行，
在仓库根落出一个名字含 `:` 的空目录树；git 不跟踪空目录、既有门控也不覆盖
「仓库根这一层」⇒ 无人报错。本门控把仓库根的直接条目钉死：

  R1  仓库根的每个直接条目 ∈「git 跟踪集合 ∪ `manifests/repo-root-allow.toml`」，
      否则 FAIL 并逐条点名；跟踪集合由 `git ls-files -z` 现场派生（不手写）。
  R2  条目名含 `:` 或 `/` ⇒ **无条件 FAIL**（远端 `host:path` 误落的特征），
      即使它出现在白名单里也不例外。
  R3  白名单缺文件 / 缺字段 / 空名 ⇒ **配置错误 rc=2**（不 vacuous PASS）。
  R4  白名单声明但磁盘上不存在的条目 ⇒ 只报告「白名单过期」；`--strict` 时升为
      FAIL（默认非严格，避免别的 worktree/机器缺某个运行期目录就整树红）。
  R5  只报告、不删除：本脚本从不 `rmtree`/`unlink` 任何东西。

审计输出（每次运行都打印）：跟踪顶层集合大小、白名单中**存在**的条目、
白名单中**缺失**的条目、以及被白名单放行的根条目 —— 即 `git ls-files` 与
白名单的差集可现场核对，不靠记忆。

Exit: 0 = PASS, 1 = 条目违规（或 `--strict` 下的白名单过期）, 2 = 配置/环境错误
（白名单缺失、字段非法、git 不可用、`--root` 不存在）。

Usage:
    python3 tools/infra/check_root_entries.py [--root DIR] [--strict] [--self-test]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ALLOW_RELPATH = Path("manifests") / "repo-root-allow.toml"
# `host:path` 误落特征；`/` 在单个目录名里不可能出现，但白名单是人写的，同样拒绝。
_BAD_NAME_CHARS = (":", "/")


class ConfigError(Exception):
    """白名单/环境配置错误 ⇒ rc=2（不是条目违规）。"""


def _tracked_top_entries(root: Path) -> set[str]:
    """由 `git ls-files -z` 现场派生仓库根的跟踪条目名。"""
    res = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True, text=True,
    )
    if res.returncode != 0:
        raise ConfigError(f"git ls-files failed: {res.stderr.strip()}")
    names: set[str] = set()
    for path in res.stdout.split("\0"):
        if path:
            names.add(path.split("/", 1)[0])
    return names


def load_allowlist(path: Path) -> list[tuple[str, str]]:
    """返回 [(name, reason)]；缺文件/结构非法 ⇒ ConfigError。"""
    if not path.is_file():
        raise ConfigError(f"allowlist not found: {path}")
    try:
        with path.open("rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"cannot parse allowlist {path}: {exc}") from exc

    entries = data.get("allow")
    if not isinstance(entries, list):
        raise ConfigError(f"{path}: missing `[[allow]]` entry list")
    parsed: list[tuple[str, str]] = []
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise ConfigError(f"{path}: allow entry #{index} is not a table")
        name = entry.get("name")
        reason = entry.get("reason")
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(f"{path}: allow entry #{index} has no non-empty `name`")
        if not isinstance(reason, str) or not reason.strip():
            raise ConfigError(
                f"{path}: allow entry {name!r} has no `reason` "
                f"(每条白名单都必须解释为什么允许留在仓库根且不被跟踪)"
            )
        parsed.append((name, reason))
    return parsed


def _bad_char(name: str) -> str | None:
    for char in _BAD_NAME_CHARS:
        if char in name:
            return char
    return None


def run_check(root: Path, allow_path: Path, strict: bool = False) -> int:
    """执行门控；返回 0/1/2。只打印，不修改文件系统。"""
    if not root.is_dir():
        print(f"check-root-entries: ERROR root is not a directory: {root}", file=sys.stderr)
        return 2
    try:
        tracked = _tracked_top_entries(root)
        allowed = load_allowlist(allow_path)
    except ConfigError as exc:
        print(f"check-root-entries: ERROR {exc}", file=sys.stderr)
        return 2

    allowed_names = [name for name, _reason in allowed]
    allowed_set = set(allowed_names)
    try:
        present = {entry.name for entry in root.iterdir()}
    except OSError as exc:
        print(f"check-root-entries: ERROR cannot scan {root}: {exc}", file=sys.stderr)
        return 2

    errors: list[str] = []
    warnings: list[str] = []

    # R2: 分隔符无条件 FAIL —— 根条目与白名单两侧都查（白名单不能洗白它）。
    for name in sorted(present):
        char = _bad_char(name)
        if char:
            errors.append(
                f"root entry {name!r} contains {char!r} "
                f"(remote `host:path` leaked into the working tree; m20-infra-038)"
            )
    for name in allowed_names:
        char = _bad_char(name)
        if char:
            errors.append(
                f"allowlist entry {name!r} contains {char!r}; such names are never "
                f"allowed at the repository root (even when whitelisted)"
            )

    # R1: 根条目必须来自跟踪集合 ∪ 白名单。
    for name in sorted(present - tracked - allowed_set):
        errors.append(
            f"untracked root entry {name!r}: not in `git ls-files` and not in "
            f"{ALLOW_RELPATH} (add a `[[allow]]` entry with a reason, or remove "
            f"it; m20-infra-038)"
        )

    # R4: 白名单声明但磁盘上没有 ⇒ 提示过期（默认只报告，--strict 转 FAIL）。
    missing = sorted(allowed_set - present)
    for name in missing:
        message = f"allowlist entry {name!r} is not present at the repository root (stale whitelist?)"
        if strict:
            errors.append(message)
        else:
            warnings.append(message)

    # 审计：白名单与跟踪集合重复的条目（放行不必要）。
    redundant = sorted(allowed_set & tracked)

    # 审计输出。
    print(f"check-root-entries: tracked top-level entries: {len(tracked)}")
    print(f"check-root-entries: allowlisted runtime entries present: "
          f"{', '.join(sorted(allowed_set & present)) or '(none)'}")
    print(f"check-root-entries: allowlisted entries absent: "
          f"{', '.join(missing) or '(none)'}")
    if redundant:
        print(f"check-root-entries: WARN allowlisted but already git-tracked "
              f"(redundant): {', '.join(redundant)}", file=sys.stderr)

    for warning in warnings:
        print(f"check-root-entries: WARN {warning}", file=sys.stderr)
    for error in errors:
        print(f"check-root-entries: ERROR {error}", file=sys.stderr)

    if errors:
        return 1
    print("check-root-entries: PASS")
    return 0


# ---------------------------------------------------------------------------
# --self-test：临时 git 仓库，逐类注入，全部真实可达 FAIL（m20-infra-038）
# ---------------------------------------------------------------------------
def _write_allowlist(path: Path, entries: list[tuple[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = ["schema = 1", ""]
    for name, reason in entries:
        body += ["[[allow]]", f"name = {json.dumps(name)}",
                 f"reason = {json.dumps(reason)}", ""]
    path.write_text("\n".join(body), encoding="utf-8")


def _quiet_check(root: Path, allow: Path, strict: bool = False) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = run_check(root, allow, strict=strict)
    return rc, out.getvalue(), err.getvalue()


def self_test() -> int:
    print("check-root-entries --self-test（基线 PASS + 各类注入可达 FAIL）")
    failures: list[str] = []

    def expect(label: str, got: int, want: int, output: str = "", needle: str = "") -> None:
        ok = got == want and (not needle or needle in output)
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}: rc={got} (want {want})"
              + (f", needle={needle!r}" if needle else ""))
        if not ok:
            failures.append(label)

    with tempfile.TemporaryDirectory(prefix="check-root-entries-") as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        (root / "README.md").write_text("tracked\n", encoding="utf-8")
        allow = root / ALLOW_RELPATH
        base_entries = [
            (".git", "git metadata"),
            (".work", "runtime work area"),
        ]
        _write_allowlist(allow, base_entries)
        subprocess.run(
            ["git", "-C", str(root), "add", "README.md",
             str(ALLOW_RELPATH)],
            check=True,
        )
        (root / ".work").mkdir()

        # 1. 基线：跟踪文件 + 白名单目录 + .git ⇒ PASS
        rc, out, err = _quiet_check(root, allow)
        expect("baseline tracked+whitelisted PASS", rc, 0, out, "PASS")

        # 2. 未跟踪目录 ⇒ FAIL 并点名
        stray = root / "stray-dir"
        stray.mkdir()
        rc, out, err = _quiet_check(root, allow)
        expect("untracked dir FAIL", rc, 1, err, "stray-dir")
        expect("report-only (stray-dir still exists)", int(stray.is_dir()), 1)
        stray.rmdir()

        # 3. 含冒号名字 ⇒ 无条件 FAIL，即使加进白名单也不能洗白
        colon = root / "zzx202:host"
        colon.mkdir()
        _write_allowlist(allow, base_entries + [("zzx202:host", "injected colon entry")])
        rc, out, err = _quiet_check(root, allow)
        expect("colon dir FAIL", rc, 1, err, "zzx202:host")
        expect("colon allowlist entry FAIL", rc, 1, err, "contains ':'")
        colon.rmdir()

        # 4. 白名单目录存在时不误报（.work 基线已覆盖）+ 未跟踪文件同样 FAIL
        (root / "loose.txt").write_text("x", encoding="utf-8")
        rc, out, err = _quiet_check(root, allow)
        expect("untracked file FAIL", rc, 1, err, "loose.txt")
        (root / "loose.txt").unlink()

        # 5. 白名单过期条目：默认 WARN + PASS，--strict 时 FAIL
        _write_allowlist(allow, base_entries + [(".vanished", "stale entry")])
        rc, out, err = _quiet_check(root, allow)
        expect("missing whitelist entry WARN+PASS", rc, 0, err, ".vanished")
        rc, out, err = _quiet_check(root, allow, strict=True)
        expect("missing whitelist entry strict FAIL", rc, 1, err, ".vanished")
        _write_allowlist(allow, base_entries)

        # 6. 白名单文件缺失 ⇒ 配置错误 rc=2（不 vacuous PASS）
        allow.unlink()
        rc, out, err = _quiet_check(root, allow)
        expect("missing allowlist file rc=2", rc, 2, err, "allowlist not found")

        # 7. 白名单缺 reason ⇒ 配置错误 rc=2
        _write_allowlist(allow, [(".git", "")])
        rc, out, err = _quiet_check(root, allow)
        expect("allowlist entry without reason rc=2", rc, 2, err, "no `reason`")

        # 8. 还原后回绿（cp 语义：重写合法白名单 ⇒ 基线 PASS）
        _write_allowlist(allow, base_entries)
        rc, out, err = _quiet_check(root, allow)
        expect("restored baseline PASS", rc, 0, out, "PASS")

    if failures:
        print(f"self-test: FAIL ({len(failures)} case(s): {', '.join(failures)})")
        return 1
    print("self-test: PASS")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=REPO_ROOT,
                        help="repository root to scan (default: this checkout)")
    parser.add_argument("--strict", action="store_true",
                        help="promote 'allowlisted but absent' warnings to FAIL")
    parser.add_argument("--self-test", action="store_true",
                        help="run the built-in injection self-test")
    args = parser.parse_args()

    if args.self_test:
        return self_test()

    root = args.root.resolve()
    allow_path = root / ALLOW_RELPATH
    return run_check(root, allow_path, strict=args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
