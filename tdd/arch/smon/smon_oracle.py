#!/usr/bin/env python3
"""`tdd/arch/smon/smon_oracle.py` — `cfx_smon`（cfxha 2）arch 用例的唯一期望来源。

两条 case 共用本文件，QEMU/gem5 载体（`check_smon.py`）、RTL 承载
（`check_smon_rtl.py`）与板上探针（`smon_rtl.S`）共用同一槽序与期望：

  * `arch-smon-001`（smon/supv，34 槽）：S 态进入链（入口 = smon SRAM +
    `0x2000`、栈顶 = `+0x10000`）、`cfx_smon` 共有/共享面（cfx_id、cg6 16 块中的
    块 0/1/15、cg7 暂存窗口 rs63/62、cg15 rc2 异步掩码）、模式行（cg0/cg1/cg2
    的 `switch_run_mode` 与 cg2 四类同步 mask 读写/复位）、S 态异常向量
    （`cg2 rc15` 低 2 位丢弃与安装到 `+0x2800`）、以及 smon 自建首张页表
    （`cfx_pmem` DMA → PA `0x10000`、PTBR、`ptw_enable=1`、VA 读写）；
  * `arch-smon-002`（smon/supv，11 槽）：拒绝面 —— `cg15 rc3`（异步掩码旁
    保留 rc）、`cg8 rc1`、`cg0 rc9`、`cg7 rc7`、`cg2 rc4` 保留 rc 读，
    `cg4 rc0`（HW/RO）写、`cg6 rc0`（RO）写 ⇒ `CFXREG`；supv 读 `cg3 rc0`
    ⇒ `CFXPERM`（`cg3 rc12` bit3 恒 1）；被拒的访问不改变 cfx_id。

判据来源（现场派生，不从实现反推）：

  * `cfx_smon` 的 cfxha（2）：`sdd/spec/DADAO-12` 的 cfxha 表；
  * smon/hmon SRAM 基址/容量、64 KiB mode SRAM 布局（SIGNATURE `+0x1000`、
    EXIT_BLOCK `+0x30`、ENTRY `+0x2000`、STACK `+0xC000` 起、`SP = base +
    0x10000`）：`sdd/spec/Kaiwu` §1.1；
  * `cg6` desc/attr 位号、`cg7` 暂存窗口 N 2..16、`cg0`–`cg2` 模式行
    `switch_run_mode` 复位值、`cg15 rc2` 复位全 1 / `cg15 rc3` 保留、
    `cg6` 只读：`sdd/spec/DADAO-12` §3.1–§3.8/§4.3；
  * 四类同步 mask 初值、monitor 异步掩码全 1、`CFXREG`/`CFXPERM` 位号：
    `sdd/contracts/contract-see.md`；
  * 运行模式编码（supv = 2）：`sdd/spec/Kaiwu`；
  * `cfx_ptw` PTBR/`ptw_enable` 与两级页表超页 PTE 字段：`sdd/spec/DADAO-12`
    §2.2.3/§4.5；`cfx_pmem` DMA 寄存器/状态位：`sdd/spec/DADAO-12` §4.8；
  * `cg7 rc1`（version）与 `cg7 rc6`（暂存个数 N）是 HW 值，规范不冻结，不
    入逐槽判据（只测规范保证的 `rc63`/`rc62` 窗口）。

与实现无关的槽：`run_mode` 由 `cfx_hart cg8 rc0`（全只读当前运行模式视图）
观测，不读入口 trap 的 `cg4` 帧（`cg4 rc1` 随进入方式变化）。
"""

from __future__ import annotations

import pathlib
import re

SPEC = "sdd/spec/DADAO-12-SEE-主管系统运行环境.md"
KAIWU = "sdd/spec/Kaiwu-测试机运行环境.md"
CONTRACT = "sdd/contracts/contract-see.md"
OPCODES = "sdd/data/opcodes.yaml"

CASES = ("arch-smon-001", "arch-smon-002")
# hmon = delivery/entry mode (BootROM hands over in hypv, then hmon -> smon);
# smon = S-mode body.  Both invocations run the same hmon -> smon chain.
MODES = ("hmon", "smon")
CASE_MODES = {"arch-smon-001": ("hmon", "smon"),
              "arch-smon-002": ("hmon", "smon")}

