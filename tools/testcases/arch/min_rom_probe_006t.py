#!/usr/bin/env python3
"""Min ROM probe for QEMU-006t RD Load/Store + MALIGN + jump/br.nz.

Architecture (m20-spec-005 update): the probe is a raw `-kernel` image executed
at the Tiny profile entry under the fixed 8 KiB step5 BootROM
(`bootrom_tiny.bin`).  A one-instruction resume slot points the firmware hmon
handler at this image's report body, which turns the recorded
`cg4 rc4/rc5` (cause_id / cause_info) back into the monitor-segment exit code.

Tests cover:
- SYS_EXIT terminal (store code + trap) → PASS (0x00)
- Legal ld.o from aligned RAM → no crash
- Unaligned ld.o/st.o → MALIGN (0xFC)
- ILLI: rdha=0, immu6=0, rdha+immu6>64
- br.nz rd: taken/not-taken
- stm.o/ldm.o round-trip
- BootROM store → CFXMEM (0xF1), cause_info = the ROM address

Exit codes (ADR-0004 D5.8 / spec/Kaiwu §7.1):
  0x00 = PASS, 0xF1 = CFXMEM (hypv monitor), 0xF8 = ILLI, 0xF9 = UNDI,
  0xFC = MALIGN

Usage: python3 tools/testcases/arch/min_rom_probe_006t.py [--qemu PATH]
"""

import struct
import subprocess
import sys

import os, sys

# TESTCASES-091t: probe geometry from the single profile source
# (contracts/machine.yaml + contracts/exec-envs.yaml); runtime execution stays BLOCKED until
# QEMU-079/080 provide the Tiny/Vast machines.
_MACH_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
if os.path.join(_MACH_REPO, "tools", "testcases", "lib") not in sys.path:
    sys.path.insert(0, os.path.join(_MACH_REPO, "tools", "testcases", "lib"))
import machine_profile as _machine_profile  # noqa: E402
_MACH = _machine_profile.load(os.environ.get("DADAO_TEST_PROFILE") or "tiny")
RAM_BASE = _MACH.ram_base
RAM_END = _MACH.ram_end
SP = _MACH.sp
SP_OFF = SP - RAM_BASE
BOOTROM_BASE = _MACH.bootrom_base
ENTRY = _MACH.entry
EXIT_BLOCK = _MACH.exit_block
HMON_DATA_BASE = _machine_profile.HMON_DATA_BASE
HMON_SLOT_RETURN = 0x18          # 异常返回地址槽（固件/框架契约）
import os
import tempfile

# D6 compliance: resolve probe artifact dir via paths.py
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(_REPO_ROOT, 'tools', 'infra'))
import paths as _paths

def _probe_artifact_dir():
    d = str(_paths.test_artifacts_dir() / 'probes')
    os.makedirs(d, exist_ok=True)
    return d

QEMU = ".work/build/qemu/qemu-system-dadao"

# ── Instruction encoding ──────────────────────────────────────────────

def encode_rrii(op, ha, hb, hc, hd):
    return struct.pack('>I', (op << 24) | (ha << 18) | (hb << 12) | (hc << 6) | hd)

def encode_riii(op, ha, imms18):
    return struct.pack('>I', (op << 24) | (ha << 18) | (imms18 & 0x3FFFF))

def encode_rwii(op, ha, wpN, immu16):
    hi4 = (immu16 >> 12) & 0xF
    mid6 = (immu16 >> 6) & 0x3F
    lo6 = immu16 & 0x3F
    hb = (wpN << 4) | hi4
    return struct.pack('>I', (op << 24) | (ha << 18) | (hb << 12) | (mid6 << 6) | lo6)

def encode_oiii(op, ha, immu18):
    return struct.pack('>I', (op << 24) | (ha << 18) | (immu18 & 0x3FFFF))

def jump_rel(imms24):
    """jump [rb0, imms24]（op=0x70）：目标 = 本指令 IP + imms24*4。"""
    return struct.pack('>I', (0x70 << 24) | (imms24 & 0xFFFFFF))

def trap(ha, immu18):
    """trap cfxha, immu18（op=0x7F）。"""
    return encode_oiii(0x7F, ha, immu18)

# ── Instruction mnemonics ─────────────────────────────────────────────

