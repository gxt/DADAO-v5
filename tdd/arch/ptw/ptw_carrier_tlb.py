#!/usr/bin/env python3
"""arch-ptw-001…013 / 015 / 016…025 — TLB / page-table-walk probes
(`contract-tlb`, K3；superpage/fragment faults).

本文件是 `tdd/arch/ptw/` 的**载体/生成器**（由
`tdd/tools/arch/min_rom_probe_tlb.py` 迁入）：一个驱动、24 个 case、
每个检查一个 `-kernel` 原始镜像（env/body 落 hmon mode
SRAM，不再内嵌 BootROM）。期望清单在 `tdd/arch/ptw/expected.yaml`；
`check_tlb.py` 是 `run_arch.py` 的驱动入口（`kind: driver`）。

页表几何（超页 512 MiB / 64 MiB 小页、普通页 64 KiB / 8 KiB 小页、SPF/GPF
选位）与缺失类细节位名由 `ptw_geometry.py` 在运行期从
`sdd/spec/DADAO-12` 解析（`arch-ptw-016`–`025` 用它），
解析不到即 fail-closed —— 不写 `0xFE`/`VA[28:26]` 魔数。

Expectations are derived **at run time from the contracts**, never from the
QEMU implementation (AGENTS.md "Independent oracle"):

  * PTW detail bit numbers: `sdd/contracts/contract-see.md`,
    cross-checked against `sdd/spec/DADAO-12` (two independent tables; a
    disagreement aborts the run);
  * sync cause values (`CFXMEM` = `1 << 1`, `CFXPERM` = `1 << 7`, `CFXREG` =
    `1 << 2`, `PTWFAULT` = `1 << 15`) and the reserved-bit rules
    (`[31:16]`/`[63:32]` are 0): `contract-see` + `DADAO-12`;
  * behaviour (fill only after a fully valid walk, hit does not re-read the
    PTE, `invalid`/`clean`/`flush` semantics, three address scopes,
    `ASID_ANY`/`G`, A/D write-back, writes to PTBR/ASID/`ptw_enable` do not
    invalidate, `ptw_enable = 0` bypass, `VA[47:42] != 0` bypass):
    `sdd/contracts/contract-tlb.md` TLB-05…TLB-43 and
    `sdd/spec/DADAO-12`.

Carrier: one driver, one raw `-kernel` image per check.
The image is loaded at the profile entry (PA `0x10_0000`) by the stock 64 KiB
step5 BootROM (`--bootrom`); a generated copy stub then relocates the shared
env + this check's body into **hmon mode SRAM** (`cfx3`, `base + 0x2000`) and
jumps there with an absolute `jump [rb, rd0, 0]`. The body and every handler
therefore live in cfx3's core-internal space, so **code fetch never depends on
PTW**; only the 64 KiB RAM window does. Result:

  * the code/frames survive `ptw_enable = 0` and an all-zero page table
    (needed by 009/013), and no stack is required;
  * observation stays in-guest: `cfx2rd` of `cfx_hmon` `cg4 rc3/rc4`
    (`excp_cause_id` / `excp_cause_info`), `cfx_ptw cg8 rc4` detail,
    PTE read-back, data markers — no `-d cpu` parsing and no host-side oracle;
  * verdict = semihosting SYS_EXIT (): `0x00` pass,
    the assertion's ordinal inside the image (`0x01`–`0x7F`) = the failed
    assertion (guest FAIL range `0x01`–`0x7F`).

Fault checks install their own `cfx_hmon` hypv vector: the handler asserts
`excp_cause_id` (`PTWFAULT` = `1<<15` for a page fault, with the 16-bit detail
in `cfx_ptw cg8 rc4`; a non-PTW cause is a single one-hot) / `cause_info`,
then `escape cfx_hmon, [cause_ip, 4]` resumes after the faulting instruction
(`TLB-37`: the `tlb_control` write completes synchronously, so a failed
`clean`/`flush` leaves the entry behind for the next instruction to observe).

Case ↔ contract (`sdd/contracts/contract-tlb.md`):

  001 fill + hit (TLB-08/TLB-10) — 002 hit does not re-read the PTE (TLB-07)
  — 003 `invalid`+`VA` (TLB-23) — 004 `invalid`+`range`, `range`&&`size=0` ⇒
  `CFXREG`, `scope=11` ⇒ `CFXREG`, `scope=all` ignores start/size
  (TLB-22/23/24) — 005 `ASID_ANY`/`G` (TLB-05/25/26) — 006 `clean` writes A/D
  back and keeps the entry vs `invalid` not writing back (TLB-17) — 007
  `flush` writes back A/D and deletes the entry (TLB-17/15) — 008
  PTBR/ASID/`ptw_enable` writes do not invalidate (TLB-29) — 009
  `ptw_enable = 0` ⇒ `CFXMEM` (no bitmap bit), TLB bypassed, no entry
  (TLB-41/43) — 010 unmapped page ⇒ `PTWFAULT` + `cg8 rc4` `MISSDGP` (data) /
  `MISSIGP` (fetch) (TLB-35) — 011 `W=0` write ⇒ `NWPERM`, `R=0`
  read ⇒ `NRPERM`, `X=0` fetch ⇒ `NXPERM`, HSJU `H=0` ⇒
  `NHPERM`, all as `PTWFAULT` + the `cfx_ptw cg8 rc4` detail (TLB-32/34) — 012
  a PTE change needs an explicit invalidate
  (TLB-07/18) — 013 `VA[47:42] != 0` bypasses PTW/TLB: `cfx_pmem` SRAM with
  an all-zero page table, reserved cfx ⇒ `CFXMEM` alone with PTW on *and* off
  (TLB-40) — 015 `ILLI` at an IP inside the
  memory window: stub in a PTW-mapped window page executes a reserved-cfxha
  `trap` ⇒ `cause_info` = the trap encoding, `cause_ip` = the window address;
  the same site's reserved-cfx plain `ld` ⇒ `CFXMEM` + address
  (`contract-see`, `DADAO-12`).

Page tables are always placed **in memory** (user ruling 2026-11-25): PTBR
points at a writable RAM table and every PTE address is a memory physical
address. A page table inside the read-only BootROM is not a legal carrier, so
the A/D write-back failure (`PTWACCERR` = `cg8 rc4` bit15) is **not**
exercised by any case here: `arch-ptw-007` covers only the successful `flush`
(write-back + delete), and `DIV-04` records why no PTWACCERR case is built.

Usage:
  ptw_carrier_tlb.py # all 24 cases, all checks
  ptw_carrier_tlb.py --only arch-ptw-005
  ptw_carrier_tlb.py --list
  ptw_carrier_tlb.py --selfcheck # contract tables + expected.yaml
  ptw_carrier_tlb.py --qemu PATH # QEMU 或 qemu_gem5_shim.py（gem5 承载）
          [--bootrom bootrom_step5.bin] # 缺省 = 安装根 bootrom/step5
          --mode hmon --cfx-access 0,2,4,32,63
Exit code: 0 iff every requested check passed.
"""

import argparse
import os
import re
import subprocess
import sys

_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))         # tdd/arch/ptw -> repo root
if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_ARCH_SHARED = os.path.join(_REPO, "tdd", "tools", "arch")
if _ARCH_SHARED not in sys.path:
    sys.path.insert(0, _ARCH_SHARED)      # `node_probe_prelude.py`（跨 scope 共享）
if os.path.join(_REPO, "tdd", "tools", "lib") not in sys.path:
    sys.path.insert(0, os.path.join(_REPO, "tdd", "tools", "lib"))
if os.path.join(_REPO, "sdd", "flow") not in sys.path:
    sys.path.insert(0, os.path.join(_REPO, "sdd", "flow"))
if os.path.join(_REPO, "tdd", "shared") not in sys.path:
    sys.path.insert(0, os.path.join(_REPO, "tdd", "shared"))
if os.path.join(_REPO, "tdd", "arch") not in sys.path:
    sys.path.insert(0, os.path.join(_REPO, "tdd", "arch"))
import node_probe_prelude as P  # noqa: E402
import paths as _paths  # noqa: E402
import signature  # noqa: E402  (签名流机制：解析/比对/word-builder 发射器，单一实现)
import ptw_geometry  # noqa: E402 (页表几何：从 spec 现场派生)
from common import runlimit, sram  # noqa: E402  (失败形态上限 / mode SRAM 几何)

DEFAULT_QEMU = P.default_qemu()
QEMU = DEFAULT_QEMU
WORKDIR = os.path.join(P.TMP_ROOT, "arch_ptw_tlb")
SIG_OUT = os.path.join(WORKDIR, "signature.out")
TIMEOUT = 20                             # 秒；缺省值，`DADAO_ARCH_TIMEOUT` 覆盖


def _timeout():
    """失败路径时限：`common/runlimit.py`，缺省 `TIMEOUT`。"""
    return runlimit.timeout(TIMEOUT)


# 签名流：观测点实际值的**唯一载体**（README「观测通道」）。
# 缓冲区在 step5 的 L1[1] 恒等超页内（0x2000_0000–0x3FFF_FFFF）⇒ 换 PTBR 前/
# 恢复后都可读写；预填数 > 每镜像观测点数，删一条观测 ⇒ 槽保持 0xdeadbeef。
SIG_BUF = 0x3000_0000
SIG_PREFILL = 8
# 权限准备原值保存区：签名缓冲（容量 0x800，SIG_DUMP 参数块在 +0x7F8）之后的独立区间。
PERM_SAVE = SIG_BUF + 0x1000
SIG = signature.Emitter(P)

ROM_BASE = P.ROM_BASE

# env 契约里的栈（PA 上 16 MiB 的 U 栈顶）：与 `common/sram.py` 的缺省值相同。
ENV_STACK = 0x0C00_0000

# 该用例在目标模式下需要访问的 cfx（`modes.yaml` 的 `cfx_access`，由驱动传入
# `--cfx-access`；缺省为空 = 不声明、不做权限准备，与前
# 的 hmon 形态一致，hmon 下默认掩码本就允许源 cfx_hmon）。
CFX_ACCESS = []

# ---------------------------------------------------------------------------
# Expectations parsed from the contracts
# ---------------------------------------------------------------------------

CONTRACT_SEE = os.path.join(_REPO, "sdd", "contracts", "contract-see.md")
SPEC_SEE = os.path.join(_REPO, "sdd", "spec", "DADAO-12-SEE-主管系统运行环境.md")
EXPECTED_YAML = os.path.join(_REPO, "tdd", "arch", "ptw", "expected.yaml")

# `|`1 << 1`|`CFXMEM`| ...` (contract-see)
_RE_CAUSE = re.compile(r"^\|\s*`1 << (\d+)`\s*\|\s*`([A-Z_]+)`")
# `|`bit8`|`NUPERM`| ... |` (contract-see)
_RE_SUB = re.compile(r"^\|\s*`bit(\d+)`\s*\|\s*`([A-Z_]+)`\s*\|")
# `| bit8 | NUPERM | trigger ... |` (sdd/spec/DADAO-12, 3 columns)
_RE_SPEC_SUB = re.compile(r"^\|\s*bit(\d+)\s*\|\s*([A-Z_]+)\s*\|")


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _section(text, start_marker, end_marker, what):
    start = text.find(start_marker)
    end = text.find(end_marker, start + len(start_marker))
    if start < 0 or end < 0:
        raise SystemExit("ptw_carrier_tlb: %s not found" % what)
    return text[start:end]


def parse_contract():
    """Return (cause value by name, PTW detail bit by name).

    The PTW detail is the 16-bit one-hot in `cfx_ptw cg8 rc4` (DADAO-12);
    it is no longer encoded in `excp_cause_id` (`PTWFAULT` = `1<<15` is the
    single sync cause). The two docs must agree bit by bit.
    """
    causes, sub_bits = {}, {}
    for line in _read(CONTRACT_SEE).splitlines():
        m = _RE_CAUSE.match(line)
        if m:
            causes[m.group(2)] = 1 << int(m.group(1))
    sub_text = _section(_read(CONTRACT_SEE), "### §6.1.1", "### §6.2",
                        "contract-see")
    for line in sub_text.splitlines():
        m = _RE_SUB.match(line)
        if m:
            bit, name = int(m.group(1)), m.group(2)
            if name in sub_bits:
                raise SystemExit("ptw_carrier_tlb: duplicate detail bit %r"
                                 % name)
            sub_bits[name] = bit
    if not causes or not sub_bits:
        raise SystemExit("ptw_carrier_tlb: cannot parse the contract tables "
                         "(%s)" % CONTRACT_SEE)
    # the contract table is the authority; DADAO-12 must agree bit by bit.
    spec_text = _section(_read(SPEC_SEE), "### 4.5 cfx_ptw", "### 4.6",
                         "sdd/spec/DADAO-12")
    spec_bits = {m.group(2): int(m.group(1))
                 for m in (_RE_SPEC_SUB.match(x)
                           for x in spec_text.splitlines()) if m}
    if not spec_bits:
        raise SystemExit("ptw_carrier_tlb: cannot parse sdd/spec/DADAO-12")
    diff = sorted(set(spec_bits.items()) ^ set(sub_bits.items()))
    if diff:
        raise SystemExit("ptw_carrier_tlb: contract-see and "
                         "sdd/spec/DADAO-12 disagree: %r" % (diff,))
    return causes, sub_bits


CAUSE, SUB_BIT = parse_contract()

# 页表几何（超页/普通页的小页存在位、选择子、尺寸）现场取自
# `sdd/spec/DADAO-12`；缺失类细节位名取自 spec 的优先级清单
# （每个触发条件一对 `MISS{I,D}xxx`）。`arch-ptw-016`–`025` 用它算 VA 片段、
# 要清的 SPF/GPF 位，以及在期望里选对细节位名 —— 不写 `0xFE`/`VA[28:26]` 魔数。
GEO = ptw_geometry.parse(_REPO)

# `contract-see`: a sync cause one-hot (`PTWFAULT` = `1 << 15` for page
# faults) with `[63:32]` == 0; the detail is in `cfx_ptw cg8 rc4`.
LOW16 = 0xFFFF
HIGH32 = 0xFFFF_FFFF_0000_0000      # `[63:32]` -- must be 0
# `[31:16]` and `[63:32]` are reserved and always 0.
RESERVED = (0xFFFF << 16) | HIGH32


def sub_one_hot(name):
    """`1 << bit`, `bit` = the bit in `cfx_ptw cg8 rc4` (0..15)."""
    if name not in SUB_BIT:
        raise SystemExit("ptw_carrier_tlb: %r is not in contract-see"
                         % (name,))
    return 1 << SUB_BIT[name]


# ---------------------------------------------------------------------------
# Machine layout (single source: sdd/data/machine.yaml + step5 BootROM)
# ---------------------------------------------------------------------------

# The step5 BootROM leaves PTBR = 0 (identity superpages over the RAM window)
# with `ptw_enable = 1` and an empty TLB.  Cases *extend that live table*:
# L1[0] (VA 0…512 MiB) becomes a 64 KiB-page window, L1[1]
# (0x2000_0000…0x3FFF_FFFF) keeps the identity mapping used for data pages,
# page tables and `exit_block` (so `exit_seq` always has a mapping).
#
# the live L1 is the one the stock step5 firmware
# installs at PA 0 (`cfx2rc cfx_ptw, cg9, rc0, rd0` in
# `firmware/vast/hmon_vast.S`), not the carrier's own 0x3FF0_0000 table.
PT_L1 = 0                        # step5 hmon PTBR (PA 0; hmon_vast.S)
L1B = 0x3FF1_0000                # second L1, 64 KiB aligned
L2A = 0x3FF2_0000                # L2 for PT_L1[0]
L2B = 0x3FF3_0000                # L2 for L1B[0]

DA, DB, DC, DD = 0x2000_0000, 0x2100_0000, 0x2200_0000, 0x2300_0000
VA0, VA1, VA2 = 0x0, 0x1_0000, 0x2_0000
PMEM_SRAM = P.PMEM_BASE + 0x1000     # cfx_pmem SRAM (outside step5 staging)
RESERVED_CFX = (6 << 42) + 0x40      # cfxha 6..14 / 16..31 / 33..60 are reserved

# 超页用例的 L1 槽与 VA 片段（`arch-ptw-016/017/019/020`）：
#   * L1[0] 是普通页窗口（`install_table` 用）、L1[1] 承载数据页/页表/签名区/
#     退出块 ⇒ 超页用例换 L1[2]（VA 1–1.5 GiB），不碰这两槽；
#   * 片段号取 1（不是最低片段）：选择的位是 `SPF bit 9` 而非常数 bit8，
#     这样「按 VA[28:26] 选位」本身也被验证。
SS_L1 = 2
SS_FRAG = 1
SS_VA = GEO.superpage_va(SS_L1, SS_FRAG)
# 普通页小页缺失（018/021）用页内 1 号片段（VA[15:13] = 1 ⇒ GPF bit 9）。
PF_FRAG = 1
PF_VA = GEO.page_frag_va(VA0, PF_FRAG)
# warm→missing（024/025）：同一 64 KiB 页里先访问存在片段 1，再访问缺失片段 2
# （非最低位，验证 GPF 按 VA[15:13] 选位）。
PF_WARM_FRAG, PF_MISS_FRAG = 1, 2
PF_WARM_VA = GEO.page_frag_va(VA0, PF_WARM_FRAG)
PF_MISS_VA = GEO.page_frag_va(VA0, PF_MISS_FRAG)

