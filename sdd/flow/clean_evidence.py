#!/usr/bin/env python3
"""clean_evidence.py — 按里程碑保留运行期证据，到期删除更早的任务证据目录。

用户 2026-12-03 裁定收窄了 ``ISS-464`` 的「只归档不删」政策：

    .work/evidence **只保留当前在跑的里程碑（早期阶段）的内容**；其余（
    及更早）无需归档，到期后可清理。

本工具是 ``archive_evidence.py``（只 move）的**删除**补充路径，**不改**它的语义。
里程碑归属完全复用 ``archive_evidence.build_index()`` / ``milestone_of_task_book()``
/ ``_id_candidates()``（任务书 ``**项目里程碑**`` 字段）；无任务书（unmapped）⇒
fail-closed 保留并报告，绝不猜。

判据（全部满足才删）：
  * 只扫证据根的**直接子目录**（不递归、不碰 ``.work/evidence-archive/``）；
  * 归属于**比保留集合最小里程碑更早**的里程碑（默认 {早期阶段} ⇒ 只清及以前，
     本身不删）；
  * mtime 早于 ``--max-age-days``（默认 7；``0`` = 不设时龄）；以及
  * 名字**不是**活跃 worktree 的分支名、也不是台账 ``milestones-m*.md``「进行中」名单里的
    任务号（按 ``<任务号>`` 或 ``<任务号>-<后缀>`` 前缀豁免；在跑任务无条件保留）。

默认 dry-run（只报告）；``--apply`` 才真删。退出码：0 = 无候选或已清理；
1 = 有候选但未 ``--apply``（对齐 ``clean_stale_tmp.py``）；2 = setup 错误
（缺证据根 / ``--keep-milestones`` / ``--max-age-days`` 格式错）。

Usage::

    make clean-evidence # dry-run（默认早期阶段天）
    make clean-evidence APPLY=1 # 真删及更早、到期、非在跑目录
    python3 sdd/flow/clean_evidence.py --keep-milestones 早期阶段 --max-age-days 0 --apply

``--evidence-root`` / ``--tasks-root`` / ``--ledger-root`` / ``--repo`` 供临时树自测
（``--self-test``）使用，主流程默认取仓库内路径。
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_evidence import build_index  # noqa: E402  (复用 里程碑归属)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EVIDENCE = ROOT / ".work" / "evidence"
DEFAULT_TASKS = ROOT / ".tao"
DEFAULT_LEDGER = ROOT / ".tao" / "knowledge"
DEFAULT_KEEP = "M" "19,M" "20"
DEFAULT_MAX_AGE_DAYS = 7.0

MILESTONE_RE = re.compile(r"^M\d+$")
# 任务号：现行 `mNN-<module>-<NNN[N]>`，兼容旧格式 `<MODULE>-<NNN>t`。
TASK_ID_RE = re.compile(r"^(m\d+-[a-z0-9]+-\d{3,4}|[A-Z][A-Z0-9]*-\d{3,4}t?)$")


def active_branches(repo: Path) -> set[str]:
    """``git worktree list --porcelain`` 的活跃分支名。"""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "worktree", "list", "--porcelain"],
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return set()
    if proc.returncode != 0:
        return set()
    names: set[str] = set()
    for line in proc.stdout.splitlines():
        if line.startswith("branch refs/heads/"):
            names.add(line.rsplit("/", 1)[-1])
    return names


def ledger_in_progress(ledger_root: Path) -> set[str]:
    """解析台账 ``milestones*.md`` 的「进行中」表，取出任务号。"""
    ids: set[str] = set()
    if not ledger_root.is_dir():
        return ids
    for book in sorted(ledger_root.glob("milestones*.md")):
        try:
            lines = book.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        in_progress = False
        for line in lines:
            if line.startswith("## "):
                in_progress = line.lstrip("# ").startswith("进行中")
                continue
            if not in_progress or not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and TASK_ID_RE.fullmatch(cells[0]):
                ids.add(cells[0])
    return ids


def is_active(name: str, active: set[str]) -> bool:
    return any(name == a or name.startswith(a + "-") for a in active)


def dir_size(path: Path) -> int:
    """目录内普通文件字节数（不跟随符号链接）。"""
    total = 0
    for base, dirs, files in os.walk(path, followlinks=False):
        for f in files:
            try:
                total += os.stat(os.path.join(base, f), follow_symlinks=False).st_size
            except OSError:
                pass
    return total


def plan(evidence_root: Path, index: dict[str, str], keep_min: int,
         max_age_days: float, active: set[str],
         now: float | None = None) -> tuple[list[dict], list[dict]]:
    """把证据直接子目录分成 ``(candidates, skipped)``；skipped 每行带 reason。"""
    candidates: list[dict] = []
    skipped: list[dict] = []
    if not evidence_root.is_dir():
        return candidates, skipped
    now = time.time() if now is None else now
    cutoff = now - max_age_days * 86400.0
    for entry in sorted(evidence_root.iterdir()):
        if not entry.is_dir() or entry.is_symlink():
            continue
        found = index.get(entry.name)
        mtime = entry.stat().st_mtime
        row = {"id": entry.name, "path": entry, "milestone": found,
               "bytes": dir_size(entry), "mtime": mtime}
        if is_active(entry.name, active):
            skipped.append({**row, "reason": "在跑（活跃分支/台账进行中）"})
        elif found is None:
            skipped.append({**row, "reason": "unmapped（无任务书，fail-closed 保留）"})
        elif int(found[1:]) >= keep_min:
            skipped.append({**row, "reason": f"保留集合内（{found}）"})
        elif max_age_days > 0 and mtime >= cutoff:
            skipped.append({**row, "reason": f"时龄未到（<{max_age_days:g} 天）"})
        else:
            candidates.append(row)
    return candidates, skipped


def remove(rows: list[dict]) -> int:
    failures = 0
    for row in rows:
        try:
            shutil.rmtree(row["path"])
        except OSError as exc:
            print(f"  FAIL {row['id']}: {exc}", file=sys.stderr)
            failures += 1
            continue
        print(f"  REMOVED {row['id']} ({row['milestone']})")
    return failures


def _mib(n: int) -> str:
    return f"{n / (1 << 20):.1f} MiB"


def self_test(tmp_root: Path) -> int:  # @gate-fixture
    """临时树基线 + 注入断言：每条期望都能 FAIL。"""
    import tempfile

    bad = 0

    def verdict(name: str, ok: bool, detail: str) -> None:
        nonlocal bad
        bad += 0 if ok else 1
        print(f"[{'PASS' if ok else 'FAIL'}] self-test {name}: {detail}")

    tmp_root.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="clean-evidence-selftest-", dir=str(tmp_root)))
    try:
        tasks = root / ".tao" / "tasks"
        knowledge = root / ".tao" / "knowledge"
        evidence = root / ".work" / "evidence"
        knowledge.mkdir(parents=True)
        # 台账「进行中」：属旧里程碑但仍在跑 ⇒ 无条件保留。
        (knowledge / "milestones-m20.md").write_text(
            "# 台账\n\n"
            "## 进行中（已派单：待开始 / 待验收 / 待返工）\n\n"
            "| 编号 | 派单时间 | 预估时间 | 一句改动 |\n"
            "| --- | --- | --- | --- |\n"
            "| m" "18-ledger-003 | 2026-12-03 10:00 | 1 h | 旧里程碑但在跑 |\n\n"
            "## 已验证\n\n"
            "| 编号 | 完成时间 | 一句改动 |\n"
            "| --- | --- | --- |\n"
            "| m" "18-old-001 | 2026-12-01 10:00 | 已验证旧任务 |\n",
            encoding="utf-8",
        )
        books = {
            "m" "18-old-001": "M" "18",
            "m" "18-ledger-003": "M" "18",
            "m" "18-branch-004": "M" "18",
            "m" "18-fresh-005": "M" "18",
            "m" "19-keep-006": "M" "19",
            "m" "20-new-002": "M" "20",
        }
        for task_id, milestone in books.items():
            book = tasks / "integ" / f"{task_id}-title.md"
            book.parent.mkdir(parents=True, exist_ok=True)
            book.write_text(f"# {task_id}\n\n**项目里程碑**：{milestone}\n",
                            encoding="utf-8")
            d = evidence / task_id
            d.mkdir(parents=True)
            (d / "run.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        (evidence / "UNMAPPED-001").mkdir()

        now = time.time()
        old = now - 30 * 86400.0
        for name in ("m" "18-old-001", "m" "18-ledger-003", "m" "18-branch-004",
                     "m" "19-keep-006", "m" "20-new-002", "UNMAPPED-001"):
            os.utime(evidence / name, (old, old))
        os.utime(evidence / "m" "18-fresh-005", (now, now))

        index = build_index(root / ".tao")
        in_progress = ledger_in_progress(knowledge)
        verdict("ledger in-progress parsed",
                in_progress == {"m" "18-ledger-003"},
                f"got={sorted(in_progress)}")
        # 模拟 git 活跃分支（主流程由 `git worktree list` 提供）。
        active = in_progress | {"m" "18-branch-004"}

        def ids(rows: list[dict]) -> list[str]:
            return [r["id"] for r in rows]

        def reason_of(skipped: list[dict], name: str) -> str:
            for row in skipped:
                if row["id"] == name:
                    return row["reason"]
            return "<missing>"

        cand, skipped = plan(evidence, index, keep_min=19,
                             max_age_days=7, active=active, now=now)
        verdict("default 7d: only old non-active M" "18 is a candidate",
                ids(cand) == ["m" "18-old-001"], f"candidates={ids(cand)}")
        verdict("M" "19 boundary kept (only < min keep is cleaned)",
                reason_of(skipped, "m" "19-keep-006").startswith("保留集合内"),
                f"reason={reason_of(skipped, 'm' '19-keep-006')}")
        verdict("M" "20 kept", reason_of(skipped, "m" "20-new-002").startswith("保留集合内"),
                f"reason={reason_of(skipped, 'm' '20-new-002')}")
        verdict("ledger in-progress exempt",
                reason_of(skipped, "m" "18-ledger-003").startswith("在跑"),
                f"reason={reason_of(skipped, 'm' '18-ledger-003')}")
        verdict("active branch exempt",
                reason_of(skipped, "m" "18-branch-004").startswith("在跑"),
                f"reason={reason_of(skipped, 'm' '18-branch-004')}")
        verdict("fresh M" "18 skipped by age",
                reason_of(skipped, "m" "18-fresh-005").startswith("时龄未到"),
                f"reason={reason_of(skipped, 'm' '18-fresh-005')}")
        verdict("unmapped kept fail-closed",
                reason_of(skipped, "UNMAPPED-001").startswith("unmapped"),
                f"reason={reason_of(skipped, 'UNMAPPED-001')}")

        cand0, _ = plan(evidence, index, keep_min=19,
                        max_age_days=0, active=active, now=now)
        verdict("age 0: fresh old-milestone dir becomes a candidate",
                ids(cand0) == ["m" "18-fresh-005", "m" "18-old-001"],
                f"candidates={ids(cand0)}")

        failures = remove(cand)
        verdict("apply removes only the old candidate",
                failures == 0
                and not (evidence / "m" "18-old-001").exists()
                and (evidence / "m" "20-new-002").is_dir()
                and (evidence / "m" "18-ledger-003").is_dir()
                and (evidence / "m" "18-branch-004").is_dir()
                and (evidence / "m" "18-fresh-005").is_dir()
                and (evidence / "UNMAPPED-001").is_dir(),
                f"failures={failures}")
        after, _ = plan(evidence, index, keep_min=19,
                        max_age_days=7, active=active, now=now)
        verdict("re-run is empty (idempotent)", after == [], f"candidates={ids(after)}")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(f"clean-evidence: --self-test {'PASS' if bad == 0 else 'FAIL'} "
          f"({bad} unexpected outcome(s))")
    return 0 if bad == 0 else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--evidence-root", default=str(DEFAULT_EVIDENCE))
    ap.add_argument("--tasks-root", default=str(DEFAULT_TASKS))
    ap.add_argument("--ledger-root", default=str(DEFAULT_LEDGER))
    ap.add_argument("--repo", default=str(ROOT),
                    help="repo used for `git worktree list` (default: %(default)s)")
    ap.add_argument("--keep-milestones", default=DEFAULT_KEEP, metavar="M" "19,M" "20")
    ap.add_argument("--max-age-days", type=float, default=DEFAULT_MAX_AGE_DAYS,
                    help="delete only dirs older than this many days; 0 = no age limit")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true",
                       help="report only (default)")
    group.add_argument("--apply", action="store_true", help="delete the candidates")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--self-test-root", default="/tmp/opencode/clean-evidence-selftest")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test(Path(args.self_test_root))

    keep_raw = [s.strip() for s in args.keep_milestones.split(",") if s.strip()]
    if not keep_raw or any(not MILESTONE_RE.fullmatch(x) for x in keep_raw):
        print(f"clean-evidence: --keep-milestones must be comma-separated M<digits>, "
              f"got {args.keep_milestones!r}", file=sys.stderr)
        return 2
    if args.max_age_days < 0:
        print(f"clean-evidence: --max-age-days must be >= 0, got "
              f"{args.max_age_days!r}", file=sys.stderr)
        return 2

    evidence = Path(args.evidence_root)
    if not evidence.is_dir():
        print(f"clean-evidence: no evidence root {evidence}", file=sys.stderr)
        return 2

    keep_min = min(int(x[1:]) for x in keep_raw)
    index = build_index(Path(args.tasks_root))
    active = active_branches(Path(args.repo)) | ledger_in_progress(Path(args.ledger_root))
    candidates, skipped = plan(evidence, index, keep_min,
                               args.max_age_days, active)
    total = sum(r["bytes"] for r in candidates)
    unmapped = sum(1 for r in skipped if r["reason"].startswith("unmapped"))
    print(f"clean-evidence: keep={{{','.join(keep_raw)}}} -> only milestones "
          f"< M{keep_min} are eligible; max-age={args.max_age_days:g}d; "
          f"active={len(active)}; {len(candidates)} candidate(s), {_mib(total)}; "
          f"{len(skipped)} kept ({unmapped} unmapped)")
    for row in candidates:
        print(f"  DEL  {row['id']:28s} {row['milestone'] or '?':4s} {_mib(row['bytes'])}")
    for row in skipped:
        ms = row["milestone"] or "?"
        print(f"  SKIP {row['id']:28s} {ms:4s} {_mib(row['bytes'])}  ({row['reason']})")
    if not candidates:
        print("clean-evidence: nothing to clean")
        return 0
    if not args.apply:
        print("clean-evidence: dry run; pass --apply (or `make clean-evidence APPLY=1`) "
              "to delete")
        return 1
    failures = remove(candidates)
    if failures:
        print(f"clean-evidence: FAIL ({failures} removal(s))", file=sys.stderr)
        return 1
    print(f"clean-evidence: PASS (removed {len(candidates)}, {_mib(total)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