def set_zw_rd(rd, immu16):
    return encode_rwii(0x4C, rd, 0, immu16)

def set_zw_rb(rb, immu16):
    return encode_rwii(0x4E, rb, 0, immu16)

def or_w_rb(rb, wpN, immu16):
    return encode_rwii(0x4A, rb, wpN, immu16)

def or_w_rd(rd, wpN, immu16):
    return encode_rwii(0x48, rd, wpN, immu16)

def set48_rb(rb, value):
    """48 位常量 → rb：set.zw wp0 + or.w wp1 + or.w wp2（固定 3 条，便于算偏移）。"""
    return [set_zw_rb(rb, value & 0xFFFF),
            or_w_rb(rb, 1, (value >> 16) & 0xFFFF),
            or_w_rb(rb, 2, (value >> 32) & 0xFFFF)]

def set48_rd(rd, value):
    """48 位常量 → rd（固定 3 条，便于算偏移）。"""
    return [set_zw_rd(rd, value & 0xFFFF),
            or_w_rd(rd, 1, (value >> 16) & 0xFFFF),
            or_w_rd(rd, 2, (value >> 32) & 0xFFFF)]

def add_si_rb(rb, imms18):
    return encode_riii(0x5B, rb, imms18 & 0x3FFFF)

def cmp_uo(rdhb, rdhc, rdhd):
    return encode_rrii(0x40, 0x2A, rdhb, rdhc, rdhd)

def div_uo(rdhb, rdhc, rdhd):
    return encode_rrii(0x40, 0x38, rdhb, rdhc, rdhd)

def ld_o(rdha, rbhb, imms12):
    """ld.o rdha, rbhb, imms12 (op=0x20)"""
    imm = imms12 & 0xFFF
    hc = (imm >> 6) & 0x3F
    hd = imm & 0x3F
    if imms12 < 0:
        hc |= 0x20
    return encode_rrii(0x20, rdha, rbhb, hc, hd)

def st_o(rdha, rbhb, imms12):
    """st.o rdha, rbhb, imms12 (op=0x21)"""
    imm = imms12 & 0xFFF
    hc = (imm >> 6) & 0x3F
    hd = imm & 0x3F
    if imms12 < 0:
        hc |= 0x20
    return encode_rrii(0x21, rdha, rbhb, hc, hd)

def ld_ub(rdha, rbhb, imms12):
    """ld.ub rdha, rbhb, imms12 (op=0x10)"""
    imm = imms12 & 0xFFF
    hc = (imm >> 6) & 0x3F
    hd = imm & 0x3F
    if imms12 < 0:
        hc |= 0x20
    return encode_rrii(0x10, rdha, rbhb, hc, hd)

def st_t(rdha, rbhb, imms12):
    """st.t rdha, rbhb, imms12 (op=0x1A)"""
    imm = imms12 & 0xFFF
    hc = (imm >> 6) & 0x3F
    hd = imm & 0x3F
    if imms12 < 0:
        hc |= 0x20
    return encode_rrii(0x1A, rdha, rbhb, hc, hd)

def ldm_o(rdha, rbhb, rdhc, immu6):
    return encode_rrii(0x38, rdha, rbhb, rdhc, immu6)

def stm_o(rdha, rbhb, rdhc, immu6):
    return encode_rrii(0x39, rdha, rbhb, rdhc, immu6)

def stm_b(rdha, rbhb, rdhc, immu6):
    """stm.b rdha, rbhb, rdhc, immu6 (op=0x30)"""
    return encode_rrii(0x30, rdha, rbhb, rdhc, immu6)

def stm_w(rdha, rbhb, rdhc, immu6):
    """stm.w rdha, rbhb, rdhc, immu6 (op=0x31)"""
    return encode_rrii(0x31, rdha, rbhb, rdhc, immu6)

def stm_t(rdha, rbhb, rdhc, immu6):
    """stm.t rdha, rbhb, rdhc, immu6 (op=0x32)"""
    return encode_rrii(0x32, rdha, rbhb, rdhc, immu6)

def jump_rrii(rbha, rdhb, imms12):
    """jump rbha, rdhb, imms12 (op=0x71)"""
    imm = imms12 & 0xFFF
    hc = (imm >> 6) & 0x3F
    hd = imm & 0x3F
    if imms12 < 0:
        hc |= 0x20
    return encode_rrii(0x71, rbha, rdhb, hc, hd)