MARK1 = 0x1122_3344_5566_7788
MARK2 = 0x99AA_BBCC_DDEE_FF00
MARK3 = 0x0F1E_2D3C_4B5A_6978
MARK4 = 0xA1B2_C3D4_E5F6_0718

# `cfx_ptw` coordinates (`sdd/spec/DADAO-12`)
PTW_HA = 4
PTBR_CG, PTBR_RC = 9, 0
PTW_ENABLE_CG, PTW_ENABLE_RC = 8, 8
TLB_CG = 12
TLB_CONTROL_RC, TLB_ASID_RC, TLB_START_RC, TLB_SIZE_RC = 0, 1, 2, 3
CAUSE_ID_RC, CAUSE_IP_RC, CAUSE_INFO_RC = 4, 3, 5   # cg4: rc4 id, rc3 cause ip, rc5 info
RD_SCRATCH = 30    # 恢复序列的临时 rd（handler 未占）
RD_DETAIL = 18     # `cfx_ptw cg8 rc4` PTW 细节位图
EXCP_VECTOR_RC, SWITCH_MODE_RC = 15, 14

# `cfx_ptw_tlb_control` (`TLB-19`): op[1:0], scope[3:2], bit4 = ASID_ANY
OP_NONE, OP_CLEAN, OP_INVALID, OP_FLUSH = 0, 1, 2, 3
SCOPE_ALL, SCOPE_VA, SCOPE_RANGE, SCOPE_RESERVED = 0, 1, 2, 3

PTE_P, PTE_SP, PTE_D, PTE_A = 1, 2, 4, 8
PTE_G, PTE_X, PTE_W, PTE_R = 0x10, 0x20, 0x40, 0x80
PPN_MASK = 0x00FF_FFFF_FFFF_0000
SPPN_MASK = 0x00FF_FFFF_E000_0000

# Registers: rd5/rd6/rd7 observations, rd10/11/12 cause frame, rd15/16/17
# scratch, rb3 address base, rd4 store source (rb16/rd8/rd9 = exit_seq).
SCRATCH, WORK, CREG = 15, 16, 17
RD_CID, RD_INFO, RD_IP, RD_BASE, RD_FAULTS = 10, 11, 12, 13, 14

HAND_OFF = 0x2000                # handler slot, body-relative

# ---------------------------------------------------------------------------
# Run modes (`tdd/arch/modes.yaml` 的允许集由 run_arch 判)
#
# hmon/smon/umon = hypv/supv/user 的当前模式监视器。进入/退出/权限准备**不**
# 在本文件重写：镜像里放的是共享 `tdd/arch/common/env-{hmon,smon,umon}/env.S`
# 汇编出来的 `.env`/`.envtail`/`.envperm` 三段（同一 `env.lds` 布局），载体只
# 负责「固件段（power→hmon→PTW on）+ 本 case 的 body」。
#
# 为什么 body/env 在 hmon mode SRAM 而不在 RAM（与 cache/time/hart/pmem 的 asm
# body 不同，也与以往把 body 放进自建 4 MiB ROM 不同）：
# 本载体的检查会在体内关 PTW（009）或换一张全零页表（013），body 若在 PA RAM，
# 取指会依赖 PTW ⇒ 自毙。hmon mode SRAM（cfx3 核内空间）经 `taddr` 直取，不依赖
# 页表，与旧 ROM 承载同一语义面；015 的判据仍是**只读 BootROM**上的 store 触发
# `ILLI`，step5 固件（`bootrom_step5.bin`）提供该只读面。
# **页表一律放在内存里**（用户 2026-11-25 裁定）：`arch-ptw-007` 的 ADWBFAIL 子项
# 与 `arch-ptw-014` 已删（`DIV-04`），载体不再有只读页表面。
# ---------------------------------------------------------------------------
MODES = ("hmon", "smon", "umon")
MODE = "hmon"                    # 由 `--mode` 设定（`main()`）
CACHE_MODEL = "off"              # `--cache-model on` 透传为 `-machine ...,cache-model=on`
MODE_ROW = {"hmon": 3, "smon": 2, "umon": 0}       # `DADAO-12`–
MONITOR_HA = {"hmon": 3, "smon": 2, "umon": 0}      # ：当前模式监视器
MODE_CODE = {"hmon": 3, "smon": 2, "umon": 0}       # `sdd/spec/Kaiwu`

# 测试页 PTE 的 HSJU：H|S|U（`0xD`，J 不测 —— 用户 2026-11-22 裁定）。
# 三种运行模式各自只查自己那位（`DADAO-12`），同一页在 H/S/U 下都允许
# ⇒ 页表项数值与运行模式无关，签名流三方逐槽比较不必按模式分叉；HSJU 的**拒绝**
# 面（谁缺谁拒）由 `arch-ptw-011` 逐模式单独构造。
HSJU_ALL = 0xD

ENV_DIRS = {mode: os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "common", "env-%s" % mode) for mode in MODES}
ENV_INC = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "common", "env")
ENV_LDS = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "common", "env.lds")

# env 四段相对 ENV_BASE 的偏移（`common/env.lds` 的四段由 defsym 现场传入）：
#   ENV_BASE + 0x0000 .env     共享环境入口（进入目标模式）
#   ENV_BASE + 0x1000 .body    本 case 的 body（含 handler，HAND_OFF 起）
#   ENV_BASE + 0x4000 .envtail 退出与签名输出
#   ENV_BASE + 0x5000 .envperm 权限准备/还原（只在 hypv 跑）
# body/handler 区 = [0x1000, 0x4000)，即 body 主体 ≤ 0x2000 B、handler ≤ 0x1000 B。
#
# 落点 = hmon mode SRAM 代码窗起点（几何唯一来源 `common/sram.py`；
# `base + 0x2000`，窗口止于 STACK `+0xC000`）。总长
# `ENV_PERM_OFF + .envperm` < 0x7000，不压 SIGNATURE(`+0x1000`)/STACK(`+0xC000`)。
ENV_BASE = sram.entry("hmon")            # 0x0fff_0000_2000
ENV_BODY_OFF = 0x1000
ENV_TAIL_OFF = 0x4000
ENV_PERM_OFF = 0x5000
BODY_BASE = ENV_BASE + ENV_BODY_OFF
# 拷贝 stub 在 `-kernel` 镜像内的长度上限；payload 紧随其后（见 `build_image`）。
STUB_PAD = 0x100
# 代码窗上界 = STACK 起点（`base + 0xC000`；sram.py 的 STACK 为 16 KiB，
# SP = `STACK_TOP_OFF` = `+0x10000`）。`base` 原点。
ENV_WINDOW_END = sram.STACK_TOP_OFF - 0x4000
# 代码窗尺寸（`ENV_BASE` 原点）：`[0x2000, 0xC000)` = 40 KiB。payload 与四段
# 偏移都以 `ENV_BASE`（= `base + ENTRY_OFF`）为原点，窗口止点（base 原点）
# 须减 `ENTRY_OFF` 才是 ENV_BASE 原点的上界（`0xA000`）；不这么做会形式上
# 允许 payload 到 `base+0xE000`（压 STACK）。
ENV_WINDOW_SIZE = ENV_WINDOW_END - sram.ENTRY_OFF
DEFAULT_BOOTROM = (_paths.test_artifacts_dir() / "bootrom" / "step5"
                   / "bootrom_step5.bin")

# A guest FAIL code is the assertion's ordinal **inside its own image**
# (`0x01`–`0x7F`): every check is a separate raw kernel image and the driver
# decodes the code against the check it just ran, so the ordinal is unambiguous
# and 14 cases × up to 9 assertions no longer has to fit in one flat scheme
# (that needed 135 > 0x7F, overlapping the machine-fault exit encodings).
MAX_FAIL_CODE = 0x7F


def pte_leaf(pa, hsju=HSJU_ALL, r=True, w=True, x=True, g=False, a=False,
             d=False, frags=0xFF):
    """64 KiB leaf PTE (`sdd/spec/DADAO-12`).

    `hsju` defaults to `H|S|U` so the same test page is allowed in all three
    run modes (: only the current mode's bit is consulted); the
    per-mode *denial* vectors pass an explicit mask.
    """
    v = ((hsju & 0xF) << 60) | (pa & PPN_MASK) | ((frags & 0xFF) << 8)
    if r:
        v |= PTE_R
    if w:
        v |= PTE_W
    if x:
        v |= PTE_X
    if g:
        v |= PTE_G
    if a:
        v |= PTE_A
    if d:
        v |= PTE_D
    return v | PTE_P


def pte_table(pa):
    """L1 entry pointing at an L2 table (SP = 0, P = 1)."""
    return (pa & PPN_MASK) | PTE_P


def pte_super(pa, hsju=HSJU_ALL, frags=0xFF):
    """512 MiB identity superpage (`sdd/spec/DADAO-12`)."""
    return (((hsju & 0xF) << 60) | (pa & SPPN_MASK) | ((frags & 0xFF) << 8)
            | PTE_R | PTE_W | PTE_X | PTE_SP | PTE_P)


# ---------------------------------------------------------------------------
# Encoders (sdd/data/opcodes.yaml)
# ---------------------------------------------------------------------------

def xor_o(hb, hc, hd):
    """xor.o rdhb, rdhc, rdhd (opc 0x40, ha 0x0A)."""
    return (0x40 << 24) | (0x0A << 18) | (hb << 12) | (hc << 6) | hd


def or_o(hb, hc, hd):
    """or.o rdhb, rdhc, rdhd (opc 0x40, ha 0x09)."""
    return (0x40 << 24) | (0x09 << 18) | (hb << 12) | (hc << 6) | hd


def jump_rrii(rb, rd, off):
    """jump [rb, rd, imms12]: Addr = rb + rd + (imms12 << 2)."""
    imm = off & 0xFFF
    return (0x71 << 24) | (rb << 18) | (rd << 12) | (((imm >> 6) & 0x3F) << 6) | (imm & 0x3F)


def load_rd(rd, val):
    return P.load_rd(rd, val)


def load_rb(rb, val):
    return P.load_rb(rb, val)


# ---------------------------------------------------------------------------
# Guest assertion helpers (each one ends in a reachable FAIL exit)
# ---------------------------------------------------------------------------

class Check:
    """One boot ROM image + the assertion list that names its fail codes."""

    def __init__(self, case_no, case_id, label, desc):
        self.case_no = case_no
        self.case_id = case_id
        self.label = label
        self.desc = desc
        self.s = P.Seq()
        self.fields = []
        self._n = 0
        self.handlers = None
        self.words_at = None
        self.hmon_extra = None   # words the copy stub runs in hmon before the env
        self.expect = None       # (low cause name or None, bitmap bit name or None)
        self.sig_want = []       # 签名流期望（每个 `sig_obs` 一项；空 = 不接线）

    def code(self, desc):
        self.fields.append(desc)
        if len(self.fields) > MAX_FAIL_CODE:
            raise SystemExit("ptw_carrier_tlb: case %d/%s has more than %d "
                             "assertions; extend the fail-code scheme"
                             % (self.case_no, self.label, MAX_FAIL_CODE))
        return len(self.fields)

    def label_name(self, stem):
        self._n += 1
        return "%s_%d" % (stem, self._n)

    def body(self):
        """Body words + handlers, padded to the ROM layout's body window."""
        blob = bytearray(P.words_to_bytes(self.s.resolve()))
        for table in (self.handlers or {}, self.words_at or {}):
            for off in sorted(table):
                if off < len(blob):
                    raise SystemExit("ptw_carrier_tlb: %s/%s: offset 0x%x "
                                     "overlaps the body" % (self.case_id,
                                                            self.label, off))
                while len(blob) < off:
                    blob += P.words_to_bytes([P.swym()])
                blob += P.words_to_bytes(table[off])
        window = ENV_TAIL_OFF - ENV_BODY_OFF
        if len(blob) > window:
            raise SystemExit("ptw_carrier_tlb: %s/%s: body+handlers %d B exceed "
                             "the %d B body window"
                             % (self.case_id, self.label, len(blob), window))
        return bytes(blob)


# ---------------------------------------------------------------------------
# Image build: step5 BootROM handoff -> copy stub -> shared env + body
# ---------------------------------------------------------------------------
class SetupError(RuntimeError):
    """缺件/工具链/布局错误（退出码 2，不当作判据失败）。"""


TOOL_NAMES = ("llvm-mc", "ld.lld", "llvm-objcopy")


def toolchain(bin_dir=None, bootrom=None):
    bin_dir = os.path.abspath(bin_dir) if bin_dir else _paths.host_toolchain_bin()
    tools = {name: os.path.join(bin_dir, name) for name in TOOL_NAMES}
    for name, path in tools.items():
        if not os.path.isfile(path):
            raise SetupError("缺 %s: %s（make install-host）" % (name, path))
    for path in (ENV_LDS, os.path.join(ENV_INC, "cfx_perm.inc")):
        if not os.path.isfile(path):
            raise SetupError("缺件 %s（common/env 环境）" % path)
    # Vast step5 BootROM（64 KiB 规范固件）：power→hmon
    # 已建恒等页表并开 PTW，hmon 阶段跳到 profile ENTRY（PA 0x10_0000）。
    rom = os.path.abspath(str(bootrom)) if bootrom else str(DEFAULT_BOOTROM)
    if not os.path.isfile(rom):
        raise SetupError("缺 Vast step5 BootROM: %s（--bootrom 或 "
                         "make build-bootrom）" % rom)
    tools["bootrom"] = rom
    return tools


def _run(cmd, timeout=120):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=timeout,
                          stdin=subprocess.DEVNULL)
    return proc.returncode, proc.stdout


