#!/usr/bin/env python3
"""`tools/gem5/check_node_cfx_m20.py` — node cfx register face / PTW / UART
acceptance probe for the 0.8.1 SEE migration (m20-gem5-005).

Criterion source (independent oracle, never a gem5 observation):

  * `spec/DADAO-12` – (0.8.1): cg4 = synchronous exception frame
    (`rc0`–`rc5`), cg5 = escape intent (`rc0`–`rc3`), cg6 = 16 read-only
    space blocks, cg7 = `rc0`–`rc6` config/counters + the scratch window
    (`rc6` = N in 2..16, slots `rc = 64-N .. 63`, reset N = 2);
  * : a page-table fault is `PTWFAULT` (`excp_cause_id1<<15`) with a
    16-bit one-hot detail in `cfx_ptw cg8 rc4` (`MISSDGP` = bit4);
  * //: `cfx_time` = 62, `cfx_uart` = 61 (UART32/UART33 at
    `cg32`/`cg33`, source bits 32/33), `cfx_power` = 63;
  * : cfxha 33 is allocated (`cfx_blk`, SEE 0.8.5-rc) but unimplemented
    on Vast, so `trap`/register access ⇒ `CFXREG`; 34 is reserved ⇒ `ILLI`.

Probe shape (reuses the shared Vast ROM assembly of
`tools/testcases/arch/node_probe_prelude.py`; body runs in hmon/hypv):

  1. `layout`  — the hand-over frame in `cg4`, the `cg7` id/counter/scratch
     window, `cg6` block 0 of hmon and power, `cfx_time` = 62, `cfx_uart`
     register/source face;
  2. `reserved` — reserved/RO slots raise `CFXREG`, reserved cfxha 34 raises
     `ILLI`, cfx1 (jmon, not implemented on Vast) raises `CFXREG` for both a
     read and a write, and a legal scratch slot raises nothing;
  3. `ptw`     — one load from an unmapped VA: `cfx_ptw cg8 rc4` is 0 before
     the fault, then `excp_cause_id` = `1<<15`, `cg8 rc4` bit4 (`MISSDGP`) and
     `cause_info` = the accessed VA.

Exit codes: 0 all checks pass; 1 a check failed; 2 usage/missing pieces.

`--selfcheck` runs a negative control: the same `layout` body against the
pre-0.8.1 slot map (`cg4 rc0` = cfx id) must FAIL (exit 1), which proves the
comparisons are not vacuous.

Usage:
  check_node_cfx_m20.py [--gem5 PATH] [--gem5-config PATH] [--work-dir DIR]
      [--timeout N] [--selfcheck]

The gem5 binary/config default to the shared checkout; a task-specific private
build is passed explicitly by the run-time evidence script.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[2]

for _sub in (("tools", "testcases", "lib"), ("tools", "testcases", "arch"),
             ("tools", "infra"), ("tests", "shared"), ("tests", "arch")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("DADAO_TEST_PROFILE", "vast")
import node_probe_prelude as P  # noqa: E402

GEM5_DEFAULT = _REPO / ".work/source/gem5/build/DADAO/gem5.opt"
GEM5_CONFIG_DEFAULT = _REPO / ".work/source/gem5/configs/dadao/fs.py"
SHIM = _REPO / "tools/testcases/parity/qemu_gem5_shim.py"

HMON = 3
PTW = 4
UART = 61
TIME = 62
POWER = 63

HANDLER_OFF = 0x700          # body-relative; the three bodies end well before
HANDLER_ADDR = P.ROM_BASE + HANDLER_OFF

UART_EVENT_BITS = (1 << 32) | (1 << 33)
TIMER_FREQ = 1_000_000_000


def _eq(seq, rd, expect, fail_label, expect_rd=12):
    """Compare `rd` with a fresh constant and branch to `fail_label`."""
    seq.e(*P.load_rd(expect_rd, expect))
    seq.b("ne", rd, fail_label, expect_rd)


def _install_vector(seq):
    seq.e(*P.load_rd(22, HANDLER_ADDR))
    seq.e(P.cfx2rc(HMON, 3, 15, 22))


def _layout_body(old_slots: bool):
    """Body 1: register-face checks.  `old_slots` builds the negative control:
    the pre-0.8.1 map had `cg6` = scratch (so `cg6 rc1` read 0), while 0.8.1
    makes it `space_start[0]`; the same read must then miss every check and
    exit non-zero."""
    seq = P.Seq()

    if old_slots:
        seq.e(P.cfx2rd(HMON, 6, 1, 10))
        _eq(seq, 10, 0, "fNeg")     # old scratch slot: must fail on 0.8.1
        seq.e(*P.exit_seq(0))
        seq.e(P.jump_rel(0))
        seq.mark("fNeg")
        seq.e(*P.exit_seq(0xE0))
        seq.e(P.jump_rel(0))
        return P.build_rom(seq.resolve())

    # A wrong slot raises CFXREG; the handler then records the cause in rd9
    # and returns to cause_ip + 4, so the failing check reports its own code
    # instead of cascading into the prelude's monitor segment.
    _install_vector(seq)

    # --- cg4 synchronous exception frame (hand-over trap cfx_hmon, 0) ------
    seq.e(P.cfx2rd(HMON, 4, 0, 10))
    _eq(seq, 10, 3, "f4a")                 # prev run mode = hypv
    seq.e(P.cfx2rd(HMON, 4, 1, 10))
    _eq(seq, 10, 63, "f4b")                # prev cfx = power
    seq.e(P.cfx2rd(HMON, 4, 4, 10))
    _eq(seq, 10, 0x1, "f4c")               # cause id = CFXTRAP
    seq.e(P.cfx2rd(HMON, 4, 5, 10))
    _eq(seq, 10, (0x7F << 24) | (3 << 18), "f4d")   # trap encoding

    # --- cg7 rc0 id / rc2 trap_num / rc6 scratch count ---------------------
    seq.e(P.cfx2rd(HMON, 7, 0, 10))
    _eq(seq, 10, 3, "f7a")
    seq.e(P.cfx2rd(HMON, 7, 2, 10))
    _eq(seq, 10, 1, "f7b")                 # one trap so far
    seq.e(P.cfx2rd(HMON, 7, 6, 10))
    _eq(seq, 10, 2, "f7c")                 # scratch N = 2

    # --- cg6 block 0 of hmon ---------------------------------------------
    for rc, want, label in ((0, 0x3, "f6a"), (1, 0x3FF00000000, "f6b"),
                            (2, 0x10000, "f6c"), (3, 0x7, "f6d"),
                            (4, 0, "f6e")):
        seq.e(P.cfx2rd(HMON, 6, rc, 10))
        _eq(seq, 10, want, label)

    # --- cg7 scratch window (N = 2 -> rc62/rc63) ----------------------
    seq.e(*P.load_rd(11, 0x1122334455667788))
    seq.e(P.cfx2rc(HMON, 7, 63, 11))
    seq.e(P.cfx2rd(HMON, 7, 63, 10))
    _eq(seq, 10, 0x1122334455667788, "f7d")
    seq.e(*P.load_rd(11, 0xA5))
    seq.e(P.cfx2rc(HMON, 7, 62, 11))
    seq.e(P.cfx2rd(HMON, 7, 62, 10))
    _eq(seq, 10, 0xA5, "f7e")

    # --- cg6 block 0 of cfx_power (BootROM, R|X) ----------------------
    rom_start = P.BOOTROM_BASE - (POWER << 42)
    for rc, want, label in ((0, 0x5, "f6f"), (1, rom_start, "f6g"),
                            (2, P.BOOTROM_SIZE, "f6h"), (3, 0x5, "f6i")):
        seq.e(P.cfx2rd(POWER, 6, rc, 10))
        _eq(seq, 10, want, label)

    # --- cfx_time = 62 -------------------------------------------------
    seq.e(P.cfx2rd(TIME, 10, 0, 10))
    _eq(seq, 10, TIMER_FREQ, "fTa")

    # --- cfx_uart = 61: exist + UART32/UART33 + cg16 source face -------
    seq.e(P.cfx2rd(UART, 8, 1, 10))
    _eq(seq, 10, 1, "fUa")                 # uart_exist
    seq.e(*P.load_rd(11, 0x1234))
    seq.e(P.cfx2rc(UART, 32, 5, 11))
    seq.e(P.cfx2rd(UART, 32, 5, 10))
    _eq(seq, 10, 0x1234, "fUb")            # UART32 group RW
    seq.e(*P.load_rd(11, 0x5678))
    seq.e(P.cfx2rc(UART, 33, 7, 11))
    seq.e(P.cfx2rd(UART, 33, 7, 10))
    _eq(seq, 10, 0x5678, "fUc")            # UART33 group RW
    seq.e(P.cfx2rd(UART, 16, 16, 10))
    _eq(seq, 10, UART_EVENT_BITS, "fUd")   # mask reset: bit32/33 masked
    seq.e(P.cfx2rd(UART, 16, 17, 10))
    _eq(seq, 10, 0, "fUe")                 # pending RO, no device event
    seq.e(P.cfx2rd(UART, 16, 18, 10))
    _eq(seq, 10, 0, "fUf")                 # ack reads 0

    seq.e(*P.exit_seq(0))
    seq.e(P.jump_rel(0))
    for name, code in (("f4a", 0xE1), ("f4b", 0xE2), ("f4c", 0xE3),
                       ("f4d", 0xE4), ("f7a", 0xE5), ("f7b", 0xE6),
                       ("f7c", 0xE7), ("f6a", 0xE8), ("f6b", 0xE9),
                       ("f6c", 0xEA), ("f6d", 0xEB), ("f6e", 0xEC),
                       ("f7d", 0xED), ("f7e", 0xEE), ("f6f", 0xEF),
                       ("f6g", 0xF0), ("f6h", 0xF1), ("f6i", 0xF2),
                       ("fTa", 0xF3), ("fUa", 0xF4), ("fUb", 0xF5),
                       ("fUc", 0xF6), ("fUd", 0xF7), ("fUe", 0xF8),
                       ("fUf", 0xF9)):
        seq.mark(name)
        seq.e(*P.exit_seq(code))
        seq.e(P.jump_rel(0))
    prog = seq.resolve()
    return P.build_rom(prog, handlers={HANDLER_OFF: _fault_handler()})


def _fault_handler(record_detail=False):
    """Record `excp_cause_id` (and optionally `cg8 rc4`/`cause_info`) in
    rd9/rd11/rd12, then `escape cfx_hmon` to `cause_ip + 4`."""
    h = [P.cfx2rd(HMON, 4, 4, 9)]
    if record_detail:
        h += [P.cfx2rd(PTW, 8, 4, 11), P.cfx2rd(HMON, 4, 5, 12)]
    h += [P.cfx2rd(HMON, 4, 3, 10), P.add_si(10, 4),
          P.cfx2rc(HMON, 5, 3, 10), P.escape(HMON, 0), P.jump_rel(0)]
    return h


def _reserved_body():
    """Body 2: reserved/RO slots raise CFXREG; legal ones do not."""
    seq = P.Seq()
    _install_vector(seq)

    def cause_case(access, want, label):
        seq.e(*P.load_rd(9, 0))
        seq.e(access)
        _eq(seq, 9, want, label)

    # cg5 rc4 is reserved (escape intent is rc0-rc3)
    cause_case(P.cfx2rd(HMON, 5, 4, 10), 0x4, "f5a")
    # cg4 frame is HW-only: a software write is CFXREG
    cause_case(P.cfx2rc(HMON, 4, 0, 10), 0x4, "f5b")
    # cg6 space description is read-only
    cause_case(P.cfx2rc(HMON, 6, 0, 10), 0x4, "f5c")
    # an unallocated scratch slot (rc61 < 64-2) is CFXREG
    cause_case(P.cfx2rc(HMON, 7, 61, 10), 0x4, "f5d")
    # UART pending is RO
    cause_case(P.cfx2rc(UART, 16, 17, 10), 0x4, "f5e")
    # reserved cfxha 34: trap and cfx2rd are both ILLI
    cause_case(P.trap(34, 0), 0x100, "f5f")
    cause_case(P.cfx2rd(34, 8, 0, 10), 0x100, "f5g")
    # cfxha 33 is allocated (cfx_blk) but unimplemented on Vast: trap and
    # cfx2rd reach the unimplemented path => CFXREG, not ILLI.
    cause_case(P.trap(33, 0), 0x4, "f5m")
    cause_case(P.cfx2rd(33, 8, 0, 10), 0x4, "f5n")
    # cfx1 (jmon) is not implemented on Vast (user ruling 2026-11-29;
    # cfx-platform-applicability `not-applicable` / effect CFXREG): any cg/rc
    # read or write is CFXREG, never ILLI and never a usable value.
    cause_case(P.cfx2rd(1, 0, 0, 10), 0x4, "f5k")
    cause_case(P.cfx2rc(1, 0, 1, 10), 0x4, "f5l")

    # a legal scratch slot raises nothing: rd9 stays 0
    seq.e(*P.load_rd(9, 0))
    seq.e(*P.load_rd(11, 0x55))
    seq.e(P.cfx2rc(HMON, 7, 62, 11))
    seq.e(P.cfx2rd(HMON, 7, 62, 10))
    _eq(seq, 10, 0x55, "f5h")
    _eq(seq, 9, 0, "f5i")             # no fault was taken

    # cfx_ptw cg8 rc4 reads 0 before any page-table fault
    seq.e(P.cfx2rd(PTW, 8, 4, 10))
    _eq(seq, 10, 0, "f5j")

    seq.e(*P.exit_seq(0))
    seq.e(P.jump_rel(0))
    for name, code in (("f5a", 0x51), ("f5b", 0x52), ("f5c", 0x53),
                       ("f5d", 0x54), ("f5e", 0x55), ("f5f", 0x56),
                       ("f5g", 0x57), ("f5h", 0x58), ("f5i", 0x59),
                       ("f5j", 0x5A), ("f5k", 0x5B), ("f5l", 0x5C),
                       ("f5m", 0x5D), ("f5n", 0x5E)):
        seq.mark(name)
        seq.e(*P.exit_seq(code))
        seq.e(P.jump_rel(0))
    prog = seq.resolve()
    return P.build_rom(prog, handlers={HANDLER_OFF: _fault_handler()})


def _ptw_body():
    """Body 3: one unmapped load => PTWFAULT + cg8 rc4 MISSDGP."""
    seq = P.Seq()
    _install_vector(seq)
    va = 0x8_0000_0000          # L1 index 64: PTE 0 => page missing
    seq.e(*P.load_rb(3, va))
    seq.e(*P.load_rd(9, 0))
    seq.e(P.ld_o(13, 3, 0))     # faults into hmon; handler returns at ip+4
    _eq(seq, 9, 1 << 15, "fPa")           # excp_cause_id = PTWFAULT
    _eq(seq, 11, 1 << 4, "fPb")           # cg8 rc4 = MISSDGP (bit4)
    _eq(seq, 12, va, "fPc")               # cause_info = accessed VA

    seq.e(*P.exit_seq(0))
    seq.e(P.jump_rel(0))
    for name, code in (("fPa", 0x61), ("fPb", 0x62), ("fPc", 0x63)):
        seq.mark(name)
        seq.e(*P.exit_seq(code))
        seq.e(P.jump_rel(0))
    prog = seq.resolve()
    return P.build_rom(prog, handlers={HANDLER_OFF: _fault_handler(True)})


def _write_rom(rom: bytes, work: Path) -> Path:
    work.mkdir(parents=True, exist_ok=True)
    path = work / "rom.bin"
    path.write_bytes(rom)
    return path


def run_gem5(rom: bytes, work: Path, gem5: Path, config: Path, timeout: int):
    romp = _write_rom(rom, work)
    outdir = work / "gem5-out"
    outdir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PARITY_GEM5"] = str(gem5)
    env["PARITY_GEM5_CONFIG"] = str(config)
    env["PARITY_GEM5_PROFILE"] = "vast"
    env["PARITY_WORK_ROOT"] = str(outdir)
    cmd = [sys.executable, str(SHIM),
           "-machine", "kaiwu-vast,bootrom-image=%s" % romp,
           "-nographic", "-semihosting-config", "enable=on,target=native"]
    try:
        res = subprocess.run(cmd, cwd=str(_REPO), env=env, timeout=timeout,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True)
    except subprocess.TimeoutExpired:
        return None, "TIMEOUT"
    log = (res.stdout or "") + (res.stderr or "")
    if res.returncode < 0:
        return None, "signal %d\n%s" % (-res.returncode, log)
    return res.returncode & 0xFF, log


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gem5", default=str(GEM5_DEFAULT))
    ap.add_argument("--gem5-config", default=str(GEM5_CONFIG_DEFAULT))
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--selfcheck", action="store_true",
                    help="also run the pre-0.8.1 negative control (expects 1)")
    ap.add_argument("--selfcheck-only", action="store_true")
    args = ap.parse_args()

    gem5 = Path(args.gem5)
    config = Path(args.gem5_config)
    for path, what in ((gem5, "gem5.opt"), (config, "fs.py"), (SHIM, "shim")):
        if not Path(path).is_file():
            print("[FAIL] missing %s: %s" % (what, path))
            return 2

    import tempfile
    work_root = Path(args.work_dir) if args.work_dir else \
        Path(tempfile.mkdtemp(prefix="node-cfx-m20-"))

    failures = 0
    checks = 0

    def report(name, expected, actual, log=""):
        nonlocal failures, checks
        checks += 1
        ok = expected == actual
        if not ok:
            failures += 1
        print("[%s] %s: expected=%s actual=%s%s"
              % ("PASS" if ok else "FAIL", name, expected, actual,
                 "" if ok else " | " + log[-400:].replace("\n", " ")))

    def run(tag, rom, expect):
        rc, log = run_gem5(rom, work_root / tag, gem5, config, args.timeout)
        report(tag, expect, rc, log)

    if not args.selfcheck_only:
        run("layout", _layout_body(False), 0)
        run("reserved", _reserved_body(), 0)
        run("ptw", _ptw_body(), 0)

    if args.selfcheck or args.selfcheck_only:
        # Negative control: the same comparisons against the pre-0.8.1 slot
        # map must fail (the probe's own reachable-FAIL path).
        run("negative-control", _layout_body(True), 0xE0)

    print("SUMMARY checks=%d failures=%d" % (checks, failures))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
