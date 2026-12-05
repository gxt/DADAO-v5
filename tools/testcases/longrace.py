#!/usr/bin/env python3
"""longrace.py — longrace 编排（m20-infra-042：预构建 + 覆盖矩阵 + 单例筛选）。

与旧版（``TESTCASES-076t`` 的成员级顺序编排）相比，本版把三件事分开：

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
    cases.tsv      env engine suite case wall_s verdict source
    members.tsv    env engine suite cases wall_s longest_case_s mean_case_s ...
    marathon.tsv   env engine suite case singleton_s threshold_s engine_class cause
    coverage.tsv   env engine suite status reason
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
import hashlib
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
sys.path.insert(0, str(_REPO_ROOT / "tools" / "infra"))
import longrace_matrix as matrix  # noqa: E402
import report_io  # noqa: E402
import writer_guard  # noqa: E402

HEADER = report_io.HEADER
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


def run_cmd(cmd: str, repo: Path, log: Path, timeout: int | None = None) -> int:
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
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            fh.write(f"\nlongrace: TIMEOUT after {timeout}s\n")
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


def collect_cases(schema: str, path: Path) -> list[dict]:
    """Read one member's per-case JSON; never invent a verdict or a wall."""
    if not path.is_file():
        return []
    try:
        doc = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return []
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
            name = rec.get("benchmark") or rec.get("name") or rec.get("case")
            if rec.get("opt"):
                name = f"{name}(-{rec['opt']})"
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


# ---------------------------------------------------------------------------
# prebuild
# ---------------------------------------------------------------------------

def reset_workspace(repo: Path, keep: bool) -> Path:
    """Fresh longrace workspace unless ``--keep``.

    Every launch starts from an empty ``.longrace/{source,build,logs,tmp}`` and
    rebuilds in place (user 2026-12-05); ``--keep`` reuses the previous one.
    """
    ws = repo / ".longrace"
    if not keep:
        for sub in ("source", "build", "logs", "tmp"):
            shutil.rmtree(ws / sub, ignore_errors=True)
    ws.mkdir(parents=True, exist_ok=True)
    (ws / "source").mkdir(parents=True, exist_ok=True)
    (ws / "build").mkdir(parents=True, exist_ok=True)
    # musl/busybox are read-only dependencies of the Linux suite: their own
    # private builds are explicitly unsupported, so mirror the shared products
    # into the private layout (read-only; never written by longrace).
    for rel, target in (("source/musl", repo / ".work/source/musl"),
                        ("build/busybox", repo / ".work/build/busybox")):
        link = ws / rel
        if target.is_dir() and not link.exists() and not link.is_symlink():
            link.symlink_to(target)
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
        log = log_dir / f"m20-infra-042-build-{item['name']}.log"
        note = ""
        if item["name"] == "gem5":
            note = (f"  target=build/DADAO/gem5.{args.variant}"
                    + (f" [{variant_note}]" if args.variant == "fast" else ""))
        print(f"longrace-prebuild: [{item['name']}] $ {cmd}{note}", flush=True)
        if getattr(args, "prebuild_plan", False):
            continue
        if item.get("manual"):
            rows.append({"item": item["name"], "kind": item["kind"],
                         "cmd": cmd, "wall_s": 0.0, "rc": 0,
                         "status": "MANUAL", "reason": item["manual"],
                         "variant": "", "assertions": "",
                         "sha256": {}, "log": str(log)})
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
        if int(rec.get("rc", 0)) != 0:
            unprobed.append(f"{m.scope}:{m.suite} (probe rc={rec.get('rc')})")
            continue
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


