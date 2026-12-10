#!/usr/bin/env python3
"""check_vast_smoke_app -- offline check of the m22-fpga-001 smoke payload.

Builds `tests/unit/host/vast_smoke_app.S`, then:

  1. the linked ELF entry is hmon `base + 0x2000` (the only Vast load entry);
  2. the flat image fits the 40 KiB hmon code window;
  3. running the flat image on the executable IDL model (`idl_exec`, profile
     `vast`, hmon region loaded by hand -- no BootROM chain) writes exactly
     the expected SIGNATURE and EXIT_BLOCK words.

Exit 0 iff every check passes; 1 otherwise.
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

HMON_BASE = 0x0FFF_0000_0000
ENTRY = HMON_BASE + 0x2000
IMAGE_WINDOW = 0xA000
SIG_OFF = 0x1000
EXIT_OFF = 0x30
ADP = 0x20026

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


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def build(mc: Path, ld: Path, objcopy: Path, work: Path):
    obj = work / "vast_smoke_app.o"
    elf = work / "vast_smoke_app.elf"
    flat = work / "vast_smoke_app.bin"
    r = run([str(mc), "--triple=dadao-unknown-elf", "-filetype=obj",
             str(REPO / "tests/unit/host/vast_smoke_app.S"), "-o", str(obj)])
    if r.returncode != 0:
        print(r.stderr)
        return None
    r = run([str(ld), "-z", "max-page-size=0x1000", "-T",
             str(REPO / "tests/ee-vast/hmon_vast.lds"), str(obj), "-o", str(elf)])
    if r.returncode != 0:
        print(r.stderr)
        return None
    r = run([str(objcopy), "-O", "binary", str(elf), str(flat)])
    if r.returncode != 0:
        print(r.stderr)
        return None
    return elf, flat


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llvm-mc", default=str(REPO / ".dadao/cross-toolchain/bin/llvm-mc"))
    ap.add_argument("--ld", default=str(REPO / ".dadao/cross-toolchain/bin/ld.lld"))
    ap.add_argument("--objcopy", default=str(REPO / ".dadao/cross-toolchain/bin/llvm-objcopy"))
    ap.add_argument("--work", default=None)
    args = ap.parse_args()
    work = Path(args.work) if args.work else Path(
        f"/tmp/opencode/m22-fpga-001/vast-smoke-{__import__('os').getpid()}")
    work.mkdir(parents=True, exist_ok=True)

    built = build(Path(args.llvm_mc), Path(args.ld), Path(args.objcopy), work)
    if built is None:
        print("check_vast_smoke_app: build failed")
        return 2
    elf, flat = built
    data = elf.read_bytes()
    (entry,) = struct.unpack_from(">Q", data, 24)
    check("ELF e_entry is hmon+0x2000", entry == ENTRY, hex(ENTRY), hex(entry))
    blob = flat.read_bytes()
    check("flat image is non-empty", len(blob) > 0, ">0", len(blob))
    check("flat image fits the 40 KiB hmon window",
          len(blob) <= IMAGE_WINDOW, f"<={IMAGE_WINDOW:#x}", len(blob))

    m = idl_exec.new_machine("vast")           # no BootROM: load hmon by hand
    m.mem.load(ENTRY, blob, force=True)
    m.ip = ENTRY
    steps = 0
    try:
        for _ in range(64):
            if not m.step():
                break
            steps += 1
    except Exception as exc:                   # IDL fault must be visible
        check("payload ran without an IDL fault", False, "no fault", str(exc))
        print(f"check_vast_smoke_app: {CHECKS - FAILS}/{CHECKS} checks passed")
        return 1
    sig0 = m.mem.read_memory(64, HMON_BASE + SIG_OFF)
    sig1 = m.mem.read_memory(64, HMON_BASE + SIG_OFF + 8)
    check("signature word 0", sig0 == 0xDADA0000A5A50001, hex(0xDADA0000A5A50001),
          hex(sig0))
    check("signature word 1", sig1 == 2, 2, sig1)
    reason = m.mem.read_memory(64, HMON_BASE + EXIT_OFF)
    code = m.mem.read_memory(64, HMON_BASE + EXIT_OFF + 8)
    check("EXIT_BLOCK reason", reason == ADP, hex(ADP), hex(reason))
    check("EXIT_BLOCK code", code == 0, 0, code)
    check("payload is resident in the spin loop",
          ENTRY <= m.ip < HMON_BASE + 0x10000, "inside hmon", hex(m.ip))
    print(f"check_vast_smoke_app: {CHECKS - FAILS}/{CHECKS} checks passed "
          f"({steps} steps)")
    return 0 if FAILS == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
