#!/usr/bin/env python3
"""check_tiny_power_handshake -- m19-fpga-005 unit mock for the Tiny release handshake.

Runs the *real* `tests/ee-tiny/cfx_power_tiny.S` + `cfx_hmon_tiny.S` firmware
(the 8 KiB BootROM built by `tools/testcases/arch/build_tiny_bootrom.py`) on the
executable reference model `idl/tools/idl_exec.py`, starting at the reset
vector.  The model is only a CPU/memory ISS here -- the handshake logic under
test is the firmware itself.

Covered (task acceptance 1/3/4):
  1. VERSION/MAILBOX not met -> stays in the poll loop (no copy, no hmon, no
     ENTRY fetch); success -> hmon handoff completes and the app at ENTRY runs.
  2. Intermediate loader states do not release: MAILBOX low half only.
  3. VERSION != 1 (2) and a one-byte magic change do not release.
  4. The magic's big-endian byte image at +0x100 is DA DA 00 00 00 00 AD AD.

Exit 0 iff every check passes; 1 otherwise.  `--inject` is driven by the
evidence `run.sh` (source patched with cp+md5 backup/restore), so this script
only reports real observations.
"""
from __future__ import annotations

import argparse
import struct
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "idl" / "tools"))
import idl_exec  # noqa: E402

RAM = 0xFFFF_FF00_0000
MAGIC = 0xDADA_0000_0000_ADAD
VERSION_OFF = 0x0000
MAILBOX_OFF = 0x0100
MAGIC_BYTES = bytes.fromhex("DA DA 00 00 00 00 AD AD")
RESET_PC = 0xFFFF_FFFF_0000
POWER_END = RESET_PC + 0x800
ENTRY = 0xFFFF_FF00_2000
STEP_LIMIT = 6000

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


def assemble(mc: Path, ld: Path, src: Path, lds: Path, out: Path, defs=()) -> bool:
    obj = out.with_suffix(".o")
    cmd = [str(mc), "--triple=dadao-unknown-elf", "-filetype=obj", *defs,
           str(src), "-o", str(obj)]
    rc = subprocess.run(cmd, capture_output=True, text=True)
    if rc.returncode != 0:
        print(rc.stderr)
        return False
    rc = subprocess.run([str(ld), "-z", "max-page-size=0x1000", "-T", str(lds),
                         str(obj), "-o", str(out)], capture_output=True, text=True)
    if rc.returncode != 0:
        print(rc.stderr)
        return False
    return True


def boot(bootrom: Path, app: Path):
    m = idl_exec.new_machine("tiny", bootrom=bootrom)
    idl_exec.load_elf(m, app)
    m.ip = RESET_PC
    return m


def put64(m, off: int, value: int) -> None:
    m.mem.write_memory(64, RAM + off, value)


def run_limited(m, limit=STEP_LIMIT):
    pc_log: list[int] = []
    try:
        rc = m.run(max_steps=limit, pc_log=pc_log)
        return ("exit", rc, pc_log)
    except Exception as exc:  # idl_exec.ExecError: step limit
        return ("stopped", str(exc), pc_log)


def case_no_release(name, bootrom, app, setup) -> None:
    m = boot(bootrom, app)
    setup(m)
    state, info, pc = run_limited(m)
    check(f"{name}: did not exit", state == "stopped", "stopped", state)
    check(f"{name}: never fetched ENTRY", ENTRY not in pc, False, ENTRY in pc)
    inside = all(RESET_PC <= p < POWER_END for p in pc)
    check(f"{name}: PC stayed in the power segment", inside, True,
          f"{len(pc)} PCs, last={pc[-1]:#x}" if pc else "no PCs")


def case_success(bootrom, app) -> None:
    m = boot(bootrom, app)
    put64(m, VERSION_OFF, 1)
    put64(m, MAILBOX_OFF, MAGIC)
    state, info, pc = run_limited(m, limit=20000)
    check("release: app exited", state == "exit", "exit", state)
    check("release: exit code", state == "exit" and info == 0, 0, info)
    check("release: fetched ENTRY", ENTRY in pc, True, ENTRY in pc)
    check("release: MAILBOX byte image", bytes(m.mem.load_bytes(RAM + MAILBOX_OFF, 8))
          == MAGIC_BYTES, MAGIC_BYTES.hex(" "),
          bytes(m.mem.load_bytes(RAM + MAILBOX_OFF, 8)).hex(" "))


