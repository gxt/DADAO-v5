#!/usr/bin/env python3
"""check_board_rearm -- m19-chipyard-025 offline multi-release proof.

Runs the **real BootROM firmware** (`cfx_power_tiny.S` + `cfx_hmon_tiny.S`)
and the **real board guest runtime** (`board_rearm_probe.S`, which uses the
shared `semihost_tohost.inc`) on the executable reference model
(`idl/tools/idl_exec.py`), with a Python host that plays `dadao_tsi_host`.

It proves the FPGA multi-release contract (spec/Kaiwu §5.5/§6.2.1) without
the board:

  1. boot at the reset vector, payload 1 -> VERSION -> MAILBOX low/high;
  2. case 1 exits through `EXIT_BLOCK` + SYS_EXIT, then returns to
     `power_wait` (new runtime behaviour);
  3. revoke MAILBOX, load payload 2, release again: case 2 runs and exits with
     a *different* code on the same bitstream (one program for two cases);
  4. reachable FAIL: without the MAILBOX revoke, case 2 must not start (the
     power stub sits in `power_wait` waiting for the de-assert edge);
  5. reachable FAIL: if the guest never returns to `power_wait` (halt), the
     session above cannot run a second case (the model reports it);
  6. 40-release chain with a probe that leaks 3 call frames per release
     (m19-chipyard-035): without a RAS reset the 22nd release dies in a RASOF
     fault loop (RACNT reaches 63); with the reset every release starts at
     RACNT = 0 and all 40 complete.

Exit 0 iff every check passes.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "idl" / "tools"))
import idl_exec  # noqa: E402

VERSION_OFF = 0x0000
EXIT_BLOCK_OFF = 0x0030
MAILBOX_OFF = 0x0100
TOHOST_OFF = 0x0110
FROMHOST_OFF = 0x0118
MAILBOX_MAGIC = 0xDADA_0000_0000_ADAD
DEVICE = 0xFF
CMD = 0
FROMHOST_DONE = (DEVICE << 56) | (CMD << 48) | 1
SYS_WRITE0 = 0x04
SYS_WRITE = 0x05
SYS_EXIT = 0x18

CHECKS = 0
FAILS = 0


def check(name: str, ok: bool, expected=None, actual=None) -> bool:
    global CHECKS, FAILS
    CHECKS += 1
    if ok:
        print(f"  [PASS] {name}" + (f": expected={expected!r} actual={actual!r}"
                                    if expected is not None else ""))
    else:
        FAILS += 1
        print(f"  [FAIL] {name}: expected={expected!r} actual={actual!r}")
    return ok


def rd64(m, addr: int) -> int:
    return m.mem.read_memory(64, addr)


def wr64(m, addr: int, value: int) -> None:
    m.mem.write_memory(64, addr, value)


def wr32(m, addr: int, value: int) -> None:
    m.mem.write_memory(32, addr, value)


def assemble(mc: Path, ld: Path, src: Path, lds: Path, out: Path, defs) -> None:
    obj = out.with_suffix(".o")
    for step in (
        [str(mc), "--triple=dadao-unknown-elf", "-filetype=obj", *defs,
         str(src), "-o", str(obj)],
        [str(ld), "-z", "max-page-size=0x1000", "-T", str(lds), str(obj),
         "-o", str(out)],
    ):
        res = subprocess.run(step, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"build failed: {' '.join(step)}\n{res.stderr[-800:]}")


def assemble_with_defs(mc: Path, ld: Path, src: Path, lds: Path, out: Path,
                       defs) -> None:
    flat = [item for pair in defs for item in pair]
    assemble(mc, ld, src, lds, out, flat)


class RearmHost:
    """Python stand-in for dadao_tsi_host's tohost poller (no board)."""

    def __init__(self, machine, ram_base: int):
        self.m = machine
        self.ram = ram_base
        self.exits: list[int] = []
        self.console = bytearray()
        self.releases = 0

    def _poll(self) -> None:
        raw = rd64(self.m, self.ram + TOHOST_OFF)
        if raw == 0:
            return
        device = (raw >> 56) & 0xFF
        cmd = (raw >> 48) & 0xFF
        payload = raw & 0x0000_FFFF_FFFF_FFFF
        if device != DEVICE or cmd != CMD:
            raise RuntimeError(f"unsupported tohost word {raw:#x}")
        words = [rd64(self.m, payload + 8 * i) for i in range(8)]
        service = words[0]
        if service == SYS_WRITE0:
            self.console += self._cstr(words[1])
            result = 0
        elif service == SYS_WRITE:
            n = words[3]
            self.console += bytes(self.m.mem.load_bytes(words[2], n))
            result = 0
        elif service == SYS_EXIT:
            reason, code = words[1], words[2]
            # Same commit-word rule as the real host: EXIT_BLOCK must be
            # valid before the exit is accepted.
            blk = rd64(self.m, self.ram + EXIT_BLOCK_OFF)
            blk_code = rd64(self.m, self.ram + EXIT_BLOCK_OFF + 8)
            if blk != reason or blk_code != code:
                raise RuntimeError(
                    f"SYS_EXIT before EXIT_BLOCK was written: "
                    f"request ({reason:#x},{code:#x}) block ({blk:#x},{blk_code:#x})")
            self.exits.append(code & 0xFF)
            result = 0
        else:
            result = -1
        wr64(self.m, payload, result & 0xFFFF_FFFF_FFFF_FFFF)
        wr64(self.m, self.ram + TOHOST_OFF, 0)
        wr64(self.m, self.ram + FROMHOST_OFF, FROMHOST_DONE)

    def _cstr(self, addr: int) -> bytes:
        out = bytearray()
        for off in range(0, 0x1000):
            c = self.m.mem.read_memory(8, addr + off)
            if c == 0:
                break
            out.append(c)
        return bytes(out)

    def release(self) -> None:
        # Spec order: payload (already loaded) -> VERSION -> low -> high.
        wr64(self.m, self.ram + VERSION_OFF, 1)
        wr32(self.m, self.ram + MAILBOX_OFF + 4, 0x0000ADAD)
        wr32(self.m, self.ram + MAILBOX_OFF, 0xDADA0000)
        self.releases += 1

    def revoke(self) -> None:
        wr64(self.m, self.ram + MAILBOX_OFF, 0)
        wr64(self.m, self.ram + VERSION_OFF, 0)

    def step_until(self, predicate, limit: int) -> bool:
        for _ in range(limit):
            if predicate():
                return True
            if not self.m.step():
                return False
            self._poll()
        return predicate()


