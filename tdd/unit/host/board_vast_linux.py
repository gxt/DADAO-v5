#!/usr/bin/env python3
"""board_vast_linux -- Genesys2 board runner for the Vast Linux k0 chain.

Runs the Linux FPGA bitstream on the shared board (`fire`, serialized through
``Board.lock`` / ``.dadao/board.lock``) and drives ``dadao_tsi_host`` for:

  * ``marker``             - load the marker kernel raw image + 15-field boot
                             info into DDR over TSI, release through the
                             hmon VERSION/MAILBOX handshake, wait for the
                             marker-ready word and read back the 32-byte marker
                             block (power -> hmon_k0 -> smon_k0 -> kernel);
  * ``marker-bad-bootinfo`` - write the same load without release, corrupt the
                             boot info magic over TSI, release, and require the
                             kernel marker to stay absent (smon's read-only
                             validation rejects it);
  * ``big``                - write a large deterministic pattern to DDR and
                             read it back with ``--verify`` (md5 + wall time).

Every mode programs the bitstream first (one release per program: the Linux
k0 chain never returns to power_wait).  Payload staging follows Process-07:
only the bitstream, program.tcl, host binary, the test payloads and a README
with md5s are copied to the board directory.  Exit 0 iff the mode's check
passes; 1 if the board result fails/times out; 2 setup error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from board_common import (  # noqa: E402
    Board, DesyncError, RemoteTimeout, SetupError, board_lock, md5,
)

DEFAULT_HOST = REPO / ".work/build/host/dadao_tsi_host"
DEFAULT_VIVADO_LAB = "/tools/Xilinx/2025.1.1/Vivado_Lab/bin/vivado_lab"
DEFAULT_BIT = (REPO / ".work/evidence/fpga/board"
               / "top_genesys2_vast_50mhz.bit")
CONTRACT = REPO / "sdd" / "data" / "linux-boot.yaml"
DATA = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
PARTS = {p["name"]: p for p in DATA["memory_map"] if p.get("start") is not None}
BOOT_INFO_PA = int(PARTS["boot_info"]["pa_start"])
BOOT_INFO_VA = int(PARTS["boot_info"]["start"])
BOOT_INFO_MAGIC = next(f for f in DATA["boot_info"]["fields"]
                       if f["name"] == "magic")
MARKER_PA = 0x20_0000
MARKER_WORDS = 4
MARKER_BYTES = MARKER_WORDS * 8
BIG_PA = 0x0800_0000
SEED = 0


def marker_expected() -> bytes:
    """First 32 bytes of boot info (all contract-fixed fields)."""
    fields = {f["name"]: f for f in DATA["boot_info"]["fields"]}
    magic = int(fields["magic"]["value"])
    version = int(fields["version"]["value"])
    size = int(fields["size"]["value"])
    ram_base = int(fields["ram_base"]["value"])
    ram_size = int(fields["ram_size"]["value"])
    kernel_base = int(fields["kernel_base"]["value"])
    return (magic.to_bytes(4, "big") + version.to_bytes(2, "big") +
            size.to_bytes(2, "big") + ram_base.to_bytes(8, "big") +
            ram_size.to_bytes(8, "big") + kernel_base.to_bytes(8, "big"))


def make_pattern(path: Path, nbytes: int) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    path.write_bytes(rng.randbytes(nbytes))
    return hashlib.md5(path.read_bytes()).hexdigest()


def run_host(board: Board, cmd: str, seconds: int):
    res = board.run_timed(cmd, seconds)
    return res


def read_lines(stdout: bytes):
    return (stdout or b"").decode("utf-8", "replace").splitlines()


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
        f"purpose=Kaiwu-Vast FPGA Linux k0 chain board test ({args.mode})",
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


def program_and_settle(board: Board, args, tag: str) -> float:
    log = board.reburn(args.vivado_lab, Path(args.program_tcl).name,
                       args.bit_name, f"{args.mode}-{tag}")
    settle_ms = board.settle(args.host_remote, args.tty, args.baud,
                             args.uart_timeout_ms, args.settle_timeout_ms,
                             args.settle_interval_ms, profile="vast")
    print(f"board_vast_linux: program={log} settle_ms={settle_ms:.1f}")
    return settle_ms


def host_base(args) -> str:
    return (f"./dadao_tsi_host --transport=uart:{args.tty}:{args.baud} "
            f"--uart-timeout-ms={args.uart_timeout_ms} ")


def mode_marker_board(args, board: Board) -> int:
    expected = marker_expected()
    zero = Path(args.work_dir) / "zero-marker.bin"
    zero.parent.mkdir(parents=True, exist_ok=True)
    zero.write_bytes(b"\x00" * MARKER_BYTES)
    bad = Path(args.work_dir) / "bad-bootinfo-magic.bin"
    bad.write_bytes((int(BOOT_INFO_MAGIC["value"]) ^ 1).to_bytes(4, "big"))
    stage_common(board, args, [(args.image, "marker_kernel.bin"),
                               (zero, "zero-marker.bin"),
                               (bad, "bad-magic.bin")])
    with board_lock(board):
        settle_ms = program_and_settle(board, args, "marker")
        cmd = (host_base(args) + f"--profile=vast --window=ddr "
               f"--write=zero-marker.bin@0x{MARKER_PA:x} "
               f"--linux-kernel=marker_kernel.bin --verify "
               f"--wait-word=0x{MARKER_PA + 0x1c:x}@4@{args.marker_wait_ms}")
        res = run_host(board, cmd, args.proc_timeout_s)
        out = res.stdout or b""
        err = res.stderr or b""
        (Path(args.work_dir) / "marker-host.out").write_bytes(out)
        (Path(args.work_dir) / "marker-host.err").write_bytes(err)
        ok = res.returncode == 0 and b"WORD 0x20001c 4 00100000" in out
        # second invocation: full 32-byte marker readback
        res2 = run_host(board, host_base(args) +
                        f"--profile=vast --window=ddr --read=0x{MARKER_PA:x}@{MARKER_BYTES}",
                        args.proc_timeout_s)
        (Path(args.work_dir) / "marker-read.out").write_bytes(res2.stdout or b"")
        (Path(args.work_dir) / "marker-read.err").write_bytes(res2.stderr or b"")
        got = b""
        for ln in read_lines(res2.stdout):
            if ln.startswith("READ "):
                parts = ln.split()
                if len(parts) == 4:
                    got = bytes.fromhex(parts[3])
        ok = ok and res2.returncode == 0 and got == expected
        rec = {
            "mode": args.mode, "status": "PASS" if ok else "FAIL",
            "settle_ms": settle_ms,
            "host_rc": res.returncode, "read_rc": res2.returncode,
            "marker_got": got.hex(), "marker_want": expected.hex(),
            "bit_md5": md5(Path(args.bit).read_bytes()),
        }
    print(json.dumps(rec, indent=2))
    Path(args.json_out).write_text(json.dumps(rec, indent=2) + "\n")
    return 0 if ok else 1


def mode_bad_bootinfo(args, board: Board) -> int:
    zero = Path(args.work_dir) / "zero-marker.bin"
    zero.parent.mkdir(parents=True, exist_ok=True)
    zero.write_bytes(b"\x00" * MARKER_BYTES)
    bad = Path(args.work_dir) / "bad-bootinfo-magic.bin"
    bad.write_bytes((int(BOOT_INFO_MAGIC["value"]) ^ 1).to_bytes(4, "big"))
    stage_common(board, args, [(args.image, "marker_kernel.bin"),
                               (zero, "zero-marker.bin"),
                               (bad, "bad-magic.bin")])
    with board_lock(board):
        settle_ms = program_and_settle(board, args, "bad-bootinfo")
        res0 = run_host(board, host_base(args) +
                        f"--profile=vast --window=ddr "
                        f"--write=zero-marker.bin@0x{MARKER_PA:x} "
                        f"--linux-kernel=marker_kernel.bin --verify "
                        f"--linux-no-release", args.proc_timeout_s)
        res1 = run_host(board, host_base(args) +
                        f"--profile=vast --window=ddr "
                        f"--write=bad-magic.bin@0x{BOOT_INFO_PA:x}",
                        args.proc_timeout_s)
        res2 = run_host(board, host_base(args) +
                        f"--profile=vast --window=hmon --exit-after-release",
                        args.proc_timeout_s)
        res3 = run_host(board, host_base(args) +
                        f"--profile=vast --window=ddr "
                        f"--wait-word=0x{MARKER_PA:x}@4@{args.bad_wait_ms}",
                        args.proc_timeout_s)
        (Path(args.work_dir) / "bad-host.out").write_text(
            (res3.stdout or b"").decode("utf-8", "replace"))
        (Path(args.work_dir) / "bad-host.err").write_text(
            (res3.stderr or b"").decode("utf-8", "replace"))
        ok = (res0.returncode == 0 and res1.returncode == 0 and
              res2.returncode == 0 and res3.returncode == 3)
        rec = {
            "mode": args.mode, "status": "PASS" if ok else "FAIL",
            "settle_ms": settle_ms,
            "load_rc": res0.returncode, "bad_write_rc": res1.returncode,
            "release_rc": res2.returncode, "wait_rc": res3.returncode,
            "expect": "wait_rc==3 (marker stays zero; smon rejects bad magic)",
        }
    print(json.dumps(rec, indent=2))
    Path(args.json_out).write_text(json.dumps(rec, indent=2) + "\n")
    return 0 if ok else 1


def parse_wall(stderr: bytes, pattern: str):
    m = re.search(pattern, stderr.decode("utf-8", "replace"))
    return float(m.group(1)) if m else None


def mode_big(args, board: Board) -> int:
    pat = Path(args.pattern) if args.pattern else Path(
        args.work_dir) / f"big-pattern-{args.big_bytes}.bin"
    if args.pattern:
        if not pat.is_file():
            raise SetupError(f"missing pattern: {pat}")
        expect_md5 = hashlib.md5(pat.read_bytes()).hexdigest()
    else:
        expect_md5 = make_pattern(pat, args.big_bytes)
    stage_common(board, args, [(pat, "big-pattern.bin")])
    with board_lock(board):
        settle_ms = program_and_settle(board, args, "big")
        t0 = time.monotonic()
        cmd = (host_base(args) + f"--profile=vast --window=ddr "
               f"--write=big-pattern.bin@0x{BIG_PA:x} --verify")
        res = run_host(board, cmd, args.proc_timeout_s)
        wall = time.monotonic() - t0
        out = res.stdout or b""
        err = res.stderr or b""
        (Path(args.work_dir) / "big-host.out").write_bytes(out)
        (Path(args.work_dir) / "big-host.err").write_bytes(err)
        m = re.search(rb"VERIFY (0x[0-9a-f]+) (\d+) write OK md5=([0-9a-f]{32})", out)
        got_md5 = m.group(3).decode() if m else ""
        write_s = parse_wall(err, r"write wrote \d+ bytes at 0x[0-9a-f]+ in ([0-9.]+) s")
        verify_s = parse_wall(err, r"verify write \d+ bytes at 0x[0-9a-f]+ in ([0-9.]+) s")
        ok = (res.returncode == 0 and m is not None and got_md5 == expect_md5 and
              m.group(2) == str(pat.stat().st_size).encode())
        rec = {
            "mode": args.mode, "status": "PASS" if ok else "FAIL",
            "settle_ms": settle_ms, "host_rc": res.returncode,
            "bytes": pat.stat().st_size, "md5_want": expect_md5,
            "md5_got": got_md5, "write_s": write_s, "verify_s": verify_s,
            "wall_s": round(wall, 2),
        }
    print(json.dumps(rec, indent=2))
    Path(args.json_out).write_text(json.dumps(rec, indent=2) + "\n")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mode", choices=("marker", "marker-bad-bootinfo", "big"),
                    required=True)
    ap.add_argument("--remote", default="fire")
    ap.add_argument("--board-dir", required=True)
    ap.add_argument("--work-dir", default="/tmp/opencode/vast-linux-board")
    ap.add_argument("--bit", default=str(DEFAULT_BIT))
    ap.add_argument("--bit-name", default="top_genesys2_vast_50mhz.bit")
    ap.add_argument("--program-tcl",
                    default=str(REPO / "hdl/board-genesys2/program.tcl"))
    ap.add_argument("--vivado-lab", default=DEFAULT_VIVADO_LAB)
    ap.add_argument("--host", default=str(DEFAULT_HOST))
    ap.add_argument("--image", default=None)
    ap.add_argument("--pattern", default=None)
    ap.add_argument("--big-bytes", type=int, default=8 * 1024 * 1024)
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--settle-timeout-ms", type=int, default=120000)
    ap.add_argument("--settle-interval-ms", type=int, default=20)
    ap.add_argument("--marker-wait-ms", type=int, default=10000)
    ap.add_argument("--bad-wait-ms", type=int, default=3000)
    ap.add_argument("--proc-timeout-s", type=int, default=120)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    Path(args.work_dir).mkdir(parents=True, exist_ok=True)
    if args.json_out is None:
        args.json_out = str(Path(args.work_dir) / f"board-{args.mode}.json")
    if args.mode in ("marker", "marker-bad-bootinfo"):
        if not args.image:
            raise SetupError("--image (marker kernel flat image) is required")
        if not Path(args.image).is_file():
            raise SetupError(f"missing marker image: {args.image}")
    if args.mode == "big":
        args.proc_timeout_s = max(args.proc_timeout_s, 2700)
    args.host_remote = None
    try:
        board = Board(args.remote, args.board_dir)
        # remote host path is relative to the board directory
        args.host_remote = "./" + Path(args.host).name
        if args.mode == "marker":
            return mode_marker_board(args, board)
        if args.mode == "marker-bad-bootinfo":
            return mode_bad_bootinfo(args, board)
        return mode_big(args, board)
    except SetupError as exc:
        print(f"board_vast_linux: SETUP ERROR: {exc}", file=sys.stderr)
        return 2
    except RemoteTimeout as exc:
        print(f"board_vast_linux: TIMEOUT: {exc}", file=sys.stderr)
        return 1
    except DesyncError as exc:
        print(f"board_vast_linux: DESYNC: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
