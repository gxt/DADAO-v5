#!/usr/bin/env python3
"""l3_run.py -- L3 orchestration: full QEMU + sampled gem5/chipyard, fanned out.

Coverage contract (user 2026-11-30 ruling)
------------------------------------------------------------
* **QEMU is full**: ``tdd/inst`` (one image per ``.S``) and
  ``tdd/arch`` (``--level all``) run every case on qemu-system.
* **gem5 / chipyard are sampled**: gem5 FS ``{atomic,minor}`` and chipyard
  ``{Tiny,Vast}`` run a seeded sample (default inst 20 / arch 8 per applicable
  model, never 0).  The seed and every selected id are written to the report
  and printed, so a run is replayable.
* **Applicability is explicit**: ``tdd/data/cost-model.yaml`` carries one row
  per (corpus, engine, variant); non-applicable cells carry a structural
  reason + basis (never "too slow").  The report prints the live case count of
  every cell and reconciles it against the enumeration (missing *or* extra is
  an error).
* **Case-level sharding + weighted LPT**: *all* cases of every cell are sorted
  by their ``cost-model`` single-case wall (slowest first) and assigned to the
  host with the lowest **projected wall** (remaining-load-max-first LPT).  The
  projection distinguishes the two carrier shapes: ``inst`` cases share one
  batched runner process per host (``--jobs = weight``) so a case adds
  ``cost/weight`` (bounded below by the slowest single case) plus the host's
  measured per-case batch overhead, while ``arch`` cases are one process each
  and add ``cost``.  Capacity = 3/4 cores (48/48/48/30/30/30/30/12).
  ``--no-case-shard`` assigns a whole member to one host on purpose; the
  balance guard then fails.
  **Balance is advisory** (user ruling 2026-12-01 B): ``>1.2`` prints a
  WARNING and ``>2.0`` fails.  Cases are priced **per host class** from
  ``tdd/data/cost-model-cases.node.yaml`` (``local64``/``ssh40``/``ssh64``/
  ``ssh16``); a class absent from that table falls back to the measured
  ``ssh40`` node column scaled by the single-core wall penalty (E7-4820 vs
  E5-2630 v4 benchmark, 1.41x), never to the ``local64`` controller column.
  The same class factor prices each ``inst`` case on its host, and
  ``inst_batch_overhead_s`` in ``tdd/data/cost-model.yaml`` carries the
  measured per-case batch cost at the host's concurrency while the runner
  still gets ``--jobs = cores*3/4``.  The actual guarantee against a long case
  dragging the round is the long-tail deferral plus the per-case hard timeout,
  not this ratio.
* **Long-tail isolation**: a cell whose single-case median exceeds
  ``LONGTAIL_MEDIAN_S`` (90 s) is *deferred* to the longrace run and reported as
  ``deferred-longtail``; a single case's hard timeout is
  ``min(max(60 s, 3 x median), 120 s)`` (the case's measured wall when
  ``tdd/data/cost-model-cases.yaml`` knows it) and a cut case is recorded as
  ``timeout``.  ``tdd/data/cost-model.yaml`` is the only model source.
* **Per-case cost**: arch runs one process per case, so its cost table is
  id-level and per host class (``tdd/data/cost-model-cases.node.yaml``, measured
  by ``tdd/tools/measure_case_walls.py``); ``inst`` keeps the cell median
  (one batched runner per host).  Without id-level costs the LPT packs two
  slow cases on one host and none on another.
* **Fail-closed fan-out**: an unreachable node, a missing per-host result or a
  case-count mismatch makes the run rc!=0.  There is no silent partial pass.
* **Cross-host toolchain identity** : preflight compares every
  host (controller included) against the controller baseline -- md5 of the
  binaries its jobs consume (``qemu-system-dadao``/``qemu-dadao`` always,
  ``gem5.opt``/the chipyard harness only where those jobs land) and the git
  **tree ids** of the dispatched code (``CODE_PATHS``: ``tdd``/``sdd``/
  ``firmware``/``Makefile``).  Any
  difference is fail-closed; ``--allow-host-drift`` overrides it explicitly and
  records the override in ``meta.json`` + ``run.log``.  A doc-only HEAD
  divergence (same code trees) is recorded per host (``head_consistent=false``)
  but is not a drift: it cannot change what a case executed.
* **Merged-master only**: a real run refuses a dirty tree or HEAD != master
  (``--allow-nonmaster`` is for the evidence/self-test path only).

Report trio (sdd/process/Process-09 /, consumed by check-l3-report)
------------------------------------------------------------------------
``<test-artifacts>/l3/<YYYYMMDDTHHMMSSZ>/``::

    manifest.tsv   scope<TAB>suite<TAB>rc<TAB>log
    summary.tsv    per-member cases/pass/fail/expected/wall (human detail)
    meta.json      entrypoint=check-full / command(argv) / timings / ...
    run.log        per-host case counts + wall + coverage + exit marker
    coverage.tsv   platform x model x corpus grid with live counts
    seed.json      seed + every sampled id + deferred-longtail list (replay)
    logs/<scope>-<suite>.log

``logs/<scope>-<suite>.log`` is the **member log**: every host slice's runner
output appended under a host header, never truncated (the summary lives in
``summary.tsv``/``manifest.tsv``).  ``check-l3-report`` reads these logs.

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
import copy
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import report_io

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "sdd" / "flow"))
sys.path.insert(0, str(REPO_ROOT / "tdd" / "tools"))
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
    ("inst", "gem5-fs-minor", "l3 cell inst x gem5 FS minor (seed sample)"),
    ("inst", "chipyard-tiny", "l3 cell inst x chipyard Tiny (seed sample)"),
    ("arch", "qemu-system", "l3 cell arch x qemu-system (full)"),
    ("arch", "gem5-fs-atomic", "l3 cell arch x gem5 FS atomic (seed sample)"),
    ("arch", "gem5-fs-minor", "l3 cell arch x gem5 FS minor (seed sample)"),
    ("arch", "chipyard-vast", "l3 cell arch x chipyard Vast (seed sample)"),
    ("unit", "full", "make check-unit-full"),
    ("inst", "idl", "make check-idl"),
    ("tset", "libc-smoke", "make check-tset-libc-smoke"),
    ("tset", "llvm-smoke", "make check-tset-llvm-smoke"),
    ("tset", "embench-smoke", "make check-tset-embench-smoke"),
    ("tset", "m6-integration", "make test-m6"),
    # Linux K gates moved from L2 to L3 when L2 became the four-engine budgeted
    # layer: they are end-to-end full checks, not a sample.
    ("linux", "k0", "make check-linux-k0"),
    ("linux", "k1", "make check-linux-k1"),
    ("linux", "k2", "make check-linux-k2"),
    ("linux", "k5", "make check-linux-k5"),
    ("linux", "k6", "make check-linux-k6"),
    ("linux", "k6-interactive", "make check-linux-k6-interactive"),
    # 25-service table + PTW/TLB carrier probes are outside arch.yaml; keep them
    # in L3 now that L2 no longer runs check-arch-smoke.
    ("arch", "smoke-carrier", "make check-arch-smoke"),
]

# (corpus, engine, variant, level/full, suite) -- suite must be in DEFAULT_MEMBERS.
CELLS = [
    ("inst", "qemu", "system", "full"),
    ("inst", "gem5", "fs-atomic", "sample"),
    ("inst", "gem5", "fs-minor", "sample"),
    ("inst", "chipyard", "tiny", "sample"),
    ("arch", "qemu", "system", "full"),
    ("arch", "gem5", "fs-atomic", "sample"),
    ("arch", "gem5", "fs-minor", "sample"),
    ("arch", "chipyard", "vast", "sample"),
]

SUITE = {
    ("inst", "qemu", "system"): "qemu-system",
    ("inst", "gem5", "fs-atomic"): "gem5-fs-atomic",
    ("inst", "gem5", "fs-minor"): "gem5-fs-minor",
    ("inst", "chipyard", "tiny"): "chipyard-tiny",
    ("arch", "qemu", "system"): "qemu-system",
    ("arch", "gem5", "fs-atomic"): "gem5-fs-atomic",
    ("arch", "gem5", "fs-minor"): "gem5-fs-minor",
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
    ("zzx202", "ssh", 16),
]
REMOTE_REPO = os.environ.get("L3_REMOTE_REPO", "~/DADAO-v5")
BALANCE_WARN = 1.20
# User ruling 2026-12-01 (option B): balance is **advisory**.  The per-case
# table is measured on the controller at 8-way concurrency while the nodes run
# arch cases one process at a time, so a paper-balanced plan can measure out at
# 1.4-1.7 (see the deviation note in tdd/data/cost-model-cases.yaml).  The
# real guard against "one case drags the round" is long-tail deferral + the
# per-case hard timeout; >1.2 prints a WARNING, >2.0 fails.
BALANCE_FAIL = 2.0
# Long-tail isolation (user 2026-12-01 ruling): a cell whose single-case median
# (cost model) is above the threshold is not run by L3 at all; a single case
# gets a hard timeout of min(max(MIN, 3 * median), MAX) seconds.
LONGTAIL_MEDIAN_S = 90.0
TIMEOUT_FACTOR = 3
TIMEOUT_MIN_S = 60
TIMEOUT_MAX_S = 120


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
    sys.path.insert(0, str(REPO_ROOT / "sdd" / "flow"))
    import toolchain_id  # noqa: PLC0415

    kind, value = toolchain_id.content_id(path)
    entry["id"] = f"{kind}:{value}"
    return entry


def toolchain_summary() -> dict:
    sys.path.insert(0, str(REPO_ROOT / "sdd" / "flow"))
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
                 "load": 0.0, "wall": 0.0, "cases": 0, "job_cases": {},
                 "job_cost": {}} for n, t, c in DEFAULT_HOSTS]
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
                      "load": 0.0, "wall": 0.0, "cases": 0, "job_cases": {},
                      "job_cost": {}})
    return hosts


# ---------------------------------------------------------------------------
# coverage plan
# ---------------------------------------------------------------------------
def _cost_for(cost: dict, corpus: str, engine: str, variant: str) -> float:
    table = ((cost.get("per_case_s") or {}).get(corpus) or {}).get(engine) or {}
    value = table.get(variant)
    return float(value) if isinstance(value, (int, float)) else 1.0


def case_timeout(cost: dict, corpus: str, engine: str, variant: str) -> int:
    """Per-case hard timeout: ``min(max(60, 3 * median), 120)`` seconds."""
    median = _cost_for(cost, corpus, engine, variant)
    return int(min(max(TIMEOUT_MIN_S, TIMEOUT_FACTOR * median), TIMEOUT_MAX_S))


def per_case_timeout(cost: dict, key: tuple[str, str, str], cid: str,
                     case_costs: dict | None) -> int:
    """Timeout of one case: its measured wall when known, else the cell median."""
    median = (case_costs or {}).get(cid) or _cost_for(cost, *key)
    return int(min(max(TIMEOUT_MIN_S, TIMEOUT_FACTOR * median), TIMEOUT_MAX_S))


def is_longtail(cost: dict, corpus: str, engine: str, variant: str) -> bool:
    """A cell whose single-case median exceeds 90 s is deferred to the longrace run."""
    return _cost_for(cost, corpus, engine, variant) > LONGTAIL_MEDIAN_S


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
                corpus_filter: str = "all",
                case_costs: dict | None = None) -> dict:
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
        median = _cost_for(cost, corpus, engine, variant)
        if is_longtail(cost, corpus, engine, variant):
            # Long-tail isolation (user 2026-12-01): never let one slow cell set
            # the L3 wall; it is planned by the longrace run instead.  The case
            # list is still recorded so the deferral is auditable.
            cells[(corpus, engine, variant)] = {
                "mode": mode, "applies": True, "deferred": True,
                "reason": "single-case median %.1fs > %.0fs (deferred-longtail)"
                          % (median, LONGTAIL_MEDIAN_S),
                "basis": "tdd/data/cost-model.yaml per_case_s %s.%s.%s"
                         % (corpus, engine, variant),
                "ids": [], "deferred_ids": list(all_ids),
                "enumerated": len(all_ids), "sampled": 0,
            }
            continue
        if mode == "full":
            pool = len(all_ids)
            pool_kind = None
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
            # The gem5/chipyard arch backends refuse ``kind=asm`` cases
            # ("asm 载体未实现", fail-closed), so sampling them makes the cell red
            # by construction and poisons the LPT cost (an asm case is a 0.2 s
            # skip, a driver case is seconds to minutes).  asm is still covered
            # by the full qemu cell; the sampled carriers draw from the driver
            # pool only.  Pool size is live from tdd/arch.yaml (35/45 on
            # 2026-12-01), never hard-coded.
            kind = "driver" if (corpus == "arch" and engine != "qemu") else None
            p = sampling.plan(corpus, n, seed, level="all", kind=kind,
                              cost=cost, measure=measure)
            ids = p["selected"]
            sampled = len(ids)
            pool = p["pool"]
            pool_kind = kind
        if (cap_cases is not None and len(ids) > cap_cases
                and not (full_qemu and engine == "qemu")):
            ids = ids[:max(1, cap_cases)]
            sampled = len(ids)
        cells[(corpus, engine, variant)] = {
            "mode": mode, "applies": True, "reason": reason, "basis": basis,
            "ids": list(ids), "enumerated": len(all_ids), "sampled": sampled,
            "pool": pool, "pool_kind": pool_kind,
            "case_costs": {cid: (sampling.case_wall(case_costs or {}, corpus,
                                                    engine, variant, cid)
                                 or median)
                           for cid in ids},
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
                if cell is not None and cell.get("deferred"):
                    rows.append({"corpus": corpus, "engine": engine,
                                 "variant": variant,
                                 "status": "deferred-longtail",
                                 "reason": cell["reason"],
                                 "basis": cell["basis"],
                                 "enumerated": cell["enumerated"],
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
def _job_wall(total: float, max_case: float, slots: int, corpus: str,
              overhead: float = 0.0, cases: int = 0) -> float:
    """Projected wall of one host's slice for a cell.

    ``inst`` cases share one batched runner process on the host (``--jobs =
    slots``), so their parallel cost is the number of waves times the average
    case wall (bounded below by the slowest single case) plus the measured
    per-case batch overhead for the cases in the slice.  ``arch`` cases are
    one process each and run back to back, so they cost ``total``.  The
    distinction is what made the old per-cell loop push every arch cell onto
    two hosts while the rest idled.
    """
    if total <= 0:
        return 0.0
    if corpus == "inst":
        n = max(1, cases)
        per = max(1, slots)
        waves = (n + per - 1) // per
        return max(max_case, waves * (total / n)) + cases * overhead
    return total


def _reset_hosts(hosts: list[dict]) -> None:
    for host in hosts:
        host["load"] = 0.0
        host["wall"] = 0.0
        host["cases"] = 0
        host["job_cases"] = {}
        host["job_cost"] = {}


# ``tdd/data/cost-model-cases.node.yaml`` measures the host classes
# (``local64``/``ssh40``/``ssh64``/``ssh16``).  An ssh class absent from that
# table prices from the ``ssh40`` column scaled by the single-core penalty
# (E7-4820 vs E5-2630 v4 benchmark 1.06 s vs 0.75 s = 1.41x slower; nodes.md),
# never from ``local64``.
SSH_SINGLE_CORE_PENALTY = 1.41


def host_class(host: dict) -> str:
    """Cost-table class of a host: ``<transport><cores>``."""
    return "%s%d" % (host["transport"], host["cores"])


def _inst_overhead_by_class(cost: dict) -> dict[str, float]:
    """Measured per-case batch overhead at each host class's L3 concurrency."""
    raw = (cost or {}).get("inst_batch_overhead_s") or {}
    if not isinstance(raw, dict):
        raise SystemExit("l3_run: ERROR: inst_batch_overhead_s must be a mapping")
    out: dict[str, float] = {}
    for cls, value in raw.items():
        if (not isinstance(value, (int, float)) or isinstance(value, bool)
                or value < 0):
            raise SystemExit("l3_run: ERROR: bad inst_batch_overhead_s[%r]=%r"
                             % (cls, value))
        out[str(cls)] = float(value)
    return out