def br_nz(rdha, imms18):
    """br.nz rdha, imms18 (op=0x6B)"""
    return encode_riii(0x6B, rdha, imms18 & 0x3FFFF)

def br_z(rdha, imms18):
    """br.z rdha, imms18 (op=0x6A)"""
    return encode_riii(0x6A, rdha, imms18 & 0x3FFFF)

def swym():
    return encode_oiii(0x47, 0x22, 0)

def illi_poison():
    """ILLI 毒饵：`fence cfx0, hb=1`（op=0x79, cfxha=0, immu18=0x1000）。

    SBZ 非零（`encode_sbz`）⇒ ILLI，与 cfx 权限/资源域无关，故不随指令增删漂移。
    """
    return encode_oiii(0x79, 0x00, 0x1000)

def trap_sys_exit():
    """trap cfx_umon, 0x3FF00 — semihosting tag (immu18[17:8]==0x3FF (0x3FF00-0x3FFFF))."""
    return encode_oiii(0x7F, 0x00, SEMIHOST_TAG)

# ── Semihosting SYS_EXIT (ADR-0020 D8: exit port removed) ──────────────
# The trampoline sets rb16 = SEMI_BLOCK, writes block[0] = 0x20026 and sets
# rd16 = 0x18 (SYS_EXIT).  Each terminal store writes the exit code into
# block[1] (offset 8) and traps; SYS_EXIT never returns.

SEMI_BLOCK = EXIT_BLOCK       # {reason, code} block inside RAM (16 MiB)
SEMIHOST_TAG = 0x3FF00              # immu18[17:8] == 0x3FF (0x3FF00-0x3FFFF) -> semihosting trap

def semi_exit(code_rd):
    """store code_rd into SEMI_BLOCK[1] then `trap` (SYS_EXIT); +1 insn."""
    return [st_o(code_rd, 16, 8), trap_sys_exit()]

# ── Terminators ───────────────────────────────────────────────────────

# ── Probe builder ─────────────────────────────────────────────────────

def _trampoline():
    """Step5 交接后运行的固定头：栈/基址/退出块（不含任何毒饵）。

    `-kernel` 原始镜像被装在 profile `kernel_base`（Tiny = RAM+0x2000）并直接
    执行，因此这里用 48 位常量装载器重建 rb1/rb2/rb16/rb17（旧版按 16 MiB
    RAM 基址写死的 wyde 拼接在 M19 8 KiB BootROM 几何下已不成立）。T23 的
    ILLI 毒饵已改为镜像内相对跳转（紧随 `jump` 之后），不在此头里。
    """
    ws = []
    ws += set48_rb(1, SP)
    ws += set48_rb(2, RAM_BASE)
    ws += set48_rb(17, RAM_BASE)
    ws += set48_rb(16, EXIT_BLOCK)
    ws += [set_zw_rd(8, 0x0026), or_w_rd(8, 1, 0x0002)]   # 0x20026
    ws += [st_o(8, 16, 0)]
    ws += [set_zw_rd(16, 0x0018)]         # SYS_EXIT 号
    return ws


