#!/usr/bin/env python3
"""QEMU probe: ret is a precise exception and writes rd only after the pop.

DADAO-12「异常进入与异常退出」 and SimRISC-00/contract-isa「压栈 / 弹栈流程（RegRAS / MemRAS）」: a synchronous exception
from `ret` leaves the instruction unfinished -- the rdHA destination is not
written, the RAS/MemRAS state stays as before the ret, and cause_ip is the ret
instruction.  A normal `ret rdHA, imms18` still writes the sign-extended
immediate and jumps to the popped return address.

Cases:
  normal         : call pushes the return address, ret rd5, 42 writes rd5 and
                   returns to the caller.
  rasuf_d1       : ret with RACNT=1 but top count field 0 raises RASUF; rd5 and
                   logical ra63 keep their pre-ret values.
  memras_ptw     : ret with RACNT=0 and MRPTR in an unmapped VA range faults
                   in the MemRAS load (PTWFAULT, MISSDGP); rd5 and ra0 keep
                   their pre-ret values.

Observation is in-guest (semihosting SYS_EXIT: 0x00 = pass, non-zero =
assertion ordinal); expectations come from the spec, never from QEMU.

Usage:
  check_ret_precise.py [--only NAME] [--qemu PATH] [--work-dir DIR]
  check_ret_precise.py --list
Exit code: 0 iff every requested case passed.
"""

