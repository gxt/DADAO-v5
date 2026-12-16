#!/usr/bin/env python3
"""board_vast_linux_boot -- Genesys2 runner for the FPGA Linux image boot.

Drives the Vast Linux k0 BootROM chain (`power -> hmon_k0 -> smon_k0 ->
kernel`) with the external-initramfs kernel + minifs cpio loaded over TSI
into DDR (`dadao_tsi_host --linux-kernel --linux-initramfs --semihost-vast`)
and programs the board bitstream under the shared `Board` lock.

Modes:
  * ``boot``       fixed stdin script -> guest stdout, exit code, load timings
                   and the /init + busybox shell markers;
  * ``interactive`` terminal stdio over an ssh pty: waits for the shell prompt,
                   sends one command, waits for the next prompt, then sends
                   ``exit N`` and records the transcript + guest exit code;
  * ``truncated-initramfs`` a truncated cpio is passed to the host; it must
                   fail closed with INITRAMFS-FORMAT before any TSI write and
                   without releasing the hart.

Load wall time (kernel + initramfs + boot-info page writes, no full verify) is
recorded and checked against the user's 6-25 min window unless overridden.

Exit 0 iff the mode's checks pass; 1 a board/host result fails or times out;
2 setup error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO))
import board_vast_linux as bvl  # noqa: E402
from board_common import (  # noqa: E402
    Board, DesyncError, RemoteTimeout, SetupError, board_lock, md5,
)
from userland.images.minifs import make_initramfs as initramfs  # noqa: E402

WRITE_TIME_RE = re.compile(
    r"dadao_tsi_host: (\S+) (?:wrote|zeroed) (\d+) bytes at 0x[0-9a-f]+ "
    r"in ([0-9.]+) s")
KERNEL_SIZE_RE = re.compile(
    r"dadao_tsi_host: linux load wrote kernel_size=(\d+) "
    r"initramfs_size=(\d+) bootinfo at PA 0x[0-9a-f]+")
RELEASE_RE = re.compile(r"dadao_tsi_host: transport=.*VERSION=1, MAILBOX=")
INIT_MARKER = re.compile(rb'^echo "([^"]+)"$', re.MULTILINE)
INIT_PROMPT = re.compile(rb"^PS1='([^']*)'$", re.MULTILINE)


class BootError(Exception):
    """The guest/host result did not match the expected contract."""


def init_contract() -> tuple[bytes, bytes]:
    script = initramfs.INIT_SCRIPT
    marker = INIT_MARKER.search(script)
    prompt = INIT_PROMPT.search(script)
    if not marker or not prompt:
        raise SetupError("cannot derive /init marker/prompt from generator")
    return marker.group(1), prompt.group(1)


def load_timings(text: str) -> dict:
    sectors = {"kernel": 0.0, "initramfs": 0.0, "bootinfo": 0.0}
    total = 0.0
    for label, nbytes, sec in WRITE_TIME_RE.findall(text):
        value = float(sec)
        total += value
        if label.startswith("kernel["):
            sectors["kernel"] += value
        elif label == "initramfs":
            sectors["initramfs"] += value
        elif label.startswith("bootinfo-page"):
            sectors["bootinfo"] += value
    size_match = KERNEL_SIZE_RE.search(text)
    return {
        "kernel_write_s": round(sectors["kernel"], 2),
        "initramfs_write_s": round(sectors["initramfs"], 2),
        "bootinfo_write_s": round(sectors["bootinfo"], 2),
        "total_write_s": round(total, 2),
        "kernel_size": int(size_match.group(1)) if size_match else None,
        "initramfs_size": int(size_match.group(2)) if size_match else None,
    }


def host_command(args, *, interactive: bool, script_name: str | None) -> list[str]:
    cmd = [
        "./" + Path(args.host).name,
        "--transport=uart:" + args.tty + ":" + str(args.baud),
        "--uart-timeout-ms=" + str(args.uart_timeout_ms),
        "--profile=vast", "--window=ddr",
        "--linux-kernel=vmlinux",
        "--linux-initramfs=initramfs.cpio",
        "--semihost-vast",
    ]
    if interactive:
        cmd.append("--semihost-interactive")
    else:
        cmd.append("--semihost-input=" + (script_name or "input.txt"))
    return cmd


def cmd_string(cmd: list[str]) -> str:
    return " ".join(shlex.quote(part) for part in cmd)


def check_write_window(rec: dict, args) -> bool:
    total = rec.get("total_write_s", 0.0)
    return args.min_load_s <= total <= args.max_load_s


def save_json(path: str | None, rec: dict) -> None:
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(rec, indent=2) + "\n")


def mode_boot(args, board: Board) -> int:
    script_path = Path(args.script)
    if not script_path.is_file():
        raise SetupError(f"missing script file: {script_path}")
    image = Path(args.image)
    cpio = Path(args.initramfs)
    marker, prompt = init_contract()
    extra = [
        (str(image), "vmlinux"),
        (str(cpio), "initramfs.cpio"),
        (str(script_path), "input.txt"),
    ]
    bvl.stage_common(board, args, extra)
    with board_lock(board):
        settle_ms = bvl.program_and_settle(board, args, "boot")
        remote_bit_md5 = board._remote_md5(args.bit_name)
        cmd = cmd_string(host_command(args, interactive=False,
                                      script_name="input.txt"))
        t0 = time.monotonic()
        res = board.run_timed(cmd, args.proc_timeout_s)
        wall = time.monotonic() - t0
        stdout = res.stdout or b""
        stderr = res.stderr or b""
        work = Path(args.work_dir)
        work.mkdir(parents=True, exist_ok=True)
        (work / "boot-host.out").write_bytes(stdout)
        (work / "boot-host.err").write_bytes(stderr)
        rec = {
            "mode": args.mode, "settle_ms": settle_ms,
            "host_rc": res.returncode, "wall_s": round(wall, 2),
            "bit_md5": md5(Path(args.bit).read_bytes()),
            "remote_bit_md5": remote_bit_md5,
            "image_md5": md5(image.read_bytes()),
            "initramfs_md5": md5(cpio.read_bytes()),
            "host_md5": md5(Path(args.host).read_bytes()),
            **load_timings(stderr.decode("utf-8", "replace")),
            "problems": [],
        }
        def problem(msg: str) -> None:
            rec["problems"].append(msg)
        if rec["host_rc"] != args.expect_exit:
            problem(f"host rc {rec['host_rc']} != expected exit {args.expect_exit}")
        if rec["remote_bit_md5"] != rec["bit_md5"]:
            problem("remote bit md5 differs from local bit")
        for token in ([b"Run /init as init process", marker, prompt]
                      + [t.encode() for t in args.expect_contains]):
            if token not in stdout:
                problem(f"stdout missing {token!r}")
        if rec["kernel_size"] is None or rec["initramfs_size"] != cpio.stat().st_size:
            problem("linux load stderr did not report the expected sizes")
        if not (rec["kernel_write_s"] > 0 and rec["initramfs_write_s"] > 0):
            problem("load write timings missing from host stderr")
        if not check_write_window(rec, args):
            problem(f"total write {rec['total_write_s']} s outside "
                    f"[{args.min_load_s}, {args.max_load_s}] s")
        rec["status"] = "PASS" if not rec["problems"] else "FAIL"
    print(json.dumps(rec, indent=2))
    save_json(args.json_out, rec)
    return 0 if rec["status"] == "PASS" else 1


def _interactive_run(board: Board, args, cmd: list[str], prompt: bytes,
                     exit_text: str):
    """Drive one interactive host process over an ssh pty.

    Sends the command line after the first shell prompt, the exit line after
    the next prompt, and captures the whole transcript.  Returns
    (rc, transcript_bytes, timed_out).
    """
    remote_cmd = f"{board._cd} && timeout {args.proc_timeout_s}s {cmd_string(cmd)}"
    argv = ["ssh", "-tt", board.remote, remote_cmd]
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=True)
    capture = bytearray()
    lock = threading.Lock()
    state = {"prompts": 0, "sent_cmd": False, "sent_exit": False}
    command_line = (args.interactive_command + "\n").encode()

    def handle_output(chunk: bytes) -> None:
        with lock:
            capture.extend(chunk)
            seen = bytes(capture)
            prompts = seen.count(prompt)
            while state["prompts"] < prompts:
                state["prompts"] += 1
                if state["prompts"] == 1 and not state["sent_cmd"]:
                    state["sent_cmd"] = True
                    try:
                        proc.stdin.write(command_line)
                        proc.stdin.flush()
                    except (BrokenPipeError, ValueError):
                        pass
                elif state["prompts"] == 2 and not state["sent_exit"]:
                    state["sent_exit"] = True
                    try:
                        proc.stdin.write((exit_text + "\n").encode())
                        proc.stdin.flush()
                        proc.stdin.close()
                    except (BrokenPipeError, ValueError):
                        pass

    def reader(stream):
        try:
            while True:
                chunk = os.read(stream.fileno(), 4096)
                if not chunk:
                    break
                sys.stdout.buffer.write(chunk)
                sys.stdout.buffer.flush()
                handle_output(chunk)
        except (OSError, ValueError):
            pass

    t_out = threading.Thread(target=reader, args=(proc.stdout,), daemon=True)
    t_err = threading.Thread(target=reader, args=(proc.stderr,), daemon=True)
    t_out.start()
    t_err.start()
    timed_out = False
    try:
        rc = proc.wait(timeout=args.proc_timeout_s + 30)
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
        try:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
        except OSError:
            pass
        t_out.join(timeout=2)
        t_err.join(timeout=2)
    with lock:
        return rc, bytes(capture), timed_out


def mode_interactive(args, board: Board) -> int:
    image = Path(args.image)
    cpio = Path(args.initramfs)
    marker, prompt = init_contract()
    extra = [(str(image), "vmlinux"), (str(cpio), "initramfs.cpio")]
    bvl.stage_common(board, args, extra)
    with board_lock(board):
        settle_ms = bvl.program_and_settle(board, args, "interactive")
        remote_bit_md5 = board._remote_md5(args.bit_name)
        cmd = host_command(args, interactive=True, script_name=None)
        t0 = time.monotonic()
        rc, transcript, timed_out = _interactive_run(
            board, args, cmd, prompt, f"exit {args.expect_exit}")
        wall = time.monotonic() - t0
        work = Path(args.work_dir)
        work.mkdir(parents=True, exist_ok=True)
        (work / "interactive.transcript").write_bytes(transcript)
        text = transcript.decode("utf-8", "replace")
        rec = {
            "mode": args.mode, "settle_ms": settle_ms,
            "host_rc": rc, "timed_out": timed_out,
            "wall_s": round(wall, 2),
            "bit_md5": md5(Path(args.bit).read_bytes()),
            "remote_bit_md5": remote_bit_md5,
            "image_md5": md5(image.read_bytes()),
            "initramfs_md5": md5(cpio.read_bytes()),
            "host_md5": md5(Path(args.host).read_bytes()),
            "expect_exit": args.expect_exit,
            "command": args.interactive_command,
            **load_timings(text),
            "problems": [],
        }
        def problem(msg: str) -> None:
            rec["problems"].append(msg)
        if timed_out:
            problem("interactive session timed out")
        if rc != args.expect_exit:
            problem(f"host rc {rc} != expected exit {args.expect_exit}")
        if rec["remote_bit_md5"] != rec["bit_md5"]:
            problem("remote bit md5 differs from local bit")
        for token in ([b"Run /init as init process", marker, prompt,
                       args.interactive_command.encode(),
                       args.interactive_result.encode()]
                      + [t.encode() for t in args.expect_contains]):
            if token not in transcript:
                problem(f"transcript missing {token!r}")
        if not (rec["kernel_write_s"] > 0 and rec["initramfs_write_s"] > 0):
            problem("load write timings missing from transcript")
        if not check_write_window(rec, args):
            problem(f"total write {rec['total_write_s']} s outside "
                    f"[{args.min_load_s}, {args.max_load_s}] s")
        rec["status"] = "PASS" if not rec["problems"] else "FAIL"
    print(json.dumps(rec, indent=2))
    save_json(args.json_out, rec)
    return 0 if rec["status"] == "PASS" else 1


def mode_truncated_initramfs(args, board: Board) -> int:
    image = Path(args.image)
    cpio = Path(args.initramfs)
    data = cpio.read_bytes()
    truncated = data[:max(1, len(data) - 24)]
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    trunc_local = work / "truncated-initramfs.cpio"
    trunc_local.write_bytes(truncated)
    input_local = work / "truncated-input.txt"
    input_local.write_bytes(b"echo SHOULD-NOT-RUN; exit 0\n")
    extra = [(str(image), "vmlinux"), (str(trunc_local), "initramfs.cpio"),
             (str(input_local), "input.txt")]
    bvl.stage_common(board, args, extra)
    with board_lock(board):
        settle_ms = bvl.program_and_settle(board, args, "bad-initramfs")
        remote_bit_md5 = board._remote_md5(args.bit_name)
        cmd = cmd_string(host_command(args, interactive=False,
                                      script_name="input.txt") +
                         ["--trace=trace.txt"])
        res = board.run_timed(cmd, 120)
        stdout = res.stdout or b""
        stderr = res.stderr or b""
        (work / "bad-host.out").write_bytes(stdout)
        (work / "bad-host.err").write_bytes(stderr)
        trace = b""
        st = board._ssh("cat trace.txt 2>/dev/null")
        if st.returncode == 0:
            trace = st.stdout or b""
        (work / "bad-host.trace").write_text(trace.decode("utf-8", "replace"))
        err_text = stderr.decode("utf-8", "replace")
        rec = {
            "mode": args.mode, "settle_ms": settle_ms,
            "host_rc": res.returncode,
            "bit_md5": md5(Path(args.bit).read_bytes()),
            "remote_bit_md5": remote_bit_md5,
            "host_md5": md5(Path(args.host).read_bytes()),
            "truncated_size": len(truncated),
            "original_size": len(data),
            "error_line": next((ln for ln in err_text.splitlines()
                                if "INITRAMFS-FORMAT" in ln), ""),
            "trace_writes": sum(1 for ln in trace.decode("utf-8", "replace").splitlines()
                                if ln.startswith("W ")),
            "released": bool(RELEASE_RE.search(err_text)),
            "problems": [],
        }
        def problem(msg: str) -> None:
            rec["problems"].append(msg)
        if rec["host_rc"] != 2:
            problem(f"host rc {rec['host_rc']} != 2")
        if "INITRAMFS-FORMAT" not in err_text:
            problem("stderr does not name INITRAMFS-FORMAT")
        if rec["trace_writes"] != 0:
            problem("host issued TSI writes for a truncated initramfs")
        if rec["released"]:
            problem("host released the hart despite the bad initramfs")
        if rec["remote_bit_md5"] != rec["bit_md5"]:
            problem("remote bit md5 differs from local bit")
        rec["status"] = "PASS" if not rec["problems"] else "FAIL"
    print(json.dumps(rec, indent=2))
    save_json(args.json_out, rec)
    return 0 if rec["status"] == "PASS" else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mode", choices=("boot", "interactive",
                                       "truncated-initramfs"), required=True)
    ap.add_argument("--remote", default="fire")
    ap.add_argument("--board-dir", required=True)
    ap.add_argument("--work-dir", default="/tmp/opencode/vast-linux-boot")
    ap.add_argument("--bit", default=str(bvl.DEFAULT_BIT))
    ap.add_argument("--bit-name", default="top_genesys2_vast_50mhz.bit")
    ap.add_argument("--program-tcl",
                    default=str(REPO / "hdl/board-genesys2/program.tcl"))
    ap.add_argument("--vivado-lab", default=bvl.DEFAULT_VIVADO_LAB)
    ap.add_argument("--host", default=str(bvl.DEFAULT_HOST))
    ap.add_argument("--image", required=True)
    ap.add_argument("--initramfs", required=True)
    ap.add_argument("--script", default=None)
    ap.add_argument("--interactive-command", default="echo DADAO-LINUX-INTERACTIVE-OK")
    ap.add_argument("--interactive-result", default="DADAO-LINUX-INTERACTIVE-OK")
    ap.add_argument("--expect-exit", type=int, default=7)
    ap.add_argument("--expect-contains", action="append", default=[])
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--settle-timeout-ms", type=int, default=120000)
    ap.add_argument("--settle-interval-ms", type=int, default=20)
    ap.add_argument("--proc-timeout-s", type=int, default=2400)
    ap.add_argument("--min-load-s", type=float, default=360.0)
    ap.add_argument("--max-load-s", type=float, default=1500.0)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    for path, what in ((args.image, "kernel image"), (args.initramfs, "initramfs")):
        if not Path(path).is_file():
            raise SetupError(f"missing {what}: {path}")
    if args.mode == "boot" and (not args.script or not Path(args.script).is_file()):
        raise SetupError("--script is required for boot mode")
    Path(args.work_dir).mkdir(parents=True, exist_ok=True)
    if args.json_out is None:
        args.json_out = str(Path(args.work_dir) / f"board-{args.mode}.json")
    args.host_remote = "./" + Path(args.host).name
    try:
        board = Board(args.remote, args.board_dir)
        if args.mode == "boot":
            return mode_boot(args, board)
        if args.mode == "interactive":
            return mode_interactive(args, board)
        return mode_truncated_initramfs(args, board)
    except SetupError as exc:
        print(f"board_vast_linux_boot: SETUP ERROR: {exc}", file=sys.stderr)
        return 2
    except RemoteTimeout as exc:
        print(f"board_vast_linux_boot: TIMEOUT: {exc}", file=sys.stderr)
        return 1
    except DesyncError as exc:
        print(f"board_vast_linux_boot: DESYNC: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
