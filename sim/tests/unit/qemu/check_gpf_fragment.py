#!/usr/bin/env python3
"""QEMU probe: a missing 8 KiB GPF fragment must not be masked by the 64 KiB
translation cache (DADAO-12「普通页的地址转换」/「一级页表条目格式」).

A normal page is 64 KiB and carries GPF[15:8] (one present bit per 8 KiB
fragment, selected by VA[15:13]).  The guest TLB entry keeps the whole page's
GPF byte and checks the selected fragment on every hit, so an access to a
missing fragment must raise `PTWFAULT` + `cfx_ptw cg8 rc4` `MISSDGPF` (data) /
`MISSIGPF` (fetch) with `cause_info` = the accessed VA.  A host translation
granularity larger than 8 KiB would serve the missing fragment out of a cached
translation filled by a present neighbour fragment.

Cases:
  data  : load a present fragment, then load a missing fragment in the same
          64 KiB page twice; each missing access must fault with
          `MISSDGPF`, `cause_info` = VA, `cause_ip` = the load instruction;
          the present fragment stays accessible afterwards.
  fetch : fetch from a present fragment, then fetch a missing fragment in the
          same 64 KiB page; the fetch must fault with `MISSIGPF`,
          `cause_info`/`cause_ip` = the missing VA.

Observation is in-guest (semihosting SYS_EXIT: 0x00 = pass, non-zero =
assertion ordinal); expectations come from the spec, never from QEMU.

Usage:
  check_gpf_fragment.py [--only NAME] [--qemu PATH] [--work-dir DIR]
  check_gpf_fragment.py --list
Exit code: 0 iff every requested case passed.
"""

import argparse
import os
import struct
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

# Page-table geometry (DADAO-12): L1 entry 2 maps VA 1 GiB .. 1.5 GiB, kept
# outside the prelude's identity superpages (L1 0/1 cover the 1 GiB RAM).
VA_PAGE = 0x4000_0000
L1_IDX = 2
L2_PA = 0x3FE0_0000
DATA_PA = 0x3F00_0000
PT_L1 = P.PT_PA
ROM_BASE = P.ROM_BASE

FRAG_SHIFT = 13
FRAG_PRESENT = 1 << 1          # only fragment 1 is present (bit 9 = GPF[1])
VA_FRAG1 = VA_PAGE + (1 << FRAG_SHIFT) + 0x40
VA_FRAG0 = VA_PAGE + 0x40
VA_FRAG1_CODE = VA_PAGE + (1 << FRAG_SHIFT)
VA_FRAG0_CODE = VA_PAGE + 0x100

MAGIC1 = 0x1122_3344_5566_7788
MAGIC0 = 0xDEAD_BEEF_CAFE_0000

PTE_P = 1 << 0
PTE_SP = 1 << 1
PTE_D = 1 << 2
PTE_A = 1 << 3
PTE_G = 1 << 4
PTE_X = 1 << 5
PTE_W = 1 << 6
PTE_R = 1 << 7
PPN_MASK = 0x00FF_FFFF_FFFF_0000
HSJU_ALL = 0xF

CAUSE_PTWFAULT = 1 << 15
MISSIGPF = 1 << 2
MISSDGPF = 1 << 6
EXCP_VECTOR_RC = 15
HANDLER_OFF = 0x1000           # body-relative handler slot
HANDLER2_OFF = 0x1400


def pte_leaf(pa, frags):
    return ((HSJU_ALL << 60) | (pa & PPN_MASK) | ((frags & 0xFF) << 8)
            | PTE_R | PTE_W | PTE_X | PTE_A | PTE_D | PTE_P)


def pte_table(pa):
    return (HSJU_ALL << 60) | (pa & PPN_MASK) | PTE_P


def jump_rrii(rb, rd, off):
    """jump {rbha}, {rdhb}, imms12: PC = rb[rb] + rd[rd] + (imms12 << 2)."""
    imm = off & 0xFFF
    return (0x71 << 24) | (rb << 18) | (rd << 12) | (imm << 0)


