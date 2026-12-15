#!/usr/bin/env python3
"""`tdd/arch/umon/check_mode_env_rtl.py` — `arch-umon-011` 的 RTL 承载。

同一份 body（`umon_mode_regs.body.S`）与同一期望（`common/check_mode_env.py`
现场派生）在 chipyard `WumingVastConfig` 上按 hmon/smon/umon 运行；外壳
`umon_mode_regs_rtl.S` 负责交付起点与模式切换。签名逐字节等于 QEMU/gem5，
运行模式由 `+verbose` trace 的 `cfx2 ... mode=` 现场观测（不由 body 自述）。

用法：
  check_mode_env_rtl.py --only arch-umon-011 --sim PATH --mode hmon \\
      --work-dir DIR --signature-out PATH [--timeout N] [--selfcheck]
退出码：0 通过；1 判据失败；2 用法/缺件。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve()
_ARCH = _HERE.parents[1]
_REPO = _HERE.parents[3]
for _sub in (("tdd", "shared"), ("tdd", "tools", "lib"), ("hdl", "tools", "lib"),
             ("tools", "infra")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)

import chipyard_engine  # noqa: E402
import chipyard_libs  # noqa: E402
import paths as _paths  # noqa: E402
import signature as _signature  # noqa: E402

CARRIER = _HERE.with_name("umon_mode_regs_rtl.S")
LDS = _HERE.with_name("umon_mode_regs_rtl.lds")
BODY = _HERE.with_name("umon_mode_regs.body.S")
MODE_ENV = _ARCH / "common" / "check_mode_env.py"
DEFAULT_SIM = (_REPO / ".work" / "source" / "chipyard" / "sims" / "verilator"
               / "simulator-chipyard.harness-WumingVastConfig")
CASE_ID = "arch-umon-011"
MODE_CODE = {"hmon": 3, "smon": 2, "umon": 0}
SIG_BUF = 0x0fff00001000
MAX_CYCLES = 5000000
TIMEOUT = 200

CFX2_RE = re.compile(
    r"cfx2 ip=0x(?P<ip>[0-9a-f]+) ha=\s*(?P<ha>\d+) cg=\s*(?P<cg>\d+) "
    r"rc=\s*(?P<rc>\d+) write=\s*(?P<w>\d) ok=\s*(?P<ok>\d) "
    r"mode=\s*(?P<mode>\d+)")


class SetupError(RuntimeError):
    pass


def _load_mode_env():
    spec = importlib.util.spec_from_file_location("_arch_check_mode_env", MODE_ENV)
    if spec is None or spec.loader is None:
        raise SetupError("无法加载 %s" % MODE_ENV)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _run(cmd, timeout, cwd=None, env=None):
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout,
                              stdin=subprocess.DEVNULL, cwd=cwd, env=env)
        return proc.returncode, proc.stdout
    except subprocess.TimeoutExpired as exc:
        return -2, exc.stdout or b""


def tools():
    bin_dir = _paths.host_toolchain_bin()
    out = {}
    for name in ("llvm-mc", "ld.lld"):
        path = bin_dir / name
        if not path.is_file():
            raise SetupError("缺 %s: %s（make install-host）" % (name, path))
        out[name] = path
    return out


def build(mode: str, work: Path) -> Path:
    t = tools()
    if not (CARRIER.is_file() and LDS.is_file() and BODY.is_file()):
        raise SetupError("缺件：%s / %s / %s" % (CARRIER, LDS, BODY))
    slots = str(_load_mode_env().SIG_SLOTS)
    defs = ["--defsym", "ENV_SIG_BUF=%#x" % SIG_BUF,
            "--defsym", "ENV_SIG_SLOTS=%s" % slots]
    work.mkdir(parents=True, exist_ok=True)
    objs = []
    for name, src, extra in (
            ("body", BODY, []),
            ("env", CARRIER, ["--defsym", "TMODE=%d" % MODE_CODE[mode]])):
        obj = work / ("umon011_%s_%s.o" % (mode, name))
        rc, out = _run([str(t["llvm-mc"]), "--triple=dadao-unknown-elf",
                        "-filetype=obj", "-I", str(_REPO / "tdd" / "shared" / "asm"),
                        "-I", str(_REPO)] + defs + extra + [str(src), "-o", str(obj)],
                       60)
        if rc != 0:
            raise SetupError("llvm-mc %s 失败 rc=%d: %s"
                             % (name, rc, out.decode("utf-8", "replace")[-500:]))
        objs.append(obj)
    elf = work / ("umon011_%s.elf" % mode)
    rc, out = _run([str(t["ld.lld"]), "-T", str(LDS)] + [str(o) for o in objs]
                   + ["-o", str(elf)], 60)
    if rc != 0:
        raise SetupError("ld.lld 失败 rc=%d: %s"
                         % (rc, out.decode("utf-8", "replace")[-500:]))
    return elf


def observed_modes(log: Path):
    modes = set()
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        m = CFX2_RE.search(line)
        if not m:
            continue
        if int(m.group("ha")) == 0 and int(m.group("cg")) == 7 \
                and int(m.group("rc")) == 62:
            modes.add(int(m.group("mode")))
    return sorted(modes)


def selfcheck() -> int:
    problems = []
    print("=" * 72)
    print("check_mode_env_rtl --selfcheck（不启动仿真）")
    print("=" * 72)
    for path in (CARRIER, LDS, BODY, MODE_ENV):
        if not path.is_file():
            problems.append("缺件 %s" % path)
    if not problems:
        print("  PASS  文件齐全（外壳/lds/body/期望源）")
    want = _load_mode_env().expected_signature(_REPO)
    if len(want) != _load_mode_env().SIG_SLOTS:
        problems.append("期望槽数 %d ≠ %d" % (len(want), _load_mode_env().SIG_SLOTS))
    else:
        print("  PASS  期望签名现场派生: %d 槽" % len(want))
    with tempfile.TemporaryDirectory(prefix="umon-mode-rtl-") as td:
        for mode in MODE_CODE:
            try:
                build(mode, Path(td))
            except SetupError as exc:
                problems.append("构建 %s 失败: %s" % (mode, exc))
            else:
                print("  PASS  构建 %s" % mode)
    print("-" * 72)
    if problems:
        for p in problems:
            print("  FAIL  %s" % p)
        return 1
    print("check_mode_env_rtl: selfcheck PASS")
    return 0


def run_case(args) -> int:
    mode_env = _load_mode_env()
    want = mode_env.expected_signature(_REPO)
    sim = Path(args.sim).resolve()
    if not sim.is_file():
        raise SetupError("缺 RTL 仿真器: %s" % sim)
    work = Path(args.work_dir).resolve()
    work.mkdir(parents=True, exist_ok=True)
    elf = build(args.mode, work)
    result = chipyard_engine.run(str(elf), str(work / "sim"), sim=str(sim),
                                 timeout=args.timeout, max_cycles=MAX_CYCLES,
                                 verbose=True)
    problems = []
    if result.get("timed_out"):
        problems.append("RTL 超时（%ds / max-cycles）" % args.timeout)
    if result.get("verilator_error"):
        problems.append("Verilator %Error")
    if result.get("guest_exit") != 0:
        problems.append("guest 退出码 %r" % result.get("guest_exit"))
    if not result.get("sim_stable"):
        problems.append("仿真器 md5 前后不一致")
    blob = result.get("semiout") or b""
    got = None
    try:
        got = _signature.parse(blob, len(want))
    except _signature.SignatureError as exc:
        problems.append("签名流: %s" % exc)
    else:
        problems.extend("签名流: " + p
                        for p in _signature.compare(got, want))
    log = work / "sim" / "sim.log"
    modes = observed_modes(log) if log.is_file() else []
    if modes != [MODE_CODE[args.mode]]:
        problems.append("运行模式未观测到：期望 body 内 cfx2 mode=%d，实际 %r"
                        % (MODE_CODE[args.mode], modes))
    if args.signature_out:
        out = Path(args.signature_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blob)
    (work / ("run_%s_%s.json" % (CASE_ID, args.mode))).write_text(
        json.dumps({
            "case": CASE_ID, "mode": args.mode, "platform": "chipyard",
            "sim": str(sim), "elf": str(elf),
            "expected_mode_code": MODE_CODE[args.mode],
            "observed_body_modes": modes,
            "signature_slots": got, "problems": problems,
            "verdict": "PASS" if not problems else "FAIL",
            "command": result.get("command"),
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("  %-4s %-10s %-22s mode=%s rc=%s slots=%s"
          % ("PASS" if not problems else "FAIL", "rtl", CASE_ID, args.mode,
             result.get("guest_exit"), got))
    for p in problems:
        print("  [FAIL] %s" % p)
    return 0 if not problems else 1


def main(argv=None) -> int:
    chipyard_libs.guard_process_group()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default=CASE_ID)
    ap.add_argument("--sim", default=str(DEFAULT_SIM))
    ap.add_argument("--mode", default="hmon", choices=tuple(MODE_CODE))
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--signature-out", default=None)
    ap.add_argument("--timeout", type=int, default=TIMEOUT)
    ap.add_argument("--selfcheck", action="store_true")
    args = ap.parse_args(argv)
    if args.selfcheck:
        return selfcheck()
    if args.only != CASE_ID:
        print("check_mode_env_rtl: 未知 case %r（只有 %s）" % (args.only, CASE_ID),
              file=sys.stderr)
        return 2
    if args.work_dir is None:
        args.work_dir = _REPO / ".work" / "evidence" / "umon-rtl" / args.mode
    try:
        return run_case(args)
    except SetupError as exc:
        print("check_mode_env_rtl: SETUP: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