def assemble_env(mode, tools, work, sig_slots, octas=None):
    """Assemble `common/env-<mode>/env.S` at `ENV_BASE`; return the flat bytes.

    The environment is the shared one: entry/exit/exception-vector/permission
    preparation are **not** re-implemented here.  Only the addresses the body
    contract names are passed in (signature buffer/slots, body source, tail,
    plus the umon overrides: copy body+tail into the U page, and the L1 entry
    that is reached through step5's PTBR = PA 0).
    """
    obj = os.path.join(work, "env_%s.o" % mode)
    elf = os.path.join(work, "env_%s.elf" % mode)
    image = os.path.join(work, "env_%s.bin" % mode)
    cmd = [tools["llvm-mc"], "--triple=dadao-unknown-elf", "-filetype=obj",
           "-I", os.path.join(_REPO, "tdd", "shared", "asm"),
           "-I", ENV_INC,
           "--defsym", "ENV_SIG_BUF=%#x" % SIG_BUF,
           "--defsym", "ENV_SIG_SLOTS=%d" % sig_slots,
           "--defsym", "ENV_PERM_SAVE=%#x" % PERM_SAVE,
           "--defsym", "ENV_STACK=%#x" % ENV_STACK,
           "--defsym", "ENV_BODY_SRC=%#x" % BODY_BASE,
           "--defsym", "ENV_TAIL=%#x" % (ENV_BASE + ENV_TAIL_OFF)]
    for cfx in CFX_ACCESS:
        cmd += ["--defsym", "ENV_CFX_ACCESS_%d=1" % cfx]
    if MODE != "hmon" and CFX_ACCESS:
        # 同步故障处理程序在「当前模式监视器」名下运行：它对声明的 cfx 的访问
        # 源是 cfx_smon(2)/cfx_umon(0)，环境必须同时清这两位的源掩码
        # （`DADAO-12`：位索引 = 源 cfx、0 = 允许）。
        allow = 0xFFFF_FFFF_FFFF_FFF7 & ~(1 << monitor_cfx())
        if allow >= 1 << 63:            # llvm-mc 只收 64 位有符号整数
            allow -= 1 << 64
        cmd += ["--defsym", "ENV_PERM_ALLOW=%d" % allow]
    if mode == "umon":
        # 本载体与 cache/time 不同：**body 不拷到 U 页**。
        # 用例会换 PTBR / 清整张 L1 / `ptw_enable=0`，代码与签名区若依赖 PTW
        # 就自毙（009/013 明确要求不依赖）。body 留在 hmon SRAM，user 下以
        # `trap cfx_hmon` 进入 ⇒ 当前 cfx 仍是 cfx_hmon(3)，取指 self 绕过；
        # 签名区 `0x3000_0000` 在 L1[1] 恒等超页内（`_umon_prelude` 放开 U 位）。
        cmd += ["--defsym", "ENV_UENTRY=%#x" % BODY_BASE,
                "--defsym", "ENV_UTAIL=%#x" % (ENV_BASE + ENV_TAIL_OFF),
                "--defsym", "ENV_UPAGE_PTE_PA=%#x" % PT_L1,
                "--defsym", "ENV_TLB_INVALIDATE=1",
                "--defsym", "ENV_COPY_OCTAS=0"]
    if octas is not None:
        cmd += ["--defsym", "ENV_COPY_OCTAS=%d" % octas]
    rc, out = _run(cmd + [os.path.join(ENV_DIRS[mode], "env.S"), "-o", obj])
    if rc != 0:
        raise SetupError("llvm-mc env-%s rc=%d: %s"
                         % (mode, rc, out.decode("utf-8", "replace")[-600:]))
    rc, out = _run([tools["ld.lld"], "-T", ENV_LDS,
                    "--defsym", "ENTRY=%#x" % ENV_BASE,
                    "--defsym", "ENV_BODY_OFF=%#x" % ENV_BODY_OFF,
                    "--defsym", "ENV_TAIL_OFF=%#x" % ENV_TAIL_OFF,
                    "--defsym", "ENV_PERM_OFF=%#x" % ENV_PERM_OFF,
                    obj, "-o", elf])
    if rc != 0:
        raise SetupError("ld.lld env-%s rc=%d: %s"
                         % (mode, rc, out.decode("utf-8", "replace")[-600:]))
    # 只取三段各自的实际字节（`-O binary` 的整段产物把 4 KiB 对齐空洞也算进去，
    # 会把 body 窗口盖住）；再由 `build_image` 按 env.lds 的偏移逐段放置。
    sections = {}
    # 输出段名（`env.lds` 的 `.env : { *(.envcode) }` 等）；三个 env 相同。
    # `.envperm` 的窗口上界 = mode SRAM 代码窗止点（STACK `+0xC000`），不再用
    # 64 KiB BootROM 的尺寸（旧几何遗留）。
    for name, off, limit in ((".env", 0, ENV_BODY_OFF),
                             (".envtail", ENV_TAIL_OFF,
                              ENV_PERM_OFF - ENV_TAIL_OFF),
                             (".envperm", ENV_PERM_OFF,
                              ENV_WINDOW_SIZE - ENV_PERM_OFF)):
        out_bin = image + name
        rc, out = _run([tools["llvm-objcopy"], "-O", "binary",
                        "--only-section=" + name, elf, out_bin])
        if rc != 0:
            raise SetupError("llvm-objcopy env-%s %s rc=%d: %s"
                             % (mode, name, rc,
                                out.decode("utf-8", "replace")[-600:]))
        with open(out_bin, "rb") as f:
            blob = f.read()
        if len(blob) > limit:
            raise SetupError("env-%s %s 段 %d B 越过窗口（%d B）"
                             % (mode, name, len(blob), limit))
        sections[name] = (off, blob)
    return sections


def copy_stub(src, dst, octas, extra=None):
    """step5 hmon 交接后执行的拷贝 stub（raw `-kernel` 镜像头）。

    step5 固件在 hmon（cfx3/hypv、PTW on）里跳到 profile ENTRY（PA
    `0x10_0000`）；本 stub 在该处把 env/body 四段从 PA RAM 拷进 hmon mode
    SRAM（`dst`），再用**绝对** `jump [rb, rd0, 0]` 交给共享 env —— 相对
    `jump_rel` 的 `imms24`（±32 MiB）够不到 cfx3 空间。

    `extra` 是本 case 的 hmon 预置字（015 的 cfx_power `cfxmem` 位），在拷贝前
    以 hmon 身份执行（与旧 prelude 的 `hmon_extra` 同一位置）。
    """
    seq = P.Seq()
    if extra:
        seq.e(*extra)
    seq.e(*load_rb(3, src))
    seq.e(*load_rb(5, dst))
    seq.e(*load_rd(6, octas))
    seq.mark("copy")
    seq.e(P.ld_o(4, 3, 0))
    seq.e(P.st_o(4, 5, 0))
    seq.e(P.add_si_rb(3, 8))
    seq.e(P.add_si_rb(5, 8))
    seq.e(P.add_si(6, -1))
    seq.b("nz", 6, "copy")
    seq.e(*load_rb(2, dst))
    seq.e(jump_rrii(2, 0, 0))
    blob = P.words_to_bytes(seq.resolve())
    if len(blob) > STUB_PAD:
        raise SetupError("拷贝 stub %d B 越过 %d B 预留区" % (len(blob), STUB_PAD))
    return blob


def _mode_prelude():
    """hmon 阶段的一次性准备（加在 S/U 镜像的拷贝 stub 前；hmon 不产码）。

    * **umon**：step5 的四张 L1 恒等超页 HSJU=0xC（H/S，不含 U），而 user 体
      要读写 RAM 数据页（`DA..DD` 在 L1[1]）、页表（`L1B/L2A/…`、`EXIT_BLOCK`
      也在 L1[1]）⇒ 把 L1[1..3] 的 HSJU 改成 0xF（其余字段不变）。L1[0] 由
      env-umon 自己改成 U 允许。
    * **cfx_hmon 掩码**：不在这里做——同步异常进入 cfx_smon/cfx_umon 后 body 与
      故障处理程序的取指/读写要按 cfx_hmon 的对应模式行判权，放行统一由
      `common/env-{smon,umon}/env.S` 在 hmon 阶段完成。
    """
    seq = []
    if MODE == "umon":
        seq += load_rb(2, 0)                # rb2 = L1 基址（PTBR = PA 0）
        for idx in (1, 2, 3):
            seq += load_rd(3, pte_super(idx * 0x2000_0000, hsju=0xF)
                           | PTE_D | PTE_A | PTE_G)
            seq.append(P.st_o(3, 2, idx * 8))
    return seq


def build_image(chk, tools, work):
    """Raw `-kernel` image: copy stub at the profile entry + env/body payload.

    The payload mirrors the env.lds four-section layout (`ENV_BASE` relative);
    the stub copies it as one contiguous block into hmon mode SRAM.
    """
    body = chk.body()
    if len(body) > ENV_TAIL_OFF - ENV_BODY_OFF:
        raise SetupError("body %d B 越过 tail 起点（layout 冲突）" % len(body))
    sections = assemble_env(MODE, tools, work, len(chk.sig_want))
    end = ENV_PERM_OFF
    for _name, (off, blob) in sections.items():
        end = max(end, off + len(blob))
    payload = bytearray(end)
    payload[ENV_BODY_OFF:ENV_BODY_OFF + len(body)] = body
    for _name, (off, blob) in sections.items():
        payload[off:off + len(blob)] = blob
    if len(payload) > ENV_WINDOW_SIZE:
        raise SetupError("payload %d B 越过 mode SRAM 代码窗止点 0x%x"
                         % (len(payload), ENV_WINDOW_SIZE))
    if len(payload) % 8:
        payload += bytes(8 - len(payload) % 8)
    extra = list(chk.hmon_extra or [])
    if MODE != "hmon":
        extra = _mode_prelude() + extra
    stub = copy_stub(P.PROFILE.entry + STUB_PAD, ENV_BASE,
                     len(payload) // 8, extra)
    return stub + bytes(STUB_PAD - len(stub)) + bytes(payload)


def _restore_identity(seq):
    """Restore the step5 identity table and `ptw_enable = 1` on `seq`.

    A check may be running with PTBR pointing at another (or an all-zero) table;
    both a failing assertion and the signature dump must still be able to reach
    their blocks instead of turning into an unhandled fault.
    """
    seq.e(*load_rd(CREG, PT_L1 & PPN_MASK))
    seq.e(P.cfx2rc(PTW_HA, PTBR_CG, PTBR_RC, CREG))
    seq.e(*load_rd(CREG, 1))
    seq.e(P.cfx2rc(PTW_HA, PTW_ENABLE_CG, PTW_ENABLE_RC, CREG))
    seq.e(*load_rd(CREG, 0x12))            # invalid, all, ASID_ANY
    seq.e(P.cfx2rc(PTW_HA, TLB_CG, TLB_CONTROL_RC, CREG))


def _fail_exit(chk, seq, code):
    """Exit with `code` from any guest state (restore the identity map first)."""
    _restore_identity(seq)
    seq.e(*P.exit_seq(code))
    seq.e(P.jump_rel(0))                   # SYS_EXIT must not fall through


def _branch_ok(seq, chk, work, ok_label, code):
    seq.b("z", work, ok_label)
    _fail_exit(chk, seq, code)
    seq.mark(ok_label)


def a_eq(chk, seq, rd, value, desc):
    """Assert rd == value, otherwise exit with this assertion's fail code."""
    code = chk.code(desc)
    ok = chk.label_name("ok")
    seq.e(*load_rd(SCRATCH, value))
    seq.e(xor_o(WORK, rd, SCRATCH))
    _branch_ok(seq, chk, work=WORK, ok_label=ok, code=code)


def a_same(chk, seq, rd1, rd2, desc):
    """Assert rd1 == rd2 (register-to-register, no immediate needed)."""
    code = chk.code(desc)
    ok = chk.label_name("ok")
    seq.e(or_o(WORK, rd1, rd1))
    seq.e(xor_o(WORK, WORK, rd2))
    _branch_ok(seq, chk, work=WORK, ok_label=ok, code=code)


def a_masked(chk, seq, rd, mask, expected, desc):
    """Assert (rd & mask) == expected (masked comparison, no shifts needed)."""
    code = chk.code(desc)
    ok = chk.label_name("ok")
    seq.e(*load_rd(SCRATCH, mask))
    seq.e(P.and_o(WORK, rd, SCRATCH))
    seq.e(*load_rd(SCRATCH, expected))
    seq.e(xor_o(WORK, WORK, SCRATCH))
    _branch_ok(seq, chk, work=WORK, ok_label=ok, code=code)


def st64(chk, addr, value, rb=3, rd=4):
    chk.s.e(*load_rb(rb, addr))
    chk.s.e(*load_rd(rd, value))
    chk.s.e(P.st_o(rd, rb, 0))


def ld64(chk, addr, rd, rb=3):
    chk.s.e(*load_rb(rb, addr))
    chk.s.e(P.ld_o(rd, rb, 0))


def ld_va(chk, va, rd=5):
    chk.s.e(*load_rb(3, va))
    chk.s.e(P.ld_o(rd, 3, 0))


def st_va(chk, va, value, rd=4):
    chk.s.e(*load_rb(3, va))
    chk.s.e(*load_rd(rd, value))
    chk.s.e(P.st_o(rd, 3, 0))


def jump_va(chk, va):
    chk.s.e(*load_rb(3, va))
    chk.s.e(*load_rd(CREG, 0))
    chk.s.e(jump_rrii(3, CREG, 0))


def tlb_reg(chk, rc, value):
    chk.s.e(*load_rd(CREG, value))
    chk.s.e(P.cfx2rc(PTW_HA, TLB_CG, rc, CREG))


def tlb_cmd(chk, op, scope, asid_any=False, start=None, size=None):
    if start is not None:
        tlb_reg(chk, TLB_START_RC, start)
    if size is not None:
        tlb_reg(chk, TLB_SIZE_RC, size)
    tlb_reg(chk, TLB_CONTROL_RC,
            (op & 0x3) | ((scope & 0x3) << 2) | (0x10 if asid_any else 0))


def set_ptbr(chk, pa):
    chk.s.e(*load_rd(CREG, pa & PPN_MASK))
    chk.s.e(P.cfx2rc(PTW_HA, PTBR_CG, PTBR_RC, CREG))


def set_ptw(chk, on):
    chk.s.e(*load_rd(CREG, 1 if on else 0))
    chk.s.e(P.cfx2rc(PTW_HA, PTW_ENABLE_CG, PTW_ENABLE_RC, CREG))


def set_asid(chk, value):
    chk.s.e(*load_rd(CREG, value))
    chk.s.e(P.cfx2rc(PTW_HA, TLB_CG, TLB_ASID_RC, CREG))


def monitor_cfx():
    """`DADAO-12`: the current run mode's monitor cfx (U→0, S→2, H→3)."""
    return MONITOR_HA[MODE]


def read_cause(chk, rd=None):
    rd = RD_CID if rd is None else rd
    chk.s.e(P.cfx2rd(monitor_cfx(), 4, CAUSE_ID_RC, rd))


def record_baseline(chk):
    """Snapshot the monitor's pre-existing cause frame before the check runs.

    `hmon`: step5's power→hmon `trap cfx_hmon` frame (cg4); `smon`/`umon`: the
    monitor's frame is untouched (0). Success-path checks then only have to
    prove that no *new* frame appeared: the snapshot's reserved bits are
    asserted to be 0 (contract-see / DADAO-12).
    """
    chk.s.e(P.cfx2rd(monitor_cfx(), 4, CAUSE_ID_RC, RD_BASE))
    a_masked(chk, chk.s, RD_BASE, RESERVED, 0,
             "baseline cause_id carries no reserved bit")


def assert_no_new_fault(chk, rd=7):
    read_cause(chk, rd)
    a_same(chk, chk.s, rd, RD_BASE, "no exception: cause_id unchanged")


def install_table(chk, pages, l1=PT_L1, l2=L2A, invalidate=True):
    """L1[0] -> `l2`; `pages` = {L2 index: PTE}; then drop the TLB."""
    for idx in sorted(pages):
        st64(chk, l2 + idx * 8, pages[idx])
    st64(chk, l1, pte_table(l2))
    if invalidate:
        tlb_cmd(chk, OP_INVALID, SCOPE_ALL, asid_any=True)


def install_second_table(chk, pages):
    """L1B[0] -> L2B plus the identity superpage for the exit block."""
    for idx in sorted(pages):
        st64(chk, L2B + idx * 8, pages[idx])
    st64(chk, L1B + 0 * 8, pte_table(L2B))
    st64(chk, L1B + 3 * 8, pte_super(0))


def arm_fault(chk):
    """Zero the fault counter before the access that must fault."""
    chk.s.e(*load_rd(RD_FAULTS, 0))


def a_fault_count(chk, n):
    """The handler must have run exactly `n` times (no silent fall-through)."""
    a_eq(chk, chk.s, RD_FAULTS, n, "the fault handler ran %d time(s)" % n)


def set_handler(chk, words):
    """Install this check's handler as the current run mode monitor's vector.

    `hmon`: `cfx_hmon`'s hypv row (unchanged shape). `smon`/`umon`: the
    monitor's **own mode row** (`cg2` supv / `cg0` user) plus
    `switch_run_mode = hypv`, so the synchronous exception entered from
    supv/user runs the handler in hypv as that monitor (`DADAO-12`
    steps 5-6; same shape as `common/env-umon`'s fail-closed vector). The
    handler then reads its own `cg4` (self) and resumes with `escape`.
    """
    chk.s.e(*load_rd(22, BODY_BASE + HAND_OFF))
    chk.s.e(P.cfx2rc(monitor_cfx(), MODE_ROW[MODE], EXCP_VECTOR_RC, 22))
    if MODE != "hmon":
        # 处理程序留在**触发模式**（supv/user）：这样它用到的 cfx 掩码/委派与
        # body 完全相同（环境已按该模式行打开），不需要 hypv 行的额外授权。
        chk.s.e(*load_rd(23, MODE_CODE[MODE]))
        chk.s.e(P.cfx2rc(monitor_cfx(), MODE_ROW[MODE], SWITCH_MODE_RC, 23))
    chk.handlers = {HAND_OFF: words}


def unexpected_fault(chk):
    """Any exception on a success-path check is a failure."""
    chk.expect = ("none", None)
    h = P.Seq()
    code = chk.code("no exception expected")
    _fail_exit(chk, h, code)     # restores PTBR/PTW first: a fault may arrive
    return h.resolve()           # with the TLB bypassed or another table live


def fault_handler(chk, cls, sub, info=None, resume=True, post=None,
                  cause_ip=None):
    """Assert the fault frame, then resume after the faulting instruction.

    Two forms (`DADAO-12`):

      * `cls == "PTWFAULT"`, `sub` = a `cfx_ptw cg8 rc4` detail symbol
        (`MISSDGP`, `NHPERM`, `PTWACCERR`, ...): `cause_id == 1 << 15` and the
        detail register is exactly `1 << SUB_BIT[sub]`;
      * `cls` = a non-PTW sync cause (`CFXMEM`, `CFXREG`, `ILLI`), `sub = None`:
        `cause_id == 1 << index`.

    `cause_ip` (optional) pins `excp_cause_ip`; it is how a case proves the
    faulting IP really sits where the check claims (e.g. inside the PTW-mapped
    memory-window page).
    """
    if cls == "PTWFAULT":
        if sub not in SUB_BIT:
            raise SystemExit("ptw_carrier_tlb: %r is not a PTW detail symbol"
                             % (sub,))
        want = CAUSE[cls]
    else:
        if sub is not None:
            raise SystemExit("ptw_carrier_tlb: %s must not carry a PTW detail"
                             % cls)
        want = CAUSE[cls]
    chk.expect = (cls, sub)
    if sub is None:
        what = "cause == %s" % cls
    else:
        what = "cause == PTWFAULT (detail %s bit %d)" % (sub, SUB_BIT[sub])
    h = P.Seq()
    h.e(P.add_si(RD_FAULTS, 1))         # entry counter (asserted by the body)
    h.e(P.cfx2rd(monitor_cfx(), 4, CAUSE_ID_RC, RD_CID))
    h.e(P.cfx2rd(monitor_cfx(), 4, CAUSE_INFO_RC, RD_INFO))
    h.e(P.cfx2rd(monitor_cfx(), 4, CAUSE_IP_RC, RD_IP))
    a_eq(chk, h, RD_CID, want, what)
    a_masked(chk, h, RD_CID, RESERVED, 0,
             "cause_id reserved bits ([31:16]/[63:32]) == 0")
    if sub is not None:
        h.e(P.cfx2rd(PTW_HA, 8, 4, RD_DETAIL))
        a_eq(chk, h, RD_DETAIL, sub_one_hot(sub),
             "cfx_ptw cg8 rc4 == %s alone" % sub)
    if info is not None:
        a_eq(chk, h, RD_INFO, info, "cause_info == 0x%x" % info)
    if cause_ip is not None:
        a_eq(chk, h, RD_IP, cause_ip, "cause_ip == 0x%x" % cause_ip)
    if post:
        h.e(*post)
    if resume:
        h.e(P.cfx2rd(monitor_cfx(), 4, 3, RD_SCRATCH))
        h.e(P.add_si(RD_SCRATCH, 4))
        h.e(P.cfx2rc(monitor_cfx(), 5, 3, RD_SCRATCH))
        h.e(P.escape(monitor_cfx(), 0))  # cg5 rc3 = cause ip + 4, imms18 = 0
    else:
        _fail_exit(chk, h, 0)           # verdict reached: restore, then pass
    return h.resolve()


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------

CASES = []       # [(case_no, case_id, name, desc, builder)]


def case(no, case_id, name, desc):
    def deco(fn):
        CASES.append((no, case_id, name, desc, fn))
        return fn
    return deco


def _new(no, case_id, label, desc):
    return Check(no, case_id, label, desc)


def _finish(chk):
    """Epilogue: hand the address space back, dump the signature, then pass."""
    if chk.sig_want:
        _restore_identity(chk.s)
        SIG.dump(chk.s, SIG_BUF, len(chk.sig_want))
        chk.s.e(*P.exit_seq(0))
        chk.s.e(P.jump_rel(0))
        return chk
    _fail_exit(chk, chk.s, 0)
    return chk


def sig_begin(chk):
    """预填签名区（`SIG_BEGIN`）；每镜像调用一次，放在第一次改页表之前。"""
    SIG.begin(chk.s, SIG_BUF, SIG_PREFILL)


def sig_obs(chk, rd, want):
    """追加一个签名观测点（`SIGUPD rd`）并登记期望值（host 侧 `signature.compare`）。"""
    SIG.upd(chk.s, rd)
    chk.sig_want.append(want)


# -- 001: fill then hit -----------------------------------------------------
@case(1, "arch-ptw-001", "tlb_fill_hit", "fill on the first access, hit on the second")
def _c001(no, cid):
    c = _new(no, cid, "fill_hit", "same page twice: miss+fill, then hit")
    record_baseline(c)
    st64(c, DA, MARK1)
    install_table(c, {0: pte_leaf(DA)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "1st access (walk+fill) reads the marker")
    ld_va(c, VA0, rd=6)
    a_eq(c, c.s, 6, MARK1, "2nd access (hit) reads the same marker")
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    return [_finish(c)]


# -- 002: a hit does not re-read the PTE ------------------------------------
@case(2, "arch-ptw-002", "tlb_hit_no_pte_reread",
      "editing the PTE without an invalidate is not observed (TLB-07)")
def _c002(no, cid):
    c = _new(no, cid, "hit_no_reread", "PTE PPN edited between two accesses")
    sig_begin(c)
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    install_table(c, {0: pte_leaf(DA)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "1st access fills from the PTE (PA_A)")
    sig_obs(c, 5, MARK1)                       # 填充：1st 访问读到 PA_A
    st64(c, L2A + 0, pte_leaf(DB))          # a walk would now yield PA_B
    ld_va(c, VA0, rd=6)
    a_eq(c, c.s, 6, MARK1, "2nd access still reads PA_A: the hit did not re-read the PTE")
    sig_obs(c, 6, MARK1)                       # 命中：PTE 已改，2nd 仍读 PA_A
    ld64(c, L2A + 0, rd=7)
    sig_obs(c, 7, pte_leaf(DB))             # 页表确已改成 PA_B（命中不是靠表没改）
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    return [_finish(c)]


# -- 003: invalid + VA ------------------------------------------------------
@case(3, "arch-ptw-003", "tlb_invalid_va",
      "invalid+VA drops the page containing start only (TLB-23)")
def _c003(no, cid):
    c = _new(no, cid, "invalid_va", "two cached pages, invalidate the first by VA")
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    st64(c, DC, MARK3)
    st64(c, DD, MARK4)
    install_table(c, {0: pte_leaf(DA), 1: pte_leaf(DB)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "page X filled (PA_A)")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK2, "page Y filled (PA_B)")
    st64(c, L2A + 0, pte_leaf(DC))          # walk for X would now give PA_C
    st64(c, L2A + 8, pte_leaf(DD))          # walk for Y would now give PA_D
    tlb_cmd(c, OP_INVALID, SCOPE_VA, asid_any=True, start=VA0 + 0x40)
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK3, "page X re-walked (entry deleted, new PTE visible)")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK2, "page Y still hits its entry (out of the VA scope)")
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    return [_finish(c)]


# -- 004: invalid + range, illegal operands, scope=all ---------------------
@case(4, "arch-ptw-004", "tlb_invalid_range",
      "invalid+range intersects one page; illegal operands are CFXREG")
def _c004(no, cid):
    out = []

    # (a) range overlapping X only
    c = _new(no, cid, "range_hit", "range [0x8000,0x10000) overlaps page X only")
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    st64(c, DC, MARK3)
    st64(c, DD, MARK4)
    install_table(c, {0: pte_leaf(DA), 1: pte_leaf(DB)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "page X filled (PA_A)")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK2, "page Y filled (PA_B)")
    st64(c, L2A + 0, pte_leaf(DC))
    st64(c, L2A + 8, pte_leaf(DD))
    tlb_cmd(c, OP_INVALID, SCOPE_RANGE, asid_any=True,
            start=0x8000, size=0x8000)
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK3, "page X intersected by the range -> re-walked")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK2, "page Y outside the range -> still a hit")
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    out.append(_finish(c))

    # (b) range with size = 0 => CFXREG, and no entry is dropped
    c = _new(no, cid, "range_size0_cfxreg", "range && size == 0 => CFXREG (TLB-24)")
    st64(c, DA, MARK1)
    st64(c, DC, MARK3)
    install_table(c, {0: pte_leaf(DA)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "page X filled (PA_A)")
    st64(c, L2A + 0, pte_leaf(DC))
    tlb_reg(c, TLB_START_RC, VA0)
    tlb_reg(c, TLB_SIZE_RC, 0)
    set_handler(c, fault_handler(
        c, "CFXREG", None,
        info=P.cfx2rc(PTW_HA, TLB_CG, TLB_CONTROL_RC, CREG)))
    arm_fault(c)
    tlb_reg(c, TLB_CONTROL_RC, (OP_INVALID & 3) | ((SCOPE_RANGE & 3) << 2))
    a_fault_count(c, 1)
    ld_va(c, VA0, rd=6)
    a_eq(c, c.s, 6, MARK1, "the rejected command dropped nothing (still a hit)")
    out.append(_finish(c))

    # (c) scope = 11 (reserved) => CFXREG
    c = _new(no, cid, "scope_reserved_cfxreg", "scope == 11 => CFXREG (TLB-24)")
    st64(c, DA, MARK1)
    st64(c, DC, MARK3)
    install_table(c, {0: pte_leaf(DA)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "page X filled (PA_A)")
    st64(c, L2A + 0, pte_leaf(DC))
    set_handler(c, fault_handler(
        c, "CFXREG", None,
        info=P.cfx2rc(PTW_HA, TLB_CG, TLB_CONTROL_RC, CREG)))
    arm_fault(c)
    tlb_reg(c, TLB_CONTROL_RC, (OP_INVALID & 3) | ((SCOPE_RESERVED & 3) << 2))
    a_fault_count(c, 1)
    ld_va(c, VA0, rd=6)
    a_eq(c, c.s, 6, MARK1, "the rejected command dropped nothing (still a hit)")
    out.append(_finish(c))

    # (d) scope = all ignores start/size
    c = _new(no, cid, "scope_all", "scope=all invalidates both pages ignoring start/size")
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    st64(c, DC, MARK3)
    st64(c, DD, MARK4)
    install_table(c, {0: pte_leaf(DA), 1: pte_leaf(DB)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "page X filled (PA_A)")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK2, "page Y filled (PA_B)")
    st64(c, L2A + 0, pte_leaf(DC))
    st64(c, L2A + 8, pte_leaf(DD))
    tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True,
            start=0x3FFF_FFFF_F000, size=0x1000)   # junk window, ignored
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK3, "page X re-walked (all)")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK4, "page Y re-walked too (start/size ignored)")
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    out.append(_finish(c))
    return out


