#!/usr/bin/env python3
"""fpga_linux_shell -- explicit FPGA Linux + interactive shell entry.

Runs on the controller checkout machine (the repo checkout), never on the
flash/board machine.  It holds the shared ``.dadao/board.lock`` locally, stages
only the needed payload to ``fire`` with scp (host tool, bitstream,
program.tcl, vmlinux, initramfs.cpio and a README with md5s), programs the
bitstream with Vivado Lab when requested, and then bridges the local terminal
to the guest ``/bin/sh`` over ``ssh -tt fire`` running

    ./dadao_tsi_host --transport=uart:/dev/ttyUSB0:115200 --profile=vast \
      --window=ddr --linux-kernel=vmlinux --linux-initramfs=initramfs.cpio \
      --semihost-vast --semihost-interactive

The session is a real interactive terminal (not a pre-scripted pty command);
the shell's ``exit N`` is propagated as this program's exit status.

Core profiles:
  wuming   uses the delivered Wuming Vast Linux bit and shared minifs image
           baseline pinned in the board runner profile.
  wuqing   same interface and same shared image/initramfs, pinned to the
           Wuqing Vast FPGA Linux bit (WuqingVastFPGAConfig).  ``--bit`` /
           ``--expect-bit-md5`` (and the image/initramfs overrides) remain
           available; missing or mismatched artifacts are reported explicitly
           without falling back to another core's bit.

``--print-plan`` performs no hardware/ssh action: it prints the controller
command, the scp staging list, the fire-side program and host commands, the
board lock, bit/image/initramfs paths and md5s, remote/tty/baud and the shell
mode.  The actual run reuses the shared Board/staging/program/bridge code in
``board_linux_run.py`` (``board_common.Board``, ``board_vast_linux.py`` and
``board_vast_linux_boot.py``); there is no second loader or lock.

Exit status: guest shell exit status for an interactive session; 2 setup or
missing-artifact error; 1 a preflight/board failure.
"""
from __future__ import annotations

import argparse
import os
import shlex
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO))

import board_linux_run as bdl  # noqa: E402
import board_vast_linux_boot as bboot  # noqa: E402
from board_common import Board, DEFAULT_LOCK_PATH, SetupError, md5  # noqa: E402

SHELL_MODE = ("interactive guest /bin/sh over TSI semihosting "
              "(busybox config.min: line input/output only, no line "
              "editing/job control; `exit N` returns the guest exit code)")


def _artifact_summary(entry: dict) -> str:
    if entry["path"] is None:
        text = f"MISSING ({entry['source']}"
        if entry.get("missing_path"):
            text += f": {entry['missing_path']}"
        elif entry["expected_md5"] is None:
            text += ": no md5 pin for this core"
        else:
            text += f": no file matching md5 {entry['expected_md5']}"
        return text + ")"
    return f"{entry['path']} md5={entry['actual_md5']}"


def _host_command(args, host_path: Path | None) -> list[str]:
    ns = argparse.Namespace(
        host=str(host_path) if host_path else "dadao_tsi_host",
        tty=args.tty, baud=args.baud, uart_timeout_ms=args.uart_timeout_ms)
    return bboot.host_command(ns, interactive=True, script_name=None)


def _cmd_string(cmd: list[str]) -> str:
    return " ".join(shlex.quote(c) for c in cmd)


def _remote_cd(board_dir: str) -> str:
    if board_dir == "~":
        return 'cd "$HOME"'
    if board_dir.startswith("~/"):
        return f'cd "$HOME"/{shlex.quote(board_dir[2:])}'
    return f"cd {shlex.quote(board_dir)}"


def _controller_command(args, artifacts: dict, host_path: Path | None,
                        board_dir: str) -> str:
    parts = ["python3", "tdd/unit/host/fpga_linux_shell.py",
             "--core", args.core]
    for flag, kind in (("--bit", "bit"), ("--image", "image"),
                       ("--initramfs", "initramfs")):
        p = artifacts["artifacts"][kind]["path"]
        if p is not None:
            parts += [flag, str(p)]
        exp = artifacts["artifacts"][kind]["expected_md5"]
        if exp is not None:
            parts += [f"--expect-{kind}-md5", exp]
    if host_path is not None:
        parts += ["--host", str(host_path)]
    parts += ["--remote", args.remote, "--tty", args.tty,
              "--baud", str(args.baud), "--board-dir", board_dir]
    if args.no_program:
        parts.append("--no-program")
    return _cmd_string(parts)


