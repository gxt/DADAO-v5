#!/usr/bin/env python3
"""longrace.py — longrace 编排（预构建 + 覆盖矩阵 + 单例筛选）。

与旧版（的成员级顺序编排）相比，本版把三件事分开：

1. **预构建在longrace 窗口外**（``--prebuild``）：组件与测试用例各自计墙钟、
   落产物 sha256 到 ``build.tsv``；``--variant fast`` 的 gem5 行标注
   「无断言」。
2. **单例探查与筛选**（``--probe`` / ``--singleton-json``）：每成员先测一个
   代表 case 的墙钟，按引擎档位阈值（QEMU 30 min / gem5 60 min / RTL
   120 min）把成员分入 longrace 集合与 marathon 集合；marathon 清单单独落
   ``marathon.tsv``，不进 longrace 报告。
3. **longrace执行**：只跑测试、不再构建；报告补 case 级墙钟、verdict、
   环境/引擎/套件、构建时长、marathon 清单、commit 与四产物 sha256。
   成员级兜底 timeout = **该成员上一次成功 wall_s × 3**（`--timeout-factor`
   2–3）；无历史（首次跑）用 4 h 保守默认，报告 `timeout_basis=default`；
   超时 rc=124、`TIMEOUT` 单列，不并 FAIL。单例超时仍由各套件 runner 管。

报告目录（``<test-artifacts>/longrace/<date>/``）：

    manifest.tsv   scope<TAB>suite<TAB>rc<TAB>log
    cases.tsv      env engine suite case wall_s verdict verdict_norm source ...
    members.tsv    env engine suite cases wall_s longest_case_s mean_case_s ...
                   ... pass fail blocked timeout excluded known_fail status
    marathon.tsv   env engine suite case singleton_s threshold_s engine_class cause
    coverage.tsv   env engine suite status reason
    excluded.tsv   scope suite case reason（CASE_EXCLUDE 逐 case 剔除名单）
    build.tsv      预构建行（item kind wall_s rc sha256 log）
    meta.json      commit / 四产物 sha256 / 预算 / 阈值 / PENDING_DEP
    run.log        human summary

``--dry-run`` 只打印矩阵，不执行；``--member scope:suite=cmd`` 保留旧单成员
模式（跳过预构建与单例门控，供接线冒烟）。脏工作树（任何未跟踪/已修改
文件）时拒绝启动（rc=3）；``--self-test`` 用临时 git 仓库验证绿/红/注入/
预算/脏树五类路径。私有工作区固定为 ``<repo>/.longrace``（source/build/logs），预构建默认清空
重建、``--keep`` 复用；所有成员/预构建/marathon 日志落 ``.longrace/logs/``。

``--marathon list|run`` 复用同一筛选：list 打印超阈值
清单，run 只执行该集合（报告落 ``<test-artifacts>/marathon/<date>/``），
供用户单独启动长尾。
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE / "lib"))
sys.path.insert(0, str(_REPO_ROOT / "sdd" / "flow"))
import case_ids  # noqa: E402
import longrace_matrix as matrix  # noqa: E402
import longrace_sched  # noqa: E402
import report_io  # noqa: E402
import run_group  # noqa: E402
import writer_guard  # noqa: E402

HEADER = report_io.HEADER
# longrace manifest adds the per-member case coverage: catalog
# size and the number of items built from it (must be equal; checked at build).
MANIFEST_HEADER = report_io.HEADER + ["catalog", "items"]
COVERAGE_HEADER = ["env", "engine", "suite", "status", "reason",
                   "catalog", "items"]
TIMEOUT_RC = 124
DIRTY_RC = 3
DEFAULT_MEMBER_TIMEOUT_S = 4 * 3600   # first run: conservative ceiling
DEFAULT_TIMEOUT_FACTOR = 3.0          # last successful wall × factor (2–3 allowed)


# ---------------------------------------------------------------------------
# basic helpers
# ---------------------------------------------------------------------------

def utc_now() -> str:
    return report_io.utc_now()


def today() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d-%H")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args],
                          capture_output=True, text=True)


def git_head(repo: Path) -> str:
    res = git(repo, "rev-parse", "HEAD")
    return res.stdout.strip() if res.returncode == 0 else ""


def dirty_entries(repo: Path) -> list[str]:
    """Tracked changes and untracked files (``--untracked-files=all``)."""
    res = git(repo, "status", "--porcelain=v1", "--untracked-files=all")
    if res.returncode != 0:
        return [f"<git status rc={res.returncode}>"]
    return [ln for ln in res.stdout.splitlines() if ln.strip()]


def run_cmd(cmd: str, repo: Path, log: Path, timeout: int | None = None,
            leaks: list[int] | None = None) -> int:
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w") as fh:
        if timeout is None:
            return subprocess.call(["bash", "-lc", cmd], cwd=repo,
                                   stdout=fh, stderr=subprocess.STDOUT)
        proc = subprocess.Popen(["bash", "-lc", cmd], cwd=repo,
                                stdout=fh, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            return proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            survivors = run_group.kill_tree(proc.pid, 2.0, proc)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            if leaks is not None:
                leaks.extend(survivors)
            fh.write(f"\nlongrace: TIMEOUT after {timeout}s "
                     f"(process tree killed)\n")
            if survivors:
                fh.write("longrace: LEAK leftover pid(s) %s\n" % survivors)
            fh.flush()
            return TIMEOUT_RC


def thresholds_from_args(values: list[str] | None) -> dict[str, int]:
    """``--threshold key=seconds``：key 先按引擎档（qemu/gem5/rtl），再按套件。"""
    out = dict(matrix.DEFAULT_THRESHOLDS)
    for item in values or []:
        try:
            key, raw = item.split("=", 1)
            out[key.strip()] = int(float(raw))
        except ValueError:
            raise SystemExit(f"ERROR: --threshold 需形如 key=seconds，得到 {item!r}")
    return out


def threshold_for(member: matrix.Member, thresholds: dict[str, int]) -> int:
    return int(thresholds.get(member.suite,
                              thresholds.get(member.engine_class, 0)))


# ---------------------------------------------------------------------------
# case-level collection
# ---------------------------------------------------------------------------

def _num(value) -> float | None:
    try:
        return round(float(value), 3)
    except (TypeError, ValueError):
        return None


def collect_cases(schema: str, path: Path,
                  not_before: float | None = None) -> list[dict]:
    """Read one member's per-case JSON; never invent a verdict or a wall.

    ``not_before`` rejects an artifact that predates this run: a stale JSON
    left by an earlier round must never be judged as this round's result.
    """
    if not path.is_file():
        return []
    if not_before is not None:
        try:
            if path.stat().st_mtime_ns < int(float(not_before) * 1_000_000_000) - 1_000_000:
                return []
        except (OSError, ValueError):
            return []
    try:
        doc = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return []
    return collect_cases_doc(schema, doc)


def collect_cases_doc(schema: str, doc: dict) -> list[dict]:
    """Same as :func:`collect_cases` but from an already-parsed JSON doc."""
    rows: list[dict] = []
    if schema == "inst":
        for rec in doc.get("records", []):
            walls = [_num(v.get("wall_s")) for v in
                     (rec.get("platforms") or {}).values()]
            walls = [w for w in walls if w is not None]
            rows.append({"case": rec.get("file") or rec.get("name", "?"),
                         "wall_s": max(walls) if walls else None,
                         "verdict": "PASS" if rec.get("ok") else "FAIL"})
    elif schema in ("embench", "ansibench"):
        for rec in doc.get("cases", []):
            wall = _num(rec.get("run_seconds", rec.get("seconds")))
            verdict = rec.get("klass") or rec.get("status") or "?"
            # Prefer the id the driver already emitted: the
            # consumers must not re-spell it (``crc32`` / ``crc32/O2`` /
            # ``crc32(-O2)`` used to leak into cases.tsv).  Only a record that
            # carries no id is given the canonical embench form.
            name = rec.get("case") or rec.get("case_id")
            if not name:
                bench = rec.get("benchmark") or rec.get("name")
                opt = rec.get("opt")
                name = (case_ids.embench_case_id(bench, opt)
                        if schema == "embench" and bench and opt else bench)
            rows.append({"case": name, "wall_s": wall, "verdict": verdict})
    elif schema == "picolibc":
        for rec in doc.get("results", []):
            rows.append({"case": rec.get("name", "?"),
                         "wall_s": _num(rec.get("seconds")),
                         "verdict": rec.get("status", "?")})
    elif schema == "libc":
        for rec in doc.get("cases", []):
            rows.append({"case": rec.get("case", "?"),
                         "wall_s": _num(rec.get("run_seconds")),
                         "verdict": rec.get("klass", "?")})
    elif schema == "llvm":
        for rec in doc.get("cases", []):
            rows.append({"case": rec.get("case", "?"),
                         "wall_s": _num(rec.get("seconds")),
                         "verdict": rec.get("klass", "?")})
    elif schema == "arch":
        grouped: dict[str, list] = {}
        for rec in doc.get("results", []):
            grouped.setdefault(rec.get("case", "?"), []).append(rec)
        for name, recs in grouped.items():
            ok = all(r.get("verdict") in ("PASS", "GAP") for r in recs)
            rows.append({"case": name, "wall_s": None,
                         "verdict": "PASS" if ok else "FAIL"})
    elif schema == "suite":
        for rec in doc.get("cases", []):
            rows.append({"case": rec.get("id", "?"), "wall_s": None,
                         "verdict": rec.get("verdict", "?")})
    return rows


def _verdict_for_rc(rc: int) -> str:
    return "PASS" if rc == 0 else ("TIMEOUT" if rc == TIMEOUT_RC else "FAIL")


def _blocked_known_fail_rc1(cases: list[dict]) -> bool:
    """True when driver rc=1 is explained by blocked/known-fail verdicts.

    blocked/known-fail cases are non-red but may make a driver exit 1; without
    such a verdict (e.g. all-PASS JSON) rc=1 stays a failure.
    """
    if not cases:
        return False
    counts = longrace_sched.verdict_counts(cases)
    return (counts["fail"] == 0 and counts["timeout"] == 0
            and (counts["blocked"] > 0 or counts["known_fail"] > 0))


def member_final_status(counts: dict, recs: list[dict]) -> str:
    """Member status from verdict counts + worker records (single place).

    * a leftover pid after the process-tree kill is a tooling failure => FAIL;
    * driver rc outside {0,124} is a failure => FAIL, unless the worker
      explained it as NOT-APPLICABLE (missing source tree on that node) or
      rc=1 is explained by blocked/known-fail cases with no fail verdict.
    """
    status = longrace_sched.member_status(counts)
    if any(r.get("timeout") for r in recs) and status == "PASS":
        status = "TIMEOUT"
    if any(r.get("leaks") for r in recs):
        status = "FAIL"
    for r in recs:
        if r.get("not_applicable"):
            continue
        rc = int(r.get("rc", 0))
        if rc in (0, TIMEOUT_RC):
            continue
        if rc == 1 and _blocked_known_fail_rc1(r.get("cases") or []):
            continue
        status = "FAIL"
    return status


def _rec_case_rows(rec: dict) -> list[dict]:
    """Normalise a worker record's ``cases`` to ``{case,wall_s,verdict}``.

    The l3 worker emits ``id``/``ok``/``verdict``; the schema-aware fallback
    (``collect_cases_doc``) emits ``case``/``verdict``.  Both are accepted so a
    member-level run still fills ``cases.tsv`` on an empty first round.
    """
    rows: list[dict] = []
    for c in rec.get("cases") or []:
        cid = c.get("id", c.get("case"))
        if not cid:
            continue
        verdict = c.get("verdict") or ("PASS" if c.get("ok") else
                                       ("TIMEOUT" if c.get("timeout")
                                        else "FAIL"))
        rows.append({"case": cid, "wall_s": c.get("wall_s"),
                     "verdict": verdict})
    return rows


# ---------------------------------------------------------------------------
# prebuild
# ---------------------------------------------------------------------------

# 三条硬裁定（用户 2026-12-06）：
#   SHARED_FROM_DADAO = {llvm, musl, picolibc} —— 只读复用 `.dadao` 已安装内容
#     （md5 锁），**不在 longrace 重建**；
#   PRIVATE_BUILD = {linux, busybox, qemu, gem5, chipyard} —— longrace 在
#     `.longrace/source|build` 真构建，**不引用共享 `.work` 产物**；
#   `.longrace` 内**不得出现 `.work` 引用**（软链/路径/报告字段），启动扫描
#   fail-closed。软链指向 `.dadao` 稳定路径与主工作树，绝不指向任务 worktree
#   （首轮断链根因：指向已删除的 worktree）。
# sysroot 命名按 musl → `.dadao/dadao-linux-musl`，
# picolibc → `.dadao/dadao-unknown-elf`（不再使用 `.dadao/picolibc`）。
SHARED_LINKS = (
    ("source/llvm", ".dadao/host-tools"),
    ("build/llvm", ".dadao/cross-toolchain"),
    ("source/musl", ".dadao/dadao-linux-musl"),
    ("source/picolibc", ".dadao/dadao-unknown-elf"),
)
SHARED_ARTIFACTS = (
    ".dadao/cross-toolchain/bin/clang",
    ".dadao/cross-toolchain/bin/lld",
    ".dadao/host-tools/bin/lli",
)
PRIVATE_PATHS = (
    "source/linux", "source/busybox", "source/qemu", "source/gem5",
    "source/chipyard", "build/linux", "build/busybox", "build/qemu",
    "build/gem5", "build/chipyard",
)


def main_worktree(repo: Path) -> Path:
    """First worktree in ``git worktree list`` — the stable producer root."""
    res = git(repo, "worktree", "list", "--porcelain")
    if res.returncode == 0:
        for line in res.stdout.splitlines():
            if line.startswith("worktree "):
                return Path(line.split(" ", 1)[1])
    return repo


def _md5(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_shared_workspace(repo: Path) -> dict:
    """Point toolchain links at the main worktree and lock them by md5.

    Fail-closed: a broken link or missing product names the path instead of
    letting a runner fail later with a silent rc=2.  Legacy private copies
    (llvm/musl) under ``.longrace`` are replaced by links (read-only reuse).
    """
    ws = repo / ".longrace"
    ws.mkdir(parents=True, exist_ok=True)
    main = main_worktree(repo)
    if not (main / ".dadao" / "cross-toolchain").is_dir():
        # Self-test / minimal tree: no producer toolchain to reuse.
        return {"main_worktree": str(main), "available": False,
                "shared_links": [], "shared_artifacts": [], "private": []}
    allowed = {rel for rel, _ in SHARED_LINKS}
    # Drop legacy `.work` shortcuts (busybox/llvm-project from older layouts).
    for sub in ("source", "build"):
        base = ws / sub
        if not base.is_dir():
            continue
        for child in list(base.iterdir()):
            rel = "%s/%s" % (sub, child.name)
            if rel in allowed or not child.is_symlink():
                continue
            target = os.readlink(child)
            if "/.work/" in target or target.startswith(".work/"):
                child.unlink()
    links = []
    for rel, target_rel in SHARED_LINKS:
        target = Path(os.path.realpath(main / target_rel))
        link = ws / rel
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink():
            if Path(os.path.realpath(link)) != target:
                link.unlink()
                link.symlink_to(target)
        elif link.exists():
            # A real private copy/dir from an older layout: replace with a link
            # (only inside .longrace; never touches the shared tree).
            shutil.rmtree(link)
            link.symlink_to(target)
        else:
            link.symlink_to(target)
        if not link.exists():
            raise SystemExit(
                "check-longrace: FAIL — 共享软链不可解析：%s -> %s（缺 %s）"
                % (link, target, target_rel))
        links.append({"link": str(link), "target": str(target),
                      "md5": _md5(target) if target.is_file() else ""})
    artifacts = []
    for rel in SHARED_ARTIFACTS:
        path = main / rel
        if not path.exists():
            raise SystemExit(
                "check-longrace: FAIL — 共享工具链缺 %s（B 方案只读复用）" % rel)
        artifacts.append({"path": str(path), "md5": _md5(path)})
    work_refs = scan_no_work_refs(ws)
    if work_refs:
        raise SystemExit(
            "check-longrace: FAIL — `.longrace` 内存在 `.work` 引用（硬裁定 3）："
            + "; ".join(work_refs[:8]))
    return {"main_worktree": str(main), "shared_links": links,
            "shared_artifacts": artifacts, "private": list(PRIVATE_PATHS),
            "work_refs": "none (symlinks scanned; runtime logs excluded)"}


def scan_no_work_refs(ws: Path) -> list[str]:
    """Reject ``.work`` in the parts of ``.longrace`` that drive execution.

    Criterion (reviewer round 1): **symlinks and generated scripts/paths** must
    not contain ``.work``.  Upstream sources under ``source/`` (read-only) and
    runtime logs/evidence under ``logs/`` are exempt historical text; generated
    build wrappers (e.g. ``build/**/cc-ltp.sh``) are not.
    """
    bad = []
    for path in ws.rglob("*"):
        rel = path.relative_to(ws)
        top = rel.parts[0] if rel.parts else ""
        if top == "logs" or top == "source":
            if path.is_symlink():
                target = os.readlink(path)
                if "/.work/" in target or target.startswith(".work/"):
                    bad.append("%s -> %s" % (rel, target))
            continue
        if path.is_symlink():
            target = os.readlink(path)
            if "/.work/" in target or target.startswith(".work/"):
                bad.append("%s -> %s" % (rel, target))
            continue
        if path.is_file() and path.suffix in (".sh", ".py", ".mk"):
            try:
                if path.stat().st_size > 2_000_000:
                    continue
                text = path.read_text(errors="ignore")
            except OSError:
                continue
            if "/.work/" in text:
                bad.append("%s (script references .work)" % rel)
    return bad


def reset_workspace(repo: Path, keep: bool) -> Path:
    """Fresh longrace workspace unless ``--keep``.

    Every launch starts from an empty ``.longrace/{source,build,logs,tmp}`` and
    rebuilds in place (user 2026-12-05); ``--keep`` reuses the previous one.
    Shared toolchain links (musl/busybox/llvm) are re-established afterwards.
    """
    ws = repo / ".longrace"
    if not keep:
        for sub in ("source", "build", "logs", "tmp"):
            shutil.rmtree(ws / sub, ignore_errors=True)
    ws.mkdir(parents=True, exist_ok=True)
    (ws / "source").mkdir(parents=True, exist_ok=True)
    (ws / "build").mkdir(parents=True, exist_ok=True)
    ensure_shared_workspace(repo)
    return ws


def cmd_prebuild(args: argparse.Namespace, repo: Path, date: str) -> int:
    out_dir = Path(args.prebuild_dir) if args.prebuild_dir else (
        repo / ".dadao" / "tests" / "prebuild" / date)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_dir = (Path(args.log_dir) if getattr(args, "log_dir", None)
               else repo / ".longrace" / "logs" / "prebuild")
    log_dir.mkdir(parents=True, exist_ok=True)
    selected = None
    if args.only:
        selected = {x.strip() for x in args.only.split(",") if x.strip()}
        unknown = selected - {row["name"] for row in matrix.PREBUILD}
        if unknown:
            sys.stderr.write(f"ERROR: --only 未知预构建项：{sorted(unknown)}\n")
            return 2
    if not getattr(args, "prebuild_plan", False):
        reset_workspace(repo, getattr(args, "keep", False))
    (repo / ".longrace" / "logs" / "prebuild").mkdir(parents=True,
                                                     exist_ok=True)
    (repo / matrix.WORK / "prebuild").mkdir(parents=True, exist_ok=True)
    rows = []
    variant_note = ""
    if args.variant == "fast":
        variant_note = "无断言"
    for item in matrix.PREBUILD:
        if selected is not None and item["name"] not in selected:
            continue
        cmd = item["cmd"]
        artifacts = item.get("artifacts", [])
        if item["name"] == "gem5" and args.variant == "fast":
            cmd = item.get("cmd_fast", cmd)
            artifacts = item.get("artifacts_fast", artifacts)
        log = log_dir / f"longrace-build-{item['name']}.log"
        note = ""
        if item["name"] == "gem5":
            note = (f"  target=build/DADAO/gem5.{args.variant}"
                    + (f" [{variant_note}]" if args.variant == "fast" else ""))
        print(f"longrace-prebuild: [{item['name']}] $ {cmd}{note}", flush=True)
        if getattr(args, "prebuild_plan", False):
            continue
        if item.get("manual"):
            sha = {}
            for rel in item.get("artifacts", []):
                path = Path(rel) if Path(rel).is_absolute() else repo / rel
                sha[rel] = sha256_file(path) if path.is_file() else ""
            rows.append({"item": item["name"], "kind": item["kind"],
                         "cmd": cmd, "wall_s": 0.0, "rc": 0,
                         "status": "SHARED" if item.get("shared") else "MANUAL",
                         "shared": bool(item.get("shared")),
                         "private": bool(item.get("private")),
                         "reason": item["manual"], "variant": "",
                         "assertions": "", "sha256": sha, "log": str(log)})
            continue
        # Force a real rebuild: remove the suite work dir and old artifacts,
        # so every row's mtime/sha is produced by this run (never reused).
        rebuild = item.get("rebuild", "")
        if rebuild:
            shutil.rmtree(repo / rebuild, ignore_errors=True)
        before_glob = {}
        for rel in artifacts:
            if any(ch in rel for ch in "*?["):
                before_glob[rel] = {
                    str(p.relative_to(repo))
                    for p in repo.glob(rel) if p.is_file()}
            else:
                (repo / rel).unlink(missing_ok=True)
        started = time.monotonic()
        retries = 0
        rc = run_cmd(cmd, repo, log)
        while rc == 75 and retries < 6:
            retries += 1
            with log.open("a") as fh:
                fh.write(f"\nlongrace-prebuild: writer-guard busy; "
                         f"retry {retries}/6 after 20s\n")
            time.sleep(20)
            rc = run_cmd(cmd, repo, log)
        wall = round(time.monotonic() - started, 3)
        concrete_artifacts: list[str] = []
        for rel in artifacts:
            if any(ch in rel for ch in "*?["):
                matches = sorted(str(p.relative_to(repo))
                                 for p in repo.glob(rel) if p.is_file())
                fresh = [m for m in matches if m not in before_glob.get(rel, set())]
                pick = (fresh or matches)
                concrete_artifacts.append(pick[-1] if pick else "")
            else:
                concrete_artifacts.append(rel)
        rows.append({"item": item["name"], "kind": item["kind"],
                     "cmd": cmd, "wall_s": wall, "rc": rc,
                     "status": "OK" if rc == 0 else "FAIL",
                     "shared": bool(item.get("shared")),
                     "private": bool(item.get("private")),
                     "reason": f"retries={retries}" if retries else "", 
                     "variant": args.variant if item["name"] == "gem5" else "",
                     "assertions": variant_note if item["name"] == "gem5" and
                     args.variant == "fast" else "release+assertions",
                     "artifact_paths": concrete_artifacts,
                     "note": item.get("rebuilt_by", ""),
                     "sha256": {},
                     "log": str(log)})
    if getattr(args, "prebuild_plan", False):
        return 0
    # F8: hash every artifact **after all rows have run**.  A later suite may
    # rebuild a component product (e.g. linux-kselftest regenerates vmlinux via
    # the K6 config slice); recording at row time would be stale.
    for row in rows:
        if row.get("status") == "MANUAL":
            continue
        for rel in row.get("artifact_paths", []):
            if not rel:
                continue
            path = Path(rel)
            if not path.is_absolute():
                path = repo / rel
            row["sha256"][rel] = sha256_file(path) if path.is_file() else ""
    build_tsv = out_dir / "build.tsv"
    lines = ["item\tkind\twall_s\trc\tvariant\tartifacts_sha256\tlog\tstatus\tnote"]
    for row in rows:
        lines.append("\t".join([
            row["item"], row["kind"], str(row["wall_s"]), str(row["rc"]),
            row["variant"] or "-",
            ";".join(f"{k}={v}" for k, v in row["sha256"].items()),
            row["log"], row.get("status", ""), row.get("note", "")]))
    build_tsv.write_text("\n".join(lines) + "\n")
    (out_dir / "build.json").write_text(
        json.dumps({"schema": "longrace-prebuild/1", "git_commit": git_head(repo),
                    "rows": rows}, ensure_ascii=False, indent=2) + "\n")
    print(f"longrace-prebuild: {len(rows)} row(s) -> {out_dir}", flush=True)
    return 0 if all(r["rc"] == 0 for r in rows) else 1


def load_member_history(longrace_root: Path) -> dict[tuple[str, str, str],
                                                     tuple[float, str]]:
    """Last successful member wall per ``(env, engine, suite)``.

    Reads ``<longrace_root>/<date>/members.tsv`` newest-date-last; only
    ``status == PASS`` rows with a positive numeric ``wall_s`` qualify.  The
    date is returned so the report can name the baseline it used.
    """
    hist: dict[tuple[str, str, str], tuple[float, str]] = {}
    if not longrace_root.is_dir():
        return hist
    for date_dir in sorted(p for p in longrace_root.iterdir() if p.is_dir()):
        path = date_dir / "members.tsv"
        if not path.is_file():
            continue
        lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
        if not lines:
            continue
        header = lines[0].split("\t")
        try:
            i_env, i_eng, i_suite = (header.index("env"), header.index("engine"),
                                     header.index("suite"))
            i_wall, i_status = header.index("wall_s"), header.index("status")
        except ValueError:
            continue
        for ln in lines[1:]:
            cols = ln.split("\t")
            if len(cols) <= max(i_env, i_eng, i_suite, i_wall, i_status):
                continue
            if cols[i_status] != "PASS":
                continue
            try:
                wall = float(cols[i_wall])
            except ValueError:
                continue
            if wall <= 0:
                continue
            hist[(cols[i_env], cols[i_eng], cols[i_suite])] = (wall,
                                                               date_dir.name)
    return hist


def member_timeout(m: matrix.Member,
                   history: dict[tuple[str, str, str], tuple[float, str]],
                   factor: float) -> tuple[int, str]:
    """``(timeout_s, timeout_basis)`` for one member.

    ``basis`` is ``history:<date>:wall=<s>`` when a previous PASS exists, else
    ``default`` (4 h) for the first run.
    """
    rec = history.get((m.env, m.engine, m.suite))
    if rec is not None:
        wall, date = rec
        return max(1, int(round(wall * factor))), \
            f"history:{date}:wall={wall:g}s"
    return DEFAULT_MEMBER_TIMEOUT_S, "default"


def plan(members: list[matrix.Member],
         singletons: dict[tuple[str, str], dict],
         thresholds: dict[str, int],
         only: set[tuple[str, str]] | None = None,
         include_always_run: bool = True):
    """Split members into longrace set / marathon / unprobed.

    Returns ``(run_keys, marathon_rows, unprobed)``.  A member without a measured
    singleton is fail-closed (never silently assumed fast).
    """
    run_keys: set[tuple[str, str]] = set()
    marathon_rows: list[list] = []
    unprobed: list[str] = []
    for m in members:
        if m.pending_dep:
            continue
        if only is not None and m.key not in only:
            continue
        if m.always_run:
            if include_always_run:
                run_keys.add(m.key)
            continue
        if getattr(m, "marathon_reason", ""):
            # 用户/矩阵显式裁定：常规轮次不跑，归 marathon（m20-testcases-…）。
            marathon_rows.append([m.env, m.engine, m.suite, m.singleton_case,
                                  "-", threshold_for(m, thresholds),
                                  m.engine_class, m.marathon_reason])
            continue
        rec = singletons.get(m.key)
        t = threshold_for(m, thresholds)
        if rec is None:
            unprobed.append(f"{m.scope}:{m.suite}")
            continue
        try:
            seconds = float(rec.get("seconds"))
        except (TypeError, ValueError):
            unprobed.append(f"{m.scope}:{m.suite} (no numeric singleton)")
            continue
        # A probe that ran but returned rc!=0 still yields a usable wall clock
        # (the member itself may legitimately fail).  Keep it selectable and let
        # the member's own run report the real verdict.
        if seconds >= t:
            marathon_rows.append([m.env, m.engine, m.suite, rec.get("case", ""),
                              rec.get("seconds"), t, m.engine_class,
                              "singleton >= threshold"])
        else:
            run_keys.add(m.key)
    return run_keys, marathon_rows, unprobed


def _parse_only(values: list[str] | None) -> set[tuple[str, str]] | None:
    if not values:
        return None
    out = set()
    for raw in values:
        try:
            scope, suite = raw.split(":", 1)
        except ValueError:
            raise SystemExit(
                f"ERROR: --only-member 需形如 scope:suite，得到 {raw!r}")
        out.add((scope, suite))
    return out


def cmd_marathon(args: argparse.Namespace, repo: Path,
                 members: list[matrix.Member], thresholds: dict[str, int],
                 date: str) -> int:
    """List or run the over-threshold long-tail set (user-started).

    ``list`` prints one row per over-threshold member; ``run`` executes exactly
    that set into ``<root>/marathon/<date>/``.  ``--member`` overrides the set
    (same shape as longrace), so a single member can be listed/run for smoke.
    """
    if args.member:
        overrides = [parse_member(raw) for raw in args.member]
        fake = [matrix.Member(env="override", engine="override", suite=suite,
                              cmd=cmd, singleton_cmd=cmd,
                              engine_class="qemu", singleton_case="override",
                              scope_name=scope)
                for scope, suite, cmd in overrides]
        keys = {m.key for m in fake}
        rows = [["override", "override", m.suite, m.singleton_case, "", "",
                 m.engine_class, "member override"] for m in fake]
        selected = fake
        unprobed: list[str] = []
    else:
        if args.singleton_json is None:
            candidates = sorted(
                (repo / ".dadao" / "tests" / "prebuild").glob(
                    "*/singletons.json"))
            if candidates:
                args.singleton_json = str(candidates[-1])
        if args.singleton_json is None:
            sys.stderr.write(
                "marathon: FAIL — 需要 --singleton-json（单例墙钟）或 --member；"
                "先跑 `longrace.py --probe`。\n")
            return 2
        singletons = load_singletons(Path(args.singleton_json))
        keys, rows, unprobed = plan(members, singletons, thresholds,
                                    _parse_only(args.only_member),
                                    include_always_run=False)
        by_key = {m.key: m for m in members}
        selected = [by_key[k] for k in keys]
        if unprobed:
            sys.stderr.write(
                "marathon: FAIL — 有成员缺少单例墙钟（fail-closed）："
                + ", ".join(unprobed) + "\n")
            return 2
    if args.marathon == "list":
        log_path = repo / ".longrace" / "logs" / "marathon-list.tsv"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("w") as fh:
            fh.write("env\tengine\tsuite\tcase\tsingleton_s\t"
                     "threshold_s\tengine_class\tcause\n")
            for row in rows:
                fh.write("\t".join("" if c is None else str(c)
                                    for c in row) + "\n")
        print(f"marathon: {len(rows)} case/member(s) over threshold")
        print("env\tengine\tsuite\tcase\tsingleton_s\tthreshold_s\t"
              "engine_class\tcause")
        for row in rows:
            print("\t".join("" if c is None else str(c) for c in row))
        return 0
    root = Path(args.root) if args.root else repo / ".dadao" / "tests"
    report = root / "marathon" / date
    if report.exists() and any(report.iterdir()) and not args.allow_overwrite:
        sys.stderr.write(
            f"marathon: FAIL — 报告目录已存在（同日不覆盖）：{report}\n")
        return 2
    prebuild_dir = Path(args.prebuild_dir) if args.prebuild_dir else None
    guard = writer_guard.start_guard(args, writer_guard.default_reader_paths(),
                                     label="marathon")
    rc = run_longrace(repo, report, selected, keys, thresholds,
                      int(args.budget_hours * 3600), prebuild_dir,
                      args.singleton_json or "member-override", args.machine,
                      Path(args.log_dir) if args.log_dir
                      else repo / ".longrace" / "logs" / "marathon",
                      args.allow_dirty, rows, args.gem5_opt_wall,
                      args.gem5_fast_wall, command="make marathon",
                      timeout_factor=args.timeout_factor)
    if not writer_guard.finish_guard(guard):
        return rc or 1
    return rc


# ---------------------------------------------------------------------------
# singleton probe
# ---------------------------------------------------------------------------

def cmd_probe(args: argparse.Namespace, repo: Path) -> int:
    out = Path(args.probe_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    log_dir = repo / ".longrace" / "logs" / "probe"
    log_dir.mkdir(parents=True, exist_ok=True)
    measured = []
    for m in matrix.DEFAULT_MEMBERS:
        if m.pending_dep or m.always_run:
            continue
        log = log_dir / f"probe-{m.scope}-{m.suite}.log"
        print(f"longrace-probe: [{m.scope}:{m.suite}] $ {m.singleton_cmd}",
              flush=True)
        started = time.monotonic()
        rc = run_cmd(m.singleton_cmd, repo, log, args.probe_timeout)
        wall = round(time.monotonic() - started, 3)
        measured.append({"scope": m.scope, "suite": m.suite,
                         "case": m.singleton_case, "basis": m.singleton_basis,
                         "seconds": wall, "rc": rc, "log": str(log)})
    out.write_text(json.dumps(
        {"schema": "longrace-singletons/1", "git_commit": git_head(repo),
         "measured": measured}, ensure_ascii=False, indent=2) + "\n")
    print(f"longrace-probe: {len(measured)} member(s) -> {out}", flush=True)
    return 0 if all(r["rc"] == 0 for r in measured) else 1


def load_singletons(path: Path) -> dict[tuple[str, str], dict]:
    if not path.is_file():
        return {}
    doc = json.loads(path.read_text())
    out = {}
    for rec in doc.get("measured", []):
        out[(rec["scope"], rec["suite"])] = rec
    return out


# ---------------------------------------------------------------------------
# longrace run
# ---------------------------------------------------------------------------

def parse_member(raw: str) -> tuple[str, str, str]:
    try:
        key, cmd = raw.split("=", 1)
        scope, suite = key.split(":", 1)
    except ValueError:
        raise SystemExit(f"ERROR: --member 需形如 scope:suite=cmd，得到 {raw!r}")
    if not scope or not suite or not cmd.strip():
        raise SystemExit(f"ERROR: --member 字段为空：{raw!r}")
    return scope, suite, cmd


def _write_tsv(path: Path, header: list[str], rows: list[list]) -> None:
    lines = ["\t".join(header)]
    lines += ["\t".join("" if c is None else str(c) for c in row) for row in rows]
    path.write_text("\n".join(lines) + "\n")


def _execute_static(repo: Path, report: Path, members: list[matrix.Member],
                    run_keys: set[tuple[str, str]] | None,
                    thresholds: dict[str, int], history: dict,
                    log_dir: Path, timeout_factor: float):
    """Existing member-at-a-time path (``--scheduler static``)."""
    manifest_rows: list[list] = []
    case_rows: list[list] = []
    member_rows: list[list] = []
    for m in members:
        if m.pending_dep:
            continue
        if run_keys is not None and m.key not in run_keys:
            continue
        log = log_dir / f"longrace-{report.name}-{m.scope}-{m.suite}.log"
        print(f"check-longrace: [{m.scope}:{m.suite}] $ {m.cmd}  (log {log})",
              flush=True)
        timeout_s, timeout_basis = member_timeout(m, history, timeout_factor)
        src = None
        if m.case_source:
            src = Path(m.case_source)
            if not src.is_absolute():
                src = repo / m.case_source
            try:
                src.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                pass
        leaks: list[int] = []
        t0 = time.monotonic()
        run_started = time.time()
        rc = run_cmd(m.cmd, repo, log, timeout=timeout_s, leaks=leaks)
        wall = round(time.monotonic() - t0, 3)
        cases = []
        if src is not None:
            cases = collect_cases(m.case_schema, src, not_before=run_started)
        walls = [c["wall_s"] for c in cases if c["wall_s"] is not None]
        for c in cases:
            case_rows.append([m.env, m.engine, m.suite, c["case"],
                              c["wall_s"], c["verdict"],
                              longrace_sched.normalize_verdict(c["verdict"]),
                              m.case_source])
        counts = longrace_sched.verdict_counts(cases)
        status = (longrace_sched.member_status(counts) if cases
                  else ("PASS" if rc == 0 else
                        ("TIMEOUT" if rc == TIMEOUT_RC else "FAIL")))
        rc_forced_fail = False
        if leaks:
            status = "FAIL"
        elif rc == TIMEOUT_RC:
            status = "TIMEOUT"
        elif rc != 0 and not (rc == 1 and _blocked_known_fail_rc1(cases)):
            # 成员 rc≠0 必须红：per-case JSON 全 PASS 也不能掩盖异常退出。
            status = "FAIL"
            rc_forced_fail = True
        elif m.case_source and not cases:
            # 声明了 per-case 产物却在本轮没有新结果：不得把空集当 PASS。
            status = "FAIL"
        if rc_forced_fail and cases:
            with log.open("a", encoding="utf-8", errors="replace") as fh:
                fh.write("\nlongrace: member rc=%d with per-case JSON present; "
                         "status=FAIL\n" % rc)
        manifest_rc = (TIMEOUT_RC if status == "TIMEOUT"
                       else (1 if status == "FAIL" else 0))
        manifest_rows.append([m.scope, m.suite, manifest_rc, str(log), "", "1"])
        member_rows.append([
            m.env, m.engine, m.suite, len(cases), wall,
            max(walls) if walls else "", round(sum(walls) / len(walls), 3)
            if walls else "", m.engine_class, threshold_for(m, thresholds),
            timeout_s, timeout_basis,
            counts["pass"], counts["fail"], counts["blocked"],
            counts["timeout"], counts["excluded"], counts["known_fail"],
            status])
        print(f"check-longrace: [{m.scope}:{m.suite}] rc={rc} wall={wall}s "
              f"cases={len(cases)}", flush=True)
    return manifest_rows, case_rows, member_rows


def _case_history(root: Path) -> dict[tuple[str, str], list[tuple[str, float | None]]]:
    """Latest per-case wall per member from earlier ``cases.tsv`` reports."""
    hist: dict[tuple[str, str], dict[str, float | None]] = {}
    if not root.is_dir():
        return {}
    for date_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        path = date_dir / "cases.tsv"
        if not path.is_file():
            continue
        lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
        if not lines:
            continue
        header = lines[0].split("\t")
        try:
            i_env = header.index("env")
            i_eng = header.index("engine")
            i_suite = header.index("suite")
            i_case = header.index("case")
            i_wall = header.index("wall_s")
        except ValueError:
            continue
        need = max(i_env, i_eng, i_suite, i_case, i_wall)
        for line in lines[1:]:
            cols = line.split("\t")
            if len(cols) <= need:
                continue
            wall: float | None
            try:
                wall = float(cols[i_wall])
            except ValueError:
                wall = None
            key = (f"{cols[i_env]}-{cols[i_eng]}", cols[i_suite])
            hist.setdefault(key, {}).setdefault(cols[i_case], []).append(wall)
    out: dict[tuple[str, str], list[tuple[str, float | None]]] = {}
    for key, cases in hist.items():
        rows: list[tuple[str, float | None]] = []
        for case, walls in cases.items():
            vals = sorted(w for w in walls if w is not None)
            if not vals:
                rows.append((case, None))
                continue
            mid = len(vals) // 2
            median = (vals[mid] if len(vals) % 2
                      else (vals[mid - 1] + vals[mid]) / 2)
            rows.append((case, round(median, 3)))
        out[key] = rows
    return out


def _write_nodes_tsv(report: Path, sched_report: dict) -> None:
    rows = [["name", "transport", "cores", "vivado", "workers",
             "busy_peak", "items", "wall_s", "available",
             "unreachable_count", "parked", "deaths", "requeues"]]
    for node in sched_report.get("nodes", []):
        rows.append([node["name"], node["transport"], node["cores"],
                     str(node["vivado"]).lower(), node["workers"],
                     node["busy_peak"], node["items"], node["wall_s"],
                     str(node.get("available", True)).lower(),
                     node.get("unreachable_count", 0), node.get("parked", 0),
                     node["deaths"], node["requeues"]])
    _write_tsv(report / "nodes.tsv", rows[0], rows[1:])


def _write_workers_tsv(report: Path, sched_report: dict) -> None:
    """Worker table: node / worker_id / heartbeat / cases done / longest case."""
    header = ["worker_id", "node", "status", "hb_count", "heartbeat_age_s",
              "cases_done", "longest_case_s", "last_case", "current_case",
              "case_elapsed_s", "restarts", "deaths", "worker_dead",
              "heartbeat_lost", "worker_lost", "near_timeout", "requeues"]
    rows = []
    for worker in sched_report.get("workers", []):
        rows.append([worker["worker_id"], worker["node"], worker["status"],
                     worker["hb_count"], worker["heartbeat_age_s"],
                     worker["cases_done"], worker["longest_case_s"],
                     worker["last_case"], worker["current_case"],
                     worker["case_elapsed_s"], worker["restarts"],
                     worker["deaths"], worker["worker_dead"],
                     worker["heartbeat_lost"], worker["worker_lost"],
                     worker["near_timeout"], worker["requeues"]])
    _write_tsv(report / "workers.tsv", header, rows)


def _write_preflight_tsv(report: Path, rows: list[dict]) -> None:
    header = ["group", "desc", "rc", "wall_s", "status", "log", "lane"]
    _write_tsv(report / "preflight.tsv", header,
               [[r["group"], r["desc"], r["rc"], r["wall_s"], r["status"],
                 r["log"], r.get("lane", "")] for r in rows])


def _write_case_summary_tsv(report: Path, rows: list[dict]) -> None:
    header = ["member", "case", "attempts", "last_wall_s", "median_wall_s",
              "p95_wall_s", "max_wall_s", "timeouts", "threshold_s",
              "over_threshold", "verdict"]
    _write_tsv(report / "case_summary.tsv", header,
               [[r["member"], r["case"], r["attempts"], r["last_wall_s"],
                 r["median_wall_s"], r["p95_wall_s"], r["max_wall_s"],
                 r["timeouts"], r["threshold_s"],
                 str(r["over_threshold"]).lower(), r["verdict"]]
                for r in rows])


def _execute_workqueue(repo: Path, report: Path, members: list[matrix.Member],
                       run_keys: set[tuple[str, str]] | None,
                       thresholds: dict[str, int], history: dict,
                       log_dir: Path, timeout_factor: float,
                       options: dict | None):
    """Worker pool + central queue path (``--scheduler workqueue``).

    Bootstrap order (fail-closed): controller preflight (three groups) →
    artifact sync → node corpus source-state → product md5 preflight →
    dispatch.  A failing preflight group stops the run before any worker is
    spawned. The node corpus gate catches a stale
    ``.work/source/<corpus>`` that would otherwise pass the product-only md5
    check and then reboot/timeout inside the guest; it runs after the artifact
    sync because the private ``.longrace/source/linux`` (kselftest) copy is
    refreshed there.
    """
    options = options or {}
    member_est = {}
    for m in members:
        rec = history.get((m.env, m.engine, m.suite))
        if rec:
            member_est[m.key] = rec[0]
    catalog_info: dict = {}
    try:
        items = longrace_sched.items_from_members(
            members, run_keys, _case_history(report.parent), member_est,
            lambda m: member_timeout(m, history, timeout_factor)[0], repo=repo,
            catalog_info=catalog_info)
    except longrace_sched.CatalogError as exc:
        # Fail-closed: a member that cannot be enumerated per case stops the
        # run (never a silent whole-member item).
        print(f"check-longrace: FAIL — case catalog: {exc}", flush=True)
        sched_report: dict = {"scheduler": "worker-pool", "nodes": [],
                              "workers": [], "results": [], "timeline": [],
                              "error": f"case catalog: {exc}",
                              "catalog": {f"{k[0]}:{k[1]}": v
                                          for k, v in catalog_info.items()}}
        _write_nodes_tsv(report, sched_report)
        _write_workers_tsv(report, sched_report)
        _write_case_summary_tsv(report, [])
        (report / "sched.json").write_text(
            json.dumps(sched_report, ensure_ascii=False, indent=2) + "\n")
        manifest_rows: list[list] = []
        member_rows: list[list] = []
        for m in members:
            if m.pending_dep:
                continue
            if run_keys is not None and m.key not in run_keys:
                continue
            member_log = log_dir / (
                f"longrace-{report.name}-{m.scope}-{m.suite}.log")
            member_log.parent.mkdir(parents=True, exist_ok=True)
            member_log.write_text(
                f"longrace workqueue: case catalog FAIL; "
                f"{m.scope}:{m.suite} not dispatched\n{exc}\n")
            manifest_rows.append([m.scope, m.suite, 1, str(member_log),
                                  "", ""])
            timeout_s, timeout_basis = member_timeout(m, history,
                                                      timeout_factor)
            member_rows.append([
                m.env, m.engine, m.suite, 0, 0, "", "", m.engine_class,
                threshold_for(m, thresholds), timeout_s, timeout_basis,
                0, 0, 0, 0, 0, 0, "FAIL"])
        return manifest_rows, [], member_rows, sched_report
    nodes = longrace_sched.resolve_nodes(options.get("nodes"),
                                         bool(options.get("include_local")))
    executor_parser = (lambda schema, text: collect_cases_doc(
        schema, json.loads(text)))
    sched = longrace_sched.Scheduler(
        nodes, repo, report.name, case_parser=executor_parser,
        heartbeat_interval=int(options.get(
            "heartbeat_interval", longrace_sched.HEARTBEAT_INTERVAL_S)))
    print(f"check-longrace: scheduler=worker-pool nodes={len(nodes)} "
          f"workers={len(sched.workers)} items={len(items)}", flush=True)

    sched_report: dict = {"scheduler": "worker-pool", "nodes": [],
                          "workers": [], "results": [], "timeline": [],
                          "catalog": {f"{k[0]}:{k[1]}": v
                                      for k, v in catalog_info.items()}}

    def _skip_dispatch(kind: str, error: str):
        """Fail-closed stop before any worker: record it and mark all red."""
        sched_report["dispatch"] = "skipped-" + kind
        sched_report["error"] = error
        if preflight_rows:
            sched_report["preflight_groups"] = preflight_rows
        print(f"check-longrace: workqueue FAIL — {kind} FAIL，分发不启动",
              flush=True)
        _write_nodes_tsv(report, sched_report)
        _write_workers_tsv(report, sched_report)
        _write_case_summary_tsv(report, [])
        (report / "sched.json").write_text(
            json.dumps(sched_report, ensure_ascii=False, indent=2) + "\n")
        manifest_rows: list[list] = []
        member_rows: list[list] = []
        for m in members:
            if m.pending_dep:
                continue
            if run_keys is not None and m.key not in run_keys:
                continue
            member_log = log_dir / (
                f"longrace-{report.name}-{m.scope}-{m.suite}.log")
            member_log.parent.mkdir(parents=True, exist_ok=True)
            member_log.write_text(
                f"longrace workqueue: {kind} FAIL; "
                f"{m.scope}:{m.suite} not dispatched\n{error}\n")
            cinfo = catalog_info.get(m.key) or {}
            manifest_rows.append([m.scope, m.suite, 1, str(member_log),
                                  cinfo.get("catalog", ""),
                                  cinfo.get("items", "")])
            timeout_s, timeout_basis = member_timeout(m, history,
                                                      timeout_factor)
            member_rows.append([
                m.env, m.engine, m.suite, 0, 0, "", "", m.engine_class,
                threshold_for(m, thresholds), timeout_s, timeout_basis,
                0, 0, 0, 0, 0, 0, "FAIL"])
        return manifest_rows, [], member_rows, sched_report

    preflight_groups = options.get("preflight_groups",
                                   longrace_sched.PREFLIGHT_GROUPS)
    preflight_rows: list[dict] = []
    if preflight_groups is not None:
        try:
            preflight_rows = longrace_sched.run_preflight(
                repo, log_dir, groups=preflight_groups,
                jobs=options.get("preflight_jobs"))
        except longrace_sched.SchedulerError as exc:
            return _skip_dispatch("preflight", str(exc))
        for row in preflight_rows:
            print(f"check-longrace: preflight[{row['group']}] "
                  f"{row['status']} rc={row['rc']} wall={row['wall_s']}s",
                  flush=True)

    if preflight_rows:
        _write_preflight_tsv(report, preflight_rows)
    if any(row["rc"] != 0 for row in preflight_rows):
        return _skip_dispatch(
            "preflight",
            "controller preflight FAIL ("
            + ", ".join(r["group"] for r in preflight_rows if r["rc"] != 0)
            + ")")

    sync_mode = options.get("sync_artifacts", "auto")
    sync_info: dict = {"ran": False, "reason": "disabled"}
    preflight_products: dict = {}
    required: list[str] = []
    try:
        if sync_mode != "never":
            sync_info = longrace_sched.sync_node_artifacts(
                repo, nodes, log_dir)
            print(f"check-longrace: sync-artifacts ran={sync_info.get('ran')} "
                  f"nodes={sync_info.get('nodes')} "
                  f"wall={sync_info.get('wall_s')}s "
                  f"rc={sync_info.get('rc')}", flush=True)
        # gate the corpus source trees **after** the artifact
        # sync (the private .longrace/source/linux copy is rsynced there, so
        # checking it before would fail a tree the sync is about to repair).
        # Only the controller-preflight-enabled path runs it: the self-test /
        # fake-node paths pass ``preflight_groups=[]`` on purpose.
        if preflight_groups:
            node_rows = longrace_sched.preflight_nodes_source_state(
                repo, log_dir, nodes)
            for row in node_rows:
                print(f"check-longrace: preflight[{row['group']}] "
                      f"{row['status']} rc={row['rc']} "
                      f"wall={row['wall_s']}s", flush=True)
            preflight_rows += node_rows
            _write_preflight_tsv(report, preflight_rows)
            bad_nodes = [r["group"] for r in node_rows if r["rc"] != 0]
            if bad_nodes:
                return _skip_dispatch(
                    "nodes-source-state",
                    "node corpus source-state FAIL (" + ", ".join(bad_nodes)
                    + ")")
        required = longrace_sched.required_products(items)
        preflight_products = longrace_sched.preflight_products(
            repo, nodes, required)
        sched_report = sched.run(items)
    except longrace_sched.SchedulerError as exc:
        print(f"check-longrace: workqueue FAIL — {exc}", flush=True)
        sched_report = {"scheduler": "worker-pool", "nodes": [],
                        "workers": [], "results": [], "timeline": [],
                        "error": str(exc)}
    # ``sched.run`` returns its own report: re-attach the pre-dispatch context
    # (case catalog) that the run itself does not know about.
    sched_report["catalog"] = {f"{k[0]}:{k[1]}": v
                               for k, v in catalog_info.items()}
    sched_report["sync"] = sync_info
    sched_report["preflight"] = {"required": required,
                                 "missing": preflight_products}
    if preflight_rows:
        sched_report["preflight_groups"] = preflight_rows
    _write_nodes_tsv(report, sched_report)
    _write_workers_tsv(report, sched_report)
    _write_case_summary_tsv(
        report,
        longrace_sched.case_summary(sched_report.get("results") or [], items))
    sched_report["case_wall_distribution"] = (
        longrace_sched.case_wall_distribution(
            sched_report.get("results") or []))
    (report / "sched.json").write_text(
        json.dumps(sched_report, ensure_ascii=False, indent=2) + "\n")

    by_item = {item.item_id: item for item in items}
    by_member: dict[tuple[str, str], list] = {}
    for rec in sched_report.get("results", []):
        by_member.setdefault((rec["scope"], rec["suite"]), []).append(rec)

    manifest_rows: list[list] = []
    case_rows: list[list] = []
    member_rows: list[list] = []
    for m in members:
        if m.pending_dep:
            continue
        if run_keys is not None and m.key not in run_keys:
            continue
        recs = by_member.get(m.key, [])
        member_items = [it for it in items
                        if (it.scope, it.suite) == m.key]
        got_ids = {r["item_id"] for r in recs}
        missing = [it for it in member_items if it.item_id not in got_ids]
        member_log = log_dir / f"longrace-{report.name}-{m.scope}-{m.suite}.log"
        timeout_s, timeout_basis = member_timeout(m, history, timeout_factor)
        if not recs:
            member_log.write_text(
                f"longrace workqueue: no item produced for {m.scope}:{m.suite}; "
                f"scheduler error={sched_report.get('error', '-')}\n")
            cinfo = catalog_info.get(m.key) or {}
            manifest_rows.append([m.scope, m.suite, 1, str(member_log),
                                  cinfo.get("catalog", ""),
                                  cinfo.get("items", "")])
            member_rows.append([
                m.env, m.engine, m.suite, 0, 0, "", "", m.engine_class,
                threshold_for(m, thresholds), timeout_s, timeout_basis,
                0, 0, 0, 0, 0, 0, "FAIL"])
            continue
        span = round(max(r["finished"] for r in recs)
                     - min(r["started"] for r in recs), 3)
        member_log.parent.mkdir(parents=True, exist_ok=True)
        member_cases: list[dict] = []
        with member_log.open("w") as fh:
            fh.write(f"longrace workqueue {report.name} {m.scope}:{m.suite}\n")
            for r in recs:
                item = by_item.get(r["item_id"])
                fh.write(f"  item={r['item_id']} "
                         f"attempt={r['attempt']} node={r['node']} "
                         f"worker={r['worker_id']} rc={r['rc']} "
                         f"timeout={r['timeout']} wall={r['wall_s']}s "
                         f"log={r['log']}\n")
                if r.get("leaks"):
                    fh.write(f"  LEAK item={r['item_id']} node={r['node']} "
                             f"pid(s)={r['leaks']} (process-tree kill "
                             f"left survivors; red)\n")
                if r.get("not_applicable"):
                    fh.write(f"  NOT-APPLICABLE item={r['item_id']} "
                             f"node={r['node']}: {r['not_applicable']}\n")
                rcases = _rec_case_rows(r)
                if not rcases:
                    declared = item.cases if item else []
                    for case in declared:
                        rcases.append({
                            "case": case,
                            "wall_s": (r["wall_s"]
                                       if len(declared) == 1 else None),
                            "verdict": _verdict_for_rc(int(r["rc"]))})
                if not rcases:
                    rcases.append({
                        "case": "__member__", "wall_s": r["wall_s"],
                        "verdict": (r.get("status") or
                                    _verdict_for_rc(int(r["rc"])))})
                for c in rcases:
                    norm = longrace_sched.normalize_verdict(c["verdict"])
                    case_rows.append([
                        m.env, m.engine, m.suite, c["case"], c["wall_s"],
                        c["verdict"], norm, m.case_source or r["log"],
                        r["node"], r["worker_id"], r["attempt"],
                        "1" if r["timeout"] else "0", r["timeout_s"]])
                    member_cases.append({"case": c["case"],
                                         "wall_s": c["wall_s"],
                                         "verdict": c["verdict"],
                                         "verdict_norm": norm})
            for it in missing:
                # A case that never came back from a worker is explicit (never
                # silently absent) and turns the member red.
                fh.write(f"  MISSING item={it.item_id} (no worker result)\n")
                for case in (it.cases or ["__missing__"]):
                    case_rows.append([
                        m.env, m.engine, m.suite, case, None, "MISSING",
                        "MISSING", str(member_log), "", "", 0, "0",
                        it.timeout_s])
                    member_cases.append({"case": case, "wall_s": None,
                                         "verdict": "MISSING",
                                         "verdict_norm": "MISSING"})
        counts = longrace_sched.verdict_counts(member_cases)
        status = member_final_status(counts, recs)
        if missing and not counts["fail"]:
            # 缺 item 必须红：verdict_counts 已把 MISSING 计入 fail，这里只做
            # 防御（member_cases 为空时不可能走到这里）。
            status = "FAIL"
        rc = (TIMEOUT_RC if status == "TIMEOUT"
              else (1 if status == "FAIL" else 0))
        with member_log.open("a") as fh:
            fh.write("  verdicts: pass=%d fail=%d blocked=%d timeout=%d "
                     "excluded=%d known-fail=%d status=%s\n"
                     % (counts["pass"], counts["fail"], counts["blocked"],
                        counts["timeout"], counts["excluded"],
                        counts["known_fail"], status))
            noted = [c["case"] for c in member_cases
                     if longrace_sched.normalize_verdict(
                         c.get("verdict_norm") or c.get("verdict"))
                     in ("BLOCKED", "EXCLUDED")]
            if noted:
                fh.write("  noted cases (blocked/excluded, not red): %s\n"
                         % ", ".join(sorted(set(noted))[:20]))
            na = [c["case"] for c in member_cases
                  if longrace_sched.normalize_verdict(
                      c.get("verdict_norm") or c.get("verdict"))
                  == "NOT-APPLICABLE"]
            if na:
                reason = next((r.get("not_applicable") for r in recs
                               if r.get("not_applicable")), "")
                fh.write("  not-applicable cases (not red): %s  reason=%s\n"
                         % (", ".join(sorted(set(na))[:20]), reason))
        cinfo = catalog_info.get(m.key) or {}
        manifest_rows.append([m.scope, m.suite, rc, str(member_log),
                              cinfo.get("catalog", ""),
                              cinfo.get("items", "")])
        walls = [c["wall_s"] for c in member_cases
                 if c["wall_s"] is not None]
        member_rows.append([
            m.env, m.engine, m.suite, len(member_cases), span,
            max(walls) if walls else "",
            round(sum(walls) / len(walls), 3) if walls else "",
            m.engine_class, threshold_for(m, thresholds), timeout_s,
            timeout_basis,
            counts["pass"], counts["fail"], counts["blocked"],
            counts["timeout"], counts["excluded"], counts["known_fail"],
            status])
    return manifest_rows, case_rows, member_rows, sched_report


def run_longrace(repo: Path, report: Path, members: list[matrix.Member],
              run_keys: set[tuple[str, str]] | None,
              thresholds: dict[str, int], budget_s: int,
              prebuild_dir: Path | None, singleton_source: str,
              machine: str | None, log_dir: Path,
              allow_dirty: bool, marathon_rows: list[list] | None = None,
              gem5_opt_wall: float | None = None,
              gem5_fast_wall: float | None = None,
              command: str = "make longrace",
              timeout_factor: float = DEFAULT_TIMEOUT_FACTOR,
              scheduler: str = "static",
              sched_options: dict | None = None) -> int:
    report.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    workspace_info = ensure_shared_workspace(repo)
    started_utc = utc_now()
    started = time.monotonic()

    history = load_member_history(report.parent)
    pending = [m for m in members if m.pending_dep]

    if scheduler == "workqueue":
        manifest_rows, case_rows, member_rows, sched_report = \
            _execute_workqueue(repo, report, members, run_keys, thresholds,
                               history, log_dir, timeout_factor,
                               sched_options)
    else:
        manifest_rows, case_rows, member_rows = _execute_static(
            repo, report, members, run_keys, thresholds, history, log_dir,
            timeout_factor)
        sched_report = {"scheduler": "static", "nodes": []}

    # coverage table: every matrix cell is present, N/A included, plus the
    # per-member case coverage (catalog size / items built from it).
    catalog_info = sched_report.get("catalog") or {}
    excluded_rows: list[list] = []
    for m in members:
        if m.pending_dep:
            continue
        if run_keys is not None and m.key not in run_keys:
            continue
        cinfo = catalog_info.get(f"{m.scope}:{m.suite}") or {}
        for case in cinfo.get("excluded") or []:
            excluded_rows.append([
                m.scope, m.suite, case,
                matrix.CASE_EXCLUDE.get((m.scope, case), "")])
    coverage_rows = []
    for m in members:
        cinfo = catalog_info.get(f"{m.scope}:{m.suite}") or {}
        if m.pending_dep:
            coverage_rows.append([m.env, m.engine, m.suite, "pending",
                                  f"PENDING_DEP {m.pending_dep}: "
                                  f"{m.pending_reason}",
                                  cinfo.get("catalog", ""),
                                  cinfo.get("items", "")])
        else:
            coverage_rows.append([m.env, m.engine, m.suite, "runnable", "",
                                  cinfo.get("catalog", ""),
                                  cinfo.get("items", "")])
    for env, engine, suite, reason in matrix.STRUCTURAL:
        coverage_rows.append([env, engine, suite, "not-applicable", reason,
                              "", ""])
    _write_tsv(report / "coverage.tsv", COVERAGE_HEADER, coverage_rows)
    _write_tsv(report / "excluded.tsv",
               ["scope", "suite", "case", "reason"], excluded_rows)

    if "sync" in sched_report:
        sync_info = sched_report.get("sync") or {}
        _write_tsv(report / "sync.tsv",
                   ["step", "nodes", "wall_s", "rc", "log"],
                   [["sync-artifacts", ",".join(sync_info.get("nodes") or []),
                     sync_info.get("wall_s", ""), sync_info.get("rc", ""),
                     sync_info.get("log", "")]])

    finished_utc = utc_now()
    total_wall = round(time.monotonic() - started, 3)
    budget_status = "BUDGET_OVER" if total_wall > budget_s else "OK"

    _write_tsv(report / "manifest.tsv", MANIFEST_HEADER, manifest_rows)
    _write_tsv(report / "cases.tsv",
               ["env", "engine", "suite", "case", "wall_s", "verdict",
                "verdict_norm", "source", "node", "worker_id", "attempt",
                "timeout", "timeout_s"], case_rows)
    _write_tsv(report / "members.tsv",
               ["env", "engine", "suite", "cases", "wall_s",
                "longest_case_s", "mean_case_s", "engine_class",
                "threshold_s", "timeout_s", "timeout_basis",
                "pass", "fail", "blocked", "timeout", "excluded",
                "known_fail", "status"], member_rows)
    _write_tsv(report / "marathon.tsv",
               ["env", "engine", "suite", "case", "singleton_s",
                "threshold_s", "engine_class", "cause"], marathon_rows or [])

    artifacts = {"qemu": f"{matrix.TOOLCHAIN}/qemu-system-dadao",
                 "gem5": matrix.GEM5,
                 "chipyard-sim": matrix.CHIPYARD_VAST,
                 "vmlinux": ".work/build/linux/vmlinux"}
    artifact_sha = {}
    for name, rel in artifacts.items():
        path = Path(rel)
        if not path.is_absolute():
            path = repo / rel
        artifact_sha[name] = sha256_file(path) if path.is_file() else ""

    gem5_meta = {"variant": "opt", "assertions": "release+assertions",
                 "note": "gem5.opt is the default (release + assertions)"}
    if prebuild_dir and (prebuild_dir / "build.json").is_file():
        try:
            data = json.loads((prebuild_dir / "build.json").read_text())
            row = next((r for r in data.get("rows", [])
                        if r.get("item") == "gem5"), None)
            if row:
                gem5_meta = {"variant": row.get("variant") or "opt",
                             "assertions": row.get("assertions")
                             or "release+assertions",
                             "note": ("gem5.fast: 无断言（no assertions），"
                                      "仅可选加速" if row.get("variant") == "fast"
                                      else gem5_meta["note"])}
        except (OSError, json.JSONDecodeError):
            pass
    if gem5_opt_wall and gem5_fast_wall and gem5_fast_wall > 0:
        gem5_meta["fast_speedup"] = round(gem5_opt_wall / gem5_fast_wall, 3)
        gem5_meta["fast_case_wall_s"] = {"opt": gem5_opt_wall,
                                         "fast": gem5_fast_wall}
    report_io.write_meta(report, {
        "command": command,
        "started_utc": started_utc,
        "finished_utc": finished_utc,
        "host": socket.gethostname(),
        "machine_id": machine or os.environ.get("LONGRACE_MACHINE_ID")
        or socket.gethostname(),
        "git_commit": git_head(repo),
        "artifact_sha256": artifact_sha,
        "budget_seconds": budget_s,
        "budget_status": budget_status,
        "total_wall_s": total_wall,
        "thresholds": thresholds,
        "timeout_factor": timeout_factor,
        "excluded_cases": len(excluded_rows),
        "default_member_timeout_s": DEFAULT_MEMBER_TIMEOUT_S,
        "singleton_source": singleton_source,
        "prebuild_dir": str(prebuild_dir) if prebuild_dir else "",
        "workspace": workspace_info,
        "prebuild_partition": {
            "shared_from_dadao": list(matrix.SHARED_FROM_DADAO),
            "private_build": list(matrix.PRIVATE_BUILD)},
        "gem5": gem5_meta,
        "scheduler": {key: value for key, value in sched_report.items()
                      if key not in ("timeline", "results")},
        "pending_dep": [{"env": m.env, "engine": m.engine, "suite": m.suite,
                         "dep": m.pending_dep, "reason": m.pending_reason}
                        for m in pending],
        "members": [{"scope": m.scope, "suite": m.suite, "env": m.env,
                     "engine": m.engine, "cmd": m.cmd,
                     "engine_class": m.engine_class} for m in members],
    })
    sched_lines = [f"  scheduler={sched_report.get('scheduler', 'static')}"
                   + (f" queue_depth_max={sched_report['queue_depth_max']}"
                      if "queue_depth_max" in sched_report else "")]
    sched_lines.append(
        f"  excluded: {len(excluded_rows)} case(s) skipped by CASE_EXCLUDE "
        f"(excluded.tsv)")
    for row in sched_report.get("preflight_groups") or []:
        sched_lines.append(
            f"  preflight[{row['group']}]: {row['status']} rc={row['rc']} "
            f"wall={row['wall_s']}s log={row['log']}")
    if str(sched_report.get("dispatch", "")).startswith("skipped-"):
        sched_lines.append(
            f"  dispatch: skipped ({sched_report['dispatch']}: "
            f"{sched_report.get('error', '-')})")
    if "sync" in sched_report:
        sync_info = sched_report.get("sync") or {}
        sched_lines.append(
            f"  sync-artifacts: ran={sync_info.get('ran')} "
            f"nodes={','.join(sync_info.get('nodes') or []) or '-'} "
            f"wall={sync_info.get('wall_s')}s rc={sync_info.get('rc')} "
            f"log={sync_info.get('log') or '-'}")
    pre = sched_report.get("preflight") or {}
    if pre.get("required"):
        sched_lines.append(
            "  preflight-products: required=%d missing=%s"
            % (len(pre["required"]), pre.get("missing") or "none"))
    live = sched_report.get("liveness") or {}
    if live:
        sched_lines.append(
            "  liveness: worker_dead=%s node_unreachable=%s heartbeat_lost=%s"
            % (live.get("worker_dead", 0), live.get("node_unreachable", 0),
               live.get("heartbeat_lost", 0)))
    if "ssh_mux" in sched_report:
        transport = sched_report.get("transport") or {}
        sched_lines.append(
            "  startup transport: ssh_mux=%s spawn_max_per_node=%s "
            "connection_closed=%s ssh_refused_total=%s registered=%s/%s "
            "startup_ready_s=%s"
            % (str(sched_report.get("ssh_mux")).lower(),
               sched_report.get("spawn_max_per_node"),
               transport.get("connection_closed", 0),
               transport.get("total", 0),
               sched_report.get("registered"),
               sched_report.get("workers_expected"),
               sched_report.get("startup_ready_s")))
    dist = sched_report.get("case_wall_distribution") or {}
    if dist:
        sched_lines.append(
            "  case-wall distribution: cases=%s max=%ss median=%ss p95=%ss"
            " timeouts=%s"
            % (dist.get("cases"), dist.get("max_s"), dist.get("median_s"),
               dist.get("p95_s"), dist.get("timeouts")))
    est = sched_report.get("estimate") or {}
    if est:
        sched_lines.append(
            "  estimate: total_est_s=%s remaining_est_s=%s eta_wall_s=%s"
            % (est.get("total_est_s"), est.get("remaining_est_s"),
               est.get("eta_wall_s")))
    for node in sched_report.get("nodes", []):
        sched_lines.append(
            f"  node {node['name']}: workers={node['workers']} "
            f"vivado={str(node['vivado']).lower()} "
            f"busy_peak={node['busy_peak']} "
            f"items={node['items']} wall_s={node['wall_s']} "
            f"deaths={node['deaths']} requeues={node['requeues']} "
            f"available={str(node.get('available', True)).lower()}")
    workers = sched_report.get("workers") or []
    if workers:
        done = sum(1 for w in workers if w["cases_done"])
        longest = max((w["longest_case_s"] for w in workers), default=0)
        sched_lines.append(
            f"  workers: registered={len(workers)} used={done} "
            f"longest_case_s={longest}")
    noted = ["%s-%s:%s=%s" % (r[0], r[1], r[2], r[-1]) for r in member_rows
             if r[-1] in ("BLOCKED", "EXCLUDED", "NOT-APPLICABLE")]
    if noted:
        sched_lines.append("  noted (not red): " + ", ".join(noted))
    na_reasons = sorted({"%s: %s" % (r.get("member"), r["not_applicable"])
                         for r in sched_report.get("results") or []
                         if r.get("not_applicable")})
    if na_reasons:
        sched_lines.append("  not-applicable (not red): "
                           + " | ".join(na_reasons))
    empty_surface = not manifest_rows and not (marathon_rows or [])
    if empty_surface:
        sched_lines.append("  empty member set (fail-closed): "
                           "0 runnable members, 0 marathon rows")
    (report / "run.log").write_text("\n".join([
        f"check-longrace {report.name}  ({started_utc} .. {finished_utc})",
        f"  total_wall={total_wall}s budget={budget_s}s status={budget_status}",
        *[f"  {r[0]}:{r[1]}\trc={r[2]}\t{r[3]}" for r in manifest_rows],
        *sched_lines,
        "  pending_dep: " + (", ".join(
            f"{m.scope}:{m.suite}({m.pending_dep})" for m in pending) or "-"),
    ]) + "\n")

    red = [f"{r[0]}:{r[1]}" for r in manifest_rows
           if int(r[2]) not in (0, TIMEOUT_RC)]
    timed_out = [f"{r[0]}:{r[1]}" for r in manifest_rows
                 if int(r[2]) == TIMEOUT_RC]
    if empty_surface:
        print("check-longrace: FAIL — 空成员集（0 个运行成员、0 条 marathon；"
              "空扫描面不算成功）")
        print(f"check-longrace: report {report}")
        print("[exit marker] rc=1")
        return 1
    if noted:
        # 点名（不算红）：只有 BLOCKED/EXCLUDED 的成员必须在报告里出现。
        print(f"check-longrace: NOTED — {len(noted)} member(s) with "
              f"blocked/excluded/not-applicable cases (not red): "
              f"{', '.join(noted)}")
    if red:
        print(f"check-longrace: FAIL — {len(red)}/{len(manifest_rows)} member(s) "
              f"red: {', '.join(red)}")
        if timed_out:
            print(f"check-longrace: TIMEOUT (not FAIL): {', '.join(timed_out)}")
        print(f"check-longrace: report {report}")
        print(f"[exit marker] rc=1")
        return 1
    if timed_out:
        print(f"check-longrace: TIMEOUT (not FAIL): {', '.join(timed_out)}")
    print(f"check-longrace: PASS ({len(manifest_rows)} member(s) green; "
          f"{budget_status}; timeout={len(timed_out)})")
    print(f"check-longrace: report {report}")
    print("[exit marker] rc=0")
    return 0


# ---------------------------------------------------------------------------
# self-test
# ---------------------------------------------------------------------------

def _selftest_repo(base: Path) -> Path:
    repo = base / "repo"
    repo.mkdir(parents=True)
    (repo / "seed.txt").write_text("seed\n")
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "selftest@example.invalid")
    git(repo, "config", "user.name", "selftest")
    git(repo, "add", "seed.txt")
    git(repo, "commit", "-qm", "seed")
    return repo


def cmd_selftest(args: argparse.Namespace) -> int:
    selftest_root = Path(args.tmp_root) if args.tmp_root else (
        _REPO_ROOT / ".longrace" / "logs" / "selftest")
    selftest_root.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="longrace-selftest-",
                                 dir=selftest_root))
    checks: list[tuple[str, bool, str]] = []
    repo = _selftest_repo(base)

    # linux-vmlinux prebuild must build the initramfs first, apply the shared
    # K6 suite slice, and verify the product is a K6 image.
    linux_row = next(r for r in matrix.PREBUILD if r["name"] == "linux-vmlinux")
    linux_cmd = linux_row["cmd"]
    try:
        order = [linux_cmd.index(token) for token in (
            "make_initramfs.py",
            "make_defconfig.py --suite-k6",
            "make_vmlinux.py --require-k6-suite")]
        ordering_ok = order == sorted(order)
    except ValueError:
        ordering_ok = False
    checks.append(("linux-vmlinux prebuild applies+checks the K6 suite slice",
                   ordering_ok and "--suite-k6" in linux_cmd,
                   linux_cmd[:160]))

    # chipyard-sim prebuild copies a source tree whose .conda-env is a symlink
    # into .work; the copy must land inside .longrace without that reference
    # while keeping the conda env usable for the build.
    sim_repo = base / "chipyard-prebuild"
    cy_src = sim_repo / ".work" / "source" / "chipyard"
    cy_conda = sim_repo / ".work" / "conda" / "chipyard"
    (cy_conda / "bin").mkdir(parents=True)
    (cy_conda / "riscv-tools").mkdir(parents=True)
    (cy_conda / "bin" / "tool").write_text("x\n")
    cy_ver = cy_src / "sims" / "verilator"
    cy_ver.mkdir(parents=True)
    (cy_src / "keep.txt").write_text("keep\n")
    (cy_src / ".conda-env").symlink_to(cy_conda)
    (cy_ver / "Makefile").write_text(
        "simulator-chipyard.harness-WumingTinyConfig "
        "simulator-chipyard.harness-WumingVastConfig:\n"
        "\t@printf '%s\\n%s\\n' \"$$PATH\" \"$$RISCV\" > make_env.txt\n"
        "\t@touch \"$@\"\n")
    sim_args = argparse.Namespace(
        only="chipyard-sim", variant="opt", prebuild_plan=False, keep=False,
        prebuild_dir=str(base / "sim-prebuild-out"),
        log_dir=str(base / "sim-prebuild-logs"))
    sim_out = io.StringIO()
    with contextlib.redirect_stdout(sim_out):
        sim_rc = cmd_prebuild(sim_args, sim_repo, "2026-12-05-00")
    sim_ws = sim_repo / ".longrace"
    sim_link = sim_ws / "source" / "chipyard" / ".conda-env"
    env_copy = sim_ws / "source" / "chipyard" / "sims" / "verilator" / "make_env.txt"
    env_text = env_copy.read_text().splitlines() if env_copy.is_file() else []
    checks.append(("chipyard-sim prebuild copies .conda-env safely (no .work symlink)",
                   sim_rc == 0 and sim_link.is_dir()
                   and not sim_link.is_symlink()
                   and (sim_link / "bin" / "tool").is_file()
                   and (sim_ws / "source" / "chipyard" / "keep.txt").is_file(),
                   "rc=%s link_dir=%s symlink=%s"
                   % (sim_rc, sim_link.is_dir(), sim_link.is_symlink())))
    checks.append(("chipyard-sim prebuild passes the .longrace conda env",
                   len(env_text) == 2
                   and env_text[0].startswith(str(sim_link / "bin") + ":")
                   and env_text[1] == str(sim_link / "riscv-tools")
                   and "/.work/" not in env_text[1],
                   "env=%s" % env_text))
    checks.append(("chipyard-sim prebuild workspace has no .work references",
                   scan_no_work_refs(sim_ws) == [],
                   str(scan_no_work_refs(sim_ws)[:3])))
    bad_ws = base / "bad-longrace"
    (bad_ws / "source" / "chipyard").mkdir(parents=True)
    (bad_ws / "source" / "chipyard" / ".conda-env").symlink_to(
        "/repo/.work/conda/chipyard")
    bad_refs = scan_no_work_refs(bad_ws)
    checks.append(("scan_no_work_refs still rejects a .work symlink",
                   any(".conda-env" in item for item in bad_refs),
                   str(bad_refs)))

    # the report reader must not re-spell an embench case id; a
    # record without one gets the canonical embench/<bench>-<opt> form.
    ecols = collect_cases_doc("embench", {"cases": [
        {"benchmark": "crc32", "opt": "O2", "klass": "pass",
         "run_seconds": 1.0},
        {"case_id": "embench/aha-mont64-O2", "benchmark": "aha-mont64",
         "opt": "O2", "klass": "pass", "run_seconds": 1.0}]})
    checks.append(("collect_cases canonical embench ids",
                   [c["case"] for c in ecols] == ["embench/crc32-O2",
                                                  "embench/aha-mont64-O2"],
                   str([c["case"] for c in ecols])))

    # 1) dirty tree refusal / restore
    (repo / "dirty.tmp").write_text("x\n")
    dirty = dirty_entries(repo)
    checks.append(("untracked file makes the tree dirty", bool(dirty), str(dirty)))
    (repo / "dirty.tmp").unlink()
    checks.append(("deleting it restores a clean tree", not dirty_entries(repo), ""))
    # A fake driver that supports the catalog protocol (--list-cases) and the
    # per-case selector (--only): with per-case scheduling the item builder
    # enumerates through --list-cases, never through old history.
    (repo / "fake_runner.py").write_text(
        "import json, os, sys\n"
        "argv = sys.argv\n"
        "if '--list-cases' in argv:\n"
        "    print('fake-case')\n"
        "    sys.exit(0)\n"
        "out = argv[argv.index('--json-out') + 1]\n"
        "os.makedirs(os.path.dirname(out) or '.', exist_ok=True)\n"
        "json.dump({'cases': [{'name': 'fake-case', 'klass': 'pass', "
        "'run_seconds': 1.0}]}, open(out, 'w'))\n")
    git(repo, "add", "fake_runner.py")
    git(repo, "commit", "-qm", "fake runner")
    clean_head = git_head(repo)

    fake = matrix.Member(env="selftest", engine="fake", suite="ok",
                         cmd="python3 fake_runner.py --json-out cases.json",
                         singleton_cmd="true", engine_class="qemu",
                         singleton_case="fake-case", case_source="cases.json",
                         case_schema="ansibench")
    # Prior successful run (10 s) drives the member-level timeout.
    prior = base / "reports" / "longrace" / "2026-12-04-00"
    prior.mkdir(parents=True)
    (prior / "members.tsv").write_text(
        "env\tengine\tsuite\tcases\twall_s\tlongest_case_s\tmean_case_s\t"
        "engine_class\tthreshold_s\ttimeout_s\ttimeout_basis\tstatus\n"
        "selftest\tfake\tok\t1\t10.0\t10\t10\tqemu\t1800\t30\t"
        "history:prior:wall=10s\tPASS\n"
        "selftest\tfake\tslow\t1\t0.1\t0.1\t0.1\tqemu\t1800\t1\t"
        "history:prior:wall=0.1s\tPASS\n")

    # 2) green longrace: fake-case appears in cases.tsv
    thresholds = dict(matrix.DEFAULT_THRESHOLDS)
    singleton = {("selftest-fake", "ok"): {"seconds": 2,
                                           "case": "fake-case"}}
    run_keys, marathon_rows, unprobed = plan([fake], singleton, thresholds)
    report = base / "reports" / "longrace" / "2026-12-05-00"
    rc = run_longrace(repo, report, [fake], run_keys, thresholds, 0, None,
                   "", "selftest", base / "logs", True, marathon_rows)
    checks.append(("green longrace rc=0", rc == 0, f"rc={rc}"))
    mrow = (report / "members.tsv").read_text().splitlines()[1].split("\t")
    checks.append(("history 10 s => timeout 30 s", mrow[9] == "30",
                   f"timeout_s={mrow[9]}"))
    checks.append(("timeout_basis names the history baseline",
                   mrow[10].startswith("history:2026-12-04-00"),
                   mrow[10]))
    cases = (report / "cases.tsv").read_text()
    checks.append(("case-level row present before injection",
                   "fake-case" in cases, cases.splitlines()[-1]))
    meta = json.loads((report / "meta.json").read_text())
    checks.append(("BUDGET_OVER annotated, not a failure",
                   meta["budget_status"] == "BUDGET_OVER"
                   and meta["git_commit"] == clean_head,
                   meta["budget_status"]))
    fields = {"cases.tsv", "members.tsv", "coverage.tsv", "manifest.tsv",
              "meta.json", "run.log", "marathon.tsv", "excluded.tsv"}
    checks.append(("report fields complete",
                   all((report / f).is_file() for f in fields),
                   str(sorted(fields))))
    checks.append(("artifact sha keys present",
                   set(meta["artifact_sha256"]) ==
                   {"qemu", "gem5", "chipyard-sim", "vmlinux"},
                   str(sorted(meta["artifact_sha256"]))))
    coverage = (report / "coverage.tsv").read_text().splitlines()
    checks.append(("structural cells listed, not silently dropped",
                   any("\tnot-applicable\t" in ln for ln in coverage),
                   f"{len(coverage) - 1} rows"))

    # 3) threshold injection: same singleton, tiny threshold -> marathon only
    inj = dict(thresholds)
    inj["ok"] = 1
    run_keys2, marathon_rows2, unprobed2 = plan([fake], singleton, inj)
    report2 = base / "reports" / "longrace" / "2026-12-05-01"
    rc = run_longrace(repo, report2, [fake], run_keys2, inj, 3600, None,
                   "", "selftest", base / "logs", True, marathon_rows2)
    cases2 = (report2 / "cases.tsv").read_text()
    long2 = (report2 / "marathon.tsv").read_text()
    checks.append(("injected case enters marathon", "fake-case" in long2,
                   long2.splitlines()[-1]))
    checks.append(("injected case absent from longrace report",
                   rc == 0 and "fake-case" not in cases2,
                   f"rc={rc} cases={len(cases2.splitlines()) - 1}"))
    checks.append(("no unprobed member (fail-closed only on missing)",
                   not unprobed2, str(unprobed2)))
    # restore: same singleton, default threshold -> back in the report
    run_keys3, _long3, _un3 = plan([fake], singleton, thresholds)
    report3 = base / "reports" / "longrace" / "2026-12-05-02"
    run_longrace(repo, report3, [fake], run_keys3, thresholds, 3600, None,
              "", "selftest", base / "logs", True, [])
    checks.append(("restore threshold -> case back in longrace report",
                   "fake-case" in (report3 / "cases.tsv").read_text(), ""))

    # 3b) member-level timeout: rc=124 is TIMEOUT, not FAIL (overall rc=0)
    slow = matrix.Member(env="selftest", engine="fake", suite="slow",
                         cmd="sleep 3", singleton_cmd="sleep 3",
                         engine_class="qemu", singleton_case="slow")
    report4 = base / "reports" / "longrace" / "2026-12-05-03"
    rc = run_longrace(repo, report4, [slow], {("selftest-fake", "slow")},
                      thresholds, 3600, None, "", "selftest", base / "logs",
                      True, [])
    m4 = (report4 / "members.tsv").read_text().splitlines()[1].split("\t")
    m4row = (report4 / "manifest.tsv").read_text().splitlines()[1].split("\t")
    checks.append(("member timeout rc=124", m4row[2] == "124", m4row[2]))
    checks.append(("timeout => status TIMEOUT, overall rc=0",
                   m4[-1] == "TIMEOUT" and rc == 0,
                   f"status={m4[-1]} rc={rc}"))
    checks.append(("timeout basis from 0.1 s history = 1 s",
                   m4[9] == "1", f"timeout_s={m4[9]}"))

    # 4) red member
    red = [matrix.Member(env="selftest", engine="fake", suite="bad",
                         cmd="false", singleton_cmd="false",
                         engine_class="qemu", singleton_case="x")]
    rc = run_longrace(repo, base / "reports2", red, {("selftest-fake", "bad")},
                   thresholds, 3600, None, "", None, base / "logs2", True, [])
    checks.append(("red member => rc=1", rc == 1, f"rc={rc}"))
    row = (base / "reports2" / "manifest.tsv").read_text().splitlines()[1]
    checks.append(("manifest records rc=1", row.split("\t")[2] == "1", row))

    # 4b) empty member set: an empty scan surface must fail, never PASS.
    empty_report = base / "reports" / "longrace" / "2026-12-05-30"
    out_empty = io.StringIO()
    with contextlib.redirect_stdout(out_empty):
        rc_empty = run_longrace(repo, empty_report, [], None, thresholds,
                                3600, None, "", "selftest",
                                base / "logs-empty", True, [])
    checks.append(("empty member list => FAIL/nonzero (not PASS)",
                   rc_empty != 0 and "PASS" not in out_empty.getvalue(),
                   f"rc={rc_empty}"))
    none_report = base / "reports" / "longrace" / "2026-12-05-31"
    out_none = io.StringIO()
    with contextlib.redirect_stdout(out_none):
        rc_none = run_longrace(repo, none_report, [fake], set(), thresholds,
                               3600, None, "", "selftest",
                               base / "logs-empty2", True, [])
    checks.append(("empty selected member set => FAIL/nonzero (not PASS)",
                   rc_none != 0 and "PASS" not in out_none.getvalue(),
                   f"rc={rc_none}"))

    # 5) workqueue integration: two local fake nodes, same fake member.
    wq_report = base / "reports" / "longrace" / "2026-12-05-04"
    wq_rc = run_longrace(
        repo, wq_report, [fake], run_keys, thresholds, 3600, None, "",
        "selftest", base / "logs-wq", True, [],
        scheduler="workqueue",
        sched_options={"nodes": "fake-a:local@4 fake-b:local@4",
                       "preflight_groups": []})
    checks.append(("workqueue run rc=0", wq_rc == 0, f"rc={wq_rc}"))
    wq_meta = json.loads((wq_report / "meta.json").read_text())
    wq_sched_meta = wq_meta.get("scheduler", {})
    wq_nodes = wq_sched_meta.get("nodes", [])
    checks.append(("workqueue meta records scheduler=worker-pool",
                   wq_sched_meta.get("scheduler") == "worker-pool",
                   str(wq_sched_meta.get("scheduler"))))
    checks.append(("workqueue per-node fields present",
                   len(wq_nodes) == 2 and all(
                       {"workers", "vivado", "busy_peak", "items",
                        "available", "deaths", "requeues"} <= set(n)
                       for n in wq_nodes),
                   json.dumps([sorted(n) for n in wq_nodes])))
    checks.append(("workqueue writes nodes.tsv",
                   (wq_report / "nodes.tsv").is_file()
                   and len((wq_report / "nodes.tsv").read_text().splitlines()) == 3,
                   "rows"))
    checks.append(("worker table = 2 workers/node on 4 cores",
                   len(wq_sched_meta.get("workers") or []) == 4
                   and all(w["workers"] == 2 for w in wq_nodes),
                   str([(w["name"], w["workers"]) for w in wq_nodes])))
    checks.append(("workers.tsv has one row per worker",
                   (wq_report / "workers.tsv").is_file()
                   and len((wq_report / "workers.tsv").read_text()
                           .splitlines()) == 5,
                   "rows"))
    header5 = (wq_report / "cases.tsv").read_text().splitlines()[0].split("\t")
    checks.append(("cases.tsv carries node/worker/attempt/timeout columns",
                   {"node", "worker_id", "attempt", "timeout",
                    "timeout_s"} <= set(header5), str(header5)))
    checks.append(("case_summary.tsv written",
                   (wq_report / "case_summary.tsv").is_file()
                   and (wq_report / "case_summary.tsv").read_text()
                   .startswith("member\tcase\tattempts"),
                   "header"))
    checks.append(("workqueue manifest keeps one row per member",
                   len((wq_report / "manifest.tsv").read_text().splitlines()) == 2,
                   "rows"))
    wq_manifest_header = (wq_report / "manifest.tsv").read_text(
    ).splitlines()[0].split("\t")
    checks.append(("manifest.tsv carries catalog/items columns",
                   {"catalog", "items"} <= set(wq_manifest_header),
                   str(wq_manifest_header)))
    wq_cov_lines = (wq_report / "coverage.tsv").read_text().splitlines()
    wq_cov_header = wq_cov_lines[0].split("\t")
    wq_cov_member = [ln.split("\t") for ln in wq_cov_lines[1:]
                     if ln.split("\t")[2] == "ok"
                     and ln.split("\t")[3] == "runnable"]
    checks.append(("coverage.tsv records per-member catalog size / item count",
                   {"catalog", "items"} <= set(wq_cov_header)
                   and bool(wq_cov_member)
                   and wq_cov_member[0][-2] == "1"
                   and wq_cov_member[0][-1] == "1",
                   str(wq_cov_member[:1])))
    wq_sched = json.loads((wq_report / "sched.json").read_text())
    checks.append(("workqueue timeline has a start event",
                   any(e["event"] == "start" for e in wq_sched["timeline"]),
                   "events=%d" % len(wq_sched["timeline"])))

    # 5b) controller preflight is fail-closed: a failing group stops dispatch.
    pf_report = base / "reports" / "longrace" / "2026-12-05-07"
    pf_rc = run_longrace(
        repo, pf_report, [fake], run_keys, thresholds, 3600, None, "",
        "selftest", base / "logs-pf", True, [],
        scheduler="workqueue",
        sched_options={
            "nodes": "fake-a:local@4",
            "preflight_groups": [
                {"group": "ok", "res": "r1", "cmd": "true"},
                {"group": "bad", "res": "r2", "cmd": "false"}]})
    pf_sched = json.loads((pf_report / "sched.json").read_text())
    pf_tsv = (pf_report / "preflight.tsv").read_text()
    checks.append(("preflight FAIL => run rc!=0", pf_rc != 0, f"rc={pf_rc}"))
    checks.append(("preflight FAIL => dispatch skipped (no worker spawned)",
                   pf_sched.get("dispatch") == "skipped-preflight"
                   and not pf_sched.get("workers"),
                   "dispatch=%s workers=%d"
                   % (pf_sched.get("dispatch"),
                      len(pf_sched.get("workers") or []))))
    checks.append(("preflight.tsv records PASS then FAIL",
                   "ok\t" in pf_tsv and "\tPASS\t" in pf_tsv
                   and "\tFAIL\t" in pf_tsv, pf_tsv.splitlines()[1:]))

    # 6) empty history => first workqueue round still records per-case rows,
    #    so the next round schedules at case level (F2 regression guard).
    runner = repo / "fake_runner.py"
    runner.write_text(
        "import json, os, sys\n"
        "argv = sys.argv\n"
        "if '--list-cases' in argv:\n"
        "    print('alpha'); print('beta'); sys.exit(0)\n"
        "out = argv[argv.index('--json-out') + 1]\n"
        "os.makedirs(os.path.dirname(out) or '.', exist_ok=True)\n"
        "cases = [{'name': 'alpha', 'klass': 'pass', 'run_seconds': 1.5},\n"
        "         {'name': 'beta', 'klass': 'pass', 'run_seconds': 2.5}]\n"
        "if '--only' in argv:\n"
        "    want = argv[argv.index('--only') + 1]\n"
        "    cases = [c for c in cases if c['name'] == want]\n"
        "json.dump({'cases': cases}, open(out, 'w'))\n")
    git(repo, "add", "fake_runner.py")
    git(repo, "commit", "-qm", "fake runner")
    wsq = matrix.Member(
        env="selftest", engine="fake", suite="cases",
        cmd="python3 fake_runner.py --json-out .dadao/wq.json",
        singleton_cmd="true", engine_class="qemu", singleton_case="alpha",
        case_source=".dadao/wq.json", case_schema="ansibench")
    keys_cases = {("selftest-fake", "cases")}
    empty_root = base / "wq-empty" / "longrace"
    report5 = empty_root / "2026-12-05-05"
    rc5 = run_longrace(repo, report5, [wsq], keys_cases, thresholds, 3600,
                       None, "", "selftest", base / "logs-wq2", True, [],
                       scheduler="workqueue",
                       sched_options={"nodes": "fake-a:local@4",
                                      "preflight_groups": []})
    rows5 = (report5 / "cases.tsv").read_text().splitlines()
    m5 = (report5 / "members.tsv").read_text().splitlines()[1].split("\t")
    checks.append(("first workqueue round records per-case rows from the artifact",
                   len(rows5) > 1 and "alpha" in "\n".join(rows5)
                   and "beta" in "\n".join(rows5),
                   "rows=%d" % (len(rows5) - 1)))
    checks.append(("first round members.tsv cases>0 (feeds case-level next round)",
                   rc5 == 0 and m5[3] == "2", "cases=%s" % m5[3]))
    report6 = empty_root / "2026-12-05-06"
    rc6 = run_longrace(repo, report6, [wsq], keys_cases, thresholds, 3600,
                       None, "", "selftest", base / "logs-wq2", True, [],
                       scheduler="workqueue",
                       sched_options={"nodes": "fake-a:local@4",
                                      "preflight_groups": []})
    ids6 = [r["item_id"] for r in json.loads(
        (report6 / "sched.json").read_text())["results"]]
    checks.append(("second round schedules case-level items (no member fallback)",
                   rc6 == 0 and bool(ids6)
                   and all(i.rsplit("-", 1)[-1][:1] != "m" for i in ids6),
                   "item_ids=%s" % ids6))

    # 6b) verdict 词表归一：小写 pass/blocked 不算红，小写
    #     fail 必须红并点名；cases.tsv 带 verdict_norm 列。
    runner.write_text(
        "import json, os, sys\n"
        "argv = sys.argv\n"
        "if '--list-cases' in argv:\n"
        "    print('alpha'); print('gamma'); sys.exit(0)\n"
        "out = argv[argv.index('--json-out') + 1]\n"
        "os.makedirs(os.path.dirname(out) or '.', exist_ok=True)\n"
        "klass = {'alpha': 'pass',\n"
        "         'gamma': 'fail' if os.environ.get('FAKE_FAIL') == '1'\n"
        "                  else 'blocked'}\n"
        "cases = [{'name': k, 'klass': v, 'run_seconds': 1.0}\n"
        "         for k, v in klass.items()]\n"
        "if '--only' in argv:\n"
        "    want = argv[argv.index('--only') + 1]\n"
        "    cases = [c for c in cases if c['name'] == want]\n"
        "json.dump({'cases': cases}, open(out, 'w'))\n"
        "sys.exit(0 if all(c['klass'] == 'pass' for c in cases) else 1)\n")
    norm_member = matrix.Member(
        env="selftest", engine="fake", suite="norm",
        cmd="python3 fake_runner.py --json-out .dadao/norm.json",
        singleton_cmd="true", engine_class="qemu", singleton_case="alpha",
        case_source=".dadao/norm.json", case_schema="ansibench")
    norm_keys = {("selftest-fake", "norm")}
    norm_root = base / "wq-norm" / "longrace"
    report7 = norm_root / "2026-12-05-07"
    out7 = io.StringIO()
    with contextlib.redirect_stdout(out7):
        rc7 = run_longrace(repo, report7, [norm_member], norm_keys, thresholds,
                           3600, None, "", "selftest", base / "logs-wq3",
                           True, [], scheduler="workqueue",
                           sched_options={"nodes": "fake-a:local@4",
                                          "preflight_groups": []})
    head7 = (report7 / "cases.tsv").read_text().splitlines()[0].split("\t")
    rows7 = (report7 / "cases.tsv").read_text().splitlines()[1:]
    mhead7 = (report7 / "members.tsv").read_text().splitlines()[0].split("\t")
    m7 = (report7 / "members.tsv").read_text().splitlines()[1].split("\t")
    sched7 = json.loads((report7 / "sched.json").read_text())
    blocked_rc = [r.get("rc") for r in sched7.get("results", [])
                  if r.get("case") == "gamma"]
    checks.append(("lowercase pass/blocked => member BLOCKED (not red)",
                   rc7 == 0 and m7[-1] == "BLOCKED"
                   and m7[mhead7.index("pass")] == "1"
                   and m7[mhead7.index("blocked")] == "1",
                   "rc=%d status=%s counts=%s" % (rc7, m7[-1], m7[11:])))
    checks.append(("blocked-case driver rc=1 is not forced FAIL",
                   blocked_rc == [1], "blocked_rc=%s" % blocked_rc))
    checks.append(("verdict_norm column normalizes lowercase classes",
                   "verdict_norm" in head7
                   and any("alpha" in row and "\tPASS\t" in row
                           for row in rows7)
                   and any("gamma" in row and "\tBLOCKED\t" in row
                           for row in rows7),
                   rows7[:2]))
    checks.append(("blocked member is named in the report (not red)",
                   "selftest-fake:norm=BLOCKED"
                   in (report7 / "run.log").read_text(),
                   "run.log noted line"))
    os.environ["FAKE_FAIL"] = "1"
    try:
        report8 = norm_root / "2026-12-05-08"
        out8 = io.StringIO()
        with contextlib.redirect_stdout(out8):
            rc8 = run_longrace(repo, report8, [norm_member], norm_keys,
                               thresholds, 3600, None, "", "selftest",
                               base / "logs-wq3", True, [],
                               scheduler="workqueue",
                               sched_options={"nodes": "fake-a:local@4",
                                              "preflight_groups": []})
    finally:
        os.environ.pop("FAKE_FAIL", None)
    rows8 = (report8 / "cases.tsv").read_text().splitlines()[1:]
    m8 = (report8 / "members.tsv").read_text().splitlines()[1].split("\t")
    checks.append(("injected lowercase fail => member FAIL and named",
                   rc8 != 0 and m8[-1] == "FAIL"
                   and any("gamma" in row and "\tFAIL\t" in row
                           for row in rows8)
                   and "selftest-fake:norm" in out8.getvalue(),
                   "rc=%d status=%s" % (rc8, m8[-1])))

    # 6b2) CASE_EXCLUDE: an excluded case never reaches
    #      cases.tsv and is reported with its reason + count.
    runner.write_text(
        "import json, os, sys\n"
        "argv = sys.argv\n"
        "if '--list-cases' in argv:\n"
        "    print('alpha'); print('beta'); sys.exit(0)\n"
        "out = argv[argv.index('--json-out') + 1]\n"
        "os.makedirs(os.path.dirname(out) or '.', exist_ok=True)\n"
        "cases = [{'name': 'alpha', 'klass': 'pass', 'run_seconds': 1.0},\n"
        "         {'name': 'beta', 'klass': 'pass', 'run_seconds': 1.0}]\n"
        "if '--only' in argv:\n"
        "    want = argv[argv.index('--only') + 1]\n"
        "    cases = [c for c in cases if c['name'] == want]\n"
        "json.dump({'cases': cases}, open(out, 'w'))\n")
    git(repo, "add", "fake_runner.py")
    git(repo, "commit", "-qm", "fake runner with excludable case")
    excl_member = matrix.Member(
        env="selftest", engine="fake", suite="excl",
        cmd="python3 fake_runner.py --json-out .dadao/excl.json",
        singleton_cmd="true", engine_class="gem5", singleton_case="alpha",
        case_source=".dadao/excl.json", case_schema="ansibench")
    saved_exclude = matrix.CASE_EXCLUDE
    matrix.CASE_EXCLUDE = {("selftest-fake", "beta"): "selftest: excluded"}
    try:
        excl_report = base / "reports" / "longrace" / "2026-12-05-10"
        excl_rc = run_longrace(
            repo, excl_report, [excl_member], {("selftest-fake", "excl")},
            thresholds, 3600, None, "", "selftest", base / "logs-excl", True,
            [], scheduler="workqueue",
            sched_options={"nodes": "fake-a:local@4", "preflight_groups": []})
    finally:
        matrix.CASE_EXCLUDE = saved_exclude
    excl_tsv = (excl_report / "excluded.tsv").read_text().splitlines()
    excl_cases = (excl_report / "cases.tsv").read_text().splitlines()[1:]
    excl_meta = json.loads((excl_report / "meta.json").read_text())
    checks.append(("excluded case reported in excluded.tsv with reason",
                   excl_rc == 0 and len(excl_tsv) == 2
                   and excl_tsv[1].split("\t")[2] == "beta"
                   and excl_tsv[1].split("\t")[3] == "selftest: excluded",
                   str(excl_tsv[1:])))
    checks.append(("excluded case never reaches cases.tsv",
                   bool(excl_cases)
                   and not any("\tbeta\t" in row for row in excl_cases)
                   and any("\talpha\t" in row for row in excl_cases),
                   "cases=%s" % [r.split("\t")[3] for r in excl_cases]))
    checks.append(("meta/run.log carry the excluded count",
                   excl_meta.get("excluded_cases") == 1
                   and "excluded: 1 case(s)" in (
                       excl_report / "run.log").read_text(),
                   "meta=%s" % excl_meta.get("excluded_cases")))

    # 6c) source tree absent on the node => NOT-APPLICABLE: not red, not silent.
    na_member = matrix.Member(
        env="selftest", engine="fake", suite="ltp",
        cmd=("echo \"SETUP ERROR: /repo/.work/source/ltp is not the LTP tree "
             "— run 'make fetch' first\" >&2; exit 2"),
        singleton_cmd="true", engine_class="qemu", singleton_case="ltp-x",
        single_case=True)
    na_root = base / "wq-na" / "longrace"
    report9 = na_root / "2026-12-05-09"
    na_keys = {("selftest-fake", "ltp")}
    out9 = io.StringIO()
    with contextlib.redirect_stdout(out9):
        rc9 = run_longrace(repo, report9, [na_member], na_keys, thresholds,
                           3600, None, "", "selftest", base / "logs-wq-na",
                           True, [], scheduler="workqueue",
                           sched_options={"nodes": "fake-a:local@2",
                                          "preflight_groups": []})
    m9 = (report9 / "members.tsv").read_text().splitlines()[1].split("\t")
    man9 = (report9 / "manifest.tsv").read_text().splitlines()[1].split("\t")
    log9 = (report9 / "run.log").read_text()
    checks.append(("missing source tree => NOT-APPLICABLE, not red",
                   rc9 == 0 and m9[-1] == "NOT-APPLICABLE"
                   and man9[2] == "0", "rc=%d status=%s rc_col=%s"
                   % (rc9, m9[-1], man9[2])))
    checks.append(("not-applicable is named with its reason (not silent)",
                   "缺源树" in log9 and "ltp" in log9,
                   [ln for ln in log9.splitlines() if "缺源树" in ln][:1]))
    pass_counts = longrace_sched.verdict_counts([{"verdict": "PASS"}])
    checks.append(("leftover pid after tree kill => member FAIL (red)",
                   member_final_status(
                       pass_counts,
                       [{"rc": 124, "timeout": True, "leaks": [123]}])
                   == "FAIL", "leaks => FAIL"))
    checks.append(("not-applicable record is not forced red by rc=2",
                   member_final_status(
                       longrace_sched.verdict_counts(
                           [{"verdict": "NOT-APPLICABLE"}]),
                       [{"rc": 2, "timeout": False,
                         "not_applicable": "缺源树"}])
                   == "NOT-APPLICABLE", "na => NOT-APPLICABLE"))

    # 7) stale per-case JSON: a crashing driver must not be judged from the
    #    previous round's artifact.
    stale_member = matrix.Member(
        env="selftest", engine="fake", suite="stale",
        cmd="false", singleton_cmd="true", engine_class="qemu",
        singleton_case="fake-case", case_source="stale.json",
        case_schema="ansibench")
    (repo / "stale.json").write_text(json.dumps(
        {"cases": [{"case": "fake-case", "klass": "pass",
                    "run_seconds": 1.0}]}))
    stale_report = base / "reports" / "longrace" / "2026-12-05-20"
    rc_st = run_longrace(
        repo, stale_report, [stale_member], {("selftest-fake", "stale")},
        thresholds, 3600, None, "", "selftest", base / "logs-stale", True, [])
    m_st = (stale_report / "members.tsv").read_text().splitlines()[1].split("\t")
    rows_st = (stale_report / "cases.tsv").read_text().splitlines()[1:]
    checks.append(("stale JSON after crashing driver => FAIL (not PASS)",
                   rc_st != 0 and m_st[-1] == "FAIL"
                   and not any("\tfake-case\t" in row for row in rows_st),
                   "rc=%d status=%s rows=%d"
                   % (rc_st, m_st[-1], len(rows_st))))

    # 8) timeout of a driver that spawns a setsid grandchild (simulator shape)
    spawn = repo / "spawn_driver.py"
    spawn.write_text(
        "import subprocess, sys, time\n"
        "child = subprocess.Popen(['sleep', '300'], start_new_session=True)\n"
        "open(sys.argv[1], 'w').write(str(child.pid))\n"
        "time.sleep(300)\n", encoding="utf-8")
    spawn_pid = base / "lr-spawn.pid"
    spawn_log = base / "lr-spawn.log"
    spawn_leaks: list[int] = []
    rc_sp = run_cmd("python3 spawn_driver.py %s" % spawn_pid, repo,
                    spawn_log, timeout=1, leaks=spawn_leaks)
    child_pid = 0
    if spawn_pid.is_file():
        try:
            child_pid = int(spawn_pid.read_text().strip())
        except ValueError:
            child_pid = 0
    alive = False
    if child_pid:
        try:
            os.kill(child_pid, 0)
            alive = True
        except (ProcessLookupError, PermissionError):
            alive = False
    if alive:
        try:
            os.kill(child_pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    log_size = spawn_log.stat().st_size if spawn_log.is_file() else 0
    checks.append(("timeout kills setsid grandchild + non-empty failure log",
                   rc_sp == TIMEOUT_RC and child_pid > 0 and not alive
                   and spawn_leaks == [] and log_size > 0,
                   "rc=%s pid=%s alive=%s leaks=%s log=%d"
                   % (rc_sp, child_pid, alive, spawn_leaks, log_size)))

    # 9) member rc=1 with all-PASS JSON must be FAIL (static + workqueue).
    rc1_runner = repo / "rc1_runner.py"
    rc1_runner.write_text(
        "import json, sys\n"
        "out = sys.argv[sys.argv.index('--json-out') + 1]\n"
        "json.dump({'cases': [{'name': 'fake-case', 'klass': 'pass', "
        "'run_seconds': 1.0}]}, open(out, 'w'))\n"
        "sys.exit(1)\n", encoding="utf-8")
    git(repo, "add", "rc1_runner.py")
    git(repo, "commit", "-qm", "rc1 runner")
    rc1_member = matrix.Member(
        env="selftest", engine="fake", suite="rc1",
        cmd="python3 rc1_runner.py --json-out cases_rc1.json",
        singleton_cmd="true", engine_class="qemu", singleton_case="fake-case",
        case_source="cases_rc1.json", case_schema="ansibench")
    rc1_report = base / "reports" / "longrace" / "2026-12-05-40"
    rc1_rc = run_longrace(
        repo, rc1_report, [rc1_member], {("selftest-fake", "rc1")},
        thresholds, 3600, None, "", "selftest", base / "logs-rc1", True, [])
    rc1_rows = (rc1_report / "members.tsv").read_text().splitlines()[1:]
    rc1_manifest = (rc1_report / "manifest.tsv").read_text().splitlines()[1]
    rc1_cases = (rc1_report / "cases.tsv").read_text()
    rc1_logs = " ".join(
        p.read_text(encoding="utf-8", errors="replace")
        for p in (base / "logs-rc1").glob("*.log"))
    checks.append(("member rc=1 with all-PASS JSON => FAIL (static)",
                   rc1_rc == 1 and rc1_rows[0].split("\t")[-1] == "FAIL"
                   and rc1_manifest.split("\t")[2] == "1",
                   "rc=%d status=%s manifest_rc=%s"
                   % (rc1_rc, rc1_rows[0].split("\t")[-1],
                      rc1_manifest.split("\t")[2])))
    checks.append(("rc=1 failure keeps per-case artifact as evidence",
                   "fake-case" in rc1_cases
                   and "member rc=1 with per-case JSON" in rc1_logs,
                   "cases=%d" % (len(rc1_cases.splitlines()) - 1)))
    checks.append(("member_final_status rc=1 => FAIL (workqueue)",
                   member_final_status(pass_counts,
                                       [{"rc": 1, "timeout": False}])
                   == "FAIL", "rc=1 => FAIL"))
    blocked_counts = longrace_sched.verdict_counts([{"verdict": "BLOCKED"}])
    known_counts = longrace_sched.verdict_counts(
        [{"verdict": "PASS"}, {"verdict": "KNOWN-FAIL"}])
    checks.append(("member_final_status blocked rc=1 => not FAIL",
                   member_final_status(
                       blocked_counts,
                       [{"rc": 1, "timeout": False,
                         "cases": [{"verdict": "blocked"}]}])
                   == "BLOCKED", "blocked rc=1 => BLOCKED"))
    checks.append(("member_final_status known-fail rc=1 => not FAIL",
                   member_final_status(
                       known_counts,
                       [{"rc": 1, "timeout": False,
                         "cases": [{"verdict": "known-fail"}]}])
                   == "PASS", "known-fail rc=1 => PASS"))
    checks.append(("member_final_status all-PASS cases rc=1 => FAIL",
                   member_final_status(
                       pass_counts,
                       [{"rc": 1, "timeout": False,
                         "cases": [{"verdict": "pass"}]}])
                   == "FAIL", "all-pass rc=1 => FAIL"))
    checks.append(("member_final_status fail verdict rc=1 => FAIL",
                   member_final_status(
                       longrace_sched.verdict_counts([{"verdict": "FAIL"}]),
                       [{"rc": 1, "timeout": False,
                         "cases": [{"verdict": "fail"}]}])
                   == "FAIL", "fail rc=1 => FAIL"))
    checks.append(("member_final_status rc=2 blocked => FAIL",
                   member_final_status(
                       blocked_counts,
                       [{"rc": 2, "timeout": False,
                         "cases": [{"verdict": "blocked"}]}])
                   == "FAIL", "rc=2 => FAIL"))
    checks.append(("member_final_status empty cases rc=1 => FAIL",
                   member_final_status(
                       pass_counts,
                       [{"rc": 1, "timeout": False, "cases": []}])
                   == "FAIL", "empty cases rc=1 => FAIL"))

    # 9b) static blocked rc=1 (real driver exit convention) is BLOCKED, not FAIL.
    blk_runner = repo / "blocked_runner.py"
    blk_runner.write_text(
        "import json, sys\n"
        "out = sys.argv[sys.argv.index('--json-out') + 1]\n"
        "json.dump({'cases': [{'name': 'fake-case', 'klass': 'blocked', "
        "'run_seconds': 1.0}]}, open(out, 'w'))\n"
        "sys.exit(1)\n", encoding="utf-8")
    git(repo, "add", "blocked_runner.py")
    git(repo, "commit", "-qm", "blocked runner")
    blk_member = matrix.Member(
        env="selftest", engine="fake", suite="blk",
        cmd="python3 blocked_runner.py --json-out cases_blk.json",
        singleton_cmd="true", engine_class="qemu", singleton_case="fake-case",
        case_source="cases_blk.json", case_schema="ansibench")
    blk_report = base / "reports" / "longrace" / "2026-12-05-41"
    blk_rc = run_longrace(
        repo, blk_report, [blk_member], {("selftest-fake", "blk")},
        thresholds, 3600, None, "", "selftest", base / "logs-blk", True, [])
    blk_row = (blk_report / "members.tsv").read_text().splitlines()[1].split("\t")
    checks.append(("static blocked rc=1 => status BLOCKED, not red",
                   blk_rc == 0 and blk_row[-1] == "BLOCKED",
                   "rc=%d status=%s" % (blk_rc, blk_row[-1])))

    fails = sum(0 if ok else 1 for _, ok, _ in checks)
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} ({detail})")
    print(f"longrace --self-test: {'PASS' if fails == 0 else 'FAIL'} "
          f"({len(checks) - fails}/{len(checks)})")
    if args.selftest_dir:
        keep_to = Path(args.selftest_dir)
        shutil.rmtree(keep_to, ignore_errors=True)
        shutil.copytree(base, keep_to)
        print(f"  kept: {keep_to}")
    if not args.keep and not args.selftest_dir:
        shutil.rmtree(base, ignore_errors=True)
    elif args.keep:
        print(f"  kept: {base}")
    return 0 if fails == 0 else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="longrace 编排：预构建 + 覆盖矩阵 + 单例筛选 + 报告",
        epilog="运行期报告落 <test-artifacts>/longrace/（不入库）；构建/探查在"
               "longrace 窗口外完成。")
    ap.add_argument("--repo-root", default=str(_REPO_ROOT),
                    help="仓库根（证据脚本用临时干净副本；默认本脚本所在仓库）")
    ap.add_argument("--root", default=None,
                    help="test-artifacts 根（默认 <repo>/.dadao/tests）")
    ap.add_argument("--date", default=None)
    ap.add_argument("--member", action="append", default=None,
                    help="scope:suite=cmd（单成员冒烟；跳过预构建与单例门控）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--prebuild", action="store_true")
    ap.add_argument("--prebuild-plan", action="store_true",
                    help="只打印预构建命令（含 --variant fast 的无断言标注）")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--only", default=None, help="预构建项子集（逗号分隔）")
    ap.add_argument("--variant", choices=("opt", "fast"), default="opt",
                    help="gem5 变体：opt（默认，release+断言）/ fast（无断言）")
    ap.add_argument("--prebuild-dir", default=None)
    ap.add_argument("--probe-out", default=None)
    ap.add_argument("--probe-timeout", type=int, default=3600)
    ap.add_argument("--only-member", action="append", default=None,
                    help="只考虑给定 scope:suite（证据/排查用；其余成员不入longrace 集合）")
    ap.add_argument("--singleton-json", default=None,
                    help="--probe 产出的单例墙钟 JSON（longrace必需）")
    ap.add_argument("--threshold", action="append", default=None,
                    help="key=seconds；key 先按引擎档（qemu/gem5/rtl），再按套件")
    ap.add_argument("--budget-hours", type=float, default=8.0)
    ap.add_argument("--timeout-factor", type=float,
                    default=DEFAULT_TIMEOUT_FACTOR,
                    help="成员级 timeout = 最近一次成功 wall_s × factor"
                         "（默认 3，允许 2–3；首次运行无历史时用 4 h 默认）")
    ap.add_argument("--gem5-opt-wall", type=float, default=None,
                    help="同一 case 的 gem5.opt 实测墙钟（秒；配 --gem5-fast-wall 出加速比）")
    ap.add_argument("--gem5-fast-wall", type=float, default=None,
                    help="同一 case 的 gem5.fast 实测墙钟（秒；报告标注无断言）")
    ap.add_argument("--allow-dirty", action="store_true")
    ap.add_argument("--allow-overwrite", action="store_true")
    ap.add_argument("--machine", default=None)
    ap.add_argument("--log-dir", default=None)
    ap.add_argument("--scheduler", choices=("static", "workqueue"),
                    default="workqueue",
                    help="workqueue（默认）= worker 池 + 中心队列（固定 116 worker）；"
                         "static = 既有成员级顺序路径（兼容/回退；"
                         "--member/--marathon 冒烟与长尾路径始终 static）")
    ap.add_argument("--nodes", default=None,
                    help="节点清单 name[:local|ssh][@cores]；默认 l3_run 台账"
                         "去掉 local 主控")
    ap.add_argument("--include-local", action="store_true",
                    help="--nodes 未给出时也把 local 主控当评测节点（默认排除）")
    ap.add_argument("--heartbeat-interval", type=int,
                    default=longrace_sched.HEARTBEAT_INTERVAL_S,
                    help="worker 心跳间隔秒（默认 180；连续 %d 个周期未心跳才探测判死）"
                         % longrace_sched.HEARTBEAT_MISS_LIMIT)
    ap.add_argument("--sync-artifacts", choices=("auto", "always", "never"),
                    default="auto",
                    help="评测前把主控机构建产物同步到远端节点（生产者-消费者；"
                         "auto=有远端节点就同步，local-only 跳过；never=不同步）")
    ap.add_argument("--preflight-run", action="store_true",
                    help="只跑前置（主控机三组 IDL+inst / tiny+inst / vast+arch "
                         "+ 节点语料源树 nodes-source-state），写 preflight.tsv "
                         "后退出（fail-closed）")
    ap.add_argument("--preflight-dir", default=None,
                    help="--preflight-run 的报告目录（默认 .longrace/logs/preflight/<date>）")
    ap.add_argument("--preflight-jobs", type=int, default=None,
                    help="前置 lane 并发数（默认 = lane 数；"
                         "LONGRACE_PREFLIGHT_JOBS 亦生效；不超过 lane 数）")
    ap.add_argument("--marathon", choices=("list", "run"), default=None,
                    help="marathon 长尾集合：list 打印清单 / run 执行该集合"
                         "（用户单独启动；复用 --singleton-json/--threshold/--member）")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--keep", action="store_true",
                    help="保留 .longrace 私有工作区（默认预构建先 rm -rf "
                         "source/build/logs/tmp 再全量重建）；self-test 亦保留临时树")
    ap.add_argument("--selftest-dir", default=None,
                    help="copy the self-test tree here (evidence inspection)")
    ap.add_argument("--tmp-root", default=None)
    writer_guard.add_arguments(ap)
    args = ap.parse_args(argv)

    if not 2.0 <= args.timeout_factor <= 3.0:
        sys.stderr.write("ERROR: --timeout-factor 必须在 2–3 之间\n")
        return 2
    if args.self_test:
        return cmd_selftest(args)

    repo = Path(args.repo_root).resolve()
    thresholds = thresholds_from_args(args.threshold)
    date = args.date or today()

    if args.prebuild:
        return cmd_prebuild(args, repo, date)
    if args.probe:
        args.probe_out = args.probe_out or str(
            repo / ".dadao" / "tests" / "prebuild" / date / "singletons.json")
        return cmd_probe(args, repo)

    if args.preflight_run:
        out_dir = (Path(args.preflight_dir) if args.preflight_dir
                   else repo / ".longrace" / "logs" / "preflight" / date)
        try:
            rows = longrace_sched.run_preflight(repo, out_dir,
                                                jobs=args.preflight_jobs)
            nodes = longrace_sched.resolve_nodes(args.nodes,
                                                 args.include_local)
            rows += longrace_sched.preflight_nodes_source_state(
                repo, out_dir, nodes)
        except longrace_sched.SchedulerError as exc:
            print(f"check-longrace: preflight FAIL — {exc}")
            return 1
        _write_preflight_tsv(out_dir, rows)
        for row in rows:
            print("preflight[%s] %s rc=%s wall=%ss log=%s"
                  % (row["group"], row["status"], row["rc"], row["wall_s"],
                     row["log"]))
        ok = all(r["rc"] == 0 for r in rows)
        print("check-longrace: preflight %s -> %s"
              % ("PASS" if ok else "FAIL", out_dir / "preflight.tsv"))
        return 0 if ok else 1

    members = matrix.DEFAULT_MEMBERS
    if args.dry_run:
        print(f"check-longrace: DRY-RUN date={date} members={len(members)} "
              f"repo={repo} scheduler={args.scheduler}")
        info: dict = {}
        items: list = []
        if args.scheduler == "workqueue":
            try:
                nodes = longrace_sched.resolve_nodes(args.nodes,
                                                     args.include_local)
                print("  nodes: " + ", ".join(
                    f"{n.name}({n.transport},cores={n.cores},"
                    f"vivado={str(n.vivado).lower()},workers={n.workers})"
                    for n in nodes))
                print("  workers total: %d"
                      % sum(n.workers for n in nodes))
            except longrace_sched.SchedulerError as exc:
                print(f"  nodes: ERROR — {exc}")
            # Enumerate the run set exactly as a real run would (fail-closed).
            try:
                items = longrace_sched.items_from_members(
                    members, None, {}, {},
                    lambda m: longrace_sched.MEMBER_EST_FALLBACK_S,
                    repo=repo, catalog_info=info)
            except longrace_sched.CatalogError as exc:
                print(f"check-longrace: DRY-RUN FAIL — case catalog: {exc}")
                return 1
        for m in members:
            status = "PENDING_DEP" if m.pending_dep else "runnable"
            print(f"  {m.scope}:{m.suite}\t{status}\t{m.engine_class}\t"
                  f"threshold={threshold_for(m, thresholds)}s")
            if not m.pending_dep:
                ci = info.get(m.key) or {}
                print(f"      catalog={ci.get('catalog', '-')} "
                      f"items={ci.get('items', '-')} "
                      f"excluded={len(ci.get('excluded') or [])}"
                      + (" (single_case)" if ci.get("single_case") else ""))
                print(f"      $ {m.cmd}")
        if args.scheduler == "workqueue":
            zero = [it.item_id for it in items if not it.cases]
            print(f"  items total: {len(items)}; "
                  f"item cases total: "
                  f"{sum(len(it.cases) or 1 for it in items)}; "
                  f"zero-case items: {len(zero)}"
                  + (f" {zero}" if zero else ""))
            print("  excluded total: %d"
                  % sum(len((ci or {}).get("excluded") or [])
                        for ci in info.values()))
        print(f"check-longrace: structural cells = {len(matrix.STRUCTURAL)}")
        for env, engine, suite, reason in matrix.STRUCTURAL:
            print(f"  {env}-{engine}:{suite}\tnot-applicable\t{reason}")
        return 0

    if args.marathon == "list":
        return cmd_marathon(args, repo, members, thresholds, date)

    # dirty tree refuses (user 2026-12-05: 脏树拒绝).
    dirty = dirty_entries(repo)
    if dirty and not args.allow_dirty:
        sys.stderr.write(
            "check-longrace: FAIL — 工作树不干净，拒绝启动（先提交或清理）：\n  "
            + "\n  ".join(dirty[:20]) + "\n")
        return DIRTY_RC

    root = Path(args.root) if args.root else repo / ".dadao" / "tests"
    if args.marathon:
        return cmd_marathon(args, repo, members, thresholds, date)
    report = root / "longrace" / date
    if report.exists() and any(report.iterdir()) and not args.allow_overwrite:
        sys.stderr.write(
            f"check-longrace: FAIL — 报告目录已存在（同一天不覆盖）：{report}\n")
        return 2

    if args.member:
        overrides = [parse_member(raw) for raw in args.member]
        fake = [matrix.Member(env="override", engine="override", suite=suite,
                              cmd=cmd, singleton_cmd=cmd,
                              engine_class="qemu", singleton_case="override",
                              scope_name=scope)
                for scope, suite, cmd in overrides]
        prebuild_dir = Path(args.prebuild_dir) if args.prebuild_dir else None
        return run_longrace(repo, report, fake, {m.key for m in fake},
                         thresholds, int(args.budget_hours * 3600),
                         prebuild_dir, "member-override", args.machine,
                         Path(args.log_dir) if args.log_dir
                         else repo / ".longrace" / "logs" / "members", True,
                         None, args.gem5_opt_wall, args.gem5_fast_wall,
                         timeout_factor=args.timeout_factor)

    singletons: dict[tuple[str, str], dict] = {}
    if args.singleton_json:
        singletons = load_singletons(Path(args.singleton_json))
    if args.singleton_json is None:
        sys.stderr.write(
            "check-longrace: FAIL — 缺少单例墙钟；先跑 `--probe`（longrace 窗口外）"
            "或用 `--singleton-json` 指定。\n")
        return 2

    only = None
    if args.only_member:
        only = set()
        for raw in args.only_member:
            try:
                scope, suite = raw.split(":", 1)
            except ValueError:
                raise SystemExit(f"ERROR: --only-member 需形如 scope:suite，得到 {raw!r}")
            only.add((scope, suite))
    run_keys, marathon_rows, unprobed = plan(members, singletons, thresholds, only)
    if unprobed:
        sys.stderr.write(
            "check-longrace: FAIL — 有成员缺少单例墙钟（fail-closed）："
            + ", ".join(unprobed) + "\n")
        return 2

    prebuild_dir = Path(args.prebuild_dir) if args.prebuild_dir else None
    guard = writer_guard.start_guard(args, writer_guard.default_reader_paths(),
                                     label="longrace")
    rc = run_longrace(repo, report, members, run_keys, thresholds,
                   int(args.budget_hours * 3600), prebuild_dir,
                   args.singleton_json or "", args.machine,
                   Path(args.log_dir) if args.log_dir
                   else repo / ".longrace" / "logs" / "members", args.allow_dirty,
                   marathon_rows, args.gem5_opt_wall, args.gem5_fast_wall,
                   timeout_factor=args.timeout_factor,
                   scheduler=args.scheduler,
                   sched_options={
                       "nodes": args.nodes,
                       "include_local": args.include_local,
                       "heartbeat_interval": args.heartbeat_interval,
                       "sync_artifacts": args.sync_artifacts,
                       "preflight_jobs": args.preflight_jobs})
    if not writer_guard.finish_guard(guard):
        return rc or 1
    if prebuild_dir:
        build_tsv = prebuild_dir / "build.tsv"
        if build_tsv.is_file():
            shutil.copyfile(build_tsv, report / "build.tsv")
    return rc


if __name__ == "__main__":
    sys.exit(main())
