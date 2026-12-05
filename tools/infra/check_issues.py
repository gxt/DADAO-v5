#!/usr/bin/env python3
"""`resolved_by` field-constraint check.

Reads the per-milestone ledgers ``.tao/knowledge/issues-*.yaml`` (split from the
former single ``issues.yaml``, user ruling 2026-11-25) and checks the
`status` / `resolved_by` field constraints, the ID shape, global ID uniqueness and
that every entry sits in the ledger that owns its milestone.  The M1 stage's issue-blocking gate is retired: M1 was
reached 2026-09-22 and no gate is in force, so the `blocks` field stays a
descriptive slot that takes no part in the verdict (`INFRA-113t`).
Fail-closed: if the file is missing, exit 1.

字段约束（本文件头声明，INFRA-080t 起机械校验；用户 2026-10-14 裁定「A」= 两条都补、并入 L1）：
  - `status: closed` ⇒ `resolved_by` **必填**（非 null、非空串、非纯空白；任务号或明确文本均可）；
  - `status: closed` ⇒ `closed_in` **必填**，形如 `M13`（里程碑编号，供归档直接按里程碑取集）；
  - `status: open`   ⇒ `resolved_by` 与 `closed_in` 均应为 `null`（空串视为 null 等价）。

Usage: python3 tools/infra/check_issues.py [--expect PATH] [--update]

`--expect`（默认 `manifests/issues-counts.lock.toml`）是**计数基线**（ISS-left-010）：
删掉一条 open 条目在形状/唯一性/分册规则上都看不出来，会让「这条 issue 还开着」
静默消失。基线按册记 open/closed 与总数，任一项不符即 FAIL；关闭/迁移/新增条目时
用 `--update` 重写基线（随改动一起提交）。
"""

import argparse
import os
import re
import sys
import tempfile
import tomllib
from pathlib import Path

import issues_store

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXPECT = ROOT / "manifests" / "issues-counts.lock.toml"

#: 分册前就存在的重复编号（用户 2026-11-25 裁定：存量条目不重编）。它们必须
#: 逐条列在这里，**新增**重复一律失败；一旦某条不再重复（被人工去重）也必须
#: 从这里删掉，否则判「陈旧登记」——列表因此不能悄悄扩大。
# ID prefixes frozen at the ledger split: their entries were later moved into
# a milestone ledger without renumbering (same rule as legacy ISS-<digits>).
FROZEN_PREFIXES = {"left"}

KNOWN_LEGACY_DUPLICATES = {
}


def _is_blank(value) -> bool:
    """True for None or a whitespace-only string (i.e. `resolved_by` 未填写)."""
    return value is None or (isinstance(value, str) and not value.strip())


def counts_by_ledger(pairs) -> dict[str, dict[str, int]]:
    """``{file name: {"open": n, "closed": n, "total": n}}`` from the ledgers."""
    out: dict[str, dict[str, int]] = {}
    for path, issue in pairs:
        row = out.setdefault(path.name, {"open": 0, "closed": 0, "total": 0})
        row["total"] += 1
        status = issue.get("status")
        if status in ("open", "closed"):
            row[status] += 1
    return out


def load_expect(path: Path) -> dict[str, dict[str, int]]:
    """Read the count baseline; unreadable/malformed => exit 1 (fail closed)."""
    try:
        with path.open("rb") as stream:
            doc = tomllib.load(stream)
    except FileNotFoundError:
        print(f"check_issues: FAIL — 计数基线缺失: {path.relative_to(ROOT)} "
              f"（用 --update 生成后随改动提交）", file=sys.stderr)
        sys.exit(1)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        print(f"check_issues: FAIL — 计数基线无法解析 {path}: {exc}",
              file=sys.stderr)
        sys.exit(1)
    ledgers = doc.get("ledger")
    if not isinstance(ledgers, list) or not ledgers:
        print(f"check_issues: FAIL — 计数基线缺少 [[ledger]] 段: {path}",
              file=sys.stderr)
        sys.exit(1)
    expect: dict[str, dict[str, int]] = {}
    for entry in ledgers:
        name = entry.get("file")
        try:
            expect[str(name)] = {key: int(entry[key])
                                 for key in ("open", "closed", "total")}
        except (KeyError, TypeError, ValueError):
            print(f"check_issues: FAIL — [[ledger]] 条目缺 open/closed/total: {entry}",
                  file=sys.stderr)
            sys.exit(1)
    return expect