def _report(expected_info=None):
    """故障报告体：读 hmon 数据页的 cause_id/info，映射成 monitor 段退出码。

    `expected_info` 非空时，仅对 `CFXMEM` 追加 `cause_info` 核对（不匹配 ⇒
    0x7E，与 `contract-see §6.1` 的「CFXMEM = 被访问地址」同口径）。
    返回 (words, patches)：patches = (index, kind, target_index)。
    """
    ws = []
    patches = []
    ws += set48_rb(6, HMON_DATA_BASE)
    ws += [ld_o(10, 6, 0x00)]             # cause_id
    ws += [ld_o(11, 6, 0x10)]             # cause_info
    ws += [set_zw_rd(15, 0x7F)]           # 未知 cause ⇒ guest FAIL
    blocks = [(0x2, CFXMEM_EXIT, expected_info), (0x100, ILLI_EXIT, None),
              (0x200, UNDI_EXIT, None), (0x1000, MALIGN_EXIT, None)]
    for cause, exit_code, info in blocks:
        ws += [set_zw_rd(13, cause)]
        ws += [cmp_uo(14, 10, 13)]
        brz = len(ws); ws += [None]       # br.z → 命中块
        jnext = len(ws); ws += [None]     # 未命中 → 跳过命中块
        hit = len(ws)
        if info is not None:
            ws += [set_zw_rd(15, 0x7E)]   # 先假定 cause_info 不符
            ws += set48_rd(17, info)
            ws += [cmp_uo(14, 11, 17)]
            brinfo = len(ws); ws += [None]  # 不符 ⇒ 跳过「好」码
            ws += [set_zw_rd(15, exit_code)]
            patches.append([brinfo, "br_nz", len(ws)])
        else:
            ws += [set_zw_rd(15, exit_code)]
        jexit = len(ws); ws += [None]     # 越过后续比较块，去退出体
        nxt = len(ws)
        patches.append([brz, "br_z", hit])
        patches.append([jnext, "jump", nxt])
        patches.append([jexit, "jump", None])   # 退出体位置稍后回填
    exit_at = len(ws)
    ws += semi_exit(15)
    for p in patches:
        if p[2] is None:
            p[2] = exit_at
    return ws, patches


def _apply_patches(ws, patches):
    # 分支 `imms18` 与相对 `jump` 的 `imms24` 都以**指令字**为单位（`rb0` =
    # 本指令 IP）；写成「相隔几条指令」即可。
    for idx, kind, target in patches:
        if kind == "br_z":
            ws[idx] = br_z(14, target - idx)
        elif kind == "br_nz":
            ws[idx] = br_nz(14, target - idx)
        elif kind == "jump":
            ws[idx] = jump_rel(target - idx)
        else:                              # pragma: no cover - 内部错误
            raise SystemExit("probe: bad patch kind %r" % kind)


def build_probe(test_insns, expected_info=None):
    """Build the raw `-kernel` image: [trampoline | resume setup | test | report].

    The trampoline primes the semihosting SYS_EXIT block; the resume setup
    points the Tiny hmon handler's return slot at the report body, so every
    synchronous fault is observed inside the guest (cause_id/cause_info) and
    converted to the monitor-segment exit code instead of parking in the
    firmware handler.
    """
    tramp = _trampoline()
    # report 地址 = ENTRY + 4*(tramp + setup + test)；setup 长度固定（3+3+1）。
    setup_len = 3 + 3 + 1
    report_at = ENTRY + 4 * (len(tramp) + setup_len + len(test_insns))
    setup = (set48_rb(6, HMON_DATA_BASE)
             + set48_rd(7, report_at)
             + [st_o(7, 6, HMON_SLOT_RETURN)])
    report, patches = _report(expected_info)
    _apply_patches(report, patches)
    ws = tramp + setup + list(test_insns) + report
    return b''.join(ws)


def find_bootrom():
    p = os.path.join(str(_paths.test_artifacts_dir()), 'bootrom', 'tiny',
                     'bootrom_tiny.bin')
    return p if os.path.isfile(p) else None


def run_test(blob, bootrom_path, qemu=None, timeout=10):
    """Run the raw `-kernel` probe under the fixed Tiny step5 BootROM."""
    qemu = qemu or QEMU
    with tempfile.NamedTemporaryFile(suffix='.bin', delete=False,
                                     dir=_probe_artifact_dir()) as f:
        f.write(blob)
        kernel_path = f.name
    try:
        result = subprocess.run(
            [qemu, '-M', 'kaiwu-tiny', '-nographic',
             '-bios', bootrom_path, '-kernel', kernel_path,
             '-semihosting-config', 'enable=on,target=native'],
            capture_output=True, timeout=timeout, text=True)
        return result.returncode, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT"
    finally:
        os.unlink(kernel_path)

# ── Exit codes ────────────────────────────────────────────────────────

PASS_EXIT = 0
ILLI_EXIT = 248    # 0xF8
UNDI_EXIT = 249    # 0xF9
MALIGN_EXIT = 252  # 0xFC
CFXMEM_EXIT = 241  # 0xF1（hypv monitor：0xC0 | 3<<4 | 1）
UNMAPPED_EXIT = CFXMEM_EXIT

# ── Test cases ────────────────────────────────────────────────────────
# After trampoline: rb16=SYS_EXIT argument block, rb17=rb2=RAM base

