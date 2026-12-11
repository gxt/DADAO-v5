#!/usr/bin/env python3
"""generate_lit_vectors.py — 机械生成 lit MC 编码用例（TESTCASES-037t）。

**Spec-first / 禁反填（硬约束）**：本脚本的期望编码**只**从
``contracts/opcodes.yaml``（``op``/``value``/``mask``/``fields`` + 下述
确定性操作数赋值规则）机械派生，**从不**调用任何外部工具（本脚本
仅用标准库 + PyYAML，不启动子进程）——因此**任何期望值都不可能
从实现反填**。生成物由 ``llvm-mc``（被测实现）执行校验，方向为
「契约 → 期望」，而非「实现 → 期望」。

真源遍历（机械、无人工挑拣）：
  遍历 ``contracts/opcodes.yaml`` **全部**记录（按 ``(format, id)`` 排序），逐条
  生成一个用例；覆盖无法以「隐藏记录」方式被裁掉（生成器对**记录总数**与
  **可汇编记录数**现场统计并打印）。

输出（随产物入库，可重跑、幂等）：
  1. ``toolchain/tests/unit/llvm/lit/MC/DADAO/gen-fast.s``：**受控子集**（每个「操作数形态」
     取排序后首条记录），随既有 ``check-lit`` 进 ``make check``。
  2. ``toolchain/tests/unit/llvm/lit/MC/DADAO-gen/{lit.cfg.py,gen-*.s}``：**全量档**，由
     opt-in 目标 ``make check-lit-full`` 承载，**不进** ``make check``。

计数不写死：脚本只**现场统计**并打印，不把具体数字写入源码/文档。
"""

import os
import re
import sys

try:
    import yaml as _yaml
except ImportError:  # pragma: no cover
    sys.exit("ERROR: PyYAML 未安装。运行: pip install pyyaml")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OPCODES = os.path.join(REPO, "contracts", "opcodes.yaml")
# cfx alias runtime table (LLVM-135t): the *printer* spells cfx operands with
# these names, so the ASM expectation for ciii/crrr cases is derived from the
# same contract data the toolchain reads at run time.  Selection rule below
# mirrors llvm/lib/Target/DADAO/MCTargetDesc/DADAOCfxAliasTable.cpp
# (exact register before a covering array, then the lexicographically first
# name) -- a mismatch shows up as a failing ASM check, never silently.
ALIASES = os.path.join(REPO, "contracts", "cfx-aliases.txt")


