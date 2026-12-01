#!/usr/bin/env python3
"""l3_run.py -- L3 orchestration: full QEMU + sampled gem5/chipyard, fanned out.

Coverage contract (user 2026-11-30 ruling, ``m20-infra-012``)
------------------------------------------------------------
* **QEMU is full**: ``tests/inst`` (one image per ``.S``) and
  ``tests/arch`` (``--level all``) run every case on qemu-system.
* **gem5 / chipyard are sampled**: gem5 FS ``{atomic,timing}`` and chipyard
  ``{Tiny,Vast}`` run a seeded sample (default inst 20 / arch 8 per applicable
  model, never 0).  The seed and every selected id are written to the report
  and printed, so a run is replayable.
* **Applicability is explicit**: ``tests/data/cost-model.yaml`` carries one row
  per (corpus, engine, variant); non-applicable cells carry a structural
  reason + basis (never "too slow").  The report prints the live case count of
  every cell and reconciles it against the enumeration (missing *or* extra is
  an error).
* **Case-level sharding + weighted LPT**: each cell's cases are assigned one by
  one to the host with the lowest projected load / capacity, capacity =
  3/4 cores (48/48/48/30/30/30/30/12 = 276 slots).  ``--no-case-shard``
  assigns a whole member to one host on purpose; the balance guard then fails.
* **Fail-closed fan-out**: an unreachable node, a missing per-host result or a
  case-count mismatch makes the run rc!=0.  There is no silent partial pass.
* **Merged-master only**: a real run refuses a dirty tree or HEAD != master
  (``--allow-nonmaster`` is for the evidence/self-test path only).

Report trio (``docs/Process-09 §4/§8``, consumed by ``check-l3-report``)
------------------------------------------------------------------------
``<test-artifacts>/l3/<YYYYMMDDTHHMMSSZ>/``::

    manifest.tsv   scope<TAB>suite<TAB>rc<TAB>log
    meta.json      command / started_utc / finished_utc / commit / ...
    run.log        per-host case counts + wall + coverage + exit marker
    coverage.tsv   platform x model x corpus grid with live counts
    seed.json      seed + every sampled id (replay)
    logs/<scope>-<suite>.log

Worker protocol
---------------
The master writes ``worker.py`` + ``jobs.json``, copies them into the node's
``<repo>/.work/l3/<stamp>/`` and runs the worker there; logs and per-case
artifacts stay inside the node repository (no ``/tmp``).  The worker writes
``results.jsonl`` which the master collects over ssh.  Each job is a member
slice: a list of commands plus the case ids it must account for.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import report_io

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "infra"))
sys.path.insert(0, str(REPO_ROOT / "tools" / "testcases"))
import sampling  # noqa: E402
import writer_guard  # noqa: E402

STAMP_RE = re.compile(r"^\d{8}T\d{6}Z$")
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10"]
SSH_TIMEOUT = 10

# Member table = L3's direct membership (single source: this list).  The
# coverage cells below map onto these suite names one to one.
DEFAULT_MEMBERS: list[tuple[str, str, str]] = [
    ("inst", "qemu-system", "l3 cell inst x qemu-system (full)"),
    ("inst", "gem5-fs-atomic", "l3 cell inst x gem5 FS atomic (seed sample)"),
    ("inst", "gem5-fs-timing", "l3 cell inst x gem5 FS timing (seed sample)"),
    ("inst", "chipyard-tiny", "l3 cell inst x chipyard Tiny (seed sample)"),
    ("arch", "qemu-system", "l3 cell arch x qemu-system (full)"),
    ("arch", "gem5-fs-atomic", "l3 cell arch x gem5 FS atomic (seed sample)"),
    ("arch", "gem5-fs-timing", "l3 cell arch x gem5 FS timing (seed sample)"),
    ("arch", "chipyard-vast", "l3 cell arch x chipyard Vast (seed sample)"),
    ("unit", "full", "make check-unit-full"),
    ("inst", "idl", "make check-idl"),
    ("tset", "libc-smoke", "make check-tset-libc-smoke"),
    ("tset", "llvm-smoke", "make check-tset-llvm-smoke"),
    ("tset", "embench-smoke", "make check-tset-embench-smoke"),
    ("tset", "m6-integration", "make test-m6"),
    # Linux K gates moved from L2 to L3 when L2 became the four-engine budgeted
    # layer (m20-infra-012): they are end-to-end full checks, not a sample.
    ("linux", "k0", "make check-linux-k0"),
    ("linux", "k1", "make check-linux-k1"),
    ("linux", "k2", "make check-linux-k2"),
    ("linux", "k5", "make check-linux-k5"),
    ("linux", "k6", "make check-linux-k6"),
    # 25-service table + PTW/TLB carrier probes are outside arch.yaml; keep them
    # in L3 now that L2 no longer runs check-arch-smoke (m20-infra-012).
    ("arch", "smoke-carrier", "make check-arch-smoke"),
]

# (corpus, engine, variant, level/full, suite) -- suite must be in DEFAULT_MEMBERS.
CELLS = [
    ("inst", "qemu", "system", "full"),
    ("inst", "gem5", "fs-atomic", "sample"),
    ("inst", "gem5", "fs-timing", "sample"),
    ("inst", "chipyard", "tiny", "sample"),
    ("arch", "qemu", "system", "full"),
    ("arch", "gem5", "fs-atomic", "sample"),
    ("arch", "gem5", "fs-timing", "sample"),
    ("arch", "chipyard", "vast", "sample"),
]

SUITE = {
    ("inst", "qemu", "system"): "qemu-system",
    ("inst", "gem5", "fs-atomic"): "gem5-fs-atomic",
    ("inst", "gem5", "fs-timing"): "gem5-fs-timing",
    ("inst", "chipyard", "tiny"): "chipyard-tiny",
    ("arch", "qemu", "system"): "qemu-system",
    ("arch", "gem5", "fs-atomic"): "gem5-fs-atomic",
    ("arch", "gem5", "fs-timing"): "gem5-fs-timing",
    ("arch", "chipyard", "vast"): "chipyard-vast",
}
CELL_SUITES = set(SUITE.values())

# Eight hosts: main controller + seven evaluation nodes (cores from the node
# ledger).  L3_HOSTS / --hosts override the list; capacity = cores * 3 / 4.
DEFAULT_HOSTS = [
    ("tao-clab", "local", 64),
    ("server207", "ssh", 64),
    ("server208", "ssh", 64),
    ("ics150", "ssh", 40),
    ("ics160", "ssh", 40),
    ("ics170", "ssh", 40),
    ("ics180", "ssh", 40),
    ("zzx-NF5280", "ssh", 16),
]
REMOTE_REPO = os.environ.get("L3_REMOTE_REPO", "~/DADAO-v5")
BALANCE_WARN = 1.20
BALANCE_FAIL = 1.50


def git_commit() -> str:
    try:
        res = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT,
                             capture_output=True, text=True)
    except OSError:
        return ""
    return res.stdout.strip() if res.returncode == 0 else ""


def _tool_entry(path: Path) -> dict:
    entry: dict = {"path": str(path)}
    if not path.is_file():
        entry["id"] = None
        return entry
    sys.path.insert(0, str(REPO_ROOT / "tools" / "infra"))
    import toolchain_id  # noqa: PLC0415

    kind, value = toolchain_id.content_id(path)
    entry["id"] = f"{kind}:{value}"
    return entry


def toolchain_summary() -> dict:
    sys.path.insert(0, str(REPO_ROOT / "tools" / "infra"))
    import paths  # noqa: PLC0415

    bin_dir = paths.host_toolchain_bin()
    return {
        "clang": _tool_entry(bin_dir / "clang"),
        "lld": _tool_entry(bin_dir / "ld.lld"),
        "qemu": _tool_entry(bin_dir / "qemu-system-dadao"),
        "libc": _tool_entry(paths.target_sysroot_dir() / "lib" / "libc.so"),
    }


def _manifest_log_path(log: Path) -> str:
    try:
        return str(log.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(log)


# ---------------------------------------------------------------------------
# hosts
# ---------------------------------------------------------------------------
def parse_hosts(raw: str | None) -> list[dict]:
    """Host rows: ``name[:local|ssh][@cores]`` comma/space separated."""
    text = (raw or "").replace(",", " ").split()
    if not text:
        return [{"name": n, "transport": t, "cores": c, "weight": c * 3 // 4,
                 "load": 0.0, "cases": 0} for n, t, c in DEFAULT_HOSTS]
    known = {n: (t, c) for n, t, c in DEFAULT_HOSTS}
    hosts = []
    for item in text:
        spec, _, cores = item.partition("@")
        name, _, transport = spec.partition(":")
        if not transport:
            transport = known.get(name, ("ssh", 16))[0]
        if not cores:
            cores = str(known.get(name, ("ssh", 16))[1])
        hosts.append({"name": name, "transport": transport,
                      "cores": int(cores), "weight": max(1, int(cores) * 3 // 4),
                      "load": 0.0, "cases": 0})
    return hosts


# ---------------------------------------------------------------------------
# coverage plan
# ---------------------------------------------------------------------------
def _cost_for(cost: dict, corpus: str, engine: str, variant: str) -> float:
    table = ((cost.get("per_case_s") or {}).get(corpus) or {}).get(engine) or {}
    value = table.get(variant)
    return float(value) if isinstance(value, (int, float)) else 1.0


def _applies(cost: dict, corpus: str, engine: str, variant: str):
    for row in cost.get("applicability") or []:
        if (row.get("corpus") == corpus and row.get("engine") == engine
                and row.get("variant") == variant):
            return bool(row.get("applies")), row.get("reason", ""), row.get("basis", "")
    return None, "not listed in cost-model applicability", ""


def build_cells(seed: str, measure: dict | None, cost: dict,
                cap_cases: int | None = None,
                full_qemu: bool = False,
                qemu_only: bool = False,
                corpus_filter: str = "all") -> dict:
    """Enumerate/sample every applicable cell; return cell -> dict(ids, ...)."""
    cells = {}
    for corpus, engine, variant, mode in CELLS:
        if qemu_only and engine != "qemu":
            continue
        if corpus_filter != "all" and corpus != corpus_filter:
            continue
        applies, reason, basis = _applies(cost, corpus, engine, variant)
        if applies is False:
            cells[(corpus, engine, variant)] = {
                "mode": mode, "applies": False, "reason": reason,
                "basis": basis, "ids": [], "enumerated": 0, "sampled": 0,
            }
            continue
        if corpus == "inst":
            all_ids = sampling.enumerate_inst()
        else:
            all_ids = sampling.enumerate_arch(level="all")
        if mode == "full":
            if cap_cases is None or (full_qemu and engine == "qemu"):
                ids = all_ids
            else:
                n = min(max(1, cap_cases), len(all_ids))
                ids = sampling.select_ids(all_ids, n, seed, corpus + "-cap")
            sampled = len(ids)
        else:
            quota = (((cost.get("quotas") or {}).get("l3") or {})
                     .get("gem5" if engine == "gem5" else "chipyard") or {})
            n = int(quota.get(corpus, 20 if corpus == "inst" else 8))
            if n <= 0:
                raise SystemExit("l3_run: ERROR: sampled quota must be > 0 for "
                                 "%s/%s/%s" % (corpus, engine, variant))
            p = sampling.plan(corpus, n, seed, level="all", cost=cost,
                              measure=measure)
            ids = p["selected"]
            sampled = len(ids)
        if (cap_cases is not None and len(ids) > cap_cases
                and not (full_qemu and engine == "qemu")):
            ids = ids[:max(1, cap_cases)]
            sampled = len(ids)
        cells[(corpus, engine, variant)] = {
            "mode": mode, "applies": True, "reason": reason, "basis": basis,
            "ids": list(ids), "enumerated": len(all_ids), "sampled": sampled,
        }
    return cells


def coverage_rows(cost: dict, cells: dict, subset: str | None = None) -> list[dict]:
    """Three-state coverage ledger.

    ``status`` is one of:
      * ``ran``              -- applicable and planned in this run;
      * ``skipped-subset``   -- applicable, but a subset switch
                               (``--qemu-only`` / ``--corpus``) removed it;
      * ``not-applicable``   -- structurally impossible, with reason+basis.

    A subset cell is *not* "not applicable": it keeps its applicability reason
    and gets an explicit "not run in this subset" reason instead.
    """
    live = {"inst": len(sampling.enumerate_inst()),
            "arch": len(sampling.enumerate_arch(level="all"))}
    rows = []
    for corpus in ("inst", "arch"):
        for engine in ("qemu", "gem5", "chipyard"):
            variants = (((cost.get("per_case_s") or {}).get(corpus) or {})
                        .get(engine) or {})
            for variant in variants:
                applies, reason, basis = _applies(cost, corpus, engine, variant)
                cell = cells.get((corpus, engine, variant))
                if applies is False or (cell is not None
                                        and cell.get("applies") is False):
                    rows.append({"corpus": corpus, "engine": engine,
                                 "variant": variant, "status": "not-applicable",
                                 "reason": reason or "not listed in cost model",
                                 "basis": basis,
                                 "enumerated": live[corpus],
                                 "sampled": 0, "assigned": 0, "ran": 0,
                                 "pass": 0, "fail": 0, "rc": "-"})
                    continue
                if cell is None:
                    rows.append({"corpus": corpus, "engine": engine,
                                 "variant": variant, "status": "skipped-subset",
                                 "reason": "not run in this subset (%s); "
                                           "applicable reason: %s"
                                           % (subset or "filter", reason),
                                 "basis": basis,
                                 "enumerated": live[corpus],
                                 "sampled": 0, "assigned": 0, "ran": 0,
                                 "pass": 0, "fail": 0, "rc": "-"})
                    continue
                rows.append({"corpus": corpus, "engine": engine,
                             "variant": variant, "status": "ran",
                             "reason": reason, "basis": basis,
                             "enumerated": cell["enumerated"],
                             "sampled": cell["sampled"],
                             "assigned": 0, "ran": 0, "pass": 0, "fail": 0,
                             "rc": "-"})
    return rows


# ---------------------------------------------------------------------------
# weighted LPT case-level sharding
# ---------------------------------------------------------------------------
def assign_cases(cell_key, ids: list[str], hosts: list[dict], cost: dict,
                 case_shard: bool = True) -> dict[str, list[str]]:
    corpus, engine, variant = cell_key
    per_case = _cost_for(cost, corpus, engine, variant)
    buckets: dict[str, list[str]] = {h["name"]: [] for h in hosts}
    if not ids:
        return buckets
    if not case_shard:
        # Deliberate imbalance: whole member to the first host (injection path).
        buckets[hosts[0]["name"]] = list(ids)
        return buckets
    for cid in sorted(ids):
        host = min(hosts, key=lambda h: (h["load"] + per_case) / h["weight"])
        buckets[host["name"]].append(cid)
        host["load"] += per_case
        host["cases"] += 1
    return buckets


# ---------------------------------------------------------------------------
# command construction
# ---------------------------------------------------------------------------
def _abs(path: str) -> str:
    """Host-absolute path, resolved by the worker on its own repository.

    Arch drivers run with cwd=work-dir, so simulator/bootrom/config arguments
    must be absolute (arch-umon-011 reproduces the relative-path failure).  The
    literal ``@REPO@`` is replaced by the worker with *that host's* repo root,
    so the same job works locally and on the seven nodes.
    """
    p = Path(path)
    return str(p) if p.is_absolute() else "@REPO@/" + str(p)


def _bin(name: str) -> str:
    return _abs(".dadao/cross-toolchain/bin/" + name)


def _inst_cmd(ids: list[str], platforms: str, work: str, jobs: int,
              extra: list[str], env: dict) -> dict:
    work = _abs(work)
    argv = [sys.executable, "tests/ee-tiny/run_inst_tiny.py",
            "--books-root", "tests/inst", "--platforms", platforms,
            "--jobs", str(jobs), "--work-dir", work,
            "--log-dir", work + "/log", "--json-out", work + "/result.json",
            "--qemu", _bin("qemu-system-dadao"),
            "--bootrom", _abs(".dadao/tests/bootrom/tiny/bootrom_tiny.bin")]
    for cid in ids:
        argv += ["--id", cid]
    argv += extra
    return {"kind": "inst", "argv": argv, "env": env,
            "json_out": work + "/result.json", "timeout": 1800,
            "case_ids": ids}


def _arch_cmd(case_id: str, platforms: str, work: str, extra: list[str],
              env: dict) -> dict:
    work = _abs(work)
    argv = [sys.executable, "tests/arch/run_arch.py", "--level", "all",
            "--platforms", platforms, "--cache-model", "off",
            "--case", case_id, "--mode", sampling.arch_mode_for(case_id),
            "--work-dir", work,
            "--qemu", _bin("qemu-system-dadao"),
            "--llvm-mc", _bin("llvm-mc"),
            "--llvm-objcopy", _bin("llvm-objcopy"),
            "--bootrom", _abs(".dadao/tests/bootrom/step5/bootrom_step5.bin")]
    argv += extra
    return {"kind": "arch", "argv": argv, "env": env,
            "json_out": work + "/run.json", "timeout": 1800,
            "case_ids": [case_id]}


def _chipyard_bin(config: str) -> str:
    return _abs(".work/source/chipyard/sims/verilator/"
                "simulator-chipyard.harness-Wuming" + config + "Config")


def build_jobs(cells: dict, hosts: list[dict], cost: dict, seed: str,
               jobs_per_host: int, cell_shard: bool = True,
               run_id: str | None = None) -> list[dict]:
    jobs: list[dict] = []
    for key, cell in cells.items():
        if not cell.get("applies", True) or not cell["ids"]:
            continue
        corpus, engine, variant = key
        suite = SUITE[key]
        buckets = assign_cases(key, cell["ids"], hosts, cost,
                               case_shard=cell_shard)
        for host in hosts:
            ids = buckets.get(host["name"]) or []
            if not ids:
                continue
            jobs_h = (host["weight"] if jobs_per_host <= 0
                      else min(jobs_per_host, host["weight"]))
            base = ".work/l3/%s/%s-%s-%s" % (run_id or seed, corpus, engine, variant)
            commands = []
            if corpus == "inst":
                if engine == "qemu":
                    commands.append(_inst_cmd(ids, "qemu", base, jobs_h,
                                              [], {"DADAO_TEST_PROFILE": "tiny"}))
                elif engine == "gem5":
                    cpu = "atomic" if variant == "fs-atomic" else "timing"
                    commands.append(_inst_cmd(
                        ids, "gem5", base, jobs_h,
                        ["--gem5", _abs(".work/source/gem5/build/DADAO/gem5.opt"),
                         "--gem5-config", _abs(".work/source/gem5/configs/dadao/fs.py"),
                         "--gem5-args", "--cpu-type " + cpu],
                        {"DADAO_TEST_PROFILE": "tiny"}))
                else:  # chipyard Tiny
                    commands.append(_inst_cmd(
                        ids, "chipyard", base, jobs_h,
                        ["--chipyard", _chipyard_bin("Tiny")],
                        {"DADAO_TEST_PROFILE": "tiny"}))
            else:  # arch: one process per case (run_arch --case takes one id)
                for cid in ids:
                    if engine == "qemu":
                        commands.append(_arch_cmd(cid, "qemu", base + "/" + cid,
                                                  [], {"DADAO_TEST_PROFILE": "vast"}))
                    elif engine == "gem5":
                        cpu = "atomic" if variant == "fs-atomic" else "timing"
                        commands.append(_arch_cmd(
                            cid, "gem5", base + "/" + cid,
                            ["--gem5", _abs(".work/source/gem5/build/DADAO/gem5.opt"),
                             "--gem5-config", _abs(".work/source/gem5/configs/dadao/fs.py")],
                            {"DADAO_TEST_PROFILE": "vast",
                             "PARITY_GEM5_ARGS": "--cpu-type " + cpu}))
                    else:
                        commands.append(_arch_cmd(
                            cid, "chipyard", base + "/" + cid,
                            ["--chipyard-sim", _chipyard_bin("Vast")],
                            {"DADAO_TEST_PROFILE": "vast"}))
            jobs.append({"job_id": "%s-%s-%s-%s" % (corpus, engine, variant,
                                                    host["name"]),
                         "member": "%s:%s" % (corpus, suite),
                         "host": host["name"], "case_ids": ids,
                         "commands": commands})
    return jobs


# ---------------------------------------------------------------------------
# worker (runs on every host; source embedded so nodes need no new checkout)
# ---------------------------------------------------------------------------
WORKER_SRC = r'''#!/usr/bin/env python3
"""L3 worker: run job commands, write results.jsonl (no /tmp anywhere)."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(os.environ.get("L3_REPO", ".")).resolve()


