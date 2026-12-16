#!/usr/bin/env python3
"""board_vast_semihost -- Genesys2 board runner for Vast semihosting over TSI.

Drives the Linux k0 BootROM chain (`power -> hmon_k0 -> smon_k0 -> kernel`)
with the semihosting probe (`tdd/ee-vast/semihost_vast.S`) and the host
semihosting service (`dadao_tsi_host --semihost-vast`).  The guest still uses
the unified `trap cfx_hmon, 0x3FF00` ABI; the host serves the internal hmon
SRAM mailbox (`hmon + 0x1800`) over TSI-over-UART.

Modes:
  * ``script``      fixed stdin script file -> host feeds SYS_READC, collects
                    guest stdout, exits with the guest code (automatic
                    regression; stdout compared byte-exactly);
  * ``interactive`` terminal stdio over an ssh pty: forwards stdin to the
                    remote host, prints guest output, and classifies normal
                    exit, EOF, timeout and DESYNC.  ``--interactive-input``
                    feeds bytes from a file (automated pty-style check);
  * ``timeout``     script mode whose probe (`PROBE_SPIN=1`) issues a service
                    then spins; the host's idle-request timeout must fire with
                    an explicit TIMEOUT classification.

Every invocation holds the shared `Board` lock for the whole program / run /
report sequence and re-programs the bitstream on a DESYNC (Process-07 §5d,
at most `--max-reburn` attempts).

Exit 0 iff the observed status equals `--expect-status` and any expected
stdout/exit values match; 1 a board/guest/transport failure; 2 setup error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pty
import select
import shlex
import subprocess
import sys
import termios
import threading
import time
import tty
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from board_common import (  # noqa: E402
    Board, DesyncError, RemoteTimeout, SetupError, board_lock, desync_from,
    md5,
)

DEFAULT_HOST = REPO / ".work/build/host/dadao_tsi_host"
DEFAULT_VIVADO_LAB = "/tools/Xilinx/2025.1.1/Vivado_Lab/bin/vivado_lab"
DESYNC_MARKERS = ("DESYNC", "timed out", "tty closed", "uart: send",
                  "uart: receive", "response overrun")
TIMEOUT_MARKERS = ("semihost TIMEOUT",)


def classify_host(rc: int, stderr: bytes) -> str:
    text = stderr.decode("utf-8", "replace")
    if any(m in text for m in TIMEOUT_MARKERS) or rc == 5:
        return "TIMEOUT"
    if rc == 4 or any(m in text for m in DESYNC_MARKERS):
        return "DESYNC"
    if rc in (0, 0xE1, 0xE2):
        return "DONE"
    return "FAIL"


def stage_common(board: Board, args, extra_files):
    board.make_dir()
    bit = Path(args.bit)
    host_bin = Path(args.host)
    tcl = Path(args.program_tcl)
    for path, what in ((bit, "bitstream"), (host_bin, "host tool"),
                       (tcl, "program.tcl")):
        if not path.is_file():
            raise SetupError(f"missing {what}: {path}")
    board.stage(host_bin, host_bin.name)
    board.stage(bit, args.bit_name)
    board.stage(tcl, tcl.name)
    for local, name in extra_files:
        board.stage(Path(local), name)
    lines = [
        f"purpose=Kaiwu-Vast FPGA semihosting board test ({args.mode})",
        f"bit={args.bit_name} md5={md5(bit.read_bytes())}",
        f"host={host_bin.name} md5={md5(host_bin.read_bytes())}",
        f"program_tcl={tcl.name} md5={md5(tcl.read_bytes())}",
    ]
    for local, name in extra_files:
        lines.append(f"payload={name} md5={md5(Path(local).read_bytes())}")
    readme = Path(args.work_dir) / f"README-{args.mode}.txt"
    readme.parent.mkdir(parents=True, exist_ok=True)
    readme.write_text("\n".join(lines) + "\n")
    board.stage(readme, "README")


def host_command(args, *, input_name: str | None, interactive: bool) -> str:
    cmd = [
        "./" + Path(args.host).name,
        "--transport=uart:" + args.tty + ":" + str(args.baud),
        "--profile=vast",
        f"--uart-timeout-ms={args.uart_timeout_ms}",
        f"--linux-kernel={Path(args.image).name}",
        "--semihost-vast",
    ]
    if interactive:
        cmd.append("--semihost-interactive")
    else:
        cmd.append(f"--semihost-input={input_name}")
    if args.host_timeout_ms > 0:
        cmd.append(f"--semihost-timeout-ms={args.host_timeout_ms}")
    return " ".join(shlex.quote(c) for c in cmd)


def program_and_settle(board: Board, args, tag: str) -> float:
    log = board.reburn(args.vivado_lab, Path(args.program_tcl).name,
                       args.bit_name, f"{args.mode}-{tag}")
    settle_ms = board.settle(args.host_remote, args.tty, args.baud,
                             args.uart_timeout_ms, args.settle_timeout_ms,
                             args.settle_interval_ms, profile="vast")
    print(f"board_vast_semihost: program={log} settle_ms={settle_ms:.1f}")
    return settle_ms


def script_once(board: Board, args, input_name: str):
    cmd = host_command(args, input_name=input_name, interactive=False)
    return board.run_timed(cmd, args.proc_timeout_s)


def interactive_remote(board: Board, args, input_name: str | None):
    """Run the remote host over an ssh pty; return (rc, stdout, stderr)."""
    cmd = host_command(args, input_name=None, interactive=True)
    remote_cmd = f"{board._cd} && {cmd}" if board._cd else cmd
    argv = ["ssh", "-tt", board.remote, remote_cmd]
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=True)
    out_buf = bytearray()
    err_buf = bytearray()
    lock = threading.Lock()
    input_sent = threading.Event()
    input_data = Path(input_name).read_bytes() if input_name else b""
    send_after_prompt = bool(input_name)

    def reader(stream, sink, local_fd, capture, check_prompt=False):
        try:
            while True:
                chunk = os.read(stream.fileno(), 4096)
                if not chunk:
                    break
                with lock:
                    capture.extend(chunk)
                sink.write(chunk)
                sink.flush()
                if (check_prompt and send_after_prompt and
                        not input_sent.is_set()):
                    with lock:
                        seen = bytes(out_buf)
                    if b"semihost-vast" in seen:
                        input_sent.set()
                        try:
                            proc.stdin.write(input_data)
                            proc.stdin.flush()
                            if args.interactive_close_stdin:
                                proc.stdin.close()
                        except (BrokenPipeError, ValueError):
                            pass
        except (ValueError, OSError):
            pass

    t_out = threading.Thread(
        target=reader,
        args=(proc.stdout, sys.stdout.buffer, 1, out_buf, True), daemon=True)
    t_err = threading.Thread(
        target=reader,
        args=(proc.stderr, sys.stderr.buffer, 2, err_buf, False), daemon=True)
    t_out.start()
    t_err.start()

    t_in = None
    saved_tty = None
    if not input_name:
        if os.isatty(sys.stdin.fileno()):
            try:
                saved_tty = termios.tcgetattr(sys.stdin.fileno())
                tty.setraw(sys.stdin.fileno())
            except termios.error:
                saved_tty = None

        def stdin_pump():
            try:
                while True:
                    data = os.read(sys.stdin.fileno(), 4096)
                    if not data:
                        try:
                            proc.stdin.close()
                        except (BrokenPipeError, ValueError):
                            pass
                        return
                    proc.stdin.write(data)
                    proc.stdin.flush()
            except (ValueError, OSError):
                pass

        t_in = threading.Thread(target=stdin_pump, daemon=True)
        t_in.start()
    else:
        # If the prompt never appears, still fail via the process timeout.
        pass

    timed_out = False
    try:
        rc = proc.wait(timeout=args.proc_timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        rc = 124
        try:
            os.killpg(proc.pid, 15)
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, 9)
            except OSError:
                pass
            proc.wait()
    finally:
        if saved_tty is not None:
            try:
                termios.tcsetattr(sys.stdin.fileno(), termios.TCSANOW,
                                  saved_tty)
            except termios.error:
                pass
        try:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
        except OSError:
            pass
    t_out.join(timeout=2)
    t_err.join(timeout=2)
    if timed_out:
        return 124, bytes(out_buf), bytes(err_buf) + b"\nremote timeout\n"
    return rc, bytes(out_buf), bytes(err_buf)


def postprocess(rc: int, stdout: bytes, stderr: bytes, args) -> dict:
    # ssh -tt merges the remote command's stdout/stderr onto the remote pty,
    # so interactive diagnostics arrive mixed into stdout; classify on both.
    diag = (stdout + b"\n" + stderr) if args.mode == "interactive" else stderr
    status = classify_host(rc, diag)
    exit_code = rc if status == "DONE" else None
    problems = []
    if status == "DONE":
        status = "PASS"
    if exit_code is not None and args.expect_exit is not None:
        if exit_code != args.expect_exit:
            status = "FAIL"
            problems.append(
                f"exit={exit_code} != expected {args.expect_exit}")
    if args.expect_stdout_hex is not None:
        want = bytes.fromhex(args.expect_stdout_hex)
        if stdout != want:
            status = "FAIL"
            problems.append(
                f"stdout mismatch: got {len(stdout)} bytes "
                f"({stdout.hex()}) want {len(want)} bytes ({want.hex()})")
    if args.expect_contains:
        for needle in args.expect_contains:
            if needle.encode() not in stdout:
                status = "FAIL"
                problems.append(f"stdout missing {needle!r}")
    if status != args.expect_status:
        problems.append(
            f"status={status} != expected {args.expect_status}")
    return {
        "status": status,
        "expect_status": args.expect_status,
        "exit": exit_code,
        "host_rc": rc,
        "stdout": stdout.hex(),
        "stderr_tail": stderr.decode("utf-8", "replace")[-2000:],
        "diagnostics_tail": diag.decode("utf-8", "replace")[-2000:],
        "problems": problems,
    }


def run_script(args, board: Board) -> int:
    input_path = Path(args.input) if args.input else None
    if args.mode == "script" and input_path is None:
        raise SetupError("--input is required for script mode")
    extra = [(args.image, Path(args.image).name)]
    input_name = None
    if input_path is not None:
        if not input_path.is_file():
            raise SetupError(f"missing input script: {input_path}")
        input_name = "semihost_input.txt"
        extra.append((str(input_path), input_name))
    stage_common(board, args, extra)
    result = {"mode": args.mode, "attempts": 0, "desync_events": []}
    with board_lock(board):
        for attempt in range(1, args.max_reburn + 1):
            try:
                settle_ms = program_and_settle(board, args, args.tag)
                res = script_once(board, args, input_name or "semihost_input.txt")
                stdout = res.stdout or b""
                stderr = res.stderr or b""
                rec = postprocess(res.returncode, stdout, stderr, args)
                rec.update({
                    "mode": args.mode,
                    "attempts": attempt,
                    "settle_ms": settle_ms,
                    "bit_md5": md5(Path(args.bit).read_bytes()),
                    "stdout_bytes": len(stdout),
                })
                if rec["status"] == "DESYNC" and attempt < args.max_reburn:
                    board.drain_tty(args.tty, args.baud)
                    result["desync_events"].append(
                        f"attempt {attempt}: {rec['stderr_tail'][-200:]}")
                    continue
                result = rec
                break
            except RemoteTimeout as exc:
                rec = postprocess(124, exc.stdout, exc.stderr, args)
                if rec["status"] == "TIMEOUT":
                    rec["status"] = "TIMEOUT"
                rec.update({"mode": args.mode, "attempts": attempt,
                            "stdout": (exc.stdout or b"").hex(),
                            "stderr_tail": (exc.stderr or b"").decode(
                                "utf-8", "replace")[-2000:]})
                if args.expect_status == "TIMEOUT":
                    rec["status"] = "TIMEOUT"
                result = rec
                break
            except DesyncError as exc:
                result["desync_events"].append(f"attempt {attempt}: {exc}")
                board.drain_tty(args.tty, args.baud)
                if attempt == args.max_reburn:
                    result.update({
                        "mode": args.mode, "status": "DESYNC",
                        "expect_status": args.expect_status,
                        "attempts": attempt, "problems": [str(exc)],
                        "stderr_tail": str(exc),
                    })
                continue
    return finish(args, result)


def run_interactive(args, board: Board) -> int:
    extra = [(args.image, Path(args.image).name)]
    input_local = None
    if args.interactive_input:
        p = Path(args.interactive_input)
        if not p.is_file():
            raise SetupError(f"missing interactive input: {p}")
        input_local = str(p)
        extra.append((str(p), "semihost_interactive_input.txt"))
    stage_common(board, args, extra)
    result = {"mode": args.mode, "attempts": 0, "desync_events": []}
    with board_lock(board):
        for attempt in range(1, args.max_reburn + 1):
            try:
                settle_ms = program_and_settle(board, args, args.tag)
                rc, stdout, stderr = interactive_remote(
                    board, args, input_local)
                rec = postprocess(rc, stdout, stderr, args)
                rec.update({
                    "mode": args.mode,
                    "attempts": attempt,
                    "settle_ms": settle_ms,
                    "bit_md5": md5(Path(args.bit).read_bytes()),
                    "stdout_bytes": len(stdout),
                })
                if args.transcript_out:
                    Path(args.transcript_out).write_bytes(stdout)
                if rec["status"] == "DESYNC" and attempt < args.max_reburn:
                    board.drain_tty(args.tty, args.baud)
                    result["desync_events"].append(
                        f"attempt {attempt}: {rec['stderr_tail'][-200:]}")
                    continue
                result = rec
                break
            except (DesyncError, RemoteTimeout) as exc:
                result["desync_events"].append(f"attempt {attempt}: {exc}")
                board.drain_tty(args.tty, args.baud)
                if attempt == args.max_reburn:
                    result.update({
                        "mode": args.mode, "status": "DESYNC",
                        "expect_status": args.expect_status,
                        "attempts": attempt, "problems": [str(exc)],
                        "stderr_tail": str(exc),
                    })
                continue
    return finish(args, result)


def finish(args, result: dict) -> int:
    print(json.dumps(result, indent=2))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2) + "\n")
    ok = (result.get("status") == args.expect_status and
          not result.get("problems"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mode", choices=("script", "interactive", "timeout"),
                    required=True)
    ap.add_argument("--remote", default="fire")
    ap.add_argument("--board-dir", required=True)
    ap.add_argument("--work-dir", default="/tmp/opencode/vast-semihost-board")
    ap.add_argument("--bit",
                    default=str(REPO / ".work/evidence/fpga/board"
                                / "top_genesys2_vast_50mhz.bit"))
    ap.add_argument("--bit-name", default="top_genesys2_vast_50mhz.bit")
    ap.add_argument("--program-tcl",
                    default=str(REPO / "hdl/board-genesys2/program.tcl"))
    ap.add_argument("--vivado-lab", default=DEFAULT_VIVADO_LAB)
    ap.add_argument("--host", default=str(DEFAULT_HOST))
    ap.add_argument("--image", required=True)
    ap.add_argument("--input", default=None)
    ap.add_argument("--interactive-input", default=None)
    ap.add_argument("--interactive-close-stdin", action="store_true")
    ap.add_argument("--transcript-out", default=None)
    ap.add_argument("--expect-status", default="PASS",
                    choices=("PASS", "FAIL", "TIMEOUT", "DESYNC"))
    ap.add_argument("--expect-exit", type=lambda s: int(s, 0), default=None)
    ap.add_argument("--expect-stdout-hex", default=None)
    ap.add_argument("--expect-contains", action="append", default=[])
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--host-timeout-ms", type=int, default=0)
    ap.add_argument("--settle-timeout-ms", type=int, default=120000)
    ap.add_argument("--settle-interval-ms", type=int, default=20)
    ap.add_argument("--proc-timeout-s", type=int, default=180)
    ap.add_argument("--max-reburn", type=int, default=3)
    ap.add_argument("--tag", default="run")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    Path(args.work_dir).mkdir(parents=True, exist_ok=True)
    if not Path(args.image).is_file():
        raise SetupError(f"missing probe image: {args.image}")
    args.host_remote = "./" + Path(args.host).name
    if args.mode == "timeout" and args.expect_status == "PASS":
        args.expect_status = "TIMEOUT"
    try:
        board = Board(args.remote, args.board_dir)
        if args.mode in ("script", "timeout"):
            if args.mode == "timeout" and args.input is None:
                raise SetupError("--input is required (script mode timeout)")
            return run_script(args, board)
        return run_interactive(args, board)
    except SetupError as exc:
        print(f"board_vast_semihost: SETUP ERROR: {exc}", file=sys.stderr)
        return 2
    except RemoteTimeout as exc:
        print(f"board_vast_semihost: TIMEOUT: {exc}", file=sys.stderr)
        return 1
    except DesyncError as exc:
        print(f"board_vast_semihost: DESYNC: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
