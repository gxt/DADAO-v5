#!/usr/bin/env python3
"""Min-ROM probe for m23-qemu-001: QEMU cfx_blk (cfxha 33) block device.

Spec sources (expectations derived from the documents, never from the QEMU
implementation):

  * spec/DADAO-12-SEE-主管系统运行环境.md §4.12 (cfx_blk):
      cg8  INFO geometry  (exist / sector size / total sectors lo+hi / flags /
                           max transfer; all RO, refreshed by INFO)
      cg15 LBA lo+hi, count, DMA lo+hi (56-bit PA, 8-byte aligned), cmd
           (opcode[2:0] + START bit7, self-clearing), status
           (BUSY RO / DONE W1C / ERROR W1C), err_code (RO, clear on ERROR W1C)
      cg16 irq mask/pending/ack (bit0 = command completion)
      INFO/READ/WRITE/FLUSH; one command at a time; BUSY ignores cg15 writes.
  * .tao/contracts/contract-see.md (Tiny/Vast cfx implementation scope,
    CFXREG for an unimplemented cfx, ILLI for trap to an unimplemented cfx).
  * spec/Kaiwu-测试机运行环境.md §3/§4.4 (Tiny: cfx register access => CFXREG,
    trap/escape to an unimplemented cfx => ILLI; reserved cfxha => ILLI).

Observation channel: self-checking guest; the semihosting SYS_EXIT code is
the result (0x00 = pass).  Vast cases run the shared power -> hmon identity
PTW prelude (node_probe_prelude.py) and the body in hmon; the block backend
is a raw image supplied through `-drive if=none,format=raw,id=blk0`, selected
by `-machine kaiwu-vast,blk-drive=blk0`.  A `-kernel` blob carries two copies
of the expected data at known PAs so the guest can byte-compare DMA results
against data that never went through cfx_blk.

Usage:
  min_rom_probe_m23qemu001.py                 # run all cases
  min_rom_probe_m23qemu001.py --only NAME
  min_rom_probe_m23qemu001.py --list
  min_rom_probe_m23qemu001.py --qemu PATH

Exit code: 0 iff every requested case passed.
"""

import argparse
import os
import struct
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))
sys.path.insert(0, os.path.join(_REPO, "tools", "testcases", "lib"))
sys.path.insert(0, _HERE)

os.environ.setdefault("DADAO_TEST_PROFILE", "vast")
import node_probe_prelude as _p  # noqa: E402
import machine_profile as _mp  # noqa: E402

# The shared prelude is Vast-only; the Tiny case needs the Tiny exit slot.
TINY_EXIT_BLOCK = _mp.load("tiny").exit_block
SEMIHOST_TAG = 0x3FF00
ADP_STOPPED_APPLICATION_EXIT = 0x20026


def tiny_exit_seq(code):
    """Semihosting SYS_EXIT using the Tiny profile's EXIT_BLOCK."""
    return ([_p.jump_rel(1)]
            + _p.load_rb(16, TINY_EXIT_BLOCK)
            + _p.load_rd(8, ADP_STOPPED_APPLICATION_EXIT)
            + [_p.st_o(8, 16, 0)]
            + _p.load_rd(9, code) + [_p.st_o(9, 16, 8)]
            + _p.load_rd(16, 0x18) + [_p.trap(3, SEMIHOST_TAG)])

WORKDIR = "/tmp/opencode/m23-qemu-001/probe"
DEFAULT_QEMU = os.path.join(_REPO, ".work/build/qemu/qemu-system-dadao")
TIMEOUT = 30

# ── backend image / host-side oracle data ────────────────────────────────
SECTOR = 512
TOTAL_SECTORS = 64
IMG_PA = 0x0030_0000          # guest copy of image sector 0 (via -kernel blob)
PAT_PA = 0x0031_0000          # guest copy of the write pattern
READ_PA = 0x0020_0000         # READ target
READ2_PA = 0x0022_0000        # write-then-read target
KERNEL_BASE = 0x0010_0000     # Vast raw -kernel base


