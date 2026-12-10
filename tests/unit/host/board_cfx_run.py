#!/usr/bin/env python3
"""board_cfx_run -- run one Gewu cfx case on the real Kaiwu-Vast FPGA board.

The reusable board entry requested by M22 (first users: cfx63 power
`m22-testcases-002`, cfx3 hmon `m22-testcases-003`).  Cases are dispatched
through a **per-cfx registry** (`REGISTRY`): each cfx registers its
case -> kind map, payload source/generator and link script; the load/release/
readback/reflash flow is shared.  Payloads come from the same oracle as the
QEMU/gem5/RTL legs (`tests/arch/power/gen_power_rtl.py --board`,
`tests/arch/hmon/hmon_rtl.S` + `hmon_oracle.py`) and are loaded through the
existing Vast TSI runner (`board_vast_smoke.run_case`: TSI write to hmon
`+0x2000`, power-stub VERSION/MAILBOX release, `EXIT_BLOCK`/`SIGNATURE`
readback).

Payload contract (`spec/Kaiwu`):

* entry `hmon base + 0x2000`, flat image (`llvm-objcopy -O binary`);
* result commit = `EXIT_BLOCK` at `hmon + 0x0030` (reason `0x20026`, code 0 on
  success / 126 on abort) -- no semihosting, the Vast FPGA path has none;
* signature = big-endian 8-byte slots at `hmon + 0x1000`;
* halt cases write a marker word at `hmon + 0x0BF8` **before** the halt
  register write; the host's HALTED verdict requires reading that marker back
  (link alive + marker proves the payload reached the stop write, reviewer F2);
* the raw host `EXITBLOCK ...` line is returned in the record and saved per
  case under `board_raw/<case>.txt` (reviewer F3).

Case kinds:

* ``signature``: compare every slot with the cfx oracle (a flipped bit is a
  reachable FAIL);
* ``halt``: the core must stop without committing a result.  These run
  **last** and recover by re-programming (``--max-reburn`` <= 3, Process-07
  §5d).

Board directory (Process-07 §5d): ``~/fpga/m22-testcases-003-<attempt>-<date>/``
with only the bitstream, `program.tcl`, `dadao_tsi_host`, the per-case flat
payloads and a README carrying every md5.  Existing attempt directories are
never overwritten.

``--selftest`` drives the verdict logic on a scripted fake board (both cfx,
flipped slots, abort code 126, halted core with/without marker) without ssh
or hardware.

Exit status: 0 iff every case PASS/HALTED as declared; 1 any FAIL/DESYNC/
TIMEOUT; 2 setup error.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "tools" / "infra"))
from board_common import (  # noqa: E402
    Board, DesyncError, RemoteTimeout, SetupError, md5,
)

POWER_GEN = REPO / "tests/arch/power/gen_power_rtl.py"
POWER_LDS = REPO / "tests/arch/power/power_rtl.lds"
HMON_SRC = REPO / "tests/arch/hmon/hmon_rtl.S"
HMON_LDS = REPO / "tests/arch/hmon/hmon_rtl.lds"
HMON_ORACLE = REPO / "tests/arch/hmon/hmon_oracle.py"
DEFAULT_HOST = REPO / ".work/build/host/dadao_tsi_host"
DEFAULT_VIVADO_LAB = "/tools/Xilinx/2025.1.1/Vivado_Lab/bin/vivado_lab"
DEFAULT_BIT = (REPO / ".work/evidence/m22-fpga-001/vivado/50b1/out"
               / "top_genesys2_vast_50mhz.bit")
TASK = "m22-testcases-003"
EXIT_BLOCK_OFF = 0x30
SIGNATURE_OFF = 0x1000
ADP_STOPPED_APPLICATION_EXIT = 0x20026
ABORT_CODE = 126

# 板级用例注册表（reviewer F4）：每个 cfx 只登记「case → 类型、生成器/源码、
# 链接脚本、期望签名来源」，装载/放核/回传/重烧的流程共用一份。
REGISTRY = {
    "power": {
        "cases": {
            "arch-power-001": "signature",
            "arch-power-002": "signature",
            "poweroff": "halt",
            "hard-reset": "halt",
            "soft-reset": "halt",
        },
        "generator": POWER_GEN,
        "lds": POWER_LDS,
    },
    "hmon": {
        "cases": {
            "arch-hmon-001": "signature",
            "arch-hmon-002": "signature",
        },
        "source": HMON_SRC,
        "lds": HMON_LDS,
        "oracle": HMON_ORACLE,
    },
}
CASE_INDEX = {case: (cfx, kind)
              for cfx, entry in REGISTRY.items()
              for case, kind in entry["cases"].items()}
ALL_CASES = (tuple(c for c in CASE_INDEX if CASE_INDEX[c][1] == "signature")
             + tuple(c for c in CASE_INDEX if CASE_INDEX[c][1] == "halt"))


# ---------------------------------------------------------------------------
# Build (same oracle as the simulation legs)
# ---------------------------------------------------------------------------
def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SetupError("cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _power_gen():
    return _load_module(POWER_GEN, "_board_cfx_power_gen")


def _hmon_oracle():
    return _load_module(HMON_ORACLE, "_board_cfx_hmon_oracle")


def _registry_entry(case_id: str):
    cfx, kind = CASE_INDEX[case_id]
    return REGISTRY[cfx], cfx, kind


def _run(cmd, timeout=120):
    import subprocess
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout,
                              stdin=subprocess.DEVNULL)
        return proc.returncode, proc.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as exc:
        return -2, (exc.stdout or b"").decode("utf-8", "replace")


def expected_signature(case_id: str) -> bytes:
    """Big-endian 8-byte slots, derived from the case's oracle (no fixtures)."""
    entry, cfx, _kind = _registry_entry(case_id)
    if cfx == "power":
        carrier = _power_gen().load_carrier()
        values = carrier.expected_values(case_id)
    elif cfx == "hmon":
        values = _hmon_oracle().expected(case_id, REPO)
    else:  # pragma: no cover - registry is closed above
        raise SetupError("no oracle for cfx %r" % cfx)
    return b"".join(v.to_bytes(8, "big") for v in values)


