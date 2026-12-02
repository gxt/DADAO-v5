#!/usr/bin/env python3
"""``check_node_cfx_adr0065.py`` -- Vast FS numeric probe for ADR-0065.

Independent oracle: ``spec/DADAO-12`` §3.5/§3.6/§4.7/§5.2/§5.3/§5.4
(0.8.2) and ``.tao/adr/adr-0065-entry-mask-and-cfx-frame-layout.md``
(D1-D6).  Nothing is derived from a gem5 observation.

Cases (one BootROM image each, semihosting exit code 0 = pass):

  ``trap``        -- ``trap cfx_hmon``: cg4 rc2 = entering-monitor mask,
                     rc3 = cause ip; cg5 rc2/rc3 copied; the post-entry
                     monitor ``cg15 rc2`` is all ones; ``escape`` restores the
                     target mask from cg5 rc2 and returns to cg5 rc3.
  ``sync_fault``  -- one ``CFXREG`` (reserved cg7 rc): same frame checks for a
                     non-``trap`` synchronous exception.
  ``async``       -- one TIMER entry: ``cfx_hart cg15 rc2`` = entering-mode
                     monitor mask, ``rc3`` = async cause ip; hart cg5 rc2/rc3
                     copied; ``cfx_hart cg8`` rc0/rc1 = entry mode/cfx, rc3 =
                     hart id; the post-entry (hypv) monitor is all ones; the
                     handler acks, then ``escape cfx_hart`` restores the mask
                     and returns to cg5 rc3.
  ``ro``          -- ``cfx_hart cg8`` rc0..rc5 layout (rc2 reserved: any
                     access => ``CFXREG``), writes to RO slots (cg8 rc0/rc2,
                     monitor cg15 rc3, cg4 rc0) => ``CFXREG``; reads of the
                     reserved slots (cg8 rc2, monitor cg15 rc3) => ``CFXREG``;
                     cg5 rc2/rc3 are writable (rc3 aligned).

The probe uses the shared Vast prelude (``node_probe_prelude.py``); gem5 FS is
driven through the QEMU-compatibility shim, so the loader/BootROM path is the
same one the arch tests use.  A source injection that puts ``cfx_hart cg8 rc2``
back to "reads 0" makes the ``ro`` case exit non-zero (the m20-spec-010
evidence ``run.sh`` exercises it).

Usage:
  check_node_cfx_adr0065.py [--gem5 PATH] [--gem5-config PATH]
      [--work-dir DIR] [--timeout N] [--case NAME]

Exit codes: 0 all requested cases pass; 1 a case failed; 2 usage/missing bits.
"""
from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[2]
for _sub in (("tools", "testcases", "arch"), ("tools", "testcases", "lib"),
             ("tools", "infra")):
    _p = str(_REPO / Path(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)

import node_probe_prelude as P  # noqa: E402

GEM5_DEFAULT = _REPO / ".work/source/gem5/build/DADAO/gem5.opt"
GEM5_CONFIG_DEFAULT = _REPO / ".work/source/gem5/configs/dadao/fs.py"
SHIM = _REPO / "tools/testcases/parity/qemu_gem5_shim.py"
WORK_DEFAULT = _REPO / ".dadao/tests/arch/probes/node_cfx_adr0065"

HMON = 3
HART = 15
PTW = 4
TIME = 62

HANDLER_OFF = 0x800
HANDLER_ADDR = P.ROM_BASE + HANDLER_OFF

# Non-reset mask pattern: TIMER bit (15) clear (so the async source is
# allowed), every other bit 1.  Distinct from the reset value, 0 and ~0.
PATTERN = 0xFFFF_FFFF_FFFF_7FFF
# hmon hypv `cfxreg` row (source cfxha bits): keep bit3 (hmon self) clear and
# clear bit15 so the async handler (running in cfx_hart) may read the hmon
# monitor mask it must verify.
HMON_CFXREG = 0xFFFF_FFFF_FFFF_7FF7


class Code:
    """Seq plus fail-label bookkeeping; every check has its own exit code."""

    def __init__(self):
        self.s = P.Seq()
        self.fails = []

    def e(self, *words):
        self.s.e(*words)

    def mark(self, name):
        self.s.mark(name)

    def expect(self, words, want, label):
        """Emit `words` (which writes rd10) and branch to `label` on mismatch."""
        self.e(*words)
        self.e(*P.load_rd(12, want))
        self.s.b("ne", 10, label, 12)

    def fail(self, label, code):
        self.s.mark(label)
        self.e(*P.exit_seq(code))
        self.e(P.jump_rel(0))

    def resolve(self):
        return self.s.resolve()


def _install_hmon_vector(c: Code):
    c.e(*P.load_rd(6, HANDLER_ADDR), P.cfx2rc(HMON, 3, 15, 6))


def _set_hmon_mask(c: Code, value: int):
    c.e(*P.load_rd(6, value), P.cfx2rc(HMON, 15, 2, 6))


def _check_hmon_mask(c: Code, value: int, label):
    c.expect([P.cfx2rd(HMON, 15, 2, 10)], value, label)


def _escape_to(c: Code, addr: int):
    c.e(*P.load_rd(6, addr), P.cfx2rc(HMON, 5, 3, 6), P.escape(HMON, 0),
        P.jump_rel(0))


def _trap_case():
    body = Code()
    handler = Code()
    trap_info = (0x7F << 24) | (HMON << 18)

    _install_hmon_vector(body)
    _set_hmon_mask(body, PATTERN)
    _check_hmon_mask(body, PATTERN, "f_seed_body")
    trap_idx = len(body.s.w)
    trap_ip = P.ROM_BASE + trap_idx * 4
    body.e(P.trap(HMON, 0))
    # Escape target from the trap frame is cause_ip + 4 (set by the handler).
    _check_hmon_mask(body, PATTERN, "f_restore_body")
    body.e(*P.exit_seq(0), P.jump_rel(0))
    body.fail("f_seed_body", 0xE1)
    body.fail("f_restore_body", 0xE2)

    handler.expect([P.cfx2rd(HMON, 4, 0, 10)], HMON, "h_prev_mode")
    handler.expect([P.cfx2rd(HMON, 4, 1, 10)], HMON, "h_prev_cfx")
    handler.expect([P.cfx2rd(HMON, 4, 2, 10)], PATTERN, "h_prev_mask")
    handler.expect([P.cfx2rd(HMON, 4, 3, 10)], trap_ip, "h_cause_ip")
    handler.expect([P.cfx2rd(HMON, 4, 4, 10)], 1 << 0, "h_cause_id")
    handler.expect([P.cfx2rd(HMON, 4, 5, 10)], trap_info, "h_cause_info")
    handler.expect([P.cfx2rd(HMON, 5, 0, 10)], HMON, "h_esc_mode")
    handler.expect([P.cfx2rd(HMON, 5, 1, 10)], HMON, "h_esc_cfx")
    handler.expect([P.cfx2rd(HMON, 5, 2, 10)], PATTERN, "h_esc_mask")
    handler.expect([P.cfx2rd(HMON, 5, 3, 10)], trap_ip, "h_esc_ip")
    _check_hmon_mask(handler, ~0 & 0xFFFF_FFFF_FFFF_FFFF, "h_post_mask")
    _escape_to(handler, trap_ip + 4)
    for i, label in enumerate(("h_prev_mode", "h_prev_cfx", "h_prev_mask",
                               "h_cause_ip", "h_cause_id", "h_cause_info",
                               "h_esc_mode", "h_esc_cfx", "h_esc_mask",
                               "h_esc_ip", "h_post_mask")):
        handler.fail(label, 0xE8 + i)

    return P.build_rom(body.resolve(), handlers={HANDLER_OFF: handler.resolve()})


def _sync_fault_case():
    body = Code()
    handler = Code()
    fault_word = P.cfx2rd(HMON, 7, 20, 10)   # cg7 rc20 is reserved => CFXREG

    _install_hmon_vector(body)
    _set_hmon_mask(body, PATTERN)
    _check_hmon_mask(body, PATTERN, "f_seed_body")
    fault_idx = len(body.s.w)
    fault_ip = P.ROM_BASE + fault_idx * 4
    body.e(fault_word)
    _check_hmon_mask(body, PATTERN, "f_restore_body")
    body.e(*P.exit_seq(0), P.jump_rel(0))
    body.fail("f_seed_body", 0xE1)
    body.fail("f_restore_body", 0xE2)

    handler.expect([P.cfx2rd(HMON, 4, 0, 10)], HMON, "h_prev_mode")
    handler.expect([P.cfx2rd(HMON, 4, 1, 10)], HMON, "h_prev_cfx")
    handler.expect([P.cfx2rd(HMON, 4, 2, 10)], PATTERN, "h_prev_mask")
    handler.expect([P.cfx2rd(HMON, 4, 3, 10)], fault_ip, "h_cause_ip")
    handler.expect([P.cfx2rd(HMON, 4, 4, 10)], 1 << 2, "h_cause_id")
    handler.expect([P.cfx2rd(HMON, 4, 5, 10)], fault_word, "h_cause_info")
    handler.expect([P.cfx2rd(HMON, 5, 2, 10)], PATTERN, "h_esc_mask")
    handler.expect([P.cfx2rd(HMON, 5, 3, 10)], fault_ip, "h_esc_ip")
    _check_hmon_mask(handler, ~0 & 0xFFFF_FFFF_FFFF_FFFF, "h_post_mask")
    _escape_to(handler, fault_ip + 4)
    for i, label in enumerate(("h_prev_mode", "h_prev_cfx", "h_prev_mask",
                               "h_cause_ip", "h_cause_id", "h_cause_info",
                               "h_esc_mask", "h_esc_ip", "h_post_mask")):
        handler.fail(label, 0xE8 + i)

    return P.build_rom(body.resolve(), handlers={HANDLER_OFF: handler.resolve()})


def _async_case():
    body = Code()
    handler = Code()

    # Async entry knobs: hart vector, run-mode bound/target = hypv, and the
    # hmon cfxreg row opened for cfx_hart so the handler can read hmon's mask.
    body.e(*P.load_rd(6, HANDLER_ADDR), P.cfx2rc(HART, 15, 15, 6))
    body.e(*P.load_rd(6, HMON), P.cfx2rc(HART, 15, 14, 6))
    body.e(*P.load_rd(6, HMON_CFXREG), P.cfx2rc(HMON, 3, 2, 6))
    _set_hmon_mask(body, PATTERN)
    _check_hmon_mask(body, PATTERN, "f_seed_mask")
    body.e(*P.load_rd(6, 1), P.cfx2rc(HART, 16, 18, 6))   # ack stale pending
    body.e(P.cfx2rd(TIME, 10, 0, 10))                     # current cfx_time
    body.e(P.add_si(10, 64), P.cfx2rc(HART, 16, 1, 10))   # cmp = now + 64 ns
    body.e(*P.load_rd(6, 1), P.cfx2rc(HART, 16, 0, 6))    # ENABLE = 1
    for _ in range(400):
        body.e(P.swym())
    # The handler acks the TIMER source; a still-pending bit means no entry.
    body.e(P.cfx2rd(HART, 16, 17, 10))
    body.s.b("nz", 10, "f_no_entry")

    resume_idx = len(body.s.w)
    resume_ip = P.ROM_BASE + resume_idx * 4
    _check_hmon_mask(body, PATTERN, "f_restore_mask")
    body.expect([P.cfx2rd(HART, 8, 0, 10)], HMON, "f_resume_mode")
    body.expect([P.cfx2rd(HART, 8, 1, 10)], HMON, "f_resume_cfx")
    body.e(*P.exit_seq(0), P.jump_rel(0))
    for i, label in enumerate(("f_seed_mask", "f_no_entry", "f_restore_mask",
                               "f_resume_mode", "f_resume_cfx")):
        body.fail(label, 0xE1 + i)

    handler.expect([P.cfx2rd(HART, 15, 0, 10)], HMON, "h_prev_mode")
    handler.expect([P.cfx2rd(HART, 15, 1, 10)], HMON, "h_prev_cfx")
    handler.expect([P.cfx2rd(HART, 15, 2, 10)], PATTERN, "h_prev_mask")
    handler.expect([P.cfx2rd(HART, 8, 0, 10)], HMON, "h_entry_mode")
    handler.expect([P.cfx2rd(HART, 8, 1, 10)], HART, "h_entry_cfx")
    handler.expect([P.cfx2rd(HART, 8, 3, 10)], 0, "h_hart_rc3")
    # async cause ip: nonzero and 4-byte aligned (rc2 is the mask, not the ip).
    handler.e(P.cfx2rd(HART, 15, 3, 10))
    handler.s.b("z", 10, "h_ip_zero")
    handler.e(*P.load_rd(12, 3), P.and_o(10, 10, 12))
    handler.s.b("nz", 10, "h_ip_align")
    # The escape intent copies the same mask/ip (cg5 rc2/rc3).
    handler.expect([P.cfx2rd(HART, 5, 2, 10)], PATTERN, "h_esc_mask")
    handler.e(P.cfx2rd(HART, 5, 3, 10), P.cfx2rd(HART, 15, 3, 12))
    handler.s.b("ne", 10, "h_esc_ip", 12)
    _check_hmon_mask(handler, ~0 & 0xFFFF_FFFF_FFFF_FFFF, "h_post_mask")
    # The handler must clear the source before escaping; a still-pending TIMER
    # would re-enter immediately and break the resume checks.
    handler.e(*P.load_rd(6, 1), P.cfx2rc(HART, 16, 18, 6))
    handler.e(*P.load_rd(6, 0), P.cfx2rc(HART, 16, 0, 6))
    handler.e(*P.load_rd(6, resume_ip), P.cfx2rc(HART, 5, 3, 6),
              P.escape(HART, 0), P.jump_rel(0))
    for i, label in enumerate(("h_prev_mode", "h_prev_cfx", "h_prev_mask",
                               "h_entry_mode", "h_entry_cfx", "h_hart_rc3",
                               "h_ip_zero", "h_ip_align", "h_esc_mask",
                               "h_esc_ip", "h_post_mask")):
        handler.fail(label, 0xE8 + i)

    return P.build_rom(body.resolve(), handlers={HANDLER_OFF: handler.resolve()})


def _ro_case():
    body = Code()
    handler = Code()

    _install_hmon_vector(body)
    _set_hmon_mask(body, PATTERN)
    _check_hmon_mask(body, PATTERN, "f_seed_mask")

    body.expect([P.cfx2rd(HART, 8, 0, 10)], HMON, "f_rc0")
    body.expect([P.cfx2rd(HART, 8, 1, 10)], HMON, "f_rc1")
    # cg8 rc2 is reserved: a read takes CFXREG.  The handler leaves rd10 =
    # CFXREG, so a wrong "reads 0" implementation (rd10 = 0) fails.
    body.e(*P.load_rd(10, 0))
    body.expect([P.cfx2rd(HART, 8, 2, 10)], 1 << 2, "f_rc2_reserved")
    body.expect([P.cfx2rd(HART, 8, 3, 10)], 0, "f_rc3")
    body.e(P.cfx2rd(HART, 8, 4, 10))
    body.s.b("z", 10, "f_rc4")
    body.e(P.cfx2rd(HART, 8, 5, 10))
    body.s.b("z", 10, "f_rc5")
    # monitor cg15 rc3 is reserved: a read takes CFXREG (same marker).
    body.e(*P.load_rd(10, 0))
    body.expect([P.cfx2rd(HMON, 15, 3, 10)], 1 << 2, "f_mon_rc3_reserved")

    # Writes to RO slots: each must take CFXREG (the handler returns to ip+4).
    body.e(P.cfx2rc(HART, 8, 2, 6))
    body.e(P.cfx2rc(HART, 8, 0, 6))
    body.e(P.cfx2rc(HMON, 15, 3, 6))
    body.e(P.cfx2rc(HMON, 4, 0, 6))

    # cg5 rc2 (mask) and rc3 (ip) are writable; rc3 drops the low two bits.
    body.e(*P.load_rd(6, 0xDEAD_BEEF_1234_5678), P.cfx2rc(HMON, 5, 2, 6))
    body.expect([P.cfx2rd(HMON, 5, 2, 10)], 0xDEAD_BEEF_1234_5678, "f_w_rc2")
    body.e(*P.load_rd(6, 0x1234_5679), P.cfx2rc(HMON, 5, 3, 6))
    body.expect([P.cfx2rd(HMON, 5, 3, 10)], 0x1234_5678, "f_w_rc3")

    body.e(*P.exit_seq(0), P.jump_rel(0))
    for i, label in enumerate(("f_seed_mask", "f_rc0", "f_rc1",
                               "f_rc2_reserved", "f_rc3", "f_rc4", "f_rc5",
                               "f_mon_rc3_reserved", "f_w_rc2", "f_w_rc3")):
        body.fail(label, 0xE1 + i)

    # Every fault (read or write) is CFXREG; return to cause_ip + 4 so the
    # body proceeds with the next check.
    handler.expect([P.cfx2rd(HMON, 4, 4, 10)], 1 << 2, "h_cause")
    handler.e(P.cfx2rd(HMON, 4, 3, 10), P.add_si(10, 4),
              P.cfx2rc(HMON, 5, 3, 10), *P.load_rd(10, 1 << 2),
              P.escape(HMON, 0), P.jump_rel(0))
    handler.fail("h_cause", 0xE9)

    return P.build_rom(body.resolve(), handlers={HANDLER_OFF: handler.resolve()})


CASES = {
    "trap": _trap_case,
    "sync_fault": _sync_fault_case,
    "async": _async_case,
    "ro": _ro_case,
}


def run_gem5(rom: bytes, work: Path, gem5: Path, config: Path, timeout: int):
    work.mkdir(parents=True, exist_ok=True)
    romp = work / "rom.bin"
    romp.write_bytes(rom)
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
    proc = subprocess.Popen(cmd, cwd=str(_REPO), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, start_new_session=True)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        # The shim spawns gem5 as a grandchild; kill the whole session so a
        # hung guest cannot leave a writer behind.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        stdout, stderr = proc.communicate()
        return None, "TIMEOUT"
    log = (stdout or "") + (stderr or "")
    if proc.returncode < 0:
        return None, "signal %d\n%s" % (-proc.returncode, log)
    return proc.returncode & 0xFF, log


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gem5", default=str(GEM5_DEFAULT))
    ap.add_argument("--gem5-config", default=str(GEM5_CONFIG_DEFAULT))
    ap.add_argument("--work-dir", default=str(WORK_DEFAULT))
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--case", default="", help="comma-separated subset")
    args = ap.parse_args()

    gem5 = Path(args.gem5)
    config = Path(args.gem5_config)
    for path, what in ((gem5, "gem5.opt"), (config, "fs.py"), (SHIM, "shim")):
        if not path.is_file():
            print("[FAIL] missing %s: %s" % (what, path))
            return 2

    names = [n.strip() for n in args.case.split(",") if n.strip()] or list(CASES)
    for name in names:
        if name not in CASES:
            print("[FAIL] unknown case %r" % name)
            return 2

    failures = 0
    for name in names:
        rom = CASES[name]()
        rc, log = run_gem5(rom, Path(args.work_dir) / name, gem5, config,
                           args.timeout)
        ok = rc == 0
        if not ok:
            failures += 1
        print("[%s] %-12s rc=%s%s"
              % ("PASS" if ok else "FAIL", name, rc,
                 "" if ok else " | " + (log or "")[-500:].replace("\n", " | ")))
    print("SUMMARY cases=%d failures=%d" % (len(names), failures))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