def pattern_sector(sec):
    return bytes(((sec * 29 + j * 7 + 3) & 0xFF) for j in range(SECTOR))


def pattern_write():
    return bytes(((j * 11 + 0xA5) & 0xFF) for j in range(SECTOR))


def build_image():
    return b"".join(pattern_sector(i) for i in range(TOTAL_SECTORS))


def build_kernel_blob():
    blob = bytearray(0x212000)
    off = IMG_PA - KERNEL_BASE
    blob[off:off + SECTOR] = pattern_sector(0)
    off = PAT_PA - KERNEL_BASE
    blob[off:off + SECTOR] = pattern_write()
    return bytes(blob)


# cfx_blk constants (DADAO-12 §4.12)
BLK = 33
STATUS_BUSY = 1
STATUS_DONE = 2
STATUS_ERROR = 4
OP_INFO, OP_READ, OP_WRITE, OP_FLUSH = 0, 1, 2, 3
ERR_BAD_CMD = 1 << 0
ERR_BAD_COUNT = 1 << 1
ERR_LBA_RANGE = 1 << 2
ERR_DMA_ALIGN = 1 << 3
ERR_PA_RANGE = 1 << 4
ERR_PA_FAULT = 1 << 5
ERR_NO_MEDIA = 1 << 10
CAUSE_CFXREG = 1 << 2
CAUSE_CFXESC = 1 << 3
CAUSE_ILLI = 1 << 8

MASK64 = (1 << 64) - 1

# Body-relative handler slots.
HANDLER_OFF = 0x2000            # async / cfx33 trap handler
HANDLER2_OFF = 0x2400           # hmon sync-fault handler 


# ---------------------------------------------------------------------------
# Tiny label assembler (branches are IP-relative; jump_rel is IP-relative)
# ---------------------------------------------------------------------------

class Asm:
    def __init__(self):
        self.words = []
        self.labels = {}
        self.fixups = []

    def emit(self, *ws):
        self.words.extend(ws)

    def mark(self, name):
        if name in self.labels:
            raise ValueError("duplicate label %r" % name)
        self.labels[name] = len(self.words)

    def br(self, kind, rd_a, rd_b, label):
        self.fixups.append((len(self.words), kind, rd_a, rd_b, label))
        self.words.append(0)

    def jump(self, label):
        self.fixups.append((len(self.words), "jump", 0, 0, label))
        self.words.append(0)

    def resolve(self):
        for idx, kind, rd_a, rd_b, label in self.fixups:
            if label not in self.labels:
                raise ValueError("undefined label %r" % label)
            off = self.labels[label] - idx
            if kind == "eq":
                self.words[idx] = _p.br_eq(rd_a, rd_b, off)
            elif kind == "ne":
                self.words[idx] = _p.br_ne(rd_a, rd_b, off)
            elif kind == "nz":
                self.words[idx] = _p.br_nz(rd_a, off)
            elif kind == "z":
                self.words[idx] = _p.br_z(rd_a, off)
            elif kind == "nn":
                self.words[idx] = _p.br_nn(rd_a, off)
            elif kind == "jump":
                self.words[idx] = _p.jump_rel(off)
            else:
                raise ValueError("bad branch kind %r" % kind)
        return self.words


def load_rd(a, rd, val):
    a.emit(*_p.load_rd(rd, val & MASK64))


def load_rb(a, rb, val):
    a.emit(*_p.load_rb(rb, val & MASK64))


def cfx_rd(a, ha, cg, rc, rd):
    a.emit(_p.cfx2rd(ha, cg, rc, rd))


def cfx_wr(a, ha, cg, rc, rd):
    a.emit(_p.cfx2rc(ha, cg, rc, rd))


def eq_const(a, rd, val, fail):
    load_rd(a, 21, val)
    a.br("ne", rd, 21, fail)


def bit_is(a, rd, mask, fail):
    """Fatal if (rd & mask) == 0.  `rd` is preserved (result goes to rd22)."""
    load_rd(a, 21, mask)
    a.emit(_p.and_o(22, rd, 21))
    a.br("z", 22, 0, fail)


