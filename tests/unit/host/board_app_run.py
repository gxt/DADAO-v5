#!/usr/bin/env python3
"""board_app_run -- run arbitrary Tiny programs on the real Genesys2 board.

`board_inst_run.py` only knows `tests/inst` `.S` carriers (macro layer).  This
runner is the generic path demanded for M19: Embench, ansibench, the picolibc
self-tests and the two probes are ordinary ELFs, so the board input is a
**flat image** (`llvm-objcopy -O binary`, loaded at `SRAM + 0x2000`) plus the
values the program is expected to produce.

Per case the wire protocol is shared with `board_inst_run.py` through
`board_common.py` (reshape/reset, clear `tohost`/`fromhost`, a zero `VERSION`
probe, `--load`, a separate `--read`, DESYNC retry) -- one implementation so
the two runners cannot drift.

Case verdicts
-------------
* ``PASS``    : every supplied expectation matches;
* ``FAIL``    : the guest completed with a clean link but a value differs
                (exit code / console bytes / signature bytes);
* ``DESYNC``  : transport lost frame sync on every attempt (re-programmed up to
                ``--max-reburn`` times); never reported as a case failure;
* ``TIMEOUT`` : the link is alive but the guest neither exited nor answered
                within the per-case budget (an application hang, not a value
                mismatch).

Manifest (one case per line, TAB separated, ``#`` starts a comment)::

    name<TAB>image.bin<TAB>exit=0<TAB>console=<path|-><TAB>sig=<off>:<len>:<path>|<->

* ``exit`` defaults to ``0``; range 0..255;
* ``console`` is a file with the exact expected console bytes; ``-`` = empty
  (omit the field to skip the console comparison);
* ``sig`` is an SRAM read at ``off`` (hex, e.g. ``0x1000``) for ``len`` bytes,
  compared with the file (``-`` = no signature read);
* ``timeout_s=N`` overrides ``--proc-timeout-s`` for that case;
* paths are relative to the manifest file.

Sim oracle -> expectation
-------------------------
``--gen-expect`` runs the **simulation** ELF on QEMU (`-semihosting-config
enable=on,target=native`, the L0/L1 oracle) and writes the exact console bytes:
the guest exit code is QEMU's process status.  ``--flat-elf`` is the ELF that
is ``objcopy``-ed into the loaded image (default: the same sim ELF; for an
inst carrier pass the ``-defsym DADAO_SEMIHOST_TOHOST=1`` build).  Example::

    board_app_run.py --gen-expect --name embench-crc32 \
        --sim-elf build/crc32.sim.elf --flat-elf build/crc32.board.elf \
        --flat-out cases/embench-crc32.bin --out-dir cases

A chipyard (Verilator) run can be converted the same way: the console is the
``+semiout`` file and the guest exit code is the ``host exit status`` field of
the harness's ``[WumingSemi] SYS_EXIT(...)`` line.  Use
``--from-chipyard-semiout`` + ``--from-chipyard-log``; an inst signature is
byte-identical to that console stream (``SIG_DUMP``), for applications it is
whatever the program stores at the requested SRAM offset.

Selftest
--------
``--selftest`` drives `run_loaded_case` with a scripted fake board: PASS,
FAIL (exit/console/signature), DESYNC (unrecovered and recovered on the third
attempt) and TIMEOUT.  It also proves the reachable-FAIL path (one flipped
expected signature byte) and that a wrong baud is DESYNC, not FAIL -- all
without the board or ssh.

Exit status: 0 iff every case PASS (selftest: every scenario behaved as
declared); 1 if any FAIL/DESYNC/TIMEOUT; 2 setup error.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools" / "infra"))
sys.path.insert(0, str(REPO / "tests" / "shared"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import signature  # noqa: E402
from board_common import (  # noqa: E402
    Board, DesyncError, RemoteTimeout, SetupError, board_lock, md5,
    run_loaded_case,
)

DEFAULT_HOST = REPO / ".work/build/host/dadao_tsi_host"
DEFAULT_VIVADO_LAB = "/tools/Xilinx/2025.1.1/Vivado_Lab/bin/vivado_lab"
SRAM_SIZE = 0x40000
NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*$")
_SYS_EXIT_RE = re.compile(
    r"\[WumingSemi\] SYS_EXIT\(0x[0-9a-fA-F]+\) reason=0x([0-9a-fA-F]+) "
    r"code=0x([0-9a-fA-F]+) cycle=(\d+) -> host exit status (-?\d+)")


# ---------------------------------------------------------------------------
# Case specification
# ---------------------------------------------------------------------------
@dataclass
class Case:
    name: str
    image: Path
    want_exit: int = 0
    want_console: bytes | None = None
    want_sig: bytes | None = None
    sig_off: int = 0
    timeout_s: int | None = None

    @property
    def sig_len(self) -> int:
        return len(self.want_sig) if self.want_sig is not None else 0


def _read_blob(path: Path, what: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise SetupError(f"{what}: cannot read {path}: {exc}") from exc


def _parse_int(value: str, base: int, where: str) -> int:
    try:
        return int(value, base)
    except ValueError as exc:
        raise SetupError(f"{where}: not an integer: {value!r}") from exc


def parse_manifest(path: Path) -> list[Case]:
    """Parse the TAB-separated manifest; unknown/malformed fields are fatal."""
    try:
        lines = path.read_text().splitlines()
    except OSError as exc:
        raise SetupError(f"cannot read manifest {path}: {exc}") from exc
    cases: list[Case] = []
    names: set[str] = set()
    for lineno, raw in enumerate(lines, 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        fields = [f.strip() for f in line.split("\t")]
        if len(fields) < 2:
            raise SetupError(f"{path}:{lineno}: expected 'name<TAB>image'")
        name, image = fields[0], fields[1]
        if not NAME_RE.match(name):
            raise SetupError(f"{path}:{lineno}: bad case name {name!r}")
        if name in names:
            raise SetupError(f"{path}:{lineno}: duplicate case name {name}")
        names.add(name)
        case = Case(name=name, image=(path.parent / image).resolve())
        if not case.image.is_file():
            raise SetupError(f"{path}:{lineno}: missing image {case.image}")
        for field_text in fields[2:]:
            if not field_text:
                continue
            key, sep, value = field_text.partition("=")
            if not sep:
                raise SetupError(f"{path}:{lineno}: bad field {field_text!r}")
            if key == "exit":
                case.want_exit = _parse_int(value, 0, f"{path}:{lineno}")
                if not 0 <= case.want_exit <= 255:
                    raise SetupError(f"{path}:{lineno}: exit outside 0..255")
            elif key == "console":
                case.want_console = b"" if value == "-" else _read_blob(
                    (path.parent / value).resolve(), f"{path}:{lineno}: console")
            elif key == "sig":
                if value == "-":
                    continue
                parts = value.split(":", 2)
                if len(parts) != 3:
                    raise SetupError(f"{path}:{lineno}: sig must be off:len:path")
                case.sig_off = _parse_int(parts[0], 0, f"{path}:{lineno}")
                length = _parse_int(parts[1], 10, f"{path}:{lineno}")
                case.want_sig = _read_blob(
                    (path.parent / parts[2]).resolve(), f"{path}:{lineno}: sig")
                if length != len(case.want_sig):
                    raise SetupError(
                        f"{path}:{lineno}: sig length {length} != file "
                        f"{len(case.want_sig)} bytes")
                if length <= 0 or case.sig_off < 0:
                    raise SetupError(f"{path}:{lineno}: bad sig range")
                if case.sig_off % 4:
                    raise SetupError(f"{path}:{lineno}: sig offset runs "
                                     f"must be 4-byte aligned")
                if case.sig_off + length > SRAM_SIZE:
                    raise SetupError(f"{path}:{lineno}: sig outside SRAM")
            elif key == "timeout_s":
                case.timeout_s = _parse_int(value, 10, f"{path}:{lineno}")
                if case.timeout_s <= 0:
                    raise SetupError(f"{path}:{lineno}: timeout_s must be > 0")
            else:
                raise SetupError(f"{path}:{lineno}: unknown field {key!r}")
        cases.append(case)
    if not cases:
        raise SetupError(f"{path}: no cases")
    return cases


# ---------------------------------------------------------------------------
# Verdict
# ---------------------------------------------------------------------------
def _first_diff(got: bytes, want: bytes) -> int:
    return next((i for i, (a, b) in enumerate(zip(got, want)) if a != b),
                min(len(got), len(want)))


def classify(run, case: Case) -> tuple[str, str]:
    """Map one `CaseRun` to (status, detail) using the supplied expectations."""
    if run.status == "DESYNC":
        return "DESYNC", "link desync: " + run.error
    if run.status == "TIMEOUT":
        return "TIMEOUT", run.error
    problems = []
    if run.exit != case.want_exit:
        problems.append(f"exit {run.exit} != {case.want_exit}")
    if case.want_console is not None and run.console != case.want_console:
        problems.append("console differs at byte "
                        f"{_first_diff(run.console, case.want_console)} "
                        f"({len(run.console)}B vs {len(case.want_console)}B)")
    if case.want_sig is not None and run.sig != case.want_sig:
        problems.append("signature differs at byte "
                        f"{_first_diff(run.sig, case.want_sig)}")
    return ("PASS", "") if not problems else ("FAIL", "; ".join(problems))


# ---------------------------------------------------------------------------
# Sim oracle -> expectation
# ---------------------------------------------------------------------------
def _objcopy(objcopy: Path, elf: Path, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run([str(objcopy), "-O", "binary", str(elf), str(out)],
                         capture_output=True, text=True)
    if res.returncode != 0:
        raise SetupError(f"objcopy {elf} failed: {res.stderr[-400:]}")


def gen_expect(args) -> int:
    name = args.name
    if not name:
        raise SetupError("--gen-expect needs --name")
    if not NAME_RE.match(name):
        raise SetupError(f"--name {name!r} must match {NAME_RE.pattern}")
    outdir = Path(args.out_dir) if args.out_dir else Path(".")
    console_out = (Path(args.console_out) if args.console_out
                   else outdir / f"{name}.console")
    console_out.parent.mkdir(parents=True, exist_ok=True)
    if args.from_chipyard_semiout:
        if not args.from_chipyard_log:
            raise SetupError("--from-chipyard-semiout needs --from-chipyard-log")
        if not args.flat_elf:
            raise SetupError("--from-chipyard-semiout needs --flat-elf "
                             "(a chipyard log is not an ELF)")
        semi = Path(args.from_chipyard_semiout)
        blob = _read_blob(semi, "chipyard semiout")
        log = Path(args.from_chipyard_log).read_text(errors="replace")
        matches = _SYS_EXIT_RE.findall(log)
        if not matches:
            raise SetupError("chipyard log has no SYS_EXIT verdict line")
        rc = int(matches[-1][3])
    else:
        if not args.sim_elf:
            raise SetupError("--gen-expect needs --sim-elf or --from-chipyard-semiout")
        sim = Path(args.sim_elf)
        if not sim.is_file():
            raise SetupError(f"missing --sim-elf {sim}")
        bootrom = Path(args.bootrom) if args.bootrom else (
            paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin")
        if not bootrom.is_file():
            raise SetupError(f"missing bootrom {bootrom}")
        qemu = Path(args.llvm_mc_dir or paths.host_toolchain_bin()) / "qemu-system-dadao"
        if not qemu.is_file():
            raise SetupError(f"missing qemu {qemu}")
        rc, blob, _ = signature.capture(
            "qemu", image=sim, bootrom=bootrom, out=console_out,
            log=console_out.with_suffix(console_out.suffix + ".qemu.log"),
            timeout=args.qemu_timeout, qemu=qemu)
        if rc == -2:
            raise SetupError(f"QEMU oracle timed out after {args.qemu_timeout}s")
        if rc < 0:
            raise SetupError(f"QEMU oracle died by signal (rc={rc})")
    console_out.write_bytes(blob)

    image = Path(args.flat_elf or args.sim_elf or args.from_chipyard_semiout)
    flat = Path(args.flat_out) if args.flat_out else outdir / f"{name}.bin"
    objcopy = Path(args.objcopy or (Path(args.llvm_mc_dir or paths.host_toolchain_bin())
                                    / "llvm-objcopy"))
    if not objcopy.is_file():
        raise SetupError(f"missing objcopy {objcopy}")
    _objcopy(objcopy, image, flat)

    fields = [name, str(flat), f"exit={rc}", f"console={console_out}"]
    print("\t".join(fields))
    return 0


# ---------------------------------------------------------------------------
# Fake board for the offline selftest
# ---------------------------------------------------------------------------
class FakeBoard:
    """Scriptable stand-in for `board_common.Board` (no ssh, no hardware)."""

    def __init__(self, *, console=b"", exit_code=0, sig=b"", desync_loads=0,
                 timeout_loads=0, probe_fails_after_timeout=False,
                 load_stderr=b"", settle_fails=False,
                 timeout_stdout=b"", timeout_stderr=b""):
        self.console = console
        self.exit_code = exit_code
        self.sig = sig
        self.desync_left = desync_loads
        self.timeout_left = timeout_loads
        self.probe_fails_after_timeout = probe_fails_after_timeout
        self.load_stderr = load_stderr
        self.settle_fails = settle_fails
        self.timeout_stdout = timeout_stdout
        self.timeout_stderr = timeout_stderr
        self.seen_timeout = False
        self.programmed = False
        self.last_settle_ms = None
        self.calls: list = []

    def reburn(self, vivado_lab, tcl, bit, tag):
        self.calls.append(("reburn", tag))
        return f"program-{tag}.log"

    def settle(self, host, tty, baud, timeout_ms, settle_timeout_ms=120000,
               settle_interval_ms=20):
        self.calls.append(("settle",))
        if self.settle_fails:
            raise DesyncError("uart: receive timed out (settle probe)")
        self.last_settle_ms = 42.0
        return self.last_settle_ms

    def clear_tohost(self, host, tty, baud, timeout_ms):
        self.calls.append(("clear_tohost", baud))

    def probe_version(self, host, tty, baud, timeout_ms, expect_zero=True):
        self.calls.append(("probe", expect_zero))
        if self.probe_fails_after_timeout and self.seen_timeout:
            raise DesyncError("uart: receive timed out")
        return b"\x00" * 8

    def drain_tty(self, tty, baud):
        self.calls.append(("drain",))

    def load(self, host, tty, baud, image, timeout_ms, proc_timeout_s,
             rearm=False):
        self.calls.append(("load", image, rearm))
        if self.desync_left > 0:
            self.desync_left -= 1
            raise DesyncError("uart: receive timed out")
        if self.timeout_left > 0:
            self.timeout_left -= 1
            self.seen_timeout = True
            raise RemoteTimeout("guest did not finish within 3s",
                                self.timeout_stdout, self.timeout_stderr)
        return SimpleNamespace(stdout=self.console, stderr=self.load_stderr,
                               returncode=self.exit_code)

    def read_sram_multi(self, host, tty, baud, reads, timeout_ms,
                        proc_timeout_s):
        self.calls.append(("read_multi", tuple(reads)))
        return {offset: self.sig[:length] for offset, length in reads}

    def read_sram(self, host, tty, baud, offset, length, timeout_ms,
                  proc_timeout_s):
        self.calls.append(("read", offset, length))
        return self.sig


def _selftest_case(name="case", image=Path("case.bin"), **kw) -> Case:
    return Case(name=name, image=image, **kw)


def selftest() -> int:
    checks = 0
    fails = 0

    def expect(label, ok, detail=""):
        nonlocal checks, fails
        checks += 1
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}"
              + ("" if ok else f": {detail}"))
        if not ok:
            fails += 1

    def run(board, case, sig_read=True):
        cfg = {"vivado_lab": "vivado_lab", "program_tcl": "program.tcl",
               "bit_name": "x.bit", "host_remote": "./host", "tty": "/dev/ttyUSB0",
               "baud": 115200, "uart_timeout_ms": 1000,
               "load_timeout_ms": 1000, "proc_timeout_s": 10,
               "settle_timeout_ms": 120000, "settle_interval_ms": 20,
               "max_reburn": 3}
        return run_loaded_case(
            board, cfg, image=f"{case.name}.bin", tag=case.name,
            sig_read=(case.sig_off, case.sig_len) if (sig_read and case.want_sig) else None)

    # 1. all expectations match -> PASS; protocol order + separate read
    console, sig = b"hello\n", bytes(range(16))
    board = FakeBoard(console=console, sig=sig)
    case = _selftest_case(want_console=console, want_sig=sig, sig_off=0x1000)
    run_result = run(board, case)
    status, detail = classify(run_result, case)
    expect("pass: status", status == "PASS", detail)
    expect("pass: one attempt", run_result.attempts == 1, run_result.attempts)
    expect("pass: protocol order",
           [c[0] for c in board.calls] == ["reburn", "settle", "clear_tohost",
                                           "probe", "load", "read_multi"],
           board.calls)
    expect("pass: load image flat @ staged name",
           board.calls[4][1] == "case.bin", board.calls)
    expect("pass: read at sig offset",
           board.calls[5] == ("read_multi", ((0x1000, len(sig)),)), board.calls)
    expect("pass: first release is not a re-arm", board.calls[4][2] is False,
           board.calls[4])

    # 2. wrong exit -> FAIL
    board = FakeBoard(console=console, exit_code=3, sig=sig)
    case = _selftest_case(want_console=console, want_exit=0, want_sig=sig)
    status, detail = classify(run(board, case), case)
    expect("fail: exit", status == "FAIL" and "exit 3" in detail, (status, detail))

    # 3. wrong console -> FAIL
    board = FakeBoard(console=b"hellO\n", sig=sig)
    case = _selftest_case(want_console=console, want_sig=sig)
    status, detail = classify(run(board, case), case)
    expect("fail: console", status == "FAIL" and "console differs" in detail,
           (status, detail))

    # 4. one flipped expected signature byte -> reachable FAIL
    flipped = bytearray(sig)
    flipped[7] ^= 0xFF
    board = FakeBoard(console=console, sig=sig)
    case = _selftest_case(want_console=console, want_sig=bytes(flipped))
    status, detail = classify(run(board, case), case)
    expect("fail: signature byte 7",
           status == "FAIL" and "byte 7" in detail, (status, detail))

    # 5. wrong baud / transport error -> DESYNC (not FAIL), 3 attempts
    board = FakeBoard(desync_loads=99)
    case = _selftest_case()
    run_result = run(board, case)
    status, detail = classify(run_result, case)
    expect("desync: status", status == "DESYNC", (status, detail))
    expect("desync: max-reburn attempts", run_result.attempts == 3,
           run_result.attempts)
    expect("desync: three logged events",
           len(run_result.desync_events) == 3, run_result.desync_events)

    # 6. desync on attempts 1-2, clean on 3 -> PASS
    board = FakeBoard(console=console, sig=sig, desync_loads=2)
    case = _selftest_case(want_console=console, want_sig=sig)
    run_result = run(board, case)
    status, detail = classify(run_result, case)
    expect("desync recovered: PASS on attempt 3",
           status == "PASS" and run_result.attempts == 3, (status, detail))
    expect("desync recovered: 2 events", len(run_result.desync_events) == 2,
           run_result.desync_events)

    # 7. live link timeout -> TIMEOUT (not FAIL); the partial console/stderr
    # captured before the kill is preserved for the next investigation.
    board = FakeBoard(timeout_loads=1, timeout_stdout=b"partial-console",
                      timeout_stderr=b"dadao_tsi_host: rearm: ... cleared\n")
    case = _selftest_case()
    run_result = run(board, case)
    status, detail = classify(run_result, case)
    expect("timeout: status", status == "TIMEOUT", (status, detail))
    expect("timeout: drained tty before the live probe",
           ("drain",) in board.calls, board.calls)
    expect("timeout: partial console kept", run_result.console == b"partial-console",
           run_result.console)
    expect("timeout: partial stderr kept",
           b"rearm" in run_result.stderr, run_result.stderr)

    # 8. timeout with a dead link -> DESYNC
    board = FakeBoard(timeout_loads=99, probe_fails_after_timeout=True)
    run_result = run(board, _selftest_case())
    status, _detail = classify(run_result, _selftest_case())
    expect("timeout+dead link: DESYNC", status == "DESYNC", status)
    expect("timeout+dead link: 3 attempts", run_result.attempts == 3,
           run_result.attempts)

    # 9. non-zero rc with a transport marker on stderr -> DESYNC
    board = FakeBoard(exit_code=5, load_stderr=b"uart: receive timed out\n")
    run_result = run(board, _selftest_case())
    status, _detail = classify(run_result, _selftest_case())
    expect("load rc!=0 + transport marker: DESYNC", status == "DESYNC", status)
    expect("load rc!=0 + transport marker: 3 attempts",
           run_result.attempts == 3, run_result.attempts)

    # 9b. multi-release session: one bitstream for many cases; the second and
    # following releases use --rearm (no re-program).
    board = FakeBoard(console=console, sig=sig)
    c1 = _selftest_case(name="c1", want_console=console, want_sig=sig)
    c2 = _selftest_case(name="c2", want_console=console, want_sig=sig)
    r1, r2 = run(board, c1), run(board, c2)
    expect("multi: both cases PASS",
           classify(r1, c1)[0] == "PASS" and classify(r2, c2)[0] == "PASS",
           (classify(r1, c1), classify(r2, c2)))
    expect("multi: exactly one bitstream program",
           sum(1 for c in board.calls if c[0] == "reburn") == 1,
           board.calls)
    loads = [c for c in board.calls if c[0] == "load"]
    expect("multi: first fresh, second --rearm",
           [c[2] for c in loads] == [False, True], loads)
    expect("multi: settle probed only after the program",
           sum(1 for c in board.calls if c[0] == "settle") == 1, board.calls)
    expect("multi: settle time recorded on the fresh case only",
           r1.settle_ms == 42.0 and r2.settle_ms is None,
           (r1.settle_ms, r2.settle_ms))

    # 9c. a timeout drops the session: the next case must re-program
    board = FakeBoard(console=console, sig=sig)
    run(board, _selftest_case(name="ok1", want_console=console))
    board.timeout_left = 1
    r_hang = run(board, _selftest_case(name="hang"))
    r_after = run(board, _selftest_case(name="after", want_console=console))
    expect("timeout case is TIMEOUT", classify(r_hang, _selftest_case())[0]
           == "TIMEOUT", classify(r_hang, _selftest_case()))
    expect("timeout forces a re-program for the next case",
           sum(1 for c in board.calls if c[0] == "reburn") == 2, board.calls)
    loads = [c for c in board.calls if c[0] == "load"]
    expect("post-timeout case is fresh, not re-arm", loads[-1][2] is False, loads)
    expect("post-timeout case still PASS",
           classify(r_after, _selftest_case())[0] == "PASS",
           classify(r_after, _selftest_case()))

    # 9d. settle probe failure is a transport failure (DESYNC), never a silent
    # pass: a disabled/failing probe re-programs up to the cap and reports it.
    board = FakeBoard(settle_fails=True)
    run_result = run(board, _selftest_case())
    expect("settle failure: DESYNC", classify(run_result, _selftest_case())[0]
           == "DESYNC", classify(run_result, _selftest_case()))
    expect("settle failure: re-programmed max-reburn times",
           sum(1 for c in board.calls if c[0] == "reburn") == 3, board.calls)

    # 10. manifest parser: TAB fields, relative paths, `-` console, sig range
    import tempfile
    tmp_root = Path("/tmp/opencode/m19-fpga-011")
    tmp_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp_root) as td:
        root = Path(td)
        (root / "a.bin").write_bytes(b"A")
        (root / "a.console").write_bytes(b"out")
        (root / "a.sig").write_bytes(b"\x01\x02")
        (root / "m.tsv").write_text(
            "a\ta.bin\texit=0\tconsole=a.console\tsig=0x1000:2:a.sig\n"
            "b\ta.bin\texit=7\tconsole=-\n")
        cases = parse_manifest(root / "m.tsv")
        expect("manifest: two cases", len(cases) == 2, len(cases))
        expect("manifest: console + sig",
               cases[0].want_console == b"out" and cases[0].want_sig == b"\x01\x02"
               and cases[0].sig_off == 0x1000, cases[0])
        expect("manifest: empty console + exit override",
               cases[1].want_console == b"" and cases[1].want_exit == 7,
               (cases[1].want_console, cases[1].want_exit))
        bad = root / "bad.tsv"
        bad.write_text("a\ta.bin\tbogus=1\n")
        try:
            parse_manifest(bad)
            expect("manifest: unknown field rejected", False)
        except SetupError:
            expect("manifest: unknown field rejected", True)
        bad.write_text("a\ta.bin\tsig=0x3FFF0:64:a.sig\n")
        try:
            parse_manifest(bad)
            expect("manifest: sig outside SRAM rejected", False)
        except SetupError:
            expect("manifest: sig outside SRAM rejected", True)
        bad.write_text("a\ta.bin\tsig=0x1001:2:a.sig\n")
        try:
            parse_manifest(bad)
            expect("manifest: misaligned sig offset rejected", False)
        except SetupError:
            expect("manifest: misaligned sig offset rejected", True)
        bad.write_text("..\ta.bin\texit=0\n")
        try:
            parse_manifest(bad)
            expect("manifest: path-like case name rejected", False)
        except SetupError:
            expect("manifest: path-like case name rejected", True)

    # 11. Board.make_dir must let the remote shell expand `~`
    from board_common import Board
    captured = []

    def fake_ssh(cmd, timeout=None, cd=True):
        captured.append((cmd, cd))
        return SimpleNamespace(returncode=0, stderr=b"", stdout=b"")

    b = Board("fire", "~/fpga/case")
    b._ssh = fake_ssh
    b.make_dir()
    expect("board-dir ~ expands via $HOME (no cd prefix)",
           captured == [('mkdir -p "$HOME"/fpga/case', False)], captured)
    captured.clear()
    b = Board("fire", "/srv/fpga/case")
    b._ssh = fake_ssh
    b.make_dir()
    expect("board-dir absolute path quoted (no cd prefix)",
           captured == [("mkdir -p /srv/fpga/case", False)], captured)

    # 12. make_dir on a *nonexistent* dir: real shell, no board.  A fake `ssh`
    # shim in PATH runs the remote command locally, so before the m19-fpga-016
    # fix the `cd <dir> && mkdir` prefix fails => SetupError (reachable FAIL).
    with tempfile.TemporaryDirectory(dir=tmp_root) as td:
        shim = Path(td) / "ssh"
        shim.write_text('#!/bin/sh\nexec sh -c "$2"\n')
        shim.chmod(0o755)
        target = Path(td) / "board" / "newcase"
        old_path = os.environ["PATH"]
        os.environ["PATH"] = f"{td}:{old_path}"
        try:
            b = Board("local", str(target))
            try:
                b.make_dir()
            except SetupError:
                pass
            expect("board-dir nonexistent is created (mkdir -p, no cd)",
                   target.is_dir(), str(target))
        finally:
            os.environ["PATH"] = old_path

    # 12. Board.settle must really invoke the probe and parse its SETTLE line:
    # a no-op "fixed 0 wait" would return 0.0 instead of raising on no reply.
    def settle_board(stdout: bytes, rc: int = 0):
        board = Board("fire", "/srv/fpga/case")
        board._ssh = lambda cmd, timeout=None: SimpleNamespace(
            returncode=rc, stdout=stdout, stderr=b"")
        return board

    ok_board = settle_board(b"SETTLE 12 abcd\n")
    expect("settle: parses elapsed ms", ok_board.settle("./host", "/dev/tty", 115200,
                                                        1000) == 12.0,
           ok_board.last_settle_ms)
    try:
        settle_board(b"").settle("./host", "/dev/tty", 115200, 1000)
        expect("settle: no SETTLE line is DESYNC", False)
    except DesyncError:
        expect("settle: no SETTLE line is DESYNC", True)
    try:
        settle_board(b"", rc=3).settle("./host", "/dev/tty", 115200, 1000)
        expect("settle: host timeout rc=3 is DESYNC", False)
    except DesyncError:
        expect("settle: host timeout rc=3 is DESYNC", True)

    # 13. Board.stage: the image window applies to case payloads only.  The
    # real stage() is exercised (no ssh: _remote_md5 and subprocess.run are
    # replaced); a 2.3 MB host tool must upload, a 0x32001-byte payload must
    # not.  Injecting the old unconditional check (`if True:` in stage) makes
    # the host-tool assertion fail -- a reachable FAIL.
    with tempfile.TemporaryDirectory(dir=tmp_root) as td:
        root = Path(td)
        host = root / "dadao_tsi_host"
        host.write_bytes(b"\0" * 2_336_952)
        payload = root / "case.bin"
        payload.write_bytes(b"\0" * 0x1000)
        over = root / "over.bin"
        over.write_bytes(b"\0" * 0x32001)
        board = Board("fire", "/srv/fpga/case")
        board._remote_md5 = lambda name: "deadbeef"
        uploaded = []
        real_run = subprocess.run

        def fake_run(cmd, **kw):
            uploaded.append(cmd)
            return SimpleNamespace(returncode=0, stderr=b"", stdout=b"")

        subprocess.run = fake_run
        try:
            try:
                board.stage(host, host.name)
                board.stage(payload, "case.bin", check_window=True)
                ok = True
            except SetupError:
                ok = False
            expect("stage: host tool and small payload accepted", ok, uploaded)
            try:
                board.stage(over, "over.bin", check_window=True)
                over_rejected = False
            except SetupError:
                over_rejected = True
            expect("stage: over-window payload rejected", over_rejected,
                   over.stat().st_size)
        finally:
            subprocess.run = real_run

    print(f"SELFTEST: PASS={checks - fails} FAIL={fails}")
    return 0 if fails == 0 else 1


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", dest="manifest", default=None,
                    help="TAB-separated case manifest")
    ap.add_argument("--remote", default="fire", help="ssh alias of the burner host")
    ap.add_argument("--board-dir", default=None,
                    help="payload directory on the burner (Process-07 §5d layout)")
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--load-timeout-ms", type=int, default=60000)
    ap.add_argument("--proc-timeout-s", type=int, default=300,
                    help="per-case remote process budget")
    ap.add_argument("--bit", default=None, help="local bitstream to stage")
    ap.add_argument("--bit-name", default="top_genesys2_50mhz.bit",
                    help="bitstream file name used on the board")
    ap.add_argument("--program-tcl", default=str(REPO / "fpga/genesys2/program.tcl"))
    ap.add_argument("--vivado-lab", default=DEFAULT_VIVADO_LAB)
    ap.add_argument("--host", default=str(DEFAULT_HOST),
                    help="local dadao_tsi_host binary to stage")
    ap.add_argument("--work", default="/tmp/opencode/m19-fpga-011/build")
    ap.add_argument("--max-reburn", type=int, default=3)
    ap.add_argument("--settle-timeout-ms", type=int, default=120000,
                    help="poll-read deadline after a bitstream program")
    ap.add_argument("--settle-interval-ms", type=int, default=20,
                    help="sleep between settle probe attempts")
    ap.add_argument("--tag-prefix", default="",
                    help="prefix for the per-case reburn tag/log name "
                         "(keeps segment logs from overwriting each other)")
    ap.add_argument("--inject-sig-flip", type=int, default=None,
                    help="flip one expected signature byte (reachable-FAIL self-test)")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--selftest", action="store_true")
    # sim oracle -> expectation
    ap.add_argument("--gen-expect", action="store_true")
    ap.add_argument("--name", default=None)
    ap.add_argument("--sim-elf", default=None)
    ap.add_argument("--flat-elf", default=None,
                    help="ELF to objcopy (default: --sim-elf)")
    ap.add_argument("--flat-out", default=None)
    ap.add_argument("--console-out", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--bootrom", default=None)
    ap.add_argument("--qemu-timeout", type=int, default=300)
    ap.add_argument("--llvm-mc-dir", default=None, help="override tool bin directory")
    ap.add_argument("--objcopy", default=None)
    ap.add_argument("--from-chipyard-semiout", default=None)
    ap.add_argument("--from-chipyard-log", default=None)
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    if args.gen_expect:
        try:
            return gen_expect(args)
        except SetupError as exc:
            print(f"board_app_run: SETUP ERROR: {exc}", file=sys.stderr)
            return 2
    if not args.manifest:
        print("board_app_run: --list/--selftest/--gen-expect required",
              file=sys.stderr)
        return 2
    if not args.board_dir:
        print("board_app_run: --board-dir is required", file=sys.stderr)
        return 2

    try:
        cases = parse_manifest(Path(args.manifest))
    except SetupError as exc:
        print(f"board_app_run: SETUP ERROR: {exc}", file=sys.stderr)
        return 2

    host_bin = Path(args.host)
    if not host_bin.is_file():
        print(f"board_app_run: missing host tool: {host_bin}", file=sys.stderr)
        return 2
    bit = Path(args.bit) if args.bit else (
        REPO / "fpga/genesys2/out/top_genesys2_50mhz.bit")
    if not bit.is_file():
        print(f"board_app_run: missing bitstream: {bit} (pass --bit)",
              file=sys.stderr)
        return 2
    program_tcl = Path(args.program_tcl)
    if not program_tcl.is_file():
        print(f"board_app_run: missing program.tcl: {program_tcl}",
              file=sys.stderr)
        return 2

    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    cfg = {"vivado_lab": args.vivado_lab, "program_tcl": program_tcl.name,
           "bit_name": args.bit_name, "host_remote": f"./{host_bin.name}",
           "tty": args.tty, "baud": args.baud,
           "uart_timeout_ms": args.uart_timeout_ms,
           "load_timeout_ms": args.load_timeout_ms,
           "proc_timeout_s": args.proc_timeout_s,
           "max_reburn": args.max_reburn,
           "settle_timeout_ms": args.settle_timeout_ms,
           "settle_interval_ms": args.settle_interval_ms}

    board = Board(args.remote, args.board_dir)
    print(f"board_app_run: remote={args.remote} dir={args.board_dir} "
          f"tty={args.tty} baud={args.baud} cases={len(cases)}")
    try:
        board.make_dir()
        board.stage(host_bin, host_bin.name)
        board.stage(bit, args.bit_name)
        board.stage(program_tcl, program_tcl.name)
        zero = work / "zero8.bin"
        zero.write_bytes(b"\x00" * 8)
        board.stage(zero, "zero8.bin")
        for case in cases:
            board.stage(case.image, f"{case.name}.bin", check_window=True)
    except SetupError as exc:
        print(f"board_app_run: SETUP ERROR: {exc}", file=sys.stderr)
        return 2

    if args.inject_sig_flip is not None:
        target = next((c for c in cases if c.want_sig is not None), None)
        if target is None:
            print("board_app_run: --inject-sig-flip needs a case with sig=...",
                  file=sys.stderr)
            return 2
        if not 0 <= args.inject_sig_flip < len(target.want_sig):
            print("board_app_run: --inject-sig-flip outside the signature",
                  file=sys.stderr)
            return 2
        mutated = bytearray(target.want_sig)
        mutated[args.inject_sig_flip] ^= 0xFF
        target.want_sig = bytes(mutated)
        print(f"board_app_run: injected sig flip byte {args.inject_sig_flip} "
              f"into {target.name}")

    records = []
    total_start = time.time()
    # Hold the physical board for the whole batch (see board_common).
    with board_lock(board):
        for case in cases:
            started = time.time()
            rec = {"name": case.name, "image": str(case.image),
                   "status": "SETUP", "attempts": 0}
            try:
                run = run_loaded_case(
                    board,
                    dict(cfg, proc_timeout_s=case.timeout_s or cfg["proc_timeout_s"]),
                    image=f"{case.name}.bin", tag=f"{args.tag_prefix}{case.name}",
                    sig_read=(case.sig_off, case.sig_len)
                    if case.want_sig is not None else None)
            except SetupError as exc:
                print(f"board_app_run: SETUP ERROR: {exc}", file=sys.stderr)
                return 2
            status, detail = classify(run, case)
            rec.update({"status": status, "attempts": run.attempts,
                        "exit": run.exit, "want_exit": case.want_exit,
                        "console_len": len(run.console),
                        "console_md5": md5(run.console),
                        "stderr_len": len(run.stderr),
                        "sig_len": len(run.sig), "sig_md5": md5(run.sig),
                        "settle_ms": run.settle_ms,
                        "wall_s": round(time.time() - started, 2)})
            if case.want_console is not None:
                rec["want_console_len"] = len(case.want_console)
            if case.want_sig is not None:
                rec["want_sig_md5"] = md5(case.want_sig)
            if run.program_log:
                rec["program_log"] = run.program_log
            if run.desync_events:
                rec["desync_events"] = run.desync_events
            if detail:
                rec["detail"] = detail
            workdir = work / case.name
            workdir.mkdir(parents=True, exist_ok=True)
            (workdir / "console.bin").write_bytes(run.console)
            if run.stderr:
                # Keep the host-side diagnostics of a TIMEOUT/DESYNC attempt: the
                # partial console alone cannot tell "guest hung" from "host died".
                (workdir / "stderr.txt").write_bytes(run.stderr)
            if case.want_sig is not None:
                (workdir / "sig.bin").write_bytes(run.sig)
            line = (f"[{status:6s}] {case.name} exit={run.exit}/{case.want_exit} "
                    f"console={len(run.console)}B md5={md5(run.console)[:8]} "
                    f"sig={len(run.sig)}B attempts={run.attempts} "
                    f"wall={rec['wall_s']}s")
            if detail:
                line += f" | {detail}"
            print(line, flush=True)
            records.append(rec)

    elapsed = time.time() - total_start
    counts = {s: sum(1 for r in records if r["status"] == s)
              for s in ("PASS", "FAIL", "DESYNC", "TIMEOUT")}
    programs = sum(1 for r in records if r.get("program_log"))
    settles = [r["settle_ms"] for r in records if r.get("settle_ms") is not None]
    print(f"SUMMARY: PASS={counts['PASS']}/{len(records)} FAIL={counts['FAIL']} "
          f"DESYNC={counts['DESYNC']} TIMEOUT={counts['TIMEOUT']} "
          f"wall={elapsed:.1f}s")
    print(f"BITSTREAM: programs={programs}/{len(records)} "
          f"settle_ms={','.join(f'{ms:.0f}' for ms in settles) if settles else '-'} "
          f"(cases after the first use --rearm)")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(
            {"records": records, "elapsed_s": round(elapsed, 2), "counts": counts},
            indent=2) + "\n")
    return 0 if counts["PASS"] == len(records) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SetupError as exc:
        print(f"board_app_run: SETUP ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
