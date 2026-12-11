#!/usr/bin/env python3
"""Shared Vast L3 probe prelude (TESTCASES-093t) — one implementation for
the 13 `ARCH_CFX_PROBES` and `min_rom_probe_046t`.

Loading model (task book, spec/Kaiwu + DADAO-12):

  * one 4 MiB `bootrom-image` (`-machine kaiwu-vast,bootrom-image=...`), **no
    `-kernel`**; the CPU resets in power (cfx63/hypv) at RESET_PC, which is
    image offset `RESET_PC - BOOTROM_BASE` (Vast: 0x3f_0000, the last 64 KiB);
  * power segment (reset_pc + 0): installs `cfx_hmon.hypv.excp_vector =
    RESET_PC + H_OFF` and `trap cfx_hmon, 0`;
  * hmon segment (reset_pc + H_OFF, 0x200): clears the cfx_power
    cfxmem/cfxexe mask for cg0-cg3 (former `bootstrap_stage`), writes four
    identity superpage PTEs (0xC000_0000_0000_FFEF | (i << 29); HSJU=0xC =
    H=1/S=1/U=J=0, D10 bit-identical to
    firmware/vast/hmon_vast.S; L1[3] additionally grants U+J so the
    user/jail probes can write their exception frame and SYS_EXIT block) into
    cfx_pmem SRAM, copies them to
    `PT_PA` with the cfx_pmem DMA, invalidates the TLB, sets PTBR and
    `ptw_enable = 1`, then jumps to the body;
  * body (reset_pc + BODY_OFF, 0x1000): the probe, in hmon (cfx3/hypv).
    Everything the body writes to RAM (exit block, page tables it installs
    itself) therefore needs the prelude's identity map.

Why the body cannot run in power: ADR-0045 D4 keeps cfx_pmem/cfx_ptw/cfx0
default-masked; the same sequence succeeds in hmon (rc=0) and is rejected in
power (monitor CFXMEM) — task book E3/E4.

Exit sequence: the profile `exit_block` (Vast 0x7ffd_0000), not the legacy
0x00ff_f000 window (task book).

A DMA ERROR / missing DONE at start-up is a harness failure: the hmon segment
reports it explicitly and does not continue (task book). Note that with
PTW still off a RAM store cannot complete; the report is therefore built by
the semihosting attempt as well and either way the probe stays red.
"""

import os
import struct
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))

