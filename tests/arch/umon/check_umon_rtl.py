#!/usr/bin/env python3
"""`tests/arch/umon/check_umon_rtl.py` — cfx0 的 RTL（chipyard）承载薄壳。

`run_arch.py` 的 chipyard 后端按 `check_<cfx_dir>_rtl.py` 发现承载；cfx0 的
RTL 探针是既有的 `check_fence_rtl.py`（fence 放行/保留面），本文件只做接口
适配，不复制判据：

  * `arch-umon-012`（fence 放行面，hmon 腿）与 `arch-umon-013`（保留面，hmon）
    → `check_fence_rtl.py --only <id> --sim … --signature-out …`；
  * `arch-umon-011`（三模式寄存器面）在 RTL 上没有等价承载（U/S 进入链不在
    RTL step5 路径，且 RTL 的 cfx0 cg6 与 QEMU 尚未同口径）⇒ 返回 77（GAP），
    由 `rtl-coverage.yaml` 的登记说明，不静默按 hmon 跑；
  * 非 hmon 模式返回 77（`DIV-09` 同型：cfx0 的 S/U 承载未接）。

用法（`run_arch.py` chipyard 后端契约）：
    check_umon_rtl.py --only arch-umon-012 --sim PATH --mode hmon \\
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
sys.path.insert(0, str(_REPO / "tests" / "shared"))

import chipyard_libs  # noqa: E402

GAP_RC = 77
FENCE_RTL = _HERE.with_name("check_fence_rtl.py")
DEFAULT_SIM = (_REPO / ".work" / "source" / "chipyard" / "sims" / "verilator"
               / "simulator-chipyard.harness-WumingVastConfig")
SUPPORTED = ("arch-umon-012", "arch-umon-013")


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
    # 子 fence 会自己 `setpgrp()` 脱组；禁掉它，SIGTERM 由本驱动的组杀覆盖。
    child_env = dict(os.environ)
    child_env[chipyard_libs.KEEP_PG_ENV] = "1"
    if args.selfcheck:
        # `run_arch --self-test` 只调本文件：转发 fence RTL 的自检。
        return subprocess.call([sys.executable, str(FENCE_RTL), "--selfcheck"],
                               env=child_env)
    if args.mode != "hmon":
        print("GAP  %s --mode %s: cfx0 的 S/U RTL 承载未接（DIV-09 同型）"
              % (args.only, args.mode))
        return GAP_RC
    if args.only not in SUPPORTED:
        print("GAP  %s: cfx0 的 RTL 承载只登记 %s（其余由 QEMU/gem5 承载）"
              % (args.only, list(SUPPORTED)))
        return GAP_RC
    cmd = [sys.executable, str(FENCE_RTL), "--only", args.only,
           "--sim", str(Path(args.sim).resolve()),
           "--work-dir", str(Path(args.work_dir).resolve()),
           "--timeout", str(args.timeout)]
    if args.signature_out:
        cmd += ["--signature-out", str(Path(args.signature_out).resolve())]
    return subprocess.call(cmd, env=child_env)


if __name__ == "__main__":
    sys.exit(main())