TESTS = [
    # T1: st.o 0 → SYS_EXIT code 0 (PASS)
    ("T1 st.o 0 → SYS_EXIT PASS",
     [set_zw_rd(18, 0x0000),    # rd18 = 0
      *semi_exit(18)],          # report exit 0x00
     PASS_EXIT,
     "SYS_EXIT code 0 failed"),

    # T2: st.o 1 → SYS_EXIT code 1
    ("T2 st.o 1 → SYS_EXIT code 1",
     [set_zw_rd(18, 0x0001),    # rd18 = 1
      *semi_exit(18)],          # report exit 0x01
     1,
     "SYS_EXIT code 1 failed"),

    # T3: ld.o from RAM (aligned) + PASS
    ("T3 ld.o from RAM (aligned)",
     [ld_o(18, 17, 0),          # ld.o rd18, rb17, 0 (RAM+0, aligned)
      set_zw_rd(18, 0x0000),
      *semi_exit(18)],
     PASS_EXIT,
     "ld.o from RAM crashed"),

    # T4: ld.o from RAM+8 (aligned)
    ("T4 ld.o from RAM+8 (aligned)",
     [ld_o(18, 17, 8),          # ld.o rd18, rb17, 8
      set_zw_rd(18, 0x0000),
      *semi_exit(18)],
     PASS_EXIT,
     "ld.o from RAM+8 crashed"),

    # T5: Unaligned ld.o (RAM+1) → MALIGN
    ("T5 ld.o RAM+1 → MALIGN",
     set48_rb(18, RAM_BASE + 1) + [
      ld_o(19, 18, 0)],         # ld.o rd19, rb18, 0 → unaligned
     MALIGN_EXIT,
     "ld.o unaligned not MALIGN"),

    # T6: Unaligned ld.o (RAM+4) → MALIGN (needs 8-byte align)
    ("T6 ld.o RAM+4 → MALIGN",
     [ld_o(18, 17, 4)],         # EA = rb17+4 = RAM+4 (4-byte, not 8-byte)
     MALIGN_EXIT,
     "ld.o at 4-byte offset not MALIGN"),

    # T7: ld.o rd0 → ILLI
    ("T7 ld.o rd0 → ILLI",
     [ld_o(0, 17, 0)],
     ILLI_EXIT,
     "ld.o rd0 not ILLI"),

    # T8: st.o rd0 source is LEGAL (contract dst_rd0: st* RD field is a data
    # SOURCE; rd0 reads 0 and does NOT trigger ILLI — ADR-0015 D2/D3).
    ("T8 st.o rd0 (source reads 0, legal)",
     [st_o(0, 17, 0x40),        # store rd0(=0) to RAM+0x40 — legal
      set_zw_rd(18, 0x0000),
      *semi_exit(18)],
     PASS_EXIT,
     "st.o rd0 source should be legal"),

    # T9: ldm.o immu6=0 → ILLI
    ("T9 ldm.o immu6=0 → ILLI",
     [set_zw_rd(19, 0),
      ldm_o(18, 17, 19, 0)],
     ILLI_EXIT,
     "ldm.o immu6=0 not ILLI"),

    # T10: ldm.o rdha+immu6>64 → ILLI
    ("T10 ldm.o rd60+8>64 → ILLI",
     [set_zw_rd(19, 0),
      ldm_o(60, 17, 19, 8)],
     ILLI_EXIT,
     "ldm.o rd60+8 not ILLI"),

    # T11: Legal ldm.o (2 regs from RAM)
    ("T11 ldm.o 2 regs (legal)",
     [set_zw_rd(19, 0),
      ldm_o(20, 17, 19, 2),     # ldm.o rd20, rb17, rd19, 2
      set_zw_rd(18, 0x0000),
      *semi_exit(18)],
     PASS_EXIT,
     "Legal ldm.o crashed"),

    # T12: stm.o+ldm.o round-trip (exact value)
    # Use rb18 = RAM+0x100 for data area.
    # NOTE (ISS-120 drift): the old "div-by-zero if equal → ILLI" trick is
    # obsolete (SPEC-066t: div-by-zero yields a defined value, no fault), so the
    # match is now reported with a br.nz/FAIL arm (present-ISA equivalent).
    ("T12 stm.o+ldm.o round-trip",
     set48_rb(18, RAM_BASE + 0x100)      # rb18 = RAM+0x100
     + [set_zw_rd(20, 0x0042),           # rd20 = 0x42
      set_zw_rd(19, 0),                  # rd19 = 0 (offset)
      stm_o(20, 18, 19, 1),              # stm.o rd20, rb18, rd19, 1
      ldm_o(21, 18, 19, 1),              # ldm.o rd21, rb18, rd19, 1
      set_zw_rd(22, 0x0042),             # expected = 0x42
      cmp_uo(23, 21, 22),                # cmp.uo rd23, rd21, rd22 (0 if match)
      set_zw_rd(24, 0x0000),
      br_nz(23, 4),                      # mismatch → skip to FAIL arm
      set_zw_rd(18, 0x0000), *semi_exit(18),   # PASS
      set_zw_rd(18, 0x0001), *semi_exit(18)],  # FAIL
     PASS_EXIT,
     "stm.o/ldm.o round-trip mismatch"),

    # T13: Unaligned stm.o → MALIGN
    ("T13 stm.o unaligned → MALIGN",
     set48_rb(18, RAM_BASE + 1) + [
      set_zw_rd(20, 0x0042), set_zw_rd(19, 0),
      stm_o(20, 18, 19, 1)],
     MALIGN_EXIT,
     "stm.o unaligned not MALIGN"),

    # T14: ld.ub (byte, no alignment)
    ("T14 ld.ub RAM+1 (byte, no align)",
     [ld_ub(18, 17, 1),         # ld.ub rd18, rb17, 1 (byte)
      set_zw_rd(18, 0x0000),
      *semi_exit(18)],
     PASS_EXIT,
     "ld.ub from RAM+1 crashed"),

    # T15: br.nz rd=0 not taken → PASS
    ("T15 br.nz rd0 not taken → PASS",
     [set_zw_rd(18, 0x0000),    # rd18 = 0
      br_nz(18, 2),             # br.nz rd18, +2 → not taken
      set_zw_rd(19, 0x0000),
      *semi_exit(19)],          # PASS
     PASS_EXIT,
     "br.nz not-taken failed"),

    # T16: br.nz rd=1 taken → skip fail
    ("T16 br.nz rd!=0 taken → PASS",
     [set_zw_rd(18, 0x0001),    # rd18 = 1
      br_nz(18, 4),             # br.nz rd18, +4 → taken, skip fail arm to PASS
      set_zw_rd(19, 0x0001),    # skipped: rd19 = 1 (FAIL)
      *semi_exit(19),           # skipped: FAIL
      set_zw_rd(19, 0x0000),    # landed: rd19 = 0 (PASS)
      *semi_exit(19)],
     PASS_EXIT,
     "br.nz taken failed"),

    # T17: ILLI: stm.o immu6=0
    ("T17 stm.o immu6=0 → ILLI",
     [set_zw_rd(20, 0x42), set_zw_rd(19, 0),
      stm_o(20, 17, 19, 0)],
     ILLI_EXIT,
     "stm.o immu6=0 not ILLI"),

    # T18: Unaligned ld.uw → MALIGN (wyde=2 byte align)
    ("T18 ld.uw RAM+1 → MALIGN",
     [encode_rrii(0x11, 18, 17, 0, 1)],  # ld.uw rd18, rb17, 1
     MALIGN_EXIT,
     "ld.uw unaligned not MALIGN"),

    # T19: Unaligned ld.ut → MALIGN (tetra=4 byte align)
    ("T19 ld.ut RAM+2 → MALIGN",
     [encode_rrii(0x12, 18, 17, 0, 2)],  # ld.ut rd18, rb17, 2
     MALIGN_EXIT,
     "ld.ut unaligned not MALIGN"),

    # T20: Unaligned single st.o → MALIGN (J3 fix)
    ("T20 st.o RAM+1 → MALIGN",
     set48_rb(18, RAM_BASE + 1) + [
      set_zw_rd(20, 0x0042),             # rd20 = 0x42
      st_o(20, 18, 0)],                  # st.o rd20, rb18, 0 → unaligned
     MALIGN_EXIT,
     "st.o unaligned not MALIGN"),

    # T21: Unaligned st.o RAM+4 → MALIGN (J3 fix, needs 8-byte align)
    ("T21 st.o RAM+4 → MALIGN",
     [set_zw_rd(20, 0x0042),
      st_o(20, 17, 4)],                  # EA = rb17+4 = RAM+4 (4-byte, not 8-byte)
     MALIGN_EXIT,
     "st.o at 4-byte offset not MALIGN"),

    # T22: ROM store → CFXMEM（m20-spec-005；ADR-0004 D5.6 rev. 2026-12-01）
    # BootROM 属 cfx_power 核内地址空间，只读区写入按 spec/DADAO-12 §5 报
    # CFXMEM，cause_info = 被访问地址；8B 对齐 ⇒ 不走 MALIGN。
    ("T22 st.o ROM → CFXMEM (cause_info = ROM address)",
     [set_zw_rd(20, 0x0042)]
     + set48_rb(18, BOOTROM_BASE)
     + [st_o(20, 18, 0)],
     CFXMEM_EXIT,
     "st.o to ROM not CFXMEM / cause_info != ROM address",
     BOOTROM_BASE),

    # T23: jump-rrii e2e (J1 fix, should not SIGABRT)
    # jump [rb0, rd0, 1] → 目标 = 本 IP + 4，落到紧随其后的 ILLI 毒饵
    # （fence cfx0, hb=1：SBZ 非零 ⇒ 静态 ILLI；不依赖 RAM 基址内容）。
    ("T23 jump-rrii → no crash (ILLI)",
     [jump_rrii(0, 0, 1), illi_poison()],
     ILLI_EXIT,
     "jump-rrii crashed (SIGABRT)"),

    # T24: br.nz taken with correct PC target (J2 fix)
    ("T24 br.nz taken → skip to PASS",
     [set_zw_rd(18, 0x0001),             # rd18 = 1
      br_nz(18, 4),                      # br.nz rd18, +4 → taken, skip fail arm
      set_zw_rd(19, 0x0001),             # skipped: rd19 = 1 (FAIL)
      *semi_exit(19),                    # skipped: FAIL
      set_zw_rd(19, 0x0000),             # landed: rd19 = 0 (PASS)
      *semi_exit(19)],
     PASS_EXIT,
     "br.nz taken wrong PC target"),

    # T25: br.nz not-taken → fall through to PASS (J2 fix verification)
    ("T25 br.nz not-taken → PASS",
     [set_zw_rd(18, 0x0000),             # rd18 = 0
      br_nz(18, 4),                      # br.nz rd18, +4 → not taken
      set_zw_rd(19, 0x0000),             # rd19 = 0 (PASS)
      *semi_exit(19)],
     PASS_EXIT,
     "br.nz not-taken failed"),

    # T26: stm.o unaligned RAM+1 → MALIGN (was exit-port unaligned; J6 priority)
    ("T26 stm.o RAM+1 (unaligned) → MALIGN",
     [set_zw_rd(20, 0x0042),
      set_zw_rd(19, 1),                   # rd19 = 1 (offset)
      stm_o(20, 17, 19, 1)],              # EA = RAM+1 → unaligned for 8B
     MALIGN_EXIT,
     "stm.o unaligned not MALIGN"),

    # T27: stm.t unaligned RAM+2 → MALIGN (J6 fix)
    ("T27 stm.t RAM+2 (unaligned) → MALIGN",
     [set_zw_rd(20, 0x0042),
      set_zw_rd(19, 2),                   # rd19 = 2 (offset)
      stm_t(20, 17, 19, 1)],              # EA = RAM+2 → unaligned for 4B
     MALIGN_EXIT,
     "stm.t unaligned not MALIGN"),

    # T28: stm.w unaligned RAM+1 → MALIGN (J6 fix)
    ("T28 stm.w RAM+1 (unaligned) → MALIGN",
     [set_zw_rd(20, 0x0042),
      set_zw_rd(19, 1),                   # rd19 = 1 (offset)
      stm_w(20, 17, 19, 1)],              # EA = RAM+1 → unaligned for 2B
     MALIGN_EXIT,
     "stm.w unaligned not MALIGN"),
]