def _load_cfx_aliases():
    """-> (scalar{cfxha: [name]}, regs[(cfxha, cg, base, count, stride, name)]).

    `reg` rows are contiguous (stride 1); `array` rows (format=2) carry an
    explicit element stride, ``rc = base + N*stride``.
    """
    scalar, regs = {}, []
    with open(ALIASES, "r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if parts[0] == "scalar":
                scalar.setdefault(int(parts[2]), []).append(parts[1])
            elif parts[0] == "reg":
                regs.append((int(parts[2]), int(parts[3]), int(parts[4]),
                             int(parts[5]), 1, parts[1]))
            elif parts[0] == "array":
                regs.append((int(parts[2]), int(parts[3]), int(parts[4]),
                             int(parts[5]), int(parts[6]), parts[1]))
    return scalar, regs


CFX_SCALARS, CFX_REGS = _load_cfx_aliases()


def _cfx_scalar_name(cfxha):
    names = CFX_SCALARS.get(cfxha)
    return sorted(names)[0] if names else None


def _cfx_reg_name(cfxha, cg, rc):
    best = None
    for ha, c, base, count, stride, name in CFX_REGS:
        if ha != cfxha or c != cg or rc < base or (rc - base) % stride:
            continue
        if (rc - base) // stride >= count:
            continue
        key = (0 if count == 1 else 1, name)
        if best is None or key < best[0]:
            best = (key, base, count, stride, name)
    if best is None:
        return None
    _key, base, count, stride, name = best
    return name if count == 1 else "%s[%d]" % (name, (rc - base) // stride)


def _printed_asm(asm, assigns, fmt):
    """The form `llvm-mc -filetype=asm` / objdump print for this cfx case."""
    if fmt == "ciii":
        name = _cfx_scalar_name(assigns["cfxha"])
        if name:
            return asm.replace("cfx%d" % assigns["cfxha"], name, 1)
        return asm
    if fmt == "crrr":
        name = _cfx_reg_name(assigns["cfxha"], assigns["cghb"], assigns["rchc"])
        if name:
            return asm.replace("cfx%d, cg%d, rc%d" % (assigns["cfxha"],
                                                      assigns["cghb"],
                                                      assigns["rchc"]),
                               name, 1)
        return asm
    return asm

GENERATOR_PATH = "tools/testcases/generate_lit_vectors.py"
FAST_FILE = os.path.join(REPO, "toolchain", "tests", "unit", "llvm", "lit", "MC",
                         "DADAO", "gen-fast.s")
FULL_DIR = os.path.join(REPO, "toolchain", "tests", "unit", "llvm", "lit",
                        "MC", "DADAO-gen")

# ── 操作数形态分类（用于「受控子集」机械选取；不手工挑拣）──────────────
# orri 的「多寄存器块赋值/纯复制」形态：目的/源均为 {start:end} 组，
# immu6 = 连续寄存器个数（ADR-0050 D4）。其余 orri 为「立即数」形态。
ORRI_BLOCK = {
    "rd2rd", "rd2ra", "ra2rd", "rb2rb", "rd2rb", "rb2rd", "rd2rf", "rf2rd",
    "rf2rf", "ftcls", "focls",
}
# 结果依赖舍入的 15 条格式转换（ADR-0050 D2）：单寄存器 + 六档 one-hot；
# 正例统一取 RTZ 0x04。
ORRI_ONEHOT = {
    "it2ft", "io2ft", "ut2ft", "uo2ft", "io2fo", "uo2fo", "fo2ft",
    "ft2it", "ft2io", "ft2ut", "ft2uo", "fo2it", "fo2io", "fo2ut", "fo2uo",
}
# 3 条精确格式转换（ADR-0050 D3）：低 6 位 SBZ，必须为 0。
ORRI_SBZ = {"ft2fo", "it2fo", "ut2fo"}
# ftroot/foroot：spec 用「标量 3 操作数」形态，immu6 = n（仅 n=2）。
ORRI_ROOTN = {"ftroot", "foroot"}

# 名字 → 位域（helper）
def _lo_hi(bits):
    inner = bits.strip().strip("[]")
    hi, lo = inner.split(":")
    return int(lo), int(hi)


def _field(rec, name):
    for f in rec["fields"]:
        if f["name"] == name:
            return f
    raise KeyError("record %s has no field %s" % (rec["id"], name))


def _reg(bank, num):
    return "%s%d" % (bank, num)


def _encode(rec, assigns):
    """word = value | Σ(field_value << lo)；assigns: {field_name: value}。"""
    value = rec["value"]
    word = int(value, 16) if isinstance(value, str) else int(value)
    for name, val in assigns.items():
        f = _field(rec, name)
        lo, hi = _lo_hi(f["bits"])
        width = hi - lo + 1
        word |= (int(val) & ((1 << width) - 1)) << lo
    return word & 0xFFFFFFFF


def _be_bytes(word):
    return " ".join("%02x" % ((word >> (8 * (3 - i))) & 0xFF) for i in range(4))


def _align_of(rec):
    """从 legality 中提取对齐（`aligned(N)`）；无则 1。"""
    for leg in rec.get("legality") or []:
        if leg.startswith("aligned("):
            return int(leg[len("aligned("):-1])
    return 1


# --------------------------------------------------------------------------
# 逐 format 生成「规范操作数文本 + 字段赋值」
# --------------------------------------------------------------------------
def _build_positive(rec):
    """返回 (asm_text, assigns, shape_key)；无法以确定形态表达则抛 ValueError。"""
    fmt = rec["format"]
    mn = rec["mnemonic"]
    fields = rec["fields"]

    if fmt == "iiii":
        imm = 12 >> 2                      # 字节偏移 12
        return "%s [rb0, 12]" % mn, {"imms24": imm}, "iiii"

    if fmt == "oiii":
        return "swym 8", {"immu18": 8}, "oiii-swym"

    if fmt == "ciii":
        if mn == "escape":
            # DADAO-12 / ADR-0061 R3：唯一操作数是 cfxHA，imms18 是
            # SBZ（编码恒 0）；出口意图在 cfx 的 cg5 rc0–rc3（rc2 为返回 IP）。
            return ("escape cfx63",
                    {"cfxha": 63, "imms18": 0}, "ciii-escape")
        if mn == "fence":
            # ADR-0044 D3: hb=immu18[17:12]=0; pred=1 (cr), succ=0 => immu18=0x40.
            return ("fence cfx63, 64",
                    {"cfxha": 63, "immu18": 0x40}, "ciii-fence")
        return "trap cfx63, 1", {"cfxha": 63, "immu18": 1}, "ciii-trap"

    if fmt == "crrr":
        return ("%s cfx63, cg8, rc1, rd8" % mn,
                {"cfxha": 63, "cghb": 8, "rchc": 1, "rdhd": 8}, "crrr")

    if fmt == "rwii":
        dst = fields[0]
        return ("%s %s, wp1, 0x1234" % (mn, _reg(dst["bank"], 8)),
                {dst["name"]: 8, "wpN": 1, "immu16": 0x1234}, "rwii")

    if fmt == "riii":
        f0 = fields[0]
        if mn == "add.si":
            return ("add.si %s, 8" % _reg(f0["bank"], 8),
                    {f0["name"]: 8, "imms18": 8}, "riii-alu")
        if mn == "aip.si":
            # IP 相对寻址（ADR-0029 D1 / SimRISC-05: IP 相对寻址）：`riii` 的「dst, imm」
            # 形态（非分支形态）；指令名 `rela.si` → `aip.si`（用户 2026-10-16 裁定）。
            # 汇编层操作数按**字节**书写（字段名 `imms30`，须为 4 KiB 整数倍，
            # 范围 ±512 MiB；Toolchain-01）⇒ 编码层 `imms18 = bytes >> 12`
            # （4 KiB 块）。故示例写字节值 `32768`（= 8 块），`assigns` 的
            # `imms18` 仍为 8 —— 期望编码与 SPEC-145t 的块单位写法**逐字节相同**。
            return ("aip.si %s, 32768" % _reg(f0["bank"], 8),
                    {f0["name"]: 8, "imms18": 8}, "riii-alu")
        if mn == "ret":
            return "ret rd8, 8", {"rdha": 8, "imms18": 8}, "riii-ret"
        # br.*（条件组 + [rb0, 字节偏移]）
        return ("%s {%s}?, [rb0, 12]" % (mn, _reg(f0["bank"], 8)),
                {f0["name"]: 8, "imms18": 12 >> 2}, "riii-branch")

    if fmt == "rrrr":
        if mn in ("add.uo", "add.so", "sub.uo", "sub.so", "mul.uo", "mul.so",
                  # clmul.o (ADR-0035; LLVM-122t): same rrrr dual-destination
                  # form, two distinct halves `{rdHA(high), rdHB(low)}`.
                  "clmul.o"):
            a, b, c, d = fields
            return ("%s {%s, %s}, %s, %s" % (mn, _reg(a["bank"], 8),
                                             _reg(b["bank"], 9),
                                             _reg(c["bank"], 10),
                                             _reg(d["bank"], 11)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 10, d["name"]: 11},
                    "rrrr-dst2")
        if mn in ("cs.eq", "cs.ne"):
            a, b, c, d = fields
            return ("%s {%s, %s}?, %s, %s" % (mn, _reg(a["bank"], 8),
                                              _reg(b["bank"], 9),
                                              _reg(c["bank"], 10),
                                              _reg(d["bank"], 11)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 10, d["name"]: 11},
                    "rrrr-cs2")
        if mn in ("ftfma", "fofma"):
            # Fused multiply-add (LLVM-123t; SPEC-157t): one destination +
            # three sources, written without grouping braces.
            a, b, c, d = fields
            return ("%s %s, %s, %s, %s" % (mn, _reg(a["bank"], 8),
                                           _reg(b["bank"], 9),
                                           _reg(c["bank"], 10),
                                           _reg(d["bank"], 11)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 10, d["name"]: 11},
                    "rrrr-fma")
        if mn in ("cs.n", "cs.z", "cs.p"):
            a, b, c, d = fields
            return ("%s {%s}?, %s, %s, %s" % (mn, _reg(a["bank"], 8),
                                              _reg(b["bank"], 9),
                                              _reg(c["bank"], 10),
                                              _reg(d["bank"], 11)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 10, d["name"]: 11},
                    "rrrr-cs1")
        raise ValueError("unhandled rrrr mnemonic %s" % mn)

    if fmt == "rrii":
        if mn in ("jump", "call"):
            a, b, c = fields
            return ("%s [%s, %s, 96]" % (mn, _reg(a["bank"], 8),
                                         _reg(b["bank"], 9)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 96 >> 2}, "rrii-jump")
        if mn.startswith("cmp."):
            a, b, c = fields
            return ("%s %s, %s, 1" % (mn, _reg(a["bank"], 8), _reg(b["bank"], 9)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 1}, "rrii-cmp")
        if mn.startswith("br."):
            a, b, c = fields
            return ("%s {%s, %s}?, [rb0, 16]" % (mn, _reg(a["bank"], 8),
                                                 _reg(b["bank"], 9)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 16 >> 2}, "rrii-branch")
        # ld./st.*（访存：dst/src, [rb, 字节偏移]）
        if mn.startswith(("ld.", "st.")):
            a, b, c = fields
            imm = _align_of(rec)
            return ("%s %s, [rb9, %d]" % (mn, _reg(a["bank"], 8), imm),
                    {a["name"]: 8, b["name"]: 9, c["name"]: imm}, "rrii-mem")
        raise ValueError("unhandled rrii mnemonic %s" % mn)

    if fmt == "rrri":
        a, b, c, d = fields       # 组起始, rb 基址, rd 偏移, immu6=count
        return ("%s {%s}, [rb0, rd9]" % (mn, _reg(a["bank"], 8)),
                {a["name"]: 8, b["name"]: 0, c["name"]: 9, d["name"]: 1},
                "rrri")

    if fmt == "orrr":
        a, b, c = fields
        # lr/sc（ADR-0034 D3-D6；LLVM-121t）：地址写成 `[rb]`——lr/sc 的编码没有
        # 偏移字段，地址就是 rbHD 本身。`lr` 的 hb 固定 rd0（SimRISC-12: LR-SC指令），
        # 汇编只写两个操作数；`sc` 三个（状态/值/地址）。
        if mn.startswith("lr."):
            return ("%s %s, [%s]" % (mn, _reg(b["bank"], 9),
                                     _reg(c["bank"], 1)),
                    {b["name"]: 9, c["name"]: 1}, "orrr-lr")
        if mn.startswith("sc."):
            return ("%s %s, %s, [%s]" % (mn, _reg(a["bank"], 8),
                                         _reg(b["bank"], 9),
                                         _reg(c["bank"], 1)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 1}, "orrr-sc")
        return ("%s %s, %s, %s" % (mn, _reg(a["bank"], 8), _reg(b["bank"], 9),
                                   _reg(c["bank"], 10)),
                {a["name"]: 8, b["name"]: 9, c["name"]: 10}, "orrr")

    if fmt == "orri":
        a, b, c = fields
        if mn in ORRI_ROOTN:
            # ftroot/foroot rfHB, rfHC, n（仅 n=2）
            return ("%s %s, %s, 2" % (mn, _reg(a["bank"], 8), _reg(b["bank"], 9)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 2}, "orri-rootn")
        if mn in ORRI_BLOCK:
            # {dst:…}, {src:…}，count=1
            return ("%s {%s}, {%s}" % (mn, _reg(a["bank"], 8), _reg(b["bank"], 9)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 1}, "orri-block")
        if mn in ORRI_ONEHOT:
            # 单寄存器，低 6 位 = 六档 one-hot（示例取 RTZ 0x04）
            return ("%s %s, %s, 4" % (mn, _reg(a["bank"], 8), _reg(b["bank"], 9)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 4}, "orri-onehot")
        if mn in ORRI_SBZ:
            # 单寄存器，低 6 位 SBZ = 0
            return ("%s %s, %s, 0" % (mn, _reg(a["bank"], 8), _reg(b["bank"], 9)),
                    {a["name"]: 8, b["name"]: 9, c["name"]: 0}, "orri-sbz")
        # 立即数形态：ext./shr./shl. dst, src, imm
        return ("%s %s, %s, 1" % (mn, _reg(a["bank"], 8), _reg(b["bank"], 9)),
                {a["name"]: 8, b["name"]: 9, c["name"]: 1}, "orri-imm")

    raise ValueError("unsupported format %s (id=%s)" % (fmt, rec["id"]))


# `scope: excluded` 但**汇编器实现**的记录 ⇒ 正例（编码 + 汇编往返），不是反例。
#
# 判据是**机械**的、不写名单：汇编器是否实现某助记符 ⇔ 后端 `.td` 里是否有它的
# def（`DADAOInstrInfo.td` / `DADAOInstrInfoFP.td`，读其**提交物补丁**，故门控在
# 干净检出上也能跑）。曾经的名单（fence + 24 条 lr/sc）会随 `.td` 落地而过期：
# `clmul.o`（ADR-0035 / LLVM-122t）加 def 后「无 `.td` ⇒ UNREC」的前提失效，反例
# 必然从拒绝变成功——按 def 存在与否判定后，同类问题不会再复发。
TD_PATCHES = (
    os.path.join(REPO, "toolchain", "llvm-project", "patches", "llvm", "lib",
                 "Target", "DADAO", "DADAOInstrInfo.td.patch"),
    os.path.join(REPO, "toolchain", "llvm-project", "patches", "llvm", "lib",
                 "Target", "DADAO", "DADAOInstrInfoFP.td.patch"),
)
_TD_DEF_RE = re.compile(r'^def\s+\w+\s*:\s*DADAO\w+\s*<\s*"([^"]+)"', re.MULTILINE)


def _td_mnemonics():
    """有提交 `.td` def 的助记符集合（⇒ 汇编器受理）。"""
    mnem = set()
    for path in TD_PATCHES:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                patch = fh.read()
        except OSError:
            continue
        # 新文件补丁：正文行以 '+' 开头；跳过 '+++' 文件头与 '---'/'@@'/'index'。
        body = "\n".join(line[1:] for line in patch.splitlines()
                         if line.startswith("+") and not line.startswith("+++"))
        mnem.update(_TD_DEF_RE.findall(body))
    return frozenset(mnem)


def _is_negative(rec):
    """scope: excluded 且**汇编器不实现**（无 `.td` def）⇒ 反例（须显式拒绝）。"""
    return (rec.get("scope") == "excluded"
            and rec["mnemonic"] not in _td_mnemonics())


def _negative_text(rec):
    fmt = rec["format"]
    mn = rec["mnemonic"]
    if fmt == "orrr":          # lr（rd, [rb, imm]）/ sc（rd, rd, [rb, imm]）——spec
        if mn.startswith(("ft", "fo")):
            # ftmin/ftmax/fomin/fomax（最小最大值：rf 目的 + 2 个 rf 源，SPEC-159t）
            return "%s rf8, rf9, rf10" % mn
        if mn.startswith(("sc_", "sc.")):
            return "%s rd8, rd9, [rb1, 0]" % mn
        return "%s rd9, [rb1, 0]" % mn
    if fmt == "rrrr":          # clmul.o（ADR-0035；双目的与 mul.* 同形）
        return "%s {rd8, rd9}, rd10, rd11" % mn
    if fmt == "orri":          # ftrnd/fornd（取整：rf 目的 + 6 位模式立即数）
        return "%s rf8, rf9, 1" % mn
    raise ValueError("no negative form for %s" % rec["id"])


def build_case(rec):
    """返回 dict(id, mnemonic, format, scope, spec_cite, kind, shape, asm|None, word|None)。"""
    base = {
        "id": rec["id"],
        "mnemonic": rec["mnemonic"],
        "format": rec["format"],
        "scope": rec.get("scope", ""),
        "spec_cite": rec.get("spec_cite", ""),
    }
    if _is_negative(rec):
        base.update(kind="negative", shape="excluded",
                    asm=_negative_text(rec), word=None)
        return base
    asm, assigns, shape = _build_positive(rec)
    base.update(kind="positive", shape=shape, asm=asm,
                asm_check=_printed_asm(asm, assigns, rec["format"]),
                word=_encode(rec, assigns))
    return base


# --------------------------------------------------------------------------
# 渲染
# --------------------------------------------------------------------------
_RUN_OBJ = (
    "@@ RUN: %llvm_mc --triple=dadao-unknown-elf -filetype=obj %s -o %t\n"
    "@@ RUN: %llvm_objdump -d --triple=dadao-unknown-elf %t | "
    "%FileCheck %s --check-prefix=OBJ\n"
    "@@ RUN: %llvm_mc --triple=dadao-unknown-elf -filetype=asm %s | "
    "%FileCheck %s --check-prefix=ASM\n"
)


def _header(kind, source, extra=""):
    bar = "@@ " + "=" * 70 + "\n"
    return (
        bar
        + "@@ GENERATED by %s — DO NOT EDIT\n" % GENERATOR_PATH
        + "@@ %s\n" % kind
        + "@@ 期望编码机械派生自 contracts/opcodes.yaml（op/value/mask/fields）；\n"
        + "@@ 无 llvm-mc/llc/QEMU 反填。重跑: python3 %s\n" % GENERATOR_PATH
        + "@@ source: %s\n" % source
        + extra
        + bar
    )


def _render_positive(cases):
    """返回单个 .s 文件内容（正例：llvm_mc→obj→objdump→FileCheck OBJ + ASM 往返）。"""
    out = [_header("lit MC 编码正例", "contracts/opcodes.yaml", _RUN_OBJ), "\n.text\n"]
    for c in cases:
        mnem = c["mnemonic"]
        word = c["word"]
        out.append("\n@@ @src %s %08x | %s\n"
                   % (c["id"], word, c["spec_cite"]))
        out.append("@@ OBJ: {{[0-9a-f]+:}} %s{{.*}}%s\n" % (_be_bytes(word), mnem))
        out.append("@@ ASM: %s\n" % c.get("asm_check", c["asm"]))
        out.append("%s\n" % c["asm"])
    return "".join(out)


def _render_negative(cases):
    out = [_header("lit MC 编码反例（scope: excluded 且汇编器不实现 ⇒ 须显式拒绝）",
                   "contracts/opcodes.yaml")]
    # 每个反例一条独立 RUN（echomac 单条 → 必须报 unrecognized）
    for c in cases:
        out.append("@@ RUN: echo '%s' | %%not %%llvm_mc --triple=dadao-unknown-elf "
                   "-filetype=obj -o /dev/null 2>&1 | "
                   "%%FileCheck %%s --check-prefix=UNREC\n" % c["asm"])
    out.append("\n.text\n")
    out.append("@@ UNREC: error: unrecognized instruction mnemonic\n")
    for c in cases:
        out.append("\n@@ @src %s | %s\n" % (c["id"], c["spec_cite"]))
        out.append("@@ %s（scope: excluded，汇编器 MUST 拒绝）\n" % c["asm"])
    return "".join(out)


# --------------------------------------------------------------------------
# 校验（生成器自检：捕获重复词/歧义，避免生成不可判定的 OBJ 行）
# --------------------------------------------------------------------------
def _load_records():
    with open(OPCODES, "r", encoding="utf-8") as fh:
        recs = _yaml.safe_load(fh)
    if not isinstance(recs, list):
        raise SystemExit("opcodes.yaml 顶层必须是列表")
    return recs


def _selfcheck(cases):
    """(word&mask)==value 且全表唯一匹配；否则该 OBJ 行不可判定 ⇒ 生成器 MUST 失败。"""
    recs = _load_records()
    table = [(r["id"], r["mnemonic"], int(r["mask"], 16), int(r["value"], 16))
             for r in recs]
    for c in cases:
        if c["kind"] != "positive":
            continue
        m = [t for t in table if (c["word"] & t[2]) == t[3]]
        if len(m) != 1:
            raise SystemExit(
                "generator self-check FAIL: %s word=0x%08X matched %d records %s"
                % (c["id"], c["word"], len(m), [x[0] for x in m]))
        if m[0][1] != c["mnemonic"]:
            raise SystemExit(
                "generator self-check FAIL: %s word=0x%08X matched mnemonic %s"
                % (c["id"], c["word"], m[0][1]))


LIT_CFG = '''# -*- Python -*-
# GENERATED suite config for toolchain/tests/unit/llvm/lit/MC/DADAO-gen (TESTCASES-037t).
# Resolves llvm-mc/llvm-objdump/FileCheck from the install-root host toolchain.
import os
import sys
import lit.formats

config.name = "DADAO-MC-gen"
config.test_source_root = os.path.dirname(__file__)
config.suffixes = [".s"]
config.test_format = lit.formats.ShTest(False)

here = os.path.dirname(os.path.abspath(__file__))
root = here
while (root != os.path.dirname(root)
       and not os.path.isfile(os.path.join(root, "manifests",
                                           "install-dirs.lock.toml"))):
    root = os.path.dirname(root)
sys.path.insert(0, os.path.join(root, "tools", "infra"))
import paths as dadao_paths

tools_dir = getattr(config, "llvm_tools_dir", None) or os.environ.get(
    "LLVM_TOOLS_DIR", "") or str(dadao_paths.host_toolchain_bin())
if not os.path.isdir(tools_dir):
    sys.exit("lit.cfg.py: could not locate LLVM tools directory; run 'make install-host' first")
tools_dir = os.path.abspath(tools_dir)
for tool in ("llvm-mc", "llvm-objdump", "llvm-readobj", "FileCheck", "not"):
    config.substitutions.append(("%" + tool.replace("-", "_"), os.path.join(tools_dir, tool)))

config.test_exec_root = str(dadao_paths.test_artifacts_dir() / "lit-output" / config.name)
os.makedirs(config.test_exec_root, exist_ok=True)
'''


def generate():
    recs = _load_records()
    recs_sorted = sorted(recs, key=lambda r: (r["format"], r["id"]))
    cases = [build_case(r) for r in recs_sorted]
    _selfcheck(cases)

    positives = [c for c in cases if c["kind"] == "positive"]
    negatives = [c for c in cases if c["kind"] == "negative"]

    # ── 全量档：按 format 分文件 ──
    os.makedirs(FULL_DIR, exist_ok=True)
    with open(os.path.join(FULL_DIR, "lit.cfg.py"), "w", encoding="utf-8") as fh:
        fh.write(LIT_CFG)

    by_fmt = {}
    for c in positives:
        by_fmt.setdefault(c["format"], []).append(c)
    written = []
    for fmt in sorted(by_fmt):
        path = os.path.join(FULL_DIR, "gen-%s.s" % fmt)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(_render_positive(by_fmt[fmt]))
        written.append(path)
    if negatives:
        path = os.path.join(FULL_DIR, "gen-excluded.s")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(_render_negative(negatives))
        written.append(path)

    # ── 快档：每个 shape 取排序后首条（受控子集，机械选取）──
    seen = set()
    fast = []
    for c in positives:
        if c["shape"] not in seen:
            seen.add(c["shape"])
            fast.append(c)
    os.makedirs(os.path.dirname(FAST_FILE), exist_ok=True)
    with open(FAST_FILE, "w", encoding="utf-8") as fh:
        fh.write(_render_positive(fast))

    return cases, positives, negatives, fast, written


def main():
    cases, positives, negatives, fast, written = generate()
    print("generate_lit_vectors: opcodes.yaml 记录 %d 条（现场统计）" % len(cases))
    print("  正例（可汇编）：%d 条" % len(positives))
    print("  反例（scope: excluded，不实现）：%d 条" % len(negatives))
    print("  shape 类：%d 个（快档取每类首条 → %d 条）" % (len(set(c["shape"] for c in positives)), len(fast)))
    print("  全量档文件：")
    for p in written:
        print("    %s" % os.path.relpath(p, REPO))
    print("  快档文件：%s" % os.path.relpath(FAST_FILE, REPO))
    per_fmt = {}
    for c in positives:
        per_fmt[c["format"]] = per_fmt.get(c["format"], 0) + 1
    print("  按 format：%s" % ", ".join("%s=%d" % (k, per_fmt[k]) for k in sorted(per_fmt)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
