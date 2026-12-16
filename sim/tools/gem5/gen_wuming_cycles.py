#!/usr/bin/env python3
"""Generate the wuming per-instruction cycle table from the cycle-model doc.

Spec-first: ``docs/core-wuming-cycle-model.md`` is the **only** source of truth
for both the class taxonomy and the per-family cycle figures (with the
 measurements already folded in by the doc author). This script carries **no
cycle count**: it parses the doc at run time and refuses to emit a row whose
cycle text is not a verbatim substring of the doc line it cites, so a
hand-copied table cannot come back unnoticed.

Pipeline
--------
1. parse ``## 2. 分类``     -> admissible class set (name, meaning, cycle text)
2. parse ``## 3. 逐册/逐族`` -> one row per (册, 指令族, 类, 周期)
3. match every id of ``sdd/data/opcodes.yaml`` against those rows with
   the row's own mnemonics / globs / operation words, under a fixed specificity
   order; an id that cannot be matched is reported as an error, never guessed
4. emit ``sdd/data/wuming-cycles.yaml`` (id -> class / cycles / dynamic
   parameter), the generated block in ``docs/gem5-minor-cycle-layering.md``,
   and (only with an explicit ``--source DIR``) the legacy C++ table
   ``<DIR>/src/arch/dadao/wuming_cycles.{hh,cc}``

``--check`` re-generates the artifacts in memory, runs every coverage
invariant and compares them byte for byte with what is on disk (the YAML
``source_doc_sha256`` metadata line is not part of the comparison).

Matching order (highest first).  "section" is the SimRISC book number of the id
(``SimRISC-07: foadd`` -> ``07``)::

  T1  bank-qualified pattern                  e.g. ``ld.o rf`` / ``cs.* rf``
  T2  exact mnemonic, same section
  T3  glob / operation word, same section
  T4  exact mnemonic or glob, other section   cross-book refinement, e.g. the
      ``rev.*``/``rol.*``/``clmul.o`` row of book 12 or ``add.si`` of book 05
  T5  ``<tetra|wyde|byte> …全套`` section-wide row
  T6  operation word, other section           e.g. 04's «比较» row covers the
      05 ``cmp.uo`` dbb form
  T7 class default for the FP book (07) leftovers, e.g. ftadd -> B4

Operation words (``算术``/``逻辑``/``移位``/…) only say *which family* a
mnemonic belongs to; they never carry a number.  ``KIND_STEMS`` below is the
single hand-written vocabulary, and it is checked against the doc.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DOC = ROOT / "docs/core-wuming-cycle-model.md"
OPCODES = ROOT / "sdd/data/opcodes.yaml"
OUT_YAML = ROOT / "sdd/data/wuming-cycles.yaml"
CPP_HH = "src/arch/dadao/wuming_cycles.hh"
CPP_CC = "src/arch/dadao/wuming_cycles.cc"

# ── 核型号分层（ADR-0068 D5）─────────────────────────────────
LAYERS_DOC = ROOT / "docs/gem5-minor-cycle-layering.md"
LAYER_BEGIN = "<!-- BEGIN GENERATED: minor-layering -->"
LAYER_END = "<!-- END GENERATED: minor-layering -->"

# §2 的**访存类**从文档自己派生：类含义里若点名 `ld`/`st`/`ldm`/`stm`/
# `lr`/`sc` 助记符，即为访存族（C 单次访存、D 多元素访存、E 原子；A4 的
# 「MemRAS（需访存）」没有这些助记符，故不计入）。Minor 上这些类的往返由
# LSQ + 内存系统计费（两阶段），周期表必须写 0。
# 这是**规范侧**真源，与下面的清零策略分开；两者不一致即 FAIL。
MEMORY_MNEMONIC_STEMS = frozenset({"ld", "st", "ldm", "stm", "lr", "sc"})

# Minor 层的清零策略（T1 最小口径）：访存类交 LSQ + 内存系统，表值写 0；
# 非访存类保留 RTL 实测表值（仍由 extraExecLatency 承载）。口径见
# docs/gem5-minor-cycle-layering.md §1/§2。改这个策略必须同步改文档，
# `minor-memory-zero` 断言会比较两者。
MINOR_ZEROED_CLASSES = ("C", "D", "E")

# 一条访存行被清零后，所有参数化字段都必须回到「不适用」值：
# int 字段 -1、uint 字段 0（见 policy_fields 的返回约定）。
ZERO_PARAMS = {
    "default_cycles": -1, "mem_cycles": -1, "host_cycles": -1,
    "range_lo": -1, "range_hi": -1, "dyn_base": -1, "dyn_add": -1,
    "semihost_mask": 0, "semihost_value": 0,
    "per_element": -1, "per_beat": -1, "n_base": -1, "n_step": -1,
    "elem_width": 0,
}

# ── the only hand-written vocabulary ────────────────────────────────────────
# «指令族» 列的中文操作词 → mnemonic 词干（前缀匹配）。它只回答「这条指令
# 属于哪种操作」，不含任何拍数；拍数一律来自文档。每个词必须在文档里出现，
# 每个 行里的操作词也必须在这里有定义（`assert_vocabulary` 现场核对）。
KIND_STEMS: dict[str, tuple[str, ...]] = {
    "算术": ("add", "sub", "aip"),
    "逻辑": ("and", "or", "xor", "xnor", "andn"),
    "移位": ("shl", "shr"),
    "轮转": ("rol",),
    "扩展": ("ext",),
    "比较": ("cmp",),
    "位操作": ("ctlz", "cttz", "ctpop", "rev", "clmul"),
    "符号": ("ftsgn", "fosgn"),
}

# 多元素访存（D 类 `ldm`/`stm`）的元素宽度：后缀即宽度（`sdd/spec/SimRISC-01 `
# 的 sb/ub/sw/uw/st/ut/o 形式）。这里只有「宽度」，不含任何拍数。
BLOCK_WIDTH: dict[str, int] = {
    "b": 1, "ub": 1, "sb": 1,
    "w": 2, "uw": 2, "sw": 2,
    "t": 4, "ut": 4, "st": 4,
    "o": 8,
}

# A 档的拍数由 `a_tier_value` 现场解析（`算术/逻辑/比较 3；移位/轮转/位操作
# 4`），这里不再保留手抄的档位常量。

# 文档把 `rd0`/`rb0` 当寄存器名写进反引号（不是助记符）。
NON_INSN_TOKENS = {"rd0", "rb0"}

# 类名里带撇的写法 → C++ 枚举标识符。
CLASS_IDENT = {"D′": "Dp"}

BANK_WORDS = {"rd", "rb", "ra", "rf"}

# 乘法类在文档里是「可配」的（B1「初值 3」/ B2「1（可配）」、R2 行 13）：
# 行里给出的数字只是默认值，表里按动态参数标记。
CONFIGURABLE_CLASSES = ("B1", "B2")

# `rf2rf` 取代了 `ft2ft`/`fo2fo`。周期模型文档对应行 71 原写已删除的两个
# 助记符，按「id 对齐」改为 `rf2rf`（拍数与 D′/1+N 口径不变）。
# 文档是拍数的唯一真源，所以本生成器对下列 id 要求**点名它**的专行；匹配不到
# 就**报错并保持红**，绝不回落到 `*2*` 转换行的「1」拍（那是另一族的图）。
# 该行在 07 册（FP 族），而 `rf2rf` 的 spec 出处是 02 册 ⇒ 允许跨册 refinement
# （tier 4），但必须是同名助记符，不接受 glob/操作词。
REQUIRES_EXACT_DOC_ROW = {
    "rf2rf_orri_rf": "文档 §3 行 71 仍写已删除的 ft2ft/fo2fo（块复制）",
}

# 实测推翻 估计时的收敛口径。值仍出自文档；每条必须在 doc 指定的行里
# 逐字出现（gate 校验），并写进 YAML 的 overrides 段。
#
# 当前为空：`clmul.o` 的 2 拍由 12 册的 A/2 行直接给出
# （04 册的 B1 行只覆盖 `mul.*`，的位操作实测与 12 册行一致），因此不再
# 需要一条与实测行并存的 override —— 同一拍数只允许一个真源。
OVERRIDES: dict[str, dict[str, str]] = {}


# ── doc parsing ────────────────────────────────────────────────────────────
@dataclass
class ClassInfo:
    name: str
    meaning: str
    cycles: str
    line: int


@dataclass
class Token:
    raw: str
    kind: str  # mnemonic | format | register | operand | suffix | ellipsis
    patterns: tuple[str, ...] = ()
    bank: str | None = None


@dataclass
class Segment:
    """One «;»/" / "-separated sub-cell of a 周期 cell (e.g. `ld.o` 7–16)."""
    tokens: tuple[str, ...]
    words: tuple[str, ...]
    value: str
    raw: str


@dataclass
class Row:
    section: str
    family: str
    klass_cell: str
    cycle_cell: str
    line: int
    tokens: list[Token] = field(default_factory=list)
    kinds: tuple[str, ...] = ()
    wide: bool = False
    provenance: str = ""
    segments: list[Segment] = field(default_factory=list)


def split_outside_parens(text: str, sep: str) -> list[str]:
    out, buf, depth, i = [], [], 0, 0
    while i < len(text):
        if text.startswith(sep, i) and depth == 0:
            out.append("".join(buf))
            buf = []
            i += len(sep)
            continue
        ch = text[i]
        if ch == "（":
            depth += 1
        elif ch == "）":
            depth -= 1
        buf.append(ch)
        i += 1
    out.append("".join(buf))
    return [part.strip() for part in out if part.strip()]


def strip_code(text: str) -> str:
    return text.replace("`", "")


def split_row_cells(line: str) -> list[str]:
    """Split a markdown table row on '|', keeping `0|4`-style code spans whole."""
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    cells, buf, in_code = [], [], False
    for ch in body:
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    cells.append("".join(buf))
    return [c.strip() for c in cells]


def doc_lines() -> list[str]:
    return DOC.read_text(encoding="utf-8").splitlines()


def section_bounds(lines: list[str], heading: str, stop: str) -> tuple[int, int]:
    start = next(i for i, ln in enumerate(lines) if ln.startswith(heading))
    end = next((i for i, ln in enumerate(lines) if i > start and ln.startswith(stop)),
               len(lines))
    return start, end


def parse_classes(lines: list[str]) -> dict[str, ClassInfo]:
    start, end = section_bounds(lines, "## 2.", "## 3.")
    classes: dict[str, ClassInfo] = {}
    for i in range(start, end):
        ln = lines[i]
        if not ln.startswith("|"):
            continue
        cells = split_row_cells(ln)
        if len(cells) != 3 or set(cells[0]) <= {"-"} or cells[0] == "类":
            continue
        for name in cells[0].split("/"):
            classes[name.strip()] = ClassInfo(name.strip(), cells[1], cells[2], i + 1)
    return classes


def expand_slash(body: str) -> tuple[str, ...]:
    """``ld.sb/ub/sw`` -> ld.sb, ld.ub, ld.sw (shared dotted prefix)."""
    parts = body.split("/")
    first = parts[0]
    prefix = first[: first.rfind(".") + 1] if "." in first else ""
    out = [first]
    for part in parts[1:]:
        out.append(part if "." in part else prefix + part)
    return tuple(out)


def looks_like_pattern(pattern: str, mnemonics: set[str]) -> bool:
    if pattern in mnemonics:
        return True
    if "*" in pattern:
        return any(fnmatch(m, pattern) for m in mnemonics)
    return False


def classify_token(raw: str, mnemonics: set[str], formats: set[str]) -> Token:
    text = raw.strip()
    if not text:
        raise SystemExit(f"{DOC.name}: empty backticked token")
    if text == "…":
        return Token(text, "ellipsis")
    if text in formats:
        return Token(text, "format")
    if text in NON_INSN_TOKENS:
        return Token(text, "register")
    if text.startswith("."):
        return Token(text, "suffix")
    words = text.split()
    body = words[0]
    bank = words[-1] if len(words) > 1 and words[-1] in BANK_WORDS else None
    patterns = expand_slash(body)
    if all(looks_like_pattern(p, mnemonics) for p in patterns):
        return Token(text, "mnemonic", patterns, bank)
    # 不是助记符：操作数 / 寄存器 / 表达式提及（`bbd`、`trap cfx3`、`immu18[...]`）
    return Token(text, "operand")


def parse_segments(cell: str) -> list[Segment]:
    parts = split_outside_parens(cell, "；")
    if len(parts) == 1:
        parts = split_outside_parens(cell, " / ")
    segs: list[Segment] = []
    for part in parts:
        tokens = tuple(re.findall(r"`([^`]*)`", part))
        paren = re.search(r"（[^）]*）", part)
        # 括号里的反引号是「举例」而不是限定词（`1+N（`rd2rd` N=8 ⇒ 9）`）
        if paren and any(f"`{t}`" in paren.group(0) for t in tokens):
            example = paren.group(0)
            tokens = tuple(t for t in tokens if f"`{t}`" not in example)
        rest = re.sub(r"`[^`]*`", " ", part).strip()
        rest = rest.split("（")[0].strip()
        words: tuple[str, ...] = ()
        value = rest
        if rest and not rest[0].isdigit():
            m = re.match(r"^(\S+)\s+(\S.*)$", rest)
            if m:
                words = tuple(w for w in re.split(r"[/、]", m.group(1)) if w)
                value = m.group(2).strip()
        if not value and tokens:
            value = tokens[0]
            tokens = ()
        segs.append(Segment(tokens, words, value, part))
    return segs


def expand_ellipsis(row: Row) -> list[Token]:
    """`…` in a family cell means «the rest of this family».

    Mechanically: the listed mnemonics must all be ``X2Y`` (the FP conversion
    family), in which case ``…`` becomes the ``*2*`` glob.  Anything else is
    refused rather than guessed.
    """
    listed = [p for tok in row.tokens if tok.kind == "mnemonic" for p in tok.patterns]
    if not listed or not all(re.fullmatch(r"[a-z0-9]+2[a-z0-9]+", p) for p in listed):
        raise SystemExit(
            f"{DOC.name}:{row.line}: «…» 不能机械展开：{listed}")
    out = [tok for tok in row.tokens if tok.kind != "ellipsis"]
    out.append(Token("…", "mnemonic", ("*2*",)))
    return out


def parse_rows(lines: list[str], mnemonics: set[str], formats: set[str]) -> list[Row]:
    start, end = section_bounds(lines, "## 3.", "## 4.")
    rows: list[Row] = []
    for i in range(start, end):
        ln = lines[i]
        if not ln.startswith("|"):
            continue
        cells = split_row_cells(ln)
        if len(cells) not in (4, 5) or set(cells[0]) <= {"-"} or cells[0] == "册":
            continue
        if len(cells) == 4:
            raise SystemExit(
                "gen_wuming_cycles: §3 行缺「来源」列（行 %d）：%s" % (i + 1, ln[:60]))
        row = Row(cells[0].split()[0], cells[1], cells[2], cells[3], i + 1)
        row.provenance = cells[4].strip()
        row.wide = bool(re.match(r"^(tetra|wyde|byte)\s*[^（(]*全套", row.family))
        prose = strip_code(row.family)
        row.kinds = tuple(w for w in KIND_STEMS if w in prose)
        for raw in re.findall(r"`([^`]*)`", row.family):
            row.tokens.append(classify_token(raw, mnemonics, formats))
        # «…» 有两种用法：转换族的「其余同类」（需展开成 *2*）和 全套 行
        # 「add.ut…rem.st」的区间示例（该行本就覆盖整册，展开无意义）。
        if "…" in row.family and not row.wide:
            row.tokens = expand_ellipsis(row)
        row.segments = parse_segments(row.cycle_cell)
        rows.append(row)
    return rows


# ── instruction matching ───────────────────────────────────────────────────
@dataclass
class Inst:
    id: str
    mnemonic: str
    section: str
    bank: str
    stem: str


def load_contract():
    import yaml

    raw = yaml.safe_load(OPCODES.read_text(encoding="utf-8"))
    insts, formats = [], set()
    for entry in raw:
        spec = entry["spec_cite"]
        insts.append(Inst(entry["id"], entry["mnemonic"],
                          spec.split(":")[0].replace("SimRISC-", "").strip(),
                          entry["id"].rsplit("_", 1)[-1],
                          entry["mnemonic"].split(".")[0]))
        formats.add(entry["format"])
    return insts, formats


def stem_matches(stem: str, kind: str) -> bool:
    return any(stem == s or stem.startswith(s) for s in KIND_STEMS[kind])


def token_hits(token: Token, inst: Inst) -> str | None:
    if token.kind != "mnemonic":
        return None
    if token.bank is not None and token.bank != inst.bank:
        return None
    for pattern in token.patterns:
        if fnmatch(inst.mnemonic, pattern):
            return "exact" if "*" not in pattern else "glob"
    return None


def row_hit(row: Row, inst: Inst) -> tuple[int, str] | None:
    best: tuple[int, str] | None = None
    for token in row.tokens:
        hit = token_hits(token, inst)
        if hit is None:
            continue
        if token.bank is not None:
            tier = 1
        elif hit == "exact":
            tier = 2 if row.section == inst.section else 4
        else:
            tier = 3 if row.section == inst.section else 4
        if best is None or tier < best[0]:
            best = (tier, hit)
    if best is None and row.kinds and row.section == inst.section:
        if any(stem_matches(inst.stem, kind) for kind in row.kinds):
            best = (3, "kind")
    if best is None and row.wide and row.section == inst.section:
        best = (5, "wide")
    if best is None and row.kinds and row.section != inst.section:
        # 跨册的操作词引用（如 04 册「比较」行覆盖 05 册的 cmp.uo dbb 形态）。
        # 排在 全套 行之后：本册自己的 <width> 全套 行优先。
        if any(stem_matches(inst.stem, kind) for kind in row.kinds):
            best = (6, "kind")
    return best


def assign(insts: list[Inst], rows: list[Row]):
    """id -> (rows at the best tier, tier); raises nothing, reports leftovers."""
    resolved: dict[str, tuple[list[Row], int]] = {}
    for inst in insts:
        hits = []
        for row in rows:
            hit = row_hit(row, inst)
            if hit:
                hits.append((hit[0], row))
        if not hits:
            continue
        tier = min(h[0] for h in hits)
        cand = [h for h in hits if h[0] == tier]
        if tier in (3, 4, 5, 6) and len({h[1].line for h in cand}) > 1:
            # 同层级多行（如 12 册的 rev.*/rol.*）：后出现的是 refinements
            cand = [max(cand, key=lambda h: h[1].line)]
        resolved[inst.id] = ([h[1] for h in cand], tier)
    return resolved


# ── cycle composition ──────────────────────────────────────────────────────
RANGE_RE = re.compile(r"^(\d+)[–-](\d+)$")


def classify_value(text: str, raw: str):
    """(value, range, dynamic) for one verbatim doc figure; never invents one."""
    text = text.strip()
    if text == "N" or "N=" in raw or "N=" in text:
        return None, None, "N"
    if "beats" in text:
        return None, None, "beats"
    if "元素数" in text:
        return None, None, "elements"
    if "变长" in text:
        return None, None, "host-latency"
    if "待实测" in text:
        return None, None, "unmeasured"
    if "可配" in raw:
        return None, None, "mul-config"
    if re.fullmatch(r"\d+", text):
        return int(text), None, None
    m = RANGE_RE.match(text)
    if m:
        return None, [int(m.group(1)), int(m.group(2))], "range"
    if re.search(r"(?<![A-Za-z])d(?![A-Za-z])", text):
        return None, None, "exponent-diff"
    return None, None, "expr"


# ── block transfer: D (multi-element memory) and D′ (register copy) ────────
# The document gives one measured figure per multi-element memory family at a
# fixed element count ("`ldm.ub` N=8: 13；`ldm.o` N=8: 48；…", the model body
# before the per-instruction n_base).  Both classes are
# modelled from those figures, never from a number written here:
#
# D per_element*N + per_beat*ceil(N*width/8) ( D «beats × 3–4» is
# the pre-measurement estimate; the / figures are 实测 and rule)
# D′ base + step*N ( "1+N" / "N")
#
# `n_beat` below is the number of 8-byte bus beats the element group needs.
N8_RE = re.compile(r"N\s*=\s*(\d+)\s*[:：]\s*(\d+)")
DPLUS_RE = re.compile(r"^(\d+)\s*\+\s*N$")
# 「块传送（D）实测表」的一条具体样本：N=8 ⇒ 73（箭头，不是 的冒号）。
NBASE_RE = re.compile(r"N\s*=\s*(\d+)\s*(?:⇒|=>)\s*(\d+)")
BLOCK_BULLET_RE = re.compile(r"^-\s*`((?:ldm|stm)\.[a-z]+)`\s*[:：]")


def block_width(mnemonic: str) -> int:
    """Element width of an `ldm`/`stm` form, from its suffix (SimRISC-01)."""
    suffix = mnemonic.rsplit(".", 1)[-1]
    if suffix not in BLOCK_WIDTH:
        raise SystemExit(f"{DOC.name}: {mnemonic}: 未知的多元素访存宽度后缀")
    return BLOCK_WIDTH[suffix]


def block_copy_fields(cycles: str):
    """(base, step) of a D′ figure: "1+N" -> (1, 1), "N" -> (0, 1)."""
    text = (cycles or "").strip()
    m = DPLUS_RE.match(text)
    if m:
        return int(m.group(1)), 1
    if text == "N":
        return 0, 1
    return None


def block_model(rows) -> dict:
    """Solve the two D coefficients from the doc's own N=… measured figures.

    Exact integer arithmetic: a non-integral or inconsistent fit aborts the
    generator, so a doc edit that breaks the model is reported instead of
    silently rounding.  `samples` is kept for the YAML (audit trail).
    """
    samples = []
    for row in rows:
        if not any(c.strip() == "D" for c in row.klass_cell.split("/")):
            continue
        for seg in row.segments:
            m = N8_RE.search(strip_code(seg.raw))
            if not m or not seg.tokens:
                continue
            mnemonic = seg.tokens[0]
            if ".*" in mnemonic or "*" in mnemonic:
                continue
            n, figure = int(m.group(1)), int(m.group(2))
            width = block_width(mnemonic)
            beats = (n * width + 7) // 8
            samples.append({"line": row.line, "mnemonic": mnemonic, "n": n,
                            "width": width, "beats": beats, "figure": figure})
    if len(samples) < 2:
        raise SystemExit(f"{DOC.name}: D 类实测图不足两条，无法解出块传送模型")
    (n1, b1, f1), (n2, b2, f2) = [(s["n"], s["beats"], s["figure"])
                                  for s in samples[:2]]
    det = n1 * b2 - n2 * b1
    if det == 0:
        raise SystemExit(f"{DOC.name}: D 类实测图两点的 beats 相同，无法解出模型")
    num_a = f1 * b2 - f2 * b1
    num_b = n1 * f2 - n2 * f1
    if num_a % det or num_b % det:
        raise SystemExit(f"{DOC.name}: D 类实测图解出的系数不是整数"
                         f"（a={num_a}/{det}, b={num_b}/{det}）")
    a, b = num_a // det, num_b // det
    if a < 0 or b < 0:
        raise SystemExit(f"{DOC.name}: D 类解出负系数 a={a}, b={b}")
    for s in samples:
        want = a * s["n"] + b * s["beats"]
        if want != s["figure"]:
            raise SystemExit(
                f"{DOC.name}:{s['line']}: {s['mnemonic']} N={s['n']} 实测 "
                f"{s['figure']} 与解出的模型 {a}*N+{b}*beats={want} 不符")
    # One bus beat carries `n*width/beats` bytes; the doc's own N=8 figures say
    # 8 (64 B in 8 beats, and ldm.ub's 8 B in 1 beat), and the memory-system
    # width is that beat.  Every sample must agree.
    beat_sizes = {s["n"] * s["width"] // s["beats"] for s in samples}
    if len(beat_sizes) != 1:
        raise SystemExit(f"{DOC.name}: D 类实测图的每 beat 字节数不一致 {beat_sizes}")
    return {"per_element": a, "per_beat": b, "samples": samples,
            "beat_bytes": beat_sizes.pop()}


def block_n_base(lines: list[str], block: dict) -> dict:
    """「块传送（D）实测表」里的每指令固定偏置。

    每个具体样本（``N=3 ⇒ 20``）给出 ``figure = per_element*N +
    per_beat*beats + n_base``，因此 ``n_base`` 是样本的残差。按指令族
    （助记符前缀 ``ldm`` / ``stm``）取残差：同一族的每个样本必须给出同一个
    值，否则报错——不取整、不平均、不回落。``n_base`` 由文档自己的实测
    样本解出，不预设某族为 0：M19 在写回级/译码级各加一拍后，`ldm` 也带上了
    固定拍数（与 `stm` 各自实测）。
    """
    start, end = section_bounds(lines, "## 5.", "## 6.")
    base: dict[str, int] = {}
    samples = 0
    for i in range(start, end):
        m = BLOCK_BULLET_RE.match(lines[i].strip())
        if not m:
            continue
        mnemonic = m.group(1)
        role = mnemonic.split(".")[0]
        width = block_width(mnemonic)
        for n_text, figure_text in NBASE_RE.findall(lines[i]):
            n, figure = int(n_text), int(figure_text)
            beats = (n * width + 7) // 8
            body = block["per_element"] * n + block["per_beat"] * beats
            residual = figure - body
            if residual < 0:
                raise SystemExit(
                    f"{DOC.name}:{i + 1}: {mnemonic} N={n} 实测 {figure} 小于模型"
                    f"本体 {body}（块传送系数与该样本矛盾）")
            if role in base and base[role] != residual:
                raise SystemExit(
                    f"{DOC.name}:{i + 1}: {role} 族的固定偏置不一致"
                    f"（已解出 {base[role]}，此样本为 {residual}）")
            base[role] = residual
            samples += 1
    if samples < 2 or not {"ldm", "stm"} <= set(base):
        raise SystemExit(f"{DOC.name}: §5 块传送实测表缺 ldm/stm 的具体 N=… 样本")
    return {"roles": base, "samples": samples}


def pick_segment(row: Row, inst: Inst):
    """The sub-cell that pins *inst*; returns (segment|None, variant label)."""
    for seg in row.segments:
        if seg.tokens:
            for raw in seg.tokens:
                tok = classify_token(raw, {inst.mnemonic}, set())
                if tok.kind == "mnemonic" and any(
                        fnmatch(inst.mnemonic, p) for p in tok.patterns):
                    if tok.bank is None or tok.bank == inst.bank:
                        return seg, "|".join(seg.words)
        elif seg.words:
            for word in seg.words:
                if word in KIND_STEMS and stem_matches(inst.stem, word):
                    return seg, "|".join(seg.words)
                if inst.mnemonic.startswith(word) or inst.mnemonic.split(".")[-1] == word:
                    return seg, "|".join(seg.words)
    for seg in row.segments:
        if not seg.tokens and not seg.words:
            return seg, ""
    return None, ""


def a_tier_value(inst: Inst) -> int:
    """ A 档两档的拍数，现场从 A 行解析（不写死）。

     A 的周期单元形如 算术/逻辑/比较 3；移位/轮转/位操作 4；每个操作词
    复用 ``KIND_STEMS`` 的词表，拍数一律取文档原文。匹配不到操作词时回落到
    「算术」档（A 类写寄存器指令的默认）；文档格式不合法则显式失败。
    """
    tiers = getattr(a_tier_value, "_tiers", None)
    if tiers is None:
        classes = parse_classes(doc_lines())
        text = strip_code(classes["A"].cycles)
        tiers = []
        for part in text.split("；"):
            m = re.match(r"^(.*?)\s*(\d+)$", part.strip())
            if not m:
                raise SystemExit(f"{DOC.name}: §2 A 周期单元 {part!r} 不是"
                                 "「操作词 + 拍数」")
            words = tuple(w.strip() for w in re.split(r"[/、]", m.group(1))
                          if w.strip())
            tiers.append((words, int(m.group(2))))
        a_tier_value._tiers = tiers  # type: ignore[attr-defined]
    for words, value in tiers:
        for word in words:
            if word in KIND_STEMS and stem_matches(inst.stem, word):
                return value
    for words, value in tiers:
        if "算术" in words:
            return value
    raise SystemExit(f"{DOC.name}: §2 A 未找到 {inst.stem!r} 的档位")


def wide_class(row: Row, inst: Inst):
    """`<width> 全套` rows give the class *set*; the mnemonic picks the member."""
    klass_list = [c.strip() for c in row.klass_cell.split("/")]
    cycle_list = [s.value for s in row.segments]
    if len(klass_list) != len(cycle_list):
        raise SystemExit(f"{DOC.name}:{row.line}: 全套行的类/周期列表长度不一致")
    mapping = dict(zip(klass_list, cycle_list))
    if inst.stem == "mul":
        return "B2", mapping.get("B2")
    if inst.stem in ("div", "rem"):
        return "B3", mapping.get("B3")
    return "A", mapping.get("A")


def variant(klass: str, cycles: str, value, rng, dynamic, when, line: int, prov: str,
            origin: str = "§3"):
    return {"klass": klass, "cycles": cycles, "value": value, "range": rng,
            "dynamic": dynamic, "when": when, "doc": line, "origin": origin,
            "provenance": prov}


PROV_TAGS = ("实测", "可配", "设计值", "推断", "未测", "待实测")
PROV_ALLOWED = ("实测", "可配", "设计值")


def prov_for(cell: str, klass: str) -> str:
    """从「来源」单元取该类的标签；形如 `A 实测 / B2 可配 / B3 设计值`。"""
    cell = (cell or "").strip()
    if not cell:
        return ""
    for part in cell.split("/"):
        part = part.strip()
        if part.startswith(klass):
            return part
    return cell


def compose_variant(klass: str, cycles: str, raw: str, when, line: int, prov: str,
                    origin: str = "§3"):
    value, rng, dyn = classify_value(cycles, raw)
    if klass in CONFIGURABLE_CLASSES and dyn in (None, "expr"):
        dyn, value = "mul-config", None
    return variant(klass, cycles, value, rng, dyn, when, line, prov, origin)


def override_doc_line() -> int:
    """ 里那条 clmul 实测行的当前行号（文档增删行后自动跟随）。"""
    lines = doc_lines()
    start, end = section_bounds(lines, "## 5.", "## 6.")
    for i in range(start, end):
        if "clmul" in lines[i] and "ctpop" in lines[i]:
            return i + 1
    raise SystemExit("gen_wuming_cycles: §5 找不到 clmul 实测行")


def compose(inst: Inst, resolved, classes) -> dict | None:
    entry = {"id": inst.id, "mnemonic": inst.mnemonic, "bank": inst.bank,
             "section": inst.section}
    if inst.mnemonic in OVERRIDES:
        o = OVERRIDES[inst.mnemonic]
        entry.update(klass=[o["klass"]], cycles=o["cycles"], value=int(o["cycles"]),
                     range=None, dynamic=None, doc=override_doc_line(),
                     source="override", variants=None,
                     provenance="实测（override：§5）")
        return entry
    if inst.id not in resolved:
        return None
    cand_rows, tier = resolved[inst.id]
    row = cand_rows[0]
    if tier == 5 or row.wide:
        klass, cycles = wide_class(row, inst)
        if klass == "A":
            value = a_tier_value(inst)
            entry.update(klass=["A"], cycles=str(value), value=value, range=None,
                         dynamic=None, doc=classes["A"].line,
                         source=f"§2 A（§3 {row.section} 全套）", variants=None,
                         provenance=prov_for(row.provenance, "A"))
        else:
            v = compose_variant(klass, cycles, row.cycle_cell, None, row.line, prov_for(row.provenance, klass))
            entry.update(klass=[klass], cycles=v["cycles"], value=v["value"],
                         range=v["range"], dynamic=v["dynamic"], doc=row.line,
                         source=f"§3 {row.section} 全套", variants=None,
                         provenance=v["provenance"])
        return entry

    variants = []
    multi_row = len(cand_rows) > 1
    for row in cand_rows:
        klass_list = [c.strip() for c in row.klass_cell.split("/")]
        # 同一 id 命中多行（如 trap 的 semihosting / cfx3 / 保留 cfx 三行）时，
        # 「何时」用该行自己的指令族原文做标签，仍然是文档原文。
        row_when = strip_code(row.family).strip() if multi_row else None
        seg, when = pick_segment(row, inst)
        if seg is not None:
            index = row.segments.index(seg)
            klass = klass_list[index] if len(klass_list) == len(row.segments) else klass_list[0]
            variants.append(compose_variant(klass, seg.value, seg.raw,
                                            when or row_when, row.line, prov_for(row.provenance, klass)))
            continue
        if klass_list == ["A"] and "算术" in row.cycle_cell:
            value = a_tier_value(inst)
            variants.append(variant("A", str(value), value, None, None, None, row.line, prov_for(row.provenance, "A")))
            continue
        if len(row.segments) > 1 and all(not s.tokens for s in row.segments):
            for index, seg in enumerate(row.segments):
                klass = klass_list[index] if len(klass_list) == len(row.segments) else klass_list[0]
                label = "|".join(seg.words) or None
                variants.append(compose_variant(klass, seg.value, seg.raw, label, row.line, prov_for(row.provenance, klass)))
            continue
        # 该行没有为这条指令给出取值 -> 回落到 类定义（仍是文档原文）
        for klass in klass_list:
            info = classes[klass]
            variants.append(compose_variant(klass, strip_code(info.cycles), info.cycles,
                                            row_when, info.line, prov_for(row.provenance, klass),
                                            origin="§2"))
    if not variants:
        return None
    klass_list = []
    for v in variants:
        if v["klass"] not in klass_list:
            klass_list.append(v["klass"])
    # 类按 文档顺序排列（trap 的 F/G2/G1 -> F/G1/G2），便于阅读与比较
    order = list(classes)
    klass_list.sort(key=lambda k: order.index(k) if k in order else len(order))
    origins = {v["origin"] for v in variants}
    if origins == {"§2"}:
        source = "§2 " + "/".join(klass_list)
    elif origins == {"§3"}:
        source = f"§3 {row.section}"
    else:
        source = f"§3 {row.section}+§2 " + "/".join(klass_list)
    provs = [v.get("provenance") or "" for v in variants]
    entry.update(klass=klass_list, source=source,
                 doc=variants[0]["doc"],
                 variants=variants if len(variants) > 1 else None,
                 cycles=variants[0]["cycles"], value=variants[0]["value"],
                 range=variants[0]["range"], dynamic=variants[0]["dynamic"],
                 provenance=" / ".join(dict.fromkeys(p for p in provs if p)))
    if len(variants) > 1:
        labels = {v["dynamic"] for v in variants}
        klasses = {v["klass"] for v in variants}
        if klasses & {"F", "G1", "G2"}:
            entry["dynamic"] = "trap-target"
        elif klasses & {"A3", "A4"}:
            entry["dynamic"] = "ras-kind"
        elif labels == {"range"}:
            entry["dynamic"] = "range"
        elif {v["when"] for v in variants} == {"命中", "未命中"}:
            entry["dynamic"] = "hit-miss"
        else:
            entry["dynamic"] = "variant"
        entry["value"] = None
        entry["range"] = None
    return entry


def fp_default(inst: Inst, classes) -> dict:
    info = classes["B4"]
    cycles = strip_code(info.cycles)
    value, rng, dyn = classify_value(cycles, info.cycles)
    return {"id": inst.id, "mnemonic": inst.mnemonic, "bank": inst.bank,
            "section": inst.section, "klass": ["B4"], "cycles": cycles,
            "value": value, "range": rng, "dynamic": "fp-op", "doc": info.line,
            "source": "§2 B4", "variants": None,
            # 没有这些指令的专行（只有 的 B4「1–2」类级口径）⇒ 推断
            "provenance": "推断（§2 B4 类级，§3 无专行）"}


def check_exact_doc_row(insts, resolved) -> list[str]:
    """Ids whose row must name them literally (no glob/kind fallback).

    Tier 2 (same book) and tier 4 (cross-book refinement) both count: the row
    that carries the block-copy figure sits in the FP book (07) while `rf2rf`
    is specified in book 02, so a same-book requirement would reject the very
    row that must supply the number.
    """
    problems = []
    for inst in insts:
        why = REQUIRES_EXACT_DOC_ROW.get(inst.id)
        if why is None:
            continue
        cand_rows, tier = resolved.get(inst.id, ([], 9))
        exact = [
            row for row in cand_rows
            if any(token.kind == "mnemonic" and
                   token.patterns and inst.mnemonic in token.patterns
                   for token in row.tokens)
        ]
        if tier not in (2, 4) or not exact:
            problems.append(
                f"{inst.id}: 缺少同册同名助记符的 §3 专行（{why}）；"
                f"现场匹配 tier={tier} 行 "
                f"{[row.line for row in cand_rows]} —— 待裁定，不得自拟拍数")
    return problems


def build_table(insts, rows, classes):
    resolved = assign(insts, rows)
    table, missing = [], []
    for inst in insts:
        entry = compose(inst, resolved, classes)
        if entry is None:
            if inst.section == "07" and (inst.mnemonic.startswith("f")
                                         or re.search(r"2f", inst.mnemonic)):
                entry = fp_default(inst, classes)
            else:
                missing.append(inst.id)
        if entry is not None:
            table.append(entry)
    return table, missing


# ── emitters ───────────────────────────────────────────────────────────────
def q(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(q(v) for v in value) + "]"
    return "'" + str(value).replace("'", "''") + "'"


def entry_docs(entry) -> list[int]:
    return [v["doc"] for v in (entry.get("variants") or [entry])]


def row_counts(table, rows) -> dict[int, int]:
    counts = {}
    for row in rows:
        if row.wide:
            counts[row.line] = sum(1 for e in table if e["section"] == row.section)
        else:
            counts[row.line] = sum(1 for e in table if row.line in entry_docs(e))
    return counts


SRAM_RT_RE = re.compile(r"SRAM 往返 ≈\s*(\d+)\s*拍")
FETCH_BEATS_RE = re.compile(r"取指缓冲 \*\*(\d+) beat\*\*")


def memory_model(lines: list[str], classes: dict[str, ClassInfo]) -> dict:
    """Memory-system parameters of the DADAO timing configuration.

    The configuration must not carry a hand-copied latency, so every number is
    parsed out of the doc here and only the *derived* two are computed.  The
    derivation, with the doc lines it reads:

      bus_round_trip C 类「单次访存 `ld`/`st` 各宽度 | 8–8」: the measured
                       **instruction-level** round trip of one access (EXEC +
                       memory + write-back; chipyard 实测)
      sram_round_trip `ldm.o` N=8 一行「8 beat，SRAM 往返 ≈7 拍主导」
      fetch_beats R5「取指缓冲 **8 beat**」
      mem_latency      = sram_round_trip: SimpleMemory stands for the SRAM the
                       chipyard core talks to
      xbar_latency     = max(0, bus_lo - sram_round_trip): the C figure is the
                       whole instruction, so its lower endpoint is an upper
                       bound on `mem + interconnect`; the document breaks out no
                       interconnect term, so the remainder is charged to the
                       crossbar.  The sanity rule is `sram <= bus_hi`: a memory
                       latency larger than the whole access would contradict
                       the measurement.
    """
    buses = []
    for i, ln in enumerate(lines):
        if not ln.startswith("|"):
            continue
        cells = split_row_cells(ln)
        if len(cells) == 3 and cells[0] == "C":
            m = RANGE_RE.match(cells[2].strip())
            if m:
                buses.append([int(m.group(1)), int(m.group(2))])
    if not buses:
        raise SystemExit(f"{DOC.name}: §2 C 类未解析到「4–7」范围")
    bus = buses[0]

    sram = None
    fetch = None
    for i, ln in enumerate(lines):
        if sram is None:
            m = SRAM_RT_RE.search(ln)
            if m:
                sram = (int(m.group(1)), i + 1)
        if fetch is None:
            m = FETCH_BEATS_RE.search(ln)
            if m:
                fetch = (int(m.group(1)), i + 1)
    if sram is None:
        raise SystemExit(f"{DOC.name}: 未解析到「SRAM 往返 ≈N 拍」")
    if fetch is None:
        raise SystemExit(f"{DOC.name}: 未解析到「取指缓冲 N beat」")
    if sram[0] > bus[1]:
        raise SystemExit(
            f"{DOC.name}:{sram[1]}: SRAM 往返 {sram[0]} 拍超过 C 类指令级往返 "
            f"{bus[0]}–{bus[1]}，内存系统参数无法由文档定解")

    return {
        "bus_round_trip": bus,
        "sram_round_trip": sram[0],
        "fetch_beats": fetch[0],
        "mem_latency": sram[0],
        "xbar_latency": max(0, bus[0] - sram[0]),
        "lines": {"bus": classes["C"].line, "sram": sram[1], "fetch": fetch[1]},
    }


def emit_yaml(table, classes, doc_sha, rows, block, mem) -> str:
    by_class: dict[str, int] = {}
    for entry in table:
        for klass in entry["klass"]:
            by_class[klass] = by_class.get(klass, 0) + 1
    counts = row_counts(table, rows)
    out = [
        # Provenance text must stay byte-identical to the generated C++ embedded
        # in sim/gem5/patches, so it keeps the
        # pre-migration script path.
        "# Generated by tools/gem5/gen_wuming_cycles.py -- do not edit.",
        "# Source: docs/core-wuming-cycle-model.md (§2 分类 + §3 逐族) + sdd/data/opcodes.yaml.",
        "# 每行: id -> 类 / 周期（文档原文）/ 动态参数。value 仅在静态时为整数；",
        "# dynamic 非 null 表示文档只给参数化拍数（range/N/beats/hit-miss/...）。",
        "schema: 1",
        "generated_by: tools/gem5/gen_wuming_cycles.py",
        "source_doc: docs/core-wuming-cycle-model.md",
        f"source_doc_sha256: {q(doc_sha)}",
        f"instruction_count: {len(table)}",
        f"static_rows: {sum(1 for e in table if e['dynamic'] is None)}",
        f"dynamic_rows: {sum(1 for e in table if e['dynamic'] is not None)}",
        "class_set: [" + ", ".join(q(c) for c in classes) + "]",
        "by_class: {" + ", ".join(f"{q(k)}: {v}" for k, v in sorted(by_class.items())) + "}",
        "# block_model: 多元素传送的模型系数，由 §3 的 N=… 实测图解出（不是手抄）；",
        "# 每指令固定偏置 n_base 由 §5 块传送实测表的 N=… 样本逐族解出。",
        "block_model:",
        f"  per_element: {block['per_element']}",
        f"  per_beat: {block['per_beat']}",
        "  samples:",
    ]
    for s in block["samples"]:
        out.append(f"  - {{line: {s['line']}, mnemonic: {q(s['mnemonic'])}, "
                   f"n: {s['n']}, width: {s['width']}, beats: {s['beats']}, "
                   f"figure: {s['figure']}}}")
    out += [
        "# memory_system: DADAO timing 配置的访存参数。",
        "# bus_round_trip = §2 C 类往返范围；sram_round_trip = §5「SRAM 往返 ≈N 拍」；",
        "# fetch_beats = §1 R5。mem_latency = sram_round_trip；",
        "# xbar_latency = max(0, bus_lo - sram)：C 类是指令级往返（含 EXEC/写回），"
        "其下界减去 SRAM 往返即互连余量（文档未单列互连项）。",
        "memory_system:",
        f"  bus_round_trip: [{mem['bus_round_trip'][0]}, {mem['bus_round_trip'][1]}]",
        f"  sram_round_trip: {mem['sram_round_trip']}",
        f"  fetch_beats: {mem['fetch_beats']}",
        f"  beat_bytes: {block['beat_bytes']}",
        f"  mem_latency: {mem['mem_latency']}",
        f"  xbar_latency: {mem['xbar_latency']}",
        f"  doc_lines: {{bus_class: {mem['lines']['bus']}, "
        f"sram: {mem['lines']['sram']}, fetch: {mem['lines']['fetch']}}}",
    ]
    out += ["# overrides: §5 实测与 §3 估计冲突时的收敛口径（值仍出自文档）",
            "overrides:" if OVERRIDES else "overrides: []"]
    for mnemonic, o in OVERRIDES.items():
        out.append(f"- {{mnemonic: {q(mnemonic)}, klass: {q(o['klass'])}, "
                   f"cycles: {q(o['cycles'])}, doc: {q(o['doc'])}, why: {q(o['why'])}}}")
    out += ["# doc_rows: 每个 §3 行覆盖到的 id 数（0 = 该行只描述寄存器/RAS 子操作）",
            "doc_rows:"]
    for row in rows:
        out.append(f"- {{line: {row.line}, section: {q(row.section)}, ids: {counts[row.line]}, "
                   f"classes: {q(row.klass_cell)}}}")
    out.append("instructions:")
    for entry in table:
        fields = [
            f"id: {q(entry['id'])}", f"mnemonic: {q(entry['mnemonic'])}",
            f"section: {q(entry['section']) if entry['section'] else 'null'}",
            f"klass: {q(entry['klass'])}",
            f"cycles: {q(entry['cycles'])}", f"value: {q(entry['value'])}",
            f"range: {q(entry['range'])}", f"dynamic: {q(entry['dynamic'])}",
            f"doc: {entry['doc']}", f"source: {q(entry['source'])}",
            f"provenance: {q(entry.get('provenance'))}",
        ]
        pol = policy_fields(entry, block)
        if pol["per_element"] >= 0 or pol["n_base"] >= 0:
            fields += [f"per_element: {pol['per_element']}",
                       f"per_beat: {pol['per_beat']}"]
            # `n_base` 只在非 -1 时发出：`ldm` 没有常数项 ⇒ 该行不带这个字段
            # （用户 2026-11-18 裁定「分行、不加列」；-1 = 不适用不入表）。
            if pol["n_base"] >= 0:
                fields.append(f"n_base: {pol['n_base']}")
            fields += [f"n_step: {pol['n_step']}",
                       f"elem_width: {pol['elem_width']}"]
        # The parameterised classes' figures travel with the row
        # too, exactly as the generated C++ table carries them, so an
        # independent reader (sim/tools/gem5/compare_chipyard.py) can replay the
        # policy instead of re-deriving it from the document.
        if pol["default_cycles"] >= 0:
            fields.append(f"default_cycles: {pol['default_cycles']}")
        if pol["mem_cycles"] >= 0:
            fields.append(f"mem_cycles: {pol['mem_cycles']}")
        if pol["host_cycles"] >= 0:
            fields.append(f"host_cycles: {pol['host_cycles']}")
        if pol["dyn_base"] >= 0:
            fields += [f"dyn_base: {pol['dyn_base']}",
                       f"dyn_add: {pol['dyn_add']}"]
        if pol["semihost_mask"]:
            fields += [f"semihost_mask: {pol['semihost_mask']}",
                       f"semihost_value: {pol['semihost_value']}"]
        if entry.get("variants"):
            fields.append("variants: [" + ", ".join(
                f"{{klass: {q(v['klass'])}, cycles: {q(v['cycles'])}, "
                f"value: {q(v['value'])}, dynamic: {q(v['dynamic'])}, "
                f"when: {q(v['when'])}, doc: {v['doc']}, "
                f"provenance: {q(v.get('provenance'))}}}"
                for v in entry["variants"]) + "]")
        out.append("- {" + ", ".join(fields) + "}")
    return "\n".join(out) + "\n"


def class_mask(klass_list, order) -> int:
    mask = 0
    for klass in klass_list:
        mask |= 1 << order.index(klass)
    return mask


def emit_hh(order, count: int) -> str:
    enum = "\n".join(f"    {CLASS_IDENT.get(name, name)} = {i},"
                     for i, name in enumerate(order))
    return f"""// Generated by tools/gem5/gen_wuming_cycles.py -- do not edit.