# ── CTL self-check ────────────────────────────────────────────────────

CTL_CHECKS = [
    ("CTL: SYS_EXIT PASS but expect MALIGN (wrong)",
     [set_zw_rd(18, 0x0000), *semi_exit(18)],
     MALIGN_EXIT,
     "Self-check FAILED: probe cannot detect wrong values"),
    ("CTL: stm.o ILLI (immu6=0) but expect PASS (wrong)",
     [set_zw_rd(20, 0x0042), set_zw_rd(19, 0), stm_o(20, 17, 19, 0)],
     PASS_EXIT,
     "Self-check FAILED: probe cannot detect stm.o immu6=0 ILLI"),
    ("CTL: stm.o unaligned MALIGN but expect ILLI (wrong)",
     [set_zw_rd(20, 0x0042), set_zw_rd(19, 1), stm_o(20, 17, 19, 1)],
     ILLI_EXIT,
     "Self-check FAILED: probe cannot detect alignment priority"),
]

# ── Runner ────────────────────────────────────────────────────────────

def run_test_group(tests, group_name, bootrom, qemu):
    passed = failed = 0
    fail_details = []
    for item in tests:
        name, insns, expected, fail_desc = item[:4]
        info = item[4] if len(item) > 4 else None
        blob = build_probe(insns, expected_info=info)
        code, stderr = run_test(blob, bootrom, qemu)
        if code == expected:
            status = "PASS"; passed += 1
        elif code == -1:
            status = "TIMEOUT"; failed += 1
            fail_details.append(f"  [{status}] {name}: TIMEOUT")
        else:
            status = "FAIL"; failed += 1
            fail_details.append(f"  [{status}] {name}: exit=0x{code:02X} (expect 0x{expected:02X}) — {fail_desc}")
        print(f"  [{status}] {name}: exit=0x{code:02X} (expect 0x{expected:02X})")
    return passed, failed, fail_details

