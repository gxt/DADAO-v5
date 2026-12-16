#!/usr/bin/env python3
"""board_inst_run -- run `tdd/inst` `.S` carriers on the real Genesys2 board.

For every given `.S`:

  1. build two ELFs from the same source:
       * default image  -> semihosting `trap` path (the *sim oracle*, QEMU);
       * `-defsym DADAO_SEMIHOST_TOHOST=1`
         -> board image (path A for signature/exit; the case
         body still fires the raw `trap` and the hmon frame is asserted).
  2. capture the oracle signature stream by running the default image on
     `qemu-system-dadao -M kaiwu-tiny` (the same oracle as L2 `check-inst-asm`);
     its length is `8 * <checkpoints>` derived from the `.S` by
     `tdd/ee-tiny/run_inst_tiny.py:scan_source` (no hard-coded counts);
  3. on the board (burner host, flow): program the bitstream +
     settle-probe **once**, then `--load=<bin>@0x2000` for the first case and
     `--rearm --load=...` for every following case, capturing
     guest exit + console; only a TIMEOUT/DESYNC re-programs (<= max-reburn);
  4. a **separate** `--read=0x1000@<8*checks>` invocation fetches the SRAM
     signature (load and read must not share one invocation);
  5. compare, byte for byte: board console == oracle, SRAM SIGNATURE == oracle,
     guest exit == oracle exit.

Failure split (`ISS-548`): a transport error (UART timeout / closed tty / a
post-reset `VERSION` probe that is not zero) is reported as **LINK-DESYNC**,
never as a case failure; a desynced link is recovered by re-programming the
bitstream, at most `--max-reburn` (default 3) times, then the case is reported
as DESYNC and the runner moves on.  A guest exit code (0..255) with a clean
transport is a **case** result and is compared with the oracle.

`--inject-sig-flip <byte>` flips one byte of the expected signature.  It exists
only to prove the signature check has a reachable FAIL; the board result is
unchanged.

Exit code: 0 iff every case is PASS; 1 if any case is FAIL/DESYNC; 2 setup
error (missing tool, build/oracle failure, ssh failure).

Requires ssh/scp access to the burner host (`--remote`, default `fire`) and the
board already wired (UART + JTAG).  Power cycling / replugging is never done
here.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools" / "infra"))
sys.path.insert(0, str(REPO / "tdd" / "shared"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import signature  # noqa: E402
from board_common import (  # noqa: E402
    Board, SetupError, board_lock, md5, run_loaded_case,
)

DEFAULT_LDS = REPO / "tdd/ee-tiny/tests_inst_tiny.lds"
DEFAULT_HOST = REPO / ".work/build/host/dadao_tsi_host"
DEFAULT_VIVADO_LAB = "/tools/Xilinx/2025.1.1/Vivado_Lab/bin/vivado_lab"
# sdd/spec/Kaiwu §5.5/§6.2.1: the Tiny host judges a case complete on a valid
# EXIT_BLOCK (reason non-zero) and reads the signature from +0x1000.
EXIT_BLOCK_OFF = 0x30
EXIT_REASON = 0x20026
PS_CMD = ("ps -eo pid=,args= | grep -E '[v]ivado_lab|[d]adao_tsi_host' "
          "| grep -v 'bash -c' || true")


def ps_check(board) -> None:
    """编程前排除其它会话遗留的板访问进程（板锁只约束守约者）。"""
    res = board.run(PS_CMD)
    lines = [line.strip() for line in
             res.stdout.decode("utf-8", "replace").splitlines() if line.strip()]
    if lines:
        raise SetupError("board 忙：板锁外的 vivado_lab/dadao_tsi_host 进程："
                         + " | ".join(lines[:5]))


def load_scan_source():
    """Import `scan_source` from tdd/ee-tiny/run_inst_tiny.py (single source)."""
    path = REPO / "tdd/ee-tiny/run_inst_tiny.py"
    spec = importlib.util.spec_from_file_location("inst_suite", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.scan_source


# ---------------------------------------------------------------------------
# Local build / oracle
# ---------------------------------------------------------------------------
def build_image(toolbin: Path, src: Path, lds: Path, outdir: Path, stem: str,
                board: bool) -> Path:
    suffix = "board" if board else "sim"
    obj = outdir / f"{stem}.{suffix}.o"
    elf = outdir / f"{stem}.{suffix}.elf"
    cmd = [str(toolbin / "llvm-mc"), "--triple=dadao-unknown-elf", "-filetype=obj"]
    if board:
        # Board = FPGA delivery form (contract-semihosting §1): a semihosting
        # `trap` enters the hmon vector instead of being short-circuited.
        # TOHOST supplies the guest-side signature/exit client; the case body
        # always fires a raw `trap` (removed the form switch).
        cmd += ["-defsym", "DADAO_SEMIHOST_TOHOST=1"]
    cmd += [str(src), "-o", str(obj)]
    for step in (cmd,
                 [str(toolbin / "ld.lld"), "-T", str(lds), str(obj), "-o", str(elf)]):
        res = subprocess.run(step, capture_output=True, text=True)
        if res.returncode != 0:
            raise SetupError(f"build failed: {' '.join(step)}\n{res.stderr[-800:]}")
    return elf


def make_payload(toolbin: Path, elf: Path, outdir: Path, stem: str) -> Path:
    out = outdir / f"{stem}.board.bin"
    res = subprocess.run([str(toolbin / "llvm-objcopy"), "-O", "binary",
                          str(elf), str(out)], capture_output=True, text=True)
    if res.returncode != 0:
        raise SetupError(f"objcopy failed: {res.stderr[-400:]}")
    return out


def oracle(cfg, sim_elf: Path, outdir: Path, stem: str, checks: int) -> bytes:
    out = outdir / f"{stem}.qemu.out"
    log = outdir / f"{stem}.qemu.log"
    qemu = cfg["toolbin"] / "qemu-system-dadao"
    rc, blob, _ = signature.capture("qemu", image=sim_elf, bootrom=cfg["bootrom"],
                                    out=out, log=log,
                                    timeout=cfg["qemu_timeout"], qemu=qemu)
    if rc != 0:
        raise SetupError(f"QEMU oracle rc={rc} (expected 0); see {log}")
    try:
        slots = signature.parse(blob, checks, sentinel=False)
    except signature.SignatureError as exc:
        raise SetupError(f"QEMU oracle stream invalid: {exc}")
    if not checks:
        return blob
    if signature.unwritten(slots):
        raise SetupError("QEMU oracle left signature slots unwritten")
    return blob


# ---------------------------------------------------------------------------
# One case
# ---------------------------------------------------------------------------
def run_case(cfg, board: Board, src: Path, record_list) -> dict:
    rel = src.relative_to(REPO).as_posix()
    stem = rel.replace("/", "__").removesuffix(".S")
    rec = {"src": rel, "status": "SETUP", "attempts": 0, "wall_s": 0.0}
    started = time.time()
    outdir = cfg["work"] / stem
    outdir.mkdir(parents=True, exist_ok=True)

    scan = cfg["scan_source"](src)
    if not scan["pts_ok"]:
        raise SetupError(f"{rel}: checkpoint numbers are not contiguous")
    checks = scan["checks"]
    rec["checks"] = checks
    rec["faults"] = len(scan["faults"])
    rec["sig_len"] = 8 * checks

    sim_elf = build_image(cfg["toolbin"], src, cfg["lds"], outdir, stem, board=False)
    board_elf = build_image(cfg["toolbin"], src, cfg["lds"], outdir, stem, board=True)
    payload = make_payload(cfg["toolbin"], board_elf, outdir, stem)

    want = oracle(cfg, sim_elf, outdir, stem, checks)
    if cfg["inject_sig_flip"] is not None and cfg["inject_used"][0] is False:
        flip = cfg["inject_sig_flip"]
        if flip >= len(want):
            raise SetupError(f"--inject-sig-flip {flip} outside {len(want)}-byte stream")
        mutated = bytearray(want)
        mutated[flip] ^= 0xFF
        want = bytes(mutated)
        cfg["inject_used"][0] = True
        rec["injected"] = f"sig byte {flip} flipped"
    rec["oracle_len"] = len(want)
    rec["oracle_md5"] = md5(want)

    board.stage(payload, payload.name, check_window=True)
    rec["payload"] = payload.name
    rec["payload_bytes"] = payload.stat().st_size

    def persist_load(load):
        (outdir / f"{stem}.console").write_bytes(load.stdout)
        (outdir / f"{stem}.stdout.log").write_bytes(load.stderr)

    run = run_loaded_case(board, cfg, image=payload.name, tag=stem,
                          sig_read=(0x1000, 8 * checks) if checks else None,
                          extra_reads=[(EXIT_BLOCK_OFF, 16)],
                          on_load=persist_load)
    rec["attempts"] = run.attempts
    exit_block = run.reads.get(EXIT_BLOCK_OFF, b"")
    rec["exit_block"] = exit_block.hex()
    rec["exit_reason"] = (int.from_bytes(exit_block[:8], "big")
                          if len(exit_block) == 16 else None)
    rec["exit_code_word"] = (int.from_bytes(exit_block[8:], "big")
                             if len(exit_block) == 16 else None)
    if run.settle_ms is not None:
        rec["settle_ms"] = run.settle_ms
    if run.program_log:
        rec["program_log"] = run.program_log
    if run.desync_events:
        rec["desync_events"] = run.desync_events

    if run.status == "DESYNC":
        rec["status"] = "DESYNC"
        rec["detail"] = run.error
        rec["wall_s"] = round(time.time() - started, 2)
        record_list.append(rec)
        return rec

    if run.status == "TIMEOUT":
        # A live link after the timeout = guest hang = case failure.  The
        # signature may already be complete (all checks ran, only the final
        # semihosting dump/exit hung); record it so the diagnosis is "hang",
        # not "wrong result".
        sig = run.sig
        if checks:
            (outdir / f"{stem}.sig.bin").write_bytes(sig)
        rec.update({"exit": None, "want_exit": 0, "sig_len": 8 * checks,
                    "sig_got_md5": md5(sig), "sig_ok": sig == want,
                    "console_len": 0, "console_ok": (b"" == want),
                    "sig_first_diff": next((i for i, (a, b) in
                                            enumerate(zip(sig, want)) if a != b),
                                           min(len(sig), len(want))) if sig != want else None})
        rec["status"] = "FAIL"
        rec["detail"] = run.error + ("; signature matches oracle"
                                     if rec["sig_ok"] else "; signature differs")
        rec["wall_s"] = round(time.time() - started, 2)
        record_list.append(rec)
        return rec

    if run.sig != want:
        first = next((i for i, (a, b) in enumerate(zip(run.sig, want)) if a != b),
                     min(len(run.sig), len(want)))
        rec["sig_first_diff"] = first
    if checks:
        (outdir / f"{stem}.sig.bin").write_bytes(run.sig)
    rec["exit"] = run.exit
    rec["want_exit"] = 0
    rec["console_len"] = len(run.console)
    rec["console_md5"] = md5(run.console)
    rec["sig_got_md5"] = md5(run.sig)
    ok_exit = run.exit == 0
    ok_console = run.console == want
    ok_sig = run.sig == want
    ok_exit_block = (rec["exit_reason"] == EXIT_REASON
                     and rec["exit_code_word"] == 0)
    rec.update({"exit_ok": ok_exit, "console_ok": ok_console,
                "sig_ok": ok_sig, "exit_block_ok": ok_exit_block})
    rec["status"] = ("PASS" if (ok_exit and ok_console and ok_sig
                                and ok_exit_block) else "FAIL")
    if not ok_sig:
        idx = rec.get("sig_first_diff")
        rec["detail"] = (f"signature mismatch at byte {idx} "
                         f"(checkpoint {idx // 8})" if idx is not None
                         else "signature mismatch")
    elif not ok_console:
        rec["detail"] = "console stream differs from oracle"
    elif not ok_exit:
        rec["detail"] = f"guest exit {run.exit} != oracle 0"
    elif not ok_exit_block:
        rec["detail"] = ("EXIT_BLOCK invalid: reason=%r code=%r"
                         % (rec["exit_reason"], rec["exit_code_word"]))
    rec["wall_s"] = round(time.time() - started, 2)
    record_list.append(rec)
    return rec


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", action="append", default=[],
                    help="`.S` carrier (relative to repo root; repeatable)")
    ap.add_argument("--list", default=None, help="file with one `.S` path per line")
    ap.add_argument("--remote", default="fire", help="ssh alias of the burner host")
    ap.add_argument("--board-dir", required=True,
                    help="payload directory on the burner (Process-07 §5d layout)")
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--load-timeout-ms", type=int, default=60000)
    ap.add_argument("--proc-timeout-s", type=int, default=180,
                    help="per-invocation remote process budget (a normal load "
                         "takes ~40-55 s; a hung guest is cut at this)")
    ap.add_argument("--bit", default=None, help="local bitstream to stage")
    ap.add_argument("--bit-name", default="top_genesys2_50mhz.bit",
                    help="bitstream file name used on the board")
    ap.add_argument("--program-tcl", default=str(REPO / "hdl/board-genesys2/program.tcl"))
    ap.add_argument("--vivado-lab", default=DEFAULT_VIVADO_LAB)
    ap.add_argument("--host", default=str(DEFAULT_HOST),
                    help="local dadao_tsi_host binary to stage")
    ap.add_argument("--llvm-mc-dir", default=None, help="override tool bin directory")
    ap.add_argument("--lds", default=str(DEFAULT_LDS))
    ap.add_argument("--bootrom", default=None)
    ap.add_argument("--work", default="/tmp/opencode/fpga-build")
    ap.add_argument("--max-reburn", type=int, default=3)
    ap.add_argument("--settle-timeout-ms", type=int, default=120000,
                    help="poll-read deadline after a bitstream program")
    ap.add_argument("--settle-interval-ms", type=int, default=20,
                    help="sleep between settle probe attempts")
    ap.add_argument("--qemu-timeout", type=int, default=120)
    ap.add_argument("--inject-sig-flip", type=int, default=None,
                    help="flip one expected signature byte (reachable-FAIL self-test)")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()

    srcs = list(args.src)
    if args.list:
        for line in Path(args.list).read_text().splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                srcs.append(line)
    if not srcs:
        print("board_inst_run: no --src/--list given", file=sys.stderr)
        return 2
    src_paths = [(REPO / s).resolve() if not Path(s).is_absolute() else Path(s)
                 for s in srcs]
    for p in src_paths:
        if not p.is_file():
            print(f"board_inst_run: missing source {p}", file=sys.stderr)
            return 2

    toolbin = Path(args.llvm_mc_dir) if args.llvm_mc_dir else paths.host_toolchain_bin()
    bootrom = Path(args.bootrom) if args.bootrom else (
        paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin")
    for name, path in (("llvm-mc", toolbin / "llvm-mc"), ("ld.lld", toolbin / "ld.lld"),
                       ("llvm-objcopy", toolbin / "llvm-objcopy"),
                       ("qemu", toolbin / "qemu-system-dadao"),
                       ("bootrom", bootrom)):
        if not path.exists():
            print(f"board_inst_run: missing {name}: {path}", file=sys.stderr)
            return 2
    host_bin = Path(args.host)
    if not host_bin.is_file():
        print(f"board_inst_run: missing host tool: {host_bin}", file=sys.stderr)
        return 2

    if args.bit:
        bit = Path(args.bit)
    else:
        bit = REPO / "hdl/board-genesys2/out/top_genesys2_50mhz.bit"
    if not bit.is_file():
        print(f"board_inst_run: missing bitstream: {bit} (pass --bit)", file=sys.stderr)
        return 2
    program_tcl = Path(args.program_tcl)
    if not program_tcl.is_file():
        print(f"board_inst_run: missing program.tcl: {program_tcl}", file=sys.stderr)
        return 2

    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)

    cfg = {"toolbin": toolbin, "bootrom": bootrom, "lds": Path(args.lds),
           "work": work, "qemu_timeout": args.qemu_timeout,
           "bit_name": args.bit_name, "program_tcl": program_tcl.name,
           "vivado_lab": args.vivado_lab, "host_remote": f"./{host_bin.name}",
           "tty": args.tty, "baud": args.baud,
           "uart_timeout_ms": args.uart_timeout_ms,
           "load_timeout_ms": args.load_timeout_ms,
           "proc_timeout_s": args.proc_timeout_s,
           "max_reburn": args.max_reburn,
           "settle_timeout_ms": args.settle_timeout_ms,
           "settle_interval_ms": args.settle_interval_ms,
           "inject_sig_flip": args.inject_sig_flip, "inject_used": [False],
           "scan_source": load_scan_source()}

    board = Board(args.remote, args.board_dir)
    print(f"board_inst_run: remote={args.remote} dir={args.board_dir} "
          f"tty={args.tty} baud={args.baud} cases={len(src_paths)}")
    try:
        board.make_dir()
        board.stage(host_bin, host_bin.name)
        board.stage(bit, args.bit_name)
        board.stage(program_tcl, program_tcl.name)
        zero = work / "zero8.bin"
        zero.write_bytes(b"\x00" * 8)
        board.stage(zero, "zero8.bin")
    except SetupError as exc:
        print(f"board_inst_run: SETUP ERROR: {exc}", file=sys.stderr)
        return 2

    records = []
    total_start = time.time()
    # Hold the physical board for the whole batch: another task may not
    # reprogram the FPGA between two cases (it would change the bitstream our
    # next case assumes).  Per-case locks inside `run_loaded_case` nest.
    with board_lock(board):
        ps_check(board)
        inode = os.stat(board.lock_path).st_ino
        print(f"board_inst_run: lock {board.lock_path} inode={inode}；"
              f"ps 检查无其它 vivado_lab/dadao_tsi_host 进程", flush=True)
        for src in src_paths:
            try:
                rec = run_case(cfg, board, src, records)
            except SetupError as exc:
                print(f"board_inst_run: SETUP ERROR: {exc}", file=sys.stderr)
                return 2
            line = (f"[{rec['status']:6s}] {rec['src']} checks={rec['checks']} "
                    f"exit={rec.get('exit', '-')} sig={rec.get('oracle_len')}B "
                    f"eb={rec.get('exit_block', '-')} "
                    f"attempts={rec['attempts']} wall={rec['wall_s']}s")
            if rec["status"] == "PASS":
                line += f" console={rec['console_len']}B md5={rec['console_md5'][:8]}"
            else:
                line += f" | {rec.get('detail', '')}"
            print(line, flush=True)

    elapsed = time.time() - total_start
    passed = sum(1 for r in records if r["status"] == "PASS")
    failed = [r for r in records if r["status"] != "PASS"]
    avg = elapsed / max(1, len(records))
    programs = sum(1 for r in records if r.get("program_log"))
    settles = [r["settle_ms"] for r in records if r.get("settle_ms") is not None]
    settle_txt = ",".join(f"{ms:.0f}" for ms in settles) if settles else "-"
    print(f"SUMMARY: PASS={passed}/{len(records)} FAIL={len(failed)} "
          f"wall={elapsed:.1f}s avg={avg:.1f}s/case")
    print(f"BITSTREAM: programs={programs}/{len(records)} settle_ms={settle_txt} "
          f"(cases after the first use --rearm)")
    if len(records) < 274:
        print(f"FULL-RUN ESTIMATE: {avg:.1f}s/case x 274 = "
              f"{avg * 274 / 3600:.2f} h (subset size {len(records)})")
    if failed:
        for r in failed:
            print(f"  {r['status']}: {r['src']} {r.get('detail', '')}")

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(
            {"records": records, "elapsed_s": round(elapsed, 2),
             "avg_s_per_case": round(avg, 2), "passed": passed,
             "total": len(records), "bitstream_programs": programs,
             "settle_ms": settles}, indent=2) + "\n")
    return 0 if not failed else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SetupError as exc:
        print(f"board_inst_run: SETUP ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