# -- 005: ASID_ANY and G ---------------------------------------------------
@case(5, "arch-ptw-005", "tlb_asid_g",
      "ASID_ANY=0 leaves G entries, ASID_ANY=1 takes them, G is cross-ASID")
def _c005(no, cid):
    out = []

    # (a) ASID_ANY = 0: the G entry survives, the G=0 entry goes
    c = _new(no, cid, "asid_any0_keeps_g", "ASID_ANY=0 with current ASID 0")
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    st64(c, DC, MARK3)
    st64(c, DD, MARK4)
    install_table(c, {0: pte_leaf(DA), 1: pte_leaf(DB, g=True)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "G=0 entry filled (PA_A)")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK2, "G=1 entry filled (PA_B)")
    st64(c, L2A + 0, pte_leaf(DC))
    st64(c, L2A + 8, pte_leaf(DD, g=True))
    tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=False)
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK3, "G=0 / matching ASID entry deleted -> re-walk")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK2, "G=1 entry not touched by ASID_ANY=0")
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    out.append(_finish(c))

    # (b) ASID_ANY = 1: both go
    c = _new(no, cid, "asid_any1_takes_g", "ASID_ANY=1 includes G entries")
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    st64(c, DC, MARK3)
    st64(c, DD, MARK4)
    install_table(c, {0: pte_leaf(DA), 1: pte_leaf(DB, g=True)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "G=0 entry filled (PA_A)")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK2, "G=1 entry filled (PA_B)")
    st64(c, L2A + 0, pte_leaf(DC))
    st64(c, L2A + 8, pte_leaf(DD, g=True))
    tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True)
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK3, "G=0 entry deleted -> re-walk")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK4, "G=1 entry deleted too -> re-walk")
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    out.append(_finish(c))

    # (c) G is reused across ASIDs, G=0 is not
    c = _new(no, cid, "g_cross_asid", "ASID 1: G=0 misses, G=1 hits (TLB-05)")
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    st64(c, DC, MARK3)
    st64(c, DD, MARK4)
    install_table(c, {0: pte_leaf(DA), 1: pte_leaf(DB, g=True)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "G=0 entry filled at ASID 0 (PA_A)")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK2, "G=1 entry filled at ASID 0 (PA_B)")
    st64(c, L2A + 0, pte_leaf(DC))
    st64(c, L2A + 8, pte_leaf(DD, g=True))
    set_asid(c, 1)
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK3, "ASID 1: the G=0 entry does not match -> re-walk")
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK2, "ASID 1: the G=1 entry matches -> still PA_B")
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    out.append(_finish(c))
    return out


# -- 006: clean writes A/D back and keeps; invalid does neither ------------
@case(6, "arch-ptw-006", "tlb_clean_ad",
      "clean: A/D OR'd back + entry kept; invalid: no write-back + deleted")
def _c006(no, cid):
    c = _new(no, cid, "clean_vs_invalid", "page X cleaned, page Y invalidated")
    sig_begin(c)
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    st64(c, DC, MARK3)
    install_table(c, {0: pte_leaf(DA, a=False, d=False),
                      1: pte_leaf(DB, a=False, d=False)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "page X read (A pending)")
    st_va(c, VA0, MARK4)
    ld64(c, L2A + 0, rd=6)
    a_eq(c, c.s, 6, pte_leaf(DA, a=False, d=False),
         "access alone never writes the PTE back (A/D still 0)")
    sig_obs(c, 6, pte_leaf(DA, a=False, d=False))   # clean 前的 PTE（A/D=0）
    tlb_cmd(c, OP_CLEAN, SCOPE_VA, asid_any=True, start=VA0)
    ld64(c, L2A + 0, rd=6)
    a_eq(c, c.s, 6, pte_leaf(DA, a=True, d=True),
         "clean OR'd A=1/D=1 into the PTE (other fields kept)")
    sig_obs(c, 6, pte_leaf(DA, a=True, d=True))     # clean 回写后的 PTE（A/D=1）
    st64(c, L2A + 0, pte_leaf(DC))
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK4, "clean kept the entry (still the old PA_A copy)")
    st_va(c, VA1, MARK4)
    tlb_cmd(c, OP_INVALID, SCOPE_VA, asid_any=True, start=VA1)
    ld64(c, L2A + 8, rd=6)
    a_eq(c, c.s, 6, pte_leaf(DB, a=False, d=False),
         "invalid does not write A/D back")
    sig_obs(c, 6, pte_leaf(DB, a=False, d=False))   # invalid 不回写（A/D 仍 0）
    st64(c, L2A + 8, pte_leaf(DC))
    ld_va(c, VA1, rd=6)
    a_eq(c, c.s, 6, MARK3, "invalid deleted the entry -> re-walk to PA_C")
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    return [_finish(c)]


# -- 007: flush writes back + deletes --------------------------------------
@case(7, "arch-ptw-007", "tlb_flush_ad",
      "flush: A/D back + delete (ADWBFAIL is not exercised: DIV-04)")
def _c007(no, cid):
    out = []

    # (a) normal flush
    c = _new(no, cid, "flush_ok", "flush writes A/D back and deletes the entry")
    sig_begin(c)
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    install_table(c, {0: pte_leaf(DA, a=False, d=False)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "page read (A pending)")
    st_va(c, VA0, MARK3)
    tlb_cmd(c, OP_FLUSH, SCOPE_VA, asid_any=True, start=VA0)
    ld64(c, L2A + 0, rd=6)
    a_eq(c, c.s, 6, pte_leaf(DA, a=True, d=True),
         "flush OR'd A=1/D=1 into the PTE")
    sig_obs(c, 6, pte_leaf(DA, a=True, d=True))     # flush 回写后的 PTE
    st64(c, L2A + 0, pte_leaf(DB))
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK2, "flush deleted the entry -> re-walk to PA_B")
    sig_obs(c, 5, MARK2)                               # 删除后重走页表读到 PA_B
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    out.append(_finish(c))
    return out


# -- 008: PTBR / ASID / ptw_enable writes do not invalidate ----------------
@case(8, "arch-ptw-008", "tlb_no_implicit_invalidate",
      "writing PTBR (same/other), ASID, ptw_enable=1 keeps the entry (TLB-29)")
def _c008(no, cid):
    c = _new(no, cid, "no_implicit_invalidate", "four register writes, then an explicit invalid")
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    st64(c, L2A + 0, pte_leaf(DA))
    st64(c, PT_L1 + 0 * 8, pte_table(L2A))
    install_second_table(c, {0: pte_leaf(DB)})
    tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True)
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "entry filled from PT_L1 (PA_A)")
    set_ptbr(c, PT_L1)
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "PTBR := same value keeps the entry")
    set_ptbr(c, L1B)
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "PTBR := another table keeps the entry (no walk happened)")
    set_asid(c, 0)
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "ASID := same value keeps the entry")
    set_ptw(c, True)
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "ptw_enable := 1 keeps the entry")
    tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True)
    ld_va(c, VA0, rd=6)
    a_eq(c, c.s, 6, MARK2, "the explicit invalidate is what makes PTBR take effect")
    set_ptbr(c, PT_L1)
    tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True)
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    return [_finish(c)]


