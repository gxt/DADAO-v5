#!/usr/bin/env python3
"""Generate the complete DADAO assembly-instruction list.

See ``sdd/contracts/contract-asm-list.md`` (generated) and
``sdd/process/Process-01-组件补丁组织与构建编排.md`` (spec-writing conventions).

Sources
-------
* ``sdd/data/opcodes.yaml`` -- the authoritative encoding table
  (per-record ``scope`` = m1 | fp | excluded | m3), with per-field ``role``/``bank``.

Derivation rules (validated against ``toolchain/tests/unit/llvm/lit/MC/DADAO/*.s``)
---------------------------------------------------------------
* operands are the fields whose ``role`` is one of dst/src/imm/wyde_pos/
  cfxcode/cfx_cg/cfx_rc; ``opx`` fields are already encoded in the
  mnemonic and are **not** operands;
* split immediate fields (``imms18_hi/_mid/_lo``, ``immu24_b*``, ...) merge
  into one immediate operand;
* a concrete example line is built per instruction and then **verified** by
  assembling it with ``llvm-mc``.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
OPCODES = ROOT / "sdd/data/opcodes.yaml"

OPERAND_ROLES = {"dst", "src", "imm", "wyde_pos", "cfxcode", "cfx_cg", "cfx_rc"}

# LR-SC 家族前缀：旧写法 `lr_nn.o`（`lr_`）与新写法 `lr.o.nn`（`lr.`，ADR-0034 D3）同族。
_LR_PREFIXES = ("lr_", "lr.")
_SC_PREFIXES = ("sc_", "sc.")
SPLIT_SUFFIX = re.compile(r"^(imms?\d+|immu?\d+)_(?:hi|mid|lo|b\d+_\d+)$")

# 双目的指令（rrrr 格式，rdha/rdhb 均为 dst 的双目标寄存器指令）
_DUAL_TARGET_MNEMONICS = frozenset({"add.uo", "add.so", "sub.uo", "sub.so", "mul.uo", "mul.so", "clmul.o"})

# 多寄存器指令（orri 格式，immu6 = 连续寄存器个数，源和目的都用组记法）
_MULTI_REG_MNEMONICS = frozenset({
    # 寄存器复制（8 条）
    "ra2rd", "rb2rb", "rb2rd", "rd2ra", "rd2rb", "rd2rd", "rd2rf", "rf2rd",
    # rf 组内块复制（1 条，取代已删的同组纯复制）
    "rf2rf",
    # 浮点分类（2 条）
    "focls", "ftcls",
})

# 结果依赖舍入的 15 条格式转换（ADR-0050 D2）：低 6 位 = 六档 one-hot，
# 单寄存器写法 + 显式第三操作数；示例固定用 RTZ 0x04。
_ONEHOT_CONVERT = frozenset({
    "ft2it", "ft2io", "ft2ut", "ft2uo", "fo2it", "fo2io", "fo2ut", "fo2uo",
    "it2ft", "io2ft", "ut2ft", "uo2ft", "io2fo", "uo2fo", "fo2ft",
})

# 3 条精确格式转换（ADR-0050 D3）：低 6 位 SBZ，必须写 0。
_SBZ_CONVERT = frozenset({"ft2fo", "it2fo", "ut2fo"})

# Immediate width/signedness from the field base name (e.g. imms18 -> s18).
IMM_RE = re.compile(r"^imm([us]?)(\d+)$")

# Concrete example operands per role, tried in order until one assembles.
EXAMPLES = {
    "rd": ["rd8", "rd9", "rd10", "rd11", "rd1", "rd2"],
    "rb": ["rb2", "rb3", "rb1", "rb0"],
    "ra": ["ra1", "ra2"],
    "rf": ["rf2", "rf3"],
}
IMM_EXAMPLE = {"immu6": "1", "immu12": "1", "immu16": "0x1234", "immu18": "1",
               "immu24": "1", "imms12": "1", "imms14": "8", "imms18": "1",
               "imms20": "4", "imms24": "1", "imms26": "8", "wpN": "0"}

# ADR-0013 D10: assembly-layer field name mapping for ×4 address fields.
# Encoding-level names (imms12/18/24) are renamed to byte-domain names
# (imms14/20/26) in the assembly form column.  Only applies to branch/jump/
# escape; load/store (imms12) and ret (imms18) keep encoding names.
_ASM_IMM_RENAME = {"imms12": "imms14", "imms18": "imms20", "imms24": "imms26"}

# 逐指令的汇编层字段名覆盖（用户 2026-10-16 裁定）：`aip.si` 的汇编层操作数按
# **字节**书写，字段名 `imms30`（编码层 `imms18` = 字节值 >> 12 = 4 KiB 块 ⇒ 字节值
# 须为 4 KiB 整数倍）。与 `_ASM_IMM_RENAME` 同旨（汇编层名 ≠ 编码层名），倍数不同（×4096）。
_ASM_IMM_OVERRIDE = {("aip.si", "imms18"): "imms30"}
# 同一条指令的具体示例立即数：字节域、4 KiB 整数倍。
_IMM_EXAMPLE_OVERRIDE = {("aip.si", "imms18"): "4096"}


def _asm_imm_name(name: str) -> str:
    """Map encoding-level immediate field name to assembly-layer name."""
    return _ASM_IMM_RENAME.get(name, name)


def asm_field_name(mnemonic: str, name: str) -> str:
    """汇编「汇编形式」列的字段名：先查逐指令覆盖（`aip.si` ⇒ `imms30`），再落 `field_name`。"""
    override = _ASM_IMM_OVERRIDE.get((mnemonic, name))
    return override if override else field_name(name)


def base_imm(name: str) -> str:
    m = SPLIT_SUFFIX.match(name)
    return m.group(1) if m else name


def operands(entry: dict) -> list[dict]:
    out = []
    fmt = entry.get("format", "")
    for field in entry.get("fields", []):
        name = field.get("name", "")
        base = base_imm(name)
        # Infer kind from field name and format
        if name == "wpN":
            kind, bank = "wpN", None
        elif name == "cfxha":
            kind, bank = "cfxcode", None
        elif name == "cghb":
            kind, bank = "cfx_cg", None
        elif name == "rchc":
            kind, bank = "cfx_rc", None
        elif name.startswith("imm") or name == "imms12" or name == "immu6":
            kind, bank = "imm", field.get("bank")
        else:
            bank = field.get("bank")
            kind = "reg"
        if out and out[-1]["kind"] == kind == "imm":
            continue
        out.append({"kind": kind, "bank": bank, "name": base, "role": field.get("role")})
    return out


FIELD_RE = re.compile(r"^(rd|rb|ra|rf|cg|rc|cfx)([a-z]{2})$")


def field_name(name: str) -> str:
    """rdha -> rdHA；cfxha -> cfxHA；imms12/wpN 原样。"""
    m = FIELD_RE.match(name)
    return m.group(1) + m.group(2).upper() if m else name


# 无显式寄存器操作数的指令：由用户裁定其 feature
FEATURE_OVERRIDE = {
    "jump": "rb",
    # call 压栈 / ret 弹栈均走 RegRAS（ra）——用户裁定 2026-09-25
    "call": "ra", "ret": "ra",
    "swym": "imm", "fence": "cfx",
    "escape": "cfx", "trap": "cfx",
}


def primary_feature(entry: dict, ops: list[dict]) -> str:
    """指令的 feature：insn 后缀（-rd/-rb/-ra/-rf）优先；否则取 dst 的寄存器组；再否则由 FEATURE_OVERRIDE 指定。"""
    mnemonic = entry["mnemonic"]
    insn = entry["id"]
    if mnemonic in FEATURE_OVERRIDE:
        return FEATURE_OVERRIDE[mnemonic]
    if mnemonic.startswith("cfx"):
        return "cfx"
    # 浮点类指令统一 rf
    if classify(entry) == "浮点运算":
        return "rf"
    # 寄存器组块赋值 X2Y：取「非 rd 侧」（两侧都是 rd 时取 rd）
    m2 = re.fullmatch(r"(rd|rb|ra|rf)2(rd|rb|ra|rf)", mnemonic)
    if m2:
        left, right = m2.group(1), m2.group(2)
        return right if left == "rd" else left
    if insn.startswith(mnemonic + "-") and insn[len(mnemonic) + 1:] in ("rd", "rb", "ra", "rf"):
        return insn[len(mnemonic) + 1:]
    for op in ops:
        if op.get("role") == "dst" and op.get("bank") in ("rd", "rb", "ra", "rf"):
            return op["bank"]
    for op in ops:
        if op.get("bank") in ("rd", "rb", "ra", "rf"):
            return op["bank"]
    return "—"


def classify(entry: dict) -> str:
    """章节分类（优先级：cfx > rwii > 取数存数 > 控制流 > 寄存器复制 > 浮点运算 > 位宽 > 64位运算 > 其它）。"""
    m = entry["mnemonic"]
    # 核芯功能扩展 = 带 cfxha 的 5 条（`fence` 的 ha 是 cfxha，ADR-0044 起同册）
    if m in ("trap", "escape", "cfx2rd", "cfx2rc", "fence"):
        return "核芯功能扩展"
    if entry["format"] == "rwii":
        return "16位立即数操作"
    if m.startswith(("ld.", "st.", "ldm.", "stm.")):
        return "取数存数"
    if m.startswith(("br.", "jump", "call", "ret")):
        return "控制流"
    if m.startswith("cs.") or re.fullmatch(r"(rd|rb|ra|rf)2(rd|rb|ra|rf)", m):
        return "寄存器复制"
    # 浮点：操作数含 rf 寄存器，或助记符为 fo*/ft* 或形如 *2f*/*2rf*（格式转换）
    if (any(f.get("bank") == "rf" for f in entry["fields"])
            or m.startswith(("fo", "ft"))
            or re.search(r"2f|2rf", m)):
        return "浮点运算"
    if m.startswith(("lr_", "sc_", "lr.", "sc.")):
        return "其它指令"
    if re.search(r"\.(ub|sb|b)$", m):
        return "8位数据运算"
    if re.search(r"\.(uw|sw|w)$", m) or m in ("set.zw", "set.ow"):
        return "16位数据运算"
    if re.search(r"\.(ut|st|t)$", m):
        return "32位数据运算"
    if m in ("ctlz", "cttz", "ctpop"):
        # 位扫描 / 位计数（ADR-0012 D11）：**无位宽后缀**；正文见
        # SimRISC-12: 位扫描与位计数 ctlz/cttz/ctpop（orri 格式）。
        return "其它指令"
    if m == "aip.si":
        # IP 相对寻址（ADR-0029 D1；指令名 `rela.si` → `aip.si`）：`riii`，与前一行
        # 同族的 `add.si` 一样按目的 bank（rb）归「64位地址运算」（正文 SimRISC-05: IP 相对寻址）。
        return "64位地址运算"
    if re.search(r"\.(uo|so|o)$", m) or m == "add.si" or m.startswith("cmp."):
        # 64 位运算按寄存器组分：rb（地址）→ 地址运算；其余 → 数据运算
        return "64位地址运算" if any(f.get("bank") == "rb" for f in entry["fields"]) else "64位数据运算"
    return "其它指令"


SECTION_ORDER = ["取数存数", "寄存器复制", "16位立即数操作", "64位数据运算", "64位地址运算", "控制流", "浮点运算", "32位数据运算", "16位数据运算", "8位数据运算", "核芯功能扩展", "其它指令"]

# 章节「范围」标（按本章条目实际 scope 现场派生）。
# 章节名 → 标题后缀（含 `｜` 之后的内容）。
SECTION_BADGES = {
    "浮点运算": "**scope: fp（已实现）**",
}


def section_badge(cls: str, entries: list[dict]) -> str | None:
    """章节标题的「范围/状态」标（按本章条目的**实际 scope** 现场派生）。

    一章可同时含 `scope: fp` 与 `scope: excluded`（已定义编码、执行 ILLI）
    ⇒ 须逐类列出，
    不得把整章标成单一 scope（否则标题与表格内容不符）。
    """
    if cls == "浮点运算":
        n_fp = sum(1 for e in entries if e.get("scope") == "fp")
        n_ex = sum(1 for e in entries if e.get("scope") == "excluded")
        parts = [f"`scope: fp`（{n_fp} 条，已实现）"]
        if n_ex:
            parts.append(f"`scope: excluded`（{n_ex} 条，decode ILLI）")
        return " + ".join(parts)
    return None



def template(entry: dict, ops: list[dict]) -> str:
    # lr 的 rdhb 固定为 rd0，模板同样只写两个操作数
    if entry["mnemonic"].startswith(_LR_PREFIXES) and len(ops) == 3:
        ops = ops[1:]
    parts = []
    for op in ops:
        if op["kind"] == "imm":
            parts.append(op["name"])
        elif op["kind"] == "wpN":
            parts.append("wpN")
        elif op["kind"] in ("cfxcode", "cfx_cg", "cfx_rc", "cfx"):
            parts.append("cfx_<name>")
        else:
            parts.append(f"{op['bank']}N")
    if not parts:
        return entry["mnemonic"]
    return f"{entry['mnemonic']} " + ", ".join(parts)


def example_line(entry: dict, ops: list[dict], attempt: int) -> str:
    # lr 的 rdhb 固定为 rd0（spec：汇编只写两个操作数）
    if entry["mnemonic"].startswith(_LR_PREFIXES) and len(ops) == 3:
        ops = ops[1:]
    parts = []
    for op in ops:
        if op["kind"] == "imm":
            override = _IMM_EXAMPLE_OVERRIDE.get((entry["mnemonic"], op["name"]))
            parts.append(override if override else IMM_EXAMPLE.get(op["name"], "1"))
        elif op["kind"] == "wpN":
            parts.append("0")
        elif op["kind"] in ("cfxcode", "cfx_cg", "cfx_rc", "cfx"):
            parts.append("cfx_power")
        else:
            pool = EXAMPLES.get(op["bank"], ["rd8"])
            parts.append(pool[(attempt + len(parts)) % len(pool)])
    # 双目的指令（rrrr 格式，rdha/rdhb 均为 dst）：{rd8, rd9}, rd10, rd11
    if entry["format"] == "rrrr" and entry["mnemonic"] in _DUAL_TARGET_MNEMONICS:
        dst_rds = [op for op in ops if op.get("role") == "dst" and op.get("bank") == "rd"]
        srcs = [op for op in ops if op.get("role") == "src"]
        if len(dst_rds) >= 2 and len(srcs) >= 2:
            inner = ", ".join(EXAMPLES["rd"][(attempt + i) % len(EXAMPLES["rd"])] for i in range(2))
            rest = ", ".join(EXAMPLES["rd"][(attempt + i + 2) % len(EXAMPLES["rd"])] for i in range(2))
            return f"{entry['mnemonic']} {{{inner}}}, {rest}"
    # 格式转换（ADR-0050）：单寄存器 + 显式低 6 位（六档示例 0x04 / SBZ 0）
    if entry["format"] == "orri" and entry["mnemonic"] in _ONEHOT_CONVERT:
        reg_ops = [op for op in ops if op["kind"] == "reg"]
        if len(reg_ops) >= 2:
            return (f"{entry['mnemonic']} {_reg(reg_ops[0], attempt)}, "
                    f"{_reg(reg_ops[1], attempt + 1)}, 0x04")
    if entry["format"] == "orri" and entry["mnemonic"] in _SBZ_CONVERT:
        reg_ops = [op for op in ops if op["kind"] == "reg"]
        if len(reg_ops) >= 2:
            return (f"{entry['mnemonic']} {_reg(reg_ops[0], attempt)}, "
                    f"{_reg(reg_ops[1], attempt + 1)}, 0")
    # 多寄存器指令（orri 格式，immu6 = 连续寄存器个数）—— 源和目的都用组记法
    if entry["format"] == "orri" and entry["mnemonic"] in _MULTI_REG_MNEMONICS:
        reg_ops = [op for op in ops if op["kind"] == "reg"]
        if len(reg_ops) >= 2:
            dst_op, src_op = reg_ops[0], reg_ops[1]
            dst_pool = EXAMPLES.get(dst_op.get("bank") or "rd", ["rd8"])
            src_pool = EXAMPLES.get(src_op.get("bank") or "rd", ["rd8"])
            dst_start = dst_pool[(attempt) % len(dst_pool)]
            src_start = src_pool[(attempt + 1) % len(src_pool)]
            dst_group = _range(dst_start, 3)
            src_group = _range(src_start, 3)
            return f"{entry['mnemonic']} {dst_group}, {src_group}"
    if not parts:
        return entry["mnemonic"]
    return f"{entry['mnemonic']} " + ", ".join(parts)


def _range(start: str, count: int = 3) -> str:
    """`{rd8:rd10}` -- a contiguous range of `count` registers starting at `start`."""
    m = re.match(r"^([a-z]+)(\d+)$", start)
    if not m or count <= 1:
        return f"{{{start}}}"
    return f"{{{start}:{m.group(1)}{int(m.group(2)) + count - 1}}}"


def _reg(op: dict, attempt: int, nth: int = 0, field: bool = False) -> str:
    if field:
        return field_name(op["name"])
    pool = EXAMPLES.get(op.get("bank") or "rd", ["rd8"])
    return pool[(attempt + nth) % len(pool)]


def new_form(entry: dict, ops: list[dict], attempt: int = 0, field: bool = False) -> str:
    """按 sdd/spec/Toolchain-01-汇编语言.md 的语法渲染一条指令。

    field=True 时，寄存器用字段名（rdHA/rbHB/cgHB…）、立即数用字段名（imms12/wpN/immu16…），
    供表格的「汇编形式」列使用；否则给出具体示例（rd8/rb3/…）。
    """
    mnemonic = entry["mnemonic"]
    fmt = entry["format"]
    R = lambda op, nth=0: _reg(op, attempt, nth, field)
    IM = lambda op, lit: _asm_imm_name(op['name']) if field else lit
    imm_ops = [op for op in ops if op["kind"] in ("imm", "wpN")]

    # br.* —— 条件寄存器 + 目标地址（基址恒为 rb0）
    if mnemonic.startswith("br."):
        conds = ", ".join(R(op, i) for i, op in enumerate(ops) if op["kind"] == "reg")
        off = imm_ops[-1] if imm_ops else None
        offi = IM(off, "8") if off else "imms20"
        return f"{mnemonic} {{{conds}}}?, [rb0, {offi}]"

    # cs.* —— 条件寄存器在前，其余保持原序
    if mnemonic.startswith("cs."):
        ncond = 2 if mnemonic in ("cs.eq", "cs.ne") else 1
        conds = ", ".join(R(ops[i], i) for i in range(min(ncond, len(ops))))
        rest = ", ".join(R(op, ncond + i) for i, op in enumerate(ops[ncond:]))
        return f"{mnemonic} {{{conds}}}?, {rest}" if rest else f"{mnemonic} {{{conds}}}?"

    # jump/call
    if mnemonic in ("jump", "call") and fmt == "iiii":
        off = IM(imm_ops[-1], "8") if imm_ops else "imms26"
        return f"{mnemonic} [rb0, {off}]"
    if mnemonic in ("jump", "call") and fmt == "rrii":
        off = IM(imm_ops[-1], "8") if imm_ops else "imms14"
        return f"{mnemonic} [{R(ops[0])}, {R(ops[1], 1)}, {off}]"

    # ldm.*/stm.* —— 目的寄存器组（count 由组推出）+ 地址
    if mnemonic.startswith(("ldm.", "stm.")):
        dst = R(ops[0])
        if field:
            # 字段名渲染：起点字段 + 个数字段（rrri 的 immu6），显式写出终点
            start = field_name(ops[0]["name"])
            cnt = next((field_name(o["name"]) for o in ops if o.get("role") == "imm"),
                       "immu6")
            group = f"{{{start}:{start}+{cnt}-1}}"
        else:
            group = _range(dst, 3)
        return f"{mnemonic} {group}, [{R(ops[1], 1)}, {R(ops[2], 2)}]"

    # 多寄存器指令（orri 格式，immu6 = 连续寄存器个数）—— 源和目的都用组记法
    if fmt == "orri" and mnemonic in _MULTI_REG_MNEMONICS:
        reg_ops = [op for op in ops if op["kind"] == "reg"]
        if len(reg_ops) >= 2:
            dst_op, src_op = reg_ops[0], reg_ops[1]
            if field:
                # 字段名渲染：{dstHB:dstHB+immu6-1}, {srcHC:srcHC+immu6-1}
                dst_start = field_name(dst_op["name"])
                src_start = field_name(src_op["name"])
                dst_group = f"{{{dst_start}:{dst_start}+immu6-1}}"
                src_group = f"{{{src_start}:{src_start}+immu6-1}}"
            else:
                # 示例渲染：{rd8:rd10}, {ra1:ra3}（count=3）
                dst_group = _range(R(dst_op, 0), 3)
                src_group = _range(R(src_op, 1), 3)
            return f"{mnemonic} {dst_group}, {src_group}"

    # ld.*/st.*（rrii）—— 目的 + 地址
    if fmt == "rrii" and mnemonic.startswith(("ld.", "st.")):
        return f"{mnemonic} {R(ops[0])}, [{R(ops[1], 1)}, imms12]"

    # cfx 家族
    if mnemonic in ("cfx2rd", "cfx2rc"):
        return (
            f"{mnemonic} {field_name(ops[0]['name']) if field else 'cfx63'}, "
            f"{R(ops[1])}, {R(ops[2], 1)}, {R(ops[3], 2)}"
        )
    if mnemonic == "escape":
        return f"{mnemonic} cfxHA"
    if mnemonic == "trap":
        return f"{mnemonic} cfxHA, immu18"
    if mnemonic == "fence":
        return f"{mnemonic} cfxHA, immu18"

    # LR-SC 家族（lr 的 rdhb 固定 rd0，汇编只写两个操作数）
    if mnemonic.startswith(_LR_PREFIXES):
        return f"{mnemonic} {R(ops[1], 1)}, [{R(ops[2], 2)}]"
    if mnemonic.startswith(_SC_PREFIXES):
        return f"{mnemonic} {R(ops[0])}, {R(ops[1], 1)}, [{R(ops[2], 2)}]"

    # rwii —— 保持 wpN
    if fmt == "rwii":
        return f"{mnemonic} {R(ops[0])}, wpN, immu16"
    if mnemonic == "swym":
        return f"{mnemonic} {field_name(imm_ops[0]['name']) if (field and imm_ops) else '0'}"
    # 双目的指令（rrrr 格式，rdha/rdhb 均为 dst）：{rdHA, rdHB}, rdHC, rdHD
    if fmt == "rrrr" and mnemonic in _DUAL_TARGET_MNEMONICS:
        dst_rds = [op for op in ops if op.get("role") == "dst" and op.get("bank") == "rd"]
        srcs = [op for op in ops if op.get("role") == "src"]
        if len(dst_rds) >= 2 and len(srcs) >= 2:
            if field:
                inner = ", ".join(field_name(op["name"]) for op in dst_rds[:2])
                rest = ", ".join(field_name(op["name"]) for op in srcs[:2])
            else:
                inner = ", ".join(R(op, i) for i, op in enumerate(dst_rds[:2]))
                rest = ", ".join(R(op, i + 2) for i, op in enumerate(srcs[:2]))
            return f"{mnemonic} {{{inner}}}, {rest}"

    if field:
        # 默认：按原顺序渲染（寄存器用字段名、立即数按汇编层字段名）
        tokens = [asm_field_name(mnemonic, op["name"]) for op in ops]
        return f"{mnemonic} " + ", ".join(tokens) if tokens else mnemonic
    return example_line(entry, ops, attempt)


def new_template(entry: dict, ops: list[dict]) -> str:
    """Generic (placeholder) form in the new syntax, for the table column.

    .. deprecated::
        Dead code — no call sites remain.  Will be removed in a future cleanup.
    """
    mnemonic = entry["mnemonic"]
    fmt = entry["format"]
    if mnemonic.startswith("br."):
        conds = ", ".join(f"{op.get('bank') or 'rd'}N" for op in ops if op["kind"] == "reg")
        return f"{mnemonic} {{{conds}}}?, [rb0, offi]"
    if mnemonic.startswith("cs."):
        ncond = 2 if mnemonic in ("cs.eq", "cs.ne") else 1
        conds = ", ".join(f"{ops[i].get('bank') or 'rd'}N" for i in range(min(ncond, len(ops))))
        rest = ", ".join(f"{op.get('bank') or 'rd'}N" for op in ops[ncond:])
        return f"{mnemonic} {{{conds}}}?, {rest}" if rest else f"{mnemonic} {{{conds}}}?"
    if mnemonic in ("jump", "call") and fmt == "iiii":
        return f"{mnemonic} [rb0, offi]"
    if mnemonic in ("jump", "call") and fmt == "rrii":
        return f"{mnemonic} [rbN, rdN, offi]"
    if mnemonic.startswith(("ldm.", "stm.")):
        return f"{mnemonic} {{rdN:rdM}}, [rbN, rdN]"
    if fmt == "rrii" and mnemonic.startswith(("ld.", "st.")):
        return f"{mnemonic} rdN, [rbN, off]"
    if fmt == "rwii":
        return f"{mnemonic} rdN, wpN, immu16"
    if mnemonic in ("cfx2rd", "cfx2rc"):
        return f"{mnemonic} cfxN, cgN, rcN, rdN"
    if mnemonic == "escape":
        return f"{mnemonic} cfxN"
    if mnemonic == "trap":
        return f"{mnemonic} cfxN, imm"
    if mnemonic.startswith(_LR_PREFIXES):
        return f"{mnemonic} rdN, [rbN]"
    if mnemonic.startswith(_SC_PREFIXES):
        return f"{mnemonic} rdN, rdN, [rbN]"
    return template(entry, ops)


CLASS_TO_SPEC = {
    "取数存数":     "sdd/spec/SimRISC-01-取数存数.md",
    "寄存器复制":   "sdd/spec/SimRISC-02-寄存器复制.md",
    "16位立即数操作": "sdd/spec/SimRISC-03-16位立即数操作.md",
    "64位数据运算":  "sdd/spec/SimRISC-04-64位数据运算.md",
    "64位地址运算":  "sdd/spec/SimRISC-05-64位地址运算.md",
    "控制流":       "sdd/spec/SimRISC-06-控制流.md",
    "浮点运算":     "sdd/spec/SimRISC-07-浮点运算.md",
    "32位数据运算":  "sdd/spec/SimRISC-08-32位数据运算.md",
    "16位数据运算":  "sdd/spec/SimRISC-09-16位数据运算.md",
    "8位数据运算":   "sdd/spec/SimRISC-10-8位数据运算.md",
    "核芯功能扩展":  "sdd/spec/SimRISC-11-核芯功能扩展指令.md",
    "其它指令":     "sdd/spec/SimRISC-12-其它指令.md",
}

ASSEMBLY_LIST_START = "<!-- ASSEMBLY_LIST_START -->"
ASSEMBLY_LIST_END = "<!-- ASSEMBLY_LIST_END -->"
# 附录 B（合法性）标记，由 `sdd/tools/gen_legality_list.py` 生成；附录 A 必须排在它之前。
LEGALITY_START = "<!-- LEGALITY_START -->"


def _section_content(cls: str, entries: list[dict]) -> str:
    """Return the markdown table content for one category.

    The embedded block is the per-volume ``## 附录 A：汇编指令速查``: **一张表**，
    不再有 ``###`` 子标题、不带分类列（册名已表明分类）。
    """
    lines: list[str] = []
    lines.append("| 助记符 | format | feature | 汇编形式 | id |")
    lines.append("|---|---|---|---|---|")
    body = []
    for entry in entries:
        ops = operands(entry)
        ident = entry["id"]
        feature = ident.rsplit("_", 1)[-1]
        form = new_form(entry, ops, 0, field=True)
        body.append((
            ident,
            f"| `{entry['mnemonic']}` | `{entry['format']}` | `{feature}` | `{form}` | `{ident}` |",
        ))
    for _, row in sorted(body):
        lines.append(row)
    return "\n".join(lines) + "\n"


def embed_spec(entries: list[dict]) -> int:
    """Embed assembly tables into spec files, one appendix per volume.

    The table is the volume's ``## 附录 A：汇编指令速查`` and sits at
    the **end** of the volume, but always **before** ``## 附录 B：合法性检查``
    (fixed order: 附录 A → 附录 B; enforced by ``check-legality-drift`` /
    ``sdd/tools/check_legality_drift.py``).
    """
    by_class: dict[str, list[dict]] = {}
    for entry in entries:
        by_class.setdefault(classify(entry), []).append(entry)

    section_contents: dict[str, str] = {}
    for cls in SECTION_ORDER:
        if cls in by_class:
            section_contents[cls] = _section_content(cls, by_class[cls])

    for cls in SECTION_ORDER:
        if cls not in CLASS_TO_SPEC:
            continue
        spec_path = ROOT / CLASS_TO_SPEC[cls]
        if not spec_path.exists():
            print(f"gen-asm-list: WARNING: {spec_path} not found, skipping", flush=True)
            continue

        content = spec_path.read_text(encoding="utf-8")
        lines = content.split("\n")

        # Build the new appendix block (with surrounding blank lines)
        section = section_contents.get(cls, "")
        new_block = (
            f"{ASSEMBLY_LIST_START}\n"
            f"## 附录 A：汇编指令速查\n\n"
            f"{section}\n"
            f"{ASSEMBLY_LIST_END}"
        )

        # Drop the existing block wherever it sits (idempotent, position-independent)
        start_idx = None
        end_idx = None
        for i, line in enumerate(lines):
            if line.strip() == ASSEMBLY_LIST_START:
                start_idx = i
            if line.strip() == ASSEMBLY_LIST_END:
                end_idx = i
                break
        if start_idx is not None and end_idx is not None:
            lines = lines[:start_idx] + lines[end_idx + 1:]

        # Fixed order: 附录 A (this block) → 附录 B (LEGALITY_*).  The A block is
        # inserted **before** LEGALITY_START when present; otherwise it goes to
        # the end of the volume.  Blindly appending at the end would move A past
        # B on every run (non-idempotent, and breaks check-legality-drift).
        legality_idx = next(
            (i for i, line in enumerate(lines) if line.strip() == LEGALITY_START),
            None,
        )
        block_lines = new_block.split("\n")
        if legality_idx is not None:
            head = lines[:legality_idx]
            while head and head[-1].strip() == "":
                head.pop()
            lines = head + [""] + block_lines + [""] + lines[legality_idx:]
        else:
            lines = lines + ["", *block_lines]
        while lines and lines[-1].strip() == "":
            lines.pop()
        new_content = "\n".join(lines) + "\n"

        spec_path.write_text(new_content, encoding="utf-8")
        count = len(by_class.get(cls, []))
        print(f"gen-asm-list: embedded {cls}（{count} 条）-> {spec_path}")

    return 0


def plain_lines(entries: list[dict], syntax: str) -> list[str]:
    lines: list[str] = []
    by_format: dict[str, list[dict]] = {}
    for entry in entries:
        by_format.setdefault(entry["format"], []).append(entry)
    for fmt in sorted(by_format):
        lines.append(f"// ---- {fmt} ({len(by_format[fmt])} 条) ----")
        for entry in by_format[fmt]:
            ops = operands(entry)
            if syntax == "new":
                text = new_form(entry, ops, 0)
            else:
                text = example_line(entry, ops, 0)
            scope = "" if entry.get("scope", "m1") == "m1" \
                else f"  // scope: {entry.get('scope')}"
            lines.append(f"{text}{scope}")
        lines.append("")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", default=None)
    parser.add_argument(
        "--plain",
        action="store_true",
        help="emit a plain instruction listing (one instruction per line) instead of a table",
    )
    parser.add_argument(
        "--syntax",
        choices=("old", "new"),
        default="old",
        help="instruction syntax to render: 'old' (currently implemented) or "
        "'new' (sdd/spec/Toolchain-01-汇编语言.md)",
    )
    parser.add_argument(
        "--embed-spec",
        action="store_true",
        help="embed assembly tables into sdd/spec/SimRISC-XX-*.md files",
    )
    args = parser.parse_args()

    entries = yaml.safe_load(OPCODES.read_text())

    if args.embed_spec:
        return embed_spec(entries)

    # --- 从 entries 推导计数（消除硬编码）---
    total = len(entries)
    n_m1 = sum(1 for e in entries if e.get("scope") == "m1")
    n_fp = sum(1 for e in entries if e.get("scope") == "fp")
    n_excluded = sum(1 for e in entries if e.get("scope") == "excluded")
    n_m3 = sum(1 for e in entries if e.get("scope") == "m3")
    n_m8 = sum(1 for e in entries if e.get("scope") == "m8")
    n_m9 = sum(1 for e in entries if e.get("scope") == "m9")

    if args.plain:
        header = (
            f"// DADAO 指令清单（{'新语法（规范草案，待实现）' if args.syntax == 'new' else '旧语法（当前已实现）'}）\n"
            # 冻结：本行是 `sdd/contracts/contract-asm-list.md` 的**生成物文本**，
            # 合约侧（本任务范围外）逐字节一致，不得随目录迁移改写。
            f"// 生成器：tools/llvm/gen_asm_list.py --plain --syntax {args.syntax}\n"
            f"// 来源：sdd/data/opcodes.yaml（{total} 条 = scope m1 {n_m1} + scope fp {n_fp} + scope excluded {n_excluded} + scope m3 {n_m3} + scope m8 {n_m8} + scope m9 {n_m9}）\n"
            f"// 新语法规范：sdd/spec/Toolchain-01-汇编语言.md\n\n"
        )
        text = header + "\n".join(plain_lines(entries, args.syntax)) + "\n"
        if args.output is not None:
            Path(args.output).write_text(text, encoding="utf-8")
            print(f"gen-asm-list: {len(entries)} entries ({args.syntax} syntax) -> {args.output}")
        else:
            sys.stdout.write(text)
            print(f"gen-asm-list: {len(entries)} entries ({args.syntax} syntax) -> stdout", file=sys.stderr)
        return 0

    # --- 范围/状态统计（从 entries 推导）---
    _by_class_tmp: dict[str, list[dict]] = {}
    for entry in entries:
        _by_class_tmp.setdefault(classify(entry), []).append(entry)
    _fp_chapter = len(_by_class_tmp.get("浮点运算", []))
    _fp_chapter_entries = _by_class_tmp.get("浮点运算", [])
    _fp_chapter_fp = sum(1 for e in _fp_chapter_entries if e.get("scope") == "fp")
    _fp_chapter_ex = sum(1 for e in _fp_chapter_entries
                         if e.get("scope") == "excluded")
    # `scope: excluded` 条目按章分布 —— 现场派生，不写死（现行 0 条：词表保留备用）。
    _excluded_by_class: dict[str, int] = {}
    for e in entries:
        if e.get("scope") == "excluded":
            cls = classify(e)
            _excluded_by_class[cls] = _excluded_by_class.get(cls, 0) + 1
    _excluded_dist = " + ".join(
        f"{cls} {n} 条"
        for cls in SECTION_ORDER
        if (n := _excluded_by_class.get(cls))
    )
    _excluded_clause = (
        f"`scope: excluded` 共 {n_excluded} 条，按章分布为 {_excluded_dist}"
        if _excluded_dist else
        f"`scope: excluded` 现 {n_excluded} 条（无该分区记录：`cfxld`/`cfxst` 已删）"
    )
    _fp_status = (f"`scope: fp` {_fp_chapter_fp} 条（已实现）"
                  + (f" + `scope: excluded` {_fp_chapter_ex} 条（decode ILLI）"
                     if _fp_chapter_ex else ""))

    by_format: dict[str, list[dict]] = {}
    for entry in entries:
        by_format.setdefault(entry["format"], []).append(entry)

    rows = []
    by_class: dict[str, list[dict]] = {}
    for entry in entries:
        by_class.setdefault(classify(entry), []).append(entry)
    for cls in SECTION_ORDER:
        if cls not in by_class:
            continue
        badge = section_badge(cls, by_class[cls])
        if badge:
            rows.append(
                f"\n### {cls}（{len(by_class[cls])} 条）｜ {badge}\n"
            )
        else:
            rows.append(f"\n### {cls}（{len(by_class[cls])} 条）\n")
        rows.append("| 助记符 | format | feature | 汇编形式 | id |")
        rows.append("|---|---|---|---|---|")
        body = []
        for entry in by_class[cls]:
            ops = operands(entry)
            # id 为权威值（opcodes.yaml），feature 由 id 末段取出
            ident = entry["id"]
            feature = ident.rsplit("_", 1)[-1]
            form = new_form(entry, ops, 0, field=True)
            body.append((
                ident,
                f"| `{entry['mnemonic']}` | `{entry['format']}` | `{feature}` | `{form}` | `{ident}` |",
            ))
        rows.extend(row for _, row in sorted(body))  # 每个表格按 id 升序排序

    header = f"""# DADAO 汇编指令表（新语法）

