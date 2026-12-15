#!/usr/bin/env python3
"""`tdd/arch/smon/check_smon_rtl.py` — `cfx_smon`（cfxha 2）RTL 承载。

与 QEMU/gem5 驱动（`check_smon.py`）、板上探针共用同一槽序与期望
（`tdd/arch/smon/smon_oracle.py`）。

载体：`smon_rtl.S`（`smon_rtl.lds`），固定 BootROM 以 cfx_power/hypv 交付到
`hmon+0x2000`；探针 `trap cfx_hmon` 进入 hmon，在 hmon 里打开 S 态权限并把
共享 S 探针拷到 smon SRAM 入口 `SMON_BASE+0x2000`，再 `trap cfx_smon` 进入
S 态（源 cfx = cfx_smon）。判据：

  1. 签名流逐槽等于 `smon_oracle.expected()`；
  2. `+verbose` 的 `cfx2` trace 里 `ha = cfx_smon` 的访问 `mode=` 全部为
     supv（2）——运行模式由模拟器现场观测，不由探针自述；
  3. guest 退出码 0、无 Verilator %Error、仿真器二进制 md5 稳定。

用法：
  check_smon_rtl.py --only arch-smon-001|002 --sim PATH \\
      [--work-dir DIR] [--signature-out PATH] [--timeout N]
      [--selfcheck] [--list]

退出码：0 通过；1 判据失败；2 用法/缺件/配置错误。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_ARCH = _HERE.parents[1]
_REPO = _HERE.parents[3]

for _sub in (("tdd", "shared"), ("tdd", "tools", "lib"), ("hdl", "tools", "lib"),
             ("tools", "infra")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)
if str(_HERE.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent))

import chipyard_engine                   # noqa: E402
import paths as _paths                   # noqa: E402
import signature as _signature           # noqa: E402
import smon_oracle as oracle             # noqa: E402

PROBE = _HERE.with_name("smon_rtl.S")
PROBE_INC = _HERE.with_name("smon_probe.inc")
LDS = _HERE.with_name("smon_rtl.lds")
DEFAULT_SIM = (_REPO / ".work" / "source" / "chipyard" / "sims" / "verilator"
               / "simulator-chipyard.harness-WumingVastConfig")
TIMEOUT = 600

CFX2_RE = re.compile(
    r"cfx2 ip=0x(?P<ip>[0-9a-f]+) ha=\s*(?P<ha>\d+) cg=\s*(?P<cg>\d+) "
    r"rc=\s*(?P<rc>\d+) write=(?P<w>\d) ok=(?P<ok>\d) "
    r"mode=(?P<mode>\d+) data=0x(?P<data>[0-9a-f]+)")


class SetupError(RuntimeError):
    pass


def _run(cmd, timeout):
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout,
                              stdin=subprocess.DEVNULL)
        return proc.returncode, proc.stdout
    except subprocess.TimeoutExpired as exc:
        return -2, exc.stdout or b""


def assemble(case_id, work, bin_dir=None):
    t = (Path(bin_dir).resolve() if bin_dir
         else _paths.host_toolchain_bin().resolve())
    for name in ("llvm-mc", "ld.lld"):
        if not (t / name).is_file():
            raise SetupError("缺 %s: %s（make install-host）" % (name, t / name))
    for path in (PROBE, PROBE_INC, LDS):
        if not path.is_file():
            raise SetupError("缺件 %s" % path)
    work.mkdir(parents=True, exist_ok=True)
    obj = work / ("smon_%s.o" % case_id)
    cmd = [str(t / "llvm-mc"), "--triple=dadao-unknown-elf", "-filetype=obj",
           "-I", str(_REPO), "-I", str(_REPO / "tdd" / "shared" / "asm")]
    cmd += oracle.defsyms(case_id, _REPO, tboard=0)
    rc, out = _run(cmd + [str(PROBE), "-o", str(obj)], 120)
    if rc != 0:
        raise SetupError("llvm-mc rc=%d: %s"
                         % (rc, out.decode("utf-8", "replace")[-600:]))
    elf = work / ("smon_%s.elf" % case_id)
    rc, out = _run([str(t / "ld.lld"), "-T", str(LDS), str(obj),
                    "-o", str(elf)], 120)
    if rc != 0:
        raise SetupError("ld.lld rc=%d: %s"
                         % (rc, out.decode("utf-8", "replace")[-600:]))
    return elf


def trace_modes(text, cfxha, smon_lo, smon_hi):
    """Split cfx_smon accesses by code location: the hmon setup (hmon SRAM)
    legitimately runs in hypv; every access from the copied S probe/handler
    (smon SRAM window) must be in supv."""
    setup_modes, s_modes = set(), set()
    setup_events = s_events = 0
    for line in text.splitlines():
        m = CFX2_RE.search(line)
        if not m or int(m.group("ha")) != cfxha:
            continue
        ip = int(m.group("ip"), 16)
        mode = int(m.group("mode"))
        if smon_lo <= ip < smon_hi:
            s_modes.add(mode)
            s_events += 1
        else:
            setup_modes.add(mode)
            setup_events += 1
    return (sorted(setup_modes), setup_events,
            sorted(s_modes), s_events)


def run_case(case_id, sim, work, timeout, bin_dir=None):
    f = oracle.facts(_REPO)
    expected = oracle.expected(case_id, _REPO)
    elf = assemble(case_id, work, bin_dir)
    result = chipyard_engine.run(str(elf), str(work / "sim"), sim=str(sim),
                                 timeout=timeout, verbose=True)
    problems = []
    if result.get("timed_out"):
        problems.append("RTL 仿真超时（%ds）" % timeout)
    if result.get("verilator_error"):
        problems.append("Verilator %Error（见 sim.log）")
    if result.get("unimplemented_op") is not None:
        problems.append("semihosting 服务未实现: %r"
                        % result.get("unimplemented_op"))
    if not result.get("sim_stable"):
        problems.append("仿真器二进制 md5 前后不一致: %r -> %r"
                        % (result.get("sim_md5_before"),
                           result.get("sim_md5_after")))
    blob = result.get("semiout") or b""
    slots = None
    try:
        slots = _signature.parse(blob, len(expected))
    except _signature.SignatureError as exc:
        problems.append("签名流: %s" % exc)
    else:
        problems.extend("签名流: " + p
                        for p in _signature.compare(slots, expected))
    setup_modes, setup_events, s_modes, s_events = trace_modes(
        result.get("sim_text") or "", f["smon"], f["sram_base"],
        f["sram_base"] + f["sram_size"])
    want = oracle.mode_code(f, "smon")
    modes = s_modes
    if not s_events:
        problems.append("trace 里没有 S 探针的 cfx_smon 访问（未到 S 入口？）")
    elif s_modes != [want]:
        problems.append("S 探针的 cfx_smon 访问运行模式 %r != supv(%d)"
                        % (s_modes, want))
    if not setup_events:
        problems.append("trace 里没有 hmon 阶段的 cfx_smon 配置访问")
    if result.get("guest_exit") != 0:
        problems.append("guest 退出码 %r" % result.get("guest_exit"))
    verdict = "PASS" if not problems else "FAIL"
    print("  %-4s rtl        %-22s rc=%s s_modes=%r setup_modes=%r slots=%s"
          % (verdict, case_id, result.get("guest_exit"), s_modes,
             setup_modes, slots))
    for p in problems:
        print("  [FAIL] %s" % p)
    return (0 if not problems else 1), blob, ("; ".join(problems) or "ok"), \
        result, slots, expected, modes


def selfcheck():
    problems = []
    print("=" * 72)
    print("check_smon_rtl --selfcheck（不启动仿真）")
    print("=" * 72)
    for path, what in ((PROBE, "probe"), (PROBE_INC, "probe include"),
                       (LDS, "lds")):
        if path.is_file():
            print("  PASS  %s 存在: %s" % (what, path.relative_to(_REPO)))
        else:
            problems.append("缺 %s: %s" % (what, path))
    try:
        f = oracle.facts(_REPO)
        print("  PASS  判据现场派生（cfx_smon=%d、SRAM=%#x/%#x、entry=%#x）"
              % (f["smon"], f["sram_base"], f["sram_size"], f["entry"]))
    except oracle.OracleError as exc:
        problems.append(str(exc))
    for case_id in oracle.CASES:
        want = oracle.expected(case_id, _REPO)
        if len(want) != len(oracle.slot_labels(case_id)):
            problems.append("%s: 槽数 != 槽名" % case_id)
        if _signature.compare(list(want), want):
            problems.append("%s: control 失败" % case_id)
        for idx in range(len(want)):
            bad = list(want)
            bad[idx] ^= 1
            if not _signature.compare(bad, want):
                problems.append("%s: 槽 %d mutation 未判红" % (case_id, idx))
        print("  PASS  %s: %d 槽期望 + mutation 可达 FAIL"
              % (case_id, len(want)))
    try:
        import importlib.util
        import yaml
        spec = importlib.util.spec_from_file_location(
            "_arch_sig_smon_rtl", _ARCH / "common" / "signature.py")
        if spec is None or spec.loader is None:
            raise ImportError("cannot load signature shim")
        arch_sig = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(arch_sig)
        ypath = _HERE.with_name("expected.yaml")
        for case_id in oracle.CASES:
            listed = arch_sig.load_expected_signature(ypath, case_id)
            if listed != oracle.expected(case_id, _REPO):
                problems.append("expected.yaml 的 %s 与现场派生不一致" % case_id)
        print("  PASS  expected.yaml 与现场派生双向核对")
        cov_path = _HERE.with_name("rtl-coverage.yaml")
        doc = yaml.safe_load(cov_path.read_text(encoding="utf-8"))
        cases = {
            e.get("case"): e.get("verdict")
            for e in (doc or {}).get("cases") or []
            if isinstance(e, dict)
        }
        if sorted(cases) != sorted(oracle.CASES):
            problems.append("rtl-coverage.yaml cases %r != %r"
                            % (sorted(cases), sorted(oracle.CASES)))
        elif any(v != "signature" for v in cases.values()):
            problems.append("rtl-coverage.yaml verdicts 须全 signature: %r"
                            % cases)
        else:
            print("  PASS  rtl-coverage.yaml 与用例双向核对（signature）")
    except Exception as exc:                      # noqa: BLE001
        problems.append("expected.yaml/rtl-coverage.yaml 核对失败: %s" % exc)
    print("-" * 72)
    if problems:
        for p in problems:
            print("  FAIL  %s" % p)
        print("check_smon_rtl: selfcheck FAIL（%d 项）" % len(problems))
        return 1
    print("check_smon_rtl: selfcheck PASS")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default=None, choices=oracle.CASES)
    ap.add_argument("--sim", default=None)
    ap.add_argument("--mode", default="smon", choices=oracle.MODES)
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--signature-out", default=None)
    ap.add_argument("--timeout", type=int, default=TIMEOUT)
    ap.add_argument("--toolchain-bin", default=None)
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args(argv)
    if args.selfcheck:
        return selfcheck()
    if args.list:
        for cid in oracle.CASES:
            print("%-22s smon rtls=%s" % (cid, PROBE.name))
        return 0
    if not args.only:
        print("check_smon_rtl: --only 必填", file=sys.stderr)
        return 2
    sim = Path(args.sim).resolve() if args.sim else DEFAULT_SIM
    if not sim.is_file():
        print("check_smon_rtl: SETUP: 缺 RTL 仿真器 %s" % sim, file=sys.stderr)
        return 2
    work = (Path(args.work_dir) if args.work_dir else
            _paths.test_artifacts_dir() / "arch" / "smon_rtl" / args.only)
    work = work.resolve()
    sig_out = (Path(args.signature_out) if args.signature_out else
               work / "signature.bin")
    try:
        rc, blob, detail, result, slots, expected, modes = run_case(
            args.only, sim, work, args.timeout,
            Path(args.toolchain_bin) if args.toolchain_bin else None)
    except SetupError as exc:
        print("check_smon_rtl: SETUP: %s" % exc, file=sys.stderr)
        return 2
    work.mkdir(parents=True, exist_ok=True)
    sig_out.parent.mkdir(parents=True, exist_ok=True)
    sig_out.write_bytes(blob)
    record = {
        "case": args.only, "mode": "smon", "rc": rc, "detail": detail,
        "signature_bytes": len(blob),
        "signature_slots": slots,
        "expected_signature": expected,
        "slot_labels": list(oracle.slot_labels(args.only)),
        "smon_modes": modes,
        "guest_exit": result.get("guest_exit"),
        "problems": [] if rc == 0 else [detail],
        "sim": str(sim),
    }
    (work / ("run_%s.json" % args.only)).write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