def _hmon_defsyms(oracle, case_id, hfoot):
    hcase = 1 if case_id == "arch-hmon-001" else 2
    facts = oracle.facts(REPO)
    out = oracle.defsym("HCASE", hcase) + oracle.defsym("HFOOT", hfoot)
    out += oracle.defsym("HMON_SRAM_BASE", facts["sram_base"])
    out += oracle.defsym("HMON_SRAM_SIZE", facts["sram_size"])
    out += oracle.defsym("HMON_MASK_INIT", facts["mask_init"])
    out += oracle.defsym("HMON_SCRATCH_A", oracle.SCRATCH_A)
    out += oracle.defsym("HMON_SCRATCH_B", oracle.SCRATCH_B)
    out += oracle.defsym("HMON_VEC_WRITE", oracle.VEC_WRITE)
    for i, value in enumerate(oracle.MASK_PATTERNS):
        out += oracle.defsym("HMON_PAT%d" % i, value)
    return out


def build(case_id: str, work: Path, semihost: bool = False) -> Path:
    """Assemble/link/objcopy one payload; returns the flat image."""
    if case_id not in CASE_INDEX:
        raise SetupError("unknown case %r (allowed %s)"
                         % (case_id, list(ALL_CASES)))
    entry, cfx, kind = _registry_entry(case_id)
    work.mkdir(parents=True, exist_ok=True)
    import paths
    bin_dir = paths.host_toolchain_bin()
    llvm_mc = bin_dir / "llvm-mc"
    ld_lld = bin_dir / "ld.lld"
    objcopy = bin_dir / "llvm-objcopy"
    lds = entry["lds"]
    for path in (llvm_mc, ld_lld, objcopy, lds):
        if not path.is_file():
            raise SetupError("missing %s (make install-host)" % path)
    stem = "build_%s%s" % (case_id, ".sim" if semihost else "")
    if "generator" in entry:
        gen = _load_module(entry["generator"], "_board_cfx_gen")
        if kind == "halt":
            text = gen.render_board_action(case_id, semihost)
        else:
            text = gen.render_board(case_id, semihost)
        asm = work / (stem + ".S")
        asm.write_text(text, encoding="utf-8")
        mc_cmd = [str(llvm_mc), "--triple=dadao-unknown-elf",
                  "-filetype=obj", "-I", str(REPO), str(asm)]
    else:
        oracle = _load_module(entry["oracle"], "_board_cfx_oracle")
        asm = entry["source"]
        if not asm.is_file():
            raise SetupError("missing %s" % asm)
        mc_cmd = ([str(llvm_mc), "--triple=dadao-unknown-elf", "-filetype=obj",
                   "-I", str(REPO)]
                  + _hmon_defsyms(oracle, case_id, 0 if semihost else 1)
                  + [str(asm)])
    obj = work / (stem + ".o")
    mc_cmd += ["-o", str(obj)]
    rc, out = _run(mc_cmd)
    if rc != 0:
        raise SetupError("llvm-mc failed rc=%d: %s" % (rc, out[-600:]))
    elf = work / (stem + ".elf")
    rc, out = _run([str(ld_lld), "-T", str(lds), str(obj), "-o", str(elf)])
    if rc != 0:
        raise SetupError("ld.lld failed rc=%d: %s" % (rc, out[-600:]))
    flat = work / (stem + ".bin")
    rc, out = _run([str(objcopy), "-O", "binary", str(elf), str(flat)])
    if rc != 0:
        raise SetupError("llvm-objcopy failed rc=%d: %s" % (rc, out[-600:]))
    return flat


