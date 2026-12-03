#!/usr/bin/env python3
"""check_board_inst_exit -- m19-fpga-005 guest-runtime smoke on a real `tests/inst` image.

Builds the same `tests/inst` source twice:

  * default            -> semihosting `trap` path (simulation; byte-identical);
  * -defsym DADAO_SEMIHOST_TOHOST=1 -> board path A (tohost/fromhost).

Checks:
  1. the default image contains semihosting traps; the board image contains
     **none** (all semihosting goes through `__semi_tohost`);
  2. the default image runs to SYS_EXIT(0) on the reference model and prints
     its signature byte stream through the trap path;
  3. the board image runs to SYS_EXIT(0) against a Python tohost mock host and
     delivers **the same signature bytes** -- the two paths coexist without
     changing observed output.

Exit 0 iff every check passes; 1 otherwise.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "idl" / "tools"))
import idl_exec  # noqa: E402
from check_semihost_tohost import MockHost, RAM  # noqa: E402

SEMIHOST_TAG = 0x3FF
CHECKS = 0
FAILS = 0


def check(name: str, ok: bool, expected=None, actual=None) -> bool:
    global CHECKS, FAILS
    CHECKS += 1
    if ok:
        print(f"  [PASS] {name}")
    else:
        FAILS += 1
        print(f"  [FAIL] {name}: expected={expected!r} actual={actual!r}")
    return ok


def build(mc: Path, ld: Path, src: Path, lds: Path, out: Path, board: bool) -> bool:
    obj = out.with_suffix(".o")
    cmd = [str(mc), "--triple=dadao-unknown-elf", "-filetype=obj"]
    if board:
        cmd += ["-defsym", "DADAO_SEMIHOST_TOHOST=1"]
    rc = subprocess.run(cmd + [str(src), "-o", str(obj)],
                        capture_output=True, text=True)
    if rc.returncode != 0:
        print(rc.stderr)
        return False
    rc = subprocess.run([str(ld), "-T", str(lds), str(obj), "-o", str(out)],
                        capture_output=True, text=True)
    if rc.returncode != 0:
        print(rc.stderr)
        return False
    return True


def semihost_traps(objcopy: Path, elf: Path, work: Path) -> int:
    raw = work / (elf.stem + ".text.bin")
    subprocess.run([str(objcopy), "-O", "binary", "--only-section=.text",
                    str(elf), str(raw)], check=True, capture_output=True)
    blob = raw.read_bytes()
    count = 0
    for off in range(0, len(blob) - 3, 4):
        w = int.from_bytes(blob[off:off + 4], "big")
        if (w >> 24) & 0xFF != 0x7F:            # trap_ciii_cfx opcode
            continue
        cfxha = (w >> 18) & 0x3F
        imm = w & 0x3FFFF
        if ((imm >> 8) & 0x3FF) == SEMIHOST_TAG and cfxha != 63:
            count += 1
    return count


def run_sim(bootrom: Path, elf: Path):
    m = idl_exec.new_machine("tiny", bootrom=bootrom)
    idl_exec.load_elf(m, elf)
    try:
        rc = m.run(max_steps=200000)
    except Exception as exc:
        return None, bytes(m.output), str(exc)
    return rc, bytes(m.output), None


def run_board(bootrom: Path, elf: Path):
    m = idl_exec.new_machine("tiny", bootrom=bootrom)
    idl_exec.load_elf(m, elf)
    host = MockHost(m)
    steps = 0
    while not host.exited and steps < 200000:
        if not m.step():
            break
        steps += 1
        host.poll()
    return m, host


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llvm-mc", required=True)
    ap.add_argument("--ld", required=True)
    ap.add_argument("--objcopy", required=True)
    ap.add_argument("--bootrom", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--src", default=str(REPO / "tests/inst/01-load-store/ld.o_rrii_ra.S"))
    args = ap.parse_args()
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    lds = REPO / "tests/ee-tiny/tests_inst_tiny.lds"
    src = Path(args.src)
    sim = work / "inst_sim.elf"
    board = work / "inst_board.elf"
    if not build(Path(args.llvm_mc), Path(args.ld), src, lds, sim, False):
        return 2
    if not build(Path(args.llvm_mc), Path(args.ld), src, lds, board, True):
        return 2

    sim_traps = semihost_traps(Path(args.objcopy), sim, work)
    board_traps = semihost_traps(Path(args.objcopy), board, work)
    check("sim image keeps semihosting traps", sim_traps > 0, "> 0", sim_traps)
    check("board image has no semihosting traps", board_traps == 0, 0, board_traps)

    rc, sim_out, err = run_sim(Path(args.bootrom), sim)
    check("sim image exits 0", rc == 0, 0, rc if err is None else err)
    check("sim image produced signature bytes", len(sim_out) > 0, "> 0", len(sim_out))

    m, host = run_board(Path(args.bootrom), board)
    check("board image exits 0", host.exit_code == 0, 0, host.exit_code)
    check("board signature bytes == sim bytes", bytes(host.console) == sim_out,
          len(sim_out), len(host.console))
    sig = bytes(m.mem.load_bytes(RAM + 0x1000, len(host.console)))
    check("board bytes match SIGNATURE memory", sig == bytes(host.console), True,
          sig == bytes(host.console))
    last = host.requests[-1] if host.requests else None
    check("board exit request saw a cleared fromhost",
          bool(last) and last["words"][0] == 0x18 and last["fromhost_before"] == 0,
          "SYS_EXIT with fromhost_before == 0",
          None if last is None else (last["words"][0], last["fromhost_before"]))
    check("host wrote the spec completion word",
          m.mem.read_memory(64, RAM + 0x118) ==
          (0xFF << 56) | 1, hex((0xFF << 56) | 1),
          hex(m.mem.read_memory(64, RAM + 0x118)))

    print(f"check_board_inst_exit: {CHECKS - FAILS}/{CHECKS} checks passed")
    return 0 if FAILS == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