class Asm:
    """Word builder with self-relative branch/jump fixups."""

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
            if kind == "eq":
                self.w[idx] = P.br_eq(rd_a, rd_b, off)
            elif kind == "ne":
                self.w[idx] = P.br_ne(rd_a, rd_b, off)
            elif kind == "nz":
                self.w[idx] = P.br_nz(rd_a, off)
            elif kind == "z":
                self.w[idx] = P.br_z(rd_a, off)
            else:
                raise ValueError(kind)
        return self.w


def store64(a, pa, val, rb=3, rd=17):
    a.emit(*P.load_rb(rb, pa))
    a.emit(*P.load_rd(rd, val & MASK64))
    a.emit(P.st_o(rd, rb, 0))


def store_words(a, pa, words, rb=3, rd=17, rb2=4):
    data = P.words_to_bytes(words)
    for off in range(0, len(data), 8):
        chunk = data[off:off + 8].ljust(8, b"\x00")
        store64(a, pa + off, int.from_bytes(chunk, "big"), rb=rb, rd=rd)
    return rb2


def check_eq(a, rd, val, code, fails):
    """Branch to the per-assertion fail exit when rd != val."""
    label = "fail_%02x" % code
    a.emit(*P.load_rd(21, val & MASK64))
    a.br("ne", rd, 21, label)
    fails.append((code, label))


def install_page(a):
    store64(a, L2_PA, pte_leaf(DATA_PA, FRAG_PRESENT))
    store64(a, PT_L1 + L1_IDX * 8, pte_table(L2_PA))


def install_handler_vector(a, addr):
    a.emit(*P.load_rd(20, addr))
    a.emit(P.cfx2rc(3, 3, EXCP_VECTOR_RC, 20))


def data_handler():
    h = Asm()
    h.emit(P.add_si(14, 1))
    h.emit(*P.load_rd(15, 1))
    h.emit(P.cfx2rd(3, 4, 4, 10))       # excp_cause_id
    h.emit(P.cfx2rd(3, 4, 5, 11))       # excp_cause_info
    h.emit(P.cfx2rd(3, 4, 3, 12))       # excp_cause_ip
    h.emit(P.cfx2rd(4, 8, 4, 13))       # cfx_ptw cg8 rc4 detail
    h.emit(P.cfx2rd(3, 4, 3, 20))
    h.emit(P.add_si(20, 4))
    h.emit(P.cfx2rc(3, 5, 3, 20))
    h.emit(P.escape(3, 0))
    return h.resolve()


def fetch_handler(resume_addr):
    h = Asm()
    h.emit(P.add_si(14, 1))
    h.emit(*P.load_rd(15, 1))
    h.emit(P.cfx2rd(3, 4, 4, 10))
    h.emit(P.cfx2rd(3, 4, 5, 11))
    h.emit(P.cfx2rd(3, 4, 3, 12))
    h.emit(P.cfx2rd(4, 8, 4, 13))
    h.emit(*P.load_rd(20, resume_addr))
    h.emit(P.cfx2rc(3, 5, 3, 20))
    h.emit(P.escape(3, 0))
    return h.resolve()


def finish(a, fails):
    a.emit(*P.exit_seq(0))
    for code, label in fails:
        a.mark(label)
        a.emit(*P.exit_seq(code))