SCRATCH_A = 0xA5C3_5A3C_C3A5_3C5A
SCRATCH_B = 0x5A3C_C3A5_3C5A_A5C3
MODE_PAT = 0x0F1E_2D3C_4B5A_6900
ASYNC_PAT = 0x1E2D_3C4B_5A69_7800
STACK_MAGIC = 0x5354_4143_4B4D_4147
SRAM_MAGIC = 0x534D_4F4E_5352_414D
DATA_MAGIC = 0x1122_3344_5566_7788
END_MARKER = 0x00DD_0005_A5A5_0005

# TLB control: op = invalid(2), scope = all(0), ASID_ANY = 0.
TLB_INVALID_ALL = 2
# cfx_pmem DMA: ctrl START = bit0, DIR = bit1 (0 = CFX -> PA); status DONE = bit1.
DMA_CTRL_START = 1
DMA_STATUS_DONE = 2
DMA_STATUS_ERROR = 4
POLL_LIMIT = 4096

# 测试页表：首张 L1 页在 PA 0x10000（64 KiB 对齐），4 个 512 MiB 超页。
PT_PA = 0x10000
DATA_VA = 0x200000
# S 态探针 / 异常处理的固定落点（smon SRAM code window 内）。
HANDLER_OFF = 0x2800
SCRATCH_OFF = 0x3000
RETURN_OFF = 0x1F80

SLOTS = {
    "arch-smon-001": (
        "entry_ip",               # 0  smon SRAM 入口 = base + 0x2000
        "stack_top",              # 1  SP = base + 0x10000
        "stack_rw",               # 2  [SP-8] 写/读
        "sram_rw",                # 3  [base+0x3000] 写/读
        "cfx_id",                 # 4  cg7 rc0
        "space0_desc",            # 5  cg6 rc0
        "space0_start",           # 6  cg6 rc1
        "space0_size",            # 7  cg6 rc2
        "space0_attr",            # 8  cg6 rc3
        "space1_desc",            # 9  cg6 rc4
        "space15_desc",           # 10 cg6 rc60
        "frame_cause_id",         # 11 cg4 rc4 = CFXTRAP
        "frame_cause_info",       # 12 cg4 rc5 = trap cfx_smon, 0 指令字
        "frame_prev_mask",        # 13 cg4 rc2 = 进入前模式异步掩码（全 1）
        "frame_escape_cfx",       # 14 cg5 rc1 = 异常前 cfx（hmon）
        "frame_escape_mask",      # 15 cg5 rc2 = 出口意图掩码（全 1）
        "run_mode",               # 16 cfx_hart cg8 rc0
        "user_switch",            # 17 cfx_smon cg0 rc14
        "jail_switch",            # 18 cfx_smon cg1 rc14
        "supv_switch",            # 19 cfx_smon cg2 rc14
        "supv_mask_rw",           # 20 cg2 rc1 写哨兵读回
        "supv_mask_reset",        # 21 写回规范初值后读回
        "async_mask_init",        # 22 cg15 rc2 初值全 1
        "async_mask_rw",          # 23 cg15 rc2 写哨兵读回
        "async_mask_reset",       # 24 写回全 1 后读回
        "scratch63_rw",           # 25 cg7 rc63
        "scratch62_rw",           # 26 cg7 rc62
        "vector_align",           # 27 cg2 rc15 写 base+0x2003 读回 base+0x2000
        "vector_install",         # 28 cg2 rc15 写 handler 读回
        "dma_status",             # 29 cfx_pmem DMA DONE
        "ptbr_readback",          # 30 cfx_ptw cg9 rc0
        "ptw_enable",             # 31 cfx_ptw cg8 rc8
        "va_rw_magic",            # 32 页表生效后 VA 写/读
        "end_marker",             # 33
    ),
    "arch-smon-002": (
        "entry_ip",
        "cfx_id",
        "cg15_rc3_reserved",      # CFXREG
        "cg8_rc1_reserved",       # CFXREG
        "cg0_rc9_reserved",       # CFXREG
        "cg4_rc0_write",          # CFXREG
        "cg6_rc0_write",          # CFXREG
        "cg7_rc7_reserved",       # CFXREG
        "cg2_rc4_reserved",       # CFXREG
        "cg3_supv_perm",          # CFXPERM（cg3 在 supv 恒拒）
        "cfx_id_after",
    ),
}