import argparse
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(_HERE))))
for _sub in (("tdd", "tools", "lib"), ("tdd", "tools", "arch")):
    _p = os.path.join(_REPO, *_sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("DADAO_TEST_PROFILE", "vast")
import node_probe_prelude as P  # noqa: E402

MASK64 = (1 << 64) - 1
ROM_BASE = P.ROM_BASE
HANDLER_OFF = 0x1000
EXCP_VECTOR_RC = 15
CAUSE_PTWFAULT = 1 << 15
CAUSE_RASUF = 1 << 11
DETAIL_MISSDGP = 1 << 4
VA_UNMAPPED = 0x6000_0000        # L1 index 3, not mapped by the prelude


def enc_orri(op, ha, hb, hc, hd):
    return ((op << 24) | (ha << 18) | (hb << 12) | (hc << 6) | hd) & 0xFFFFFFFF


def rd2ra(ra, rd, count=1):
    return enc_orri(0x40, 0x2D, ra, rd, count & 0x3F)


def ra2rd(rd, ra, count=1):
    return enc_orri(0x40, 0x2E, rd, ra, count & 0x3F)


def call_rel(imm24):
    return (0x74 << 24) | (imm24 & 0xFFFFFF)


def ret_riii(rd, imm18):
    return (0x76 << 24) | (rd << 18) | (imm18 & 0x3FFFF)


class Asm:
    def __init__(self):
        self.w = []
        self.labels = {}
        self.fix = []

    def emit(self, *ws):
        self.w.extend(ws)

    def mark(self, name):
        self.labels[name] = len(self.w)

    def call(self, label):
        self.fix.append((len(self.w), "call", label))
        self.w.append(0)

    def br(self, kind, rd_a, rd_b, label):
        self.fix.append((len(self.w), kind, label, rd_a, rd_b))
        self.w.append(0)

    def resolve(self):
        for item in self.fix:
            idx, kind = item[0], item[1]
            if kind == "call":
                self.w[idx] = call_rel(self.labels[item[2]] - idx)
            else:
                off = self.labels[item[2]] - idx
                if kind == "ne":
                    self.w[idx] = P.br_ne(item[3], item[4], off)
                elif kind == "eq":
                    self.w[idx] = P.br_eq(item[3], item[4], off)
                else:
                    raise ValueError(kind)
        return self.w


def check_eq(a, rd, val, code, fails):
    label = "fail_%02x" % code
    a.emit(*P.load_rd(21, val & MASK64))
    a.br("ne", rd, 21, label)
    fails.append((code, label))


def install_handler_vector(a, addr):
    a.emit(*P.load_rd(20, addr))
    a.emit(P.cfx2rc(3, 3, EXCP_VECTOR_RC, 20))


def handler(resume_addr, ra_index):
    h = Asm()
    h.emit(P.add_si(14, 1))
    h.emit(*P.load_rd(15, 1))
    h.emit(P.cfx2rd(3, 4, 4, 10))       # excp_cause_id
    h.emit(P.cfx2rd(3, 4, 5, 11))       # excp_cause_info
    h.emit(P.cfx2rd(3, 4, 3, 12))       # excp_cause_ip
    h.emit(P.cfx2rd(4, 8, 4, 13))       # cfx_ptw cg8 rc4 detail
    h.emit(ra2rd(16, ra_index, 1))      # observed logical RA slot
    h.emit(*P.load_rd(20, resume_addr))
    h.emit(P.cfx2rc(3, 5, 3, 20))
    h.emit(P.escape(3, 0))
    return h.resolve()


def finish(a, fails):
    a.emit(*P.exit_seq(0))
    for code, label in fails:
        a.mark(label)
        a.emit(*P.exit_seq(code))


def build_normal():
    a = Asm()
    fails = []
    for r in range(10, 17):
        a.emit(*P.load_rd(r, 0))
    a.call("target")
    check_eq(a, 5, 42, 0x51, fails)
    check_eq(a, 14, 0, 0x52, fails)
    finish(a, fails)
    a.mark("target")
    a.emit(ret_riii(5, 42))
    return P.build_rom(a.resolve())


def build_rasuf_d1():
    a = Asm()
    fails = []
    for r in range(10, 17):
        a.emit(*P.load_rd(r, 0))
    install_handler_vector(a, ROM_BASE + HANDLER_OFF)
    RA_MARKER = 0x1234_5678_9ABC & 0xFFFFFFFFFFFF
    TARGET_MARKER = 0x1122_3344
    # RACNT=1, ra63 count field 0 -> D1 RASUF; MRPTR=0.
    a.emit(*P.load_rd(18, RA_MARKER))
    a.emit(rd2ra(63, 18))
    a.emit(*P.load_rd(18, 1 << 48))
    a.emit(rd2ra(0, 18))
    a.emit(*P.load_rd(5, TARGET_MARKER))
    fault_ip = ROM_BASE + 4 * len(a.w)
    a.emit(ret_riii(5, 0x55))
    resume_addr = fault_ip + 4

    check_eq(a, 14, 1, 0x61, fails)
    check_eq(a, 10, CAUSE_RASUF, 0x62, fails)
    check_eq(a, 12, fault_ip, 0x63, fails)
    check_eq(a, 5, TARGET_MARKER, 0x64, fails)       # rd not written
    check_eq(a, 16, RA_MARKER, 0x65, fails)          # ra63 unchanged
    finish(a, fails)
    return P.build_rom(a.resolve(),
                       handlers={HANDLER_OFF: handler(resume_addr, 63)})


def build_memras_ptw():
    a = Asm()
    fails = []
    for r in range(10, 17):
        a.emit(*P.load_rd(r, 0))
    install_handler_vector(a, ROM_BASE + HANDLER_OFF)
    TARGET_MARKER = 0x5566_7788
    # RACNT=0, MRPTR -> unmapped VA.
    a.emit(*P.load_rd(18, (0 << 48) | VA_UNMAPPED))
    a.emit(rd2ra(0, 18))
    a.emit(*P.load_rd(5, TARGET_MARKER))
    fault_ip = ROM_BASE + 4 * len(a.w)
    a.emit(ret_riii(5, 0x66))
    resume_addr = fault_ip + 4

    check_eq(a, 14, 1, 0x71, fails)
    check_eq(a, 10, CAUSE_PTWFAULT, 0x72, fails)
    check_eq(a, 13, DETAIL_MISSDGP, 0x73, fails)
    check_eq(a, 11, VA_UNMAPPED, 0x74, fails)
    check_eq(a, 12, fault_ip, 0x75, fails)
    check_eq(a, 5, TARGET_MARKER, 0x76, fails)
    check_eq(a, 16, VA_UNMAPPED, 0x77, fails)
    finish(a, fails)
    return P.build_rom(a.resolve(),
                       handlers={HANDLER_OFF: handler(resume_addr, 0)})


CASES = [
    ("normal", "ret rd5, 42 writes rd5 and returns", build_normal),
    ("rasuf_d1", "RASUF ret leaves rd and ra63 untouched", build_rasuf_d1),
    ("memras_ptw", "MemRAS load fault leaves rd and ra0 untouched",
     build_memras_ptw),
]


def run_case(name, qemu, workdir):
    for n, _desc, fn in CASES:
        if n != name:
            continue
        rom = fn()
        rc, log = P.run(rom, workdir=os.path.join(workdir, n), qemu=qemu,
                        timeout=20, dump=False)
        if rc is None:
            return False, "host-side limit: %s" % log
        if rc == 0:
            return True, "ok"
        return False, "guest exit 0x%02x (expected 0x00)" % rc
    raise SystemExit("unknown case %r" % name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--qemu", default=None)
    ap.add_argument("--work-dir", default=os.path.join(
        P.TMP_ROOT, "qemu_ret_precise"))
    args = ap.parse_args()
    qemu = args.qemu or P.default_qemu()

    if args.list:
        for n, desc, _ in CASES:
            print("%-10s %s" % (n, desc))
        return 0

    names = [args.only] if args.only else [n for n, _, _ in CASES]
    failed = 0
    for name in names:
        ok, detail = run_case(name, qemu, args.work_dir)
        print("[%s] %s: %s" % ("PASS" if ok else "FAIL", name, detail))
        if not ok:
            failed += 1
    print("%d/%d passed" % (len(names) - failed, len(names)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
