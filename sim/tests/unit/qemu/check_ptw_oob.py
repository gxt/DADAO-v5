#!/usr/bin/env python3
"""QEMU probe: a page-table page outside physical memory raises PTWFAULT+PTWACCERR.

DADAO-12「虚实地址转换」/「cg4 - 同步异常现场寄存器」/「cfx_ptw - page table walker」 and contract-tlb (TLB-16/TLB-32/TLB-33/TLB-34): a PTE
physical read/write failure is the synchronous cause PTWFAULT (1<<15) with
cfx_ptw cg8 rc4 detail PTWACCERR (1<<15), CFXMEM/CFXPERM = 0, cause_info = the
PTE physical address, entering the current run-mode monitor.  The simulator
must not abort the process when the walk reads a PTE outside pmem.

Cases:
  l2_outside : L1 entry points its L2 table outside RAM -> PTWACCERR,
               cause_info = the L2 PTE physical address.
  l1_outside : PTBR itself points outside RAM -> PTWACCERR, cause_info = the
               L1 PTE physical address.

Observation is in-guest (semihosting SYS_EXIT: 0x00 = pass, non-zero =
assertion ordinal); expectations come from the spec, never from QEMU.

Usage:
  check_ptw_oob.py [--only NAME] [--qemu PATH] [--work-dir DIR]
  check_ptw_oob.py --list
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
VA_PAGE = 0x4000_0000              # L1 index 2, outside the prelude identity map
L1_IDX = 2
BAD_PA = 0x8000_0000               # 2 GiB: outside the Vast 1 GiB PA RAM
PT_L1 = P.PT_PA
ROM_BASE = P.ROM_BASE

PTE_P = 1 << 0
PPN_MASK = 0x00FF_FFFF_FFFF_0000
HSJU_ALL = 0xF

CAUSE_PTWFAULT = 1 << 15
DETAIL_PTWACCERR = 1 << 15
EXCP_VECTOR_RC = 15
HANDLER_OFF = 0x1000


def pte_table(pa):
    return (HSJU_ALL << 60) | (pa & PPN_MASK) | PTE_P


class Asm:
    def __init__(self):
        self.w = []
        self.labels = {}
        self.fix = []

    def emit(self, *ws):
        self.w.extend(ws)

    def mark(self, name):
        self.labels[name] = len(self.w)

    def br(self, kind, rd_a, rd_b, label):
        self.fix.append((len(self.w), kind, rd_a, rd_b, label))
        self.w.append(0)

    def resolve(self):
        for idx, kind, rd_a, rd_b, label in self.fix:
            off = self.labels[label] - idx
            if kind == "ne":
                self.w[idx] = P.br_ne(rd_a, rd_b, off)
            elif kind == "eq":
                self.w[idx] = P.br_eq(rd_a, rd_b, off)
            else:
                raise ValueError(kind)
        return self.w


def store64(a, pa, val, rb=3, rd=17):
    a.emit(*P.load_rb(rb, pa))
    a.emit(*P.load_rd(rd, val & MASK64))
    a.emit(P.st_o(rd, rb, 0))


def check_eq(a, rd, val, code, fails):
    label = "fail_%02x" % code
    a.emit(*P.load_rd(21, val & MASK64))
    a.br("ne", rd, 21, label)
    fails.append((code, label))


def install_handler_vector(a, addr):
    a.emit(*P.load_rd(20, addr))
    a.emit(P.cfx2rc(3, 3, EXCP_VECTOR_RC, 20))


def handler(resume_addr, restore_ptbr=False):
    h = Asm()
    h.emit(P.add_si(14, 1))
    h.emit(*P.load_rd(15, 1))
    h.emit(P.cfx2rd(3, 4, 4, 10))       # excp_cause_id
    h.emit(P.cfx2rd(3, 4, 5, 11))       # excp_cause_info
    h.emit(P.cfx2rd(3, 4, 3, 12))       # excp_cause_ip
    h.emit(P.cfx2rd(4, 8, 4, 13))       # cfx_ptw cg8 rc4 detail
    if restore_ptbr:
        h.emit(*P.load_rd(20, PT_L1))
        h.emit(P.cfx2rc(4, 9, 0, 20))   # PTBR back to the mapped table
    h.emit(*P.load_rd(20, resume_addr))
    h.emit(P.cfx2rc(3, 5, 3, 20))
    h.emit(P.escape(3, 0))
    return h.resolve()


def finish(a, fails):
    a.emit(*P.exit_seq(0))
    for code, label in fails:
        a.mark(label)
        a.emit(*P.exit_seq(code))


def build_case(kind):
    a = Asm()
    fails = []
    for r in (10, 11, 12, 13, 14, 15):
        a.emit(*P.load_rd(r, 0))
    install_handler_vector(a, ROM_BASE + HANDLER_OFF)

    if kind == "l2_outside":
        # L1 entry 2 is a table pointer whose L2 PA is outside RAM.
        store64(a, PT_L1 + L1_IDX * 8, pte_table(BAD_PA))
        expected_info = BAD_PA + (((VA_PAGE >> 16) & 0x1FFF) << 3)
        restore = False
    else:
        # PTBR itself points outside RAM, so the L1 PTE read fails.
        a.emit(*P.load_rd(20, BAD_PA))
        a.emit(P.cfx2rc(4, 9, 0, 20))
        expected_info = BAD_PA + (((VA_PAGE >> 29) & 0x1FFF) << 3)
        restore = True

    a.emit(*P.load_rb(3, VA_PAGE))
    fault_ip = ROM_BASE + 4 * len(a.w)
    a.emit(P.ld_o(5, 3, 0))
    resume_addr = fault_ip + 4

    check_eq(a, 14, 1, 0x41, fails)
    check_eq(a, 10, CAUSE_PTWFAULT, 0x42, fails)
    check_eq(a, 13, DETAIL_PTWACCERR, 0x43, fails)
    check_eq(a, 11, expected_info, 0x44, fails)
    check_eq(a, 12, fault_ip, 0x45, fails)
    check_eq(a, 15, 1, 0x46, fails)

    finish(a, fails)
    return P.build_rom(a.resolve(),
                       handlers={HANDLER_OFF: handler(resume_addr, restore)})


CASES = [
    ("l2_outside", "L2 PTE outside pmem -> PTWFAULT + PTWACCERR",
     lambda: build_case("l2_outside")),
    ("l1_outside", "PTBR outside pmem -> PTWFAULT + PTWACCERR",
     lambda: build_case("l1_outside")),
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
        P.TMP_ROOT, "qemu_ptw_oob"))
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