class OracleError(Exception):
    pass


def _read(root, rel):
    path = pathlib.Path(root) / rel
    if not path.is_file():
        raise OracleError("missing %s" % rel)
    return path.read_text(encoding="utf-8")


def _section(text, start_pat, end_pat):
    start = text.find(start_pat)
    if start < 0:
        raise OracleError("spec section %r not found" % start_pat)
    end = text.find(end_pat, start + len(start_pat))
    if end < 0:
        raise OracleError("spec section end %r not found" % end_pat)
    return text[start:end]


def _opcode_value(root, entry_id):
    import yaml
    try:
        data = yaml.safe_load(_read(root, OPCODES))
    except yaml.YAMLError as exc:
        raise OracleError("%s 解析失败: %s" % (OPCODES, exc))
    entry = next((e for e in data if isinstance(e, dict)
                  and e.get("id") == entry_id), None)
    if entry is None:
        raise OracleError("%s 缺 %s" % (OPCODES, entry_id))
    try:
        return int(str(entry.get("value")), 16)
    except (TypeError, ValueError):
        raise OracleError("%s 的 value 不可解析: %r"
                          % (entry_id, entry.get("value")))


def facts(root=".") -> dict:
    """从 sdd/spec/contracts 现场派生 `cfx_smon` 的全部期望常量。"""
    spec = _read(root, SPEC)
    kaiwu = _read(root, KAIWU)
    contract = _read(root, CONTRACT)

    m = re.search(r"^\|\s*(\d+)\s*\|\s*smon\s*\|", spec, re.M)
    if not m:
        raise OracleError("spec: `smon` cfxha row not found")
    smon_ha = int(m.group(1))
    if smon_ha != 2:
        raise OracleError("spec: cfx_smon 应为 2，实为 %d" % smon_ha)

    vast = re.split(r"^\*\*`Kaiwu-Vast`\*\*\s*$", kaiwu, maxsplit=1,
                    flags=re.M)
    if len(vast) != 2:
        raise OracleError("sdd/spec/Kaiwu: Kaiwu-Vast 段未找到")
    body = vast[1]

    def sram_row(name):
        mm = re.search(r"^\|\s*\*\*%s SRAM\*\*\s*\|\s*`(0x[0-9a-fA-F_]+)`\s*\|"
                       r"\s*(\d+)\s*KiB\s*\|\s*(\d+)\s*/\s*`%s`"
                       % (name, name), body, re.M)
        if not mm:
            raise OracleError("sdd/spec/Kaiwu: Vast %s SRAM row not found" % name)
        return (int(mm.group(1).replace("_", ""), 16),
                int(mm.group(2)) * 1024, int(mm.group(3)))

    smon_base, smon_size, smon_row_ha = sram_row("smon")
    if smon_row_ha != smon_ha:
        raise OracleError("Kaiwu smon cfxha %d != DADAO-12 %d"
                          % (smon_row_ha, smon_ha))
    hmon_base, hmon_size, hmon_ha = sram_row("hmon")
    pmem_m = re.search(r"^\|\s*\*\*cfx_pmem SRAM\*\*\s*\|\s*`(0x[0-9a-fA-F_]+)`",
                       body, re.M)
    if not pmem_m:
        raise OracleError("Kaiwu: cfx_pmem SRAM row not found")
    pmem_base = int(pmem_m.group(1).replace("_", ""), 16)

    # 64 KiB mode SRAM layout.
    def layout_off(label):
        mm = re.search(r"^\|\s*`(0x[0-9a-fA-F]+)`\s*\|[^|\n]+\|\s*`%s`"
                       % re.escape(label), body, re.M)
        if not mm:
            raise OracleError("Kaiwu: mode SRAM layout %s row not found" % label)
        return int(mm.group(1), 16)

    sig_off = layout_off("SIGNATURE")
    entry_off = layout_off("ENTRY")
    exit_off = layout_off("EXIT_BLOCK")
    mm = re.search(r"SP = SRAM_BASE \+ (0x[0-9a-fA-F]+)", body)
    if not mm:
        raise OracleError("Kaiwu: SP = SRAM_BASE + ... sentence not found")
    stack_top_off = int(mm.group(1), 16)

    # contract-see: mask reset / all-ones async mask / cg3 rc12.
    mm = re.search(r"四类同步 mask 初值：power 与普通 cfx `(0x[0-9A-Fa-f_]+)`",
                   contract)
    if not mm:
        raise OracleError("contract-see: 四类同步 mask 初值 not found")
    mask_reset = int(mm.group(1).replace("_", ""), 16)
    if not re.search(r"`cfx0`–`cfx3` 的 `cg15 rc2`（异步来源掩码）初值全 1",
                     contract):
        raise OracleError("contract-see: cg15 rc2 全 1 句缺")
    if not re.search(r"`bit3` 硬件固定 1", contract):
        raise OracleError("contract-see: cg3 rc12 bit3 固定 1 句缺")

    # DADAO-12 §3.7: cg6 desc/attr bits and 16 blocks.
    sec = _section(spec, "### 3.7 cg6", "### 3.8 cg7")
    bits = {}
    for mm in re.finditer(r"bit(\d) = ([A-Za-z]+)", sec):
        bits.setdefault(mm.group(2), int(mm.group(1)))
    need = {"exists", "SRAM", "ROM", "MMIO", "DRAM", "OTHER", "R", "W", "X"}
    if not need <= set(bits):
        raise OracleError("spec §3.7 位表缺项: %r" % sorted(need - set(bits)))
    if "cg6 **全部只读**" not in sec:
        raise OracleError("spec §3.7 缺「cg6 全部只读」句")
    desc = (1 << bits["exists"]) | (1 << bits["SRAM"])
    attr = (1 << bits["R"]) | (1 << bits["W"]) | (1 << bits["X"])

    # DADAO-12 §3.1–§3.3 switch_run_mode reset (cg0/cg1/cg2).
    switches = {}
    for cg, name in ((0, "user"), (1, "jail"), (2, "supv")):
        mm = re.search(
            r"^\|\s*%d\s*\|\s*14\s*\|[^|\n]*\|[^|\n]*\|\s*(\d+)" % cg,
            spec, re.M)
        if not mm:
            raise OracleError("spec §3: cg%d rc14 switch reset not found" % cg)
        switches[name] = int(mm.group(1))

    mon = _section(spec, "### 4.3 cfx_smon", "### 4.4 cfx_hmon")
    if "`cg8 rc1` 保留" not in mon:
        raise OracleError("spec §4.3: cg8 rc1 保留句缺")
    if not re.search(r"^\|\s*15\s*\|\s*3\s*\|\s*reserved\s*\|", mon, re.M):
        raise OracleError("spec §4.3: cg15 rc3 保留行缺")
    if "async_intr_mask" not in mon or "全1" not in mon:
        raise OracleError("spec §4.3: async_intr_mask 全 1 句缺")

    # DADAO-12 §3.4: cg3 is hypv-only; supv access ⇒ CFXPERM.
    cg3 = _section(spec, "### 3.4 cg3", "### 3.5 cg4")
    if "只有当前运行环境是 hypv 时才能进行" not in cg3:
        raise OracleError("spec §3.4: cg3 hypv-only 句缺")
    if "写入忽略低 2 位" not in cg3:
        raise OracleError("spec §3.4: 向量写入忽略低 2 位句缺")

    # cg7 scratch range 2..16.
    cg7 = _section(spec, "### 3.8 cg7", "## 4. 专有寄存器设计规范")
    if not re.search(r"范围\s*\*\*2\.\.16\*\*", cg7):
        raise OracleError("spec §3.8: 暂存 N 范围 2..16 未找到")

    # contract-see: cause one-hot.
    causes = {}
    for mm in re.finditer(r"^\|\s*`1 << (\d+)`\s*\|\s*`([A-Z_]+)`\s*\|",
                          contract, re.M):
        causes.setdefault(mm.group(2), 1 << int(mm.group(1)))
    for need_cause in ("CFXREG", "CFXPERM"):
        if need_cause not in causes:
            raise OracleError("contract-see 缺原因 %s" % need_cause)

    # Run mode encodings (Kaiwu).
    mm = re.search(r"`bit5:4` 为运行模式——`user`=`(\d+)`、`jail`=`(\d+)`、"
                   r"`supv`=`(\d+)`、`hypv`=`(\d+)`", kaiwu)
    if not mm:
        raise OracleError("sdd/spec/Kaiwu: 模式编码句未找到")
    modes = dict(zip(("user", "jail", "supv", "hypv"),
                     (int(g, 2) for g in mm.groups())))
    if modes.get("supv") != smon_ha:
        raise OracleError("supv 模式编码 != smon cfxha")

    # cfx_pmem status DONE bit and cfx_ptw rows.
    pmem_sec = _section(spec, "### 4.8 cfx_pmem", "### 4.9 cfx_time")
    mm = re.search(r"bit(\d+)=DONE", pmem_sec)
    if not mm:
        raise OracleError("spec §4.8: dma_status DONE bit not found")
    dma_done = 1 << int(mm.group(1))
    mm = re.search(r"^\|\s*8\s*\|\s*8\s*\|\s*ptw enable", spec, re.M)
    if not mm:
        raise OracleError("spec §4.5: ptw enable row not found")
    mm = re.search(r"^\|\s*9\s*\|\s*0\s*\|\s*ptw ptbr", spec, re.M)
    if not mm:
        raise OracleError("spec §4.5: ptw ptbr row not found")

    # PTE: superpage fields from §2.2.3 (HSJU=H|S|U, SPF=0xFF, R/W/X, SP, P).
    pte_sec = _section(spec, "#### 2.2.3 一级页表条目格式",
                       "#### 2.2.4 二级页表条目格式")
    pte_bits = {}
    for mm in re.finditer(r"^\|\s*bit(\d+)\s*\|\s*([A-Za-z ]+?)\s*\|", pte_sec,
                          re.M):
        pte_bits.setdefault(mm.group(2).strip(), int(mm.group(1)))
    need_pte = {"READ", "WRITE", "EXEC", "Superpage", "Present"}
    if not need_pte <= set(pte_bits):
        raise OracleError("spec §2.2.3 PTE bits missing: %r"
                          % sorted(need_pte - set(pte_bits)))
    # HSJU bits [63:60]; SPF bits [15:8].
    pte_super = (((1 << 3) | (1 << 2) | (1 << 0)) << 60) | (0xFF << 8)
    for name in ("READ", "WRITE", "EXEC", "Superpage", "Present"):
        pte_super |= 1 << pte_bits[name]

    m = re.search(r"^\|\s*8\s*\|\s*0\s*\|\s*current run mode", spec, re.M)
    if not m:
        raise OracleError("spec §4.7: cfx_hart cg8 rc0 current run mode row not found")

    cfx2rd_op = _opcode_value(root, "cfx2rd_crrr_cfx")
    cfx2rc_op = _opcode_value(root, "cfx2rc_crrr_cfx")
    trap_op = _opcode_value(root, "trap_ciii_cfx")
    return {
        "smon": smon_ha, "sram_base": smon_base, "sram_size": smon_size,
        "hmon_base": hmon_base, "hmon_size": hmon_size, "hmon": hmon_ha,
        "pmem_base": pmem_base,
        "entry": smon_base + entry_off,
        "stack_top": smon_base + stack_top_off,
        "sig_buf": hmon_base + sig_off,
        "exit_block": hmon_base + exit_off,
        "handler": smon_base + HANDLER_OFF,
        "scratch": smon_base + SCRATCH_OFF,
        "return_slot": smon_base + RETURN_OFF,
        "space_start": smon_base - (smon_ha << 42),
        "space_desc": desc, "space_attr": attr,
        "mask_reset": mask_reset, "switches": switches,
        "causes": causes, "modes": modes, "dma_done": dma_done,
        "pte_super": pte_super, "pt_pa": PT_PA, "data_va": DATA_VA,
        "cfx2rd_op": cfx2rd_op, "cfx2rc_op": cfx2rc_op,
        "trap_op": trap_op, "trap_word": trap_op | (smon_ha << 18),
    }


