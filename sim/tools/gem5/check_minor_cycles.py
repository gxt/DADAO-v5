#!/usr/bin/env python3
"""Run representative Kaiwu-Vast FS cases on Minor and report cycle ratios.

On-demand gate (not a member of L1/L2/L3): one arch image is built once through
the normal QEMU/gem5 driver path, then the same raw kernel is run directly on
``gem5 --cpu-type minor`` with ``--dump-stats`` and the field trace, and on the
Vast RTL Verilator harness.  The report reads no cycle table: Minor's
``system.cpu.numCycles`` is the structural pipeline + LSQ/memory-system time
(``gem5`` no longer consumes the wuming-cycle table).

The RTL run is sampled: it is the only slow step, so ``--with-rtl`` is explicit
and the default case set stays small.  The ratio is reported, never asserted to
a per-cycle bound (``ADR-0068`` D6).  Both engines execute the same kernel and
BootROM, so gem5's retired-instruction count is the common denominator for the
per-instruction figures; the total-cycle ratio does not depend on it.
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "sim" / "tools" / "gem5"))

import minor_cycle_audit as audit  # noqa: E402

DEFAULT_CASES = ("arch-ptw-002", "arch-ptw-007", "arch-ptw-022")
DEFAULT_WORK = ".dadao/tests/gem5-minor-cycles"
DEFAULT_GEM5 = ".work/source/gem5/build/DADAO/gem5.opt"
DEFAULT_CONFIG = ".work/source/gem5/configs/dadao/fs.py"
DEFAULT_BOOTROM = ".dadao/tests/bootrom/step5/bootrom_step5.bin"
DEFAULT_TOOLBIN = ".dadao/cross-toolchain/bin"
DEFAULT_CHIPYARD = (".work/source/chipyard/sims/verilator/"
                    "simulator-chipyard.harness-WumingVastConfig")


def run(cmd: list[str], log: Path, timeout: int = 1800) -> int:
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        with log.open("w") as fh:
            proc = subprocess.run(cmd, cwd=ROOT, stdout=fh,
                                  stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124
    except OSError as exc:
        log.write_text("check-minor-cycles: %s: %s\n"
                       % (type(exc).__name__, exc))
        return 127
    return proc.returncode


def arch_cmd(args, case: str, platform: str, work: Path) -> list[str]:
    cmd = [sys.executable, "tdd/arch/run_arch.py",
           "--case", case, "--mode", "hmon", "--cache-model", "off",
           "--work-dir", str(work), "--bootrom", args.bootrom,
           "--llvm-mc", str(Path(args.toolbin) / "llvm-mc"),
           "--llvm-objcopy", str(Path(args.toolbin) / "llvm-objcopy")]
    if platform == "gem5":
        cmd += ["--platforms", "gem5", "--gem5", args.gem5,
                "--gem5-config", args.config]
    else:
        cmd += ["--platforms", "chipyard", "--chipyard-sim",
                args.chipyard_sim]
    return cmd


def find_kernel(work: Path) -> Path | None:
    found = sorted(work.rglob("kernel_*.bin"))
    return found[0] if found else None


def find_rtl_log(work: Path) -> Path | None:
    found = sorted(work.rglob("sim.log"))
    return found[0] if found else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cases", default=",".join(DEFAULT_CASES))
    ap.add_argument("--work-dir", default=DEFAULT_WORK)
    ap.add_argument("--gem5", default=DEFAULT_GEM5)
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--bootrom", default=DEFAULT_BOOTROM)
    ap.add_argument("--toolbin", default=DEFAULT_TOOLBIN)
    ap.add_argument("--chipyard-sim", default=DEFAULT_CHIPYARD)
    ap.add_argument("--with-rtl", action="store_true",
                    help="also run the Vast RTL harness (one sampled cycle "
                         "count per case; slow)")
    ap.add_argument("--reuse-kernels", action="store_true",
                    help="skip the driver build if kernel_*.bin already exists")
    ap.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args()

    work = ROOT / args.work_dir
    work.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    results = []
    for case in [c for c in args.cases.split(",") if c]:
        build_dir = work / ("build-" + case)
        kernel = find_kernel(build_dir) if build_dir.exists() else None
        if kernel is None or not args.reuse_kernels:
            rc = run(arch_cmd(args, case, "gem5", build_dir),
                     work / (case + ".build.log"), args.timeout)
            if rc != 0:
                print("[FAIL] %s: driver build rc=%d" % (case, rc))
                problems.append("%s: driver build rc=%d" % (case, rc))
                continue
            kernel = find_kernel(build_dir)
        if kernel is None:
            print("[FAIL] %s: no kernel image" % case)
            problems.append("%s: no kernel image" % case)
            continue

        outdir = work / ("minor-" + case)
        trace = work / (case + ".trace.jsonl")
        rc = run([args.gem5, "--outdir=" + str(outdir), args.config,
                  "--profile", "vast", "--bootrom", args.bootrom,
                  "--kernel", str(kernel), "--semihost", "on",
                  "--semihost-system", "native",
                  "--console-out", str(outdir / "console.out"),
                  "--cpu-type", "minor",
                  "--trace-field", str(trace), "--dump-stats"],
                 work / (case + ".minor.log"), args.timeout)
        stats = outdir / "stats.txt"
        if rc != 0 or not stats.is_file():
            print("[FAIL] %s: Minor run rc=%d" % (case, rc))
            problems.append("%s: Minor run rc=%d" % (case, rc))
            continue
        if not trace.is_file():
            print("[FAIL] %s: no field trace" % case)
            problems.append("%s: no field trace" % case)
            continue
        rtl = None
        if args.with_rtl:
            rtl_dir = work / ("rtl-" + case)
            rrc = run(arch_cmd(args, case, "chipyard", rtl_dir),
                      work / (case + ".rtl.log"), args.timeout)
            rlog = find_rtl_log(rtl_dir)
            if rrc != 0 or rlog is None:
                print("[FAIL] %s: RTL run rc=%d" % (case, rrc))
                problems.append("%s: RTL run rc=%d" % (case, rrc))
            else:
                rtl = audit.parse_rtl_cycle(rlog)
                if rtl is None:
                    print("[FAIL] %s: RTL log has no cycle=<n>" % case)
                    problems.append("%s: RTL log has no cycle=<n>" % case)

        row = audit.build_report(case, audit.parse_stats(stats),
                                 audit.parse_trace(trace), rtl)
        case_problems = audit.report_problems(row, trace_given=True)
        problems.extend("%s: %s" % (case, p) for p in case_problems)
        results.append(row)
        print("%-16s cycles=%-10s insts=%-8s cpi=%-7s RTL=%-8s rtl_cpi=%-7s "
              "ratio=%s"
              % (case,
                 ("%d" % row["num_cycles"])
                 if row["num_cycles"] is not None else "-",
                 ("%d" % row["sim_insts"])
                 if row["sim_insts"] is not None else "-",
                 ("%.3f" % row["cycles_per_inst"])
                 if row["cycles_per_inst"] else "-",
                 row["rtl_cycles"] if row["rtl_cycles"] is not None else "-",
                 ("%.3f" % row["rtl_cycles_per_inst"])
                 if row["rtl_cycles_per_inst"] else "-",
                 ("%.4f" % row["ratio_minor_over_rtl"])
                 if row["ratio_minor_over_rtl"] else "-"))

    (work / "cycles.json").write_text(json.dumps(results, indent=1) + "\n",
                                      encoding="utf-8")
    ratios = [r["ratio_minor_over_rtl"] for r in results
              if r["ratio_minor_over_rtl"] is not None]
    if ratios:
        print("ratio distribution: n=%d min=%.4f median=%.4f max=%.4f"
              % (len(ratios), min(ratios), statistics.median(ratios),
                 max(ratios)))
    elif args.with_rtl:
        problems.append("no RTL/Minor ratio was produced")
    for problem in problems:
        print("[FAIL] %s" % problem)
    print("RESULT: %s (%d case(s))" % ("PASS" if not problems else "FAIL",
                                       len(results)))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