> **生成器**：`tools/llvm/gen_asm_list.py`（生成物，勿手工编辑；改生成器后重跑）
> **源**：`sdd/data/opcodes.yaml`（{total} 条 = scope m1 {n_m1} + `scope: fp` {n_fp} + `scope: excluded` {n_excluded} + `scope: m3` {n_m3} + `scope: m8` {n_m8} + `scope: m9` {n_m9}）
> **语法**：`sdd/spec/Toolchain-01-汇编语言.md`（**v1 生效，待实现**）
> **分章**：取数存数 / **寄存器复制**（`cs.*` 与寄存器组→寄存器组） / **16位立即数操作**（rwii 格式） / **64位数据运算** / **64位地址运算** / 控制流 / 浮点运算 / **32位数据运算** / **16位数据运算** / **8位数据运算** / 核芯功能扩展（`trap`/`escape`/`cfx2rd`/`cfx2rc`/`fence`） / 其它指令（原子 / 空转 / 位扫描与位计数）
> **范围与状态**（用户裁定 2026-10-03：`scope` 表范围）：**浮点运算**（{_fp_chapter} 条）：{_fp_status}；`scope: m1` {n_m1} 条为当前有效书写形式；{_excluded_clause}
> **注（`scope: fp` 范围总账 = {n_fp} 条）**：浮点运算章 {_fp_chapter_fp} 条（OPC-RF 子表）+ 取数存数 8 条（`ld.*`/`st.*`/`ldm.*`/`stm.*` 的 `rf` 形式）+ 寄存器复制 6 条（`cs.n/z/p-rf`、`rd2rf`/`rf2rd`、`rf2rf`）+ 16位立即数操作 1 条（`set.w-rf`）
> **注（`ldm.*`/`stm.*` 的组记法）**：汇编形式列的 `{{rdHA:rdHA+immu6-1}}` 表示「以 `rdHA` 为起点、个数由 `immu6` 字段决定的连续寄存器组」（字面语法见 `sdd/spec/Toolchain-01-汇编语言.md` §4.2）
> **列**：助记符 ｜ format ｜ feature ｜ 汇编形式（字段名，如 `rdHA`） ｜ id（= 助记符_format_feature）