def check_counts(actual: dict[str, dict[str, int]],
                 expected: dict[str, dict[str, int]]) -> list[str]:
    """Every ledger's open/closed/total must equal the baseline (deletion => red)."""
    problems = []
    for name in sorted(set(actual) | set(expected)):
        want = expected.get(name)
        have = actual.get(name)
        if want is None:
            problems.append(f"  COUNT: ledger {name} is not in the baseline "
                            f"({have and have['total']} entries) — run --update")
            continue
        if have is None:
            problems.append(f"  COUNT: ledger {name} is in the baseline but the "
                            f"file is gone ({want})")
            continue
        for key in ("open", "closed", "total"):
            if have[key] != want[key]:
                problems.append(f"  COUNT: {name} {key} expected={want[key]} "
                                f"actual={have[key]}")
    return problems


def write_expect(path: Path, actual: dict[str, dict[str, int]]) -> None:
    lines = ["format = 1",
             "# ISS-left-010 计数基线：条目增删/迁移必须同步本文件（--update 重写）。"]
    for name in sorted(actual):
        row = actual[name]
        lines += ["", "[[ledger]]", f'file = "{name}"',
                  f'open = {row["open"]}', f'closed = {row["closed"]}',
                  f'total = {row["total"]}']
    text = "\n".join(lines) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    # 原子替换（ISS-m20-058）：多会话并行的读方（本门控或别的会话）不得看见
    # 截断态。`write_text` 先 TRUNC 再写，读到空/半截文件会误判「基线无法解析」
    # 而红肿；临时文件与目标同目录，`os.replace` 在同一文件系统上原子生效。
    try:
        mode = path.stat().st_mode & 0o777
    except FileNotFoundError:
        mode = 0o644
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent),
                                    prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(tmp_name, mode)   # 保持原文件权限（mkstemp 缺省 0600）
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def main():
    parser = argparse.ArgumentParser(description="issue ledger shape + count gate")
    parser.add_argument("--expect", default=str(DEFAULT_EXPECT),
                        help="count baseline file (default: %(default)s)")
    parser.add_argument("--update", action="store_true",
                        help="rewrite the baseline from the current ledgers")
    args = parser.parse_args()
    expect_path = Path(args.expect)

    # Fail-closed: missing ledgers → exit 1.
    try:
        pairs = issues_store.load_all_with_file()
    except SystemExit as exc:  # issues_store raises SystemExit with a message
        print(f"check_issues: FAIL — {exc}", file=sys.stderr)
        sys.exit(1)
    issues = [issue for _, issue in pairs]

    actual_counts = counts_by_ledger(pairs)
    if args.update:
        write_expect(expect_path, actual_counts)
        print(f"check_issues: baseline updated ({len(actual_counts)} ledgers) -> "
              f"{expect_path}")
        sys.exit(0)
    expected_counts = load_expect(expect_path)

    # 分册规则（用户 2026-11-25）：ID 全局唯一、两种格式并存、
    # 且 m16–m19 文件里的条目里程碑必须与文件一致（left 收一切无归属项）。
    seen_ids: dict[str, str] = {}
    seen_legacy: dict[str, int] = {}
    n_id_dup = 0
    n_id_shape = 0
    n_ledger_mismatch = 0
    for path, issue in pairs:
        key = issues_store.file_key(path)
        issue_id = str(issue.get("id"))
        if issue_id in seen_ids:
            if issue_id in KNOWN_LEGACY_DUPLICATES:
                seen_legacy[issue_id] = seen_legacy.get(issue_id, 1) + 1
                errors_id = None
            else:
                n_id_dup += 1
                errors_id = (f"  DUPLICATE id: {issue_id} in {path.name} "
                             f"(first seen in {seen_ids[issue_id]})")
        else:
            seen_ids[issue_id] = path.name
            errors_id = None
        old = re.fullmatch(r"ISS-\d+", issue_id)
        new = re.fullmatch(r"ISS-([a-z0-9]+)-(\d{3,})", issue_id)
        if not old and not new:
            n_id_shape += 1
            shape_err = (f"  BAD id shape: {issue_id} in {path.name} "
                         f"(expected ISS-<digits> or ISS-<file>-NNN)")
        elif new and new.group(1) != key and new.group(1) not in FROZEN_PREFIXES:
            n_id_shape += 1
            shape_err = (f"  BAD id prefix: {issue_id} in {path.name} "
                         f"(new-shape IDs must carry this file's key '{key}')")
        else:
            shape_err = None
        ms = str(issue.get("milestone") or "").upper()
        if key == "left":
            bad_ledger = ms in issues_store.MILESTONES
        else:
            bad_ledger = ms != key.upper()
        if bad_ledger:
            n_ledger_mismatch += 1
            ledger_err = (f"  LEDGER MISMATCH: {issue_id} in {path.name} "
                          f"(milestone={issue.get('milestone')!r})")
        else:
            ledger_err = None
        id_errors = [e for e in (errors_id, shape_err, ledger_err) if e]
        for e in id_errors:
            print(e, file=sys.stderr)

    n_open = 0
    n_closed = 0
    n_closed_missing = 0
    n_closed_bad_ms = 0
    n_open_stale = 0
    n_open_ms = 0
    errors = []

    for issue in issues:
        status = issue.get("status")
        resolved_by = issue.get("resolved_by")
        closed_in = issue.get("closed_in")
        if status == "open":
            n_open += 1
            # 字段约束：open ⇒ resolved_by 为 null（空串视为 null 等价）。
            if not _is_blank(resolved_by):
                n_open_stale += 1
                errors.append(
                    f"  UNEXPECTED resolved_by: {issue.get('id')} "
                    f"(status=open ⇒ resolved_by 应为 null，实为 {resolved_by!r})"
                )
            # 字段约束：open ⇒ closed_in 为 null。
            if not _is_blank(closed_in):
                n_open_ms += 1
                errors.append(
                    f"  UNEXPECTED closed_in: {issue.get('id')} "
                    f"(status=open ⇒ closed_in 应为 null，实为 {closed_in!r})"
                )
        elif status == "closed":
            n_closed += 1
            # 字段约束：closed ⇒ resolved_by 必填（非 null/空串/纯空白）。
            if _is_blank(resolved_by):
                n_closed_missing += 1
                errors.append(
                    f"  MISSING resolved_by: {issue.get('id')} "
                    f"(status=closed ⇒ resolved_by 必填非空)"
                )
            # 字段约束：closed ⇒ closed_in 必填且形如 M<数字>。
            if _is_blank(closed_in):
                n_closed_bad_ms += 1
                errors.append(
                    f"  MISSING closed_in: {issue.get('id')} "
                    f"(status=closed ⇒ closed_in 必填，形如 'M13')"
                )
            elif not re.fullmatch(r"M\d+", str(closed_in)):
                n_closed_bad_ms += 1
                errors.append(
                    f"  BAD closed_in: {issue.get('id')} "
                    f"(应为 'M<数字>'，实为 {closed_in!r})"
                )
        else:
            errors.append(f"  INVALID STATUS: {issue.get('id')} has status '{status}'")

    for legacy, count in sorted(KNOWN_LEGACY_DUPLICATES.items()):
        if seen_legacy.get(legacy, 1) != count:
            n_id_dup += 1
            print(f"  STALE legacy-duplicate entry: {legacy} "
                  f"(registered {count}×, now {seen_legacy.get(legacy, 1)}×) — "
                  f"去重后请从 KNOWN_LEGACY_DUPLICATES 删除该行", file=sys.stderr)

    count_problems = check_counts(actual_counts, expected_counts)

    if n_id_dup or n_id_shape or n_ledger_mismatch:
        print(
            f"check_issues: FAIL — 分册规则: id 重复 {n_id_dup} / "
            f"id 形状或前缀 {n_id_shape} / 文件与里程碑不符 {n_ledger_mismatch}",
            file=sys.stderr,
        )
        sys.exit(1)

    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        print(
            f"check_issues: FAIL — {n_open} open, {n_closed} closed "
            f"(resolved_by: {n_closed_missing} closed 缺填 / "
            f"{n_open_stale} open 非空; "
            f"closed_in: {n_closed_bad_ms} closed 缺填或非法 / "
            f"{n_open_ms} open 非空)",
            file=sys.stderr,
        )
        sys.exit(1)

    if count_problems:
        # A deleted/moved entry shows up only here (ISS-left-010): its shape and
        # uniqueness are fine, the count is not.
        for problem in count_problems:
            print(problem, file=sys.stderr)
        print(f"check_issues: FAIL — 计数基线不符 {len(count_problems)} 项"
              f"（{expect_path.name}；条目增删后运行 --update 并随改动提交）",
              file=sys.stderr)
        sys.exit(1)

    if seen_legacy:
        print(f"check_issues: 存量重复编号 {len(seen_legacy)} 个（已登记、冻结）："
              f"{', '.join(sorted(seen_legacy))}")
    print(f"check_issues: {n_open} open, {n_closed} closed "
          f"({len(pairs)} entries in {len(issues_store.paths())} ledgers)")
    print(
        f"check_issues: resolved_by / closed_in 约束 OK "
        f"({n_closed} closed → 非空+M<i> / {n_open} open → null)"
    )
    sys.exit(0)


if __name__ == "__main__":
    main()