# ---------------------------------------------------------------------------
# Verdicts
# ---------------------------------------------------------------------------
def sim_preflight(sim: Path, work: Path, cases=None) -> int:
    """Run the board slot bodies in the chipyard Vast simulator first.

    The board build and the sim build share every probe slot byte; only the
    footer differs (sim: `SIG_DUMP`+`SYS_EXIT`, board: `EXIT_BLOCK`+spin).
    This catches a broken slot body/assembly before touching hardware.
    """
    sys.path.insert(0, str(REPO / "tools" / "testcases" / "lib"))
    import chipyard_engine
    selected = [c for c in (cases or ALL_CASES)
                if CASE_INDEX[c][1] == "signature"]
    if not selected:
        print("  FAIL  sim-preflight: no signature case selected")
        return 1
    problems = []
    for case_id in selected:
        flat = build(case_id, work / case_id, semihost=True)
        elf = flat.with_suffix(".elf")
        result = chipyard_engine.run(str(elf), str(work / case_id / "sim"),
                                     sim=str(sim), timeout=300)
        want = expected_signature(case_id)
        got = result.get("semiout") or b""
        if result.get("guest_exit") != 0 or got != want:
            problems.append("%s: exit=%r bytes=%d want=%d"
                            % (case_id, result.get("guest_exit"),
                               len(got), len(want)))
        else:
            print("  PASS  sim-preflight %-22s rc=0 slots=%d"
                  % (case_id, len(got) // 8))
    if problems:
        for p in problems:
            print("  FAIL  sim-preflight %s" % p)
        return 1
    return 0


def _be64(data: bytes) -> int:
    return int.from_bytes(data, "big")


def _exit_block(stdout: bytes) -> tuple[int, int] | None:
    for line in stdout.decode("utf-8", "replace").splitlines():
        if line.startswith("EXITBLOCK "):
            block = bytes.fromhex(line.split()[1])
            return _be64(block[:8]), _be64(block[8:16])
    return None


def _halt_marker(board, cfg):
    """Read the pre-halt marker written by the action payload (reviewer F2)."""
    gen = _power_gen()
    try:
        raw = board.read_sram(cfg["host_remote"], cfg["tty"], cfg["baud"],
                              gen.BOARD_HALT_OFF, 8, cfg["uart_timeout_ms"],
                              cfg["proc_timeout_s"], profile="vast")
    except (DesyncError, RemoteTimeout) as exc:
        return None, "marker read failed: %s" % exc
    value = _be64(raw) if len(raw) == 8 else None
    return value, ""


def run_halt_case(board, cfg, *, image: str, tag: str) -> dict:
    """PASS = core stopped without committing EXIT_BLOCK; code 126 = FAIL.

    The payload writes a marker word just before the halt-triggering register
    write; the host reads it back after the deadline. A HALTED verdict
    therefore requires `marker == BOARD_HALT_MARK` (the payload really executed
    up to the write), not merely "no EXIT_BLOCK" (reviewer F2).
    """
    desync_events: list[str] = []
    program_log = None
    settle_ms = None
    for attempt in range(1, cfg["max_reburn"] + 1):
        try:
            if not getattr(board, "programmed", False):
                program_log = board.reburn(
                    cfg["vivado_lab"], cfg["program_tcl"], cfg["bit_name"],
                    "%s-%d" % (tag, attempt))
                settle_ms = board.settle(
                    cfg["host_remote"], cfg["tty"], cfg["baud"],
                    cfg["uart_timeout_ms"], cfg["settle_timeout_ms"],
                    cfg["settle_interval_ms"], profile="vast")
                board.probe_version(cfg["host_remote"], cfg["tty"],
                                    cfg["baud"], cfg["uart_timeout_ms"],
                                    expect_zero=True, profile="vast")
                setattr(board, "programmed", True)
            try:
                load = board.load(
                    cfg["host_remote"], cfg["tty"], cfg["baud"], image,
                    cfg["load_timeout_ms"],
                    max(cfg["proc_timeout_s"], cfg["case_timeout_s"] + 30),
                    profile="vast", wait_exit_off=EXIT_BLOCK_OFF,
                    wait_exit_ms=cfg["case_timeout_s"] * 1000)
            except RemoteTimeout:
                # The remote `timeout` fired before the host's own wait-exit
                # deadline (proc timeout >= case timeout + 30 avoids the race,
                # but an ssh stall can still land here): the guest never
                # committed a block -> the action halted the core.
                load = None
            setattr(board, "programmed", False)   # the next case re-programs
            if load is None or load.returncode == 3:
                # Deadline reached without a committed block: read the marker
                # the payload wrote just before the halt write.
                base = {"attempts": attempt, "program_log": program_log,
                        "settle_ms": settle_ms, "desync_events": desync_events,
                        "raw_exitblock": ""}
                try:
                    board.probe_version(cfg["host_remote"], cfg["tty"],
                                        cfg["baud"], cfg["uart_timeout_ms"],
                                        expect_zero=False, profile="vast")
                    link = "alive"
                except DesyncError:
                    link = "dead"
                marker, err = _halt_marker(board, cfg)
                rec = dict(base, link=link, halt_marker=marker)
                if err:
                    return dict(rec, status="FAIL", error=err)
                want = _power_gen().BOARD_HALT_MARK
                if marker != want:
                    return dict(rec, status="FAIL",
                                error="halt marker %r != %#x: the payload did "
                                      "not execute up to the halt write"
                                      % (marker, want))
                return dict(rec, status="HALTED", error="")
            if load.returncode != 0:
                err = (load.stderr or b"").decode("utf-8", "replace")
                if any(m in err for m in ("timed out", "tty closed",
                                          "DESYNC", "uart: send",
                                          "uart: receive")):
                    raise DesyncError(err.strip().splitlines()[-1]
                                      if err.strip() else "uart error")
                raise SetupError("%s: --load failed rc=%d: %s"
                                 % (image, load.returncode, err[-400:]))
            block = _exit_block(load.stdout or b"")
            raw = next((ln for ln in (load.stdout or b"").decode(
                "utf-8", "replace").splitlines()
                if ln.startswith("EXITBLOCK ")), "")
            if block is None:
                raise SetupError("%s: no EXITBLOCK line from the host" % image)
            reason, code = block
            if reason == ADP_STOPPED_APPLICATION_EXIT and code == ABORT_CODE:
                return {"status": "FAIL", "attempts": attempt,
                        "program_log": program_log, "settle_ms": settle_ms,
                        "desync_events": desync_events, "link": "alive",
                        "raw_exitblock": raw,
                        "error": "abort path committed code %d: the power "
                                 "action was not taken" % ABORT_CODE}
            return {"status": "FAIL", "attempts": attempt,
                    "program_log": program_log, "settle_ms": settle_ms,
                    "desync_events": desync_events, "link": "alive",
                    "raw_exitblock": raw,
                    "error": "unexpected EXIT_BLOCK reason=0x%x code=%d"
                             % (reason, code)}
        except DesyncError as exc:
            setattr(board, "programmed", False)
            desync_events.append("attempt %d: %s" % (attempt, exc))
            if attempt < cfg["max_reburn"]:
                continue
            return {"status": "DESYNC", "attempts": attempt,
                    "program_log": program_log, "settle_ms": settle_ms,
                    "desync_events": desync_events, "raw_exitblock": "",
                    "error": str(exc)}
    raise SetupError("%s: no result after %d attempts"
                     % (image, cfg["max_reburn"]))


# ---------------------------------------------------------------------------
# Staging (Process-07 §5d: minimal payload, one attempt directory)
# ---------------------------------------------------------------------------
def _next_attempt(remote: str, date: str) -> int:
    import re
    import subprocess
    res = subprocess.run(
        ["ssh", remote, 'ls -1 "$HOME"/fpga 2>/dev/null | grep -E '
         "'^%s-[0-9]+-%s$'" % (TASK, date)],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    pattern = re.compile(r"^%s-(\d+)-%s$" % (re.escape(TASK),
                                             re.escape(date)))
    used = [int(m.group(1)) for m in
            (pattern.match(line) for line in res.stdout.decode().split())
            if m]
    return max(used, default=0) + 1


def stage_payload(board_dir: Board, files: dict, readme: str) -> None:
    for src, name in files.items():
        board_dir.stage(Path(src), name)
    import os
    tmp = Path("/tmp/opencode/%s/README-%d" % (TASK, os.getpid()))
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(readme, encoding="utf-8")
    board_dir.stage(tmp, "README")


def make_readme(files: dict, cases=None) -> str:
    lines = ["task=%s" % TASK]
    for src, name in files.items():
        lines.append("payload=%s md5=%s" % (name, md5(Path(src).read_bytes())))
    cfx = sorted({CASE_INDEX[c][0] for c in (cases or ALL_CASES)})
    lines.append("purpose=cfx board probe (%s): hmon +0x2000 load -> "
                 "VERSION/MAILBOX release -> EXIT_BLOCK/SIGNATURE; halt cases "
                 "write a marker before the stop write" % ",".join(cfx))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Selftest (no board, no ssh)
# ---------------------------------------------------------------------------
class _FakeBoard:
    def __init__(self, script):
        self.script = list(script)
        self.programmed = False
        self.calls = []

    def reburn(self, vivado_lab, tcl, bit, tag):
        self.calls.append(("reburn", tag))
        return "program-%s.log" % tag

    def settle(self, *a, **k):
        self.calls.append(("settle", k.get("profile")))
        return 11.0

    def probe_version(self, *a, **k):
        self.calls.append(("probe", k.get("expect_zero")))
        return b"\x00" * 8

    def load(self, *a, **k):
        item = self.script.pop(0) if self.script else b"ZERO" * 16
        if isinstance(item, Exception):
            raise item
        import types
        if item == b"TIMEOUT":
            return types.SimpleNamespace(returncode=3, stdout=b"", stderr=b"")
        return types.SimpleNamespace(
            returncode=0, stdout=b"EXITBLOCK " + item.hex().encode() + b"\n",
            stderr=b"")

    def read_sram(self, *a, **k):
        item = self.script.pop(0) if self.script else b"\x00" * 8
        if isinstance(item, Exception):
            raise item
        return item


def _cfg(**over):
    cfg = {"vivado_lab": "vivado_lab", "program_tcl": "program.tcl",
           "bit_name": "bit", "host_remote": "./host", "tty": "/dev/null",
           "baud": 115200, "uart_timeout_ms": 10, "load_timeout_ms": 10,
           "proc_timeout_s": 10, "max_reburn": 3, "case_timeout_s": 1,
           "settle_timeout_ms": 1000, "settle_interval_ms": 10}
    cfg.update(over)
    return cfg


def selftest() -> int:
    import board_vast_smoke as S
    ok = True

    def expect(name, cond, actual=None):
        nonlocal ok
        if cond:
            print("  [PASS] %s" % name)
        else:
            ok = False
            print("  [FAIL] %s: actual=%r" % (name, actual))

    block = (ADP_STOPPED_APPLICATION_EXIT.to_bytes(8, "big")
             + (0).to_bytes(8, "big"))
    for cfx, case_id, flip_slot in (("power", "arch-power-001", 11),
                                    ("hmon", "arch-hmon-001", 15),
                                    ("hmon", "arch-hmon-002", 1)):
        want = expected_signature(case_id)
        fb = _FakeBoard([block, want])
        rec = S.run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                         expect_sig=want, tag="sig-pass-%s" % case_id)
        expect("%s signature PASS (%d B)" % (case_id, len(want)),
               rec["status"] == "PASS", rec["status"])
        expect("%s raw EXITBLOCK captured" % case_id,
               (rec.get("raw_exitblock") or "").startswith("EXITBLOCK "),
               rec.get("raw_exitblock"))

        bad = bytearray(want)
        bad[flip_slot * 8 + 7] ^= 0x1
        fb = _FakeBoard([block, bytes(bad)])
        rec = S.run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                         expect_sig=want, tag="sig-fail-%s" % case_id)
        expect("%s flipped slot %d FAIL" % (case_id, flip_slot),
               rec["status"] == "FAIL", rec["status"])
        expect("%s FAIL names byte %d" % (case_id, flip_slot * 8 + 7),
               ("sig[%d]" % (flip_slot * 8 + 7)) in rec["error"],
               rec["error"])

    marker = _power_gen().BOARD_HALT_MARK.to_bytes(8, "big")
    fb = _FakeBoard([b"TIMEOUT", marker])
    rec = run_halt_case(fb, _cfg(), image="a.bin", tag="halt-pass")
    expect("halted core + marker HALTED", rec["status"] == "HALTED",
           rec["status"])
    expect("halt marker captured", rec.get("halt_marker") ==
           _power_gen().BOARD_HALT_MARK, rec.get("halt_marker"))

    fb = _FakeBoard([b"TIMEOUT", b"\x00" * 8])
    rec = run_halt_case(fb, _cfg(), image="a.bin", tag="halt-nomark")
    expect("halt without marker FAIL", rec["status"] == "FAIL", rec["status"])

    abort = (ADP_STOPPED_APPLICATION_EXIT.to_bytes(8, "big")
             + ABORT_CODE.to_bytes(8, "big"))
    fb = _FakeBoard([abort])
    rec = run_halt_case(fb, _cfg(), image="a.bin", tag="halt-abort")
    expect("abort code 126 FAIL", rec["status"] == "FAIL", rec["status"])

    # 注册表：两 cfx 的用例都能在 --list 的同一张表里解析。
    expect("registry covers power+hmon",
           {CASE_INDEX[c][0] for c in ALL_CASES} == {"power", "hmon"},
           sorted({CASE_INDEX[c][0] for c in ALL_CASES}))
    expect("halt cases come last",
           list(ALL_CASES) == ([c for c in ALL_CASES
                                if CASE_INDEX[c][1] == "signature"]
                               + [c for c in ALL_CASES
                                  if CASE_INDEX[c][1] == "halt"]),
           ALL_CASES)

    print("board_cfx_run: selftest %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--case", default=",".join(ALL_CASES),
                    help="comma list of %s" % ",".join(ALL_CASES))
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--build-only", default=None,
                    help="build the payloads into this directory and stop")
    ap.add_argument("--sim-preflight", default=None, metavar="SIM",
                    help="build the semihosting variant and validate the slot "
                         "bodies in this chipyard simulator before hardware")
    ap.add_argument("--remote", default="fire")
    ap.add_argument("--board-dir", default=None,
                    help="~/fpga/<task>-<attempt>-<date> (required to run)")
    ap.add_argument("--attempt", type=int, default=None)
    ap.add_argument("--date", default=None)
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--load-timeout-ms", type=int, default=60000)
    ap.add_argument("--proc-timeout-s", type=int, default=120)
    ap.add_argument("--case-timeout-s", type=int, default=120)
    ap.add_argument("--bit", default=str(DEFAULT_BIT))
    ap.add_argument("--bit-name", default="top_genesys2_vast_50mhz.bit")
    ap.add_argument("--program-tcl",
                    default=str(REPO / "fpga/genesys2/program.tcl"))
    ap.add_argument("--vivado-lab", default=DEFAULT_VIVADO_LAB)
    ap.add_argument("--host", default=str(DEFAULT_HOST))
    ap.add_argument("--max-reburn", type=int, default=3)
    ap.add_argument("--settle-timeout-ms", type=int, default=120000)
    ap.add_argument("--settle-interval-ms", type=int, default=20)
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    if args.list:
        for name in ALL_CASES:
            cfx, kind = CASE_INDEX[name]
            print("%-16s %-6s %s" % (name, cfx, kind))
        return 0
    if args.selftest:
        return selftest()

    cases = [c.strip() for c in args.case.split(",") if c.strip()]
    unknown = [c for c in cases if c not in ALL_CASES]
    if unknown:
        print("board_cfx_run: unknown case(s) %s" % unknown, file=sys.stderr)
        return 2
    if cases != ([c for c in cases if CASE_INDEX[c][1] == "signature"]
                 + [c for c in cases if CASE_INDEX[c][1] == "halt"]):
        print("board_cfx_run: halt cases must come last (got %s)"
              % cases, file=sys.stderr)
        return 2
    import paths
    work = Path(args.work_dir or args.build_only) if (
        args.work_dir or args.build_only) else Path(
        paths.test_artifacts_dir()) / "arch" / "cfx_board"
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    if args.sim_preflight:
        sim = Path(args.sim_preflight)
        if not sim.is_file():
            print("board_cfx_run: SETUP ERROR: missing simulator %s" % sim,
                  file=sys.stderr)
            return 2
        try:
            return sim_preflight(sim, work / "sim-preflight", cases)
        except SetupError as exc:
            print("board_cfx_run: SETUP ERROR: %s" % exc, file=sys.stderr)
            return 2
    try:
        built = {}
        for case_id in cases:
            built[case_id] = build(case_id, work / case_id)
        if args.build_only:
            for case_id, path in built.items():
                print("BUILT %-16s %s" % (case_id, path))
            return 0
        import datetime
        date = args.date or datetime.date.today().isoformat()
        board_dir = args.board_dir
        if not board_dir:
            attempt = args.attempt or _next_attempt(args.remote, date)
            board_dir = "~/fpga/%s-%d-%s" % (TASK, attempt, date)
        host_bin = Path(args.host)
        bit = Path(args.bit)
        tcl = Path(args.program_tcl)
        for path, what in ((host_bin, "host tool"), (bit, "bitstream"),
                           (tcl, "program.tcl")):
            if not path.is_file():
                raise SetupError("missing %s: %s" % (what, path))
        import board_vast_smoke as S
        for case_id, path in built.items():
            S.check_image_size(path)
    except SetupError as exc:
        print("board_cfx_run: SETUP ERROR: %s" % exc, file=sys.stderr)
        return 2

    board = Board(args.remote, board_dir)
    board.make_dir()
    files = {str(bit): args.bit_name, str(host_bin): host_bin.name,
             str(tcl): tcl.name}
    for case_id, path in built.items():
        files[str(path)] = "%s.bin" % case_id
    stage_payload(board, files, make_readme(files, cases))

    cfg = {"vivado_lab": args.vivado_lab, "program_tcl": tcl.name,
           "bit_name": args.bit_name,
           "host_remote": "./%s" % host_bin.name, "tty": args.tty,
           "baud": args.baud, "uart_timeout_ms": args.uart_timeout_ms,
           "load_timeout_ms": args.load_timeout_ms,
           "proc_timeout_s": args.proc_timeout_s,
           "case_timeout_s": args.case_timeout_s,
           "max_reburn": args.max_reburn,
           "settle_timeout_ms": args.settle_timeout_ms,
           "settle_interval_ms": args.settle_interval_ms}
    records = []
    failed = False
    raw_dir = work / "board_raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for case_id in cases:
        image = "%s.bin" % case_id
        try:
            if CASE_INDEX[case_id][1] == "signature":
                rec = S.run_case(board, cfg, image=image, expect_exit=0,
                                 expect_sig=expected_signature(case_id),
                                 tag=case_id)
            else:
                rec = run_halt_case(board, cfg, image=image, tag=case_id)
        except SetupError as exc:
            print("board_cfx_run: SETUP ERROR: %s" % exc, file=sys.stderr)
            return 2
        rec["case"] = case_id
        records.append(rec)
        raw_line = rec.get("raw_exitblock") or ""
        (raw_dir / ("%s.txt" % case_id)).write_text(
            "status=%s attempts=%d link=%s marker=%r\n%s\n"
            % (rec["status"], rec["attempts"], rec.get("link", ""),
               rec.get("halt_marker"), raw_line or "(no EXITBLOCK line)"),
            encoding="utf-8")
        print("[%s] %-16s attempts=%d%s%s"
              % (rec["status"], case_id, rec["attempts"],
                 (" link=%s" % rec["link"]) if rec.get("link") else "",
                 (" marker=%#x" % rec["halt_marker"])
                 if rec.get("halt_marker") is not None else
                 (" | " + rec["error"]) if rec.get("error") else ""))
        if raw_line:
            print("        %s  (saved to board_raw/%s.txt)" % (raw_line,
                                                              case_id))
        if rec["status"] not in ("PASS", "HALTED"):
            failed = True
    if args.json_out:
        out = []
        for rec in records:
            item = dict(rec)
            if isinstance(item.get("sig"), (bytes, bytearray)):
                item["sig"] = item["sig"].hex()
            out.append(item)
        Path(args.json_out).write_text(json.dumps(out, indent=2) + "\n")
    print("board_cfx_run: %d case(s), %s"
          % (len(records), "FAIL" if failed else "PASS"))
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SetupError as exc:
        print("board_cfx_run: SETUP ERROR: %s" % exc, file=sys.stderr)
        sys.exit(2)