## 立即数范围速查

| 字段 | 范围 | 说明 |
|---|---|---|
| `imms12` | s12: -2048..2047 | 访存偏移（字节，无 `%4` 要求） |
| `imms14` | bytes: [-8192, 8188]，`%4==0` | 跳转/分支 rrii 偏移（字节→编码 `>>2`） |
| `imms18` | s18: -131072..131071 | `ret` 返回值（非地址，无 `%4` 要求）；`aip.si` 的**编码层** 4 KiB 块偏移（`<<12`；汇编层按字节写 `imms30`） |
| `imms20` | 跳转/分支 bytes: [-524288, 524284]，`%4==0`；`escape` 不使用该字段（`imms18` 必须为 0） | 跳转/分支 riii 偏移（字节→编码 `>>2`） |
| `imms24` | s24: -8388608..8388607 | 编码层字段（非汇编层直接使用） |
| `imms26` | bytes: [-33554432, 33554428]，`%4==0` | 跳转 iiii 偏移（字节→编码 `>>2`） |
| `imms30` | bytes: [-536870912, 536866816]，`%4096==0` | `aip.si` 的**汇编层**操作数（字节；编码 `imms18 = bytes >> 12`） |
| `immu6` | u6: 0..63 | |
| `immu12` | u12: 0..4095 | |
| `immu16` | u16: 0..65535 | |
| `immu18` | u18: 0..262143 | |
| `immu24` | u24: 0..16777215 | |
| `wpN` | wyde 位置 0..3 | |
"""

    out = Path(args.output) if args.output is not None else ROOT / "sdd/contracts/contract-asm-list.md"
    out.write_text(header + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"gen-asm-list: {len(entries)} entries -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