def parse(kind, path, ids):
    """Per-case outcome from a runner artifact; returns list of dicts."""
    p = Path(path)
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text())
    except Exception:
        return []
    out = []
    if kind == "inst":
        for rec in data.get("records", []):
            cid = Path(rec.get("file", "")).stem
            out.append({"id": cid, "ok": bool(rec.get("ok")),
                        "rc": max([v.get("rc", 0) for v in
                                   (rec.get("platforms") or {}).values()] or [0])})
    else:
        for rec in data.get("results", []):
            out.append({"id": rec.get("case"), "ok": rec.get("verdict") in ("PASS", "GAP"),
                        "rc": rec.get("rc", 0), "verdict": rec.get("verdict")})
    want = set(ids)
    return [r for r in out if r["id"] in want or not want]


def main(argv):
    jobs_path, out_path = Path(argv[1]), Path(argv[2])
    jobs = json.loads(jobs_path.read_text())
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w") as fh:
        for job in jobs:
            started = time.time()
            cases = []
            rc_all = 0
            logs = []
            for cmd in job["commands"]:
                env = dict(os.environ)
                env.update(cmd.get("env") or {})
                repo = str(REPO)
                argv = [str(a).replace("@REPO@", repo) for a in cmd["argv"]]
                json_out = str(cmd.get("json_out", "")).replace("@REPO@", repo)
                log = Path(json_out).with_suffix(".log")
                log.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with log.open("w") as lf:
                        rc = subprocess.call(argv, cwd=REPO, env=env,
                                             stdin=subprocess.DEVNULL,
                                             stdout=lf, stderr=subprocess.STDOUT,
                                             timeout=cmd.get("timeout", 1800))
                except subprocess.TimeoutExpired:
                    rc = 124
                except Exception as exc:  # missing binary / bad argv
                    log.write_text("worker: %s: %s\n" % (type(exc).__name__, exc))
                    rc = 127
                rc_all = rc_all or rc
                logs.append(str(log))
                cases.extend(parse(cmd.get("kind"), json_out,
                                   cmd.get("case_ids") or []))
            rec = {"job_id": job["job_id"], "member": job["member"],
                   "host": job["host"], "case_ids": job["case_ids"],
                   "rc": rc_all, "wall_s": round(time.time() - started, 2),
                   "cases": cases, "logs": logs}
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
'''


# ---------------------------------------------------------------------------
# fan-out transport
# ---------------------------------------------------------------------------
def _ssh(host: dict, script: str) -> subprocess.CompletedProcess:
    if host["transport"] == "local":
        return subprocess.run(["bash", "-lc", script], cwd=REPO_ROOT,
                              capture_output=True, text=True)
    return subprocess.run(SSH + [host["name"], script], capture_output=True,
                          text=True, timeout=SSH_TIMEOUT + 3600)


def _remote_path(host: dict, rel: str) -> str:
    return REMOTE_REPO.rstrip("/") + "/" + rel


def preflight(hosts: list[dict]) -> list[str]:
    """Fail-closed node check: reachable repo root + runner file present."""
    errors = []
    for host in hosts:
        if host["transport"] == "local":
            needed = [
                "tests/ee-tiny/run_inst_tiny.py", "tests/arch/run_arch.py",
                ".dadao/cross-toolchain/bin/qemu-system-dadao",
                ".dadao/tests/bootrom/tiny/bootrom_tiny.bin",
                ".dadao/tests/bootrom/step5/bootrom_step5.bin",
            ]
            missing = [p for p in needed if not (REPO_ROOT / p).exists()]
            if missing:
                errors.append("%s: missing %s" % (host["name"], ", ".join(missing)))
            continue
        cmd = ("cd %s && git rev-parse --show-toplevel >/dev/null 2>&1 && "
               "test -f tests/ee-tiny/run_inst_tiny.py && "
               "test -f tests/arch/run_arch.py && "
               "test -x .dadao/cross-toolchain/bin/qemu-system-dadao && "
               "test -f .dadao/tests/bootrom/tiny/bootrom_tiny.bin && "
               "test -f .dadao/tests/bootrom/step5/bootrom_step5.bin && "
               "echo L3_PREFLIGHT_OK"
               % REMOTE_REPO)
        try:
            res = _ssh(host, cmd)
        except (subprocess.TimeoutExpired, OSError) as exc:
            errors.append("%s: ssh failed: %s" % (host["name"], exc))
            continue
        if res.returncode != 0 or "L3_PREFLIGHT_OK" not in res.stdout:
            errors.append("%s: preflight failed rc=%d %s"
                          % (host["name"], res.returncode,
                             (res.stderr or res.stdout).strip()[:200]))
    return errors


def dispatch(hosts: list[dict], jobs: list[dict], stamp: str,
             log_dir: Path) -> tuple[dict, list[str]]:
    """Run every host's slice **concurrently**; return {host: [records]} + errors.

    One thread per host: the weighted-LPT plan only shortens the wall if every
    host's slice is in flight simultaneously (a serial loop makes the wall the
    *sum* of the slices, i.e. the same as one host doing all the work).
    """
    local = REPO_ROOT / ".work" / "l3" / stamp
    local.mkdir(parents=True, exist_ok=True)
    worker = local / "worker.py"
    worker.write_text(WORKER_SRC)
    rel = ".work/l3/%s" % stamp

    def run_host(host: dict) -> tuple[str, list[dict], list[str]]:
        errs: list[str] = []
        host_jobs = [j for j in jobs if j["host"] == host["name"]]
        if not host_jobs:
            return host["name"], [], errs
        jobs_file = local / ("jobs-%s.json" % host["name"])
        jobs_file.write_text(json.dumps(host_jobs))
        out = local / ("results-%s.jsonl" % host["name"])
        if host["transport"] == "local":
            try:
                res = subprocess.run(
                    [sys.executable, str(worker), str(jobs_file), str(out)],
                    cwd=REPO_ROOT, capture_output=True, text=True,
                    stdin=subprocess.DEVNULL, timeout=7200)
            except (subprocess.TimeoutExpired, OSError) as exc:
                errs.append("%s: local worker failed: %s" % (host["name"], exc))
                return host["name"], [], errs
            if res.returncode != 0:
                errs.append("%s: local worker rc=%d %s"
                            % (host["name"], res.returncode,
                               res.stderr.strip()[:200]))
            return host["name"], _read_jsonl(out), errs
        # remote: push worker/jobs, run, pull results.jsonl
        try:
            _ssh(host, "mkdir -p %s" % _remote_path(host, rel))
            for src in (worker, jobs_file):
                subprocess.run(
                    ["scp", "-q", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                     str(src), "%s:%s/" % (host["name"], _remote_path(host, rel))],
                    check=True, capture_output=True, timeout=120)
            run = ("cd %s && python3 %s/worker.py %s/jobs-%s.json %s/results-%s.jsonl "
                   "</dev/null" % (REMOTE_REPO, rel, rel, host["name"], rel,
                                   host["name"]))
            res = _ssh(host, run)
            if res.returncode != 0:
                errs.append("%s: worker rc=%d %s"
                            % (host["name"], res.returncode,
                               res.stderr.strip()[:200]))
            cat = _ssh(host, "cat %s/results-%s.jsonl 2>/dev/null"
                       % (_remote_path(host, rel), host["name"]))
            out.write_text(cat.stdout)
            return host["name"], _read_jsonl(out), errs
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired,
                OSError) as exc:
            errs.append("%s: dispatch failed: %s" % (host["name"], exc))
            return host["name"], [], errs

    results: dict[str, list[dict]] = {}
    errors: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(
            max_workers=max(1, len(hosts))) as pool:
        for name, records, errs in pool.map(run_host, hosts):
            results[name] = records
            errors.extend(errs)
    return results, errors


def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text().splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


# ---------------------------------------------------------------------------
# aggregation
# ---------------------------------------------------------------------------
def aggregate(cells: dict, jobs: list[dict], results: dict[str, list[dict]],
              hosts: list[dict], active_members: set[tuple[str, str]] | None = None
              ) -> tuple[list[dict], list[str], dict]:
    """Reconcile per-case outcomes; returns (member rows, errors, host stats)."""
    errors: list[str] = []
    seen: dict[str, dict] = {}
    host_stats = {h["name"]: {"jobs": 0, "cases": 0, "ran": 0,
                              "pass": 0, "fail": 0, "wall_s": 0.0}
                  for h in hosts}
    for host_name, records in results.items():
        for rec in records:
            stats = host_stats.setdefault(host_name, {"jobs": 0, "cases": 0,
                                                      "ran": 0, "pass": 0,
                                                      "fail": 0, "wall_s": 0.0})
            stats["jobs"] += 1
            stats["cases"] += len(rec.get("case_ids") or [])
            stats["wall_s"] += float(rec.get("wall_s", 0))
            for case in rec.get("cases") or []:
                stats["ran"] += 1
                if case.get("ok"):
                    stats["pass"] += 1
                else:
                    stats["fail"] += 1
                seen.setdefault("%s|%s" % (rec["member"], case.get("id")), case)
    rows = []
    for scope, suite, _cmd in DEFAULT_MEMBERS:
        if suite not in CELL_SUITES:
            continue  # provided by run_monolithic (single row, real rc)
        if (active_members is not None
                and (scope, suite) not in active_members):
            continue
        key = next((k for k, v in SUITE.items() if v == suite and k[0] == scope), None)
        cell = cells.get(key, {}) if key else {}
        want = set(cell.get("ids") or [])
        got = {k.split("|", 1)[1] for k in seen if k.startswith("%s:%s|" % (scope, suite))}
        missing = sorted(want - got)
        extra = sorted(got - want)
        if missing:
            errors.append("%s:%s missing %d case(s): %s"
                          % (scope, suite, len(missing), " ".join(missing[:8])))
        if extra:
            errors.append("%s:%s unexpected %d case(s): %s"
                          % (scope, suite, len(extra), " ".join(extra[:8])))
        cases = [seen[k] for k in seen if k.startswith("%s:%s|" % (scope, suite))]
        fails = [c for c in cases if not c.get("ok")]
        rc = 1 if (fails or missing or extra or not want) else 0
        rows.append({"scope": scope, "suite": suite, "rc": rc,
                     "cases": len(cases), "pass": len(cases) - len(fails),
                     "fail": len(fails), "expected": len(want)})
    # Monolithic members are executed separately (run_monolithic).
    return rows, errors, host_stats


def run_monolithic(stamp: str, report: Path) -> tuple[list[dict], list[str]]:
    """unit/full + tset/m6-integration on the controller (build/toolchain)."""
    rows, errors = [], []
    for scope, suite, cmd in DEFAULT_MEMBERS:
        if suite in CELL_SUITES:
            continue
        log = report / "logs" / ("%s-%s.log" % (scope, suite))
        log.parent.mkdir(parents=True, exist_ok=True)
        started = time.time()
        with log.open("w") as fh:
            rc = subprocess.call(["bash", "-lc", cmd], cwd=REPO_ROOT,
                                 stdout=fh, stderr=subprocess.STDOUT)
        wall = time.time() - started
        rows.append({"scope": scope, "suite": suite, "rc": rc, "cases": 0,
                     "pass": 0, "fail": 0, "expected": 0, "wall_s": round(wall, 1)})
        if rc != 0:
            errors.append("%s:%s rc=%d (log %s)" % (scope, suite, rc, log))
    return rows, errors


# ---------------------------------------------------------------------------
# serial legacy runner (self-test + single-host fallback)
# ---------------------------------------------------------------------------
def run_l3(root: Path, stamp: str, members: list[tuple[str, str, str]],
           log_dir: Path, allow_overwrite: bool) -> int:
    report = root / "l3" / stamp
    if report.exists() and any(report.iterdir()) and not allow_overwrite:
        sys.stderr.write(
            f"check-full: FAIL — 报告目录已存在（同 stamp 不覆盖）：{report}\n")
        return 2
    report.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    started = report_io.utc_now()
    rows: list[tuple[str, str, int, str]] = []
    for scope, suite, cmd in members:
        log = log_dir / f"check-l3-{stamp}-{scope}-{suite}.log"
        print(f"check-full: [{scope}:{suite}] $ {cmd}  (log {log})", flush=True)
        with log.open("w") as fh:
            rc = subprocess.call(["bash", "-lc", cmd], cwd=REPO_ROOT,
                                 stdout=fh, stderr=subprocess.STDOUT)
        print(f"check-full: [{scope}:{suite}] rc={rc}", flush=True)
        rows.append((scope, suite, rc, _manifest_log_path(log)))
    finished = report_io.utc_now()
    report_io.write_manifest(report, rows)
    report_io.write_meta(report, {
        "command": "make check-full",
        "started_utc": started, "finished_utc": finished,
        "commit": git_commit(), "toolchain": toolchain_summary(),
        "members": [{"scope": s, "suite": u, "cmd": c} for s, u, c in members],
    })
    failed = [f"{s}:{u}" for s, u, rc, _ in rows if rc != 0]
    overall = 1 if failed else 0
    (report / "run.log").write_text("\n".join([
        f"check-full {stamp}  ({started} .. {finished})",
        *[f"  {s}:{u}\trc={rc}\t{log}" for s, u, rc, log in rows],
        f"[exit marker] rc={overall}",
    ]) + "\n")
    total = len(rows)
    if failed:
        print(f"check-full: FAIL — {len(failed)}/{total} member(s) red: "
              f"{', '.join(failed)}")
        print(f"[exit marker] rc={overall}")
        return overall
    print(f"check-full: PASS ({total}/{total} member(s) green)")
    print(f"[exit marker] rc={overall}")
    return overall


# ---------------------------------------------------------------------------
# distributed run
# ---------------------------------------------------------------------------
def _require_master(allow: bool) -> None:
    head = git_commit()
    try:
        master = subprocess.run(["git", "rev-parse", "master"], cwd=REPO_ROOT,
                                capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=REPO_ROOT,
                               capture_output=True, text=True).stdout.strip()
    except OSError:
        dirty, master = "", ""
    if allow:
        print("check-full: WARNING --allow-nonmaster: not validating the "
              "merged-master contract (evidence/self-test only)")
        return
    if dirty:
        raise SystemExit("check-full: ERROR: working tree is dirty; L3 only runs "
                         "on the merged master (use --allow-nonmaster for evidence)")
    if master and head != master:
        raise SystemExit("check-full: ERROR: HEAD %s != master %s; L3 only runs "
                         "on the merged master (use --allow-nonmaster)" % (head[:12], master[:12]))


def run_distributed(args) -> int:
    _require_master(args.allow_nonmaster)
    started = report_io.utc_now()
    t0 = time.time()
    stamp = args.stamp or report_io.utc_stamp()
    if not STAMP_RE.match(stamp):
        sys.stderr.write("ERROR: --stamp must be YYYYMMDDTHHMMSSZ\n")
        return 2
    report = Path(args.root) / "l3" / stamp
    cost = sampling.load_cost_model()
    measure = sampling.read_measure(args.measure)
    seed = args.seed or stamp
    hosts = parse_hosts(args.hosts)
    cells = build_cells(seed, measure, cost, cap_cases=args.cap_cases,
                        full_qemu=args.full_qemu, qemu_only=args.qemu_only,
                        corpus_filter=args.corpus)
    if args.plan_only:
        pre_errors = preflight(hosts)
        jobs = build_jobs(cells, hosts, cost, seed, args.jobs,
                          cell_shard=not args.no_case_shard, run_id=stamp)
        counts = {h["name"]: 0 for h in hosts}
        for job in jobs:
            counts[job["host"]] += len(job["case_ids"])
        for host in hosts:
            print("  plan %-12s cases=%d" % (host["name"], counts[host["name"]]))
        idle = [h["name"] for h in hosts if counts[h["name"]] == 0]
        if pre_errors:
            for err in pre_errors:
                print("check-full: PLAN FAIL: %s" % err)
            print("[exit marker] rc=1")
            return 1
        if idle and not args.allow_idle_hosts:
            print("check-full: PLAN FAIL: host(s) received no work: %s"
                  % " ".join(idle))
            print("[exit marker] rc=1")
            return 1
        print("[exit marker] rc=0")
        return 0
    if report.exists() and any(report.iterdir()) and not args.allow_overwrite:
        sys.stderr.write("check-full: FAIL — report dir exists: %s\n" % report)
        return 2
    report.mkdir(parents=True, exist_ok=True)
    (report / "logs").mkdir(exist_ok=True)

    # seed.json: the replay record (all selected ids)
    (report / "seed.json").write_text(json.dumps(
        {"seed": seed, "cells": {"%s.%s.%s" % k: v
                                 for k, v in cells.items()}},
        ensure_ascii=False, indent=2) + "\n")
    print("check-full: seed=%s hosts=%d budget=%ss" % (seed, len(hosts),
                                                       args.budget_s))
    for key, cell in sorted(cells.items()):
        if cell.get("applies"):
            print("  sample %-24s n=%-4d enumerated=%d" %
                  ("%s.%s.%s" % key, cell["sampled"], cell["enumerated"]))
            for cid in cell["ids"]:
                print("    %s" % cid)

    pre_errors = preflight(hosts)
    if pre_errors:
        for err in pre_errors:
            print("check-full: PREFLIGHT FAIL: %s" % err)
    jobs = build_jobs(cells, hosts, cost, seed, args.jobs,
                      cell_shard=not args.no_case_shard, run_id=stamp)
    results, dispatch_errors = dispatch(hosts, jobs, stamp, Path(args.log_dir))
    filtered = args.qemu_only or args.corpus != "all"
    active_members = ({("%s" % k[0], SUITE[k]) for k in cells}
                      if filtered else None)
    rows, agg_errors, host_stats = aggregate(cells, jobs, results, hosts,
                                             active_members=active_members)
    if args.cap_cases is not None:
        print("check-full: EVIDENCE MODE --cap-cases=%d (full cells capped; "
              "not a coverage run)" % args.cap_cases)
    idle = [h["name"] for h in hosts
            if host_stats[h["name"]]["ran"] == 0]
    if idle and not args.allow_idle_hosts:
        agg_errors.append("listed host(s) received no work: " + " ".join(idle))
    if args.skip_monolithic or filtered:
        mono_rows, mono_errors = [], []
    else:
        mono_rows, mono_errors = run_monolithic(stamp, report)

    errors = pre_errors + dispatch_errors + agg_errors + mono_errors
    all_rows = rows + mono_rows

    # manifest / per-member logs
    manifest_rows = []
    for row in all_rows:
        log = report / "logs" / ("%s-%s.log" % (row["scope"], row["suite"]))
        log.write_text(
            "%s:%s rc=%d cases=%d pass=%d fail=%d expected=%d\n"
            % (row["scope"], row["suite"], row["rc"], row.get("cases", 0),
               row.get("pass", 0), row.get("fail", 0), row.get("expected", 0)))
        manifest_rows.append((row["scope"], row["suite"], row["rc"],
                              _manifest_log_path(log)))
    report_io.write_manifest(report, manifest_rows)

    # coverage.tsv with live counts (three states: ran / skipped-subset / n-a)
    subset_desc = ("--qemu-only" if args.qemu_only else "") + (
        (" --corpus " + args.corpus) if args.corpus != "all" else "")
    subset_desc = subset_desc.strip() or None
    cov = coverage_rows(cost, cells, subset=subset_desc)
    for row in cov:
        if row["status"] != "ran":
            continue
        key = (row["corpus"], row["engine"], row["variant"])
        suite = SUITE.get(key)
        member = "%s:%s" % (row["corpus"], suite)
        row["assigned"] = len(cells[key]["ids"])
        m = next((r for r in all_rows
                  if "%s:%s" % (r["scope"], r["suite"]) == member), None)
        if m:
            row["ran"], row["pass"], row["fail"], row["rc"] = (
                m.get("cases", 0), m.get("pass", 0), m.get("fail", 0), m["rc"])
        if row["ran"] != row["assigned"]:
            errors.append("coverage %s.%s.%s: assigned %d != ran %d"
                          % (row["corpus"], row["engine"], row["variant"],
                             row["assigned"], row["ran"]))
    skipped = [r for r in cov if r["status"] == "skipped-subset"]
    if skipped:
        desc = "; ".join("%s.%s.%s" % (r["corpus"], r["engine"], r["variant"])
                         for r in skipped)
        print("check-full: SUBSET RUN%s -- %d applicable cell(s) NOT covered: %s"
              % (" (" + subset_desc + ")" if subset_desc else "",
                 len(skipped), desc))
        errors.append("coverage incomplete: %d applicable cell(s) skipped by "
                      "subset run (%s); coverage conclusion is not green"
                      % (len(skipped), subset_desc or "filter"))
    cov_lines = ["corpus\tengine\tvariant\tstatus\treason\tbasis\tenumerated\tsampled\tassigned\tran\tpass\tfail\trc"]
    for row in cov:
        cov_lines.append("\t".join(str(row[k]) for k in
                                   ("corpus", "engine", "variant", "status",
                                    "reason", "basis", "enumerated", "sampled",
                                    "assigned", "ran", "pass", "fail", "rc")))
    (report / "coverage.tsv").write_text("\n".join(cov_lines) + "\n")
    print("\ncoverage matrix:")
    for line in cov_lines:
        print("  " + line)

    # balance: measured wall per host (only hosts that ran something)
    active = {n: s for n, s in host_stats.items() if s["ran"] > 0}
    walls = {n: s["wall_s"] for n, s in active.items() if s["wall_s"] > 0}
    ratio = None
    balance_warning = None
    if len(walls) >= 2:
        ratio = max(walls.values()) / max(1e-9, min(walls.values()))
        if ratio > BALANCE_FAIL:
            errors.append("load balance FAIL: slowest/fastest = %.2f > %.2f"
                          % (ratio, BALANCE_FAIL))
        elif ratio > BALANCE_WARN:
            balance_warning = ("slowest/fastest = %.2f > %.2f (heterogeneous "
                               "per-core speed; warning only, FAIL > %.2f)"
                               % (ratio, BALANCE_WARN, BALANCE_FAIL))
            print("check-full: WARNING load balance %s" % balance_warning)
    else:
        print("check-full: load balance n/a (single active host)")
    print("\nper-host stats:")
    for host in hosts:
        s = host_stats[host["name"]]
        print("  %-12s jobs=%-3d cases=%-4d ran=%-4d pass=%-4d fail=%-3d wall=%.1fs"
              % (host["name"], s["jobs"], s["cases"], s["ran"], s["pass"],
                 s["fail"], s["wall_s"]))

    failed_members = [r for r in all_rows if r["rc"] != 0]
    if failed_members:
        for r in failed_members:
            print("check-full: FAIL member %s:%s cases=%d pass=%d fail=%d"
                  % (r["scope"], r["suite"], r.get("cases", 0),
                     r.get("pass", 0), r.get("fail", 0)))
    for err in errors:
        print("check-full: ERROR %s" % err)
    overall = 1 if (failed_members or errors) else 0
    elapsed = time.time() - t0
    if elapsed > args.budget_s:
        print("check-full: WARNING wall %.1fs exceeds target %ss "
              "(target is not a coverage cut; add hosts/concurrency)"
              % (elapsed, args.budget_s))
    finished = report_io.utc_now()
    report_io.write_meta(report, {
        "command": " ".join([sys.executable] + sys.argv),
        "argv": list(sys.argv),
        "args": {k: str(v) for k, v in vars(args).items()},
        "subset": {"qemu_only": args.qemu_only, "corpus": args.corpus,
                   "skip_monolithic": args.skip_monolithic,
                   "cap_cases": args.cap_cases, "full_qemu": args.full_qemu},
        "coverage_status": ("incomplete-subset" if skipped else "complete"),
        "started_utc": started, "finished_utc": finished,
        "commit": git_commit(), "toolchain": toolchain_summary(),
        "members": [{"scope": s, "suite": u, "cmd": c}
                    for s, u, c in DEFAULT_MEMBERS],
        "seed": seed, "hosts": [h["name"] for h in hosts],
        "host_stats": host_stats, "balance_ratio": ratio,
        "balance_warning": balance_warning,
        "wall_s": round(elapsed, 1), "budget_s": args.budget_s,
        "errors": errors,
    })
    (report / "run.log").write_text("\n".join([
        "check-full %s  (%s .. %s)" % (stamp, started, finished),
        "command=%s" % " ".join([sys.executable] + sys.argv),
        "subset=%s coverage_status=%s" % (
            "qemu-only" if args.qemu_only else "corpus=" + args.corpus,
            "incomplete-subset" if skipped else "complete"),
        "seed=%s hosts=%d wall=%.1fs" % (seed, len(hosts), elapsed),
        *["host %-12s ran=%-4d pass=%-4d fail=%-3d wall=%.1fs"
          % (n, s["ran"], s["pass"], s["fail"], s["wall_s"])
          for n, s in host_stats.items()],
        "balance_ratio=%s" % ratio,
        *(["WARNING %s" % balance_warning] if balance_warning else []),
        *["%s:%s\trc=%d\tcases=%d" % (r["scope"], r["suite"], r["rc"],
                                      r.get("cases", 0)) for r in all_rows],
        *["ERROR %s" % e for e in errors],
        "[exit marker] rc=%d" % overall,
    ]) + "\n")
    print("\ncheck-full: report %s" % report)
    print("[exit marker] rc=%d" % overall)
    return overall


# ---------------------------------------------------------------------------
# self-test (legacy serial path)
# ---------------------------------------------------------------------------
def cmd_selftest(args: argparse.Namespace) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check_l3_report as report_gate  # noqa: E402

    base = Path(tempfile.mkdtemp(prefix="l3-run-selftest-",
                                 dir=args.tmp_root or "/tmp/opencode"))
    log_dir = base / "logs"
    tests_root = base / "tests"
    checks: list[tuple[str, bool, str]] = []
    green = [(s, u, "echo ok") for s, u, _ in DEFAULT_MEMBERS]
    red_member = DEFAULT_MEMBERS[0][1]
    red = [(s, u, "echo red; false" if u == red_member else "echo ok")
           for s, u, _ in DEFAULT_MEMBERS]

    rc = run_l3(tests_root, "20261027T000000Z", green, log_dir, allow_overwrite=False)
    checks.append(("green L3 => rc=0", rc == 0, f"rc={rc}"))
    rep = report_gate.check(tests_root, "20261027T000000Z", repo_root=base)
    checks.append(("green L3 => report gate PASS", not rep.errors,
                   "errors=" + ("; ".join(rep.errors)[:120] if rep.errors else "-")))
    man = (tests_root / "l3" / "20261027T000000Z" / "manifest.tsv").read_text()
    body = [ln for ln in man.splitlines()[1:] if ln.strip()]
    checks.append(("manifest has one row per member",
                   len(body) == len(DEFAULT_MEMBERS),
                   f"{len(body)} vs {len(DEFAULT_MEMBERS)}"))
    want_scopes = sorted({s for s, _, _ in DEFAULT_MEMBERS})
    got_scopes = sorted({ln.split("\t")[0] for ln in body})
    checks.append(("manifest covers every member scope",
                   got_scopes == want_scopes, f"{got_scopes} vs {want_scopes}"))
    run_log = (tests_root / "l3" / "20261027T000000Z" / "run.log").read_text()
    checks.append(("green run.log exit marker rc=0",
                   "[exit marker] rc=0" in run_log, run_log.splitlines()[-1]))

    rc = run_l3(tests_root, "20261027T000001Z", red, log_dir, allow_overwrite=False)
    checks.append(("red member => rc=1", rc == 1, f"rc={rc}"))
    rep = report_gate.check(tests_root, "20261027T000001Z", repo_root=base)
    checks.append(("red L3 => report gate FAIL", bool(rep.errors),
                   "errors=" + ("; ".join(rep.errors)[:120] if rep.errors else "-")))
    rc = run_l3(tests_root, "20261027T000000Z", green, log_dir, allow_overwrite=False)
    checks.append(("same-stamp rerun refused => rc=2", rc == 2, f"rc={rc}"))

    # sampling determinism (the L3 seed contract)
    a = sampling.plan("inst", 5, "seedA")
    b = sampling.plan("inst", 5, "seedA")
    c = sampling.plan("inst", 5, "seedB")
    checks.append(("same seed => same ids", a["selected"] == b["selected"],
                   str(a["selected"])))
    checks.append(("different seed => different ids", a["selected"] != c["selected"],
                   str(c["selected"])))
    # case-level shard: every id lands exactly once and on < all hosts
    hosts = parse_hosts("h1:local@64,h2:ssh@64")
    cost = sampling.load_cost_model()
    ids = sampling.enumerate_inst()[:40]
    buckets = assign_cases(("inst", "qemu", "system"), ids, hosts, cost)
    landed = sorted(x for v in buckets.values() for x in v)
    checks.append(("case shard covers each id once", landed == sorted(ids),
                   "%d vs %d" % (len(landed), len(ids))))
    checks.append(("case shard spreads across hosts",
                   all(buckets[h["name"]] for h in hosts),
                   str({k: len(v) for k, v in buckets.items()})))
    # deliberate no-shard imbalance must violate the balance bound
    hosts2 = parse_hosts("h1:local@64,h2:ssh@64")
    flat = assign_cases(("inst", "chipyard", "tiny"), ids, hosts2, cost,
                        case_shard=False)
    checks.append(("no-case-shard => single host loaded",
                   sum(1 for v in flat.values() if v) == 1,
                   str({k: len(v) for k, v in flat.items()})))
    # exclusion list is derived from the measured threshold, not hand-written
    hi = sampling.measured_exclusions(cost, {"per_case": {"wall_s": {
        "ld.o_rrii_ra": 10_000.0}}})
    lo = sampling.measured_exclusions(cost, {"per_case": {"wall_s": {
        "ld.o_rrii_ra": 0.1}}})
    checks.append(("measured > threshold is excluded", hi == ["ld.o_rrii_ra"],
                   str(hi)))
    checks.append(("measured <= threshold is kept", lo == [], str(lo)))
    members = {(sc, su) for sc, su, _ in DEFAULT_MEMBERS}
    need = {("inst", "idl"), ("tset", "libc-smoke"), ("tset", "llvm-smoke"),
            ("tset", "embench-smoke"), ("linux", "k0"), ("arch", "smoke-carrier")}
    checks.append(("L3 is the L2 union (idl+tset smokes+linux+carrier)",
                   need <= members, str(sorted(need - members))))

    fails = sum(0 if ok else 1 for _, ok, _ in checks)
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} ({detail})")
    print(f"l3_run --self-test: {'PASS' if fails == 0 else 'FAIL'} "
          f"({len(checks) - fails}/{len(checks)})")
    if not args.keep:
        shutil.rmtree(base, ignore_errors=True)
    else:
        print(f"  kept: {base}")
    return 0 if fails == 0 else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="L3 orchestration + report")
    ap.add_argument("--root", default=str(REPO_ROOT / ".dadao" / "tests"))
    ap.add_argument("--stamp", default=None)
    ap.add_argument("--member", action="append", default=None,
                    help="scope:suite=cmd (serial mode only)")
    ap.add_argument("--log-dir", default=str(REPO_ROOT / ".work" / "log" / "testcases"))
    ap.add_argument("--allow-overwrite", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--tmp-root", default=None)
    ap.add_argument("--serial", action="store_true",
                    help="run the legacy serial member list on this host")
    ap.add_argument("--hosts", default=os.environ.get("L3_HOSTS", ""),
                    help="name[:local|ssh][@cores],... (default: the eight known hosts)")
    ap.add_argument("--seed", default=None, help="sampling seed (default: stamp)")
    ap.add_argument("--measure", default=None, help="per-case measurement JSON")
    ap.add_argument("--jobs", type=int, default=0,
                    help="per-host runner jobs (0 = host weight, i.e. cores*3/4)")
    ap.add_argument("--budget-s", type=int, default=1800)
    ap.add_argument("--no-case-shard", action="store_true",
                    help="injection: assign whole members to one host")
    ap.add_argument("--allow-nonmaster", action="store_true")
    ap.add_argument("--skip-monolithic", action="store_true",
                    help="evidence runs: skip unit/test-m6 on the controller")
    ap.add_argument("--cap-cases", type=int, default=None,
                    help="evidence runs: cap each FULL cell to N cases")
    ap.add_argument("--full-qemu", action="store_true",
                    help="evidence runs: keep the QEMU cells full (cap others)")
    ap.add_argument("--qemu-only", action="store_true",
                    help="evidence runs: only qemu cells (2-host balance test)")
    ap.add_argument("--corpus", choices=("all", "inst", "arch"), default="all",
                    help="evidence runs: restrict to one corpus")
    ap.add_argument("--allow-idle-hosts", action="store_true",
                    help="do not fail when a listed host received no work")
    ap.add_argument("--plan-only", action="store_true",
                    help="compute the LPT assignment and exit (sharding tests)")
    writer_guard.add_arguments(ap)
    args = ap.parse_args(argv)

    if args.self_test:
        return cmd_selftest(args)
    if args.member:
        stamp = args.stamp or report_io.utc_stamp()
        if not STAMP_RE.match(stamp):
            sys.stderr.write("ERROR: --stamp must be YYYYMMDDTHHMMSSZ\n")
            return 2
        members = [parse_member(m) for m in args.member]
        if args.dry_run:
            for scope, suite, cmd in members:
                print(f"  {scope}:{suite}  $ {cmd}")
            return 0
        guard = writer_guard.start_guard(args, writer_guard.default_reader_paths(),
                                         label="l3_run")
        rc = run_l3(Path(args.root), stamp, members, Path(args.log_dir),
                    args.allow_overwrite)
        return rc if writer_guard.finish_guard(guard) else (rc or 1)
    if args.serial:
        args.hosts = "tao-clab:local@64"
        print("check-full: --serial => single-host fan-out (tao-clab:local@64)")
    if args.dry_run:
        seed = args.seed or "DRYRUN"
        cost = sampling.load_cost_model()
        cells = build_cells(seed, None, cost)
        for key, cell in sorted(cells.items()):
            print("  %-24s applies=%s n=%d" % ("%s.%s.%s" % key,
                                               cell.get("applies"), cell["sampled"]))
        return 0
    if args.plan_only:
        return run_distributed(args)
    guard = writer_guard.start_guard(args, writer_guard.default_reader_paths(),
                                     label="l3_run")
    rc = run_distributed(args)
    return rc if writer_guard.finish_guard(guard) else (rc or 1)


def parse_member(raw: str) -> tuple[str, str, str]:
    try:
        key, cmd = raw.split("=", 1)
        scope, suite = key.split(":", 1)
    except ValueError:
        raise SystemExit(f"ERROR: --member 需形如 scope:suite=cmd，得到 {raw!r}")
    return scope, suite, cmd


if __name__ == "__main__":
    sys.exit(main())