# -- 009: ptw_enable = 0 => CFXMEM (no bitmap bit), TLB bypassed -----------
@case(9, "arch-ptw-009", "ptw_off_direct_cfxmem",
      "ptw_enable=0: CFXMEM alone (no bitmap bit), no TLB lookup, no fill")
def _c009(no, cid):
    out = []

    # (a) an existing entry is not consulted with PTW off
    c = _new(no, cid, "ptw_off_bypasses_tlb", "a cached page still faults with PTW off")
    st64(c, DA, MARK1)
    install_table(c, {0: pte_leaf(DA)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "page cached with PTW on")
    set_ptw(c, False)
    set_handler(c, fault_handler(c, "CFXMEM", None, info=VA0,
                                post=load_rd(CREG, 1) + [P.cfx2rc(
                                    PTW_HA, PTW_ENABLE_CG, PTW_ENABLE_RC,
                                    CREG)]))
    arm_fault(c)
    ld_va(c, VA0, rd=5)
    a_fault_count(c, 1)
    out.append(_finish(c))

    # (b) a never-touched page: no entry, no A/D update, later walk is fresh
    c = _new(no, cid, "ptw_off_no_entry", "bypass leaves PTE A/D at 0 and fills nothing")
    st64(c, DB, MARK2)
    st64(c, DC, MARK3)
    install_table(c, {1: pte_leaf(DB, a=False, d=False)})
    set_ptw(c, False)
    set_handler(c, fault_handler(c, "CFXMEM", None, info=VA1,
                                post=load_rd(CREG, 1) + [P.cfx2rc(
                                    PTW_HA, PTW_ENABLE_CG, PTW_ENABLE_RC,
                                    CREG)]))
    arm_fault(c)
    ld_va(c, VA1, rd=5)
    a_fault_count(c, 1)
    ld64(c, L2A + 8, rd=6)
    a_eq(c, c.s, 6, pte_leaf(DB, a=False, d=False),
         "the bypassed access created no entry and updated no A/D bit")
    st64(c, L2A + 8, pte_leaf(DC))
    ld_va(c, VA1, rd=5)
    a_eq(c, c.s, 5, MARK3, "with PTW back on the access walks to the new PTE")
    out.append(_finish(c))
    return out


# -- 010: ptw_enable = 1 with an unmapped page -----------------------------
@case(10, "arch-ptw-010", "ptw_on_unmapped",
      "L1/L2 P=0: PTWFAULT + cg8 rc4 MISSDGP (data) / MISSIGP (fetch)")
def _c010(no, cid):
    out = []

    c = _new(no, cid, "data_unmapped", "read of an unmapped page")
    install_table(c, {})                    # L2 entry 2 stays P=0
    set_handler(c, fault_handler(c, "PTWFAULT", "MISSDGP", info=VA2))
    arm_fault(c)
    ld_va(c, VA2, rd=5)
    a_fault_count(c, 1)
    out.append(_finish(c))

    c = _new(no, cid, "fetch_unmapped", "fetch of an unmapped page")
    install_table(c, {})
    set_handler(c, fault_handler(c, "PTWFAULT", "MISSIGP", info=VA2,
                                resume=False))
    jump_va(c, VA2)
    _fail_exit(c, c.s, c.code("the fetch must fault"))
    out.append(c)
    return out


# -- 011: page permission failures => permission bitmap bits -------------
@case(11, "arch-ptw-011", "perm_denied_cfxperm",
      "HSJU / R / W / X: each missing bit gives its own bitmap sub-cause")
def _c011(no, cid):
    """Permission vectors, one check per mode-specific page-access rule.

    `DADAO-12`: only the **current run mode's** HSJU bit is
    required (no implicit H-covers-S / S-covers-U widening), and R/W/X are
    orthogonal; when both are violated the HSJU bit wins. The H axis
    (`NHPERM`) is what hypv needs; supv adds the S axis (`NSPERM`) and user the
    U axis (`NUPERM`), each combined with R/W/X. Jail is out of scope (user
    ruling 2026-11-22).
    """
    out = []

    def deny(label, desc, sub, pte, access):
        """One denied access: handler asserts the sub-cause, body counts it."""
        c = _new(no, cid, label, desc)
        st64(c, DA, MARK1)
        install_table(c, {0: pte})
        if access == "fetch":
            set_handler(c, fault_handler(c, "PTWFAULT", sub, info=VA0, resume=False))
            jump_va(c, VA0)
            _fail_exit(c, c.s, c.code("the fetch must fault"))
            out.append(c)
            return
        set_handler(c, fault_handler(c, "PTWFAULT", sub, info=VA0))
        arm_fault(c)
        if access == "store":
            st_va(c, VA0, MARK2)
        else:
            ld_va(c, VA0, rd=5)
        a_fault_count(c, 1)
        out.append(_finish(c))

    def allow(label, desc, pte):
        """One allowed access: proves the mask is not over-restrictive."""
        c = _new(no, cid, label, desc)
        record_baseline(c)
        st64(c, DA, MARK1)
        install_table(c, {0: pte})
        set_handler(c, unexpected_fault(c))
        ld_va(c, VA0, rd=5)
        a_eq(c, c.s, 5, MARK1, desc)
        assert_no_new_fault(c)
        out.append(_finish(c))

    if MODE == "hmon":
        # hypv: H is the required bit (`[35] NHPERM`); HSJU wins over R/W/X.
        deny("nwperm", "store to a W=0 page", "NWPERM",
             pte_leaf(DA, w=False), "store")
        deny("nrperm", "load from an R=0 page", "NRPERM",
             pte_leaf(DA, r=False), "load")
        deny("nxperm", "fetch from an X=0 page", "NXPERM",
             pte_leaf(DA, x=False), "fetch")
        deny("nhperm", "load from a page whose HSJU has no H bit", "NHPERM",
             pte_leaf(DA, hsju=0x0), "load")
        deny("nhperm_before_nwperm",
             "W=0 page without H: HSJU is checked before R/W/X", "NHPERM",
             pte_leaf(DA, hsju=0x0, w=False), "store")
    elif MODE == "smon":
        # supv: S is the required bit (`[34] NSPERM`).  H is not required
        # outside hypv; S and U may both be set (the hardware adds no
        # "S excludes U" rule).
        deny("nwperm", "store to a W=0 page (S allowed)", "NWPERM",
             pte_leaf(DA, w=False), "store")
        deny("nrperm", "load from an R=0 page (S allowed)", "NRPERM",
             pte_leaf(DA, r=False), "load")
        deny("nxperm", "fetch from an X=0 page (S allowed)", "NXPERM",
             pte_leaf(DA, x=False), "fetch")
        deny("nsperm", "load from a page whose HSJU has S=0 (H|U only)",
             "NSPERM", pte_leaf(DA, hsju=0x9), "load")
        deny("nsperm_before_nwperm",
             "W=0 page without S: HSJU is checked before R/W/X", "NSPERM",
             pte_leaf(DA, hsju=0x9, w=False), "store")
        allow("s_plus_u_allowed",
              "S=1 and U=1: supv reads a page that also grants user",
              pte_leaf(DA, hsju=HSJU_ALL))
        allow("s_only_allowed",
              "S=1 without H: hypv's H bit is not required in supv",
              pte_leaf(DA, hsju=0x4))
    else:                                            # umon
        # user: U is the required bit (`[32] NUPERM`).  H is not required
        # outside hypv; a kernel page (H|S) must not be reachable from user.
        deny("nwperm", "store to a W=0 page (U allowed)", "NWPERM",
             pte_leaf(DA, w=False), "store")
        deny("nrperm", "load from an R=0 page (U allowed)", "NRPERM",
             pte_leaf(DA, r=False), "load")
        deny("nxperm", "fetch from an X=0 page (U allowed)", "NXPERM",
             pte_leaf(DA, x=False), "fetch")
        deny("nuperm", "load from a page whose HSJU has U=0 (H|S only)",
             "NUPERM", pte_leaf(DA, hsju=0xC), "load")
        deny("nuperm_before_nxperm",
             "X=0 page without U: HSJU is checked before R/W/X", "NUPERM",
             pte_leaf(DA, hsju=0xC, x=False), "fetch")
        allow("u_plus_s_allowed",
              "U=1 and S=1: user reads a page that also grants supv",
              pte_leaf(DA, hsju=HSJU_ALL))
        allow("u_only_allowed",
              "U=1 without H/S: only the current mode's bit is required",
              pte_leaf(DA, hsju=0x1))
    return out


# -- 012: a PTE change needs an explicit invalidate ------------------------
@case(12, "arch-ptw-012", "pte_change_needs_invalidate",
      "edited PTE is invisible until invalid+VA (TLB-07/TLB-18)")
def _c012(no, cid):
    c = _new(no, cid, "edit_then_invalidate", "old mapping, then the new one")
    record_baseline(c)
    st64(c, DA, MARK1)
    st64(c, DB, MARK2)
    install_table(c, {0: pte_leaf(DA)})
    ld_va(c, VA0, rd=5)
    a_eq(c, c.s, 5, MARK1, "the remap is set up (PA_A)")
    st64(c, L2A + 0, pte_leaf(DB))
    ld_va(c, VA0, rd=6)
    a_eq(c, c.s, 6, MARK1, "without an invalidate the old mapping still wins")
    tlb_cmd(c, OP_INVALID, SCOPE_VA, asid_any=True, start=VA0)
    ld_va(c, VA0, rd=6)
    a_eq(c, c.s, 6, MARK2, "after invalid+VA the new mapping takes effect")
    assert_no_new_fault(c)
    set_handler(c, unexpected_fault(c))
    return [_finish(c)]


# -- 013: VA[47:42] != 0 bypasses PTW/TLB ----------------------------------
@case(13, "arch-ptw-013", "cfx_space_bypasses_ptw",
      "cfx-internal space: cfx_pmem SRAM works with an all-zero table; reserved cfx => CFXMEM")
def _c013(no, cid):
    out = []

    # (a) positive: cfx_pmem SRAM with PTW on and an all-zero page table
    c = _new(no, cid, "pmem_bypass", "ld/st to cfx_pmem SRAM, L1 all zero")
    sig_begin(c)
    record_baseline(c)
    st64(c, DA, MARK1)
    set_handler(c, unexpected_fault(c))
    for idx in range(4):
        st64(c, L1B + idx * 8, 0)
    tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True)
    set_ptbr(c, L1B)                        # deliberately empty
    ld64(c, PMEM_SRAM, rd=5)
    a_eq(c, c.s, 5, 0, "cfx_pmem SRAM read with an all-zero page table")
    st64(c, PMEM_SRAM, MARK1)
    ld64(c, PMEM_SRAM, rd=6)
    a_eq(c, c.s, 6, MARK1, "cfx_pmem SRAM write/read-back with an all-zero page table")
    assert_no_new_fault(c)
    set_ptbr(c, PT_L1)                     # 签名区/退出块要靠恒等表
    tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True)
    sig_obs(c, 6, MARK1)                       # 旁路窗口写入后回读（与 RTL 同一值）
    out.append(_finish(c))

    # (b) negative with PTW on: reserved cfx => CFXMEM (no bitmap bit).
    # The handler resumes (`+4`), so the frame can be read back and recorded in
    # the signature stream (three-way: the RTL carrier records the same two
    # values from its `cfx_hmon cg5` frame through the fixed ROM slots).
    c = _new(no, cid, "reserved_cfx_ptw_on", "ld from a reserved cfx (PTW on)")
    sig_begin(c)
    record_baseline(c)
    st64(c, DA, MARK1)
    set_handler(c, fault_handler(c, "CFXMEM", None, info=RESERVED_CFX))
    arm_fault(c)
    ld_va(c, RESERVED_CFX, rd=5)
    a_fault_count(c, 1)
    read_cause(c, rd=5)
    sig_obs(c, 5, CAUSE["CFXMEM"])           # 低位 cause：CFXMEM
    c.s.e(P.cfx2rd(monitor_cfx(), 4, CAUSE_INFO_RC, rd=6))
    sig_obs(c, 6, RESERVED_CFX)              # cause_info = 访问地址
    out.append(_finish(c))

    # (c) negative with PTW off: identical semantics
    c = _new(no, cid, "reserved_cfx_ptw_off", "ld from a reserved cfx (PTW off)")
    set_ptw(c, False)
    set_handler(c, fault_handler(c, "CFXMEM", None, info=RESERVED_CFX,
                                resume=False))
    arm_fault(c)
    ld_va(c, RESERVED_CFX, rd=5)
    _fail_exit(c, c.s, c.code("the reserved-cfx access must fault"))
    out.append(c)
    return out


# -- 015: ILLI at an IP inside the memory window ---------------------------
# 判据（`sdd/spec/DADAO-12`、`contract-see`、`sdd/data/opcodes.yaml`、
# 015：reserved cfxha 的 `trap` 在**内存窗口页内取指执行** ⇒
# `ILLI`，`cause_info` = 该 `trap` 的 32 位编码（非 0、非访存地址），
# `cause_ip` = 窗口内的指令地址；同一站点 reserved cfx 的普通 `ld` ⇒
# `CFXMEM`、`cause_info` = 访存地址（对比面）。与 `ptw_sig.S` 的 `PTW_CASE=15`
# 同一组触发方式。
VA_P = 5 << 29                   # L1[5]: VA[47:42] == 0, PTW-mapped
L2P = 0x3FF5_0000                # L2 for L1[5] (64 KiB aligned, in RAM)
STUB_PA = 0x2E00_0000            # 64 KiB RAM page holding the stub
RESERVED_HA = 6                  # 保留 cfxha 集合最小值（DADAO-12）
TRAP_WORD = P.trap(RESERVED_HA, 0)   # 触发 ILLI 的指令本身（cause_info）


def _write_words(c, pa, words):
    """把 32 位指令字写到物理地址 `pa`（经恒等映射的 PA 别名）。"""
    ws = list(words)
    if len(ws) % 2:
        ws.append(P.swym())
    for i in range(0, len(ws), 2):
        st64(c, pa + 4 * i, (ws[i] << 32) | ws[i + 1])


def _stub(c, words, fall):
    """把 `words` 装到 STUB_PA（经 VA_P 映射后取指）。"""
    _write_words(c, STUB_PA, list(words) + P.exit_seq(fall))


def _map_va_p(c):
    """Map VA_P -> STUB_PA: L1[5] -> an L2 table, L2[0] -> the 64 KiB leaf."""
    st64(c, L2P + 0, pte_leaf(STUB_PA))
    st64(c, PT_L1 + 5 * 8, pte_table(L2P))


@case(15, "arch-ptw-015", "illi_insn_word_window",
      "ILLI at a memory-window IP: cause_info = the instruction word")
def _c015(no, cid):
    out = []

    # (a) ILLI：stub 首指令 = reserved cfxha 的 trap（与 ptw_sig.S 一致）
    c = _new(no, cid, "illi_insn_word_window",
             "ILLI at a memory-window IP: cause_info = the instruction word")
    _map_va_p(c)
    fall = c.code("the trap into the reserved cfx must fault")
    _stub(c, [TRAP_WORD], fall)
    tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True)
    set_handler(c, fault_handler(c, "ILLI", None, info=TRAP_WORD,
                                resume=False, cause_ip=VA_P))
    arm_fault(c)
    jump_va(c, VA_P)
    _fail_exit(c, c.s, fall)
    out.append(c)

    # (b) 对比面：同一窗口页里 reserved cfx 的普通 ld ⇒ CFXMEM + 访存地址
    c = _new(no, cid, "reserved_cfx_mem_window",
             "ld from a reserved cfx at a memory-window IP: CFXMEM + address")
    _map_va_p(c)
    fall = c.code("the load from the reserved cfx must fault")
    # stub: 先把 reserved cfxha 地址装进 rb4，再 ld.o rd5, [rb4, 0]
    addr_load = load_rb(4, RESERVED_CFX)
    _stub(c, addr_load + [P.ld_o(5, 4, 0)], fall)
    tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True)
    set_handler(c, fault_handler(c, "CFXMEM", None, info=RESERVED_CFX,
                                resume=False,
                                cause_ip=VA_P + 4 * len(addr_load)))
    arm_fault(c)
    jump_va(c, VA_P)
    _fail_exit(c, c.s, fall)
    out.append(c)
    return out


