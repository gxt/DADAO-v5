#!/usr/bin/env python3
"""`tdd/arch/umon/check_umon_rtl.py` — cfx0 的 RTL（chipyard）承载入口。

`run_arch.py` 的 chipyard 后端按 `check_<cfx_dir>_rtl.py` 发现承载；本文件只做
分派，不复制判据：

  * `arch-umon-011`（三模式寄存器面）→ `check_mode_env_rtl.py`（同 body/同期望）；
  * `arch-umon-012`（fence 放行面，hmon/smon/umon）与 `arch-umon-013`（保留面，
    hmon）→ `check_fence_rtl.py`；
  * 未登记 case 返回 77（GAP，由 `rtl-coverage.yaml` 说明）。

用法（`run_arch.py` chipyard 后端契约）：
    check_umon_rtl.py --only arch-umon-011 --sim PATH --mode hmon \\
        --work-dir DIR --signature-out PATH [--timeout N]
退出码：0 通过；1 判据失败；2 用法/缺件；77 已登记缺口（GAP）。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_ARCH = _HERE.parents[1]
_REPO = _HERE.parents[3]
sys.path.insert(0, str(_REPO / "tdd" / "shared"))

import chipyard_libs  # noqa: E402

GAP_RC = 77
MODE_ENV_RTL = _HERE.with_name("check_mode_env_rtl.py")
FENCE_RTL = _HERE.with_name("check_fence_rtl.py")
DEFAULT_SIM = (_REPO / ".work" / "source" / "chipyard" / "sims" / "verilator"
               / "simulator-chipyard.harness-WumingVastConfig")
CASES = {
    "arch-umon-011": (MODE_ENV_RTL, ("hmon", "smon", "umon")),
    "arch-umon-012": (FENCE_RTL, ("hmon", "smon", "umon")),
    "arch-umon-013": (FENCE_RTL, ("hmon",)),
}


def main(argv=None) -> int:
    chipyard_libs.guard_process_group()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", required=True)
    ap.add_argument("--sim", default=str(DEFAULT_SIM))
    ap.add_argument("--mode", default="hmon")
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--signature-out", default=None)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--selfcheck", action="store_true")
    args = ap.parse_args(argv)
    child_env = dict(os.environ)
    child_env[chipyard_libs.KEEP_PG_ENV] = "1"
    if args.selfcheck:
        rc = subprocess.call([sys.executable, str(MODE_ENV_RTL), "--selfcheck"],
                             env=child_env)
        if rc != 0:
            return rc
        return subprocess.call([sys.executable, str(FENCE_RTL), "--selfcheck"],
                               env=child_env)
    if args.only not in CASES:
        print("GAP  %s: cfx0 的 RTL 承载只登记 %s（其余由 QEMU/gem5 承载）"
              % (args.only, list(CASES)))
        return GAP_RC
    driver, modes = CASES[args.only]
    if args.mode not in modes:
        print("GAP  %s --mode %s: 不在 RTL 承载支持集 %s（见 modes.yaml）"
              % (args.only, args.mode, list(modes)))
        return GAP_RC
    cmd = [sys.executable, str(driver), "--only", args.only,
           "--sim", str(Path(args.sim).resolve()),
           "--work-dir", str(Path(args.work_dir).resolve()),
           "--timeout", str(args.timeout)]
    if driver == FENCE_RTL:
        cmd += ["--mode", args.mode]
    elif args.mode != "hmon":
        cmd += ["--mode", args.mode]
    if args.signature_out:
        cmd += ["--signature-out", str(Path(args.signature_out).resolve())]
    return subprocess.call(cmd, env=child_env)


if __name__ == "__main__":
    sys.exit(main())
