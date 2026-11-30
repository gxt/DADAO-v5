#!/usr/bin/env python3
"""s1_measure.py -- S1 measurement: single-case wall per (corpus, engine, model).

The cost table that drives L2/L3 quotas lives in
``tests/data/cost-model.yaml``.  This driver re-measures a seeded sample of
each **applicable** cell and writes a measure JSON used for two things:

* validating the medians in the cost model (report min/median/max + ratio vs
  the model value);
* deriving the long-case exclusion list: ``sampling.measured_exclusions`` keeps
  only cases whose measured wall exceeds ``exclusion.threshold_s``, so nothing
  is hand-written.

Non-applicable cells are not run; their structural reason comes from the model
and is printed for the record.
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "testcases"))
import sampling  # noqa: E402

def _abs(path: str) -> str:
    return str(REPO_ROOT / path)


BIN = _abs(".dadao/cross-toolchain/bin/")
CHIPYARD = _abs(".work/source/chipyard/sims/verilator/"
                "simulator-chipyard.harness-Wuming%sConfig")
APPLICABLE = [
    ("inst", "qemu", "system"),
    ("inst", "gem5", "fs-atomic"),
    ("inst", "gem5", "fs-timing"),
    ("inst", "chipyard", "tiny"),
    ("arch", "qemu", "system"),
    ("arch", "gem5", "fs-atomic"),
    ("arch", "gem5", "fs-timing"),
    ("arch", "chipyard", "vast"),
]
SE_PROBES = {
    "path": "tools/testcases/se/check_se_path_resolution.py",
    "chmod": "tools/testcases/se/check_se_chmod.py",
    "futex": "tools/testcases/se/check_se_futex.py",
}


def inst_case(cid, engine, variant, work):
    work = _abs(work) if not work.startswith("/") else work
    argv = [sys.executable, "tests/ee-tiny/run_inst_tiny.py",
            "--books-root", "tests/inst", "--id", cid, "--jobs", "1",
            "--work-dir", work, "--log-dir", work + "/log",
            "--json-out", work + "/result.json",
            "--qemu", BIN + "qemu-system-dadao",
            "--bootrom", _abs(".dadao/tests/bootrom/tiny/bootrom_tiny.bin")]
    if engine == "qemu":
        argv += ["--platforms", "qemu"]
    elif engine == "gem5":
        cpu = "atomic" if variant == "fs-atomic" else "timing"
        argv += ["--platforms", "gem5",
                 "--gem5", _abs(".work/source/gem5/build/DADAO/gem5.opt"),
                 "--gem5-config", _abs(".work/source/gem5/configs/dadao/fs.py"),
                 "--gem5-args", "--cpu-type " + cpu]
    else:
        argv += ["--platforms", "chipyard", "--chipyard", CHIPYARD % "Tiny"]
    return argv


def arch_case(cid, engine, variant, work):
    work = _abs(work) if not work.startswith("/") else work
    argv = [sys.executable, "tests/arch/run_arch.py", "--level", "all",
            "--case", cid, "--mode", sampling.arch_mode_for(cid),
            "--work-dir", work,
            "--qemu", BIN + "qemu-system-dadao",
            "--llvm-mc", BIN + "llvm-mc",
            "--llvm-objcopy", BIN + "llvm-objcopy",
            "--bootrom", _abs(".dadao/tests/bootrom/step5/bootrom_step5.bin")]
    if engine == "qemu":
        argv += ["--platforms", "qemu", "--cache-model", "off"]
    elif engine == "gem5":
        cpu = "atomic" if variant == "fs-atomic" else "timing"
        argv += ["--platforms", "gem5",
                 "--gem5", _abs(".work/source/gem5/build/DADAO/gem5.opt"),
                 "--gem5-config", _abs(".work/source/gem5/configs/dadao/fs.py")]
    else:
        argv += ["--platforms", "chipyard",
                 "--chipyard-sim", CHIPYARD % "Vast"]
    return argv, ({} if engine != "gem5" else {"PARITY_GEM5_ARGS": "--cpu-type " + variant.split("-")[1]})


def run(argv, work, env=None):
    import os
    Path(work).mkdir(parents=True, exist_ok=True)
    log = Path(work) / "measure.log"
    e = dict(os.environ)
    e.update(env or {})
    e["DADAO_TEST_PROFILE"] = "tiny" if "inst/" in " ".join(argv) else "vast"
    t0 = time.time()
    try:
        with log.open("w") as fh:
            rc = subprocess.call(argv, cwd=REPO_ROOT, env=e,
                                 stdin=subprocess.DEVNULL, stdout=fh,
                                 stderr=subprocess.STDOUT, timeout=600)
    except subprocess.TimeoutExpired:
        rc = 124
    return rc, round(time.time() - t0, 2)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="S1 cost measurement")
    ap.add_argument("--seed", default="20261201")
    ap.add_argument("--samples", type=int, default=2, help="cases per cell")
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--work-dir", default=".work/s1-measure")
    args = ap.parse_args(argv)
    cost = sampling.load_cost_model()
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = {"schema": "cost-measure/1", "stamp": stamp, "seed": args.seed,
           "samples": args.samples, "host": "tao-clab", "jobs": 1,
           "cells": {}, "per_case": {"wall_s": {}}}
    for corpus, engine, variant in APPLICABLE:
        p = sampling.plan(corpus, args.samples, args.seed, level="all", cost=cost)
        walls = []
        for cid in p["selected"]:
            work = str(Path(args.work_dir) / ("%s-%s-%s" % (corpus, engine, variant)) / cid)
            if corpus == "inst":
                rc, wall = run(inst_case(cid, engine, variant, work), work,
                               {"DADAO_TEST_PROFILE": "tiny"})
            else:
                a, env = arch_case(cid, engine, variant, work)
                rc, wall = run(a, work, env)
            walls.append(wall)
            key = cid
            prev = out["per_case"]["wall_s"].get(key)
            out["per_case"]["wall_s"][key] = max(wall, prev or 0.0)
            print("%-28s %-26s rc=%-3d wall=%6.2fs" % (
                "%s/%s/%s" % (corpus, engine, variant), cid, rc, wall))
        model = (((cost.get("per_case_s") or {}).get(corpus) or {})
                 .get(engine) or {}).get(variant)
        out["cells"]["%s.%s.%s" % (corpus, engine, variant)] = {
            "model_s": model,
            "min_s": min(walls) if walls else None,
            "median_s": statistics.median(walls) if walls else None,
            "max_s": max(walls) if walls else None,
            "cases": p["selected"],
        }
    Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    # A case is excluded only if its measured wall crosses the model threshold.
    ex = sampling.measured_exclusions(cost, out)
    print("measured exclusions (> %.0fs): %s"
          % (float((cost.get("exclusion") or {}).get("threshold_s", 0) or 0),
             " ".join(ex) if ex else "(none)"))
    print("s1_measure: wrote %s" % args.json_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