# ---------------------------------------------------------------------------
# 超页 / 小页缺失路径（`cg8 rc4` bit1–3/5–7）
#
# 四类触发条件（`sdd/spec/DADAO-12` 二级/三级/四级/五级；数值全部由
# `ptw_geometry` 从同节解析）各给「数据」「取指」两条：
#
#   super_miss  L1 `P = 0`、`SP = 1`            ⇒ `MISSDSP` / `MISSISP`
#   super_frag  L1 `P = 1`、`SP = 1`、SPF 位=0  ⇒ `MISSDSPF` / `MISSISPF`
#   page_frag   L2 `P = 1`、GPF 位 = 0          ⇒ `MISSDGPF` / `MISSIGPF`
#
# `page_miss`（`MISSDGP`/`MISSIGP`）已由 `arch-ptw-010` 覆盖，本组只补缺口。
# 每个检查断言：`excp_cause_id == PTWFAULT(1<<15)`（⇒ `CFXMEM`/`CFXPERM` 为 0）、
# `cg8 rc4` 恰好该位 one-hot、`cause_info` == 访问 VA、故障只发生一次。
# ---------------------------------------------------------------------------
def _super_pte(present, frag=None):
    """`SS_L1` 的超页 PTE；`frag` = 要清 0 的 SPF 片段 VA。"""
    frags = GEO.frags("SPF", frag) if frag is not None else GEO.frags("SPF")
    pte = pte_super(0, frags=frags)
    return pte if present else pte & ~PTE_P


def _fault_data(no, cid, label, what, sub, va, pte=None, table=None):
    """数据侧：先装页表/PTE，再访问 `va`，断言细节位与 `cause_info`。"""
    c = _new(no, cid, label, "load from %s" % what)
    if table is not None:
        install_table(c, table)
    else:
        st64(c, PT_L1 + SS_L1 * 8, pte)
        tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True)
    set_handler(c, fault_handler(c, "PTWFAULT", sub, info=va))
    arm_fault(c)
    ld_va(c, va, rd=5)
    a_fault_count(c, 1)
    return _finish(c)


def _fault_fetch(no, cid, label, what, sub, va, pte=None, table=None):
    """取指侧：同样的页表状态，从 `va` 取指 ⇒ 该细节位；`jump` 不故障即失败。"""
    c = _new(no, cid, label, "fetch from %s" % what)
    if table is not None:
        install_table(c, table)
    else:
        st64(c, PT_L1 + SS_L1 * 8, pte)
        tlb_cmd(c, OP_INVALID, SCOPE_ALL, asid_any=True)
    set_handler(c, fault_handler(c, "PTWFAULT", sub, info=va, resume=False))
    arm_fault(c)
    jump_va(c, va)
    _fail_exit(c, c.s, c.code("the fetch must fault"))
    return c


@case(16, "arch-ptw-016", "ptw_data_super_miss",
      "data: L1 P=0, SP=1 => PTWFAULT + MISSDSP (superpage missing)")
def _c016(no, cid):
    return [_fault_data(no, cid, "data_super_miss",
                        "a superpage with P=0, SP=1",
                        GEO.missing_symbol("super_miss", "data"), SS_VA,
                        pte=_super_pte(present=False))]


@case(17, "arch-ptw-017", "ptw_data_super_frag_miss",
      "data: L1 P=1, SP=1, SPF bit of the VA fragment = 0 => MISSDSPF")
def _c017(no, cid):
    return [_fault_data(no, cid, "data_super_frag_miss",
                        "a superpage whose SPF bit is 0",
                        GEO.missing_symbol("super_frag", "data"), SS_VA,
                        pte=_super_pte(present=True, frag=SS_VA))]


@case(18, "arch-ptw-018", "ptw_data_page_frag_miss",
      "data: L2 P=1, GPF bit of the VA fragment = 0 => MISSDGPF")
def _c018(no, cid):
    pte = pte_leaf(DA, frags=GEO.frags("GPF", PF_VA))
    return [_fault_data(no, cid, "data_page_frag_miss",
                        "a 64 KiB page whose GPF bit is 0",
                        GEO.missing_symbol("page_frag", "data"), PF_VA,
                        table={0: pte})]


@case(19, "arch-ptw-019", "ptw_fetch_super_miss",
      "fetch: L1 P=0, SP=1 => PTWFAULT + MISSISP (superpage missing)")
def _c019(no, cid):
    return [_fault_fetch(no, cid, "fetch_super_miss",
                         "a superpage with P=0, SP=1",
                         GEO.missing_symbol("super_miss", "fetch"), SS_VA,
                         pte=_super_pte(present=False))]


@case(20, "arch-ptw-020", "ptw_fetch_super_frag_miss",
      "fetch: L1 P=1, SP=1, SPF bit of the VA fragment = 0 => MISSISPF")
def _c020(no, cid):
    return [_fault_fetch(no, cid, "fetch_super_frag_miss",
                         "a superpage whose SPF bit is 0",
                         GEO.missing_symbol("super_frag", "fetch"), SS_VA,
                         pte=_super_pte(present=True, frag=SS_VA))]


@case(21, "arch-ptw-021", "ptw_fetch_page_frag_miss",
      "fetch: L2 P=1, GPF bit of the VA fragment = 0 => MISSIGPF")
def _c021(no, cid):
    pte = pte_leaf(DA, frags=GEO.frags("GPF", PF_VA))
    return [_fault_fetch(no, cid, "fetch_page_frag_miss",
                         "a 64 KiB page whose GPF bit is 0",
                         GEO.missing_symbol("page_frag", "fetch"), PF_VA,
                         table={0: pte})]


# ---------------------------------------------------------------------------
# 022/023：monitor 异常帧的连续进入与嵌套进入
#
# 判据来源（不按平台输出反推）：
#   * `sdd/spec/DADAO-12` 第 3/4/5/6 步：计数（`trap_num` / `excp_sync_num`）、
#     入口记录 `cg4 rc0`–`rc5`（prev run mode / prev cfx code / cause ip /
#     prev intr mask / cause id / cause info）与出口意图 `cg5 rc0`–`rc3`；
#   * `sdd/spec/DADAO-12`：`escape` 取 `cg5 rc3` 返回、`cg7 rc5` 递增；
#   * `sdd/spec/DADAO-12`「异常嵌套由软件解决」：硬件只有单帧，同 cfx 再次进入
#     会覆盖上一次的现场；软件须先快照再恢复（LIFO）。
#
# 两个 case 都在 hmon 模式（QEMU/gem5 的 step5 把 body 以 cfx_hmon / hypv 交付；
# RTL 的 BootROM 以 cfx_power 交付，见 `ptw_sig.S` 的 `DELIVERY_CFX`）。smon/umon
# 的排除原因见 `tdd/arch/modes.yaml`。
def mon():
    """当前运行模式的 monitor cfx（hmon→3、smon→2、umon→0）。"""
    return monitor_cfx()


FRAME_PA = 0x2700_0000           # 记录区的物理页（64 KiB 对齐，PA RAM 内）
FRAME_REC = 0x2_0000             # 记录区的 VA（两个载体同址：L2[2] 指向 FRAME_PA）
FRAME_STRIDE = 0x80              # 每层帧记录 10 个字（0x50）+ 余量
FRAME_MASK = 0x0000_0000_0000_005A   # 探针写入 monitor `cg15 rc2` 的非复位值
# 交付时 body 的当前 cfx（`excp_prev_cfx_code` 的期望）：step5 固件的 hmon
# 阶段 `jump` 到 ENTRY 而不改 cfx ⇒ body 以 cfx_hmon 运行（`tdd/ee-vast/
# hmon_vast.S`）。RTL 的固定 BootROM 以 cfx_power 交付，见`ptw_sig.S`。
DELIVERY_CFX = 3
# 帧记录内的槽偏移（`cg4 rc0`–`rc5` 然后 `cg5 rc0`–`rc3`）
FRAME_OFF_CAUSE = 0x20
FRAME_OFF_INFO = 0x28
FRAME_OFF_ESC_IP = 0x40


def reserved_cfxha() -> int:
    """spec 的 reserved `cfxha` 最小值（判据现场派生）。

    `sdd/spec/DADAO-12`：reserved = `6–14`、`16–31`、`33–34`、`35–60`。
    只取区间集合的第一个值（最小的保留编号），不写死 7。
    """
    text = _read(SPEC_SEE)
    values = []
    for m in re.finditer(r"reserved[^（\n]{0,16}（([^）\n]*)）", text):
        for lo, hi in re.findall(r"(\d+)\s*[-\u2013]\s*(\d+)", m.group(1)):
            values.extend(range(int(lo), int(hi) + 1))
    if not values:
        raise SystemExit("ptw_carrier_tlb: spec 里找不到 reserved cfxha 区间")
    return min(values)


FRAME_RESERVED_HA = reserved_cfxha()


def _frame_store(seq, rb):
    """把当前同步帧（`cg4 rc0`–`rc5` + `cg5 rc0`–`rc3`）抄到 `[rb]`。

    `DADAO-12`：`cg4` 是入口记录（HW/RO），`cg5` 是出口意图。
    软件快照是嵌套返回的唯一依据（「异常嵌套由软件解决」）。槽偏移按字段
    含义固定（D3：rc2 = mask、rc3 = ip），不随寄存器号漂移。
    """
    for rc, off in ((0, 0x00), (1, 0x08), (2, 0x18), (3, 0x10),
                    (4, 0x20), (5, 0x28)):
        seq.e(P.cfx2rd(mon(), 4, rc, 18))
        seq.e(P.st_o(18, rb, off))
    for rc, off in ((0, 0x30), (1, 0x38), (2, 0x48), (3, 0x40)):
        seq.e(P.cfx2rd(mon(), 5, rc, 18))
        seq.e(P.st_o(18, rb, off))


def _frame_handler_consecutive():
    """连续进入用处理程序：按 cause 选记录槽、抄帧、`escape` 回 `cause_ip + 4`。"""
    h = P.Seq()
    h.e(P.cfx2rd(mon(), 4, 4, 10))                 # cause_id
    h.e(*load_rd(11, CAUSE["ILLI"]))
    h.e(xor_o(12, 10, 11))
    h.e(*load_rb(5, FRAME_REC + 1 * FRAME_STRIDE))   # ILLI 槽
    h.b("z", 12, "rec")                          # cause == ILLI ⇒ 槽不变
    h.e(P.add_si_rb(5, -FRAME_STRIDE))             # 非 ILLI（MALIGN）⇒ 槽 0
    h.mark("rec")
    _frame_store(h, 5)
    h.e(P.cfx2rd(mon(), 4, 3, 20))                 # cause_ip
    h.e(P.add_si(20, 4))
    h.e(P.cfx2rc(mon(), 5, 3, 20))
    h.e(P.escape(mon(), 0))
    return h.resolve()


def _frame_handler_nested(chk):
    """嵌套进入用处理程序（可重入）：外层抄帧后触发内层；内层恢复后逐层返回。

    返回 `(words, ip_inner)`；`ip_inner` 是内层触发指令 `trap cfxMON` 的绝对地址，
    由处理程序在镜像里的落点（`BODY_BASE + HAND_OFF`）与字序号现场算出。
    """
    h = P.Seq()
    h.e(P.cfx2rd(mon(), 4, 4, 10))                 # cause_id
    h.e(*load_rd(11, CAUSE["CFXTRAP"]))
    h.e(xor_o(12, 10, 11))
    h.b("z", 12, "inner")                        # cause == CFXTRAP ⇒ 内层路径
    # 外层路径：抄帧 → 触发内层
    h.e(*load_rb(5, FRAME_REC))
    _frame_store(h, 5)
    trap_index = len(h.w)
    h.e(P.trap(mon(), 0x0123))                     # CFXTRAP ⇒ 内层进入
    ip_inner = BODY_BASE + HAND_OFF + 4 * trap_index
    # 内层已 `escape` 回到此处：证明逐层返回且 `escape_num` 递增
    h.e(P.cfx2rd(mon(), 7, 5, 12))
    h.e(*load_rb(5, FRAME_REC))
    h.e(P.ld_o(20, 5, 0x210))                    # esc0
    h.e(P.add_si(20, 1))
    a_same(chk, h, 12, 20, "inner escape advanced escape_num")
    # 恢复外层出口意图并返回 body（`escape` 只认 cg5）。
    # rc3 取 cause_ip + 4（跳过触发指令）；入口记录里的 rc3 = cause_ip 本身。
    for rc, off in ((0, 0x30), (1, 0x38), (2, 0x48)):
        h.e(P.ld_o(20, 5, off))
        h.e(P.cfx2rc(mon(), 5, rc, 20))
    h.e(P.ld_o(20, 5, 0x40))
    h.e(P.add_si(20, 4))
    h.e(P.cfx2rc(mon(), 5, 3, 20))
    h.e(P.escape(mon(), 0))
    # 内层路径：断言第二次进入覆盖后的现场，再按外层快照逐层返回
    h.mark("inner")
    h.e(P.cfx2rd(mon(), 4, 4, 12))
    a_eq(chk, h, 12, CAUSE["CFXTRAP"], "inner excp_cause_id")
    h.e(P.cfx2rd(mon(), 4, 0, 12))
    a_eq(chk, h, 12, MODE_CODE[MODE], "inner excp_prev_run_mode")
    h.e(P.cfx2rd(mon(), 4, 1, 12))
    a_eq(chk, h, 12, 3, "inner excp_prev_cfx_code")
    h.e(P.cfx2rd(mon(), 4, 3, 12))
    a_eq(chk, h, 12, ip_inner, "inner excp_cause_ip")
    h.e(P.cfx2rd(mon(), 4, 2, 12))
    # 外层进入已把 hmon 掩码置全 1，内层入口快照因此是全 1
    a_eq(chk, h, 12, 0xFFFF_FFFF_FFFF_FFFF, "inner excp_prev_intr_mask")
    h.e(P.cfx2rd(mon(), 5, 3, 12))
    a_eq(chk, h, 12, ip_inner, "inner escape_ip")
    # 内层返回只改 rc3：cg5 rc0/rc1/rc2 仍是入口复制值（prev mode/prev cfx/
    # prev mask），保持当前 cfx = monitor。否则把外层的 rc1 写回去会让内层
    # `escape` 提前回到 body 的 cfx（RTL 交付 cfx_power 时即 CFXESC）。
    h.e(*load_rd(20, ip_inner + 4))              # 回到外层处理程序的下一句
    h.e(P.cfx2rc(mon(), 5, 3, 20))
    h.e(P.escape(mon(), 0))
    return h.resolve(), ip_inner


def _frame_baseline(chk):
    """快照三个计数与 monitor 的 `cg15 rc2`，并写入探针掩码。"""
    for rc, off in ((2, 0x200), (3, 0x208), (5, 0x210)):
        chk.s.e(P.cfx2rd(mon(), 7, rc, 10))
        chk.s.e(*load_rb(4, FRAME_REC))
        chk.s.e(P.st_o(10, 4, off))
    chk.s.e(P.cfx2rd(mon(), 15, 2, 10))
    chk.s.e(*load_rb(4, FRAME_REC))
    chk.s.e(P.st_o(10, 4, 0x218))
    chk.s.e(*load_rd(10, FRAME_MASK))
    chk.s.e(P.cfx2rc(mon(), 15, 2, 10))


def _frame_restore(chk):
    """还原 monitor 的 `cg15 rc2` 与 hmon 的固件入口向量（只用于 hmon-only 用例）。"""
    chk.s.e(*load_rb(4, FRAME_REC))
    chk.s.e(P.ld_o(10, 4, 0x218))
    chk.s.e(P.cfx2rc(mon(), 15, 2, 10))
    chk.s.e(*load_rd(10, sram.entry("hmon")))
    chk.s.e(P.cfx2rc(3, 3, 15, 10))              # cfx_hmon 的 hypv 向量 = 固件入口


def a_mem_eq(chk, addr, value, desc, rb=4, rd=6):
    ld64(chk, addr, rd, rb)
    a_eq(chk, chk.s, rd, value, desc)


def a_counter_delta(chk, slot, rc, delta, desc):
    """`cg7 rc<rc>` 的当前值 == 基线（FRAME_REC+slot）+ delta。"""
    chk.s.e(P.cfx2rd(mon(), 7, rc, 10))
    ld64(chk, FRAME_REC + slot, 11, rb=4)
    chk.s.e(P.add_si(11, delta))
    a_same(chk, chk.s, 10, 11, desc)


@case(22, "arch-ptw-022", "excp_frames_consecutive",
      "monitor 连续进入两次：MALIGN 后 ILLI，两次帧与计数各自正确")