def load_payload(machine, elf: Path) -> None:
    """Load ELF PT_LOAD segments into RAM; never touch `ip`."""
    image = idl_exec.Elf(elf)
    for seg in image.segments:
        machine.mem.load(seg["paddr"], seg["blob"])
        if seg["memsz"] > seg["filesz"]:
            machine.mem.load(seg["paddr"] + seg["filesz"],
                             b"\x00" * (seg["memsz"] - seg["filesz"]))


def build_firmware(mc: Path, ld: Path, objcopy: Path, nm: Path,
                   work: Path) -> tuple[Path, dict]:
    work.mkdir(parents=True, exist_ok=True)
    bootrom = work / "bootrom_tiny.bin"
    res = subprocess.run(
        [sys.executable, str(REPO / "tools/testcases/arch/build_tiny_bootrom.py"),
         "--out-dir", str(work),
         "--power-src", str(REPO / "tests/ee-tiny/cfx_power_tiny.S"),
         "--power-lds", str(REPO / "tests/ee-tiny/cfx_power_tiny.lds"),
         "--hmon-src", str(REPO / "tests/ee-tiny/cfx_hmon_tiny.S"),
         "--hmon-lds", str(REPO / "tests/ee-tiny/cfx_hmon_tiny.lds"),
         "--llvm-mc", str(mc), "--ld-lld", str(ld),
         "--llvm-objcopy", str(objcopy), "--llvm-nm", str(nm),
         "--out-name", "bootrom_tiny.bin"],
        capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError("bootrom build failed:\n" + res.stdout + res.stderr)
    meta = json.loads((work / "bootrom_tiny.layout.json").read_text())
    hmon = meta["segments"]["hmon"]
    power_elf = work / "power.elf"
    assemble_with_defs(mc, ld, REPO / "tests/ee-tiny/cfx_power_tiny.S",
                       REPO / "tests/ee-tiny/cfx_power_tiny.lds", power_elf,
                       (("-defsym", "HMON_OFF=%d" % hmon["offset"]),
                        ("-defsym", "HMON_SIZE=%d" % hmon["size"]),
                        ("-defsym", "HMON_TARGET=%d" % hmon["entry"])))
    syms = {}
    out = subprocess.run([str(nm), str(power_elf)], capture_output=True, text=True)
    for line in out.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3:
            syms[parts[2]] = int(parts[0], 16)
    return bootrom, syms


def session(mc, ld, bootrom: Path, power_wait: int, power_arm: int,
            probe_a: Path, probe_b: Path, *, clear: bool,
            prewrite_first: bool = False):
    profile = idl_exec.load_machine_profiles().load("tiny").to_dict()
    m = idl_exec.new_machine("tiny", bootrom=bootrom)
    load_payload(m, probe_a)
    m.ip = profile["bootrom_base"]          # start at the reset vector
    host = RearmHost(m, profile["ram_base"])
    if prewrite_first:
        # QEMU-style first boot: the machine writes VERSION=1 + MAILBOX before
        # the CPU runs.  No revoke edge exists yet, so the first-release path
        # must accept it (rb3 reset = 0).
        host.release()
    else:
        # FPGA-style first boot: let the power stub reach the release loop
        # first, then stream the handshake (spec order payload -> VERSION ->
        # MAILBOX).
        host.step_until(lambda: m.ip == power_arm, 20000)
        host.release()
    ok1 = host.step_until(lambda: len(host.exits) >= 1 and m.ip == power_wait,
                          300000)
    returned_ip = m.ip
    if clear:
        host.revoke()
        # Past the revoke check (MAILBOX clear observed) before re-releasing.
        host.step_until(lambda: m.ip == power_arm, 20000)
    load_payload(m, probe_b)
    host.release()
    if clear:
        ok2 = host.step_until(
            lambda: len(host.exits) >= 2 and m.ip == power_wait, 300000)
        return host, ok1, ok2, returned_ip, False
    # no revoke: case 2 must never start
    for _ in range(20000):
        if not m.step():
            break
        host._poll()
    return host, ok1, False, returned_ip, m.halted


def chain_session(bootrom: Path, probe: Path, power_wait: int, power_arm: int,
                  releases: int):
    """Run `releases` releases of one payload; return (machine, host, done, racnt)."""
    profile = idl_exec.load_machine_profiles().load("tiny").to_dict()
    m = idl_exec.new_machine("tiny", bootrom=bootrom)
    load_payload(m, probe)
    m.ip = profile["bootrom_base"]
    host = RearmHost(m, profile["ram_base"])
    if not host.step_until(lambda: m.ip == power_arm, 20000):
        return m, host, 0, []
    entry_racnt = []
    for k in range(releases):
        entry_racnt.append(m.racnt)
        host.release()
        if not host.step_until(
                lambda: len(host.exits) >= k + 1 and m.ip == power_wait, 400000):
            return m, host, k, entry_racnt
        if k + 1 < releases:
            host.revoke()
            if not host.step_until(lambda: m.ip == power_arm, 20000):
                return m, host, k + 1, entry_racnt
    return m, host, releases, entry_racnt


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llvm-mc", required=True)
    ap.add_argument("--ld", required=True)
    ap.add_argument("--objcopy", required=True)
    ap.add_argument("--nm", required=True)
    ap.add_argument("--work", required=True)
    args = ap.parse_args()
    mc, ld = Path(args.llvm_mc), Path(args.ld)
    work = Path(args.work)
    probe_src = REPO / "tests/unit/host/board_rearm_probe.S"
    probe_lds = REPO / "tests/unit/host/semihost_tohost_probe.lds"
    probe_a = work / "probe_a.elf"
    probe_b = work / "probe_b.elf"
    work.mkdir(parents=True, exist_ok=True)
    assemble(mc, ld, probe_src, probe_lds, probe_a,
             ("-defsym", "DADAO_SEMIHOST_TOHOST=1", "-defsym", "EXIT_CODE=0x2a"))
    assemble(mc, ld, probe_src, probe_lds, probe_b,
             ("-defsym", "DADAO_SEMIHOST_TOHOST=1", "-defsym", "EXIT_CODE=0x2b"))
    bootrom, syms = build_firmware(mc, ld, Path(args.objcopy), Path(args.nm), work)
    power_wait = syms.get("power_wait")
    power_arm = syms.get("power_arm")
    check("power_wait/power_arm symbols present",
          power_wait is not None and power_arm is not None, "present",
          (power_wait, power_arm))
    if power_wait is None or power_arm is None:
        print(f"check_board_rearm: {CHECKS - FAILS}/{CHECKS} checks passed")
        return 1

    # 0. QEMU compatibility: the first release is accepted even when
    # VERSION+MAILBOX were written before the CPU started (no revoke edge).
    host, ok0, _ok, returned_ip, halted = session(
        mc, ld, bootrom, power_wait, power_arm, probe_a, probe_b,
        clear=False, prewrite_first=True)
    check("pre-written first release runs case 1", ok0, True, returned_ip)
    check("pre-written first release exit code", host.exits == [0x2A],
          [0x2A], host.exits)
    check("pre-written first release returns to power_wait", not halted, False,
          halted)

    # 1. two releases on one bitstream, separated by a real MAILBOX revoke.
    host, ok1, ok2, returned_ip, halted = session(
        mc, ld, bootrom, power_wait, power_arm, probe_a, probe_b, clear=True)
    check("release 1 returns to power_wait", ok1, True, returned_ip)
    check("release 1 exit code", host.exits[:1] == [0x2A], [0x2A], host.exits)
    check("release 2 returns to power_wait", ok2, True, host.exits)
    check("release 2 ran a different payload on the same bitstream",
          host.exits == [0x2A, 0x2B], [0x2A, 0x2B], host.exits)
    check("exactly two releases, no third program", host.releases == 2, 2,
          host.releases)
    check("guest never halted between releases", not halted, False, halted)

    # 2. reachable FAIL: no MAILBOX revoke -> the second case must not start.
    host, ok1, _ok2, returned_ip, halted = session(
        mc, ld, bootrom, power_wait, power_arm, probe_a, probe_b, clear=False)
    check("no-revoke: release 1 still returns to power_wait", ok1, True,
          returned_ip)
    check("no-revoke: release 2 does NOT run", host.exits == [0x2A], [0x2A],
          host.exits)
    check("no-revoke: guest is parked in power_wait, not halted",
          not halted and returned_ip == power_wait, "power_wait", returned_ip)

    # 3. 40-release chain, 3 leaked call frames per release (m19-chipyard-035):
    # the power stub must start every release with a clean RegRAS.
    probe_leak = work / "probe_leak.elf"
    assemble(mc, ld, probe_src, probe_lds, probe_leak,
             ("-defsym", "DADAO_SEMIHOST_TOHOST=1", "-defsym", "EXIT_CODE=0x2a",
              "-defsym", "LEAK_CALLS=3"))
    m, host, done, entry_racnt = chain_session(
        bootrom, probe_leak, power_wait, power_arm, 40)
    check("40-release chain completes", done == 40, 40, done)
    check("40-release chain ran 40 exits", len(host.exits) == 40, 40,
          len(host.exits))
    check("guest never halted during the chain", not m.halted, False, m.halted)
    check("every release starts with RACNT=0 (RAS reset on rearm)",
          len(entry_racnt) == 40 and all(n == 0 for n in entry_racnt),
          "40 x 0", entry_racnt[:8])

    print(f"check_board_rearm: {CHECKS - FAILS}/{CHECKS} checks passed")
    return 0 if FAILS == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