def main(argv=None):
    global QEMU
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--qemu', default=os.environ.get('DADAO_QEMU', QEMU),
                    help='qemu-system-dadao（缺省 DADAO_QEMU 或 .work/build/qemu）')
    ap.add_argument('--bootrom', default=None,
                    help='Tiny 固定 step5 BootROM（缺省 = 测试产物目录的 bootrom_tiny.bin）')
    args = ap.parse_args(argv)
    QEMU = args.qemu
    os.chdir(_REPO_ROOT)
    if not os.path.exists(QEMU):
        print(f"ERROR: {QEMU} not found. Run 'make build-qemu' first.")
        return 1
    bootrom = args.bootrom or find_bootrom()
    if not bootrom or not os.path.isfile(bootrom):
        print(f"ERROR: Tiny BootROM not found ({bootrom}); run 'make build-bootrom'.")
        return 1

    print("=" * 70)
    print("QEMU-006t Min ROM Probe (load/store + MALIGN + jump/br.nz)")
    print(f"QEMU: {QEMU}")
    print(f"BootROM: {bootrom}")

    print("-" * 70)
    print("Main tests:")
    print("-" * 70)
    passed, failed, fail_details = run_test_group(TESTS, "main", bootrom, QEMU)
    print(f"\nMain results: {passed}/{passed+failed} passed, {failed} failed")
    if fail_details:
        print("\nFailed:")
        for d in fail_details: print(d)

    print("\n" + "-" * 70)
    print("CTL self-check:")
    print("-" * 70)
    ctl_p, ctl_f, ctl_details = run_test_group(CTL_CHECKS, "CTL", bootrom, QEMU)
    # CTL checks have WRONG expectations on purpose.
    # All should FAIL (= probe detects errors) -> ctl_f == len(CTL_CHECKS).
    # If any PASS (= probe can't detect that error), probe is broken.
    ctl_ok = ctl_f == len(CTL_CHECKS)
    if not ctl_ok:
        print(f"  WARNING: {ctl_p} CTL check(s) passed with wrong expectations — probe is BROKEN")
    print(f"  Probe: {'OK (can detect errors)' if ctl_ok else 'BROKEN'}")

    print(f"\n{'=' * 70}")
    all_pass = failed == 0 and ctl_ok
    print(f"Overall: {'PASS' if all_pass else 'FAIL'}")
    return 0 if all_pass else 1

if __name__ == "__main__":
    sys.exit(main())