def _c022(no, cid):
    c = _new(no, cid, "excp_frames_consecutive",
             "MALIGN then ILLI: two entry records, no frame mixing")
    c.expect = ("MALIGN", None)
    _frame_baseline(c)
    set_handler(c, _frame_handler_consecutive())
    # 第一次进入：8 字节读的地址未自然对齐 ⇒ MALIGN（`SimRISC-01`）。
    # 第一次用 MALIGN（015(b) 的 CFXMEM 对比面已单独断言 `cause_ip`）。
    c.s.e(*load_rb(2, FRAME_REC))
    ip1 = BODY_BASE + 4 * len(c.s.w)          # 触发指令（`ld.o`）自身的地址
    c.s.e(P.ld_o(5, 2, 1))
    # 第二次进入：`trap` 到 reserved cfxha ⇒ ILLI（（一））
    ip2 = BODY_BASE + 4 * len(c.s.w)
    c.s.e(P.trap(FRAME_RESERVED_HA, 0x0123))
    # ---- 第一次帧（第 4 步：cg4 rc0–rc5 + cg5 rc0–rc3）----
    a_mem_eq(c, FRAME_REC + 0x00, MODE_CODE[MODE], "1st frame prev_run_mode")
    a_mem_eq(c, FRAME_REC + 0x08, DELIVERY_CFX, "1st frame prev_cfx_code")
    a_mem_eq(c, FRAME_REC + 0x10, ip1, "1st frame cause_ip")
    a_mem_eq(c, FRAME_REC + 0x18, FRAME_MASK, "1st frame prev_intr_mask")
    a_mem_eq(c, FRAME_REC + FRAME_OFF_CAUSE, CAUSE["MALIGN"],
             "1st frame cause_id = MALIGN")
    a_mem_eq(c, FRAME_REC + FRAME_OFF_INFO, FRAME_REC + 1,
             "1st frame cause_info = accessed address")
    a_mem_eq(c, FRAME_REC + 0x30, MODE_CODE[MODE], "1st frame escape_run_mode")
    a_mem_eq(c, FRAME_REC + 0x38, DELIVERY_CFX, "1st frame escape_cfx_code")
    a_mem_eq(c, FRAME_REC + FRAME_OFF_ESC_IP, ip1, "1st frame escape_ip")
    a_mem_eq(c, FRAME_REC + 0x48, FRAME_MASK, "1st frame escape_intr_mask")
    # ---- 第二次帧 ----
    rec = FRAME_REC + FRAME_STRIDE
    a_mem_eq(c, rec + 0x00, MODE_CODE[MODE], "2nd frame prev_run_mode")
    a_mem_eq(c, rec + 0x08, DELIVERY_CFX, "2nd frame prev_cfx_code")
    a_mem_eq(c, rec + 0x10, ip2, "2nd frame cause_ip")
    a_mem_eq(c, rec + 0x18, FRAME_MASK, "2nd frame prev_intr_mask")
    a_mem_eq(c, rec + FRAME_OFF_CAUSE, CAUSE["ILLI"], "2nd frame cause_id = ILLI")
    a_mem_eq(c, rec + 0x30, MODE_CODE[MODE], "2nd frame escape_run_mode")
    a_mem_eq(c, rec + 0x38, DELIVERY_CFX, "2nd frame escape_cfx_code")
    a_mem_eq(c, rec + FRAME_OFF_ESC_IP, ip2, "2nd frame escape_ip")
    # ---- 计数（第 3 步）：两次 cause 均 ≠ CFXTRAP（MALIGN；reserved
    #      trap 归 ILLI，仍走 sync）⇒ excp_sync_num +2；trap_num 不变 ----
    a_counter_delta(c, 0x208, 3, 2, "excp_sync_num advanced by 2")
    a_counter_delta(c, 0x200, 2, 0, "trap_num unchanged (ILLI is not CFXTRAP)")
    a_counter_delta(c, 0x210, 5, 2, "escape_num advanced by 2")
    _frame_restore(c)
    return [_finish(c)]


@case(23, "arch-ptw-023", "excp_frames_nested",
      "monitor 处理中再次进入（PTWFAULT 外层 + CFXTRAP 内层）：快照/逐层返回")
def _c023(no, cid):
    c = _new(no, cid, "excp_frames_nested",
             "PTWFAULT in the body, CFXTRAP inside the handler: LIFO return")
    c.expect = ("PTWFAULT", GEO.missing_symbol("page_miss", "data"))
    # 先换表：VA1（L2[1]）不映射 ⇒ 外层 PTWFAULT；L2[2] 映射记录页（与 RTL 同址）。
    # 基线必须在换表**之后**写：换表前 VA 0x2_0000 走 step5 的恒等超页（另一
    # 物理页），换表后记录区才落到 FRAME_PA。
    install_table(c, {0: pte_leaf(DA), 2: pte_leaf(FRAME_PA)})
    _frame_baseline(c)
    handler, ip_inner = _frame_handler_nested(c)
    set_handler(c, handler)
    # 外层进入：数据读未映射的 VA1 ⇒ PTWFAULT（（一））
    c.s.e(*load_rb(3, VA1))
    ip_outer = BODY_BASE + 4 * len(c.s.w)     # 触发指令（`ld.o`）自身的地址
    c.s.e(P.ld_o(5, 3, 0))
    # 回到 body 的见证：外层 `escape` 的落点必须是 ip_outer + 4
    st64(c, FRAME_REC + 0x300, 1)
    # ---- 外层帧（软件快照在 FRAME_REC）----
    a_mem_eq(c, FRAME_REC + 0x00, MODE_CODE[MODE], "outer frame prev_run_mode")
    a_mem_eq(c, FRAME_REC + 0x08, DELIVERY_CFX, "outer frame prev_cfx_code")
    a_mem_eq(c, FRAME_REC + 0x10, ip_outer, "outer frame cause_ip")
    a_mem_eq(c, FRAME_REC + 0x18, FRAME_MASK, "outer frame prev_intr_mask")
    a_mem_eq(c, FRAME_REC + FRAME_OFF_CAUSE, CAUSE["PTWFAULT"],
             "outer frame cause_id = PTWFAULT")
    a_mem_eq(c, FRAME_REC + FRAME_OFF_INFO, VA1,
             "outer frame cause_info = accessed VA")
    a_mem_eq(c, FRAME_REC + 0x30, MODE_CODE[MODE], "outer frame escape_run_mode")
    a_mem_eq(c, FRAME_REC + 0x38, DELIVERY_CFX, "outer frame escape_cfx_code")
    a_mem_eq(c, FRAME_REC + FRAME_OFF_ESC_IP, ip_outer, "outer frame escape_ip")
    # ---- 硬件只有单帧：回到 body 后 cg4 仍是内层（CFXTRAP）的现场 ----
    c.s.e(P.cfx2rd(mon(), 4, 4, 10))
    a_eq(c, c.s, 10, CAUSE["CFXTRAP"],
         "hardware frame is the inner one (single frame)")
    c.s.e(P.cfx2rd(mon(), 4, 3, 10))
    a_eq(c, c.s, 10, ip_inner, "hardware frame cause_ip = inner trap")
    # ---- 计数：外层 PTWFAULT 走 excp_sync_num；内层 trap 走 trap_num ----
    a_counter_delta(c, 0x208, 3, 1, "excp_sync_num advanced by 1 (outer PTWFAULT)")
    a_counter_delta(c, 0x200, 2, 1, "trap_num advanced by 1 (inner CFXTRAP)")
    a_counter_delta(c, 0x210, 5, 2, "escape_num advanced by 2 (layer by layer)")
    # ---- 无帧丢失：外层落点被真正执行 ----
    a_mem_eq(c, FRAME_REC + 0x300, 1, "outer resume executed (no frame lost)")
    _frame_restore(c)
    return [_finish(c)]


# ---------------------------------------------------------------------------
# 024/025：普通页 GPF 片段 warm→missing
#
# 同一 64 KiB 普通页 L2 `P=1`、GPF 仅缺失片段 2（由 `ptw_geometry` 派生的
# `PF_MISS_VA`；非最低位），存在片段 1（`PF_WARM_VA`）。先访问存在片段
# 填充翻译缓存，再访问缺失片段必须仍报 `PTWFAULT` + `MISSDGPF`/`MISSIGPF`；
# 缺失访问两次都触发；存在片段随后仍可访问。判据来自 `sdd/spec/DADAO-12`
# 「普通页的地址转换」「二级页表条目格式」的 GPF 选位。
# ---------------------------------------------------------------------------
def _warm_miss_pte():
    return pte_leaf(DA, frags=GEO.frags("GPF", PF_MISS_VA))


def _fetch_fault_resume_handler(chk, sub, va, resume_ip):
    """取指侧故障 handler：断言 cause/细节/info/ip，再 `escape` 回 `resume_ip`。"""
    chk.expect = ("PTWFAULT", sub)
    h = P.Seq()
    h.e(P.add_si(RD_FAULTS, 1))
    h.e(P.cfx2rd(monitor_cfx(), 4, CAUSE_ID_RC, RD_CID))
    h.e(P.cfx2rd(monitor_cfx(), 4, CAUSE_INFO_RC, RD_INFO))
    h.e(P.cfx2rd(monitor_cfx(), 4, CAUSE_IP_RC, RD_IP))
    a_eq(chk, h, RD_CID, CAUSE["PTWFAULT"], "cause == PTWFAULT")
    a_masked(chk, h, RD_CID, RESERVED, 0,
             "cause_id reserved bits ([31:16]/[63:32]) == 0")
    h.e(P.cfx2rd(PTW_HA, 8, 4, RD_DETAIL))
    a_eq(chk, h, RD_DETAIL, sub_one_hot(sub),
         "cfx_ptw cg8 rc4 == %s alone" % sub)
    a_eq(chk, h, RD_INFO, va, "cause_info == 0x%x" % va)
    a_eq(chk, h, RD_IP, va, "cause_ip == 0x%x" % va)
    h.e(*load_rd(RD_SCRATCH, resume_ip))
    h.e(P.cfx2rc(monitor_cfx(), 5, 3, RD_SCRATCH))
    h.e(P.escape(monitor_cfx(), 0))
    return h.resolve()


@case(24, "arch-ptw-024", "ptw_data_page_frag_warm_to_miss",
      "data: warm present fragment then missing fragment => PTWFAULT + MISSDGPF")
def _c024(no, cid):
    c = _new(no, cid, "data_page_frag_warm_to_miss",
             "warm read of a present fragment, then one missing fragment twice")
    install_table(c, {0: _warm_miss_pte()})
    st64(c, DA + (PF_WARM_FRAG << GEO.frag_shift), MARK1)
    set_handler(c, fault_handler(
        c, "PTWFAULT", GEO.missing_symbol("page_frag", "data"),
        info=PF_MISS_VA))
    arm_fault(c)
    ld_va(c, PF_WARM_VA, rd=5)
    a_eq(c, c.s, 5, MARK1, "the present fragment reads its marker (warm fill)")
    a_fault_count(c, 0)
    for n, rd in ((1, 6), (2, 7)):
        c.s.e(*load_rb(3, PF_MISS_VA))
        ip = BODY_BASE + 4 * len(c.s.w)
        c.s.e(P.ld_o(rd, 3, 0))
        a_fault_count(c, n)
        a_eq(c, c.s, RD_IP, ip,
             "missing access %d: cause_ip == the triggering ld" % n)
    ld_va(c, PF_WARM_VA, rd=8)
    a_eq(c, c.s, 8, MARK1, "the present fragment stays readable after the faults")
    a_fault_count(c, 2)
    return [_finish(c)]


@case(25, "arch-ptw-025", "ptw_fetch_page_frag_warm_to_miss",
      "fetch: warm present fragment then missing fragment => PTWFAULT + MISSIGPF")
def _c025(no, cid):
    c = _new(no, cid, "fetch_page_frag_warm_to_miss",
             "warm fetch of a present fragment, then a fetch of a missing one")
    install_table(c, {0: _warm_miss_pte()})
    st64(c, DB, MARK4)
    warm_pa = DA + (PF_WARM_FRAG << GEO.frag_shift)
    miss_pa = DA + (PF_MISS_FRAG << GEO.frag_shift)
    warm_stub = (load_rb(4, DB) + load_rd(5, MARK1)
                 + [P.st_o(5, 4, 0)]
                 + load_rb(3, PF_MISS_VA) + load_rd(5, 0)
                 + [jump_rrii(3, 5, 0)])
    warm2_stub = (load_rb(4, DB) + load_rd(5, MARK2)
                  + [P.st_o(5, 4, 0), jump_rrii(6, 0, 0)])
    _write_words(c, warm_pa, warm_stub)
    _write_words(c, warm_pa + 0x100, warm2_stub)
    _write_words(c, miss_pa, P.exit_seq(0x41))
    set_handler(c, [])
    arm_fault(c)
    c.s.e(*load_rb(3, PF_WARM_VA))
    c.s.e(*load_rd(CREG, 0))
    resume1 = BODY_BASE + 4 * (len(c.s.w) + 1)
    c.s.e(jump_rrii(3, CREG, 0))
    c.handlers = {HAND_OFF: _fetch_fault_resume_handler(
        c, GEO.missing_symbol("page_frag", "fetch"), PF_MISS_VA, resume1)}
    a_fault_count(c, 1)
    a_mem_eq(c, DB, MARK1, "warm fetch ran the present-fragment stub")
    # 故障后已存在片段仍可用：取同一片段内第二个 stub（经 rb6 返回）。
    # handler 保持同一个：若这一取指意外故障，其 info/ip 断言（期望缺失 VA）
    # 会直接判红；`arm_fault` 重新计数后 `a_fault_count(0)` 再兜一层。
    arm_fault(c)
    c.s.e(*load_rb(3, PF_WARM_VA + 0x100))
    c.s.e(*load_rd(CREG, 0))
    resume2 = None
    n_load = 1
    for _ in range(8):
        cand = BODY_BASE + 4 * (len(c.s.w) + n_load + 1)
        n_load = len(load_rb(6, cand))
        if BODY_BASE + 4 * (len(c.s.w) + n_load + 1) == cand:
            resume2 = cand
            break
    if resume2 is None:
        raise SystemExit("ptw_carrier_tlb: resume2 fixed point not reached")
    c.s.e(*load_rb(6, resume2))
    c.s.e(jump_rrii(3, CREG, 0))
    if resume2 != BODY_BASE + 4 * len(c.s.w):
        raise SystemExit("ptw_carrier_tlb: resume2 %#x != body end %#x"
                         % (resume2, BODY_BASE + 4 * len(c.s.w)))
    a_mem_eq(c, DB, MARK2,
             "the present fragment stays executable after the fetch fault")
    a_fault_count(c, 0)
    return [_finish(c)]


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def build_all():
    return [(no, cid, name, desc, fn(no, cid))
            for no, cid, name, desc, fn in CASES]


def decode_fail(check, rc):
    """Turn a guest FAIL code back into the assertion it names."""
    if 0xC0 <= rc <= 0xFF:
        # Kaiwu machine-fault exit (sdd/spec/Kaiwu): the cause never entered a
        # monitor, so no `cg5` frame exists to assert.  Report the encoding.
        return ("machine-fault exit 0x%02x (monitor segment: run mode %d, "
                "cause index %d) — the exception did not enter a monitor, so "
                "no cfx_hmon frame exists"
                % (rc, (rc >> 4) & 0x3, rc & 0xF))
    if 0x80 <= rc <= 0xBF:
        return ("cfx-segment exit 0x%02x (cfx %d) — not a monitor frame"
                % (rc, rc & 0x3F))
    if 1 <= rc <= len(check.fields):
        return "assertion %d: %s" % (rc, check.fields[rc - 1])
    return ("fail code %d does not map to this check (it has %d assertions)"
            % (rc, len(check.fields)))