def case_low_half_only(bootrom, app) -> None:
    m = boot(bootrom, app)
    put64(m, VERSION_OFF, 1)
    m.mem.write_memory(32, RAM + MAILBOX_OFF + 4, 0x0000_ADAD)  # low half only
    state, info, pc = run_limited(m, limit=4000)
    check("low-half only: did not exit", state == "stopped", "stopped", state)
    check("low-half only: never fetched ENTRY", ENTRY not in pc, False, ENTRY in pc)
    # Commit the high half; the *same* machine must now release.
    m.mem.write_memory(32, RAM + MAILBOX_OFF, 0xDADA_0000)
    pc2: list[int] = []
    try:
        rc = m.run(max_steps=20000, pc_log=pc2)
    except Exception as exc:
        rc = None
        pc2.append(-1)
    check("high-half commit: released and exited", rc == 0, 0, rc)
    check("high-half commit: fetched ENTRY", ENTRY in pc2, True, ENTRY in pc2)


def case_mailbox_first_then_version(bootrom, app) -> None:
    m = boot(bootrom, app)
    put64(m, MAILBOX_OFF, MAGIC)          # loader writes MAILBOX first
    state, info, pc = run_limited(m, limit=4000)
    check("mailbox-first: did not exit before VERSION", state == "stopped",
          "stopped", state)
    check("mailbox-first: never fetched ENTRY", ENTRY not in pc, False, ENTRY in pc)
    put64(m, VERSION_OFF, 1)              # VERSION arrives later
    pc2: list[int] = []
    try:
        rc = m.run(max_steps=20000, pc_log=pc2)
    except Exception as exc:
        rc = None
    check("mailbox-first: released after VERSION", rc == 0, 0, rc)
    check("mailbox-first: fetched ENTRY", ENTRY in pc2, True, ENTRY in pc2)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bootrom", required=True)
    ap.add_argument("--llvm-mc", required=True)
    ap.add_argument("--ld", required=True)
    ap.add_argument("--work", required=True)
    args = ap.parse_args()
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    app = work / "tiny_power_app.elf"
    if not assemble(Path(args.llvm_mc), Path(args.ld),
                    REPO / "tests/unit/host/tiny_power_app.S",
                    REPO / "tests/unit/host/semihost_tohost_probe.lds", app):
        print("check_tiny_power_handshake: build failed")
        return 2
    bootrom = Path(args.bootrom)

    print("[case] no handshake")
    case_no_release("no handshake", bootrom, app, lambda m: None)
    print("[case] VERSION=1 only")
    case_no_release("version only", bootrom, app,
                    lambda m: put64(m, VERSION_OFF, 1))
    print("[case] MAILBOX only (VERSION stays 0)")
    case_no_release("mailbox only", bootrom, app,
                    lambda m: put64(m, MAILBOX_OFF, MAGIC))
    print("[case] VERSION=2 + correct magic")
    case_no_release("version=2", bootrom, app,
                    lambda m: (put64(m, VERSION_OFF, 2),
                               put64(m, MAILBOX_OFF, MAGIC)))
    print("[case] magic one byte changed")
    case_no_release("magic byte flip", bootrom, app,
                    lambda m: (put64(m, VERSION_OFF, 1),
                               put64(m, MAILBOX_OFF,
                                     MAGIC ^ 0x0000_0000_0000_0001)))
    print("[case] full handshake")
    case_success(bootrom, app)
    print("[case] loader intermediate state: low half only, then high half")
    case_low_half_only(bootrom, app)
    print("[case] loader order: MAILBOX first, VERSION later")
    case_mailbox_first_then_version(bootrom, app)

    print(f"check_tiny_power_handshake: {CHECKS - FAILS}/{CHECKS} checks passed")
    return 0 if FAILS == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