def build_plan(args, artifacts: dict, host_path: Path | None,
               program_tcl: Path | None) -> tuple[str, list[str]]:
    core = artifacts["core"]
    profile = bdl.PROFILES[core]
    bit = artifacts["artifacts"]["bit"]
    image = artifacts["artifacts"]["image"]
    cpio = artifacts["artifacts"]["initramfs"]
    errors: list[str] = list(bdl._artifact_problems(artifacts))
    if host_path is None:
        host_err = bdl.find_host(args.host)[1]
        errors.append(host_err or "host tool missing")
    if program_tcl is None or not program_tcl.is_file():
        errors.append(f"program.tcl missing: {program_tcl}")
    prefix = f"fpga-linux-shell-{core}"
    if args.board_dir:
        board_dir = args.board_dir
    elif args.attempt is not None:
        board_dir = f"~/fpga/{prefix}-{args.attempt}-{date.today().isoformat()}"
    else:
        board_dir = (f"~/fpga/{prefix}-<attempt>-{date.today().isoformat()}")
    lock_real = os.path.realpath(os.environ.get(
        "DADAO_BOARD_LOCK", str(DEFAULT_LOCK_PATH)))
    host_name = host_path.name if host_path else "dadao_tsi_host"
    bit_name = args.bit_name or profile["bit_name"]
    host_cmd = _host_command(args, host_path)
    host_cmd_text = _cmd_string(host_cmd)
    remote_cd = _remote_cd(board_dir)
    remote_cmd = (f"{remote_cd} && "
                  f"timeout {args.proc_timeout_s}s {host_cmd_text}")
    controller = _controller_command(args, artifacts, host_path, board_dir)
    lines = [
        f"core={core}",
        f"shell_mode={SHELL_MODE}",
        f"remote={args.remote}",
        f"tty={args.tty}",
        f"baud={args.baud}",
        f"board_dir={board_dir}",
    ]
    if "<attempt>" in board_dir:
        lines.append("board_dir_note=next unused attempt under ~/fpga is "
                     "resolved on the controller at run time")
    lines += [
        f"board_lock=.dadao/board.lock (flock, timeout {args.lock_timeout:g} s; "
        f"resolved {lock_real})",
        f"bit={_artifact_summary(bit)} "
        f"expected_md5={bit['expected_md5']} filename={bit_name}",
        f"kernel_image={_artifact_summary(image)} "
        f"expected_md5={image['expected_md5']}",
        f"initramfs={_artifact_summary(cpio)} "
        f"expected_md5={cpio['expected_md5']}",
        f"host={host_path if host_path else 'MISSING'}"
        + (f" md5={md5(host_path.read_bytes())}" if host_path else ""),
        f"program_tcl={program_tcl}",
        "CONTROLLER COMMAND (run from the repository root on the controller):",
        f"  {controller}",
        f"  make fpga-linux-shell CORE={core}",
        f"SCP STAGING (controller -> {args.remote}:{board_dir}):",
    ]
    if host_path:
        lines.append(f"  scp {host_path} {args.remote}:{board_dir}/{host_name}")
    if bit["path"]:
        lines.append(f"  scp {bit['path']} {args.remote}:{board_dir}/{bit_name}")
    if program_tcl:
        lines.append(f"  scp {program_tcl} {args.remote}:{board_dir}/program.tcl")
    if image["path"]:
        lines.append(f"  scp {image['path']} {args.remote}:{board_dir}/vmlinux")
    if cpio["path"]:
        lines.append(f"  scp {cpio['path']} {args.remote}:{board_dir}/initramfs.cpio")
    lines.append(f"  README (bit/host/program/image/initramfs md5 records) -> "
                 f"{args.remote}:{board_dir}/README")
    lines.append("  (scp is skipped when the remote md5 already matches)")
    lines.append("FIRE PROGRAM COMMAND (Vivado Lab; skipped with --no-program):")
    lines.append(
        f"  {remote_cd} && {shlex.quote(args.vivado_lab)} "
        f"-mode batch -nojournal -log program-interactive-shell-1.log "
        f"-source program.tcl -tclargs {shlex.quote(bit_name)} "
        f"(grep -q 'PROGRAM OK' program-interactive-shell-1.log)")
    lines.append(
        f"  {remote_cd} && ./dadao_tsi_host --profile=vast "
        f"--transport=uart:{args.tty}:{args.baud} --settle-probe=0x0@8 "
        f"--settle-timeout-ms={args.settle_timeout_ms} "
        f"--settle-interval-ms={args.settle_interval_ms} "
        f"--uart-timeout-ms={min(args.uart_timeout_ms, 500)}")
    lines.append("FIRE HOST COMMAND (TSI load kernel+initramfs into DDR, then "
                 "interactive semihosting shell):")
    lines.append(f"  {remote_cd} && timeout {args.proc_timeout_s}s "
                 f"{host_cmd_text}")
    lines.append("CONTROLLER TTY BRIDGE (local terminal -> ssh -tt):")
    lines.append(f"  ssh -tt {args.remote} {shlex.quote(remote_cmd)}")
    if errors:
        lines.append("PLAN ERRORS:")
        lines.extend(f"  {e}" for e in errors)
    return "\n".join(lines) + "\n", errors