def run_image(image, qemu, tools, timeout):
    """Run one raw `-kernel` image under the step5 BootROM; return (rc, reason, blob).

    Loading model: `-machine kaiwu-vast,bootrom-image=
    <step5>` + `-kernel <raw>` (the same route `check_mode_env`/`check_cache`
    use).  The BootROM runs power→hmon and jumps to the raw image at PA
    `0x10_0000`, whose copy stub relocates env/body into hmon mode SRAM.
    Semihosting console is captured to `SIG_OUT` (签名流).
    """
    kernel = os.path.join(WORKDIR, "kernel_%s_%s.bin"
                          % (image[0], image[1]))
    with open(kernel, "wb") as f:
        f.write(image[2])
    console = SIG_OUT
    try:
        os.remove(console)
    except OSError:
        pass
    machine = "kaiwu-vast,bootrom-image=%s" % tools["bootrom"]
    if CACHE_MODEL == "on":
        machine += ",cache-model=on"
    cmd = [qemu, "-machine", machine,
           "-kernel", kernel,
           "-display", "none", "-nographic",
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-chardev", "file,id=semi,path=%s" % console]
    res = runlimit.run(cmd, timeout=timeout)
    if res.timed_out or res.dump_capped or res.rss_capped:
        reason = ("TIMEOUT" if res.timed_out else
                  "DUMP-CAPPED" if res.dump_capped else "RSS-LIMIT")
        return None, reason, b""
    rc = res.rc
    if rc >= 0:
        rc &= 0xFF
    blob = b""
    if os.path.isfile(console):
        with open(console, "rb") as f:
            blob = f.read()
    return rc, "", blob


def run_check(check, qemu, tools=None):
    """Build the mode's image (step5 handoff + env + body), run it, judge."""
    tools = tools or toolchain()
    image = build_image(check, tools, WORKDIR)
    rc, reason, blob = run_image(
        (check.case_id, check.label, image), qemu, tools, _timeout())
    if rc is None:
        return False, reason or "TIMEOUT", b""
    if rc != 0:
        return False, decode_fail(check, rc), b""
    if not check.sig_want:
        return True, "ok", b""
    # 判据载体 = 签名流（README「观测通道」）：解析/比对统一走 signature.py
    try:
        got = signature.parse(blob, len(check.sig_want))
    except signature.SignatureError as exc:
        return False, "签名流: %s" % exc, b""
    problems = signature.compare(got, check.sig_want)
    if problems:
        return False, "签名流: " + "; ".join(problems), b""
    return True, "ok", blob


def selected(only):
    """Yield the checks selected by `--only` (case id, case name or id/label)."""
    cases = build_all()
    if only is None:
        for no, cid, name, _desc, checks in cases:
            for chk in checks:
                yield no, cid, name, chk
        return
    if "/" in only:
        want_case, want_label = only.split("/", 1)
    else:
        want_case, want_label = only, None
    for no, cid, name, _desc, checks in cases:
        if want_case not in (cid, name):
            continue
        for chk in checks:
            if want_label is None or chk.label == want_label:
                yield no, cid, name, chk


def selfcheck():
    """Cross-source contract tables + expected.yaml ↔ driver consistency."""
    global MODE
    problems = []
    names = ["MISSIGP", "MISSISP", "MISSIGPF", "MISSISPF",
             "MISSDGP", "MISSDSP", "MISSDGPF", "MISSDSPF",
             "NUPERM", "NJPERM", "NSPERM", "NHPERM", "NRPERM", "NWPERM",
             "NXPERM", "PTWACCERR"]
    missing = [n for n in names if n not in SUB_BIT]
    if missing:
        problems.append("contract-see is missing %r" % (missing,))
    if set(SUB_BIT.values()) != set(range(16)):
        problems.append("cfx_ptw cg8 rc4 detail bits are not exactly 0..15: %r"
                        % sorted(SUB_BIT.values()))
    # 页表几何（`ptw_geometry` 从 spec 派生）必须与本载体用的 PTE 位域一致；
    # spec 改了位域而载体没跟上 ⇒ 这里红，不靠人记。
    if GEO.ppn_mask() != PPN_MASK:
        problems.append("页表 PPN 掩码由 spec 派生为 %#x，载体用 %#x"
                        % (GEO.ppn_mask(), PPN_MASK))
    if GEO.super_ppn_mask() != SPPN_MASK:
        problems.append("超页 PPN 掩码由 spec 派生为 %#x，载体用 %#x"
                        % (GEO.super_ppn_mask(), SPPN_MASK))
    # spec 缺失类清单（8 名）必须每一名都的位表里。
    for sym in sorted(GEO.missing_symbols()):
        if sym not in SUB_BIT:
            problems.append("spec 的缺失位名 %s 不在 contract-see"
                            % sym)
    # 超页槽不得压在普通页窗口/数据页上（几何换了也要红）。
    if SS_L1 in (0, PT_L1 >> GEO.superpage_shift):
        problems.append("超页用例的 L1 槽 %d 与普通页窗口/恒等表槽冲突" % SS_L1)
    if SS_VA >> GEO.superpage_shift in (0, DA >> GEO.superpage_shift):
        problems.append("超页用例的 VA %#x 落在普通页窗口或数据页超页内" % SS_VA)
    if SS_FRAG == 0 or GEO.frag_index("SPF", SS_VA) != SS_FRAG:
        problems.append("超页片段号 %d 未选中 SPF 的预期片段" % SS_FRAG)
    if PF_FRAG == 0 or PF_VA >> GEO.superpage_shift != 0 \
            or GEO.frag_index("GPF", PF_VA) != PF_FRAG:
        problems.append("普通页片段 VA %#x 不在 L1[0] 窗口或未选中 GPF 片段"
                        % PF_VA)
    if PF_MISS_FRAG == 0 or PF_MISS_FRAG >= GEO.frag_count \
            or PF_WARM_FRAG == PF_MISS_FRAG \
            or PF_WARM_VA >> GEO.superpage_shift != 0 \
            or PF_MISS_VA >> GEO.superpage_shift != 0 \
            or GEO.frag_index("GPF", PF_WARM_VA) != PF_WARM_FRAG \
            or GEO.frag_index("GPF", PF_MISS_VA) != PF_MISS_FRAG:
        problems.append("普通页 warm→missing 片段 VA/片段号不成立: %r/%r / %r/%r"
                        % (PF_WARM_FRAG, PF_WARM_VA,
                           PF_MISS_FRAG, PF_MISS_VA))
    warm_frags = GEO.frags("GPF", PF_MISS_VA)
    warm_bit = GEO.frag_bit("GPF", PF_WARM_VA) - GEO.field["GPF"][1]
    miss_bit = GEO.frag_bit("GPF", PF_MISS_VA) - GEO.field["GPF"][1]
    if miss_bit == 0 or ((warm_frags >> miss_bit) & 1) \
            or not ((warm_frags >> warm_bit) & 1):
        problems.append("普通页 warm→missing PTE 的 GPF 位不符合派生: %#x"
                        % warm_frags)
    # The old flat-bitmap names are gone (0.8.1: PTWFAULT + cg8 rc4 detail).
    for dead in ("NCFXPERM", "NONPTW", "DGPTRAP", "IGPTRAP",
                 "ISPTRAP", "IGPFTRAP", "ISPFTRAP", "DSPTRAP", "DGPFTRAP",
                 "DSPFTRAP", "ADWBFAIL"):
        if dead in SUB_BIT:
            problems.append("contract-see still lists the old cause bit"
                            "%s (0.8.1 moves PTW detail to cg8 rc4)" % dead)
    for cls in ("CFXMEM", "CFXPERM", "PTWFAULT"):
        if cls not in CAUSE:
            problems.append("contract-see has no %s" % cls)

    # env 段必须齐（三段共用一份布局；缺一份则该模式根本构建不出来）。
    for mode in MODES:
        for path in (os.path.join(ENV_DIRS[mode], "env.S"), ENV_LDS,
                     os.path.join(ENV_INC, "cfx_perm.inc")):
            if not os.path.isfile(path):
                problems.append("缺 env 件（%s）: %s" % (mode, path))
    # env/body 落 hmon mode SRAM（几何唯一来源 sram.py），
    # 四段总长止于 STACK（+0xC000）之前；落点/窗口漂了就红。
    if ENV_BASE != sram.entry("hmon"):
        problems.append("ENV_BASE %#x ≠ sram.entry(hmon) %#x"
                        % (ENV_BASE, sram.entry("hmon")))
    if ENV_BASE != sram.base("hmon") + 0x2000:
        problems.append("ENV_BASE %#x ≠ hmon base + 0x2000" % ENV_BASE)
    if not (ENV_BASE < BODY_BASE < ENV_BASE + ENV_TAIL_OFF
            < ENV_BASE + ENV_PERM_OFF < ENV_BASE + ENV_WINDOW_END):
        problems.append("env 四段偏移次序/窗口不成立: %#x %#x %#x %#x (止点 %#x)"
                        % (ENV_BODY_OFF, ENV_TAIL_OFF, ENV_PERM_OFF,
                           ENV_WINDOW_END, ENV_WINDOW_END))

    try:
        import yaml
        with open(EXPECTED_YAML, encoding="utf-8") as f:
            doc = yaml.safe_load(f)
    except Exception as exc:            # noqa: BLE001 — report, do not mask
        problems.append("cannot read %s: %s" % (EXPECTED_YAML, exc))
        doc = None
    declared = {}
    for entry in (doc or {}).get("cases", []) or []:
        declared[entry.get("id")] = entry

    for mode in MODES:
        MODE = mode
        cases = build_all()
        # 条数不写死：与 expected.yaml 的登记数双向对齐（下面逐条 id 再核）。
        if doc is not None and len(cases) != len(declared):
            problems.append("[%s] driver defines %d cases, expected.yaml "
                            "declares %d" % (mode, len(cases), len(declared)))
        ids = [cid for _n, cid, _name, _d, _c in cases]
        if len(set(ids)) != len(ids):
            problems.append("[%s] duplicate case ids: %r"
                            % (mode, sorted(ids)))
        for no, cid, name, _desc, checks in cases:
            if no != int(cid.rsplit("-", 1)[1]):
                problems.append("[%s] %s: case number %d does not match the id"
                                % (mode, cid, no))
            labels = [chk.label for chk in checks]
            if len(set(labels)) != len(labels):
                problems.append("[%s] %s: duplicate check labels %r"
                                % (mode, cid, labels))
            for chk in checks:
                if len(chk.fields) == 0:
                    problems.append("[%s] %s/%s has no assertion"
                                    % (mode, cid, chk.label))
                if chk.expect is None:
                    problems.append("[%s] %s/%s declares no expectation"
                                    % (mode, cid, chk.label))
                if len(chk.sig_want) > SIG_PREFILL:
                    problems.append("[%s] %s/%s has %d signature slots > "
                                    "prefill %d" % (mode, cid, chk.label,
                                                    len(chk.sig_want),
                                                    SIG_PREFILL))
        if doc is None:
            continue
        live = {cid: (name, checks) for _n, cid, name, _d, checks in cases}
        for cid in sorted(set(live) - set(declared)):
            problems.append("[%s] expected.yaml misses %s" % (mode, cid))
        for cid in sorted(set(declared) - set(live)):
            problems.append("[%s] expected.yaml declares an unknown case %s"
                            % (mode, cid))
        for cid, (name, checks) in sorted(live.items()):
            entry = declared.get(cid)
            if not entry:
                continue
            if entry.get("only") != name:
                problems.append("[%s] %s: expected.yaml only=%r, driver name=%r"
                                % (mode, cid, entry.get("only"), name))
            # `checks_by_mode.<mode>` 覆盖 `checks`（缺省 = 三种模式同一份）；
            # 运行模式改变的只有**各模式自己的权限位**（011 的 S/U 轴）。
            items = ((entry.get("checks_by_mode") or {}).get(mode)
                     or entry.get("checks") or [])
            def norm(exp):
                return None if exp is None or exp[0] == "none" else exp

            got = {c.label: norm(c.expect) for c in checks}
            want = {}
            for item in items:
                cause = item.get("cause")
                sub = item.get("subcause")
                if cause in (None, "none") and sub is None:
                    want[item.get("label")] = None
                else:
                    # A PTW bitmap fault has `cause: null` + its bitmap symbol:
                    # the old parent `CFXMEM`/`CFXPERM` bit is 0.
                    want[item.get("label")] = (
                        None if cause in (None, "none") else cause, sub)
            if got != want:
                problems.append("[%s] %s: checks differ (driver %r vs yaml %r)"
                                % (mode, cid, got, want))
            # 签名流期望：yaml 只是登记（数值真源仍是驱动里的合约派生值），
            # 双向核对 ⇒ 驱动接线与清单不许漂移。
            sig_decl = {item.get("label"): [int(v)
                                            for v in item.get("signature") or []]
                        for item in items}
            for c in checks:
                want_sig = sig_decl.get(c.label, [])
                if c.sig_want != want_sig:
                    problems.append("[%s] %s/%s: signature differs (driver %r "
                                    "vs yaml %r)" % (mode, cid, c.label,
                                                     c.sig_want, want_sig))
        # spec 的缺失类位名必须都有用例断言（「能测尽测」的机械判据：
        # 名单来自 spec，哪一位没被任何检查断言就红）。
        covered = {}
        for _no, cid, _name, _d, checks in cases:
            for chk in checks:
                if chk.expect and chk.expect[1]:
                    covered.setdefault(chk.expect[1], cid)
        absent = sorted(GEO.missing_symbols() - set(covered))
        if absent:
            problems.append("[%s] spec 的缺失位名没有用例: %r"
                            % (mode, absent))
        else:
            gaps = sorted("%s=%s" % (sym, covered[sym])
                          for sym in GEO.missing_symbols())
            if mode == "hmon":
                print("selfcheck: spec 缺失位 8/8 覆盖: " + ", ".join(gaps))
    MODE = "hmon"
    if problems:
        for p in problems:
            print("selfcheck: FAIL %s" % p)
        return 1
    cases = build_all()
    print("selfcheck: PASS (contract-see == sdd/spec/DADAO-12; "
          "%d PTW detail bits, %d causes; %d cases × %d modes)"
          % (len(SUB_BIT), len(CAUSE), len(cases), len(MODES)))
    return 0


def main():
    global QEMU, MODE, CFX_ACCESS, CACHE_MODEL
    os.makedirs(WORKDIR, exist_ok=True)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default=None,
                    help="case id, case name, or <case id>/<check label>")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--qemu", default=None)
    ap.add_argument("--mode", default="hmon", choices=list(MODES),
                    help="运行模式（hmon=hypv / smon=supv / umon=user）")
    ap.add_argument("--cfx-access", default=None,
                    help="modes.yaml 的 cfx_access（逗号分隔的 cfxha 十进制；"
                         "环境据此做权限准备）")
    ap.add_argument("--toolchain-bin", default=None,
                    help="llvm-mc/ld.lld/llvm-objcopy 所在目录（缺省 = 安装根）")
    ap.add_argument("--bootrom", default=None,
                    help="Vast step5 BootROM（缺省 = 安装根的 bootrom/step5/"
                         "bootrom_step5.bin）")
    ap.add_argument("--cache-model", default=None, choices=("on", "off"))
    args = ap.parse_args()

    MODE = args.mode
    CACHE_MODEL = args.cache_model or "off"
    if args.cfx_access:
        try:
            CFX_ACCESS = [int(x, 0) for x in args.cfx_access.split(",") if x]
        except ValueError:
            print("ptw_carrier_tlb: --cfx-access 需为十进制 cfxha 列表",
                  file=sys.stderr)
            return 2
        if any(not 0 <= c <= 63 for c in CFX_ACCESS) or \
                len(set(CFX_ACCESS)) != len(CFX_ACCESS):
            print("ptw_carrier_tlb: --cfx-access 非法/重复: %r" % (CFX_ACCESS,),
                  file=sys.stderr)
            return 2
    if args.selfcheck:
        return selfcheck()

    # 非法 `DADAO_ARCH_TIMEOUT`：具名 SETUP（rc=2），不冒 traceback。
    try:
        _timeout()
    except runlimit.RunLimitError as exc:
        print("ptw_carrier_tlb: SETUP: %s" % exc, file=sys.stderr)
        return 2

    cases = build_all()
    if args.list:
        for no, cid, name, desc, checks in cases:
            print("%s  %-28s %s" % (cid, name, desc))
            for chk in checks:
                exp = "none" if chk.expect is None else "/".join(
                    x for x in chk.expect if x)
                print("    %-22s expect=%s  %s" % (chk.label, exp, chk.desc))
        print("%d cases, %d checks" % (len(cases), sum(len(c) for *_x, c in cases)))
        return 0

    if not CFX_ACCESS:
        # 缺参不进入运行：本载体的 body 在所有模式都访问 cfx_ptw/pmem/power
        # （`modes.yaml` 的 `cfx_access`），缺参不做权限准备 ⇒ body 第一条 cfx
        # 访问就挂住、只能等 20 s 超时（残余）⇒ 具名 SETUP 拒绝。
        print("ptw_carrier_tlb: SETUP: 需要 --cfx-access"
              "（modes.yaml 的 cfx_access；缺参不做权限准备，拒绝运行）",
              file=sys.stderr)
        return 2

    QEMU = args.qemu or DEFAULT_QEMU
    if not os.access(QEMU, os.X_OK):
        print("ptw_carrier_tlb: ERROR: qemu not executable: %s" % QEMU)
        return 2
    try:
        tools = toolchain(args.toolchain_bin, args.bootrom)
    except SetupError as exc:
        print("ptw_carrier_tlb: SETUP: %s" % exc, file=sys.stderr)
        return 2

    results = selected(args.only)
    npass = nfail = 0
    sig_blobs = []
    try:
        for no, cid, name, chk in results:
            ok, detail, blob = run_check(chk, QEMU, tools)
            print("%s %s/%-22s rc=%s %s"
                  % ("PASS" if ok else "FAIL", cid, chk.label,
                     "0x00" if ok else detail, chk.desc if ok else ""))
            if ok:
                npass += 1
                if blob:
                    sig_blobs.append(blob)
            else:
                nfail += 1
    except SetupError as exc:
        print("ptw_carrier_tlb: SETUP: %s" % exc, file=sys.stderr)
        return 2
    total = npass + nfail
    if total == 0:
        print("ptw_carrier_tlb: no check matched --only %r" % (args.only,))
        return 2
    # `run_arch` 按 expected.yaml 的 checks 顺序拼接比较；每个检查是独立镜像，
    # 这里把同一 case 的全部已接线签名流按检查顺序聚合到同一个产物。
    if sig_blobs:
        with open(SIG_OUT, "wb") as f:
            f.write(b"".join(sig_blobs))
    print("%d/%d checks passed" % (npass, total))
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