def slot_labels(case_id):
    if case_id not in SLOTS:
        raise OracleError("unknown case %r" % (case_id,))
    return SLOTS[case_id]


def mode_code(f, mode):
    return f["modes"][{"smon": "supv", "hmon": "hypv", "umon": "user"}[mode]]


def masked_vector(f):
    return (f["entry"] + 3) & ~0x3


def expected(case_id, root="."):
    """静态期望（槽里只有契约常量与探针算出的静态谓词）。"""
    f = facts(root)
    ones = (1 << 64) - 1
    if case_id == "arch-smon-001":
        return [
            f["entry"], f["stack_top"], STACK_MAGIC, SRAM_MAGIC,
            f["smon"], f["space_desc"], f["space_start"], f["sram_size"],
            f["space_attr"], 0, 0,
            f["causes"]["CFXTRAP"], f["trap_word"], ones, f["hmon"], ones,
            mode_code(f, "smon"),
            f["switches"]["user"], f["switches"]["jail"],
            f["switches"]["supv"],
            MODE_PAT, f["mask_reset"],
            ones, ASYNC_PAT, ones,
            SCRATCH_A, SCRATCH_B,
            masked_vector(f), f["handler"],
            f["dma_done"], f["pt_pa"], 1, DATA_MAGIC, END_MARKER,
        ]
    if case_id == "arch-smon-002":
        reg = f["causes"]["CFXREG"]
        perm = f["causes"]["CFXPERM"]
        return [
            f["entry"], f["smon"],
            reg, reg, reg, reg, reg, reg, reg, perm, f["smon"],
        ]
    raise OracleError("unknown case %r" % (case_id,))


