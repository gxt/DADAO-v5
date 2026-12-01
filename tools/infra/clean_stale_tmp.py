#!/usr/bin/env python3
"""clean_stale_tmp.py — 清理陈旧的运行期目录（`/tmp/opencode/*` 与 `.work/private/*`）。

为什么需要它（2026-12-01 实测）：`check-temp-dirs` 与 `check-private-dirs` **只报告不删除**，
而任务收尾经常漏清自己的目录 ⇒ L1 反复红在别人的残留上（一晚 5 次）。本工具把「该删什么」
写成机械判据，避免每次手工清理（并避免误删在跑任务）。

判据（全部满足才删）：
  * mtime 早于 `--hours`（默认 2 h）；
  * 名字不是**活跃 worktree 的分支名**（`git worktree list` 的 `branch refs/heads/<name>`）；
  * 不叫 `INFRA-101t`（门控 scratch 根）；
  * 没有被任何进程以 cwd/exe/fd 引用（扫 `/proc`）。

默认 dry-run；`--apply` 才真删。退出码：0 = 无候选或已清理；1 = 有候选但未 `--apply`（便于门控/人判断）。
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP_ROOT = "/tmp/opencode"
PRIVATE = os.path.join(REPO, ".work", "private")
KEEP = {"INFRA-101t"}


def active_branches() -> set[str]:
    out = subprocess.run(["git", "worktree", "list", "--porcelain"],
                         capture_output=True, text=True, cwd=REPO).stdout
    names = set()
    for line in out.splitlines():
        if line.startswith("branch refs/heads/"):
            names.add(line.split("/")[-1])
    return names


def proc_refs() -> set[str]:
    refs: set[str] = set()
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        for f in ("cwd", "exe"):
            try:
                refs.add(os.readlink(f"/proc/{pid}/{f}"))
            except OSError:
                pass
        fd_dir = f"/proc/{pid}/fd"
        try:
            for fd in os.listdir(fd_dir):
                try:
                    refs.add(os.readlink(os.path.join(fd_dir, fd)))
                except OSError:
                    pass
        except OSError:
            pass
    return refs


def candidates(root: str, hours: float, active: set[str], refs: set[str]) -> list[str]:
    if not os.path.isdir(root):
        return []
    cut = time.time() - hours * 3600
    out = []
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if not os.path.isdir(path):
            continue
        # 活跃任务目录可能是 `<任务>-<purpose>`（例如私有树 `<任务>-clean`），
        # 因此按「任务号前缀」排除，而不是只比全名。
        if name in KEEP or any(name == b or name.startswith(b + "-") for b in active):
            continue
        try:
            if os.path.getmtime(path) > cut:
                continue
        except OSError:
            continue
        if any(r.startswith(path) for r in refs):
            continue
        out.append(path)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hours", type=float, default=2.0)
    ap.add_argument("--apply", action="store_true", help="真的删除（默认 dry-run）")
    ap.add_argument("--private-only", action="store_true")
    ap.add_argument("--tmp-only", action="store_true")
    args = ap.parse_args()

    active = active_branches()
    refs = proc_refs()
    targets = []
    if not args.private_only:
        targets += candidates(TMP_ROOT, args.hours, active, refs)
    if not args.tmp_only:
        targets += candidates(PRIVATE, args.hours, active, refs)

    if not targets:
        print("clean_stale_tmp: no candidate")
        return 0
    for path in targets:
        if args.apply:
            shutil.rmtree(path, ignore_errors=True)
            print("removed %s" % path)
        else:
            print("candidate %s" % path)
    if not args.apply:
        print("clean_stale_tmp: %d candidate(s); re-run with --apply" % len(targets))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