def _make_parser() -> argparse.ArgumentParser:
    epilog = (
        "Examples:\n"
        "  make fpga-linux-shell CORE=wuming\n"
        "  make fpga-linux-shell CORE=wuqing\n"
        "  make fpga-linux-shell CORE=wuqing FPGA_LINUX_SHELL_ARGS=\"--print-plan\"\n"
        "  python3 tdd/unit/host/fpga_linux_shell.py --core wuming --print-plan\n"
        "  python3 tdd/unit/host/fpga_linux_shell.py --core wuqing --print-plan\n"
        "  python3 tdd/unit/host/fpga_linux_shell.py --help\n"
        "\n"
        "Run from the controller checkout.  CORE=wuming pins the delivered\n"
        "Wuming Vast Linux bit; CORE=wuqing pins the Wuqing Vast Linux bit.\n"
        "Both share the pinned minifs Linux image/initramfs; --bit/--image/\n"
        "--initramfs and --expect-*-md5 override the profile defaults.")
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--core", choices=tuple(bdl.PROFILES), default="wuming")
    ap.add_argument("--print-plan", action="store_true",
                    help="print controller/scp/fire/lock plan; no hardware or ssh")
    ap.add_argument("--bit", default=None)
    ap.add_argument("--bit-name", default=None)
    ap.add_argument("--image", default=None)
    ap.add_argument("--initramfs", default=None)
    ap.add_argument("--expect-bit-md5", default=None)
    ap.add_argument("--expect-image-md5", default=None)
    ap.add_argument("--expect-initramfs-md5", default=None)
    ap.add_argument("--board-dir", default=None)
    ap.add_argument("--attempt", type=int, default=None)
    ap.add_argument("--remote", default="fire")
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--host", default=None)
    ap.add_argument("--program-tcl", default=str(bdl.DEFAULT_PROGRAM_TCL))
    ap.add_argument("--vivado-lab", default=bdl.DEFAULT_VIVADO_LAB)
    ap.add_argument("--no-program", action="store_true",
                    help="skip Vivado Lab programming (assume the bit is already loaded)")
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--settle-timeout-ms", type=int, default=120000)
    ap.add_argument("--settle-interval-ms", type=int, default=20)
    ap.add_argument("--proc-timeout-s", type=int, default=7200)
    ap.add_argument("--max-reburn", type=int, default=3)
    ap.add_argument("--lock-timeout", type=float, default=900.0)
    ap.add_argument("--work-dir", default="/tmp/opencode/fpga-linux-shell")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = _make_parser().parse_args(argv)
    try:
        artifacts = bdl.resolve_artifacts(
            args.core, bit=args.bit, image=args.image,
            initramfs=args.initramfs,
            expect_bit_md5=args.expect_bit_md5,
            expect_image_md5=args.expect_image_md5,
            expect_initramfs_md5=args.expect_initramfs_md5)
        profile = bdl.PROFILES[args.core]
        args.bit_name = args.bit_name or profile["bit_name"]
        host_path, _host_err = bdl.find_host(args.host)
        program_tcl = Path(args.program_tcl)
        if args.print_plan:
            plan, errors = build_plan(args, artifacts, host_path, program_tcl)
            sys.stdout.write(plan)
            if errors:
                print("fpga_linux_shell: plan incomplete:", file=sys.stderr)
                for err in errors:
                    print(f"  {err}", file=sys.stderr)
                return 2
            return 0
        if host_path is None:
            host_path = bdl.resolve_host(args.host)
        Path(args.work_dir).mkdir(parents=True, exist_ok=True)
        pf = bdl.preflight(artifacts, None, host_path, program_tcl,
                           Path(args.work_dir))
        if pf["status"] != "PASS":
            bdl._print_preflight(pf)
            return 1
        if args.board_dir is None:
            prefix = f"fpga-linux-shell-{args.core}"
            args.board_dir = bdl.next_attempt_dir(args.remote, prefix,
                                                  args.attempt)
        args.bit = str(artifacts["artifacts"]["bit"]["path"])
        args.host = str(host_path)
        args.program_tcl = str(program_tcl)
        args.host_remote = "./" + Path(host_path).name
        args.mode = "interactive"
        args._artifacts = artifacts
        bit = artifacts["artifacts"]["bit"]
        image = artifacts["artifacts"]["image"]
        cpio = artifacts["artifacts"]["initramfs"]
        print(f"fpga_linux_shell: core={args.core} remote={args.remote} "
              f"board_dir={args.board_dir} lock=.dadao/board.lock",
              file=sys.stderr, flush=True)
        print(f"fpga_linux_shell: bit={bit['path']} md5={bit['actual_md5']} "
              f"image={image['path']} md5={image['actual_md5']} "
              f"initramfs={cpio['path']} md5={cpio['actual_md5']} "
              f"host={host_path} md5={md5(host_path.read_bytes())}",
              file=sys.stderr, flush=True)
        board = Board(args.remote, args.board_dir,
                      lock_timeout=args.lock_timeout)
        return bdl.interactive_ssh(board, args,
                                   program=not args.no_program,
                                   tag="shell",
                                   max_reburn=args.max_reburn)
    except SetupError as exc:
        print(f"fpga_linux_shell: SETUP ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