for _sub in (("tools", "testcases", "lib"), ("tools", "infra"),
             ("tests", "shared"), ("tests", "arch")):
    _p = os.path.join(_REPO, *_sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import machine_profile as _machine_profile  # noqa: E402
import paths as _paths  # noqa: E402
import signature  # noqa: E402  (signature 流机制：单一实现)
from common import runlimit  # noqa: E402  (失败形态上限：ISS-522)

PROFILE = _machine_profile.load(os.environ.get("DADAO_TEST_PROFILE") or "vast")
if not PROFILE.get("ptw") or not PROFILE.get("hmon"):
    raise SystemExit(
        "node_probe_prelude: profile %r has no PTW/hmon; the Vast L3 prelude "
        "only supports a profile with monitor + page-table walker "
        "(contracts/machine.yaml)" % PROFILE.name)

# 统一默认 profile（ISS-518）：下游 helper 的缺省是 tiny
# （`machine_profile.load()` 无参；已退役的 `run_qemu_test._selected_profile()` 同），而本
# prelude 只支持带 PTW/hmon 的 profile（Vast）。把解析结果钉进 env，漏设
# `DADAO_TEST_PROFILE` 时不会出现「几何/机器 = Vast、下游选 Tiny」的对称假红；
# 显式设成不支持的 profile 时上面的 SystemExit 已给出具名错误。
os.environ["DADAO_TEST_PROFILE"] = PROFILE.name

# --- machine geometry (single source: contracts/machine.yaml) ---
RAM_BASE = PROFILE.ram_base
RAM_END = PROFILE.ram_end
SP = PROFILE.sp
BOOTROM_BASE = PROFILE.bootrom_base
BOOTROM_SIZE = PROFILE["bootrom_size"]
RESET_PC = PROFILE.reset_pc
EXIT_BLOCK = PROFILE.exit_block
RAM_W2 = (RAM_BASE >> 32) & 0xFFFF
RAM_W1 = (RAM_BASE >> 16) & 0xFFFF
RAM_W0 = RAM_BASE & 0xFFFF
EXIT_W2 = (EXIT_BLOCK >> 32) & 0xFFFF
EXIT_W1 = (EXIT_BLOCK >> 16) & 0xFFFF
EXIT_W0 = EXIT_BLOCK & 0xFFFF

# --- prelude layout / page-table target (task book , D3) ------------------
H_OFF = 0x200            # hmon segment, reset_pc-relative
BODY_OFF = 0x1000        # probe body, reset_pc-relative
ROM_BASE = RESET_PC + BODY_OFF
RESET_IMAGE_OFF = RESET_PC - BOOTROM_BASE
PT_PA = 0x3FF0_0000      # 64 KiB aligned, in RAM, below fault_record/exit
PMEM_BASE = 0x83FF_0000_0000   # spec/Kaiwu (cfxha 32)
PMEM_STAGE = PMEM_BASE + 0x1000

DEFAULT_QEMU = str(_paths.host_toolchain_bin() / "qemu-system-dadao")
QEMU = DEFAULT_QEMU
# Probe scratch root: the persistent, git-ignored test-artifact tree
# (INFRA-146t).  Never under /tmp: an L1 gate flags non-active /tmp/opencode
# directories older than 2 h, while this root is only refreshed by L2/L3.
TMP_ROOT = str(_paths.test_artifacts_dir() / "arch" / "probes")
try:
    # 失败路径短时限（ISS-522）：缺省 10 s，`DADAO_ARCH_TIMEOUT` 放宽。
    TIMEOUT = runlimit.timeout()
except runlimit.RunLimitError as _exc:      # 非法 env：显式失败，不静默回退
    raise SystemExit("node_probe_prelude: %s" % _exc)

# Semihosting SYS_EXIT (ADR-0020 D8): trap immu18[17:8] == 0x3FF.
SEMIHOST_TAG = 0x3FF00
ADP_STOPPED_APPLICATION_EXIT = 0x20026


def default_qemu():
    """Install-root QEMU (task book): every probe uses this default."""
    return DEFAULT_QEMU


# ---------------------------------------------------------------------------
# Encoders (contracts/opcodes.yaml; same layout as the probe drivers)
# ---------------------------------------------------------------------------

def set_zw_rd(rd, wp, imm):
    return (0x4C << 24) | (rd << 18) | (wp << 16) | (imm & 0xFFFF)


def or_w_rd(rd, wp, imm):
    return (0x48 << 24) | (rd << 18) | (wp << 16) | (imm & 0xFFFF)


def set_zw_rb(rb, wp, imm):
    return (0x4E << 24) | (rb << 18) | (wp << 16) | (imm & 0xFFFF)


def or_w_rb(rb, wp, imm):
    return (0x4A << 24) | (rb << 18) | (wp << 16) | (imm & 0xFFFF)


def st_o(rd, rb, off):
    return (0x21 << 24) | (rd << 18) | (rb << 12) | (off & 0xFFF)


def ld_o(rd, rb, off):
    """ld.o: the imm12 field is sign-extended, so offsets stay in [0, 0x7ff]."""
    return (0x20 << 24) | (rd << 18) | (rb << 12) | (off & 0xFFF)


def add_si(rd, imms18):
    return (0x59 << 24) | (rd << 18) | (imms18 & 0x3FFFF)


def add_si_rb(rb, imms18):
    """add.si rb, imms18 (contracts/opcodes.yaml: opc 0x5B, riii/rb)."""
    return (0x5B << 24) | (rb << 18) | (imms18 & 0x3FFFF)


def escape(ha, imms18):
    return (0x7E << 24) | (ha << 18) | (imms18 & 0x3FFFF)


def cfx2rd(ha, cg, rc, rd):
    return (0x7A << 24) | (ha << 18) | (cg << 12) | (rc << 6) | rd


def cfx2rc(ha, cg, rc, rd):
    return (0x7B << 24) | (ha << 18) | (cg << 12) | (rc << 6) | rd


def trap(ha, immu18):
    return (0x7F << 24) | (ha << 18) | (immu18 & 0x3FFFF)


def jump_rel(imms24):
    """jump [rb0, imms24]: Addr = rb0 + (imms24 << 2), rb0 = this IP."""
    return (0x70 << 24) | (imms24 & 0xFFFFFF)


def br_nz(rdha, imms18):
    """br.nz {rdHA}?, [rb0, imms18] (rd bank variant, opcode 0x6b)."""
    return (0x6B << 24) | (rdha << 18) | (imms18 & 0x3FFFF)


def br_z(rdha, imms18):
    """br.z {rdHA}?, [rb0, imms18] (rd bank variant, opcode 0x6a)."""
    return (0x6A << 24) | (rdha << 18) | (imms18 & 0x3FFFF)


def br_nn(rdha, imms18):
    """br.nn {rdHA}?, [rb0, imms18] (rd bank variant, opcode 0x69)."""
    return (0x69 << 24) | (rdha << 18) | (imms18 & 0x3FFFF)


def br_eq(rdha, rdhb, imms12):
    """br.eq {rdha}?, {rdhb}?, [rb0, imms12] (opcode 0x6e)."""
    imm = imms12 & 0xFFF
    hc = (imm >> 6) & 0x3F
    hd = imm & 0x3F
    if imms12 < 0:
        hc |= 0x20
    return (0x6E << 24) | (rdha << 18) | (rdhb << 12) | (hc << 6) | hd


def br_ne(rdha, rdhb, imms12):
    """br.ne {rdha}?, {rdhb}?, [rb0, imms12] (opcode 0x6f)."""
    imm = imms12 & 0xFFF
    hc = (imm >> 6) & 0x3F
    hd = imm & 0x3F
    if imms12 < 0:
        hc |= 0x20
    return (0x6F << 24) | (rdha << 18) | (rdhb << 12) | (hc << 6) | hd


class Seq:
    """Word list with self-relative label fixups (labels are word indexes).

    Probe bodies only need a handful of instructions, so this stays a word
    builder rather than a full assembler.
    """

    def __init__(self):
        self.w = []
        self.lab = {}
        self.fix = []

    def e(self, *ws):
        self.w.extend(ws)

    def mark(self, name):
        if name in self.lab:
            raise ValueError("duplicate label %r" % name)
        self.lab[name] = len(self.w)

    def b(self, kind, rd, label, rdb=0):
        self.fix.append((len(self.w), kind, rd, rdb, label))
        self.w.append(0)

    def resolve(self):
        for idx, kind, rd, rdb, label in self.fix:
            off = self.lab[label] - idx
            if kind == "eq":
                self.w[idx] = br_eq(rd, rdb, off)
            elif kind == "ne":
                self.w[idx] = br_ne(rd, rdb, off)
            elif kind == "nz":
                self.w[idx] = br_nz(rd, off)
            elif kind == "z":
                self.w[idx] = br_z(rd, off)
            elif kind == "nn":
                self.w[idx] = br_nn(rd, off)
            else:
                raise ValueError(kind)
        return self.w


def and_o(rdhb, rdhc, rdhd):
    """and.o rdhb, rdhc, rdhd (contracts/opcodes.yaml: opc 0x40, ha 0x08)."""
    return (0x40 << 24) | (0x08 << 18) | (rdhb << 12) | (rdhc << 6) | rdhd


def swym():
    return 0x47880000


def load_rd(rd, val):
    out = [set_zw_rd(rd, 0, val & 0xFFFF)]
    for wp in (1, 2, 3):
        x = (val >> (16 * wp)) & 0xFFFF
        if x:
            out.append(or_w_rd(rd, wp, x))
    return out


def load_rb(rb, val):
    out = [set_zw_rb(rb, 0, val & 0xFFFF)]
    for wp in (1, 2, 3):
        x = (val >> (16 * wp)) & 0xFFFF
        if x:
            out.append(or_w_rb(rb, wp, x))
    return out


def exit_seq(code):
    """Report `code` through semihosting SYS_EXIT (ABI: `exit_block`).

    The leading no-op `jump [rb0, 1]` ends the current translation block so a
    `-d cpu` dump captures the caller's state before this epilogue (the probe
    drivers use the last dump block as their observation channel).
    """
    return ([jump_rel(1)]
            + load_rb(16, EXIT_BLOCK)
            + load_rd(8, ADP_STOPPED_APPLICATION_EXIT) + [st_o(8, 16, 0)]
            + load_rd(9, code) + [st_o(9, 16, 8)]
            + load_rd(16, 0x18) + [trap(3, SEMIHOST_TAG)])


def words_to_bytes(ws):
    return b"".join(struct.pack(">I", x & 0xFFFFFFFF) for x in ws)


def _pte(i):
    """spec/DADAO-12 + hmon.S: HSJU=0xC (H=1,S=1,U=J=0), PPN=i, SPF=0xFF, flags=0xEF.

    D10 base, bit-identical to firmware/vast/hmon_vast.S, for L1 0-2.
    L1 index 1 covers PA/VA [0x2000_0000, 0x4000_0000), which holds
    FAULT_RECORD (0x3FFC_0000) and EXIT_BLOCK (0x3FFD_0000): the user/jail
    probes must reach their exception frame and SYS_EXIT block, so that one
    superpage also enables U+J (runtime top nibble becomes 0xC|U|J).  Index 0
    stays exactly D10 (0xC); indices 2-3 are outside the 1 GiB PA RAM and stay
    non-present.
    """
    if i >= 2:
        return 0
    return 0xC000_0000_0000_FFEF | (i << 29) | (0x3000_0000_0000_0000 if i == 1 else 0)


# ---------------------------------------------------------------------------
# Prelude segments
# ---------------------------------------------------------------------------

def power_segment(extra=None):
    """cfx63/hypv: install the hmon vector, then trap into hmon.

    Power only performs this hand-off (task book /D1); every PMEM/PTW body
    step runs in hmon.  `extra` is probe-specific power-mode setup: it runs
    after the vector install and before the trap.
    """
    # R3 (DADAO-12 , ADR-0061 R3 D4): the hypv exception vector moved from
    # rc10 to rc15; rc10 is reserved (access => CFXREG).
    ins = load_rd(22, RESET_PC + H_OFF) + [cfx2rc(3, 3, 15, 22)]
    if extra:
        ins += list(extra)
    ins += [trap(3, 0)]
    return ins


def hmon_segment(hmon_extra=None, entry=None):
    """hmon (cfx3/hypv): clear power masks, identity PT via PMEM DMA, PTW on.

    `hmon_extra` are probe-specific hmon-mode setup words (vectors/masks); they
    run last, so the registers they set stay live when the body starts.
    `entry` overrides the hand-off target (byte offset relative to RESET_PC);
    the default `BODY_OFF` is the probe body of `build_rom`.  A caller that
    hosts the body elsewhere (e.g. a shared `tests/arch/common/env-*` entry
    inside the same ROM) passes its own address.
    """
    ins = []
    # 1. former `bootstrap_stage`, narrowed to the fetch axis: cfx_power
    #    cg0-cg3 cfxexe = 0 so the body and its handlers can fetch this ROM in
    #    every run mode (ADR-0045 D2).  cfxmem is left at its reset value: the
    #    probes observe it (integ048t asserts MASK_DEFAULT) and no probe needs
    #    direct ld/st into cfx_power's internal space.
    ins += load_rd(20, 0)
    for cg in (0, 1, 2, 3):
        ins += [cfx2rc(63, cg, 3, 20)]

    # 2. four identity superpage PTEs -> PMEM SRAM staging.
    ins += load_rb(2, PMEM_STAGE)
    for i in range(4):
        ins += load_rd(4, _pte(i)) + [st_o(4, 2, i * 8)]

    # 3. cfx_pmem DMA: PMEM SRAM -> PT_PA, 32 bytes, DIR=0.
    ins += load_rd(9, PMEM_STAGE) + [cfx2rc(32, 15, 0, 9)]
    ins += load_rd(9, PT_PA) + [cfx2rc(32, 15, 1, 9)]
    ins += load_rd(9, 32) + [cfx2rc(32, 15, 2, 9)]
    ins += load_rd(9, 1) + [cfx2rc(32, 15, 3, 9)]

    # 4. poll dma_status.BUSY (bit0) until the transfer completes.
    poll = len(ins)
    ins += [cfx2rd(32, 15, 4, 9)]
    ins += load_rd(10, 1) + [and_o(9, 9, 10)]
    br = len(ins)
    ins += [br_nz(9, 0)]                 # patched: -> poll

    # 5. ERROR (bit2) or no DONE (bit1) => explicit harness failure (guest FAIL 0x60).
    fail_branches = []
    ins += [cfx2rd(32, 15, 4, 10)]
    ins += load_rd(11, 4) + [and_o(11, 10, 11)]
    fail_branches.append(("nz", len(ins)))
    ins += [br_nz(11, 0)]                # patched: -> fail
    ins += load_rd(11, 2) + [and_o(11, 10, 11)]
    fail_branches.append(("z", len(ins)))
    ins += [br_z(11, 0)]                 # patched: -> fail
    ok = len(ins)
    ins += [jump_rel(0)]                 # patched: skip the failure block

    fail = len(ins)
    fail_seq = exit_seq(0x60)
    ins += fail_seq
    ins += [jump_rel(0)]                 # self loop if SYS_EXIT did not exit
    after_fail = len(ins)

    # 6. clear the PMEM staging (32 B), W1C DONE, and **ack the source
    #    pending** (`cfx_pmem cg16 rc18` bit0).  The DMA completion sets the
    #    sticky source pending and only the source ack clears it (ADR-0064 D3;
    #    `dma_status` W1C is a different object).  Without the ack every later
    #    probe starts with `cfx_hart cg15 rc5` bit32 set (`ISS-m20-450`).
    ins += load_rd(20, 0)
    for off in (0, 8, 16, 24):
        ins += [st_o(20, 2, off)]
    ins += load_rd(9, 2) + [cfx2rc(32, 15, 4, 9)]
    ins += load_rd(9, 1) + [cfx2rc(32, 16, 18, 9)]

    # 7. TLB invalidate (all), PTBR = PT_PA, ptw_enable = 1.
    ins += load_rd(9, 2) + [cfx2rc(4, 12, 0, 9)]
    ins += load_rd(9, PT_PA) + [cfx2rc(4, 9, 0, 9)]
    ins += load_rd(9, 1) + [cfx2rc(4, 8, 8, 9)]

    # 8. leave the scratch registers as at reset (the probes read rd5..rd14 as
    #    observation registers, and e.g. integ040t expects "no fault" => rd10=0).
    ins += load_rd(4, 0) + load_rd(9, 0) + load_rd(10, 0) + load_rd(11, 0)
    ins += load_rd(20, 0) + load_rd(22, 0) + load_rb(2, 0)
    # 9. probe-specific hmon setup (vectors/masks), then the body.
    if hmon_extra:
        ins += list(hmon_extra)
    body_jump = len(ins)
    ins += [jump_rel(0)]

    # patch the self-relative branches (rb0 = the branch's own PC)
    ins[br] = br_nz(9, poll - br)
    for kind, idx in fail_branches:
        imm = fail - idx
        ins[idx] = br_nz(11, imm) if kind == "nz" else br_z(11, imm)
    ins[ok] = jump_rel(after_fail - ok)
    ins[fail + len(fail_seq)] = jump_rel(0)           # self loop
    ins[body_jump] = jump_rel((BODY_OFF if entry is None else entry) // 4
                              - H_OFF // 4 - body_jump)
    return ins


def build_rom(prog, handlers=None, words_at=None, hmon_extra=None,
              image_at=None, power_extra=None, entry=None):
    """Return the full 4 MiB bootrom image.

    `prog` is the body at ROM_BASE (RESET_PC + BODY_OFF); `handlers` and
    `words_at` map body-relative byte offsets to word lists (handlers first,
    then extra data; neither may overlap earlier content).  `hmon_extra` runs
    inside the prelude's hmon segment; `power_extra` runs in power before the
    trap into hmon (see `power_segment`).  `entry` (byte offset from RESET_PC)
    overrides the prelude's hand-off address and defaults to `BODY_OFF`; with a
    custom `entry` the caller places the body/handlers itself.
    """
    body = bytearray(words_to_bytes(prog))
    for table in (handlers or {}, words_at or {}):
        for off in sorted(table):
            if off < len(body):
                raise ValueError("offset 0x%x overlaps the body" % off)
            while len(body) < off:
                body += words_to_bytes([swym()])
            body += words_to_bytes(table[off])
    while len(body) < BODY_OFF:
        body += words_to_bytes([swym()])

    prelude_off = H_OFF // 4
    hmon = hmon_segment(hmon_extra, entry)
    power = power_segment(power_extra)
    if len(power) > prelude_off:
        raise ValueError("power segment does not fit before hmon (0x%x words)"
                         % prelude_off)
    if H_OFF + len(hmon) * 4 > BODY_OFF:
        raise ValueError("hmon segment does not fit before the body")

    image = bytearray(BOOTROM_SIZE)
    win = words_to_bytes(power) + words_to_bytes([swym()] * (prelude_off - len(power))) \
        + words_to_bytes(hmon)
    if RESET_IMAGE_OFF + len(win) > BOOTROM_SIZE:
        raise ValueError("prelude does not fit in the bootrom image")
    image[RESET_IMAGE_OFF:RESET_IMAGE_OFF + len(win)] = win
    body_off = RESET_IMAGE_OFF + BODY_OFF
    if body_off + len(body) > BOOTROM_SIZE:
        raise ValueError("body does not fit in the bootrom image")
    image[body_off:body_off + len(body)] = body
    for off in sorted(image_at or {}):
        win = words_to_bytes(image_at[off])
        if off + len(win) > RESET_IMAGE_OFF:
            raise ValueError("image_at 0x%x overlaps the reset window" % off)
        image[off:off + len(win)] = win
    return bytes(image)


# ---------------------------------------------------------------------------
# QEMU runner
# ---------------------------------------------------------------------------

def run(rom, workdir=None, qemu=None, timeout=TIMEOUT, dump=True,
        console_out=None):
    """Run one probe image; returns (exit_code_or_None, cpu_log[, signature]).

    Loading: 4 MiB `bootrom-image`, no `-kernel` (task book /E3); each case
    is its own QEMU process.

    ``dump`` selects the observation channel: ``-d cpu -D <log>`` (register
    dump, the default) or none.  Self-checking cases pass ``dump=False``:
    they report through the semihosting exit code only, and the per-TB dump
    would cost gigabytes while a timing case polls the virtual clock.  There
    is no instruction-clock override: timing cases must stay model-neutral
    and comparable on gem5 (TESTCASES-102t).

    ``console_out`` routes the semihosting console (SYS_WRITEC / SYS_WRITE)
    to a file and returns its bytes as a third item (签名流; m16-testcases-002).
    The capture primitive is `tests/shared/signature.py` — the probes
    do not carry a second stream reader.
    """
    if workdir is None:
        stem = os.path.splitext(os.path.basename(sys.argv[0] or "probe"))[0]
        workdir = os.path.join(TMP_ROOT, stem)
    if qemu is None:
        qemu = QEMU
    os.makedirs(workdir, exist_ok=True)
    rp = os.path.join(workdir, "rom.bin")
    lp = os.path.join(workdir, "cpu.log")
    with open(rp, "wb") as f:
        f.write(rom)
    cmd = [qemu, "-machine",
           "%s,bootrom-image=%s" % (_machine_profile.machine_name(PROFILE), rp),
           "-nographic", "-semihosting-config", "enable=on,target=native"]
    if console_out is not None:
        cmd[-1] += ",chardev=semi"
        cmd += ["-chardev", "file,id=semi,path=%s" % console_out]
    if console_out is not None:
        try:
            os.remove(console_out)
        except OSError:
            pass
    if dump:
        cmd += ["-d", "cpu", "-D", lp]
    res = runlimit.run(cmd, timeout=timeout, dump=(lp if dump else None))
    if console_out is not None:
        blob = b""
        if os.path.isfile(console_out):
            with open(console_out, "rb") as f:
                blob = f.read()
    else:
        blob = res.output
    rc = res.rc
    if res.timed_out or res.dump_capped or res.rss_capped:
        # 失败路径：超时/dump 超上限/RSS 超限 ⇒ 截断 dump 并显式报原因（不是 guest 退出码）。
        runlimit.finish_dump(lp if dump else None, res)
        reason = ("TIMEOUT" if res.timed_out else
                  "DUMP-CAPPED" if res.dump_capped else "RSS-LIMIT")
        return ((None, reason, b"") if console_out is not None
                else (None, reason))
    if rc >= 0:
        rc &= 0xFF
    log = ""
    if dump and os.path.isfile(lp):
        with open(lp, encoding="utf-8", errors="replace") as f:
            log = f.read()
    if console_out is not None:
        return rc, log, blob
    return rc, log