def defsym(name, value):
    value &= (1 << 64) - 1
    if value >= (1 << 63):
        return ["--defsym", "%s=%d" % (name, value - (1 << 64))]
    return ["--defsym", "%s=%#x" % (name, value)]


def defsyms(case_id, root=".", tboard=0):
    """All assembly constants for the shared S probe (single source)."""
    f = facts(root)
    out = []
    for name, value in (
            ("HMON_BASE", f["hmon_base"]),
            ("SMON_BASE", f["sram_base"]),
            ("SMON_ENTRY", f["entry"]),
            ("SMON_STACK", f["stack_top"]),
            ("SMON_SIG", f["sig_buf"]),
            ("SMON_EXITB", f["exit_block"]),
            ("SMON_HND", f["handler"]),
            ("SMON_SCRATCH", f["scratch"]),
            ("SMON_RET", f["return_slot"]),
            ("SMON_RET_MODE", f["modes"]["supv"]),
            ("SMON_RET_CFX", f["hmon"]),
            ("PMEM_BASE", f["pmem_base"]),
            ("MAGIC_STACK", STACK_MAGIC),
            ("MAGIC_SRAM", SRAM_MAGIC),
            ("MODE_PAT", MODE_PAT),
            ("ASYNC_PAT", ASYNC_PAT),
            ("SCRATCH_A", SCRATCH_A),
            ("SCRATCH_B", SCRATCH_B),
            ("SMON_MASK_RESET", f["mask_reset"]),
            ("SMON_MASK_ALL", (1 << 64) - 1),
            ("VEC_WRITE", f["entry"] + 3),
            ("PT_PA", f["pt_pa"]),
            ("DATA_VA", f["data_va"]),
            ("DATA_MAGIC", DATA_MAGIC),
            ("PTE_SUPER", f["pte_super"]),
            ("TLB_INVALID_ALL", TLB_INVALID_ALL),
            ("DMA_CTRL_START", DMA_CTRL_START),
            ("DMA_ST_DONE", f["dma_done"]),
            ("DMA_ST_ERR", DMA_STATUS_ERROR),
            ("POLL_LIMIT", POLL_LIMIT),
            ("END_MARKER", END_MARKER),
            ("SMON_CASE", 1 if case_id == "arch-smon-001" else 2),
            ("TBOARD", 1 if tboard else 0)):
        out += defsym(name, value)
    return out
