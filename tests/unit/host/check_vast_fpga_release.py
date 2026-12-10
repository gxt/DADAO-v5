#!/usr/bin/env python3
"""check_vast_fpga_release -- the FPGA Vast power-stub release poll (offline).

Runs the **real FPGA BootROM firmware** (`bootrom.vast.fpga.bin`, power stage
with `POWER_FPGA_RELEASE=1`) on the executable IDL model, with the hmon ELF
and the smoke payload supplied exactly as the board would see them:

  * the full 64 KiB image is installed at the Vast BootROM base;
  * the smoke flat image is written at hmon `+0x2000` (the host's job);
  * `VERSION`/`MAILBOX` are written (or not) at the hmon window `+0x0000` /
    `+0x0100`.

Checks:
  1. no handshake, VERSION only, MAILBOX only, wrong magic -> the PC never
     leaves the power flat segment and hmon SRAM is not copied;
  2. VERSION == 1 and MAILBOX == magic -> the power stage copies the hmon ELF
     into hmon SRAM and leaves the power segment (release happened).

The IDL model is used only as a CPU/memory ISS: the interesting logic is the
firmware.  It does not need the full hmon carrier to run to completion.

Exit 0 iff every check passes; 1 otherwise.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "idl" / "tools"))
import idl_exec  # noqa: E402

HMON_BASE = 0x0FFF_0000_0000
HMON_ENTRY = HMON_BASE + 0x2000
RESET_PC = 0xFFFF_FFFF_0000
POWER_END = RESET_PC + 0x1000          # flat power segment; no table/ELF
HMON_OFF = 0xF8
HMON_SIZE = 1568
MAGIC = 0xDADA_0000_0000_ADAD
STEP_LIMIT = 4000
RELEASE_LIMIT = 60000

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


def make_machine(bootrom: bytes, app: bytes):
    mp = idl_exec.load_machine_profiles()
    prof = mp.load("vast").to_dict()
    prof["hmon_base"] = mp.HMON_BASE
    mem = idl_exec.Memory()
    mem.add_region("ram", prof["ram_base"], prof["ram_size"])
    mem.add_region("bootrom", prof["bootrom_base"], prof["bootrom_size"],
                   writable=False)
    mem.add_region("hmon", prof["hmon_base"], 0x1_0000)
    mem.load(prof["bootrom_base"], bootrom, force=True)
    mem.load(prof["hmon_base"] + 0x2000, app, force=True)
    m = idl_exec.Machine(prof, mem)
    m.ip = prof["reset_pc"]
    return m


def run(m, limit=STEP_LIMIT):
    pcs = []
    try:
        for _ in range(limit):
            m.step(pc_log=pcs)
    except Exception as exc:  # a model fault is still an observation
        return pcs, str(exc)
    return pcs, ""


def hmon_copied(m, bootrom: bytes, hmon_off: int, hmon_size: int) -> bool:
    want = bootrom[hmon_off:hmon_off + hmon_size]
    got = bytes(m.mem.load_bytes(HMON_BASE, hmon_size))
    return got == want


def no_release(name: str, bootrom: bytes, app: bytes, setup,
               hmon_off: int, hmon_size: int) -> None:
    m = make_machine(bootrom, app)
    setup(m)
    pcs, info = run(m)
    inside = all(RESET_PC <= p < POWER_END for p in pcs)
    check(f"{name}: never fetched the hmon entry", HMON_ENTRY not in pcs,
          False, HMON_ENTRY in pcs)
    check(f"{name}: PC stayed in the power segment", inside, True,
          f"{len(pcs)} PCs, last={pcs[-1]:#x}" if pcs else "no PCs")
    check(f"{name}: hmon SRAM was not copied",
          not hmon_copied(m, bootrom, hmon_off, hmon_size),
          False, True)
    if info:
        print(f"  (model note: {info})")


def release(bootrom: bytes, app: bytes, hmon_off: int, hmon_size: int) -> None:
    m = make_machine(bootrom, app)
    m.mem.write_memory(64, HMON_BASE + 0x0000, 1)
    m.mem.write_memory(64, HMON_BASE + 0x0100, MAGIC)
    pcs, info = run(m, RELEASE_LIMIT)
    check("full handshake: hmon SRAM copied",
          hmon_copied(m, bootrom, hmon_off, hmon_size), True,
          False)
    left = any(p < RESET_PC or p >= POWER_END for p in pcs)
    check("full handshake: left the power segment", left, True, False)
    check("full handshake: entered hmon code", any(
        HMON_BASE <= p < HMON_BASE + 0xC00 for p in pcs), True, False)
    if info:
        print(f"  (model note: {info})")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bootrom",
                    default=str(REPO / ".dadao/tests/bootrom/step5/bootrom_vast_fpga.bin"))
    ap.add_argument("--image",
                    default=str(REPO / ".work/evidence/m22-fpga-001/board/vast_smoke_app.bin"))
    ap.add_argument("--hmon-off", type=lambda x: int(x, 0), default=HMON_OFF)
    ap.add_argument("--hmon-size", type=int, default=HMON_SIZE)
    args = ap.parse_args()
    bootrom = Path(args.bootrom).read_bytes()
    app = Path(args.image).read_bytes()
    check("FPGA BootROM is 64 KiB", len(bootrom) == 0x1_0000, 0x1_0000,
          len(bootrom))

    print("[case] no handshake")
    no_release("no handshake", bootrom, app, lambda m: None,
               args.hmon_off, args.hmon_size)
    print("[case] VERSION=1 only")
    no_release("version only", bootrom, app,
               lambda m: m.mem.write_memory(64, HMON_BASE, 1),
               args.hmon_off, args.hmon_size)
    print("[case] MAILBOX only")
    no_release("mailbox only", bootrom, app,
               lambda m: m.mem.write_memory(64, HMON_BASE + 0x100, MAGIC),
               args.hmon_off, args.hmon_size)
    print("[case] wrong magic")
    no_release("wrong magic", bootrom, app,
               lambda m: (m.mem.write_memory(64, HMON_BASE, 1),
                          m.mem.write_memory(64, HMON_BASE + 0x100,
                                             MAGIC ^ 1)),
               args.hmon_off, args.hmon_size)
    print("[case] full handshake")
    release(bootrom, app, args.hmon_off, args.hmon_size)

    print(f"check_vast_fpga_release: {CHECKS - FAILS}/{CHECKS} checks passed")
    return 0 if FAILS == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