// Source: docs/core-wuming-cycle-model.md (§2 分类 + §3 逐族) +
// contracts/opcodes.yaml ({count} ids).  Regenerate with
// `python3 tools/gem5/gen_wuming_cycles.py`; `--check` fails when this file
// drifts from the document.
#ifndef __ARCH_DADAO_WUMING_CYCLES_HH__
#define __ARCH_DADAO_WUMING_CYCLES_HH__

#include <cstddef>
#include <cstdint>
#include <string_view>

namespace gem5
{{
namespace DadaoISA
{{
namespace wuming
{{

/** Cycle class of a wuming instruction (see §2 of the cycle model). */
enum class CycleClass : uint8_t
{{
{enum}
    Count,
}};

constexpr unsigned kNumClasses = static_cast<unsigned>(CycleClass::Count);
constexpr unsigned kNumInstructionRows = {count};

/**
 * One row per contract id.  ``cycles`` is the number of EXEC cycles the wuming
 * core spends on the instruction; it is negative when the document only gives
 * a parameterised figure, in which case ``dynamic`` names the parameter (an
 * empty string means «static»).  ``classMask`` has one bit per CycleClass, so
 * an instruction dispatched at run time (``trap`` -> F/G1/G2, ``call``/``ret``
 * -> A3/A4) keeps every class it can take.
 *
 * The remaining fields are the document figures for the dynamic classes
 * emitted by the same parse; -1 means "not applicable".  They
 * exist so the policy header never carries a hand-copied cycle count:
 *
 *   defaultCycles  mul-config default (§3 "3（可配）" / "1（可配）")
 *   memCycles      ras-kind MemRAS figure (call 26 / ret 15)
 *   hostCycles     trap-target semihosting base (§3 "1 + 变长" -> 1)
 *   rangeLo/Hi     documented range endpoints (escape 3–4, trap G1/G2 4–5)
 *   dynBase/dynAdd exponent-diff formula "base + d + add" (53+d+1)
 *   semihostMask   trap semihosting test: (immu18 & mask) == value
 *   semihostValue  (0/0 when the row has no semihosting variant)
 *   perElement     D 类每个元素的拍数（= 每个元素一条微操作）
 *   perBeat        D 类每条 8 B 总线 beat 的拍数
 *   nBase          D 类每指令固定偏置（§5 实测逐族解出，无常数项 ⇒ -1）；
 *                  D′ 类块复制的常数项 "base + step*N"
 *   nStep          D′ 类块复制的 "base + step*N"（`1+N` / `N`）
 *   elemWidth      D 类的元素宽度（字节；0 = 非多元素访存）
 *
 * ``perElement``/``perBeat`` 由生成器从文档自己的 N=… 实测图解出（两条不同
 * beats 的图两点定解，其余图逐条回代校验），本文件不含手抄拍数。
 */
struct CycleRow
{{
    const char *id;
    const char *mnemonic;
    uint32_t classMask;
    int16_t cycles;
    int16_t defaultCycles;
    int16_t memCycles;
    int16_t hostCycles;
    int16_t rangeLo;
    int16_t rangeHi;
    int16_t dynBase;
    int16_t dynAdd;
    uint32_t semihostMask;
    uint32_t semihostValue;
    int16_t perElement;
    int16_t perBeat;
    int16_t nBase;
    int16_t nStep;
    uint8_t elemWidth;
    const char *dynamic;
    uint16_t docLine;
    /**
     * Where the figure comes from: ``实测`` / ``可配`` / ``设计值`` 可用；
     * 含 ``推断`` / ``未测`` / ``待实测`` 的行是 provisional，**不得**进入
     * 时序模型（policy 层须返回 0）。
     */
    const char *provenance;
}};

/** The {len(order)}-class enum size and the {count} rows, sorted by id. */
const CycleRow *rows();
std::size_t rowCount();
/** Row for a contract id, or nullptr when the id is not in the contract. */
const CycleRow *byId(std::string_view id);
/** Class name as written in the document ("A", "D′", ...). */
const char *className(CycleClass klass);
/** All classes of a row, "/"-joined ("A3/A4", "F/G1/G2", ...). */
const char *rowClasses(const CycleRow &row);

}} // namespace wuming
}} // namespace DadaoISA
}} // namespace gem5

