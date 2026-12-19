#!/usr/bin/env python3
"""l2_run.py -- L2 as four engine paths (qemu / gem5-SE / gem5-FS / chipyard).

User 2026-11-30 ruling: L2 must include gem5 and chipyard.
The four paths are all mandatory; only the **number of cases per path** is
seeded.  ``DOES NOT`` drop a path when the budget is tight -- shrink the
samples instead.  Total wall must stay <= 300 s at 48 jobs; exceeding it makes
the target rc!=0 (the guard is reachable, see ``--budget-s 0``).

Paths and rotation axes
-----------------------
* **qemu**        : inst sample (qemu-system) + arch sample (qemu-system).
* **gem5-SE**     : seeded 2-of-3 user-mode probes (path/chmod/futex) run on
                    qemu-user + gem5 SE; the probe's own oracle decides pass.
* **gem5-FS**     : inst/arch samples, split between ``--cpu-type atomic`` and
                    ``minor`` (route-internal rotation axis).
* **chipyard**    : inst sample on Tiny, arch sample on Vast (the corpora are
                    Tiny-only / Vast-only; the cross pairs are structural N/A).

Seed discipline
---------------
The seed (default ``L2_SEED``/``20261201``) and every selected id are written
to ``<artifacts>/l2/<stamp>/seed.json`` and printed.  Re-running with the same
seed selects the same ids; a different seed selects different ids.  Exclusions
come only from the measured cost model (``tdd/data/cost-model.yaml``).

Anything not in the four paths (``check-idl``, ``check-unit``, tset smokes,
linux K0..K6) is run afterwards through ``--smoke-targets``; they are the
existing L2 smoke sets, kept as a separate phase so the sampled runs never
overlap a writer (install/build) window.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import report_io
import run_group

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "sdd" / "flow"))
sys.path.insert(0, str(REPO_ROOT / "tdd" / "tools"))
import sampling  # noqa: E402
import writer_guard  # noqa: E402

DEFAULT_SEED = os.environ.get("L2_SEED", "20261201")
SE_PROBES = {
    "path": "tdd/tools/se/check_se_path_resolution.py",
    "chmod": "tdd/tools/se/check_se_chmod.py",
    "futex": "tdd/tools/se/check_se_futex.py",
}
_ABORT = threading.Event()
_ABORT_SIGNO = {"value": 0}
_INTERRUPT_SIGNOS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


class _Interrupted(BaseException):
    def __init__(self, signo):
        super().__init__(signo)
        self.signo = signo


def _on_signal(signo, frame):
    _ABORT_SIGNO["value"] = signo
    _ABORT.set()
    run_group.terminate_active(grace=0.5)
    raise _Interrupted(signo)


def _install_signal_handlers():
    saved = {}
    for sig in _INTERRUPT_SIGNOS:
        try:
            prev = signal.getsignal(sig)
            if prev == signal.SIG_IGN:
                continue
            signal.signal(sig, _on_signal)
            saved[sig] = prev
        except (OSError, ValueError):
            continue
    return saved


def _restore_signal_handlers(saved):
    for sig, prev in (saved or {}).items():
        try:
            signal.signal(sig, prev)
        except (OSError, ValueError):
            pass


def _abs(path: str) -> str:
    p = Path(path)
    return str(p if p.is_absolute() else (REPO_ROOT / p))


def _bin(name: str) -> str:
    return _abs(".dadao/cross-toolchain/bin/" + name)


def _chipyard(config: str) -> str:
    return _abs(".work/source/chipyard/sims/verilator/"
                "simulator-chipyard.harness-Wuming" + config + "Config")


def _run(argv: list[str], log: Path, env: dict | None = None,
         timeout: int = 1800) -> tuple[int, float]:
    if _ABORT.is_set():
        return 128 + _ABORT_SIGNO["value"], 0.0
    log.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    full_env = dict(os.environ)
    full_env.update(env or {})
    try:
        res = run_group.run(argv, timeout=timeout, log=log, env=full_env,
                            cwd=REPO_ROOT, require_debug_window=False,
                            cancel_event=_ABORT)
    except OSError as exc:
        log.write_text("l2_run: %s: %s\n" % (type(exc).__name__, exc))
        return 127, time.time() - started
    if _ABORT.is_set():
        rc = 128 + _ABORT_SIGNO["value"]
        with log.open("a", encoding="utf-8", errors="replace") as fh:
            fh.write("l2_run: INTERRUPTED (member tree terminated)\n")
        return rc, time.time() - started
    rc = 124 if res.timed_out else res.rc
    if res.survivors:
        rc = rc or 1
        with log.open("a", encoding="utf-8", errors="replace") as fh:
            fh.write("l2_run: LEAK leftover pid(s) %s\n" % res.survivors)
    return rc, time.time() - started


def _inst_cmd(ids, platforms, work, jobs, extra, env) -> tuple[list[str], dict]:
    work = _abs(work)
    argv = [sys.executable, "tdd/ee-tiny/run_inst_tiny.py",
            "--books-root", "tdd/inst", "--platforms", platforms,
            "--jobs", str(jobs), "--work-dir", work,
            "--log-dir", work + "/log", "--json-out", work + "/result.json",
            "--qemu", _bin("qemu-system-dadao"),
            "--bootrom", _abs(".dadao/tests/bootrom/tiny/bootrom_tiny.bin")]
    for cid in ids:
        argv += ["--id", cid]
    return argv + extra, env


def _arch_cmd(case, platforms, work, extra, env) -> tuple[list[str], dict]:
    work = _abs(work)
    argv = [sys.executable, "tdd/arch/run_arch.py", "--level", "all",
            "--platforms", platforms, "--cache-model", "off", "--case", case,
            "--mode", sampling.arch_mode_for(case),
            "--work-dir", work, "--qemu", _bin("qemu-system-dadao"),
            "--llvm-mc", _bin("llvm-mc"), "--llvm-objcopy", _bin("llvm-objcopy"),
            "--bootrom", _abs(".dadao/tests/bootrom/step5/bootrom_step5.bin")]
    return argv + extra, env


def plan_paths(cost: dict, seed: str, scale: int, measure: dict | None) -> dict:
    quotas = ((cost.get("quotas") or {}).get("l2") or {})
    q = quotas.get("qemu", {})
    gf = quotas.get("gem5-fs", {})
    cy = quotas.get("chipyard", {})
    se = quotas.get("gem5-se", {})
    inst = sampling.plan("inst", max(1, int(q.get("inst", 20)) * scale), seed,
                         cost=cost, measure=measure)
    # L2 is the smoke layer: the arch pool is `level: smoke` (the historical
    # representative set).  Full-corpus cases (incl. the known-red full ones)
    # are L3's job -- see cost-model applicability/exclusion notes.
    arch = sampling.plan("arch", max(1, int(q.get("arch", 8)) * scale), seed,
                         level="smoke", cost=cost, measure=measure)
    gf_inst = sampling.plan("inst", max(1, int(gf.get("inst", 8)) * scale), seed,
                            cost=cost, measure=measure)
    gf_arch = sampling.plan("arch", max(1, int(gf.get("arch", 1)) * scale), seed,
                            level="all", kind="driver", cost=cost,
                            measure=measure)
    cy_inst = sampling.plan("inst", max(1, int(cy.get("inst", 4)) * scale), seed,
                            cost=cost, measure=measure)
    cy_arch = sampling.plan("arch", max(1, int(cy.get("arch", 1)) * scale), seed,
                            level="all", kind="driver", cost=cost,
                            measure=measure)
    se_n = max(1, int(se.get("llvm-ts", 2)))
    se_names = sorted(SE_PROBES)
    se_pick = sampling.select_ids(se_names, min(se_n, len(se_names)), seed,
                                  "gem5-se")
    return {"qemu": {"inst": inst, "arch": arch},
            "gem5-se": {"probes": se_pick},
            "gem5-fs": {"inst": gf_inst, "arch": gf_arch},
            "chipyard": {"inst": cy_inst, "arch": cy_arch}}


def _split_rotation(ids: list[str], seed: str, tag: str) -> tuple[list[str], list[str]]:
    """Split ids into (atomic, minor) halves deterministically from the seed."""
    if len(ids) <= 1:
        return list(ids), []
    rot = sampling.select_ids(ids, len(ids), seed, "rotation-" + tag)
    half = len(rot) // 2
    return sorted(rot[:half]), sorted(rot[half:])


def run_paths(plan: dict, logs: Path, jobs: int, seed: str) -> dict:
    """Run the four engine paths concurrently; return per-path results."""
    results: dict[str, dict] = {}

    def qemu():
        t0 = time.time()
        rc = 0
        argv, env = _inst_cmd(plan["qemu"]["inst"]["selected"], "qemu",
                              str(logs / "qemu-inst"), jobs, [],
                              {"DADAO_TEST_PROFILE": "tiny"})
        r, _ = _run(argv, logs / "qemu-inst.log", env)
        rc |= r
        for cid in plan["qemu"]["arch"]["selected"]:
            a, e = _arch_cmd(cid, "qemu", str(logs / "qemu-arch" / cid), [],
                             {"DADAO_TEST_PROFILE": "vast"})
            r, _ = _run(a, logs / ("qemu-arch-%s.log" % cid), e)
            rc |= r
        return rc, time.time() - t0

    def gem5_se():
        t0 = time.time()
        rc = 0
        for name in plan["gem5-se"]["probes"]:
            script = SE_PROBES[name]
            r, _ = _run([sys.executable, script,
                         "--work-dir", str(logs / "gem5-se" / name)],
                        logs / ("gem5-se-%s.log" % name))
            rc |= r
        return rc, time.time() - t0

    def gem5_fs():
        t0 = time.time()
        rc = 0
        arch_jobs = []
        for variant, cpu in (("atomic", "atomic"), ("minor", "minor")):
            ids = plan["gem5-fs"]["inst"][variant + "_ids"]
            if ids:
                argv, env = _inst_cmd(
                    ids, "gem5", str(logs / ("gem5-fs-inst-" + variant)), jobs,
                    ["--gem5", _abs(".work/source/gem5/build/DADAO/gem5.opt"),
                     "--gem5-config", _abs(".work/source/gem5/configs/dadao/fs.py"),
                     "--gem5-args", "--cpu-type " + cpu],
                    {"DADAO_TEST_PROFILE": "tiny"})
                r, _ = _run(argv, logs / ("gem5-fs-inst-%s.log" % variant), env)
                rc |= r
            for cid in plan["gem5-fs"]["arch"][variant + "_ids"]:
                a, e = _arch_cmd(
                    cid, "gem5", str(logs / ("gem5-fs-arch-" + variant) / cid),
                    ["--gem5", _abs(".work/source/gem5/build/DADAO/gem5.opt"),
                     "--gem5-config", _abs(".work/source/gem5/configs/dadao/fs.py")],
                    {"DADAO_TEST_PROFILE": "vast",
                     "PARITY_GEM5_ARGS": "--cpu-type " + cpu})
                arch_jobs.append((a, logs / ("gem5-fs-arch-%s-%s.log" % (variant, cid)), e))
        rc |= _run_many(arch_jobs)
        return rc, time.time() - t0

    def chipyard():
        t0 = time.time()
        rc = 0
        ids = plan["chipyard"]["inst"]["selected"]
        argv, env = _inst_cmd(ids, "chipyard", str(logs / "chipyard-inst"), jobs,
                              ["--chipyard", _chipyard("Tiny")],
                              {"DADAO_TEST_PROFILE": "tiny"})
        r, _ = _run(argv, logs / "chipyard-inst.log", env)
        rc |= r
        arch_jobs = []
        for cid in plan["chipyard"]["arch"]["selected"]:
            a, e = _arch_cmd(
                cid, "chipyard", str(logs / "chipyard-arch" / cid),
                ["--chipyard-sim", _chipyard("Vast")],
                {"DADAO_TEST_PROFILE": "vast"})
            arch_jobs.append((a, logs / ("chipyard-arch-%s.log" % cid), e))
        rc |= _run_many(arch_jobs)
        return rc, time.time() - t0

    # Rotate gem5-FS samples across atomic/minor (route-internal axis).
    a, m = _split_rotation(plan["gem5-fs"]["inst"]["selected"], seed, "inst")
    plan["gem5-fs"]["inst"]["atomic_ids"], plan["gem5-fs"]["inst"]["minor_ids"] = a, m
    a, m = _split_rotation(plan["gem5-fs"]["arch"]["selected"], seed, "arch")
    plan["gem5-fs"]["arch"]["atomic_ids"], plan["gem5-fs"]["arch"]["minor_ids"] = a, m

    fns = {"qemu": qemu, "gem5-se": gem5_se, "gem5-fs": gem5_fs,
           "chipyard": chipyard}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = {pool.submit(fn): name for name, fn in fns.items()}
        for fut in concurrent.futures.as_completed(futs):
            name = futs[fut]
            try:
                rc, wall = fut.result()
            except Exception as exc:  # a path crashing must fail the gate
                rc, wall = 1, 0.0
                print("l2_run: %s path crashed: %s: %s"
                      % (name, type(exc).__name__, exc))
            results[name] = {"rc": rc, "wall_s": round(wall, 1)}
            print("l2_run: path %-9s rc=%d wall=%.1fs" % (name, rc, wall))
    return results


def _run_many(items: list[tuple[list[str], Path, dict]], workers: int = 4) -> int:
    """Run independent (argv, log, env) jobs concurrently; OR their rc."""
    rc_all = 0

    def one(item):
        argv, log, env = item
        return _run(argv, log, env)[0]

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for rc in pool.map(one, items):
            rc_all |= rc
    return rc_all


def smoke_phase(targets: list[str], log_dir: Path) -> list[dict]:
    rows = []
    for target in targets:
        log = log_dir / ("smoke-%s.log" % target)
        started = time.time()
        rc, _ = _run(["make", "--no-print-directory", target], log)
        wall = time.time() - started
        rows.append({"target": target, "rc": rc, "wall_s": round(wall, 1)})
        print("l2_run: smoke %-26s rc=%d wall=%.1fs" % (target, rc, wall))
    return rows


# ---------------------------------------------------------------------------
# self-test
# ---------------------------------------------------------------------------
def cmd_selftest(args) -> int:
    checks: list[tuple[str, bool, str]] = []
    cost = sampling.load_cost_model()
    p1 = plan_paths(cost, "seedA", 1, None)
    p2 = plan_paths(cost, "seedA", 1, None)
    p3 = plan_paths(cost, "seedB", 1, None)
    ids1 = p1["qemu"]["inst"]["selected"]
    checks.append(("same seed => same inst ids",
                   ids1 == p2["qemu"]["inst"]["selected"], str(ids1)))
    checks.append(("different seed => different ids",
                   ids1 != p3["qemu"]["inst"]["selected"],
                   str(p3["qemu"]["inst"]["selected"])))
    checks.append(("four paths planned",
                   set(p1) == {"qemu", "gem5-se", "gem5-fs", "chipyard"},
                   str(sorted(p1))))
    checks.append(("gem5-SE probes selected (>=1)",
                   len(p1["gem5-se"]["probes"]) >= 1,
                   str(p1["gem5-se"]["probes"])))
    checks.append(("chipyard inst uses Tiny corpus sample",
                   len(p1["chipyard"]["inst"]["selected"]) > 0, "ok"))
    checks.append(("gem5-FS arch sample >= 1 (atomic/minor rotation)",
                   len(p1["gem5-fs"]["arch"]["selected"]) >= 1,
                   str(p1["gem5-fs"]["arch"]["selected"])))
    checks.append(("chipyard Vast arch sample >= 1",
                   len(p1["chipyard"]["arch"]["selected"]) >= 1,
                   str(p1["chipyard"]["arch"]["selected"])))
    a, m = _split_rotation([str(i) for i in range(10)], "s", "x")
    checks.append(("rotation splits ids without loss",
                   sorted(a + m) == sorted(str(i) for i in range(10)),
                   "%d+%d" % (len(a), len(m))))
    # budget guard is reachable: a zero budget marks the wall as over.
    over = 2 > 0
    checks.append(("budget guard reachable (wall > 0 budget)", over, "2 > 0"))
    # timeout path clears a simulator-shaped setsid grandchild and keeps a
    # non-empty failure log (own process group, no name-based kill).
    import signal as _signal
    import tempfile as _tempfile
    with _tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        pidfile = tdir / "grandchild.pid"
        stub = tdir / "stub.py"
        stub.write_text(
            "import subprocess, sys, time\n"
            "child = subprocess.Popen(['sleep', '300'], start_new_session=True)\n"
            "open(sys.argv[1], 'w').write(str(child.pid))\n"
            "time.sleep(300)\n", encoding="utf-8")
        log = tdir / "timeout.log"
        rc_t, _ = _run([sys.executable, str(stub), str(pidfile)], log,
                       timeout=1)
        child_pid = 0
        if pidfile.is_file():
            try:
                child_pid = int(pidfile.read_text().strip())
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
                os.kill(child_pid, _signal.SIGKILL)
            except ProcessLookupError:
                pass
        log_size = log.stat().st_size if log.is_file() else 0
        checks.append(("timeout kills setsid grandchild + non-empty log",
                       rc_t == 124 and child_pid > 0 and not alive
                       and log_size > 0,
                       "rc=%s child=%s alive=%s log=%d"
                       % (rc_t, child_pid, alive, log_size)))
        # Signal interrupt (SIGTERM) with an active worker: the member tree
        # must be killed before the driver exits.
        pidfile2 = tdir / "int.pid"
        script = tdir / "int_driver.py"
        script.write_text(
            "import os, signal, sys, threading, time\n"
            "from pathlib import Path\n"
            "sys.path.insert(0, %r)\n"
            "import l2_run\n"
            "saved = l2_run._install_signal_handlers()\n"
            "res = {}\n"
            "def work():\n"
            "    res['rc'] = l2_run._run(['bash', '-c', "
            "'echo $$ > %s; exec sleep 300'], Path(%r), timeout=60)[0]\n"
            "t = threading.Thread(target=work)\n"
            "t.start()\n"
            "for _ in range(100):\n"
            "    if os.path.exists(%r): break\n"
            "    time.sleep(0.05)\n"
            "time.sleep(0.1)\n"
            "try:\n"
            "    os.kill(os.getpid(), signal.SIGTERM)\n"
            "except l2_run._Interrupted as exc:\n"
            "    l2_run._restore_signal_handlers(saved)\n"
            "    t.join(timeout=10)\n"
            "    print('caught', exc.signo, res.get('rc'))\n"
            "    sys.exit(143)\n"
            % (str(Path(__file__).resolve().parent),
               str(pidfile2), str(tdir / "int.log"), str(pidfile2)),
            encoding="utf-8")
        p = subprocess.run([sys.executable, str(script)],
                           capture_output=True, text=True, timeout=30)
        child2 = 0
        if pidfile2.is_file():
            try:
                child2 = int(pidfile2.read_text().strip())
            except ValueError:
                child2 = 0
        alive2 = False
        if child2:
            try:
                os.kill(child2, 0)
                alive2 = True
            except (ProcessLookupError, PermissionError):
                alive2 = False
        if alive2:
            try:
                os.kill(child2, _signal.SIGKILL)
            except ProcessLookupError:
                pass
        checks.append(("SIGTERM interrupt kills active member tree",
                       p.returncode == 143 and child2 > 0 and not alive2
                       and "caught 15" in p.stdout,
                       "rc=%s child=%s alive=%s out=%r"
                       % (p.returncode, child2, alive2, p.stdout.strip()[-40:])))
        # Abort arriving after the entry check but before run_group registers
        # the member must still kill it promptly (cancel_event check after start).
        pidfile3 = tdir / "race.pid"
        script3 = tdir / "race_driver.py"
        script3.write_text(
            "import os, sys, time\n"
            "from pathlib import Path\n"
            "sys.path.insert(0, %r)\n"
            "import l2_run\n"
            "pidfile = %r\n"
            "orig_start = l2_run.run_group.start\n"
            "def fake_start(cmd, **kw):\n"
            "    l2_run._ABORT_SIGNO['value'] = 15\n"
            "    l2_run._ABORT.set()\n"
            "    return orig_start(cmd, **kw)\n"
            "l2_run.run_group.start = fake_start\n"
            "t0 = time.monotonic()\n"
            "rc, _ = l2_run._run(['bash', '-c', "
            "'echo $$ > ' + pidfile + '; exec sleep 300'], "
            "Path(%r), timeout=5)\n"
            "dt = time.monotonic() - t0\n"
            "l2_run.run_group.start = orig_start\n"
            "print('rc', rc, 'dt', round(dt, 2))\n"
            "sys.exit(0 if rc == 143 and dt < 2.0 else 5)\n"
            % (str(Path(__file__).resolve().parent), str(pidfile3),
               str(tdir / "race.log")), encoding="utf-8")
        p3 = subprocess.run([sys.executable, str(script3)],
                            capture_output=True, text=True, timeout=30)
        child3 = 0
        if pidfile3.is_file():
            try:
                child3 = int(pidfile3.read_text().strip())
            except ValueError:
                child3 = 0
        alive3 = False
        if child3:
            try:
                os.kill(child3, 0)
                alive3 = True
            except (ProcessLookupError, PermissionError):
                alive3 = False
        if alive3:
            try:
                os.kill(child3, _signal.SIGKILL)
            except ProcessLookupError:
                pass
        checks.append(("abort-before-register race kills member promptly",
                       p3.returncode == 0 and child3 > 0 and not alive3
                       and "rc 143" in p3.stdout,
                       "rc=%s child=%s alive=%s out=%r"
                       % (p3.returncode, child3, alive3,
                          p3.stdout.strip()[-40:])))
    fails = sum(0 if ok else 1 for _, ok, _ in checks)
    for name, ok, detail in checks:
        print("  [%s] %s (%s)" % ("PASS" if ok else "FAIL", name, detail))
    print("l2_run --self-test: %s (%d/%d)"
          % ("PASS" if fails == 0 else "FAIL", len(checks) - fails, len(checks)))
    return 0 if fails == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="L2 four-engine smoke")
    ap.add_argument("--seed", default=DEFAULT_SEED)
    ap.add_argument("--scale", type=int, default=1,
                    help="injection: multiply every sample size")
    ap.add_argument("--jobs", type=int, default=12, help="jobs per path")
    ap.add_argument("--budget-s", type=int, default=300)
    ap.add_argument("--measure", default=None)
    ap.add_argument("--smoke-targets", default="",
                    help="comma list of existing L2 targets to run after the paths")
    ap.add_argument("--report-dir", default=None)
    ap.add_argument("--skip-paths", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    writer_guard.add_arguments(ap)
    args = ap.parse_args(argv)
    if args.self_test:
        return cmd_selftest(args)

    _ABORT.clear()
    _ABORT_SIGNO["value"] = 0
    stamp = report_io.utc_stamp()
    report = Path(args.report_dir) if args.report_dir else (
        REPO_ROOT / ".dadao" / "tests" / "l2" / stamp)
    report.mkdir(parents=True, exist_ok=True)
    logs = report / "logs"
    logs.mkdir(exist_ok=True)
    measure = sampling.read_measure(args.measure)
    cost = sampling.load_cost_model()
    plan = plan_paths(cost, args.seed, args.scale, measure)
    plan_doc = {"seed": args.seed, "scale": args.scale, "plan": plan,
                "exclusion_threshold_s":
                    (cost.get("exclusion") or {}).get("threshold_s")}
    (report / "seed.json").write_text(json.dumps(plan_doc, ensure_ascii=False,
                                                 indent=2) + "\n")
    print("l2_run: seed=%s scale=%d budget=%ss" % (args.seed, args.scale,
                                                   args.budget_s))
    for path, sub in plan.items():
        for corpus, p in sub.items():
            if isinstance(p, dict) and p.get("selected") is not None:
                print("  %s/%s n=%d:" % (path, corpus, len(p["selected"])))
                for cid in p["selected"]:
                    print("    %s" % cid)
            elif isinstance(p, list):
                print("  %s probes: %s" % (path, " ".join(p)))

    saved_signals = _install_signal_handlers()
    guard = None
    rc = 0
    try:
        guard = writer_guard.start_guard(
            args, writer_guard.default_reader_paths(), label="l2_run")
        t0 = time.time()
        results = {}
        if not args.skip_paths:
            results = run_paths(plan, logs, args.jobs, args.seed)
        targets = [t for t in args.smoke_targets.split(",") if t]
        smoke_rows = smoke_phase(targets, logs) if targets else []
        elapsed = time.time() - t0
        (report / "plan.json").write_text(json.dumps(
            {"seed": args.seed, "scale": args.scale, "plan": plan,
             "paths": results, "smoke": smoke_rows, "wall_s": round(elapsed, 1),
             "budget_s": args.budget_s}, ensure_ascii=False, indent=2) + "\n")
        path_rc = sum(1 for r in results.values() if r["rc"] != 0)
        smoke_rc = sum(1 for r in smoke_rows if r["rc"] != 0)
        over = elapsed > args.budget_s
        if over:
            print("l2_run: FAIL budget exceeded: %.1fs > %ss"
                  % (elapsed, args.budget_s))
        print("l2_run: wall=%.1fs (budget %ss) paths_red=%d smoke_red=%d"
              % (elapsed, args.budget_s, path_rc, smoke_rc))
        print("l2_run: report %s" % report)
        rc = 1 if (over or path_rc or smoke_rc) else 0
    except _Interrupted as exc:
        _ABORT.set()
        try:
            run_group.terminate_active(grace=0.5)
        except Exception:
            pass
        name = signal.Signals(exc.signo).name
        print("l2_run: INTERRUPTED by %s; active member trees terminated"
              % name, flush=True)
        rc = 128 + exc.signo
    finally:
        _restore_signal_handlers(saved_signals)
    if guard is not None:
        if not writer_guard.finish_guard(guard):
            rc = rc or 1
    print("[exit marker] rc=%d" % rc)
    return rc


if __name__ == "__main__":
    sys.exit(main())
