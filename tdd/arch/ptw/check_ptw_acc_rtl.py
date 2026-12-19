#!/usr/bin/env python3
"""`tdd/arch/ptw/check_ptw_acc_rtl.py` — RTL page-table physical access
failures (`PTWFAULT` + `PTWACCERR`, `cause_info` = PTE physical address).

Runs `ptw_sig.S` cases 26 (L1 PTE PA outside the backed windows) and 27
(L2 PTE PA outside the backed windows) on a chipyard `WumingVastConfig`
Verilator harness.  Guest assertions check `excp_cause_id`, `cfx_ptw cg8 rc4`
detail, `cause_info` and `cause_ip`; exit code 0 = pass, 1 = assertion/predicate
failure, 2 = setup error.

Usage:
  check_ptw_acc_rtl.py --sim PATH [--work-dir DIR] [--timeout SEC]
  check_ptw_acc_rtl.py --selfcheck
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[3]
for _sub in (("hdl", "tools", "lib"), ("sdd", "flow"), ("tdd", "shared")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)

import chipyard_engine                   # noqa: E402
import chipyard_libs                     # noqa: E402
import paths as _paths                   # noqa: E402

GEN = _HERE.with_name("gen_ptw_sig_tables.py")
CASES = (26, 27)
DEFAULT_SIM = (_REPO / ".work" / "source" / "chipyard" / "sims" / "verilator"
               / "simulator-chipyard.harness-WumingVastConfig")
TIMEOUT = 600


class SetupError(RuntimeError):
    pass


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise SetupError("无法加载 %s" % path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _rtl_driver():
    return _load("_ptw_rtl_driver", _HERE.with_name("check_ptw_rtl.py"))


def selfcheck() -> int:
    gen = _load("_ptw_sig_gen", GEN)
    proc = subprocess.run(
        [sys.executable, str(GEN), "--selfcheck"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = proc.stdout.decode("utf-8", "replace")
    if proc.returncode != 0:
        print(out, end="")
        print("check_ptw_acc_rtl: selfcheck FAIL（gen --selfcheck rc=%d）"
              % proc.returncode)
        return 1
    inc = gen.emit_inc()
    for sym in ("PTW_PTWACCERR", "OOB_PTBR", "OOB_L1_VA", "OOB_L1_PTE_PA",
                "OOB_L2_VA", "OOB_L2_PTE_PA", "PTE_OOB_L2_TABLE"):
        if (".equ " + sym) not in inc:
            print("check_ptw_acc_rtl: selfcheck FAIL（缺符号 %s）" % sym)
            return 1
    if gen.OOB_L1_PTE_PA == gen.OOB_L1_VA or gen.OOB_L2_PTE_PA == gen.OOB_L2_VA:
        print("check_ptw_acc_rtl: selfcheck FAIL（PTE PA 与 VA 不可区分）")
        return 1
    print("check_ptw_acc_rtl: selfcheck PASS（cases=%r, "
          "OOB_L1_PTE_PA=%#x, OOB_L2_PTE_PA=%#x）"
          % (list(CASES), gen.OOB_L1_PTE_PA, gen.OOB_L2_PTE_PA))
    return 0


def run_case(case_no: int, sim: Path, work: Path, timeout: int,
             bin_dir: Path = None) -> tuple:
    drv = _rtl_driver()
    try:
        elf = drv.build(case_no, work, bin_dir)
    except Exception as exc:                  # noqa: BLE001
        raise SetupError("case %d build: %s" % (case_no, exc))
    result = chipyard_engine.run(str(elf), str(work / "sim"), sim=str(sim),
                                 timeout=timeout)
    problems = []
    if result.get("timed_out"):
        problems.append("RTL 仿真超时（%ds）" % timeout)
    if result.get("verilator_error"):
        problems.append("Verilator %Error（见 sim.log）")
    if result.get("unimplemented_op") is not None:
        problems.append("semihosting 服务未实现: %r" % result.get("unimplemented_op"))
    if not result.get("sim_stable"):
        problems.append("仿真器二进制 md5 前后不一致: %r -> %r"
                        % (result.get("sim_md5_before"),
                           result.get("sim_md5_after")))
    if result.get("guest_exit") != 0:
        problems.append("guest 退出码 %r（非 0 = 该镜像内第 N 条断言失败）"
                        % result.get("guest_exit"))
    print("  %-4s rtl        ptw-acc-%03d           guest_exit=%s"
          % ("PASS" if not problems else "FAIL", case_no,
             result.get("guest_exit")))
    for p in problems:
        print("  [FAIL] %s" % p)
    return (0 if not problems else 1), "; ".join(problems) or "ok"


def main(argv=None) -> int:
    chipyard_libs.guard_process_group()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sim", default=None)
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--timeout", type=int, default=TIMEOUT)
    ap.add_argument("--toolchain-bin", default=None)
    ap.add_argument("--selfcheck", action="store_true")
    args = ap.parse_args(argv)
    if args.selfcheck:
        return selfcheck()
    work = (Path(args.work_dir) if args.work_dir
            else Path(_paths.test_artifacts_dir()) / "arch" / "ptw_acc_rtl")
    sim = (Path(args.sim) if args.sim else DEFAULT_SIM).resolve()
    bin_dir = (Path(args.toolchain_bin) if args.toolchain_bin
               else _paths.host_toolchain_bin())
    if not sim.is_file():
        print("check_ptw_acc_rtl: SETUP: 缺 RTL 仿真器 %s" % sim,
              file=sys.stderr)
        return 2
    work.mkdir(parents=True, exist_ok=True)
    rcs = []
    details = {}
    try:
        for case_no in CASES:
            rc, detail = run_case(case_no, sim, work / ("case%d" % case_no),
                                  args.timeout, bin_dir)
            rcs.append(rc)
            details[str(case_no)] = detail
    except SetupError as exc:
        print("check_ptw_acc_rtl: SETUP: %s" % exc, file=sys.stderr)
        return 2
    (work / "run.json").write_text(json.dumps(
        {"cases": list(CASES), "rc": max(rcs), "detail": details, "sim": str(sim)},
        ensure_ascii=False, indent=2), encoding="utf-8")
    return max(rcs)


if __name__ == "__main__":
    sys.exit(main())