def _missing_class_penalty(case_costs_by_class: dict | None,
                           host: dict) -> float:
    """Arch price multiplier for an ssh class absent from the measured table."""
    if not case_costs_by_class or host_class(host) in case_costs_by_class:
        return 1.0
    if host_class(host).startswith("ssh") and "ssh40" in case_costs_by_class:
        return SSH_SINGLE_CORE_PENALTY
    return 1.0


def _numeric_leaves(table, prefix: tuple = ()):
    if not isinstance(table, dict):
        return
    for key, value in table.items():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            yield prefix + (key,), float(value)
        elif isinstance(value, dict):
            yield from _numeric_leaves(value, prefix + (key,))


def _measured_class_ratio(by_class: dict | None, cls: str,
                          ref: str = "local64") -> float | None:
    """Median per-case wall ratio of one measured class over another."""
    a = dict(_numeric_leaves((by_class or {}).get(cls) or {}))
    b = dict(_numeric_leaves((by_class or {}).get(ref) or {}))
    ratios = sorted(a[k] / b[k] for k in a.keys() & b.keys() if b[k] > 0)
    if not ratios:
        return None
    mid = len(ratios) // 2
    return (ratios[mid] if len(ratios) % 2
            else (ratios[mid - 1] + ratios[mid]) / 2.0)


def _host_cost_table(case_costs_by_class: dict | None, host: dict):
    """Cost table for one host class; missing ssh classes use the ssh40 column."""
    if not case_costs_by_class:
        return None
    cls = host_class(host)
    table = case_costs_by_class.get(cls)
    if table is not None:
        return table
    base = case_costs_by_class.get("ssh40")
    if base is not None and cls.startswith("ssh"):
        return base
    return case_costs_by_class.get("default")


def _class_case_costs(case_costs_by_class: dict | None, host: dict):
    """The per-host-class table (missing ssh classes use ssh40, not local64)."""
    return _host_cost_table(case_costs_by_class, host)


def host_class_factors(case_costs_by_class: dict | None,
                       hosts: list[dict]) -> dict[str, float]:
    """Per-host wall multiplier relative to the ``local64`` cell medians.

    Measured classes use the median ratio of their id-level arch table over
    ``local64``; an unmeasured ssh class multiplies that ``ssh40`` factor by
    the single-core penalty.  ``inst`` cells have no id-level table and price
    each single case by this factor (runner slots unchanged).
    """
    s40 = _measured_class_ratio(case_costs_by_class, "ssh40")
    out: dict[str, float] = {}
    for host in hosts:
        cls = host_class(host)
        if cls == "local64":
            out[host["name"]] = 1.0
        elif cls == "ssh40":
            out[host["name"]] = s40 if s40 is not None else 1.0
        elif case_costs_by_class and cls in case_costs_by_class:
            ratio = _measured_class_ratio(case_costs_by_class, cls)
            out[host["name"]] = ratio if ratio is not None else 1.0
        elif s40 is not None and cls.startswith("ssh"):
            out[host["name"]] = s40 * SSH_SINGLE_CORE_PENALTY
        else:
            out[host["name"]] = 1.0
    return out


def _place(hosts: list[dict], key: tuple[str, str, str], price
           ) -> tuple[tuple, dict, float, float]:
    """Host with the smallest projected wall after taking one more case.

    ``price(host)`` is the case's measured wall *on that host*: the node table
    is per host class, so the same case can cost 84 s on a ``local64`` and
    111 s on an ``ssh40``.
    """
    best = None
    corpus = key[0]
    for host in hosts:
        case_cost = float(price(host))
        total, max_case = host["job_cost"].get(key, (0.0, 0.0))
        count = host["job_cases"].get(key, 0)
        overhead = host.get("_inst_overhead", 0.0)
        old = _job_wall(total, max_case, host["weight"], corpus,
                        overhead, count)
        new = _job_wall(total + case_cost, max(max_case, case_cost),
                        host["weight"], corpus, overhead, count + 1)
        projected = host["wall"] - old + new
        score = (projected, host["cases"], host["name"])
        if best is None or score < best[0]:
            best = (score, host, old, new)
    return best


def _commit(host: dict, key: tuple[str, str, str], case_cost: float,
            old: float, new: float) -> None:
    total, max_case = host["job_cost"].get(key, (0.0, 0.0))
    host["job_cost"][key] = (total + case_cost, max(max_case, case_cost))
    host["wall"] += new - old
    host["load"] += case_cost
    host["cases"] += 1
    host["job_cases"][key] = host["job_cases"].get(key, 0) + 1


def assign_cases(cell_key, ids: list[str], hosts: list[dict], cost: dict,
                 case_shard: bool = True,
                 case_costs: dict | None = None,
                 case_costs_by_class: dict | None = None,
                 inst_overhead_by_class: dict | None = None
                 ) -> dict[str, list[str]]:
    """Assign one cell's cases across hosts (LPT on projected wall)."""
    median = _cost_for(cost, *cell_key)
    host_tables = {h["name"]: _host_cost_table(case_costs_by_class, h)
                   for h in hosts}
    factors = host_class_factors(case_costs_by_class, hosts)
    overheads = (inst_overhead_by_class
                 if inst_overhead_by_class is not None
                 else _inst_overhead_by_class(cost))
    penalties = {h["name"]: _missing_class_penalty(case_costs_by_class, h)
                 for h in hosts}
    for host in hosts:
        host["_inst_overhead"] = float(overheads.get(host_class(host), 0.0))

    def price(host: dict, cid: str) -> float:
        value = sampling.case_wall(host_tables.get(host["name"]) or {},
                                   *cell_key, cid)
        if value is not None:
            return value * penalties[host["name"]]
        base = float((case_costs or {}).get(cid, median))
        return base * factors.get(host["name"], 1.0)

    buckets: dict[str, list[str]] = {h["name"]: [] for h in hosts}
    if not ids:
        return buckets
    if not case_shard:
        # Deliberate imbalance: whole member to the first host (injection path).
        buckets[hosts[0]["name"]] = list(ids)
        return buckets
    for cid in sorted(ids):
        _score, host, old, new = _place(hosts, cell_key,
                                        lambda h, c=cid: price(h, c))
        buckets[host["name"]].append(cid)
        _commit(host, cell_key, price(host, cid), old, new)
    return buckets


