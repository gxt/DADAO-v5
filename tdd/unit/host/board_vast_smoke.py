#!/usr/bin/env python3
"""board_vast_smoke -- one-shot Kaiwu-Vast FPGA platform smoke test.

M22 uses this to prove that the **platform** works on the
Genesys2 board: TSI loads a minimal ELF into the hmon 64 KiB SRAM, the Vast
power stub's `VERSION`/`MAILBOX` handshake releases the core, the payload
writes a signature and an `EXIT_BLOCK`, and the host reads both back.

This runner deliberately does **not** use the Tiny multi-release protocol:
the Vast boot chain has no `power_wait` return path yet and the hmon handler
is copied over the handshake words, so every case re-programs the bitstream
(one release per program).  It also does not use semihosting-over-tohost: on
Vast the Tiny hmon forwarder's tohost words live inside its own code page.
The guest writes `EXIT_BLOCK` (`hmon base + 0x30`) and `SIGNATURE`
(`hmon base + 0x1000`) directly; the host polls them with plain TSI reads.

Profiles/windows come from `dadao_tsi_host --profile=vast` (default window
hmon, `--window=smon` selects the other one).  Verdicts:

* ``PASS``    : exit code and signature bytes match the expectation;
* ``FAIL``    : a value differs (clean link);
* ``TIMEOUT`` : the link is alive but the guest never committed EXIT_BLOCK;
* ``DESYNC``  : transport lost frame sync on every attempt.

``--selftest`` drives the same decision logic with a scripted fake board and
needs no hardware.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from board_common import (  # noqa: E402
    Board, DesyncError, RemoteTimeout, SetupError, READ_RE, board_lock,
    profile_args,
)

DEFAULT_HOST = REPO / ".work/build/host/dadao_tsi_host"
DEFAULT_VIVADO_LAB = "/tools/Xilinx/2025.1.1/Vivado_Lab/bin/vivado_lab"

# hmon `base + 0x2000` entry, 40 KiB code window, stack at +0xC000..+0xFFFF
# (`sdd/spec/Kaiwu §1.1`).  The image is `llvm-objcopy -O binary` of an ELF whose
# e_entry is hmon+0x2000, so the flat file starts at the entry.
VAST_IMAGE_WINDOW = 0xA000
EXIT_BLOCK_OFF = 0x30
SIGNATURE_OFF = 0x1000
ADP_STOPPED_APPLICATION_EXIT = 0x20026


def check_image_size(path: Path, window: int = VAST_IMAGE_WINDOW) -> int:
    size = path.stat().st_size
    if size > window:
        raise SetupError(
            f"{path}: {size} bytes exceeds the {window:#x}-byte Vast hmon "
            f"code window (entry+0x2000 .. +0xBFFF)")
    return size


def _be64(data: bytes) -> int:
    return int.from_bytes(data, "big")


def run_case(board, cfg, *, image: str, expect_exit: int,
             expect_sig: bytes | None, tag: str) -> dict:
    """One payload under the shared board lock (whole release/read sequence)."""
    with board_lock(board):
        return _run_case_locked(board, cfg, image=image, expect_exit=expect_exit,
                                expect_sig=expect_sig, tag=tag)


def _run_case_locked(board, cfg, *, image: str, expect_exit: int,
                     expect_sig: bytes | None, tag: str) -> dict:
    """Load/release/poll one payload; return a record (never raises for a
    guest result).  Setup/transport problems still raise `SetupError`."""
    desync_events: list[str] = []
    program_log = None
    settle_ms = None
    for attempt in range(1, cfg["max_reburn"] + 1):
        try:
            # One release per program: the Vast power stub has no rearm edge.
            if not getattr(board, "programmed", False):
                program_log = board.reburn(
                    cfg["vivado_lab"], cfg["program_tcl"], cfg["bit_name"],
                    f"{tag}-{attempt}")
                settle_ms = board.settle(
                    cfg["host_remote"], cfg["tty"], cfg["baud"],
                    cfg["uart_timeout_ms"], cfg["settle_timeout_ms"],
                    cfg["settle_interval_ms"], profile="vast")
                board.probe_version(
                    cfg["host_remote"], cfg["tty"], cfg["baud"],
                    cfg["uart_timeout_ms"], expect_zero=True, profile="vast")
                setattr(board, "programmed", True)

            # One host process loads, releases and polls EXIT_BLOCK: the tty
            # stays open for the whole release, so there is no re-sync window
            # between the MAILBOX commit and the first result read.
            load = board.load(
                cfg["host_remote"], cfg["tty"], cfg["baud"], image,
                cfg["load_timeout_ms"], cfg["proc_timeout_s"],
                profile="vast", wait_exit_off=EXIT_BLOCK_OFF,
                wait_exit_ms=cfg["case_timeout_s"] * 1000)
            if load.returncode == 3:
                setattr(board, "programmed", False)
                # Distinguish a live guest hang from a dead link: a TIMEOUT is
                # only claimed when the TSI link still answers.
                try:
                    board.probe_version(
                        cfg["host_remote"], cfg["tty"], cfg["baud"],
                        cfg["uart_timeout_ms"], expect_zero=False,
                        profile="vast")
                except DesyncError as exc:
                    raise DesyncError("wait-exit timed out and the link is "
                                      f"dead: {exc}")
                return {"status": "TIMEOUT", "attempts": attempt,
                        "program_log": program_log, "settle_ms": settle_ms,
                        "desync_events": desync_events, "raw_exitblock": "",
                        "error": "EXIT_BLOCK still zero after "
                                 f"{cfg['case_timeout_s']}s"}
            if load.returncode != 0:
                err = (load.stderr or b"").decode("utf-8", "replace")
                if any(m in err for m in ("timed out", "tty closed", "DESYNC",
                                          "uart: send", "uart: receive")):
                    raise DesyncError(err.strip().splitlines()[-1] if err.strip()
                                      else "uart error")
                raise SetupError(f"{image}: --load failed rc={load.returncode}: "
                                 + err.strip()[-400:])
            line = next((ln for ln in (load.stdout or b"").decode(
                "utf-8", "replace").splitlines() if ln.startswith("EXITBLOCK ")),
                "")
            if not line:
                raise SetupError(f"{image}: no EXITBLOCK line from the host: "
                                 + (load.stdout or b"").decode("utf-8", "replace")[-200:])
            digits = line.split()[1]
            block = bytes.fromhex(digits)
            reason = _be64(block[:8])
            exit_code = _be64(block[8:16])
            if reason == 0:
                setattr(board, "programmed", False)
                return {"status": "TIMEOUT", "attempts": attempt,
                        "program_log": program_log, "settle_ms": settle_ms,
                        "desync_events": desync_events, "raw_exitblock": line,
                        "error": "EXIT_BLOCK reason is still zero"}
            sig = b""
            if expect_sig is not None:
                sig = board.read_sram(
                    cfg["host_remote"], cfg["tty"], cfg["baud"],
                    SIGNATURE_OFF, len(expect_sig), cfg["uart_timeout_ms"],
                    cfg["proc_timeout_s"], profile="vast")
            setattr(board, "programmed", False)  # next case must re-program
            status = "PASS"
            detail = ""
            if reason != ADP_STOPPED_APPLICATION_EXIT:
                status = "FAIL"
                detail += f"reason=0x{reason:x} != 0x{ADP_STOPPED_APPLICATION_EXIT:x}; "
            if exit_code != expect_exit:
                status = "FAIL"
                detail += f"exit={exit_code} != {expect_exit}; "
            if expect_sig is not None and sig != expect_sig:
                status = "FAIL"
                first = next((i for i, (a, b) in enumerate(zip(sig, expect_sig))
                              if a != b), min(len(sig), len(expect_sig)))
                detail += (f"sig[{first}] differs "
                           f"got={sig[first:first + 8].hex()} "
                           f"want={expect_sig[first:first + 8].hex()}; ")
            return {"status": status, "attempts": attempt,
                    "program_log": program_log, "settle_ms": settle_ms,
                    "exit": exit_code, "want_exit": expect_exit,
                    "sig": sig, "desync_events": desync_events,
                    "raw_exitblock": line,
                    "error": detail}
        except DesyncError as exc:
            setattr(board, "programmed", False)
            desync_events.append(f"attempt {attempt}: {exc}")
            if attempt < cfg["max_reburn"]:
                continue
            return {"status": "DESYNC", "attempts": attempt,
                    "program_log": program_log, "settle_ms": settle_ms,
                    "desync_events": desync_events, "error": str(exc)}
    raise SetupError(f"{image}: no result after {cfg['max_reburn']} attempts")


# ---------------------------------------------------------------------------
# Selftest (no board): scripted fake Board
# ---------------------------------------------------------------------------
class _FakeBoard:
    def __init__(self, script):
        self.script = list(script)
        self.programmed = False
        self.calls = []
        self.last_settle_ms = 3.5
        self.fail_next_load = False

    def rearm(self, *a, **k):  # pragma: no cover - not used by Vast
        raise AssertionError("Vast smoke must not use --rearm")

    def reburn(self, vivado_lab, tcl, bit, tag):
        self.calls.append(("reburn", tag))
        return f"program-{tag}.log"

    def settle(self, host, tty, baud, timeout_ms, st=120000, si=20,
               profile="tiny", window=None):
        self.calls.append(("settle", profile))
        return self.last_settle_ms

    def probe_version(self, host, tty, baud, timeout_ms, expect_zero=True,
                      profile="tiny", window=None):
        self.calls.append(("probe", expect_zero))
        return b"\x00" * 8

    def load(self, host, tty, baud, image, timeout_ms, proc_timeout_s,
             rearm=False, profile="tiny", window=None,
             exit_after_release=False, offset=0x2000,
             wait_exit_off=None, wait_exit_ms=0):
        self.calls.append(("load", profile, wait_exit_off))
        if self.fail_next_load:
            self.fail_next_load = False
            raise DesyncError("uart: receive timed out (fake)")
        import types
        item = self.script.pop(0) if self.script else b"\x00" * 16
        if isinstance(item, Exception):
            raise item
        blob = b"\x00" * 16 if item == b"ZERO" else item
        line = b"EXITBLOCK " + blob.hex().encode() + b"\n"
        return types.SimpleNamespace(returncode=0, stdout=line, stderr=b"")

    def read_sram(self, host, tty, baud, offset, length, timeout_ms,
                  proc_timeout_s, profile="tiny", window=None):
        self.calls.append(("read", offset, length, profile))
        item = self.script.pop(0) if self.script else b"\x00" * length
        if isinstance(item, Exception):
            raise item
        if isinstance(item, bytes):
            if item == b"ZERO":
                return b"\x00" * length
            return item
        return item


def _cfg(**over):
    cfg = {"vivado_lab": "vivado_lab", "program_tcl": "program.tcl",
           "bit_name": "bit", "host_remote": "./host", "tty": "/dev/null",
           "baud": 115200, "uart_timeout_ms": 10, "load_timeout_ms": 10,
           "proc_timeout_s": 10, "max_reburn": 3,
           "settle_timeout_ms": 1000, "settle_interval_ms": 10,
           "case_timeout_s": 1}
    cfg.update(over)
    return cfg


def _blk(reason, code):
    return reason.to_bytes(8, "big") + code.to_bytes(8, "big")


def selftest() -> int:
    ok = True
    sig = bytes(range(8))

    def expect(name, cond, actual=None):
        nonlocal ok
        if cond:
            print(f"  [PASS] {name}")
        else:
            ok = False
            print(f"  [FAIL] {name}: actual={actual!r}")

    # PASS: zero blocks while polling, then the committed block + signature.
    fb = _FakeBoard([_blk(ADP_STOPPED_APPLICATION_EXIT, 0), sig])
    rec = run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                   expect_sig=sig, tag="pass")
    expect("pass status", rec["status"] == "PASS", rec["status"])
    expect("pass settle", rec["settle_ms"] == 3.5, rec["settle_ms"])
    expect("pass reprogrammed after case", fb.programmed is False, fb.programmed)
    expect("pass used profile=vast",
           all(c[1] == "vast" for c in fb.calls if c[0] in ("settle", "load")),
           fb.calls)

    # FAIL: one flipped signature byte.
    bad = bytes([sig[0] ^ 0xFF]) + sig[1:]
    fb = _FakeBoard([_blk(ADP_STOPPED_APPLICATION_EXIT, 0), bad])
    rec = run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                   expect_sig=sig, tag="fail-sig")
    expect("fail sig status", rec["status"] == "FAIL", rec["status"])
    expect("fail sig detail names the byte", "sig[0]" in rec["error"], rec["error"])

    # FAIL: wrong exit code.
    fb = _FakeBoard([_blk(ADP_STOPPED_APPLICATION_EXIT, 7)])
    rec = run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                   expect_sig=None, tag="fail-exit")
    expect("fail exit status", rec["status"] == "FAIL", rec["status"])

    # TIMEOUT: link alive, EXIT_BLOCK never committed.
    fb = _FakeBoard([b"ZERO"] * 20)
    rec = run_case(fb, _cfg(case_timeout_s=0.3), image="a.bin",
                   expect_exit=0, expect_sig=None, tag="timeout")
    expect("timeout status", rec["status"] == "TIMEOUT", rec["status"])
    expect("timeout reprogram next time", fb.programmed is False, fb.programmed)

    # DESYNC recovered on the next attempt (re-program + full protocol).
    fb = _FakeBoard([_blk(ADP_STOPPED_APPLICATION_EXIT, 0)])
    fb.fail_next_load = True
    rec = run_case(fb, _cfg(), image="a.bin", expect_exit=0,
                   expect_sig=None, tag="desync")
    expect("desync recovered", rec["status"] == "PASS", rec["status"])
    expect("desync recorded one event", len(rec["desync_events"]) == 1,
           rec["desync_events"])
    expect("desync re-programmed",
           sum(1 for c in fb.calls if c[0] == "reburn") == 2, fb.calls)

    print(f"board_vast_smoke: selftest {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--remote", default="fire", help="ssh alias of the board host")
    ap.add_argument("--board-dir", default=None)
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--load-timeout-ms", type=int, default=60000)
    ap.add_argument("--proc-timeout-s", type=int, default=60)
    ap.add_argument("--case-timeout-s", type=int, default=120,
                    help="EXIT_BLOCK poll deadline after release")
    ap.add_argument("--bit", default=None, help="bitstream path (required)")
    ap.add_argument("--bit-name", default="top_genesys2_vast_50mhz.bit")
    ap.add_argument("--program-tcl", default=str(REPO / "hdl/board-genesys2/program.tcl"))
    ap.add_argument("--vivado-lab", default=DEFAULT_VIVADO_LAB)
    ap.add_argument("--host", default=str(DEFAULT_HOST))
    ap.add_argument("--image", default=None, help="flat payload (entry+0)")
    ap.add_argument("--expect-exit", type=int, default=0)
    ap.add_argument("--expect-sig", default=None,
                    help="file with the exact SIGNATURE bytes")
    ap.add_argument("--max-reburn", type=int, default=3)
    ap.add_argument("--settle-timeout-ms", type=int, default=120000)
    ap.add_argument("--settle-interval-ms", type=int, default=20)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    if not args.board_dir or not args.image:
        print("board_vast_smoke: --board-dir and --image are required "
              "(or --selftest)", file=sys.stderr)
        return 2
    try:
        if not args.bit:
            raise SetupError("--bit is required: no default bitstream path")
        image = Path(args.image)
        check_image_size(image)
        expect_sig = (Path(args.expect_sig).read_bytes()
                      if args.expect_sig else None)
        host_bin = Path(args.host)
        bit = Path(args.bit)
        program_tcl = Path(args.program_tcl)
        for path, what in ((host_bin, "host tool"), (bit, "bitstream"),
                           (program_tcl, "program.tcl")):
            if not path.is_file():
                raise SetupError(f"missing {what}: {path}")
        board = Board(args.remote, args.board_dir)
        board.make_dir()
        board.stage(host_bin, host_bin.name)
        board.stage(bit, args.bit_name)
        board.stage(program_tcl, program_tcl.name)
        board.stage(image, "payload.bin")
    except SetupError as exc:
        print(f"board_vast_smoke: SETUP ERROR: {exc}", file=sys.stderr)
        return 2

    cfg = {"vivado_lab": args.vivado_lab, "program_tcl": program_tcl.name,
           "bit_name": args.bit_name, "host_remote": f"./{host_bin.name}",
           "tty": args.tty, "baud": args.baud,
           "uart_timeout_ms": args.uart_timeout_ms,
           "load_timeout_ms": args.load_timeout_ms,
           "proc_timeout_s": args.proc_timeout_s,
           "case_timeout_s": args.case_timeout_s,
           "max_reburn": args.max_reburn,
           "settle_timeout_ms": args.settle_timeout_ms,
           "settle_interval_ms": args.settle_interval_ms}
    try:
        rec = run_case(board, cfg, image="payload.bin",
                       expect_exit=args.expect_exit, expect_sig=expect_sig,
                       tag="vast-smoke")
    except SetupError as exc:
        print(f"board_vast_smoke: SETUP ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"[{rec['status']}] exit={rec.get('exit')}/{args.expect_exit} "
          f"sig={len(rec.get('sig', b''))}B attempts={rec['attempts']} "
          f"settle_ms={rec.get('settle_ms')}"
          + (f" | {rec['error']}" if rec.get("error") else ""))
    if args.json_out:
        out = dict(rec)
        if isinstance(out.get("sig"), (bytes, bytearray)):
            out["sig"] = out["sig"].hex()
        Path(args.json_out).write_text(json.dumps(out, indent=2) + "\n")
    return 0 if rec["status"] == "PASS" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SetupError as exc:
        print(f"board_vast_smoke: SETUP ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