def bit_is_not(a, rd, mask, fail):
    """Fatal if (rd & mask) != 0.  `rd` is preserved (result goes to rd22)."""
    load_rd(a, 21, mask)
    a.emit(_p.and_o(22, rd, 21))
    a.br("nz", 22, 0, fail)


def finish_pass(a, exit_seq=_p.exit_seq):
    a.emit(*exit_seq(0x00))


def finish_fail(a, code=0x41, exit_seq=_p.exit_seq):
    a.emit(*exit_seq(code))


def fail_tail(a, fail, code=0x41, exit_seq=_p.exit_seq):
    a.mark(fail)
    finish_fail(a, code, exit_seq)


# ---------------------------------------------------------------------------
# Guest helpers
# ---------------------------------------------------------------------------

def enter_blk(a):
    """Allow hmon (3) and hart (15) to reach cfx_blk, then clear stale state.

    The prelude body runs in hmon; cfx_blk's reset masks allow only hmon, but
    the async handler runs in cfx_hart (15), so open the register axis for
    hart as well.  cg3 is the hypv row.
    """
    mask = MASK64 & ~((1 << 3) | (1 << 15))
    load_rd(a, 20, mask)
    for rc in (0, 1, 2, 3):
        cfx_wr(a, BLK, 3, rc, 20)


def clear_status_ack(a):
    load_rd(a, 20, STATUS_DONE | STATUS_ERROR)
    cfx_wr(a, BLK, 15, 6, 20)          # W1C DONE|ERROR (clears err_code)
    load_rd(a, 20, 1)
    cfx_wr(a, BLK, 16, 18, 20)         # ack completion pending


def issue(a, op, lba, count, pa):
    load_rd(a, 20, lba & 0xFFFFFFFF)
    cfx_wr(a, BLK, 15, 0, 20)
    load_rd(a, 20, (lba >> 32) & 0xFFFFFFFF)
    cfx_wr(a, BLK, 15, 1, 20)
    load_rd(a, 20, count)
    cfx_wr(a, BLK, 15, 2, 20)
    load_rd(a, 20, pa & 0xFFFFFFFF)
    cfx_wr(a, BLK, 15, 3, 20)
    load_rd(a, 20, (pa >> 32) & 0xFFFFFF)
    cfx_wr(a, BLK, 15, 4, 20)
    load_rd(a, 20, op | 0x80)          # opcode | START
    cfx_wr(a, BLK, 15, 5, 20)


def wait_not_busy_v2(a, label):
    """Poll status until BUSY=0 (label unique per call site)."""
    a.mark(label + "_poll")
    cfx_rd(a, BLK, 15, 6, 20)
    load_rd(a, 21, STATUS_BUSY)
    a.emit(_p.and_o(20, 20, 21))
    a.br("nz", 20, 0, label + "_poll")
    a.mark(label + "_done")