def assign_all(cells: dict, hosts: list[dict], cost: dict,
               case_shard: bool = True,
               case_costs_by_class: dict | None = None,
               inst_overhead_by_class: dict | None = None
               ) -> dict[tuple[str, str], list[str]]:
    """Global LPT: slowest cases first, least projected host wall next.

    A case is priced on the host it is placed on (host-class table); the global
    sort uses its **worst** class so slow cases go first everywhere.

    Returns ``{(host_name, cell_key): [ids]}``.  ``hosts`` carry the projected
    wall after the assignment (printed by ``--plan-only``).
    """
    _reset_hosts(hosts)
    host_tables = {h["name"]: _host_cost_table(case_costs_by_class, h)
                   for h in hosts}
    factors = host_class_factors(case_costs_by_class, hosts)
    overheads = (inst_overhead_by_class
                 if inst_overhead_by_class is not None
                 else _inst_overhead_by_class(cost))
    penalties = {h["name"]: _missing_class_penalty(case_costs_by_class, h)
                 for h in hosts}
    for host in hosts:
        host["_inst_overhead"] = float(overheads.get(host_class(host), 0.0))
    items: list[tuple[float, tuple[str, str, str], str, object]] = []
    for key, cell in cells.items():
        if not cell.get("applies", True) or cell.get("deferred"):
            continue
        if not cell["ids"]:
            continue
        median = _cost_for(cost, *key)
        prices = cell.get("case_costs") or {}
        for cid in cell["ids"]:
            def price(host, c=cid, k=key, med=median, p=prices) -> float:
                value = sampling.case_wall(
                    host_tables.get(host["name"]) or {}, *k, c)
                if value is not None:
                    return value * penalties[host["name"]]
                base = float(p.get(c, med))
                return base * factors.get(host["name"], 1.0)
            worst = max(price(h) for h in hosts)
            items.append((worst, key, cid, price))
    items.sort(key=lambda item: (-item[0], item[1], item[2]))
    buckets: dict[tuple[str, str], list[str]] = {}
    if not case_shard:
        for _cost, key, cid, _price in items:
            buckets.setdefault((hosts[0]["name"], key), []).append(cid)
        return buckets
    for _cost, key, cid, price in items:
        _score, host, old, new = _place(hosts, key, price)
        buckets.setdefault((host["name"], key), []).append(cid)
        _commit(host, key, price(host), old, new)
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
    argv = [sys.executable, "tdd/ee-tiny/run_inst_tiny.py",
            "--books-root", "tdd/inst", "--platforms", platforms,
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
    argv = [sys.executable, "tdd/arch/run_arch.py", "--level", "all",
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
               run_id: str | None = None,
               case_costs_by_class: dict | None = None) -> list[dict]:
    """Build every host's job list from one global LPT assignment."""
    jobs: list[dict] = []
    assigned = assign_all(cells, hosts, cost, case_shard=cell_shard,
                          case_costs_by_class=case_costs_by_class)
    for key, cell in cells.items():
        if not cell.get("applies", True) or cell.get("deferred") or not cell["ids"]:
            continue
        corpus, engine, variant = key
        suite = SUITE[key]
        timeout_s = case_timeout(cost, corpus, engine, variant)
        for host in hosts:
            ids = assigned.get((host["name"], key)) or []
            if not ids:
                continue
            jobs_h = (host["weight"] if jobs_per_host <= 0
                      else min(jobs_per_host, host["weight"]))
            base = ".work/l3/%s/%s-%s-%s" % (run_id or seed, corpus, engine, variant)
            commands = []
            if corpus == "inst":
                if engine == "qemu":
                    commands.append(_inst_cmd(ids, "qemu", base, jobs_h,
                                              ["--timeout-qemu", str(timeout_s)],
                                              {"DADAO_TEST_PROFILE": "tiny"}))
                elif engine == "gem5":
                    cpu = "atomic" if variant == "fs-atomic" else "minor"
                    commands.append(_inst_cmd(
                        ids, "gem5", base, jobs_h,
                        ["--gem5", _abs(".work/source/gem5/build/DADAO/gem5.opt"),
                         "--gem5-config", _abs(".work/source/gem5/configs/dadao/fs.py"),
                         "--gem5-args", "--cpu-type " + cpu,
                         "--timeout-gem5", str(timeout_s)],
                        {"DADAO_TEST_PROFILE": "tiny"}))
                else:  # chipyard Tiny
                    commands.append(_inst_cmd(
                        ids, "chipyard", base, jobs_h,
                        ["--chipyard", _chipyard_bin("Tiny"),
                         "--timeout-chipyard", str(timeout_s)],
                        {"DADAO_TEST_PROFILE": "tiny"}))
            else:  # arch: one process per case (run_arch --case takes one id)
                for cid in ids:
                    host_costs = (_class_case_costs(case_costs_by_class, host)
                                  or {})
                    case_t = per_case_timeout(
                        cost, key, cid,
                        host_costs.get("arch", {}).get(engine, {})
                        .get(variant) or cell.get("case_costs"))
                    if engine == "qemu":
                        commands.append(_arch_cmd(
                            cid, "qemu", base + "/" + cid,
                            ["--timeout", str(case_t)],
                            {"DADAO_TEST_PROFILE": "vast"}))
                    elif engine == "gem5":
                        cpu = "atomic" if variant == "fs-atomic" else "minor"
                        commands.append(_arch_cmd(
                            cid, "gem5", base + "/" + cid,
                            ["--gem5", _abs(".work/source/gem5/build/DADAO/gem5.opt"),
                             "--gem5-config", _abs(".work/source/gem5/configs/dadao/fs.py"),
                             "--timeout", str(case_t)],
                            {"DADAO_TEST_PROFILE": "vast",
                             "PARITY_GEM5_ARGS": "--cpu-type " + cpu}))
                    else:
                        commands.append(_arch_cmd(
                            cid, "chipyard", base + "/" + cid,
                            ["--chipyard-sim", _chipyard_bin("Vast"),
                             "--timeout", str(case_t)],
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
"""L3 worker: run job commands, write one untruncated member log + results.jsonl.

The member log is what the report keeps (``logs/<scope>-<suite>.log``): the
runner's stdout/stderr is appended per command under a header, so a red member
keeps its full failure context.  Every child runs in its own session; a timeout
kills that session (never ``pkill -f``), and a cut case is recorded as
``timeout``.
"""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(os.environ.get("L3_REPO", ".")).resolve()


def parse(kind, path, ids, cmd_wall=0.0, not_before=None):
    """Per-case outcome from a runner artifact; returns list of dicts.

    The suite runners emit several artifact schemas (``inst`` records,
    ``results`` with ``status``/``verdict``, and ``cases`` keyed by
    ``benchmark``/``name``/``case``/``case_id``).  Recognize them all so a
    member-level run yields per-case rows.  ``not_before`` rejects an artifact
    that predates this command (a stale JSON must never be judged).
    """
    p = Path(path)
    if not p.is_absolute():
        p = REPO / p
    if not p.is_file():
        return []
    if not_before is not None:
        try:
            if p.stat().st_mtime_ns < int(float(not_before) * 1_000_000_000) - 1_000_000:
                return []
        except (OSError, ValueError):
            return []
    try:
        data = json.loads(p.read_text())
    except Exception:
        return []

    def wall(*values):
        for value in values:
            try:
                return round(float(value), 2)
            except (TypeError, ValueError):
                continue
        return round(float(cmd_wall or 0.0), 2)

    out = []
    if kind == "inst":
        for rec in data.get("records", []):
            cid = Path(rec.get("file", "")).stem
            plats = (rec.get("platforms") or {}).values()
            rcs = [v.get("rc", 0) for v in plats]
            walls = [v.get("wall_s", 0.0) for v in plats]
            out.append({"id": cid, "ok": bool(rec.get("ok")),
                        "rc": max(rcs or [0]),
                        "wall_s": round(max(walls or [0.0]), 2),
                        "timeout": any(r == -2 for r in rcs)})
    elif kind in ("embench", "ansibench", "libc", "llvm"):
        for rec in data.get("cases", []):
            # Prefer the driver's own id; never re-spell it.
            # A driver record that only names a benchmark+opt gets the
            # canonical embench/<bench>-<opt> spelling used by the drivers,
            # --list-cases, --only/--filter and cases.tsv.
            name = rec.get("case") or rec.get("case_id")
            if not name:
                bench = rec.get("benchmark") or rec.get("name")
                opt = rec.get("opt")
                name = ("embench/%s-%s" % (bench, opt)
                        if kind == "embench" and bench and opt else bench)
            klass = rec.get("klass") or rec.get("status") or "?"
            out.append({"id": name,
                        "ok": str(klass).upper() in ("PASS", "PASSED", "GAP"),
                        "rc": rec.get("rc", rec.get("exit", 0)) or 0,
                        "verdict": klass,
                        "wall_s": wall(rec.get("run_seconds"),
                                       rec.get("seconds")),
                        "timeout": klass in ("timeout", "TIMEOUT")
                        or rec.get("timeout") is True})
    elif kind == "picolibc":
        for rec in data.get("results", []):
            status = rec.get("status") or "?"
            out.append({"id": rec.get("name"),
                        "ok": str(status).lower() == "pass",
                        "rc": rec.get("rc", 0) or 0, "verdict": status,
                        "wall_s": wall(rec.get("seconds")), "timeout": False})
    elif kind == "arch":
        grouped = {}
        for rec in data.get("results", []):
            grouped.setdefault(rec.get("case"), []).append(rec)
        for name, recs in grouped.items():
            ok = all(r.get("verdict") in ("PASS", "GAP") for r in recs)
            walls = [r.get("wall_s") for r in recs
                     if r.get("wall_s") is not None]
            out.append({"id": name, "ok": ok, "rc": 0 if ok else 1,
                        "verdict": "PASS" if ok else "FAIL",
                        "wall_s": wall(*walls), "timeout": False})
    elif kind == "suite":
        for rec in data.get("cases", []):
            verdict = rec.get("verdict") or "?"
            out.append({"id": rec.get("id"), "ok": verdict in ("PASS", "GAP"),
                        "rc": rec.get("rc", 0) or 0, "verdict": verdict,
                        "wall_s": wall(rec.get("wall_s")),
                        "timeout": verdict in ("timeout", "TIMEOUT")})
    else:
        for rec in data.get("results", []):
            out.append({"id": rec.get("case"), "ok": rec.get("verdict") in ("PASS", "GAP"),
                        "rc": rec.get("rc", 0), "verdict": rec.get("verdict"),
                        "wall_s": round(float(rec.get("wall_s") or cmd_wall), 2),
                        "timeout": rec.get("rc") == -2})
    want = set(ids)
    return [r for r in out if r["id"] in want or not want]


def _proc_rows():
    """``pid -> {ppid,pgrp,sid,start,state}`` from /proc (empty without it)."""
    rows = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return rows
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name, "r") as fh:
                data = fh.read()
        except OSError:
            continue
        cut = data.rfind(")")
        if cut < 0:
            continue
        fields = data[cut + 2:].split()
        if len(fields) < 20:
            continue
        try:
            rows[int(name)] = {"ppid": int(fields[1]),
                               "pgrp": int(fields[2]),
                               "sid": int(fields[3]),
                               "start": int(fields[19]),
                               "state": fields[0]}
        except ValueError:
            continue
    return rows


def _tree_snapshot(leader):
    """Leader plus every descendant and every group/session it owns.

    A simulator started with ``setsid`` (``tdd/shared/signature.py``) lives
    in its **own** process group/session, so ``killpg(driver)`` alone leaves it
    alive.  Collect the ppid tree *before* killing: once the driver dies the
    simulator is reparented and the ancestry is gone.
    """
    rows = _proc_rows()
    children = {}
    for pid, rec in rows.items():
        children.setdefault(rec["ppid"], []).append(pid)
    targets = {leader: rows.get(leader)}
    stack = [leader]
    while stack:
        cur = stack.pop()
        for child in children.get(cur, ()):
            if child in targets:
                continue
            targets[child] = rows.get(child)
            stack.append(child)
    return targets


def kill_tree(pid, grace=2.0):
    """Kill ``pid``'s process group *and* its whole session tree.

    Returns the pids that survived (``[]`` on a clean kill).  Every target's
    group is ``SIGTERM``ed, then ``SIGKILL``ed after *grace*; the survivors are
    re-scanned from ``/proc`` with the original starttime so a recycled pid is
    never reported.  The worker's own group is never signalled.
    """
    try:
        own_pgrp = os.getpgrp()
    except OSError:
        own_pgrp = -1
    targets = _tree_snapshot(pid)
    groups = set()
    for target, rec in targets.items():
        if rec is None or rec["pgrp"] <= 1 or rec["pgrp"] == own_pgrp:
            continue
        groups.add(rec["pgrp"])
    for sig, wait in ((signal.SIGTERM, grace), (signal.SIGKILL, 2.0)):
        for pgrp in sorted(groups):
            try:
                os.killpg(pgrp, sig)
            except OSError:
                pass
        for target in targets:
            if target == pid:
                continue
            try:
                os.kill(target, sig)
            except OSError:
                pass
        time.sleep(min(wait, 2.0) if sig == signal.SIGTERM else 0.1)
    survivors = []
    rows = _proc_rows()
    for target, rec in targets.items():
        live = rows.get(target)
        if live is None or live["state"] == "Z":
            continue
        if rec is None or live["start"] == rec["start"]:
            survivors.append(target)
    # A process may have forked between the snapshot and SIGKILL: re-scan the
    # signalled groups as well.
    for pgrp in groups:
        for target, rec in rows.items():
            if rec["pgrp"] == pgrp and rec["state"] != "Z" \
                    and target not in survivors:
                survivors.append(target)
    return sorted(set(survivors))


def run_cmd(argv, cwd, env, log_fh, timeout):
    """Run one command; return ``(rc, wall, cut, leftover_pids)``."""
    started = time.time()
    try:
        proc = subprocess.Popen(argv, cwd=cwd, env=env,
                                stdin=subprocess.DEVNULL, stdout=log_fh,
                                stderr=subprocess.STDOUT,
                                start_new_session=True)
    except Exception as exc:  # missing binary / bad argv
        log_fh.write("worker: %s: %s\n" % (type(exc).__name__, exc))
        return 127, time.time() - started, False, []
    try:
        rc = proc.wait(timeout=timeout)
        return rc, time.time() - started, False, []
    except subprocess.TimeoutExpired:
        leaks = kill_tree(proc.pid)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        log_fh.write("\nworker: TIMEOUT after %ss (process tree killed)\n"
                     % timeout)
        if leaks:
            log_fh.write("worker: LEAK leftover pid(s) %s\n" % leaks)
        return 124, time.time() - started, True, leaks


# A suite member whose source tree is absent on this node is **not applicable**
# there, not a test failure: the driver reports a SETUP error ending in
# "run 'make fetch' first".  Recognise only those two locked components.
_MISSING_SOURCE_MARKERS = (
    ("is not the LTP tree", "ltp"),
    ("tools/testing/selftests not found", "kselftest"),
)


def _log_tail(path, limit=8192):
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            fh.seek(max(0, fh.tell() - limit))
            return fh.read().decode("utf-8", "replace")
    except OSError:
        return ""


def _missing_source_reason(path):
    tail = _log_tail(path)
    for marker, name in _MISSING_SOURCE_MARKERS:
        if marker in tail and "make fetch" in tail:
            for line in tail.splitlines():
                if marker in line:
                    return "%s 缺源树（run 'make fetch' first）：%s" % (
                        name, line.strip()[:160])
    return ""


def main(argv):
    jobs_path, out_path = Path(argv[1]), Path(argv[2])
    jobs = json.loads(jobs_path.read_text())
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w") as fh:
        for job in jobs:
            started = time.time()
            cases = []
            rc_all = 0
            leaks = []
            member_log = (out_path.parent / ("member-%s.log" % job["job_id"])).resolve()
            member_log.parent.mkdir(parents=True, exist_ok=True)
            with member_log.open("w") as lf:
                for n, cmd in enumerate(job["commands"], 1):
                    env = dict(os.environ)
                    env.update(cmd.get("env") or {})
                    repo = str(REPO)
                    cargv = [str(a).replace("@REPO@", repo) for a in cmd["argv"]]
                    json_out = str(cmd.get("json_out", "")).replace("@REPO@", repo)
                    if json_out:
                        stale = Path(json_out)
                        if not stale.is_absolute():
                            stale = Path(repo) / stale
                        try:
                            stale.unlink()
                        except FileNotFoundError:
                            pass
                        except OSError:
                            pass
                    lf.write("==== %s cmd %d/%d: %s\n"
                             % (job["job_id"], n, len(job["commands"]),
                                " ".join(cargv)))
                    lf.flush()
                    run_started = time.time()
                    rc, _wall, _cut, _leaks = run_cmd(cargv, REPO, env, lf,
                                                      cmd.get("timeout", 1800))
                    lf.flush()
                    leaks.extend(_leaks)
                    rc_all = rc_all or rc
                    cases.extend(parse(cmd.get("kind"), json_out,
                                       cmd.get("case_ids") or [], _wall,
                                       not_before=run_started))
            rec = {"job_id": job["job_id"], "member": job["member"],
                   "host": job["host"], "case_ids": job["case_ids"],
                   "rc": rc_all, "wall_s": round(time.time() - started, 2),
                   "cases": cases, "log": str(member_log),
                   "logs": [str(member_log)],
                   "leaks": sorted(set(leaks))}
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


def _kill_group(proc: subprocess.Popen) -> list[int]:
    """Kill *our own* child process tree (never a name-based ``pkill``).

    The worker may have started its driver simulators in their own sessions
    (``setsid``), so a pgid-only kill would orphan them.  Returns survivors.
    """
    sys.path.insert(0, str(REPO_ROOT / "tdd" / "tools"))
    import run_group
    return run_group.kill_tree(proc.pid, 2.0, proc)


# ---------------------------------------------------------------------------
# preflight: reachability + cross-host toolchain identity
# ---------------------------------------------------------------------------
# What a host must carry to run *its* slice.  Both qemu binaries are on every
# host because the two QEMU cells are full; gem5/chipyard only matter where
# that engine's jobs land (checking a node for an engine it never runs would
# only produce noise after a partial install).
TOOLCHAIN_BINS = (
    ".dadao/cross-toolchain/bin/qemu-system-dadao",
    ".dadao/cross-toolchain/bin/qemu-dadao",
)
GEM5_OPT = ".work/source/gem5/build/DADAO/gem5.opt"
_CHIPYARD_SIM = (".work/source/chipyard/sims/verilator/"
                 "simulator-chipyard.harness-Wuming%sConfig")
ENGINE_BINS = {
    "gem5-fs-atomic": (GEM5_OPT,),
    "gem5-fs-minor": (GEM5_OPT,),
    "chipyard-tiny": (_CHIPYARD_SIM % "Tiny",),
    "chipyard-vast": (_CHIPYARD_SIM % "Vast",),
}
# The dispatched *code* must be identical on every host; git **tree ids** make
# that comparable even when a node's HEAD is not in the controller's object DB.
# ``.tao/`` / ``docs/`` are deliberately excluded: a dispatch commit cannot
# change what a case executed.
CODE_PATHS = ("tdd", "sdd", "firmware", "Makefile")
# Existing preflight existence checks (runners + bootroms).
NEED_PATHS = (
    "tdd/ee-tiny/run_inst_tiny.py",
    "tdd/arch/run_arch.py",
    ".dadao/tests/bootrom/tiny/bootrom_tiny.bin",
    ".dadao/tests/bootrom/step5/bootrom_step5.bin",
)


def _md5_file(path: Path) -> str | None:
    """Streaming md5, ``None`` when absent (never silently an empty string)."""
    if not path.is_file():
        return None
    digest = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_tree(commit: str | None, path: str) -> str | None:
    if not commit:
        return None
    res = subprocess.run(["git", "rev-parse", "%s:%s" % (commit, path)],
                         cwd=REPO_ROOT, capture_output=True, text=True)
    return res.stdout.strip() if res.returncode == 0 else None


def baseline_commit() -> str:
    """The commit every host's *code* is compared against: ``master``.

    L3 only runs merged master (``_require_master``), so on a real run this is
    HEAD.  ``master`` is used explicitly so a plan/preflight probe from a task
    worktree compares against what the nodes are supposed to carry instead of
    silently comparing the worktree with itself.
    """
    res = subprocess.run(["git", "rev-parse", "master"], cwd=REPO_ROOT,
                         capture_output=True, text=True)
    return (res.stdout.strip() if res.returncode == 0 else "") or git_commit()


def host_requirements(jobs: list[dict] | None) -> dict[str, list[str]]:
    """Per-host binaries: qemu always, an engine's binaries iff it has jobs."""
    suites: dict[str, set[str]] = {}
    for job in jobs or []:
        suites.setdefault(job["host"], set()).add(
            job["member"].split(":", 1)[1])
    out = {}
    for name, suites_of_host in suites.items():
        rels = list(TOOLCHAIN_BINS)
        for suite in sorted(suites_of_host):
            for rel in ENGINE_BINS.get(suite, ()):
                if rel not in rels:
                    rels.append(rel)
        out[name] = rels
    return out


def _probe_script(rel_paths: list[str]) -> str:
    """One ssh round trip: HEAD, code tree ids, md5 of the needed binaries.

    ``PROBE DONE`` is the completion marker: a truncated / failed shell must be
    recognised instead of silently yielding an empty toolchain row.
    """
    q = shlex.quote
    lines = ["cd %s || { echo 'PROBE ERROR cd'; exit 3; }"
             % REMOTE_REPO.rstrip("/"),
             'echo "PROBE HEAD $(git rev-parse HEAD 2>/dev/null || echo -)"']
    for rel in CODE_PATHS:
        lines.append('echo "PROBE TREE %s $(git rev-parse HEAD:%s '
                     '2>/dev/null || echo -)"' % (rel, rel))
    for rel in list(rel_paths) + [p for p in NEED_PATHS if p not in rel_paths]:
        lines.append('if [ -f %s ]; then echo "PROBE MD5 %s $(md5sum %s | '
                     'cut -d" " -f1)"; [ -x %s ] || echo "PROBE NOEXEC %s"; '
                     'else echo "PROBE MISSING %s"; fi'
                     % (q(rel), rel, q(rel), q(rel), rel, rel))
    lines.append("echo PROBE DONE")
    return "\n".join(lines)


def _new_probe(name: str, transport: str, rel_paths: list[str]) -> dict:
    return {"name": name, "transport": transport, "head": None,
            "trees": {}, "md5": {}, "missing": [], "noexec": [],
            "error": None, "required": list(rel_paths)}


def _probe_local(rel_paths: list[str]) -> dict:
    probe = _new_probe("local", "local", rel_paths)
    probe["head"] = git_commit()
    for rel in CODE_PATHS:
        probe["trees"][rel] = _git_tree(probe["head"], rel)
    for rel in list(rel_paths) + [p for p in NEED_PATHS if p not in rel_paths]:
        path = REPO_ROOT / rel
        md5 = _md5_file(path)
        if md5 is None:
            probe["missing"].append(rel)
        else:
            probe["md5"][rel] = md5
            if not os.access(path, os.X_OK):
                probe["noexec"].append(rel)
    return probe


def _probe_remote(host: dict, rel_paths: list[str]) -> dict:
    probe = _new_probe(host["name"], host["transport"], rel_paths)
    try:
        res = _ssh(host, _probe_script(rel_paths))
    except (subprocess.TimeoutExpired, OSError) as exc:
        probe["error"] = "ssh failed: %s" % exc
        return probe
    if "PROBE DONE" not in res.stdout:
        probe["error"] = ("probe truncated rc=%d %s"
                          % (res.returncode,
                             (res.stderr or res.stdout).strip()[:160]))
        return probe
    for line in res.stdout.splitlines():
        parts = line.split()
        if len(parts) < 2 or parts[0] != "PROBE":
            continue
        kind = parts[1]
        if kind == "HEAD" and len(parts) >= 3:
            probe["head"] = parts[2]
        elif kind == "TREE" and len(parts) >= 4:
            probe["trees"][parts[2]] = parts[3]
        elif kind == "MD5" and len(parts) >= 4:
            probe["md5"][parts[2]] = parts[3]
        elif kind == "MISSING" and len(parts) >= 3:
            probe["missing"].append(parts[2])
        elif kind == "NOEXEC" and len(parts) >= 3:
            probe["noexec"].append(parts[2])
        elif kind == "ERROR":
            probe["error"] = " ".join(parts[2:]) or "probe error"
    return probe


def _probe_host(host: dict, rel_paths: list[str]) -> dict:
    if host["transport"] == "local":
        probe = _probe_local(rel_paths)
        probe["name"] = host["name"]
        return probe
    return _probe_remote(host, rel_paths)


def baseline_snapshot(rel_paths: list[str] | None = None,
                      cache: dict | None = None) -> dict:
    """Controller baseline: commit (master), its code trees, the files' md5.

    ``cache`` is the controller's own probe (same files); reusing it avoids
    hashing a 700 MB ``gem5.opt`` twice per preflight on the controller.
    """
    commit = baseline_commit()
    md5 = {}
    cached = (cache or {}).get("md5") or {}
    for rel in rel_paths or []:
        value = cached.get(rel)
        md5[rel] = value if value else _md5_file(REPO_ROOT / rel)
    return {
        "commit": commit,
        "head": git_commit(),
        "trees": {rel: _git_tree(commit, rel) for rel in CODE_PATHS},
        "md5": md5,
    }


def compare_toolchain(probes: list[dict], baseline: dict,
                      allow_drift: bool = False) -> tuple[list[str], dict]:
    """Compare every host against the baseline; returns (errors, meta block).

    Pure comparison (no file/host I/O; only the drift override is printed): the
    self-test exercises the reachable FAIL paths here.
    Drift = different md5 for a binary the host's jobs consume, a missing or
    non-executable one, a failed probe, or a different code tree id.  ``total``
    is recomputed from ``probes`` so the report can never claim "consistent
    5/5" for 6 hosts.
    """
    errors: list[str] = []
    rows: list[dict] = []
    drift_all: list[str] = []
    for probe in probes:
        drift: list[str] = []
        binaries = {}
        failed = bool(probe["error"])
        if failed:
            # One cause, one message: an unreachable host would otherwise add
            # a "missing <bin>" line per binary and bury the real reason.
            drift.append("%s: probe failed: %s"
                         % (probe["name"], probe["error"]))
        for rel in probe["required"]:
            got = probe["md5"].get(rel)
            want = baseline["md5"].get(rel)
            binaries[rel] = {"md5": got, "expected": want,
                             "consistent": got is not None and got == want}
            if failed:
                continue
            if got is None:
                drift.append("%s: missing %s (needed for its jobs)"
                             % (probe["name"], rel))
            elif want is None:
                drift.append("%s: controller baseline has no %s"
                             % (probe["name"], rel))
            elif got != want:
                drift.append("%s: %s md5 %s != controller %s"
                             % (probe["name"], rel, got, want))
        for rel in probe["required"]:
            if rel in probe.get("noexec", []) and not failed:
                drift.append("%s: %s is not executable"
                             % (probe["name"], rel))
        code = {}
        for rel in CODE_PATHS:
            got = probe["trees"].get(rel)
            code[rel] = {"tree": got, "expected": baseline["trees"].get(rel),
                         "consistent": got is not None
                         and got == baseline["trees"].get(rel)}
        code_ok = all(v["consistent"] for v in code.values())
        if not code_ok and not failed:
            for rel, entry in code.items():
                if not entry["consistent"]:
                    drift.append("%s: code tree %s %s != controller %s"
                                 % (probe["name"], rel, entry["tree"],
                                    entry["expected"]))
        head_ok = bool(probe["head"]) and probe["head"] == baseline["commit"]
        if head_ok:
            note = "same commit"
        elif failed:
            note = "probe failed"
        elif code_ok and not drift:
            note = "doc-only divergence (code trees identical)"
        else:
            note = "diverged"
        rows.append({
            "name": probe["name"], "transport": probe["transport"],
            "head": probe["head"], "head_consistent": head_ok,
            "head_note": note,
            "code_trees": code, "binaries": binaries,
            "consistent": not drift, "drift": drift,
        })
        drift_all.extend(drift)
    if drift_all:
        if allow_drift:
            print("check-full: WARNING --allow-host-drift: %d toolchain "
                  "drift(s) overridden (recorded in meta.json/run.log):"
                  % len(drift_all))
            for item in drift_all:
                print("  OVERRIDDEN %s" % item)
        else:
            errors.extend(drift_all)
    block = {"baseline": baseline, "hosts": rows,
             "total": len(rows),
             "consistent": not drift_all,
             "consistent_hosts": sum(1 for r in rows if r["consistent"]),
             "drift": drift_all, "allow_drift": bool(allow_drift)}
    return errors, block


def toolchain_line(block: dict) -> str:
    """One console line: consistent, or the drift/override in host names."""
    hosts = " ".join(r["name"] for r in block["hosts"])
    doc_only = [r["name"] for r in block["hosts"]
                if not r["head_consistent"] and r["consistent"]]
    note = ("; doc-only HEAD divergence: " + " ".join(doc_only)
            if doc_only else "")
    if block["consistent"]:
        return ("check-full: toolchain hosts: consistent %d/%d (baseline %s; "
                "compare=md5+code-trees; hosts %s%s)"
                % (block["consistent_hosts"], block["total"],
                   (block["baseline"]["commit"] or "-")[:12], hosts, note))
    names = []
    for row in block["hosts"]:
        if not row["consistent"]:
            names.append(row["name"])
    tag = "DRIFT overridden (--allow-host-drift)" if block["allow_drift"] \
        else "DRIFT"
    return ("check-full: toolchain hosts: %s %s/%d inconsistent (%s)"
            % (tag, block["total"] - block["consistent_hosts"],
               block["total"], " ".join(names)))


def preflight(hosts: list[dict], jobs: list[dict] | None = None,
              allow_drift: bool = False) -> tuple[list[str], dict]:
    """Fail-closed host check: reachable, runners present, same toolchain+code.

    Returns ``(errors, toolchain_block)``; the block goes into
    ``meta.json`` as ``toolchain.hosts`` and one summary line into run.log.
    """
    reqs = host_requirements(jobs)
    probes = []
    for host in hosts:
        rels = reqs.get(host["name"], list(TOOLCHAIN_BINS))
        probe = _probe_host(host, rels)
        probe["name"] = host["name"]
        probes.append(probe)
    needed = sorted({rel for probe in probes for rel in probe["required"]})
    local_probe = next((p for p in probes if p["transport"] == "local"), None)
    baseline = baseline_snapshot(needed, cache=local_probe)
    errors, block = compare_toolchain(probes, baseline, allow_drift)
    for probe in probes:
        missing = [p for p in NEED_PATHS if p in probe["missing"]]
        if missing:
            errors.append("%s: missing %s"
                          % (probe["name"], ", ".join(missing)))
    block["needed_binaries"] = needed
    return errors, block


def balance_verdict(walls: dict[str, float]) -> tuple[float | None, str,
                                                        str | None, str | None]:
    """Measured host wall ratio -> (ratio, status, warning, error).

    Thresholds are the documented advisory bounds (``>1.2`` warn, ``>2.0``
    fail); a single active host is n/a.
    """
    if len(walls) < 2:
        return None, "n/a", None, None
    ratio = max(walls.values()) / max(1e-9, min(walls.values()))
    if ratio > BALANCE_FAIL:
        return (ratio, "fail", None,
                "load balance FAIL: slowest/fastest = %.2f > %.2f"
                % (ratio, BALANCE_FAIL))
    if ratio > BALANCE_WARN:
        return (ratio, "warn",
                "slowest/fastest = %.2f > %.2f (heterogeneous per-core speed; "
                "warning only, FAIL > %.2f)"
                % (ratio, BALANCE_WARN, BALANCE_FAIL), None)
    return ratio, "ok", None, None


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
            proc = None
            try:
                proc = subprocess.Popen(
                    [sys.executable, str(worker), str(jobs_file), str(out)],
                    cwd=REPO_ROOT, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    start_new_session=True)
                _stdout, stderr = proc.communicate(timeout=7200)
            except subprocess.TimeoutExpired:
                leaks = _kill_group(proc) if proc is not None else []
                if proc is not None:
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        pass
                errs.append("%s: local worker timed out; process tree killed"
                            " (survivors=%s)" % (host["name"], leaks))
                return host["name"], [], errs
            except OSError as exc:
                errs.append("%s: local worker failed: %s" % (host["name"], exc))
                return host["name"], [], errs
            if proc.returncode != 0:
                errs.append("%s: local worker rc=%d %s"
                            % (host["name"], proc.returncode,
                               stderr.decode("utf-8", "replace").strip()[:200]))
            return host["name"], _read_jsonl(out), errs
        # remote: push worker/jobs, run, pull results.jsonl
        try:
            _ssh(host, "mkdir -p %s" % _remote_path(host, rel))
            for src in (worker, jobs_file):
                subprocess.run(
                    ["scp", "-q", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                     str(src), "%s:%s/" % (host["name"], _remote_path(host, rel))],
                    check=True, capture_output=True, timeout=120)
            run = ("cd %s && timeout -k 10 7200 python3 %s/worker.py "
                   "%s/jobs-%s.json %s/results-%s.jsonl </dev/null"
                   % (REMOTE_REPO, rel, rel, host["name"], rel, host["name"]))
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
def _member_key(member: str) -> tuple[str, str]:
    scope, _, suite = str(member).partition(":")
    return (scope, suite)


def aggregate(cells: dict, jobs: list[dict], results: dict[str, list[dict]],
              hosts: list[dict], active_members: set[tuple[str, str]] | None = None
              ) -> tuple[list[dict], list[str], dict]:
    """Reconcile per-case outcomes; returns (member rows, errors, host stats).

    Every dispatched job must return exactly one record with rc=0 and no
    process leaks; missing shards, duplicate/missing cases and leaked pids are
    all errors (never a silent green member row).
    """
    errors: list[str] = []
    seen: dict[str, dict] = {}
    member_bad: set[tuple[str, str]] = set()
    by_job: dict[str, dict] = {}
    for job in jobs:
        jid = job.get("job_id")
        if jid in by_job:
            errors.append("duplicate job_id in dispatch plan: %s" % jid)
        by_job[jid] = job
    seen_jobs: set[str] = set()
    host_stats = {h["name"]: {"jobs": 0, "cases": 0, "ran": 0,
                              "pass": 0, "fail": 0, "wall_s": 0.0}
                  for h in hosts}
    for host_name, records in results.items():
        for rec in records:
            jid = rec.get("job_id")
            job = by_job.get(jid)
            if job is None:
                errors.append("%s: unexpected job record %r"
                              % (host_name, jid))
            if jid in seen_jobs:
                errors.append("%s: duplicate result record for job %s"
                              % (host_name, jid))
                member_bad.add(_member_key(rec.get("member", "")))
            seen_jobs.add(jid)
            member = rec.get("member", "")
            mkey = _member_key(member)
            stats = host_stats.setdefault(host_name, {"jobs": 0, "cases": 0,
                                                      "ran": 0, "pass": 0,
                                                      "fail": 0, "wall_s": 0.0})
            stats["jobs"] += 1
            stats["cases"] += len(rec.get("case_ids") or [])
            stats["wall_s"] += float(rec.get("wall_s", 0))
            rc_rec = int(rec.get("rc", 0) or 0)
            if rc_rec != 0:
                errors.append("%s: job %s rc=%d" % (host_name, jid, rc_rec))
                member_bad.add(mkey)
            leaks = rec.get("leaks") or []
            if leaks:
                errors.append("%s: job %s leaked pid(s): %s"
                              % (host_name, jid, leaks))
                member_bad.add(mkey)
            for case in rec.get("cases") or []:
                stats["ran"] += 1
                if case.get("ok"):
                    stats["pass"] += 1
                else:
                    stats["fail"] += 1
                cid = case.get("id")
                if cid is None:
                    errors.append("%s: job %s case without id" % (host_name, jid))
                    member_bad.add(mkey)
                    continue
                key = "%s|%s" % (member, cid)
                if key in seen:
                    errors.append("%s: duplicate case %s in member %s"
                                  % (host_name, cid, member))
                    member_bad.add(mkey)
                    continue
                seen[key] = case
    for jid, job in by_job.items():
        if jid not in seen_jobs:
            errors.append("missing shard result for job %s (%s)"
                          % (jid, job.get("member", "?")))
            member_bad.add(_member_key(job.get("member", "")))
    rows = []
    for scope, suite, _cmd in DEFAULT_MEMBERS:
        if suite not in CELL_SUITES:
            continue  # provided by run_monolithic (single row, real rc)
        if (active_members is not None
                and (scope, suite) not in active_members):
            continue
        key = next((k for k, v in SUITE.items() if v == suite and k[0] == scope), None)
        cell = cells.get(key, {}) if key else {}
        if cell.get("deferred"):
            rows.append({"scope": scope, "suite": suite, "rc": 0,
                         "cases": 0, "pass": 0, "fail": 0, "expected": 0,
                         "deferred": True, "reason": cell.get("reason", "")})
            continue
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
        bad = (scope, suite) in member_bad
        rc = 1 if (fails or missing or extra or not want or bad) else 0
        rows.append({"scope": scope, "suite": suite, "rc": rc,
                     "cases": len(cases), "pass": len(cases) - len(fails),
                     "fail": len(fails), "expected": len(want)})
    # Monolithic members are executed separately (run_monolithic).
    return rows, errors, host_stats


def case_extremes(results: dict[str, list[dict]]) -> tuple[dict | None, list[dict]]:
    """Longest single case (wall, member, host) and every timed-out case."""
    longest = None
    timeouts: list[dict] = []
    for host, records in results.items():
        for rec in records:
            for case in rec.get("cases") or []:
                wall = float(case.get("wall_s") or 0.0)
                if longest is None or wall > longest["wall_s"]:
                    longest = {"id": case.get("id"), "member": rec["member"],
                               "host": host, "wall_s": round(wall, 2)}
                if case.get("timeout"):
                    timeouts.append({"id": case.get("id"),
                                     "member": rec["member"], "host": host})
    return longest, timeouts


def _read_host_file(host: dict, path: str | None) -> str | None:
    """Read a file from a host (local read or ``ssh cat``); None when missing."""
    if not path:
        return None
    if host["transport"] == "local":
        p = Path(path)
        return p.read_text(errors="replace") if p.is_file() else None
    try:
        res = _ssh(host, "cat %s" % shlex.quote(path))
    except (subprocess.TimeoutExpired, OSError):
        return None
    return res.stdout if res.returncode == 0 else None


def collect_member_logs(report: Path, hosts: list[dict], results: dict,
                        all_rows: list[dict]) -> list[str]:
    """Write ``logs/<scope>-<suite>.log`` = every host slice, untruncated.

    Monolithic members already wrote their log (``run_monolithic``), so they
    are left alone.  A dispatched member's log is assembled from each host's
    worker member log; a missing one is a hard error (fail-closed).
    """
    errors: list[str] = []
    by_name = {h["name"]: h for h in hosts}
    grouped: dict[str, list[tuple[str, dict]]] = {}
    for host, records in results.items():
        for rec in records:
            grouped.setdefault(rec["member"], []).append((host, rec))
    for row in all_rows:
        log = report / "logs" / ("%s-%s.log" % (row["scope"], row["suite"]))
        if log.is_file() and log.stat().st_size > 0:
            continue
        member = "%s:%s" % (row["scope"], row["suite"])
        chunks: list[str] = []
        for host, rec in grouped.get(member, []):
            content = _read_host_file(by_name.get(host, {"transport": "ssh"}),
                                      rec.get("log"))
            if content is None:
                content = "<member log missing on this host>\n"
                errors.append("%s: member log missing on %s (%s)"
                              % (member, host, rec.get("log")))
            chunks.append("==== host=%s job=%s rc=%d wall=%.1fs\n%s\n"
                          % (host, rec.get("job_id", "?"), rec.get("rc", 0),
                             float(rec.get("wall_s", 0.0)), content))
        if not chunks:
            if row.get("deferred"):
                chunks.append("deferred-longtail: %s\n"
                              % (row.get("reason") or "single-case median > 90s"))
            elif row.get("wall_s") is not None:
                # Monolithic gate that produced no stdout: keep a summary line
                # instead of failing (the rc is in manifest.tsv).
                chunks.append("%s:%s rc=%d wall=%.1fs (no stdout)\n"
                              % (row["scope"], row["suite"], row["rc"],
                                 float(row["wall_s"])))
            else:
                chunks.append("(no runner output recorded for %s)\n" % member)
                errors.append("%s: no member log content" % member)
        log.write_text("".join(chunks))
    return errors


def run_monolithic(stamp: str, report: Path) -> tuple[list[dict], list[str]]:
    """unit/full + tset/m6-integration on the controller (build/toolchain)."""
    rows, errors = [], []
    ran_linux = False
    for scope, suite, cmd in DEFAULT_MEMBERS:
        if suite in CELL_SUITES:
            continue
        if scope == "linux":
            ran_linux = True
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
    if ran_linux:
        # The Linux K gates build their config slices in the shared kernel
        # build tree; restoring the default config+vmlinux removes that
        # post-L3 drift (a missing restore is a failed L3).
        restore_log = report / "logs" / "linux-restore.log"
        restore_log.parent.mkdir(parents=True, exist_ok=True)
        with restore_log.open("w") as fh:
            for cmd in ("make linux-defconfig", "make linux-vmlinux"):
                fh.write("$ %s\n" % cmd)
                fh.flush()
                rc = subprocess.call(["bash", "-lc", cmd], cwd=REPO_ROOT,
                                     stdout=fh, stderr=subprocess.STDOUT)
                if rc != 0:
                    errors.append("linux-restore %s rc=%d (log %s)"
                                  % (cmd, rc, restore_log))
                    break
    return rows, errors


# ---------------------------------------------------------------------------
# serial legacy runner (self-test + single-host fallback)
# ---------------------------------------------------------------------------
def run_l3(root: Path, stamp: str, members: list[tuple[str, str, str]],
           log_dir: Path, allow_overwrite: bool,
           toolchain_hosts: dict | None = None) -> int:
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
    toolchain = toolchain_summary()
    if toolchain_hosts is not None:
        toolchain["hosts"] = toolchain_hosts
    report_io.write_meta(report, {
        "entrypoint": "check-full",
        "command": "make check-full",
        "started_utc": started, "finished_utc": finished,
        "commit": git_commit(), "toolchain": toolchain,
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
    cost = sampling.load_cost_model(args.cost_model)
    case_costs_by_class = sampling.load_case_costs_by_class(args.case_costs)
    default_costs = (case_costs_by_class.get("local64")
                     or case_costs_by_class.get("default")
                     or (case_costs_by_class[sorted(case_costs_by_class)[0]]
                         if case_costs_by_class else {}))
    measure = sampling.read_measure(args.measure)
    seed = args.seed or stamp
    hosts = parse_hosts(args.hosts)
    classes_used = sorted({host_class(h) for h in hosts})
    classes_missing = [c for c in classes_used if c not in case_costs_by_class]
    cells = build_cells(seed, measure, cost, cap_cases=args.cap_cases,
                        full_qemu=args.full_qemu, qemu_only=args.qemu_only,
                        corpus_filter=args.corpus, case_costs=default_costs)
    deferred = {key: cell for key, cell in cells.items() if cell.get("deferred")}
    priced = sum(len(c.get("case_costs") or {}) for c in cells.values())
    costs_source = (args.case_costs
                    or ("tdd/data/cost-model-cases.node.yaml"
                        if sampling.CASE_COSTS_NODE.is_file()
                        else "tdd/data/cost-model-cases.yaml"))
    class_factors = host_class_factors(case_costs_by_class, hosts)
    inst_overheads = _inst_overhead_by_class(cost)
    print("check-full: per-case costs: %d id(s) from %s; host classes=%s%s"
          % (priced, costs_source if case_costs_by_class
             else "cell medians (no case-costs file)", classes_used,
             (" MISSING=%s (priced from ssh40 x %.2f)"
              % (classes_missing, SSH_SINGLE_CORE_PENALTY))
             if classes_missing else ""))
    print("check-full: host class wall factors: %s"
          % " ".join("%s=%.2f" % (n, class_factors[n])
                     for n in sorted(class_factors)))
    print("check-full: inst batch overhead per case: %s"
          % " ".join("%s=%.2f" % (cls, inst_overheads.get(cls, 0.0))
                     for cls in classes_used))
    if args.plan_only:
        jobs = build_jobs(cells, hosts, cost, seed, args.jobs,
                          cell_shard=not args.no_case_shard, run_id=stamp,
                          case_costs_by_class=case_costs_by_class)
        pre_errors, tc_block = preflight(hosts, jobs, args.allow_host_drift)
        print(toolchain_line(tc_block))
        counts = {h["name"]: 0 for h in hosts}
        for job in jobs:
            counts[job["host"]] += len(job["case_ids"])
        for host in hosts:
            print("  plan %-12s cases=%-4d wall_est=%.1fs"
                  % (host["name"], counts[host["name"]], host["wall"]))
        for key in sorted(deferred):
            cell = deferred[key]
            print("  deferred-longtail %-24s %s (%d case(s))"
                  % ("%s.%s.%s" % key, cell["reason"],
                     len(cell.get("deferred_ids") or [])))
        idle = [h["name"] for h in hosts if counts[h["name"]] == 0]
        walls = [h["wall"] for h in hosts if h["wall"] > 0]
        ratio = max(walls) / min(walls) if len(walls) >= 2 else None
        print("  plan balance wall_est ratio=%s (warn>%.2f, fail>%.2f)"
              % ("n/a" if ratio is None else "%.2f" % ratio,
                 BALANCE_WARN, BALANCE_FAIL))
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
        if ratio is not None and ratio > BALANCE_FAIL:
            print("check-full: PLAN FAIL: projected wall balance %.2f > %.2f"
                  % (ratio, BALANCE_FAIL))
            print("[exit marker] rc=1")
            return 1
        print("[exit marker] rc=0")
        return 0
    if report.exists() and any(report.iterdir()) and not args.allow_overwrite:
        sys.stderr.write("check-full: FAIL — report dir exists: %s\n" % report)
        return 2
    fresh_report = not report.exists()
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
            print("  sample %-24s n=%-4d enumerated=%d pool=%s%s" %
                  ("%s.%s.%s" % key, cell["sampled"], cell["enumerated"],
                   cell.get("pool"), (" (%s)" % cell["pool_kind"])
                   if cell.get("pool_kind") else ""))
            for cid in cell["ids"]:
                print("    %s" % cid)

    jobs = build_jobs(cells, hosts, cost, seed, args.jobs,
                      cell_shard=not args.no_case_shard, run_id=stamp,
                      case_costs_by_class=case_costs_by_class)
    pre_errors, tc_block = preflight(hosts, jobs, args.allow_host_drift)
    print(toolchain_line(tc_block))
    if pre_errors:
        for err in pre_errors:
            print("check-full: PREFLIGHT FAIL: %s" % err)
        print("check-full: REFUSED before dispatch (%d preflight error(s)); "
              "nothing was executed (fix the hosts, or pass --allow-host-drift "
              "to override a toolchain drift explicitly)" % len(pre_errors))
        if fresh_report:
            shutil.rmtree(report, ignore_errors=True)
        print("[exit marker] rc=1")
        return 1
    results, dispatch_errors = dispatch(hosts, jobs, stamp, Path(args.log_dir))
    filtered = args.qemu_only or args.corpus != "all"
    active_members = ({("%s" % k[0], SUITE[k]) for k in cells}
                      if filtered else None)
    rows, agg_errors, host_stats = aggregate(cells, jobs, results, hosts,
                                             active_members=active_members)
    for host in hosts:
        host_stats.setdefault(host["name"], {})["wall_est"] = round(host["wall"], 1)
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

    # Member logs: never truncate.  A dispatched member's log is its host
    # slices' runner output appended under a host header (read back from the
    # node); a monolithic member already wrote its own log.  The summary goes
    # to summary.tsv, NOT over the log (`unit-full.log` was
    # 211 KB -> 48 B).
    log_errors = collect_member_logs(report, hosts, results, all_rows)
    errors.extend(log_errors)
    manifest_rows = []
    summary = ["scope\tsuite\trc\tcases\tpass\tfail\texpected\twall_s\tdeferred\tlog"]
    for row in all_rows:
        log = report / "logs" / ("%s-%s.log" % (row["scope"], row["suite"]))
        manifest_rows.append((row["scope"], row["suite"], row["rc"],
                              _manifest_log_path(log)))
        summary.append("\t".join(str(v) for v in (
            row["scope"], row["suite"], row["rc"], row.get("cases", 0),
            row.get("pass", 0), row.get("fail", 0), row.get("expected", 0),
            row.get("wall_s", ""), int(bool(row.get("deferred"))),
            _manifest_log_path(log))))
    report_io.write_manifest(report, manifest_rows)
    (report / "summary.tsv").write_text("\n".join(summary) + "\n")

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
    ratio, balance_status, balance_warning, balance_error = balance_verdict(walls)
    if balance_error:
        errors.append(balance_error)
    if balance_warning:
        print("check-full: WARNING load balance %s" % balance_warning)
    if balance_status == "n/a":
        print("check-full: load balance n/a (single active host)")
    print("\nper-host stats:")
    for host in hosts:
        s = host_stats[host["name"]]
        print("  %-12s jobs=%-3d cases=%-4d ran=%-4d pass=%-4d fail=%-3d "
              "wall=%.1fs plan=%.1fs"
              % (host["name"], s["jobs"], s["cases"], s["ran"], s["pass"],
                 s["fail"], s["wall_s"], s.get("wall_est", 0.0)))

    failed_members = [r for r in all_rows if r["rc"] != 0]
    if failed_members:
        for r in failed_members:
            print("check-full: FAIL member %s:%s cases=%d pass=%d fail=%d"
                  % (r["scope"], r["suite"], r.get("cases", 0),
                     r.get("pass", 0), r.get("fail", 0)))
    longest, timeouts = case_extremes(results)
    if longest:
        print("check-full: longest single case %s (%s on %s) %.1fs"
              % (longest["id"], longest["member"], longest["host"],
                 longest["wall_s"]))
    if timeouts:
        print("check-full: TIMEOUT cut %d case(s): %s"
              % (len(timeouts), " ".join(t["id"] for t in timeouts)))
    for key in sorted(deferred):
        cell = deferred[key]
        print("check-full: deferred-longtail %s.%s.%s (%s)"
              % (key[0], key[1], key[2], cell["reason"]))
    for err in errors:
        print("check-full: ERROR %s" % err)
    overall = 1 if (failed_members or errors) else 0
    elapsed = time.time() - t0
    if elapsed > args.budget_s:
        print("check-full: WARNING wall %.1fs exceeds target %ss "
              "(target is not a coverage cut; add hosts/concurrency)"
              % (elapsed, args.budget_s))
    finished = report_io.utc_now()
    plan = [{"host": h["name"], "cases": h["cases"],
             "wall_est_s": round(h["wall"], 1)} for h in hosts]
    toolchain = toolchain_summary()
    # : the controller summary stays where it was; hosts adds the
    # per-host identity the round actually ran on (md5 + code tree ids).
    toolchain["hosts"] = tc_block
    report_io.write_meta(report, {
        "entrypoint": "check-full",
        "command": " ".join([sys.executable] + sys.argv),
        "argv": list(sys.argv),
        "args": {k: str(v) for k, v in vars(args).items()},
        "subset": {"qemu_only": args.qemu_only, "corpus": args.corpus,
                   "skip_monolithic": args.skip_monolithic,
                   "cap_cases": args.cap_cases, "full_qemu": args.full_qemu},
        "coverage_status": ("incomplete-subset" if skipped else "complete"),
        "started_utc": started, "finished_utc": finished,
        "commit": git_commit(), "toolchain": toolchain,
        "members": [{"scope": s, "suite": u, "cmd": c}
                    for s, u, c in DEFAULT_MEMBERS],
        "seed": seed, "hosts": [h["name"] for h in hosts], "plan": plan,
        "case_costs": {"source": costs_source if case_costs_by_class
                       else "cell-medians",
                       "priced_cases": priced,
                       "host_classes": classes_used,
                       "missing_classes": classes_missing,
                       "ssh_single_core_penalty": SSH_SINGLE_CORE_PENALTY,
                       "host_class_factors": class_factors,
                       "inst_batch_overhead_s": {
                           cls: inst_overheads.get(cls, 0.0)
                           for cls in classes_used}},
        "host_stats": host_stats, "balance_ratio": ratio,
        "balance_status": balance_status,
        "balance_thresholds": {"warn": BALANCE_WARN, "fail": BALANCE_FAIL},
        "balance_advisory": True,
        "balance_note": ("advisory: cases are priced per host class from the "
                         "serially measured table; a missing ssh class uses the "
                         "ssh40 column scaled by the single-core penalty "
                         "(1.41), never local64; inst cases also carry the "
                         "measured per-case batch overhead at the host's L3 "
                         "concurrency, while the runner keeps --jobs = "
                         "cores*3/4. Long-case protection = deferred-longtail "
                         "+ per-case hard timeout."),
        "balance_warning": balance_warning,
        "deferred_longtail": ["%s.%s.%s" % k for k in sorted(deferred)],
        "deferred_detail": {"%s.%s.%s" % k: {"reason": v["reason"],
                                            "cases": len(v.get("deferred_ids")
                                                          or [])}
                            for k, v in sorted(deferred.items())},
        "longest_case": longest, "timeouts": timeouts,
        "wall_s": round(elapsed, 1), "budget_s": args.budget_s,
        "errors": errors,
    })
    (report / "run.log").write_text("\n".join([
        "check-full %s  (%s .. %s)" % (stamp, started, finished),
        "entrypoint=check-full",
        "command=%s" % " ".join([sys.executable] + sys.argv),
        "subset=%s coverage_status=%s" % (
            "qemu-only" if args.qemu_only else "corpus=" + args.corpus,
            "incomplete-subset" if skipped else "complete"),
        "seed=%s hosts=%d wall=%.1fs" % (seed, len(hosts), elapsed),
        *["host %-12s ran=%-4d pass=%-4d fail=%-3d wall=%.1fs wall_est=%.1fs"
          % (n, s["ran"], s["pass"], s["fail"], s["wall_s"],
             host_stats[n].get("wall_est", 0.0))
          for n, s in host_stats.items()],
        "balance_ratio=%s" % ratio,
        "balance_thresholds warn=%.2f fail=%.2f (advisory; >warn prints WARNING)"
        % (BALANCE_WARN, BALANCE_FAIL),
        "balance_status=%s" % balance_status,
        *(["WARNING %s" % balance_warning] if balance_warning else []),
        toolchain_line(tc_block),
        *["toolchain host %-12s head=%s qemu-system=%s code=%s %s"
          % (row["name"], (row["head"] or "-")[:12],
             (row["binaries"].get(TOOLCHAIN_BINS[0], {}).get("md5") or "-")[:12],
             "same" if all(v["consistent"] for v in row["code_trees"].values())
             else "DIFF",
             "consistent" if row["consistent"] else "DRIFT")
          for row in tc_block["hosts"]],
        *["toolchain drift %s" % item for item in tc_block["drift"]],
        "longest_case=%s" % (json.dumps(longest) if longest else "n/a"),
        "timeouts=%s" % (json.dumps(timeouts) if timeouts else "[]"),
        *["deferred-longtail %s.%s.%s (%s)" % (k[0], k[1], k[2], v["reason"])
          for k, v in sorted(deferred.items())],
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
def _selftest_workdir(args: argparse.Namespace, prefix: str) -> Path:
    """Scratch dir for ``--self-test`` under ``.work/selftest`` (never /tmp top).

    ``cmd_selftest`` deletes it in a ``finally`` so an exception (or a failed
    assertion) cannot leave a stale dir behind; a leftover
    ``/tmp/opencode/l3-run-selftest-*`` used to turn ``check-temp-dirs`` red two
    hours later (follow-up). ``--keep`` is the explicit
    diagnostic mode and keeps the dir under ``.work/`` with its task prefix.
    """
    parent = (Path(args.tmp_root) if args.tmp_root
              else REPO_ROOT / ".work" / "selftest")
    parent.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=parent))


def cmd_selftest(args: argparse.Namespace) -> int:
    base = _selftest_workdir(args, "l3-run-selftest-")
    try:
        return _run_selftest(args, base)
    finally:
        if getattr(args, "keep", False):
            print(f"  kept: {base}")
        else:
            shutil.rmtree(base, ignore_errors=True)


def _run_selftest(args: argparse.Namespace, base: Path) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check_l3_report as report_gate  # noqa: E402

    log_dir = base / "logs"
    tests_root = base / "tdd"
    checks: list[tuple[str, bool, str]] = []
    green = [(s, u, "echo ok") for s, u, _ in DEFAULT_MEMBERS]
    red_member = DEFAULT_MEMBERS[0][1]
    red = [(s, u, "echo red; false" if u == red_member else "echo ok")
           for s, u, _ in DEFAULT_MEMBERS]

    rc = run_l3(tests_root, "20261027T000000Z", green, log_dir, allow_overwrite=False)
    checks.append(("green L3 => rc=0", rc == 0, f"rc={rc}"))
    rep = report_gate.check(tests_root, "20261027T000000Z", repo_root=REPO_ROOT)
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
    rep = report_gate.check(tests_root, "20261027T000001Z", repo_root=REPO_ROOT)
    checks.append(("red L3 => report gate FAIL", bool(rep.errors),
                   "errors=" + ("; ".join(rep.errors)[:120] if rep.errors else "-")))
    rc = run_l3(tests_root, "20261027T000000Z", green, log_dir, allow_overwrite=False)
    checks.append(("same-stamp rerun refused => rc=2", rc == 2, f"rc={rc}"))

    missing_code = [rel for rel in CODE_PATHS if not (REPO_ROOT / rel).exists()]
    checks.append(("CODE_PATHS all exist in the repo (no deleted root)",
                   not missing_code, "missing=%s paths=%s"
                   % (missing_code, list(CODE_PATHS))))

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

    # Global LPT on the real cost model: every case once, every
    # host loaded, projected wall ratio within the balance bound.
    five = parse_hosts("tao-clab:local@64,ics150:ssh@40,ics160:ssh@40,"
                       "ics170:ssh@40,ics180:ssh@40")
    cells = build_cells("seed-lpt", None, cost)
    assigned = assign_all(cells, five, cost)
    landed = sorted(cid for ids in assigned.values() for cid in ids)
    want_ids = sorted(cid for cell in cells.values()
                      if cell.get("applies") and not cell.get("deferred")
                      for cid in cell["ids"])
    checks.append(("global LPT assigns every planned case once",
                   landed == want_ids, "%d vs %d" % (len(landed), len(want_ids))))
    checks.append(("global LPT loads every host", all(h["wall"] > 0 for h in five),
                   str({h["name"]: round(h["wall"], 1) for h in five})))
    walls = [h["wall"] for h in five]
    lpt_ratio = max(walls) / max(1e-9, min(walls))
    checks.append(("global LPT projected wall ratio <= %.2f" % BALANCE_FAIL,
                   lpt_ratio <= BALANCE_FAIL, "ratio=%.2f" % lpt_ratio))
    checks.append(("global LPT spreads arch work beyond two hosts",
                   len({name for name, key in assigned if key[0] == "arch"}) >= 4,
                   str({name for name, key in assigned if key[0] == "arch"})))

    # Long-tail isolation: a cell median > 90 s is deferred, never run.
    hi_cost = copy.deepcopy(cost)
    hi_cost["per_case_s"]["arch"]["chipyard"]["vast"] = 95.0
    hi_cells = build_cells("seed-longtail", None, hi_cost)
    vast = hi_cells[("arch", "chipyard", "vast")]
    checks.append(("median > 90s => deferred-longtail (no ids planned)",
                   vast.get("deferred") is True and vast["ids"] == []
                   and len(vast.get("deferred_ids") or []) > 0,
                   str({"deferred": vast.get("deferred"),
                        "ids": len(vast["ids"])})))
    cov = {(r["corpus"], r["engine"], r["variant"]): r
           for r in coverage_rows(hi_cost, hi_cells)}
    checks.append(("coverage marks the deferred cell deferred-longtail",
                   cov[("arch", "chipyard", "vast")]["status"]
                   == "deferred-longtail",
                   cov[("arch", "chipyard", "vast")]["status"]))
    checks.append(("median <= 90s is still planned",
                   not cells[("arch", "chipyard", "vast")].get("deferred"),
                   str(cells[("arch", "chipyard", "vast")].get("sampled"))))

    # Hard timeout formula min(max(60, 3*median), 120).
    fmt_cost = copy.deepcopy(cost)
    fmt_cost["per_case_s"]["inst"]["qemu"]["system"] = 70.0
    fmt_cost["per_case_s"]["inst"]["chipyard"]["tiny"] = 28.0
    fmt_cost["per_case_s"]["arch"]["qemu"]["system"] = 10.0
    wanted = {("inst", "qemu", "system"): 120,
              ("inst", "chipyard", "tiny"): 84,
              ("arch", "qemu", "system"): 60}
    got = {key: case_timeout(fmt_cost, *key) for key in wanted}
    checks.append(("per-case timeout = min(max(60, 3*median), 120)",
                   got == wanted, str(got)))
    checks.append(("deferred long-tail cell timeout caps at 120s",
                   case_timeout(hi_cost, "arch", "chipyard", "vast") == 120,
                   str(case_timeout(hi_cost, "arch", "chipyard", "vast"))))
    checks.append(("per-case measured wall sets the hard timeout (hang => 120s)",
                   per_case_timeout(cost, ("arch", "qemu", "system"),
                                    "arch-power-001", {"arch-power-001": 120.0})
                   == 120
                   and per_case_timeout(cost, ("arch", "qemu", "system"),
                                        "arch-cache-001", {"arch-cache-001": 6.8})
                   == 60, "power=120 cache=60"))

    # arch gem5/chipyard carry driver cases only (asm is qemu-only); sampling
    # an asm case there is a guaranteed SKIP->FAIL and a 0.2 s cost outlier.
    driver_ids = set(sampling.enumerate_arch(kind="driver"))
    asm_ids = set(sampling.enumerate_arch()) - driver_ids
    carrier_keys = (("arch", "gem5", "fs-atomic"),
                    ("arch", "gem5", "fs-minor"),
                    ("arch", "chipyard", "vast"))
    bad = sorted(cid for key in carrier_keys for cid in cells[key]["ids"]
                 if cid not in driver_ids)
    checks.append(("arch sampled carriers draw only driver cases", not bad,
                   "bad=" + (" ".join(bad) if bad else "-")))
    checks.append(("every arch asm case stays in the full qemu cell",
                   asm_ids <= set(cells[("arch", "qemu", "system")]["ids"]),
                   str(sorted(asm_ids - set(cells[("arch", "qemu", "system")]["ids"])))))

    # Per-case costs (measured) override the cell median when present; a slow
    # case is placed before the fast ones, so it ends up with company only when
    # it is cheap enough to share.
    toy_hosts = parse_hosts("h1:local@40,h2:local@40,h3:local@40")
    toy = {("arch", "chipyard", "vast"): {
        "applies": True, "ids": ["a", "b", "c"],
        "case_costs": {"a": 96.0, "b": 0.4, "c": 0.4}}}
    assign_all(toy, toy_hosts, cost)
    toy_walls = sorted(round(h["wall"], 1) for h in toy_hosts)
    checks.append(("per-case cost spreads one 96s case alone", toy_walls == [0.4, 0.4, 96.0],
                   str(toy_walls)))
    toy_hosts = parse_hosts("h1:local@40,h2:local@40,h3:local@40")
    toy = {("arch", "chipyard", "vast"): {"applies": True, "ids": ["a", "b", "c"]}}
    assign_all(toy, toy_hosts, cost)
    toy_walls = sorted(round(h["wall"], 1) for h in toy_hosts)
    vast_median = round(_cost_for(cost, "arch", "chipyard", "vast"), 1)
    checks.append(("without per-case costs the cell median is used",
                   toy_walls == [vast_median] * 3, str(toy_walls)))

    # Host-class pricing: the same case is priced on the host
    # it lands on, so a case that is cheap only on a node goes to the node.
    hc_hosts = parse_hosts("h1:local@64,h2:ssh@40")
    hc_cells = {("arch", "chipyard", "vast"): {
        "applies": True, "ids": ["fast_local", "fast_node"],
        "case_costs": {"fast_local": 50.0, "fast_node": 50.0}}}
    hc_by_class = {
        "local64": {"arch": {"chipyard": {"vast": {
            "fast_local": 10.0, "fast_node": 100.0}}}},
        "ssh40": {"arch": {"chipyard": {"vast": {
            "fast_local": 100.0, "fast_node": 10.0}}}},
    }
    hc_assigned = assign_all(hc_cells, hc_hosts, cost,
                             case_costs_by_class=hc_by_class)
    local_ids = hc_assigned.get(("h1", ("arch", "chipyard", "vast")), [])
    ssh_ids = hc_assigned.get(("h2", ("arch", "chipyard", "vast")), [])
    checks.append(("host-class cost prices a case on its target host",
                   local_ids == ["fast_local"] and ssh_ids == ["fast_node"],
                   "local=%s ssh=%s" % (local_ids, ssh_ids)))
    checks.append(("host class is transport+cores",
                   [host_class(h) for h in hc_hosts] == ["local64", "ssh40"],
                   str([host_class(h) for h in hc_hosts])))

    # Measured per-host-class tables: every current arch case must be priced
    # on the default host classes (no silent median fallback for new cases).
    by_class = sampling.load_case_costs_by_class()
    eight = parse_hosts(None)
    arch_all = set(sampling.enumerate_arch())
    arch_driver = set(sampling.enumerate_arch(kind="driver"))
    missing_cases = {}
    for cls in ("local64", "ssh40", "ssh64", "ssh16"):
        tbl = by_class.get(cls) or {}
        q = set((((tbl.get("arch") or {}).get("qemu") or {})
                 .get("system") or {}).keys())
        g = set((((tbl.get("arch") or {}).get("gem5") or {})
                 .get("fs-atomic") or {}).keys())
        m = set((((tbl.get("arch") or {}).get("gem5") or {})
                 .get("fs-minor") or {}).keys())
        c = set((((tbl.get("arch") or {}).get("chipyard") or {})
                 .get("vast") or {}).keys())
        miss = sorted((arch_all - q) | (arch_driver - g)
                      | (arch_driver - m) | (arch_driver - c))
        if miss:
            missing_cases[cls] = len(miss)
    checks.append(("host-class tables cover every arch/driver case",
                   not missing_cases,
                   str(missing_cases) if missing_cases else
                   "classes=%s" % sorted(by_class)))
    factors = host_class_factors(by_class, eight)
    server = next(h for h in eight if h["name"] == "server207")
    ics = next(h for h in eight if h["name"] == "ics150")
    local = next(h for h in eight if h["name"] == "tao-clab")
    srv_tbl = _class_case_costs(by_class, server)
    ics_tbl = _class_case_costs(by_class, ics)
    loc_tbl = _class_case_costs(by_class, local)
    probe_key = ("arch", "qemu", "system")
    probe_id = sorted((ics_tbl.get("arch", {}).get("qemu", {})
                       .get("system", {})).keys())[:1]
    probe_vals = {}
    if probe_id:
        cid = probe_id[0]
        probe_vals = {
            "server": sampling.case_wall(srv_tbl or {}, *probe_key, cid),
            "ics": sampling.case_wall(ics_tbl or {}, *probe_key, cid),
            "local": sampling.case_wall(loc_tbl or {}, *probe_key, cid),
        }
    checks.append(("measured host classes use their own tables",
                   bool(probe_vals)
                   and probe_vals["server"] >= probe_vals["ics"]
                   and probe_vals["ics"] > probe_vals["local"]
                   and factors[server["name"]] > factors[ics["name"]]
                   and factors[ics["name"]] >= 1.0,
                   str(probe_vals) + " factors srv=%.2f ics=%.2f"
                   % (factors[server["name"]], factors[ics["name"]])))

    real_overhead = _inst_overhead_by_class(cost)
    checks.append(("cost model carries inst batch overhead per default class",
                   all(real_overhead.get(c, 0.0) > 0
                       for c in ("local64", "ssh40", "ssh64", "ssh16")),
                   str(real_overhead)))

    # An ssh class absent from the table falls back to ssh40 x penalty, never
    # to local64; the same factor prices each inst case on its host.
    syn = {
        "local64": {"arch": {"qemu": {"system": {"c1": 10.0}}}},
        "ssh40": {"arch": {"qemu": {"system": {"c1": 20.0}}}},
    }
    miss_hosts = parse_hosts("a:local@64,b:ssh@40,c:ssh@64,d:ssh@16")
    miss_factors = host_class_factors(syn, miss_hosts)
    checks.append(("missing ssh class derives from ssh40 x penalty",
                   abs(SSH_SINGLE_CORE_PENALTY - 1.41) < 1e-9
                   and abs(miss_factors["b"] - 2.0) < 1e-9
                   and abs(miss_factors["c"] - 2.0 * 1.41) < 1e-9
                   and abs(miss_factors["d"] - 2.0 * 1.41) < 1e-9,
                   str(miss_factors)))
    miss_srv = next(h for h in miss_hosts if h["name"] == "c")
    assign_cases(("arch", "qemu", "system"), ["c1"], [miss_srv], cost,
                 case_costs_by_class=syn,
                 inst_overhead_by_class={})
    checks.append(("missing class prices arch from ssh40 x penalty, not local64",
                   abs(miss_srv["wall"] - 20.0 * 1.41) < 1e-9,
                   "wall=%.2f" % miss_srv["wall"]))

    inst_one = next(h for h in miss_hosts if h["name"] == "b")
    assign_cases(("inst", "qemu", "system"), ["a"], [inst_one], cost,
                 case_costs={"a": 5.0}, case_costs_by_class=syn,
                 inst_overhead_by_class={})
    checks.append(("inst case wall is priced by host class factor",
                   abs(inst_one["wall"] - 10.0) < 1e-9,
                   "wall=%.2f factor=%.2f"
                   % (inst_one["wall"], miss_factors["b"])))

    # Measured inst batch overhead enters per case; arch ignores it.
    ov_hosts = parse_hosts("s40:ssh@40")
    assign_cases(("inst", "qemu", "system"), ["a", "b", "c"], ov_hosts, cost,
                 case_costs={"a": 0.1, "b": 0.1, "c": 0.1},
                 inst_overhead_by_class={"ssh40": 0.5})
    ov_arch = parse_hosts("s40:ssh@40")
    assign_cases(("arch", "qemu", "system"), ["c1"], ov_arch, cost,
                 case_costs={"c1": 2.0}, inst_overhead_by_class={"ssh40": 5.0})
    checks.append(("inst batch overhead adds per case; arch ignores it",
                   abs(ov_hosts[0]["wall"] - 1.6) < 1e-9
                   and abs(ov_arch[0]["wall"] - 2.0) < 1e-9,
                   "inst=%.2f arch=%.2f"
                   % (ov_hosts[0]["wall"], ov_arch[0]["wall"])))

    # Real default-host plan with the measured tables/overhead: every case
    # once, every host loaded, projected wall ratio within the warn bound.
    default_costs = (by_class.get("local64")
                     or by_class.get("default") or {})
    cells8 = build_cells("seed-default8", None, cost,
                         case_costs=default_costs)
    assigned8 = assign_all(cells8, eight, cost,
                           case_costs_by_class=by_class)
    landed8 = sorted(cid for ids8 in assigned8.values() for cid in ids8)
    want8 = sorted(cid for cell in cells8.values()
                   if cell.get("applies") and not cell.get("deferred")
                   for cid in cell["ids"])
    walls8 = [h["wall"] for h in eight]
    ratio8 = max(walls8) / max(1e-9, min(walls8))
    checks.append(("default-host plan assigns every planned case once",
                   landed8 == want8, "%d vs %d" % (len(landed8), len(want8))))
    checks.append(("default-host plan loads every host with a real slice",
                   all(h["wall"] > 0 and h["cases"] > 0 for h in eight)
                   and ratio8 <= BALANCE_WARN,
                   "ratio=%.3f walls=%s" % (
                       ratio8, {h["name"]: round(h["wall"], 1) for h in eight})))

    r_ok, st_ok, _w, e_ok = balance_verdict({"a": 100.0, "b": 100.0})
    r_warn, st_warn, w_warn, e_warn = balance_verdict({"a": 130.0, "b": 100.0})
    r_fail, st_fail, _w2, e_fail = balance_verdict({"a": 153.1, "b": 42.0})
    r_old, st_old, _w3, e_old = balance_verdict({"server208": 172.77,
                                                 "ics160": 10.43})
    checks.append(("balance thresholds kept (1.2 warn / 2.0 fail); 16.56 fails",
                   BALANCE_WARN == 1.2 and BALANCE_FAIL == 2.0
                   and (st_ok, st_warn, st_fail) == ("ok", "warn", "fail")
                   and e_ok is None and e_warn is None
                   and "3.65" in (e_fail or "")
                   and st_old == "fail" and "16.56" in (e_old or ""),
                   "ok=%s warn=%s fail=%s old=%s/%.2f"
                   % (st_ok, st_warn, st_fail, st_old,
                      r_old if r_old is not None else -1)))

    # A linux monolithic member leaves the shared kernel build tree on its
    # config slice; run_monolithic must restore the default config+vmlinux.
    fake_report = base / "mono-restore"
    fake_report.mkdir(parents=True, exist_ok=True)
    calls: list[list[str]] = []
    real_call = subprocess.call
    real_members = list(DEFAULT_MEMBERS)

    def fake_call(cmd, **kwargs):
        calls.append(list(cmd))
        return 0

    try:
        subprocess.call = fake_call
        DEFAULT_MEMBERS[:] = [("linux", "k0", "echo ok")]
        mono_rows, mono_errs = run_monolithic("20261027T000009Z", fake_report)
    finally:
        subprocess.call = real_call
        DEFAULT_MEMBERS[:] = real_members
    restore_cmds = [c[-1] for c in calls if len(c) >= 3
                    and c[0] == "bash" and c[1] == "-lc"]
    checks.append(("linux monolithic member restores default config+vmlinux",
                   not mono_errs and len(mono_rows) == 1
                   and restore_cmds == ["echo ok",
                                        "make linux-defconfig",
                                        "make linux-vmlinux"]
                   and (fake_report / "logs" / "linux-restore.log").is_file(),
                   str(restore_cmds)))

    # --- : cross-host toolchain identity (pure compare path) ---
    tc_base = {"commit": "abc123", "head": "abc123",
               "trees": {rel: "t%d" % i for i, rel in enumerate(CODE_PATHS, 1)},
               "md5": {rel: "m-" + rel for rel in TOOLCHAIN_BINS}}

    def tc_probe(name, md5=None, trees=None, head="abc123", noexec=None):
        return {"name": name, "transport": "ssh", "head": head,
                "trees": dict(trees if trees is not None else tc_base["trees"]),
                "md5": dict(md5 if md5 is not None else tc_base["md5"]),
                "missing": [], "noexec": list(noexec or []),
                "error": None,
                "required": list(TOOLCHAIN_BINS)}

    errs, blk = compare_toolchain([tc_probe("h1"), tc_probe("h2")], tc_base)
    checks.append(("same md5+code trees => hosts consistent, no error",
                   not errs and blk["consistent"] and blk["consistent_hosts"] == 2,
                   "errs=%s consistent=%s" % (errs, blk["consistent_hosts"])))
    bad_md5 = tc_probe("h2", md5={**tc_base["md5"], TOOLCHAIN_BINS[0]: "deadbeef"})
    errs, blk = compare_toolchain([tc_probe("h1"), bad_md5], tc_base)
    checks.append(("qemu md5 mismatch => fail-closed, host named",
                   len(errs) == 1 and errs[0].startswith("h2:")
                   and "qemu-system-dadao" in errs[0]
                   and not blk["consistent"],
                   str(errs)))
    errs, blk = compare_toolchain([tc_probe("h1"), bad_md5], tc_base,
                                  allow_drift=True)
    checks.append(("--allow-host-drift => no error but drift recorded",
                   not errs and blk["allow_drift"] and len(blk["drift"]) == 1
                   and blk["consistent_hosts"] == 1, str(blk["drift"])))
    drift_rel = "Makefile"
    other_tree = tc_probe("h3", trees={**tc_base["trees"],
                                        drift_rel: "tX"})
    errs, blk = compare_toolchain([other_tree], tc_base)
    checks.append(("code tree drift => FAIL even with equal binaries",
                   len(errs) == 1
                   and ("code tree %s" % drift_rel) in errs[0],
                   str(errs)))
    errs, blk = compare_toolchain([tc_probe("h4", head="def456")], tc_base)
    checks.append(("doc-only HEAD divergence recorded, not drift",
                   not errs and blk["consistent"]
                   and not blk["hosts"][0]["head_consistent"],
                   "note=%s" % blk["hosts"][0]["head_note"]))
    no_user = {k: v for k, v in tc_base["md5"].items()
               if k != TOOLCHAIN_BINS[1]}
    errs, _blk = compare_toolchain([tc_probe("h5", md5=no_user)], tc_base)
    checks.append(("missing required binary => FAIL names file and host",
                   len(errs) == 1 and "h5" in errs[0]
                   and TOOLCHAIN_BINS[1] in errs[0], str(errs)))
    errs, _blk = compare_toolchain(
        [tc_probe("h6", noexec=[TOOLCHAIN_BINS[0]])], tc_base)
    checks.append(("non-executable qemu => FAIL (old `test -x` kept)",
                   len(errs) == 1 and "not executable" in errs[0]
                   and TOOLCHAIN_BINS[0] in errs[0], str(errs)))
    # a host that runs no gem5/chipyard job is not asked for those binaries
    reqs = host_requirements([{"host": "h1", "member": "inst:qemu-system"},
                              {"host": "h2", "member": "inst:gem5-fs-atomic"}])
    checks.append(("engine binaries required only where its jobs land",
                   reqs["h1"] == list(TOOLCHAIN_BINS)
                   and GEM5_OPT in reqs["h2"], str(reqs)))

    # --- : read-side mutual exclusion (the entry's own wiring) ---
    gstate = base / "writers"
    held = writer_guard.begin(gstate, ["qemu"], "l3-selftest-fake-writer")
    refused = None
    try:
        writer_guard.ReadGuard(writer_guard.default_reader_paths(),
                               state=gstate, label="l3_run").start()
    except SystemExit as exc:
        refused = exc.code
    finally:
        writer_guard.end(held)
    checks.append(("live writer => L3 read guard refuses rc=75",
                   refused == writer_guard.EXIT_BUSY, "rc=%s" % (refused,)))
    guard = writer_guard.ReadGuard(writer_guard.default_reader_paths(),
                                   state=gstate, label="l3_run").start()
    checks.append(("writer record gone => L3 read guard starts and finishes",
                   guard.finish() is True, "components=%s"
                   % ",".join(guard.components)))
    fake_bin = base / "fake-bin"
    fake_bin.write_bytes(b"v1")
    guard = writer_guard.ReadGuard([str(fake_bin)], state=gstate,
                                  label="l3_run").start()
    fake_bin.write_bytes(b"v2")
    checks.append(("binary replaced mid-batch => guard finish FAIL",
                   guard.finish() is False, "fake-bin v1 -> v2"))

    # --- : toolchain.hosts really lands in meta.json ---
    five = [tc_probe(name) for name in
            ("tao-clab", "ics150", "ics160", "ics170", "ics180")]
    _errs, blk5 = compare_toolchain(five, tc_base)
    rc = run_l3(tests_root, "20261027T000002Z", [("unit", "full", "echo ok")],
                log_dir, allow_overwrite=False, toolchain_hosts=blk5)
    meta_p = tests_root / "l3" / "20261027T000002Z" / "meta.json"
    meta = json.loads(meta_p.read_text()) if meta_p.is_file() else {}
    tc = (meta.get("toolchain") or {})
    hosts_meta = (tc.get("hosts") or {})
    checks.append(("meta.json carries toolchain.hosts for all 5 hosts",
                   rc == 0 and len(hosts_meta.get("hosts") or []) == 5
                   and all(h["consistent"] for h in hosts_meta["hosts"])
                   and hosts_meta.get("consistent") is True,
                   "rc=%d hosts=%d" % (rc, len(hosts_meta.get("hosts") or []))))
    checks.append(("controller toolchain block kept alongside hosts",
                   bool((tc.get("qemu") or {}).get("id"))
                   and bool((tc.get("clang") or {}).get("id")),
                   "qemu=%s" % ((tc.get("qemu") or {}).get("id"))))
    _errs, blk_drift = compare_toolchain([tc_probe("h1"), bad_md5], tc_base,
                                         allow_drift=True)
    run_l3(tests_root, "20261027T000003Z", [("unit", "full", "echo ok")],
           log_dir, allow_overwrite=False, toolchain_hosts=blk_drift)
    meta_p = tests_root / "l3" / "20261027T000003Z" / "meta.json"
    hm = ((json.loads(meta_p.read_text()).get("toolchain") or {})
          .get("hosts") or {})
    checks.append(("overridden drift is recorded in meta (allow_drift+drift)",
                   hm.get("allow_drift") is True and bool(hm.get("drift"))
                   and hm.get("consistent") is False
                   and len(hm.get("drift") or []) == 1,
                   "allow=%s drift=%d" % (hm.get("allow_drift"),
                                          len(hm.get("drift") or []))))

    # --- aggregate: missing shard / non-zero rc / leaks / duplicate case ---
    agg_hosts = parse_hosts("h1:local@4")
    agg_cells = {("inst", "qemu", "system"): {"applies": True,
                                              "ids": ["c1", "c2"]}}
    agg_job = {"job_id": "j1", "member": "inst:qemu-system", "host": "h1",
               "case_ids": ["c1", "c2"], "commands": []}
    active = {("inst", "qemu-system")}

    def agg_rec(**overrides):
        rec = {"job_id": "j1", "member": "inst:qemu-system", "host": "h1",
               "case_ids": ["c1", "c2"], "rc": 0, "leaks": [],
               "wall_s": 0.1, "log": "",
               "cases": [{"id": "c1", "ok": True},
                         {"id": "c2", "ok": True}]}
        rec.update(overrides)
        return rec

    rows, errs, _ = aggregate(agg_cells, [agg_job], {"h1": [agg_rec()]},
                              agg_hosts, active_members=active)
    checks.append(("aggregate green shard => rc=0 no errors",
                   not errs and len(rows) == 1 and rows[0]["rc"] == 0,
                   "errs=%s rc=%s" % (errs, rows[0]["rc"] if rows else "-")))
    rows, errs, _ = aggregate(agg_cells, [agg_job],
                              {"h1": [agg_rec(rc=1)]},
                              agg_hosts, active_members=active)
    checks.append(("aggregate non-zero worker rc => FAIL",
                   bool(errs) and rows and rows[0]["rc"] == 1
                   and any("rc=1" in e for e in errs),
                   "errs=%s" % errs))
    rows, errs, _ = aggregate(agg_cells, [agg_job],
                              {"h1": [agg_rec(leaks=[4321])]},
                              agg_hosts, active_members=active)
    checks.append(("aggregate leaked pid => FAIL",
                   bool(errs) and rows and rows[0]["rc"] == 1
                   and any("leak" in e for e in errs), "errs=%s" % errs))
    job2 = dict(agg_job, job_id="j2", case_ids=["c3"])
    rows, errs, _ = aggregate(agg_cells, [agg_job, job2],
                              {"h1": [agg_rec()]},
                              agg_hosts, active_members=active)
    checks.append(("aggregate missing shard result => FAIL",
                   bool(errs) and rows and rows[0]["rc"] == 1
                   and any("missing shard" in e for e in errs),
                   "errs=%s" % errs))
    rows, errs, _ = aggregate(
        agg_cells, [agg_job],
        {"h1": [agg_rec(cases=[{"id": "c1", "ok": True},
                              {"id": "c1", "ok": True},
                              {"id": "c2", "ok": True}])]},
        agg_hosts, active_members=active)
    checks.append(("aggregate duplicate case => FAIL",
                   bool(errs) and rows and rows[0]["rc"] == 1
                   and any("duplicate case" in e for e in errs),
                   "errs=%s" % errs))

    # --- _kill_group: local worker timeout must clear its setsid children ---
    kill_driver = base / "kill-driver.py"
    kill_pid = base / "kill-child.pid"
    kill_driver.write_text(
        "import subprocess, sys, time\n"
        "child = subprocess.Popen(['sleep', '300'], start_new_session=True)\n"
        "open(sys.argv[1], 'w').write(str(child.pid))\n"
        "time.sleep(300)\n", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, str(kill_driver), str(kill_pid)],
        start_new_session=True)
    child_pid = 0
    deadline = time.time() + 3
    while time.time() < deadline:
        if kill_pid.is_file() and kill_pid.read_text().strip():
            try:
                child_pid = int(kill_pid.read_text().strip())
                break
            except ValueError:
                pass
        time.sleep(0.05)
    survivors = _kill_group(proc)
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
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
    checks.append(("_kill_group clears worker's setsid grandchild",
                   child_pid > 0 and not alive and survivors == [],
                   "child=%s alive=%s survivors=%s"
                   % (child_pid, alive, survivors)))

    fails = sum(0 if ok else 1 for _, ok, _ in checks)
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} ({detail})")
    print(f"l3_run --self-test: {'PASS' if fails == 0 else 'FAIL'} "
          f"({len(checks) - fails}/{len(checks)})")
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
    ap.add_argument("--cost-model", default=None,
                    help="cost model yaml (default: tdd/data/cost-model.yaml)")
    ap.add_argument("--case-costs", default=None,
                    help="per-case measured wall yaml (default: "
                         "tdd/data/cost-model-cases.node.yaml when present, "
                         "else tdd/data/cost-model-cases.yaml)")
    ap.add_argument("--measure", default=None, help="per-case measurement JSON")
    ap.add_argument("--jobs", type=int, default=0,
                    help="per-host runner jobs (0 = host weight, i.e. cores*3/4)")
    ap.add_argument("--budget-s", type=int, default=1800)
    ap.add_argument("--no-case-shard", action="store_true",
                    help="injection: assign whole members to one host")
    ap.add_argument("--allow-nonmaster", action="store_true")
    ap.add_argument("--allow-host-drift", action="store_true",
                    help="run even though a host's toolchain md5/code tree "
                         "differs from the controller baseline; the override "
                         "and every drift item are recorded in meta.json and "
                         "run.log" )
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
        cost = sampling.load_cost_model(args.cost_model)
        cells = build_cells(seed, None, cost)
        for key, cell in sorted(cells.items()):
            print("  %-24s applies=%s deferred=%s n=%d"
                  % ("%s.%s.%s" % key, cell.get("applies"),
                     bool(cell.get("deferred")), cell["sampled"]))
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
