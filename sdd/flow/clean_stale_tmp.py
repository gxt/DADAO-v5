#!/usr/bin/env python3
"""clean_stale_tmp.py — 清理陈旧的运行期目录（`/tmp/opencode/*` 与 `.work/private/*`）。

为什么需要它（2026-12-01 实测）：`check-temp-dirs` 与 `check-private-dirs` **只报告不删除**，
而任务收尾经常漏清自己的目录 ⇒ L1 反复红在别人的残留上（一晚 5 次）。本工具把「该删什么」
写成机械判据，避免每次手工清理（并避免误删在跑任务）。

判据（全部满足才删）：
  * mtime 早于 `--hours`（默认 2 h）；
  * 名字不是**活动 worktree 的分支名 / 路径名 / 在用任务号**；
  * 路径不等于、不包含、也不在**活动 worktree 路径**之内；
  * 不叫 `toolchain-id-scratch`（门控 scratch 根）；
  * 没有被任何进程以 cwd/exe/fd 引用（扫 `/proc`）。

活动任务来源：`git worktree list --porcelain`（分支名 + worktree 路径）、
`.tao/tasks/**` 任务书状态 ∈ {`待开始`,`待验收`,`待返工`}、`.tao/knowledge/milestones*.md`
「进行中」表。`git worktree list` 失败时**拒绝删除**（rc=2）：无法确定活动
worktree 时宁可不清，也不能把正在使用的私有树删掉。

默认 dry-run；`--apply` 才真删。退出码：0 = 无候选或已清理；1 = 有候选但未 `--apply`；
2 = 无法确定活动 worktree（拒绝删除）。
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP_ROOT = "/tmp/opencode"
PRIVATE = os.path.join(REPO, ".work", "private")
KEEP = {"toolchain-id-scratch"}
IN_USE_STATUS = frozenset({"待开始", "待验收", "待返工"})
_STATUS_LINE = re.compile(r"^\*\*状态\*\*\s*[:：]\s*(.*?)\s*$")
_LEDGER_ROW = re.compile(r"^\|\s*(m\d+-[a-z0-9]+-\d{3,4})\b")


class ActiveQueryError(RuntimeError):
    """活动 worktree 查询失败（拒绝删除）。"""


def worktree_info(repo) -> tuple[set[str], set[str]]:
    """`git worktree list --porcelain` ⇒（分支名/路径名集合, 解析后的 worktree 路径集合）。"""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "worktree", "list", "--porcelain"],
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ActiveQueryError(f"{exc.__class__.__name__}: {exc}") from exc
    if proc.returncode != 0:
        raise ActiveQueryError(
            proc.stderr.strip() or f"git worktree list exited {proc.returncode}"
        )
    names: set[str] = set()
    paths: set[str] = set()
    for line in proc.stdout.splitlines():
        if line.startswith("worktree "):
            path = os.path.realpath(line[len("worktree "):])
            paths.add(path)
            base = os.path.basename(path.rstrip(os.sep))
            if base:
                names.add(base)
        elif line.startswith("branch refs/heads/"):
            names.add(line[len("branch refs/heads/"):])
    return names, paths


def _read_status(path) -> str | None:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for _ in range(40):
                line = fh.readline()
                if not line:
                    break
                match = _STATUS_LINE.match(line.rstrip("\n"))
                if match:
                    return match.group(1).strip().strip("`").strip() or None
    except OSError:
        return None
    return None


def task_book_active_ids(repo) -> set[str]:
    """`待开始/待验收/待返工` 任务书对应的任务号。"""
    active: set[str] = set()
    tasks = repo / ".tao" / "tasks"
    if not tasks.is_dir():
        return active
    for path in sorted(tasks.rglob("*.md")):
        match = re.match(r"^(m\d+-[a-z0-9]+-\d{3,4})(?:-.+)?\.md$", path.name)
        if not match:
            continue
        status = _read_status(path)
        if status in IN_USE_STATUS:
            active.add(match.group(1))
    return active


def ledger_active_ids(repo) -> set[str]:
    """里程碑台账「进行中」表内的任务号。"""
    active: set[str] = set()
    knowledge = repo / ".tao" / "knowledge"
    if not knowledge.is_dir():
        return active
    for path in sorted(knowledge.glob("milestones*.md")):
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        in_progress = False
        for line in lines:
            if line.startswith("## "):
                in_progress = "进行中" in line
                continue
            if in_progress:
                match = _LEDGER_ROW.match(line)
                if match:
                    active.add(match.group(1))
    return active


def active_task_ids(repo) -> set[str]:
    return task_book_active_ids(repo) | ledger_active_ids(repo)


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


def candidates(
    root: str,
    hours: float,
    active_names: set[str],
    active_paths: set[str],
    refs: set[str],
) -> list[str]:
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
        if name in KEEP or any(name == b or name.startswith(b + "-") for b in active_names):
            continue
        real = os.path.realpath(path)
        if any(
            real == p or real.startswith(p + os.sep) or p.startswith(real + os.sep)
            for p in active_paths
        ):
            continue
        try:
            if os.path.getmtime(path) > cut:
                continue
        except OSError:
            continue
        if any(
            r == path or r == real or r.startswith(path + os.sep)
            or r.startswith(real + os.sep)
            for r in refs
        ):
            continue
        out.append(path)
    return out


def collect_targets(
    repo,
    tmp_root: str,
    private: str,
    hours: float,
    private_only: bool,
    tmp_only: bool,
    refs: set[str] | None = None,
) -> tuple[list[str], str | None]:
    """返回（候选路径, 活动查询失败原因）；失败时候选为空。"""
    try:
        wt_names, wt_paths = worktree_info(repo)
    except ActiveQueryError as exc:
        return [], str(exc)
    active_names = wt_names | active_task_ids(Path(repo))
    proc_refset = proc_refs() if refs is None else refs
    targets: list[str] = []
    if not private_only:
        targets += candidates(tmp_root, hours, active_names, wt_paths, proc_refset)
    if not tmp_only:
        targets += candidates(private, hours, active_names, wt_paths, proc_refset)
    return targets, None


def self_test() -> int:
    """基线 + 活动来源/路径/失败拒绝各自的可达 FAIL 自检（隔离 fixture）。"""
    print("clean_stale_tmp --self-test")
    ok = True

    def case(name: str, good: bool, detail: str = "") -> None:
        nonlocal ok
        ok &= good
        print(f"  {'PASS' if good else 'FAIL'}  {name}{(': ' + detail) if detail else ''}")

    with tempfile.TemporaryDirectory(prefix="clean-stale-selftest-") as td:
        base = os.path.realpath(td)
        repo = os.path.join(base, "repo")
        os.makedirs(os.path.join(repo, ".tao", "tasks", "selftest"))
        os.makedirs(os.path.join(repo, ".tao", "knowledge"))
        tid_in_use = "m" "20-infra-910"
        tid_verified = "m" "20-infra-911"
        tid_ledger = "m" "20-infra-912"
        for tid, status in ((tid_in_use, "待验收"), (tid_verified, "已验证")):
            with open(os.path.join(repo, ".tao", "tasks", "selftest", f"{tid}-selftest.md"),
                      "w", encoding="utf-8") as fh:
                fh.write(f"# {tid}\n\n**状态**：{status}\n")
        with open(os.path.join(repo, ".tao", "knowledge", "milestones-m20.md"),
                  "w", encoding="utf-8") as fh:
            fh.write("## 进行中（已派单）\n\n| 编号 | 派单时间 |\n| --- | --- |\n")
            fh.write(f"| {tid_ledger} | 2026-01-01 |\n")

        def git(*args: str, cwd: str) -> None:
            subprocess.run(["git", "-C", cwd, *args], check=True,
                           capture_output=True, text=True)

        subprocess.run(["git", "init", "-q", repo], check=True, capture_output=True)
        git("symbolic-ref", "HEAD", "refs/heads/master", cwd=repo)
        with open(os.path.join(repo, "seed.txt"), "w", encoding="utf-8") as fh:
            fh.write("seed\n")
        git("add", "seed.txt", cwd=repo)
        git("-c", "user.name=t", "-c", "user.email=t@example.invalid",
            "commit", "-q", "-m", "seed", cwd=repo)

        tmp_root = os.path.join(base, "tmp")
        private = os.path.join(base, "private")
        os.makedirs(tmp_root)
        os.makedirs(private)
        # 活动 worktree：路径名即任务号，分支名不同（检验路径保护）。
        detached_parent = os.path.join(tmp_root, "m" "20-detached-904")
        os.makedirs(detached_parent)
        wt_path = os.path.join(detached_parent, "wt")
        git("worktree", "add", "-q", "-b", "wtbranch", wt_path, cwd=repo)
        # 分支名 = 任务号的 active worktree（路径在外，检验分支名保护）。
        elsewhere = os.path.join(base, "elsewhere")
        os.makedirs(elsewhere)
        git("worktree", "add", "-q", "-b", "m" "20-qemu-901",
            os.path.join(elsewhere, "wt"), cwd=repo)
        os.makedirs(os.path.join(tmp_root, "m" "20-qemu-901"))
        for name in (
            "m" "20-qemu-901", "m" "20-detached-904", f"{tid_in_use}-clean",
            tid_verified, tid_ledger, "stale-dir",
        ):
            p = os.path.join(tmp_root, name)
            os.makedirs(p, exist_ok=True)
        for name in (tid_verified, f"{tid_in_use}-clean"):
            os.makedirs(os.path.join(private, name), exist_ok=True)
        old = time.time() - 5 * 3600
        for root in (tmp_root, private):
            for name in os.listdir(root):
                p = os.path.join(root, name)
                if os.path.isdir(p):
                    for dirpath, dirnames, _ in os.walk(p):
                        for d in dirnames:
                            os.utime(os.path.join(dirpath, d), (old, old))
                    os.utime(p, (old, old))

        targets, err = collect_targets(repo, tmp_root, private, 2.0, False, False, refs=set())
        names = {os.path.basename(p) for p in targets}
        expected = {tid_verified, "stale-dir"}
        case("baseline: stale non-active dirs are candidates",
             err is None and names == expected,
             f"targets={sorted(names)} err={err!r}")

        names, paths = worktree_info(repo)
        case("active branch/path detection covers detached worktree path",
             "wtbranch" in names and os.path.realpath(wt_path) in paths,
             f"names={sorted(names)}")
        case("in-use task-book dir excluded (suffix dir)",
             f"{tid_in_use}-clean" not in names and f"{tid_in_use}-clean" not in {os.path.basename(p) for p in targets})
        case("ledger in-progress task excluded", tid_ledger not in {os.path.basename(p) for p in targets})
        case("verified task dir not excluded", tid_verified in {os.path.basename(p) for p in targets})
        case("private root candidates collected",
             os.path.join(private, tid_verified) in targets)

        non_git = os.path.join(base, "not-a-git-repo")
        os.makedirs(non_git)
        fail_targets, fail_err = collect_targets(non_git, tmp_root, private, 2.0, False, False, refs=set())
        case("git query failure refuses candidates", fail_targets == [] and bool(fail_err),
             f"targets={fail_targets} err={fail_err!r}")

        stub = os.path.join(base, "stub-bin")
        os.makedirs(stub)
        git_stub = os.path.join(stub, "git")
        with open(git_stub, "w", encoding="utf-8") as fh:
            fh.write("#!/usr/bin/env bash\necho 'git disabled' >&2\nexit 128\n")
        os.chmod(git_stub, 0o755)
        keep_dir = os.path.join(tmp_root, "stale-dir")
        env = dict(os.environ, PATH=stub + os.pathsep + os.environ.get("PATH", ""))
        proc = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--apply",
             "--repo", repo, "--tmp-root", tmp_root, "--private-root", private,
             "--hours", "2"],
            capture_output=True, text=True, env=env,
        )
        case("CLI refuses --apply on git failure (rc=2, nothing deleted)",
             proc.returncode == 2 and os.path.isdir(keep_dir),
             f"rc={proc.returncode} keep={os.path.isdir(keep_dir)}")

        # 隔离 fixture 的 --apply 只删非活动目录，不碰活动/在用目录。
        proc = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--apply",
             "--repo", repo, "--tmp-root", tmp_root, "--private-root", private,
             "--hours", "2"],
            capture_output=True, text=True,
        )
        case("CLI --apply removes stale fixture dirs and keeps active/private in-use",
             proc.returncode == 0
             and not os.path.isdir(os.path.join(tmp_root, tid_verified))
             and not os.path.isdir(os.path.join(tmp_root, "stale-dir"))
             and os.path.isdir(os.path.join(tmp_root, tid_ledger))
             and os.path.isdir(os.path.join(private, f"{tid_in_use}-clean"))
             and os.path.isdir(os.path.join(tmp_root, "m" "20-qemu-901")),
             f"rc={proc.returncode}")

    print("clean_stale_tmp --self-test: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hours", type=float, default=2.0)
    ap.add_argument("--apply", action="store_true", help="真的删除（默认 dry-run）")
    ap.add_argument("--private-only", action="store_true")
    ap.add_argument("--tmp-only", action="store_true")
    ap.add_argument("--repo", default=None, help="测试/sandbox 覆盖（任务书/台账来源）")
    ap.add_argument("--tmp-root", default=None, help="测试/sandbox 覆盖")
    ap.add_argument("--private-root", default=None, help="测试/sandbox 覆盖")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()

    tmp_root = args.tmp_root or TMP_ROOT
    private = args.private_root or PRIVATE
    targets, err = collect_targets(
        Path(args.repo or REPO), tmp_root, private, args.hours,
        args.private_only, args.tmp_only
    )
    if err is not None:
        print(f"clean_stale_tmp: refusing to delete: cannot list active worktrees: {err}",
              file=sys.stderr)
        return 2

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