def compare_512(a, pa_a, pa_b, fail):
    load_rb(a, 2, pa_a)
    load_rb(a, 3, pa_b)
    load_rd(a, 4, SECTOR // 8)
    a.mark("cmp")
    a.emit(_p.ld_o(20, 2, 0))
    a.emit(_p.ld_o(21, 3, 0))
    a.br("ne", 20, 21, fail)
    a.emit(_p.add_si_rb(2, 8))
    a.emit(_p.add_si_rb(3, 8))
    a.emit(_p.add_si(4, -1))
    a.br("nz", 4, 0, "cmp")


def check_done(a, fail):
    cfx_rd(a, BLK, 15, 6, 20)
    bit_is_not(a, 20, STATUS_BUSY, fail)
    bit_is_not(a, 20, STATUS_ERROR, fail)
    bit_is(a, 20, STATUS_DONE, fail)


def do_info(a):
    clear_status_ack(a)
    issue(a, OP_INFO, 0, 0, 0)
    wait_not_busy_v2(a, "info")
    check_done(a, "fail")


def build_vast(body, handler=None, code=0x41, extra_handlers=None):
    """Body at RESET_PC+0x1000; optional handlers at body-relative offsets."""
    fail_tail(body, "fail", code)
    handlers = dict(extra_handlers or {})
    if handler is not None:
        handlers[HANDLER_OFF] = handler.resolve()
    rom = _p.build_rom(body.resolve(), handlers=handlers or None)
    return rom


CASES = []


def case(name, desc, machine="vast", blob=False, drive=True):
    def deco(fn):
        CASES.append((name, desc, machine, blob, drive, fn))
        return fn
    return deco


# ---------------------------------------------------------------------------
# Vast cases
# ---------------------------------------------------------------------------

@case("info", "exists/INFO geometry (sector size, total, flags, max transfer)")
def _info():
    a = Asm()
    enter_blk(a)
    cfx_rd(a, BLK, 8, 0, 20)
    eq_const(a, 20, 1, "fail")                 # exist = 1
    do_info(a)
    cfx_rd(a, BLK, 8, 1, 20)
    eq_const(a, 20, SECTOR, "fail")            # sector size
    cfx_rd(a, BLK, 8, 2, 20)
    eq_const(a, 20, TOTAL_SECTORS, "fail")     # total low
    cfx_rd(a, BLK, 8, 3, 20)
    eq_const(a, 20, 0, "fail")                 # total high
    cfx_rd(a, BLK, 8, 4, 20)
    eq_const(a, 20, 0, "fail")                 # writable raw, fixed medium
    cfx_rd(a, BLK, 8, 5, 20)
    eq_const(a, 20, 4096, "fail")              # backend limit capped
    finish_pass(a)
    return build_vast(a)


@case("read_matches", "READ sector 0 into PA and byte-compare with -kernel copy",
      blob=True)
def _read_matches():
    a = Asm()
    enter_blk(a)
    do_info(a)
    clear_status_ack(a)
    issue(a, OP_READ, 0, 1, READ_PA)
    wait_not_busy_v2(a, "rd")
    check_done(a, "fail")
    compare_512(a, READ_PA, IMG_PA, "fail")
    finish_pass(a)
    return build_vast(a)


@case("write_then_read", "WRITE -> READ back -> FLUSH (byte compare + host image)",
      blob=True)
def _write_then_read():
    a = Asm()
    enter_blk(a)
    do_info(a)
    clear_status_ack(a)
    issue(a, OP_WRITE, 9, 1, PAT_PA)
    wait_not_busy_v2(a, "wr")
    check_done(a, "fail")
    clear_status_ack(a)
    issue(a, OP_READ, 9, 1, READ2_PA)
    wait_not_busy_v2(a, "rd")
    check_done(a, "fail")
    compare_512(a, READ2_PA, PAT_PA, "fail")
    clear_status_ack(a)
    issue(a, OP_FLUSH, 0, 0, 0)
    wait_not_busy_v2(a, "fl")
    check_done(a, "fail")
    finish_pass(a)
    return build_vast(a)


@case("busy_ignores_writes", "BUSY=1 ignores cg15 writes (START, params, W1C)",
      blob=True)
def _busy_ignores_writes():
    a = Asm()
    enter_blk(a)
    do_info(a)
    clear_status_ack(a)
    issue(a, OP_READ, 0, 1, READ_PA)
    # Immediately rewrite every cg15 field plus START and DONE|ERROR W1C.
    load_rd(a, 20, 7)
    cfx_wr(a, BLK, 15, 2, 20)          # count = 7
    load_rd(a, 20, 0x63)
    cfx_wr(a, BLK, 15, 0, 20)          # lba = 0x63
    load_rd(a, 20, 0xBAD0)
    cfx_wr(a, BLK, 15, 3, 20)          # dma = 0xBAD0
    load_rd(a, 20, OP_WRITE | 0x80)
    cfx_wr(a, BLK, 15, 5, 20)          # a second START must be ignored
    load_rd(a, 20, STATUS_DONE | STATUS_ERROR)
    cfx_wr(a, BLK, 15, 6, 20)          # W1C must be ignored
    # BUSY must still be set and the ignored writes must not have landed.
    cfx_rd(a, BLK, 15, 6, 20)
    bit_is(a, 20, STATUS_BUSY, "fail")
    bit_is_not(a, 20, STATUS_DONE, "fail")
    cfx_rd(a, BLK, 15, 2, 20)
    eq_const(a, 20, 1, "fail")         # count still 1
    cfx_rd(a, BLK, 15, 0, 20)
    eq_const(a, 20, 0, "fail")         # lba still 0
    cfx_rd(a, BLK, 15, 3, 20)
    eq_const(a, 20, READ_PA & 0xFFFFFFFF, "fail")   # dma still READ_PA
    wait_not_busy_v2(a, "busy")
    check_done(a, "fail")
    finish_pass(a)
    return build_vast(a)


@case("err_request", "START-time BAD_CMD/BAD_COUNT/LBA_RANGE/DMA_ALIGN/PA_RANGE/PA_FAULT")
def _err_request():
    a = Asm()
    enter_blk(a)
    do_info(a)

    def sub(name, op, lba, count, pa, err):
        clear_status_ack(a)
        issue(a, op, lba, count, pa)
        cfx_rd(a, BLK, 15, 6, 20)
        bit_is_not(a, 20, STATUS_BUSY, "fail")     # never started
        bit_is_not(a, 20, STATUS_DONE, "fail")
        bit_is(a, 20, STATUS_ERROR, "fail")
        cfx_rd(a, BLK, 15, 7, 20)
        eq_const(a, 20, err, "fail")
        # W1C ERROR clears ERROR and err_code; pending stays until ack.
        load_rd(a, 20, STATUS_ERROR)
        cfx_wr(a, BLK, 15, 6, 20)
        cfx_rd(a, BLK, 15, 7, 20)
        eq_const(a, 20, 0, "fail")
        cfx_rd(a, BLK, 15, 6, 20)
        eq_const(a, 20, 0, "fail")
        cfx_rd(a, BLK, 16, 17, 20)
        eq_const(a, 20, 1, "fail")
        load_rd(a, 20, 1)
        cfx_wr(a, BLK, 16, 18, 20)                  # ack
        cfx_rd(a, BLK, 16, 17, 20)
        eq_const(a, 20, 0, "fail")

    sub("bad_cmd", 7, 0, 0, 0, ERR_BAD_CMD)
    sub("bad_count", OP_READ, 0, 0, READ_PA, ERR_BAD_COUNT)
    sub("lba_range", OP_READ, TOTAL_SECTORS - 1, 2, READ_PA, ERR_LBA_RANGE)
    sub("dma_align", OP_READ, 0, 1, READ_PA + 1, ERR_DMA_ALIGN)
    sub("pa_range", OP_READ, 0, 1, (1 << 56) - 8, ERR_PA_RANGE)
    sub("pa_fault", OP_READ, 0, 1, 0x40000000, ERR_PA_FAULT)
    finish_pass(a)
    return build_vast(a)


@case("no_backend", "no blk-drive: exist=0, INFO total=0/removable, READ=LBA_RANGE",
      drive=False)
def _no_backend():
    a = Asm()
    enter_blk(a)
    cfx_rd(a, BLK, 8, 0, 20)
    eq_const(a, 20, 0, "fail")                  # exist = 0
    do_info(a)                                  # INFO still completes
    cfx_rd(a, BLK, 8, 2, 20)
    eq_const(a, 20, 0, "fail")                  # total = 0
    cfx_rd(a, BLK, 8, 4, 20)
    eq_const(a, 20, 2, "fail")                  # removable, no medium
    clear_status_ack(a)
    issue(a, OP_READ, 0, 1, READ_PA)
    cfx_rd(a, BLK, 15, 6, 20)
    bit_is_not(a, 20, STATUS_BUSY, "fail")
    bit_is(a, 20, STATUS_ERROR, "fail")
    cfx_rd(a, BLK, 15, 7, 20)
    # DADAO-12 §4.12 judgement order: the request segment is checked before
    # NO_MEDIA, and total_sectors = 0 makes LBA 0 + count 1 out of range.
    eq_const(a, 20, ERR_LBA_RANGE, "fail")
    finish_pass(a)
    return build_vast(a)


def _async_handler():
    h = Asm()
    cfx_rd(h, 15, 15, 4, 20)                    # cfx_hart src_frame
    load_rd(h, 21, 1 << BLK)
    h.emit(_p.and_o(20, 20, 21))
    h.br("z", 20, 0, "wrong")
    load_rd(h, 20, 1)
    cfx_wr(h, BLK, 16, 18, 20)                  # ack BLK pending
    load_rd(h, 31, 1)                           # marker: correct entry
    h.emit(_p.escape(15, 0))
    h.mark("wrong")
    load_rd(h, 31, 2)
    h.emit(_p.escape(15, 0))
    return h


@case("irq_mask_and_entry", "cg16 mask blocks delivery; unmasked completes via cfx_hart")
def _irq_mask_and_entry():
    a = Asm()
    enter_blk(a)
    do_info(a)
    handler_addr = _p.ROM_BASE + HANDLER_OFF
    # cfx_hart cg15 rc14 = hypv (entry mode), rc15 = handler in ROM.
    load_rd(a, 20, 3)
    cfx_wr(a, 15, 15, 14, 20)
    load_rd(a, 20, handler_addr)
    cfx_wr(a, 15, 15, 15, 20)
    # Open the hmon monitor's async source mask and the BLK sub-event mask.
    load_rd(a, 20, 0)
    cfx_wr(a, 3, 15, 2, 20)                     # cfx_hmon async_intr_mask
    clear_status_ack(a)

    # Phase A: cfx_blk cg16 rc16 = 1 (masked) -> no entry, pending stays.
    load_rd(a, 20, 1)
    cfx_wr(a, BLK, 16, 16, 20)
    load_rd(a, 31, 0)
    clear_status_ack(a)
    issue(a, OP_INFO, 0, 0, 0)
    wait_not_busy_v2(a, "ma")
    check_done(a, "fail")
    load_rd(a, 4, 200000)
    a.mark("quiet")
    a.emit(_p.add_si(4, -1))
    a.br("nz", 4, 0, "quiet")
    eq_const(a, 31, 0, "fail")                  # no async entry
    cfx_rd(a, BLK, 16, 17, 20)
    eq_const(a, 20, 1, "fail")                  # pending still set
    load_rd(a, 20, 1)
    cfx_wr(a, BLK, 16, 18, 20)                  # ack
    cfx_rd(a, BLK, 16, 17, 20)
    eq_const(a, 20, 0, "fail")

    # Phase B: unmask -> completion enters cfx_hart and acks in the handler.
    load_rd(a, 20, 0)
    cfx_wr(a, BLK, 16, 16, 20)
    load_rd(a, 31, 0)
    clear_status_ack(a)
    issue(a, OP_INFO, 0, 0, 0)
    load_rd(a, 4, 200000)
    a.mark("spin")
    a.br("nz", 31, 0, "entered")
    a.emit(_p.add_si(4, -1))
    a.br("nz", 4, 0, "spin")
    a.br("z", 31, 0, "fail")                    # timeout: no async entry
    a.mark("entered")
    eq_const(a, 31, 1, "fail")                  # handler saw src bit 33
    finish_pass(a)
    return build_vast(a, _async_handler())


@case("vast_escape_vector",
      "Vast: trap 33 enters cfx33 vector + escape 33 returns; escape cfx1 => CFXESC",
      machine="vast")
def _vast_escape_vector():
    a = Asm()
    # cfx33 hypv vector -> the trap handler in ROM (reachable from hmon:
    # cfx33's default cfxtrap mask allows hmon).
    load_rd(a, 20, _p.ROM_BASE + HANDLER_OFF)
    cfx_wr(a, 33, 3, 15, 20)
    # hmon hypv vector -> the sync-fault handler (for the later escape cfx1).
    load_rd(a, 20, _p.ROM_BASE + HANDLER2_OFF)
    cfx_wr(a, 3, 3, 15, 20)

    # trap cfx33 must enter the cfx33 vector (not ILLI / CFXREG).
    load_rd(a, 31, 0)
    a.emit(_p.trap(33, 0))
    eq_const(a, 31, 0x33, "fail")

    # Vast keeps DADAO-12 §5.4: escape to an unimplemented cfx => CFXESC.
    load_rd(a, 30, 0)
    a.emit(_p.escape(1, 0))
    eq_const(a, 30, CAUSE_CFXESC, "fail")
    finish_pass(a)

    trap_h = Asm()
    cfx_rd(trap_h, 33, 4, 3, 20)                # cfx33 trap cause_ip
    trap_h.emit(_p.add_si(20, 4))
    cfx_wr(trap_h, 33, 5, 3, 20)                # return after the trap
    load_rd(trap_h, 31, 0x33)                   # marker: cfx33 vector ran
    trap_h.emit(_p.escape(33, 0))

    fault_h = Asm()
    cfx_rd(fault_h, 3, 4, 4, 30)                # CFXESC cause id
    cfx_rd(fault_h, 3, 4, 3, 20)                # cause_ip
    fault_h.emit(_p.add_si(20, 4))
    cfx_wr(fault_h, 3, 5, 3, 20)                # return after the escape
    fault_h.emit(_p.escape(3, 0))

    return build_vast(a, extra_handlers={
        HANDLER_OFF: trap_h.resolve(),
        HANDLER2_OFF: fault_h.resolve(),
    })


# ---------------------------------------------------------------------------
# Tiny case: cfx33 exists nowhere in the profile
# ---------------------------------------------------------------------------

TINY_HANDLER_OFF = 0x1000


@case("tiny_no_cfx33",
      "Tiny: cfx33 r/w => CFXREG, trap/escape 33 => ILLI, reserved 34 => ILLI",
      machine="tiny")
def _tiny_no_cfx33():
    a = Asm()
    # power (cfx63/hypv): install the hmon vector, then run the checks.
    hmon_handler = _p.RESET_PC + TINY_HANDLER_OFF
    # cfx3 hypv vector = our handler in ROM (allowed from power: cfx3 masks
    # keep hmon/power).
    load_rd(a, 20, hmon_handler)
    cfx_wr(a, 3, 3, 15, 20)

    # 1. cfx33 register read/write => CFXREG (allocated, not implemented)
    load_rd(a, 30, 0)
    cfx_rd(a, 33, 8, 0, 20)
    eq_const(a, 30, CAUSE_CFXREG, "fail")
    load_rd(a, 30, 0)
    cfx_wr(a, 33, 8, 0, 20)
    eq_const(a, 30, CAUSE_CFXREG, "fail")
    # 2. trap and escape cfx33 => ILLI (spec/Kaiwu §3/§4.4 Tiny convention)
    load_rd(a, 30, 0)
    a.emit(_p.trap(33, 0))
    eq_const(a, 30, CAUSE_ILLI, "fail")
    load_rd(a, 30, 0)
    a.emit(_p.escape(33, 0))
    eq_const(a, 30, CAUSE_ILLI, "fail")
    # 3. reserved 34: all four instruction classes still ILLI
    for emit in (lambda: cfx_rd(a, 34, 8, 0, 20),
                 lambda: cfx_wr(a, 34, 8, 0, 20),
                 lambda: a.emit(_p.trap(34, 0)),
                 lambda: a.emit(_p.escape(34, 0))):
        load_rd(a, 30, 0)
        emit()
        eq_const(a, 30, CAUSE_ILLI, "fail")
    finish_pass(a, tiny_exit_seq)

    h = Asm()
    cfx_rd(h, 3, 4, 4, 30)                      # cause_id
    cfx_rd(h, 3, 4, 3, 20)                      # cause_ip
    h.emit(_p.add_si(20, 4))
    cfx_wr(h, 3, 5, 3, 20)                      # escape_ip = cause_ip + 4
    h.emit(_p.escape(3, 0))

    fail_tail(a, "fail", 0x51, tiny_exit_seq)
    words = a.resolve()
    handler = h.resolve()
    # place handler at HANDLER_OFF words? offsets below are bytes
    total = bytearray(b"".join(struct.pack(">I", w & 0xFFFFFFFF)
                               for w in words))
    target = TINY_HANDLER_OFF
    if len(total) > target:
        raise ValueError("tiny body overlaps handler")
    total += b"\x00" * (target - len(total))
    total += b"".join(struct.pack(">I", w & 0xFFFFFFFF) for w in handler)
    if len(total) > 0x2000:
        raise ValueError("tiny probe does not fit in the 8 KiB BootROM")
    return bytes(total) + b"\x00" * (0x2000 - len(total))


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def run_case(item, qemu, workdir):
    name, desc, machine, need_blob, need_drive, fn = item
    rom = fn()
    os.makedirs(workdir, exist_ok=True)
    rp = os.path.join(workdir, "rom.bin")
    with open(rp, "wb") as f:
        f.write(rom)
    cmd = [qemu, "-nographic", "-semihosting-config",
           "enable=on,target=native"]
    if machine == "vast":
        mach = "kaiwu-vast,bootrom-image=%s" % rp
        if need_drive:
            mach += ",blk-drive=blk0"
        cmd += ["-machine", mach]
        if need_blob:
            kp = os.path.join(workdir, "kernel.bin")
            with open(kp, "wb") as f:
                f.write(build_kernel_blob())
            cmd += ["-kernel", kp]
        if need_drive:
            img = os.path.join(workdir, "disk.img")
            with open(img, "wb") as f:
                f.write(build_image())
            cmd += ["-drive", "if=none,file=%s,format=raw,id=blk0" % img]
    else:
        cmd += ["-machine", "kaiwu-tiny", "-bios", rp,
                "-kernel", os.path.join(workdir, "tiny_kernel.bin")]
        with open(os.path.join(workdir, "tiny_kernel.bin"), "wb") as f:
            f.write(b"\x00" * 16)
    try:
        res = subprocess.run(cmd, capture_output=True, text=True,
                             timeout=TIMEOUT)
        rc = res.returncode & 0xFF
        err = res.stderr.strip()
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT", None
    if name == "write_then_read" and rc == 0:
        with open(os.path.join(workdir, "disk.img"), "rb") as f:
            img = f.read()
        if img[9 * SECTOR:10 * SECTOR] != pattern_write():
            return False, "host image sector 9 mismatch", rc
        if img[0:SECTOR] != pattern_sector(0):
            return False, "host image sector 0 changed", rc
    if rc != 0:
        return False, "exit=0x%02x stderr=%s" % (rc, err[-300:]), rc
    return True, "ok", rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--qemu", default=DEFAULT_QEMU)
    args = ap.parse_args()

    if args.list:
        for name, desc, machine, _, _, _ in CASES:
            print("%-22s [%s] %s" % (name, machine, desc))
        return 0

    if not os.path.isfile(args.qemu):
        print("[FAIL] QEMU binary not found: %s" % args.qemu)
        return 2

    selected = [c for c in CASES if args.only is None or c[0] == args.only]
    if not selected:
        print("[FAIL] no case named %r" % args.only)
        return 1

    bad = 0
    for item in selected:
        wd = os.path.join(WORKDIR, item[0])
        ok, msg, rc = run_case(item, args.qemu, wd)
        print("%s %s: %s" % ("[PASS]" if ok else "[FAIL]", item[0], msg))
        if not ok:
            bad += 1
    print("m23-qemu-001 probe: %d/%d passed" %
          (len(selected) - bad, len(selected)))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