def run_longrace(repo: Path, report: Path, members: list[matrix.Member],
              run_keys: set[tuple[str, str]] | None,
              thresholds: dict[str, int], budget_s: int,
              prebuild_dir: Path | None, singleton_source: str,
              machine: str | None, log_dir: Path,
              allow_dirty: bool, marathon_rows: list[list] | None = None,
              gem5_opt_wall: float | None = None,
              gem5_fast_wall: float | None = None,
              command: str = "make longrace",
              timeout_factor: float = DEFAULT_TIMEOUT_FACTOR) -> int:
    report.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    started_utc = utc_now()
    started = time.monotonic()

    # coverage table: every matrix cell is present, N/A included.
    coverage_rows = []
    for m in members:
        if m.pending_dep:
            coverage_rows.append([m.env, m.engine, m.suite, "pending",
                                  f"PENDING_DEP {m.pending_dep}: "
                                  f"{m.pending_reason}"])
        else:
            coverage_rows.append([m.env, m.engine, m.suite, "runnable", ""])
    for env, engine, suite, reason in matrix.STRUCTURAL:
        coverage_rows.append([env, engine, suite, "not-applicable", reason])
    _write_tsv(report / "coverage.tsv", ["env", "engine", "suite", "status",
                                         "reason"], coverage_rows)

    history = load_member_history(report.parent)
    pending = [m for m in members if m.pending_dep]
    manifest_rows = []
    case_rows = []
    member_rows = []

    for m in members:
        if m.pending_dep:
            continue
        if run_keys is not None and m.key not in run_keys:
            continue
        log = log_dir / f"longrace-{report.name}-{m.scope}-{m.suite}.log"
        print(f"check-longrace: [{m.scope}:{m.suite}] $ {m.cmd}  (log {log})",
              flush=True)
        timeout_s, timeout_basis = member_timeout(m, history, timeout_factor)
        t0 = time.monotonic()
        rc = run_cmd(m.cmd, repo, log, timeout=timeout_s)
        wall = round(time.monotonic() - t0, 3)
        manifest_rows.append([m.scope, m.suite, rc, str(log)])
        cases = []
        if m.case_source:
            src = Path(m.case_source)
            if not src.is_absolute():
                src = repo / m.case_source
            cases = collect_cases(m.case_schema, src)
        walls = [c["wall_s"] for c in cases if c["wall_s"] is not None]
        for c in cases:
            case_rows.append([m.env, m.engine, m.suite, c["case"],
                              c["wall_s"], c["verdict"], m.case_source])
        member_rows.append([
            m.env, m.engine, m.suite, len(cases), wall,
            max(walls) if walls else "", round(sum(walls) / len(walls), 3)
            if walls else "", m.engine_class, threshold_for(m, thresholds),
            timeout_s, timeout_basis,
            "PASS" if rc == 0 else ("TIMEOUT" if rc == TIMEOUT_RC else "FAIL")])
        print(f"check-longrace: [{m.scope}:{m.suite}] rc={rc} wall={wall}s "
              f"cases={len(cases)}", flush=True)

    finished_utc = utc_now()
    total_wall = round(time.monotonic() - started, 3)
    budget_status = "BUDGET_OVER" if total_wall > budget_s else "OK"

    _write_tsv(report / "manifest.tsv", HEADER, manifest_rows)
    _write_tsv(report / "cases.tsv",
               ["env", "engine", "suite", "case", "wall_s", "verdict",
                "source"], case_rows)
    _write_tsv(report / "members.tsv",
               ["env", "engine", "suite", "cases", "wall_s",
                "longest_case_s", "mean_case_s", "engine_class",
                "threshold_s", "timeout_s", "timeout_basis", "status"],
               member_rows)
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
        "default_member_timeout_s": DEFAULT_MEMBER_TIMEOUT_S,
        "singleton_source": singleton_source,
        "prebuild_dir": str(prebuild_dir) if prebuild_dir else "",
        "gem5": gem5_meta,
        "pending_dep": [{"env": m.env, "engine": m.engine, "suite": m.suite,
                         "dep": m.pending_dep, "reason": m.pending_reason}
                        for m in pending],
        "members": [{"scope": m.scope, "suite": m.suite, "env": m.env,
                     "engine": m.engine, "cmd": m.cmd,
                     "engine_class": m.engine_class} for m in members],
    })
    (report / "run.log").write_text("\n".join([
        f"check-longrace {report.name}  ({started_utc} .. {finished_utc})",
        f"  total_wall={total_wall}s budget={budget_s}s status={budget_status}",
        *[f"  {r[0]}:{r[1]}\trc={r[2]}\t{r[3]}" for r in manifest_rows],
        "  pending_dep: " + (", ".join(
            f"{m.scope}:{m.suite}({m.pending_dep})" for m in pending) or "-"),
    ]) + "\n")

    red = [f"{r[0]}:{r[1]}" for r in manifest_rows
           if int(r[2]) not in (0, TIMEOUT_RC)]
    timed_out = [f"{r[0]}:{r[1]}" for r in manifest_rows
                 if int(r[2]) == TIMEOUT_RC]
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

    # 1) dirty tree refusal / restore
    (repo / "dirty.tmp").write_text("x\n")
    dirty = dirty_entries(repo)
    checks.append(("untracked file makes the tree dirty", bool(dirty), str(dirty)))
    (repo / "dirty.tmp").unlink()
    checks.append(("deleting it restores a clean tree", not dirty_entries(repo), ""))
    (repo / "cases.json").write_text(json.dumps({"cases": [
        {"name": "fake-case", "klass": "pass", "run_seconds": 1.0}]}))
    git(repo, "add", "cases.json")
    git(repo, "commit", "-qm", "cases")
    clean_head = git_head(repo)

    fake = matrix.Member(env="selftest", engine="fake", suite="ok",
                         cmd="true", singleton_cmd="true", engine_class="qemu",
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
              "meta.json", "run.log", "marathon.tsv"}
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
                   m4[11] == "TIMEOUT" and rc == 0, f"status={m4[11]} rc={rc}"))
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

    members = matrix.DEFAULT_MEMBERS
    if args.dry_run:
        print(f"check-longrace: DRY-RUN date={date} members={len(members)} "
              f"repo={repo}")
        for m in members:
            status = "PENDING_DEP" if m.pending_dep else "runnable"
            print(f"  {m.scope}:{m.suite}\t{status}\t{m.engine_class}\t"
                  f"threshold={threshold_for(m, thresholds)}s")
            if not m.pending_dep:
                print(f"      $ {m.cmd}")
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
                   timeout_factor=args.timeout_factor)
    if not writer_guard.finish_guard(guard):
        return rc or 1
    if prebuild_dir:
        build_tsv = prebuild_dir / "build.tsv"
        if build_tsv.is_file():
            shutil.copyfile(build_tsv, report / "build.tsv")
    return rc


if __name__ == "__main__":
    sys.exit(main())