#endif // __ARCH_DADAO_WUMING_CYCLES_HH__
"""


def policy_fields(entry, block: "dict | None" = None) -> dict:
    """Document figures for the dynamic classes, parsed from the same tables.

    Every value is either a verbatim doc number or an endpoint of a doc range;
    a dynamic class this policy knows about but whose figure cannot be located
    aborts the generator instead of emitting a made-up row.
    """
    out = {
        "default_cycles": -1, "mem_cycles": -1, "host_cycles": -1,
        "range_lo": -1, "range_hi": -1, "dyn_base": -1, "dyn_add": -1,
        "semihost_mask": 0, "semihost_value": 0,
        "per_element": -1, "per_beat": -1, "n_base": -1, "n_step": -1,
        "elem_width": 0,
    }
    dyn = entry["dynamic"]
    variants = entry.get("variants") or []

    def leading_int(text: str, why: str) -> int:
        m = re.search(r"\d+", text or "")
        if not m:
            raise SystemExit(f"{DOC.name}: {entry['id']}: {why} 中找不到数字")
        return int(m.group(0))

    if dyn == "mul-config":
        out["default_cycles"] = leading_int(entry["cycles"], "乘法可配默认值")
    elif dyn == "ras-kind":
        for v in variants:
            when = v.get("when") or ""
            if "MemRAS" in when:
                out["mem_cycles"] = v["value"]
            elif "RegRAS" in when:
                out["default_cycles"] = v["value"]
        if out["mem_cycles"] < 0 or out["default_cycles"] < 0:
            raise SystemExit(f"{DOC.name}: {entry['id']}: ras-kind 缺 RegRAS/MemRAS 变体")
    elif dyn == "trap-target":
        for v in variants:
            if v.get("dynamic") == "host-latency":
                out["host_cycles"] = leading_int(v["cycles"], "trap semihosting")
                m = re.search(r"immu18\[(\d+):(\d+)\]\s*==\s*0x([0-9A-Fa-f]+)",
                              v.get("when") or "")
                if not m:
                    raise SystemExit(f"{DOC.name}: {entry['id']}: "
                                     "trap semihosting 行缺 immu18 判据")
                low, high, want = int(m.group(2)), int(m.group(1)), int(m.group(3), 16)
                if high < low:
                    raise SystemExit(f"{DOC.name}: {entry['id']}: 位域上下界颠倒")
                mask = want << low
                out["semihost_mask"] = mask
                out["semihost_value"] = mask
            elif v.get("range"):
                out["range_lo"], out["range_hi"] = v["range"]
        if out["host_cycles"] < 0 or out["range_lo"] < 0:
            raise SystemExit(f"{DOC.name}: {entry['id']}: trap-target 缺 F/G 档")
    elif dyn == "exponent-diff":
        m = re.search(r"(\d+)\s*\+\s*d\s*\+\s*(\d+)", entry["cycles"])
        if not m:
            raise SystemExit(f"{DOC.name}: {entry['id']}: exponent-diff 公式无法解析")
        out["dyn_base"], out["dyn_add"] = int(m.group(1)), int(m.group(2))
    elif dyn == "range":
        # A documented bus-conditioned range: `escape` 3–4.  Both endpoints
        # travel with the row.
        if not entry.get("range"):
            raise SystemExit(f"{DOC.name}: {entry['id']}: range 行缺上下界")
        out["range_lo"], out["range_hi"] = entry["range"]
    else:
        # Block transfers are keyed on the class, not on the parameter label:
        # the doc's D rows carry either an N=… figure or the class-level
        # «beats × 3–4», and both take the same solved model.
        klasses = [c.strip() for c in entry["klass"]]
        if "D" in klasses:
            if block is None:
                raise SystemExit(f"{DOC.name}: {entry['id']}: D 类缺块传送模型")
            out["per_element"] = block["per_element"]
            out["per_beat"] = block["per_beat"]
            out["elem_width"] = block_width(entry["mnemonic"])
            # 每指令固定偏置： 实测表按助记符族解出的残差（`ldm`/`stm`
            # 各自实测）。0 表示该族没有常数项，按本字段的约定写 -1
            # （「不适用」），不写 0 以免看起来像「常数项被模型用到」。
            role = entry["mnemonic"].split(".")[0]
            n_base = (block.get("n_base") or {}).get(role, 0)
            out["n_base"] = n_base if n_base else -1
        elif "D′" in klasses:
            parsed = block_copy_fields(entry["cycles"])
            if parsed is None:
                raise SystemExit(f"{DOC.name}: {entry['id']}: "
                                 f"块复制周期 {entry['cycles']!r} 不是 base+N 形式")
            out["n_base"], out["n_step"] = parsed
    return out


# ── core layering ────────────────────────────────────────────
def memory_classes(classes) -> list[str]:
    """§2 里点名为访存族的类（从类含义的助记符派生，不读清零策略）。"""
    out = []
    for name, info in classes.items():
        tokens = re.findall(r"`([^`]*)`", info.meaning)
        if any(t.split(".")[0] in MEMORY_MNEMONIC_STEMS for t in tokens):
            out.append(name)
    return out


def is_memory_entry(entry, memory: set[str]) -> bool:
    """规范侧判据：该行的类是否属于 §2 派生的访存族。"""
    return bool(set(entry["klass"]) & memory)


def minor_layer(entry, block) -> dict:
    """One table row under the Minor layer.

    Memory rows (the policy set ``MINOR_ZEROED_CLASSES``) are delegated to the
    LSQ + memory system, so every table figure becomes 0 (and every
    parameterised field becomes «not applicable»).  Non-memory rows keep the
    RTL figure unchanged (T1 minimal: still carried by ``extraExecLatency``).
    """
    if not (set(entry["klass"]) & set(MINOR_ZEROED_CLASSES)):
        return {"value": entry["value"], "dynamic": entry["dynamic"],
                "params": policy_fields(entry, block)}
    return {"value": 0, "dynamic": None, "params": dict(ZERO_PARAMS)}


def check_minor_memory_zero(table, block, classes) -> list[str]:
    """The gate: every Minor memory row must carry a zero table figure.

    Two independent sources are compared so a policy regression cannot pass:

    * the **spec side** (``memory_classes``, derived from §2 class meanings)
      must equal the ``MINOR_ZEROED_CLASSES`` policy set;
    * every row whose classes intersect the spec-side memory set must have
      effective value 0 and every parameterised field at its «not applicable»
      value.

    The second clause is what catches a real regression: if the zeroing policy
    drops a class (or stops zeroing a class's ``per_element``/``n_base``), the
    computed Minor row keeps a non-zero figure and this check FAILs instead of
    letting «real LSQ round trip + table value» double count back in.
    """
    memory = set(memory_classes(classes))
    problems: list[str] = []
    if set(MINOR_ZEROED_CLASSES) != memory:
        problems.append(
            "清零策略与 §2 访存类不一致：MINOR_ZEROED_CLASSES="
            f"{sorted(MINOR_ZEROED_CLASSES)} vs §2 派生={sorted(memory)}")
    for entry in table:
        row = minor_layer(entry, block)
        if is_memory_entry(entry, memory):
            if row["value"] != 0:
                problems.append(f"{entry['id']}: Minor 访存行 value={row['value']}（应为 0）")
            if row["dynamic"] is not None:
                problems.append(f"{entry['id']}: Minor 访存行 dynamic={row['dynamic']!r}（应为 None）")
            bad = {k: v for k, v in row["params"].items() if v != ZERO_PARAMS[k]}
            if bad:
                problems.append(f"{entry['id']}: Minor 访存行参数未清零 {bad}")
        else:
            # T1 minimal: a non-memory row must keep the RTL figure unchanged.
            if row["value"] != entry["value"] or row["dynamic"] != entry["dynamic"]:
                problems.append(
                    f"{entry['id']}: Minor 非访存行被改动 value/dynamic="
                    f"{row['value']!r}/{row['dynamic']!r} != "
                    f"{entry['value']!r}/{entry['dynamic']!r}")
            if row["params"] != policy_fields(entry, block):
                problems.append(f"{entry['id']}: Minor 非访存行参数被改动")
    return problems


def row_cycle_sums(table, rows) -> dict[int, dict]:
    """Per §3 row: id count, static-id count and the sum of static figures.

    The attribution mirrors ``row_counts`` (``<width> 全套`` copies the whole
    book, every other row owns the entries that cite its line).  Dynamic rows
    contribute no figure; the caller reports them separately.
    """
    sums: dict[int, dict] = {}
    for row in rows:
        if row.wide:
            entries = [e for e in table if e["section"] == row.section]
        else:
            entries = [e for e in table if row.line in entry_docs(e)]
        static = [e["value"] for e in entries if isinstance(e["value"], int)]
        sums[row.line] = {"ids": len(entries), "static": len(static),
                          "sum": sum(static)}
    return sums


def render_layer_block(table, classes, block, rows) -> str:
    """The generated markdown block: layer summary + per-family ratio report.

    Every figure is derived from the freshly parsed table above; the block
    carries no hand-copied number.  "Ratio" is the Minor effective table figure
    over the RTL table figure (both in numCycles per instruction): non-memory
    families stay 1.00 (same RTL value), memory families become 0.00 (delegated
    to the LSQ).  No threshold is applied (ADR-0057 D6 / ADR-0068 D6).
    """
    memory = set(memory_classes(classes))
    sums = row_cycle_sums(table, rows)
    minor_counts = sum(1 for e in table if is_memory_entry(e, memory))
    lines = [
        "### 分层总览（机器生成，勿手改）",
        "",
        f"- 源表：`sdd/data/opcodes.yaml` **{len(table)} 条 id**；`wuming` 层 = 原表"
        "（基线，开关默认 off 不变）。",
        f"- `minor` 层：访存类 **{'/'.join(sorted(memory))}** 表值 = **0**"
        f"（{minor_counts} 行交 LSQ + 内存系统）；其余类保留 RTL 实测表值。",
        "- `wuqing` 层：自有周期模型见 `docs/core-wuqing-cycle-model.md`"
        "（独立成册）；本册不提供表值，不得借用 `wuming`/`minor` 数字。",
        "",
        "### 比值报告（Minor 表值 / RTL 表值，单位 numCycles/指令；不设阈值）",
        "",
        "| §3 行 | 族 | 类 | id 数 | 静态 id | RTL 表值和 | Minor 表值和 | 比值 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        if row.section == "00":
            continue
        s = sums[row.line]
        row_memory = bool(set(c.strip() for c in row.klass_cell.split("/"))
                          & memory)
        minor_sum = 0 if row_memory else s["sum"]
        ratio = "—" if s["sum"] == 0 else f"{minor_sum / s['sum']:.2f}"
        family = strip_code(row.family).replace("\\|", "/").replace("|", "/")
        if len(family) > 42:
            family = family[:40] + "…"
        lines.append(
            f"| {row.line} | {family} | {row.klass_cell} | {s['ids']} | "
            f"{s['static']} | {s['sum']} | {minor_sum} | {ratio} |")
    lines += [
        "",
        "> 比值 = Minor 生效表值 / RTL 实测表值（静态行求和；动态行是参数化拍数，"
        "不计入和）。访存族 C/D/E 的 0.00 即「交 LSQ + 内存系统」后的重标结果。",
        "> 整跑 `stats.numCycles` 的 Minor/RTL 比值需 Minor 消费本分层表后再测"
        "（`ADR-0068` D5② 未定）；本件按 T1 最小口径记录**表值比**，不设阈值。",
    ]
    return "\n".join(lines) + "\n"


def update_layers_doc(doc_text: str, block_text: str) -> str:
    """Replace the marked block in docs/gem5-minor-cycle-layering.md."""
    start = doc_text.find(LAYER_BEGIN)
    end = doc_text.find(LAYER_END)
    if start < 0 or end < 0 or end < start:
        raise SystemExit(
            f"{LAYERS_DOC.name}: 缺生成块标记 {LAYER_BEGIN} / {LAYER_END}")
    head = doc_text[:start + len(LAYER_BEGIN)]
    tail = doc_text[end:]
    return head + "\n" + block_text + tail


def emit_cc(table, order, block) -> str:
    lines = []
    for entry in sorted(table, key=lambda e: e["id"]):
        cycles = entry["value"] if entry["value"] is not None else -1
        dynamic = entry["dynamic"] or ""
        pol = policy_fields(entry, block)
        if entry["id"] == "swym_oiii_imm":
            # The row cannot carry a fixed figure: the contract's 2 + N is a
            # function of the immediate, and |swymCycles| owns it.  Annotate
            # the row so a reader of the table does not take `cycles = -1` (or
            # the class mask) for the latency.
            lines.append('    // swym: dynamic "N"; total is computed by '
                         'wuming::swymCycles(row, immu18).')
        lines.append(f'    {{"{entry["id"]}", "{entry["mnemonic"]}", '
                     f'{class_mask(entry["klass"], order)}u, {cycles}, '
                     f'{pol["default_cycles"]}, {pol["mem_cycles"]}, '
                     f'{pol["host_cycles"]}, {pol["range_lo"]}, '
                     f'{pol["range_hi"]}, {pol["dyn_base"]}, {pol["dyn_add"]}, '
                     f'{pol["semihost_mask"]}u, {pol["semihost_value"]}u, '
                     f'{pol["per_element"]}, {pol["per_beat"]}, '
                     f'{pol["n_base"]}, {pol["n_step"]}, '
                     f'{pol["elem_width"]}, '
                     f'"{dynamic}", {entry["doc"]}, '
                     f'"{entry.get("provenance") or ""}"}},')
    names = "\n".join(f'    "{name}",' for name in order)
    seen: dict[int, str] = {}
    for entry in table:
        seen.setdefault(class_mask(entry["klass"], order), "/".join(entry["klass"]))
    cases = "\n".join(f'    case {mask}u: return "{label}";'
                      for mask, label in sorted(seen.items()))
    return f"""// Generated by tools/gem5/gen_wuming_cycles.py -- do not edit.
// Source: docs/core-wuming-cycle-model.md (§2 分类 + §3 逐族) +
// contracts/opcodes.yaml ({len(table)} ids).
#include "arch/dadao/wuming_cycles.hh"

namespace gem5
{{
namespace DadaoISA
{{
namespace wuming
{{

namespace
{{

const CycleRow kRows[] = {{
{chr(10).join(lines)}
}};

const char *const kClassNames[] = {{
{names}
}};

}} // anonymous namespace

const CycleRow *
rows()
{{
    return kRows;
}}

std::size_t
rowCount()
{{
    return sizeof(kRows) / sizeof(kRows[0]);
}}

const CycleRow *
byId(std::string_view id)
{{
    std::size_t lo = 0;
    std::size_t hi = rowCount();
    while (lo < hi) {{
        const std::size_t mid = lo + (hi - lo) / 2;
        const int cmp = std::string_view(kRows[mid].id).compare(id);
        if (cmp == 0)
            return &kRows[mid];
        if (cmp < 0)
            lo = mid + 1;
        else
            hi = mid;
    }}
    return nullptr;
}}

const char *
className(CycleClass klass)
{{
    const unsigned index = static_cast<unsigned>(klass);
    return index < kNumClasses ? kClassNames[index] : "?";
}}

const char *
rowClasses(const CycleRow &row)
{{
    // "A3/A4" / "F/G1/G2": one literal per class mask actually used.
    switch (row.classMask) {{
{cases}
    default:
        return "?";
    }}
}}

}} // namespace wuming
}} // namespace DadaoISA
}} // namespace gem5
"""


# ── invariants ─────────────────────────────────────────────────────────────
def assert_vocabulary(classes, rows, doc_text: str) -> None:
    for kind in KIND_STEMS:
        if kind not in doc_text:
            raise SystemExit(f"{DOC.name}: 操作词 {kind!r} 不在文档中")
    words = set()
    for row in rows:
        for kind in row.kinds:
            words.add(kind)
    if not words:
        raise SystemExit(f"{DOC.name}: §3 未解析到任何操作词")


def check_doc_line_verbatim(inst_table, classes, lines) -> list[str]:
    """Every cycle figure must appear verbatim in the doc line it cites."""
    problems = []
    for entry in inst_table:
        claims = entry["variants"] or [entry]
        for claim in claims:
            line = claim["doc"]
            if not isinstance(line, int) or line <= 0:
                continue
            text = lines[line - 1]
            value = claim["cycles"]
            if value and not re.search(
                    r"(?<![0-9A-Za-z])" + re.escape(value) + r"(?![0-9A-Za-z])",
                    strip_code(text)):
                problems.append(
                    f"{entry['id']}: 周期 {value!r} 不在 {DOC.name}:{line}")
    return problems


def check_static_dynamic(inst_table) -> list[str]:
    problems = []
    for entry in inst_table:
        claims = entry["variants"] or [entry]
        for claim in claims:
            if claim["dynamic"] is None and not isinstance(claim["value"], int):
                problems.append(
                    f"{entry['id']}: 静态行却没有整数拍数（cycles={claim['cycles']!r}）")
            if claim["dynamic"] is not None and claim["value"] is not None:
                problems.append(
                    f"{entry['id']}: 动态行（{claim['dynamic']}）不应带静态 value")
    return problems


def check_ondisk_yaml(path: Path, insts, classes) -> list[str]:
    """The committed YAML must itself be a valid table (not just byte-equal)."""
    if not path.exists():
        return [f"{path} 不存在"]
    import yaml

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    rows = data.get("instructions") or []
    problems: list[str] = []
    contract_ids = {i.id for i in insts}
    disk_ids = [r.get("id") for r in rows]
    if len(disk_ids) != len(set(disk_ids)):
        problems.append("存在重复 id")
    extra = sorted(set(disk_ids) - contract_ids)
    if extra:
        problems.append(f"契约里没有的 id {extra[:5]}")
    absent = sorted(contract_ids - set(disk_ids))
    if absent:
        problems.append(f"缺少契约 id {absent[:5]}")
    if data.get("instruction_count") != len(contract_ids):
        problems.append(f"instruction_count={data.get('instruction_count')}")
    for row in rows:
        for klass in row.get("klass") or []:
            if klass not in classes:
                problems.append(f"{row.get('id')}: 类 {klass!r} 不在 §2")
        if (row.get("dynamic") is None) != isinstance(row.get("value"), int):
            problems.append(f"{row.get('id')}: 动态标记与静态值不一致")
        prov = row.get("provenance") or ""
        if not prov:
            problems.append(f"{row.get('id')}: 缺 provenance（§3 的「来源」列）")
        elif not any(tag in prov for tag in PROV_TAGS):
            problems.append(f"{row.get('id')}: provenance {prov!r} 不在 {PROV_TAGS}")
    return problems


def yaml_body(text: str) -> str:
    return "".join(
        ln for ln in text.splitlines(keepends=True)
        if not ln.startswith("source_doc_sha256:"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="verify the on-disk artifacts against the doc")
    ap.add_argument("--source", default=None,
                    help="optional gem5 source tree for the legacy C++ table")
    args = ap.parse_args()

    lines = doc_lines()
    doc_sha = hashlib.sha256(DOC.read_bytes()).hexdigest()
    classes = parse_classes(lines)
    if not classes:
        print("FAIL: §2 分类表未解析到任何类", file=sys.stderr)
        return 1
    insts, formats = load_contract()
    mnemonics = {i.mnemonic for i in insts}
    rows = parse_rows(lines, mnemonics, formats)
    assert_vocabulary(classes, rows, "\n".join(lines))

    order = list(classes)
    used = {c.strip() for row in rows for c in row.klass_cell.split("/")}
    unknown = sorted(used - set(classes))
    ok = True

    def report(name: str, passed: bool, detail: str) -> None:
        nonlocal ok
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")
        ok = ok and passed

    if unknown:
        report("classes-match-doc", False,
               f"§3 用到 §2 未定义的类 {unknown}")
        return 1

    resolved = assign(insts, rows)
    table, missing = build_table(insts, rows, classes)
    block = block_model(rows)
    nb = block_n_base(lines, block)
    block["n_base"] = nb["roles"]
    block["n_base_samples"] = nb["samples"]
    mem = memory_model(lines, classes)

    problems = check_exact_doc_row(insts, resolved)
    report("doc-row-exact", not problems,
           f"{len(REQUIRES_EXACT_DOC_ROW)} 条 id 有点名专行" +
           (f"；问题 {problems[:3]}" if problems else ""))
    report("ids-covered", not missing and len(table) == len(insts),
           f"{len(table)}/{len(insts)} 条 id 有类" +
           (f"；未覆盖 {sorted(missing)[:8]}" if missing else ""))
    contract_ids = {i.id for i in insts}
    table_ids = {e["id"] for e in table}
    report("ids-match-contract", contract_ids == table_ids,
           f"sdd/data/opcodes.yaml {len(contract_ids)} 条，表 {len(table_ids)} 条")
    table_classes = {c for e in table for c in e["klass"]}
    doc_classes = set(classes)
    report("classes-match-doc", table_classes == doc_classes,
           f"表 {len(table_classes)} 类，§2 {len(doc_classes)} 类" +
           (f"；多 {sorted(table_classes - doc_classes)} 缺 {sorted(doc_classes - table_classes)}"
            if table_classes != doc_classes else ""))
    problems = check_static_dynamic(table)
    report("dynamic-params", not problems,
           f"{sum(1 for e in table if e['dynamic'])} 条动态行均带参数" +
           (f"；问题 {problems[:3]}" if problems else ""))
    problems = check_doc_line_verbatim(table, classes, lines)
    report("cycles-verbatim", not problems,
           f"{len(table)} 条周期的文字均可在所引文档行逐字命中" +
           (f"；问题 {problems[:3]}" if problems else ""))
    counts = row_counts(table, rows)
    empty_rows = [r.line for r in rows if r.section != "00" and not counts[r.line]]
    report("no-dropped-row", not empty_rows,
           f"{len(rows)} 个 §3 行均覆盖到 id（§00 寄存器/RAS 行除外）" +
           (f"；空行 {empty_rows}" if empty_rows else ""))
    unknown_override = [m for m in OVERRIDES if m not in mnemonics]
    report("overrides-known", not unknown_override,
           f"{len(OVERRIDES)} 条 override 均命中契约助记符" +
           (f"；未知 {unknown_override}" if unknown_override else ""))

    if args.check:
        problems = check_ondisk_yaml(OUT_YAML, insts, classes)
        report("ondisk-table", not problems,
               "盘上 YAML 的 id/类/动态标记与契约、§2 一致" +
               (f"；问题 {problems[:3]}" if problems else ""))

    samples_bad = [s for s in block["samples"]
                   if block["per_element"] * s["n"]
                   + block["per_beat"] * s["beats"] != s["figure"]]
    report("block-model", not samples_bad,
           f"D 类 per_element={block['per_element']} per_beat={block['per_beat']}"
           f"（{len(block['samples'])} 条 N=… 实测图逐条回代）" +
           (f"；不符 {samples_bad[:2]}" if samples_bad else ""))
    roles = block["n_base"]
    # 门控： 解出的偏置必须逐族进表（`stm` 的 +1 不是被谁写死的常量，
    # `ldm` 也不得带上常数项）。任一族出现第二个取值即 FAIL。
    rows_nb: dict[str, set] = {}
    for entry in table:
        if "D" in entry["klass"]:
            role = entry["mnemonic"].split(".")[0]
            rows_nb.setdefault(role, set()).add(
                policy_fields(entry, block)["n_base"])
    want_nb = {role: (value if value else -1) for role, value in roles.items()}
    report("block-n-base",
           rows_nb == {role: {value} for role, value in want_nb.items()},
           "§5 块传送偏置 "
           + ", ".join(f"{role}={value}" for role, value in sorted(want_nb.items()))
           + f"（{block['n_base_samples']} 条 N=… 样本逐条回代）；D 行进表 "
           + ", ".join(f"{role}={sorted(v)}" for role, v in sorted(rows_nb.items())))
    report("memory-model", mem["mem_latency"] <= mem["bus_round_trip"][1]
           and mem["xbar_latency"] == max(0, mem["bus_round_trip"][0]
                                          - mem["mem_latency"]),
           f"访存 sram={mem['sram_round_trip']} xbar={mem['xbar_latency']} "
           f"取指={mem['fetch_beats']}beat"
           f"（C 类 {mem['bus_round_trip'][0]}–{mem['bus_round_trip'][1]} 拍、"
           f"§5 行 {mem['lines']['sram']}）")

    # The Minor layer must not carry a memory table figure.
    memory = set(memory_classes(classes))
    problems = check_minor_memory_zero(table, block, classes)
    report("minor-memory-zero", not problems,
           f"Minor 层访存类 {'/'.join(sorted(memory))} 表值=0"
           f"（清零策略 {'/'.join(MINOR_ZEROED_CLASSES)}，"
           f"{sum(1 for e in table if is_memory_entry(e, memory))} 行）" +
           (f"；问题 {problems[:3]}" if problems else ""))

    yaml_text = emit_yaml(table, classes, doc_sha, rows, block, mem)
    layer_block = render_layer_block(table, classes, block, rows)
    try:
        layers_text = update_layers_doc(
            LAYERS_DOC.read_text(encoding="utf-8"), layer_block)
    except FileNotFoundError:
        layers_text = None
    artifacts = [(OUT_YAML, yaml_text)]
    if layers_text is not None:
        artifacts.append((LAYERS_DOC, layers_text))
    if args.source:
        source = Path(args.source)
        artifacts += [
            (source / CPP_HH, emit_hh(order, len(table))),
            (source / CPP_CC, emit_cc(table, order, block)),
        ]
    def shown(path: Path) -> str:
        try:
            return str(path.resolve().relative_to(ROOT))
        except ValueError:
            return str(path)

    if args.check:
        for path, text in artifacts:
            if not path.exists():
                report("artifact-present", False, f"{shown(path)} 不存在")
                continue
            ondisk = path.read_text(encoding="utf-8")
            if path == OUT_YAML:
                # source_doc_sha256 覆盖整册文本（含生成器未解析的段落），
                # 不参与表体一致性判据；表体仍逐字节比对。
                same = yaml_body(ondisk) == yaml_body(text)
                what = "表体"
            else:
                same = ondisk == text
                what = "内容"
            report("artifact-up-to-date", same,
                   f"{shown(path)} 与现解析结果{what}"
                   f"{'一致' if same else '不一致（需重跑生成器）'}")
        if layers_text is None:
            report("artifact-present", False, f"{shown(LAYERS_DOC)} 不存在")
    else:
        # Fail closed: never write an artifact built from a table that failed a
        # coverage/exactness check (a written file would become the next
        # reviewer's "source of truth").
        if not ok:
            print("gen-wuming-cycles: 检查未通过，拒绝写盘（产物保持原样）",
                  file=sys.stderr)
            return 1
        for path, text in artifacts:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            print(f"wrote {shown(path)}")

    print(f"classes={len(classes)} ids={len(table)} "
          f"static={sum(1 for e in table if e['dynamic'] is None)} "
          f"dynamic={sum(1 for e in table if e['dynamic'])}")
    print("by_class: " + ", ".join(
        f"{k}={v}" for k, v in sorted(
            {c: sum(1 for e in table if c in e['klass']) for c in classes}.items())))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