def build_data_case():
    a = Asm()
    fails = []
    for r in (10, 11, 12, 13, 14, 15):
        a.emit(*P.load_rd(r, 0))
    install_handler_vector(a, ROM_BASE + HANDLER_OFF)
    install_page(a)
    store64(a, DATA_PA + (1 << FRAG_SHIFT) + 0x40, MAGIC1)
    store64(a, DATA_PA + 0x40, MAGIC0)

    # Present fragment: fills the DADAO TLB entry for the whole 64 KiB page.
    a.emit(*P.load_rb(3, VA_FRAG1))
    a.emit(P.ld_o(5, 3, 0))
    check_eq(a, 5, MAGIC1, 0x41, fails)
    check_eq(a, 15, 0, 0x42, fails)

    # Missing fragment in the same page: must fault, not reuse the 64 KiB fill.
    a.emit(*P.load_rb(3, VA_FRAG0))
    fault_ip1 = ROM_BASE + 4 * len(a.w)
    a.emit(P.ld_o(5, 3, 0))
    check_eq(a, 15, 1, 0x43, fails)
    check_eq(a, 14, 1, 0x44, fails)
    check_eq(a, 10, CAUSE_PTWFAULT, 0x45, fails)
    check_eq(a, 11, VA_FRAG0, 0x46, fails)
    check_eq(a, 12, fault_ip1, 0x47, fails)
    check_eq(a, 13, MISSDGPF, 0x48, fails)

    # A second missing-fragment access must fault again.
    a.emit(*P.load_rd(15, 0))
    fault_ip2 = ROM_BASE + 4 * len(a.w)
    a.emit(P.ld_o(5, 3, 0))
    check_eq(a, 15, 1, 0x49, fails)
    check_eq(a, 14, 2, 0x4A, fails)
    check_eq(a, 12, fault_ip2, 0x4B, fails)

    # The present fragment remains usable after the faults.
    a.emit(*P.load_rb(3, VA_FRAG1))
    a.emit(P.ld_o(6, 3, 0))
    check_eq(a, 6, MAGIC1, 0x4C, fails)

    finish(a, fails)
    return P.build_rom(a.resolve(),
                       handlers={HANDLER_OFF: data_handler()})


def build_fetch_case():
    a = Asm()
    fails = []
    for r in (10, 11, 12, 13, 14, 15):
        a.emit(*P.load_rd(r, 0))
    install_handler_vector(a, ROM_BASE + HANDLER_OFF)
    install_page(a)

    # Missing-fragment page content: if a stale 64 KiB translation lets the
    # fetch through, this stub reports a fail exit.
    store_words(a, DATA_PA + 0x100, P.exit_seq(0x66))
    # Present-fragment stub: jump into the missing fragment.
    frag1_stub = (P.load_rb(3, VA_FRAG0_CODE)
                  + P.load_rd(5, 0)
                  + [jump_rrii(3, 5, 0)])
    store_words(a, DATA_PA + (1 << FRAG_SHIFT), frag1_stub)

    # Fetch the present fragment, which fills the page's TLB entry, then let
    # the stub jump to the missing fragment.
    a.emit(*P.load_rb(3, VA_FRAG1_CODE))
    a.emit(*P.load_rd(5, 0))
    a.emit(jump_rrii(3, 5, 0))
    resume_addr = ROM_BASE + 4 * len(a.w)

    check_eq(a, 15, 1, 0x51, fails)
    check_eq(a, 14, 1, 0x52, fails)
    check_eq(a, 10, CAUSE_PTWFAULT, 0x53, fails)
    check_eq(a, 11, VA_FRAG0_CODE, 0x54, fails)
    check_eq(a, 12, VA_FRAG0_CODE, 0x55, fails)
    check_eq(a, 13, MISSIGPF, 0x56, fails)

    finish(a, fails)
    return P.build_rom(a.resolve(),
                       handlers={HANDLER_OFF: fetch_handler(resume_addr)})


CASES = [
    ("data", "missing 8 KiB fragment load after 64 KiB fill -> MISSDGPF",
     build_data_case),
    ("fetch", "missing 8 KiB fragment fetch after 64 KiB fill -> MISSIGPF",
     build_fetch_case),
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
        P.TMP_ROOT, "qemu_gpf_fragment"))
    args = ap.parse_args()
    qemu = args.qemu or P.default_qemu()

    if args.list:
        for n, desc, _ in CASES:
            print("%-8s %s" % (n, desc))
        return 0

    names = [args.only] if args.only else [n for n, _, _ in CASES]
    failed = 0
    for n in names:
        ok, why = run_case(n, qemu, args.work_dir)
        print("%s %-8s %s" % ("PASS" if ok else "FAIL", n, why))
        if not ok:
            failed += 1
    print("%d/%d passed" % (len(names) - failed, len(names)))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
