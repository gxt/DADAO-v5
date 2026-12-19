#!/usr/bin/env python3
"""QEMU probe: an access outside an 8 KiB core SRAM must raise CFXMEM even
after a neighbouring address in the same 64 KiB page was accessed.

DADAO-12「核内地址空间」/ spec/Kaiwu「核内地址空间划分（测试机约定）」: cfx_hart
(cfxha 15) owns an 8 KiB internal SRAM at `(15 << 42) | 0x3ff_0000_0000`
(ptw/cache/hart/pmem/uart/time/power are 8 KiB; umon/smon/hmon are 64 KiB).
An address inside the cfx window but outside that SRAM is a core-internal
illegal access => CFXMEM (DADAO-12「异常进入与异常退出」), with cause_info = the
accessed address.  The host translation must not serve +0x2000 from a 64 KiB
TLB fill triggered by an earlier access to +0.

Cases:
  cold_ld / cold_st : first access is the out-of-range +0x2000 load/store.
  warm_ld / warm_st : +0 is stored/loaded first (fills the page), then the
                      out-of-range +0x2000 load/store must still fault.
  inrange_rw        : the whole 8 KiB (first and last 8-byte words) stays
                      accessible with no exception.

Observation is in-guest (semihosting SYS_EXIT: 0x00 = pass, non-zero =
assertion ordinal); expectations come from the spec, never from QEMU.

Usage:
  check_sram_oob.py [--only NAME] [--qemu PATH] [--work-dir DIR]
  check_sram_oob.py --list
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
CFX_HART = 15
SRAM_BASE = (CFX_HART << 42) | 0x3FF_0000_0000
SRAM_SIZE = 8 * 1024
OOB_OFF = SRAM_SIZE
OOB_ADDR = SRAM_BASE + OOB_OFF
INRANGE_LAST = SRAM_BASE + SRAM_SIZE - 8

CAUSE_CFXMEM = 1 << 1
EXCP_VECTOR_RC = 15
HANDLER_OFF = 0x1000
ROM_BASE = P.ROM_BASE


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


def check_eq(a, rd, val, code, fails):
    label = "fail_%02x" % code
    a.emit(*P.load_rd(21, val & MASK64))
    a.br("ne", rd, 21, label)
    fails.append((code, label))


def install_handler_vector(a, addr):
    a.emit(*P.load_rd(20, addr))
    a.emit(P.cfx2rc(3, 3, EXCP_VECTOR_RC, 20))


def handler(resume_addr):
    h = Asm()
    h.emit(P.add_si(14, 1))
    h.emit(*P.load_rd(15, 1))
    h.emit(P.cfx2rd(3, 4, 4, 10))       # excp_cause_id
    h.emit(P.cfx2rd(3, 4, 5, 11))       # excp_cause_info
    h.emit(P.cfx2rd(3, 4, 3, 12))       # excp_cause_ip
    h.emit(*P.load_rd(20, resume_addr))
    h.emit(P.cfx2rc(3, 5, 3, 20))
    h.emit(P.escape(3, 0))
    return h.resolve()


def handler_fail():
    h = Asm()
    h.emit(*P.exit_seq(0x7F))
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
    a.emit(*P.load_rd(17, 0x55))

    if kind == "inrange_rw":
        a.emit(*P.load_rb(3, SRAM_BASE))
        a.emit(P.st_o(17, 3, 0))
        a.emit(P.ld_o(5, 3, 0))
        check_eq(a, 5, 0x55, 0x41, fails)
        a.emit(*P.load_rb(3, INRANGE_LAST))
        a.emit(*P.load_rd(17, 0xAA))
        a.emit(P.st_o(17, 3, 0))
        a.emit(P.ld_o(5, 3, 0))
        check_eq(a, 5, 0xAA, 0x42, fails)
        check_eq(a, 14, 0, 0x43, fails)
        finish(a, fails)
        return P.build_rom(a.resolve(),
                           handlers={HANDLER_OFF: handler_fail()})

    # cold_* skips the in-range access; warm_* touches +0 first so a 64 KiB
    # TLB fill would already be installed when the out-of-range access runs.
    if kind.startswith("warm_"):
        a.emit(*P.load_rb(3, SRAM_BASE))
        a.emit(P.st_o(17, 3, 0))
        a.emit(P.ld_o(5, 3, 0))
        check_eq(a, 5, 0x55, 0x50, fails)
        check_eq(a, 14, 0, 0x51, fails)

    op = kind.rsplit("_", 1)[1]
    a.emit(*P.load_rb(3, OOB_ADDR))
    a.emit(*P.load_rd(17, 0x66))
    fault_ip = ROM_BASE + 4 * len(a.w)
    a.emit(P.ld_o(5, 3, 0) if op == "ld" else P.st_o(17, 3, 0))

    check_eq(a, 14, 1, 0x41, fails)
    check_eq(a, 10, CAUSE_CFXMEM, 0x42, fails)
    check_eq(a, 11, OOB_ADDR, 0x43, fails)
    check_eq(a, 12, fault_ip, 0x44, fails)
    check_eq(a, 15, 1, 0x45, fails)

    finish(a, fails)
    return P.build_rom(a.resolve(),
                       handlers={HANDLER_OFF: handler(fault_ip + 4)})


CASES = [
    ("cold_ld", "first access +0x2000 load -> CFXMEM", "cold_ld"),
    ("cold_st", "first access +0x2000 store -> CFXMEM", "cold_st"),
    ("warm_ld", "+0 then +0x2000 load -> CFXMEM", "warm_ld"),
    ("warm_st", "+0 then +0x2000 store -> CFXMEM", "warm_st"),
    ("inrange_rw", "8 KiB SRAM first/last word accessible", "inrange_rw"),
]


def run_case(name, qemu, workdir):
    for n, _desc, kind in CASES:
        if n != name:
            continue
        rom = build_case(kind)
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
        P.TMP_ROOT, "qemu_sram_oob"))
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
