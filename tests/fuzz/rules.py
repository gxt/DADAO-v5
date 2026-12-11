#!/usr/bin/env python3
"""DADAO 随机指令流生成器的**规则派生层**（`m21-testcases-008`）。

设计口径（见 `.tao/knowledge/m21-random-diff-research.md` §2.4/§4）：

* 合法性**只按 `contracts/opcodes.yaml` 的 `rule_refs` 分派**，不按 `legality[]`
  文本匹配（同一文本可能对应不同规则，反例见调研 §2.4）；
* 每条指令的**字段集合 / 位段 / bank / 合法值域**全部从契约现场解析，
  本文件不抄任何「逐指令规则表」；
* 规则的判定阈值（寄存器槽数、cfxha 已分配集合、one-hot 档位、移位上界）
  由契约数据派生：
  - 寄存器槽数 = 个数/起始字段位宽（`immu6` 6 位 ⇒ 64 槽）；
  - cfxha 已分配集合 = `contracts/cfx-aliases.txt` 的 `scalar` 行（机器契约
    `contracts/machine.yaml` 的 `cfx_sram` 是其子集，作为交叉校验）；
  - one-hot 档位 = `2**i` 且 `k < S`，`S` 由助记符后缀
    （`.o/.t/.w/.b` ⇒ 64/32/16/8）给出；
  - 移位量上界 = 同上后缀位宽；
  - 数据对齐 = 后缀宽度（`.o` 8 / `.t|.st|.ut` 4 / `.w|.sw|.uw` 2 /
    `.sb|.b|.ub` 无要求）。
  - 机器几何（RAM 窗口）= `contracts/machine.yaml` 的 `tiny` profile，
    供后续布局任务做地址范围约束（本任务只出字流，不做布局）。

对外提供：`load()` → `Catalog`，以及 `encode` / `decode` / `check` /
`sample` / `legal_values` / `ops_for_rule` / `witness` / `violation_example` /
`check_context`。生成器（`gen.py`）只消费本模块，不另建编码表。
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
OPCODES_PATH = ROOT / "contracts" / "opcodes.yaml"
LEGALITY_PATH = ROOT / "contracts" / "legality_rules.yaml"
MACHINE_PATH = ROOT / "contracts" / "machine.yaml"
CFX_ALIASES_PATH = ROOT / "contracts" / "cfx-aliases.txt"

PROFILE = "tiny"
BANKS = ("rd", "rb", "rf", "ra")
COUNT_FIELD = "immu6"
SHIFT_ROOTS = ("shl", "rol", "shr")
SUFFIX_WIDTH = {"b": 8, "w": 16, "t": 32, "o": 64}
SUFFIX_ALIGN = {
    "o": 8,
    "t": 4,
    "st": 4,
    "ut": 4,
    "w": 2,
    "sw": 2,
    "uw": 2,
    "sb": 0,
    "b": 0,
    "ub": 0,
}
# 「恰一位为 1」文法的六档：0x01/0x02/0x04/0x08/0x10/0x20
ONEHOT_K_VALUES = (1, 2, 4, 8, 16, 32)
FP_ROOT_N = 2

_MASK32 = 0xFFFF_FFFF
_MASK48 = (1 << 48) - 1


# ---------------------------------------------------------------------------
# 契约数据模型
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Field:
    name: str
    lo: int
    hi: int
    role: str
    bank: str
    signed: bool

    @property
    def width(self) -> int:
        return self.hi - self.lo + 1

    @property
    def is_reg(self) -> bool:
        return self.role in ("src", "dst") and self.bank in BANKS


@dataclass(frozen=True)
class Instr:
    id: str
    mnemonic: str
    fmt: str
    mask: int
    value: int
    fields: tuple[Field, ...]
    rule_refs: tuple[str, ...]
    scope: str

    def field(self, name: str) -> Field:
        for f in self.fields:
            if f.name == name:
                return f
        raise KeyError(f"{self.id}: no field {name}")


@dataclass(frozen=True)
class Rule:
    id: str
    fault: str
    kind: str
    status: str


@dataclass(frozen=True)
class Violation:
    rule_id: str
    message: str


# ---------------------------------------------------------------------------
# 约束（按规则 id 分派；check() 只用契约派生的字段与阈值）
# ---------------------------------------------------------------------------
class Constraint:
    rule_id: str

    def check(self, values: dict) -> bool:  # pragma: no cover - abstract
        raise NotImplementedError

    def describe(self, values: dict) -> str:  # pragma: no cover - abstract
        raise NotImplementedError

    def bad_example(self) -> dict:  # pragma: no cover - abstract
        raise NotImplementedError


@dataclass(frozen=True)
class Allowed(Constraint):
    rule_id: str
    field_name: str
    allowed: frozenset
    domain: tuple

    def check(self, values):
        return values[self.field_name] in self.allowed

    def describe(self, values):
        return f"{self.field_name}={values[self.field_name]} not in {sorted(self.allowed)}"

    def bad_example(self):
        for v in self.domain:
            if v not in self.allowed:
                return {self.field_name: v}
        raise RuntimeError(f"{self.rule_id}: allowed set equals domain")


@dataclass(frozen=True)
class CondZero(Constraint):
    rule_id: str
    cond_field: str
    then_field: str

    def check(self, values):
        return not (values[self.cond_field] == 0 and values[self.then_field] != 0)

    def describe(self, values):
        return (
            f"{self.cond_field}=0 requires {self.then_field}=0, "
            f"got {values[self.then_field]}"
        )

    def bad_example(self):
        return {self.cond_field: 0, self.then_field: 1}


@dataclass(frozen=True)
class NotBothZero(Constraint):
    rule_id: str
    a: str
    b: str

    def check(self, values):
        return values[self.a] != 0 or values[self.b] != 0

    def describe(self, values):
        return f"both dst are zero: {self.a}={values[self.a]} {self.b}={values[self.b]}"

    def bad_example(self):
        return {self.a: 0, self.b: 0}


@dataclass(frozen=True)
class DualSame(Constraint):
    rule_id: str
    a: str
    b: str

    def check(self, values):
        if values[self.a] == 0 and values[self.b] == 0:
            return False
        return values[self.a] != values[self.b]

    def describe(self, values):
        return f"dual dst {self.a}={values[self.a]} {self.b}={values[self.b]}"

    def bad_example(self):
        return {self.a: 5, self.b: 5}


@dataclass(frozen=True)
class WindowLimit(Constraint):
    rule_id: str
    start_field: str
    count_field: str
    limit: int

    def check(self, values):
        return values[self.start_field] + values[self.count_field] <= self.limit

    def describe(self, values):
        total = values[self.start_field] + values[self.count_field]
        return f"{self.start_field}+{self.count_field}={total} > {self.limit}"

    def bad_example(self):
        return {self.start_field: self.limit - 1, self.count_field: 2}


@dataclass(frozen=True)
class Disjoint(Constraint):
    rule_id: str
    dst_field: str
    src_field: str
    count_field: str

    def _ranges(self, values):
        n = values[self.count_field]
        d0 = values[self.dst_field]
        s0 = values[self.src_field]
        return range(d0, d0 + n), range(s0, s0 + n)

    def check(self, values):
        d, s = self._ranges(values)
        return d.stop <= s.start or s.stop <= d.start

    def describe(self, values):
        return (
            f"ranges overlap: {self.dst_field}={values[self.dst_field]}, "
            f"{self.src_field}={values[self.src_field]}, n={values[self.count_field]}"
        )

    def bad_example(self):
        return {self.dst_field: 10, self.src_field: 12, self.count_field: 4}


@dataclass(frozen=True)
class AddrOutside(Constraint):
    rule_id: str
    start_field: str
    addr_field: str
    count_field: str

    def check(self, values):
        start = values[self.start_field]
        end = start + values[self.count_field]
        return not (start <= values[self.addr_field] < end)

    def describe(self, values):
        return (
            f"addr {self.addr_field}={values[self.addr_field]} inside "
            f"[{values[self.start_field]}, +{values[self.count_field]})"
        )

    def bad_example(self):
        return {self.start_field: 10, self.addr_field: 12, self.count_field: 4}


@dataclass(frozen=True)
class Alignment(Constraint):
    rule_id: str
    width: int

    def check(self, values):
        return True  # 对齐是运行期有效地址的性质，指令字本身不携带地址

    def describe(self, values):
        return f"alignment {self.width}"

    def check_address(self, addr: int) -> bool:
        return self.width == 0 or addr % self.width == 0

    def bad_example(self):
        return {}


# ---------------------------------------------------------------------------
# 派生
# ---------------------------------------------------------------------------
@dataclass
class Catalog:
    ops: dict[str, Instr]
    rules: dict[str, Rule]
    domains: dict[str, dict[str, tuple]]
    constraints: dict[str, tuple[Constraint, ...]]
    alignments: dict[str, int]
    decode_table: tuple[tuple[int, int, str], ...]
    ram_base: int
    ram_size: int
    cfx_allowed: tuple[int, ...]

    # -- 编码 / 解码 --------------------------------------------------------
    def encode(self, op_id: str, values: dict) -> int:
        op = self.ops[op_id]
        word = op.value
        for f in op.fields:
            if f.name not in values:
                raise KeyError(f"{op_id}: missing field {f.name}")
            raw = int(values[f.name])
            if not 0 <= raw < (1 << f.width):
                raise ValueError(
                    f"{op_id}.{f.name}={raw} does not fit {f.width} bits")
            word |= raw << f.lo
        if (word & op.mask) != op.value:
            raise AssertionError(f"{op_id}: encoded word clobbers fixed bits")
        return word & _MASK32

    def decode(self, word: int) -> str | None:
        hits = [op_id for mask, value, op_id in self.decode_table
                if (word & mask) == value]
        if not hits:
            return None
        if len(hits) > 1:
            raise RuntimeError(f"ambiguous decode for 0x{word:08x}: {hits}")
        return hits[0]

    # -- 合法性 -------------------------------------------------------------
    def legal_values(self, op_id: str, field_name: str) -> tuple:
        return self.domains[op_id][field_name]

    def alignment(self, op_id: str) -> int | None:
        return self.alignments.get(op_id)

    def check(self, op_id: str, values: dict) -> list[Violation]:
        return [Violation(c.rule_id, c.describe(values))
                for c in self.constraints[op_id] if not c.check(values)]

    def check_address(self, op_id: str, addr: int) -> bool:
        for c in self.constraints[op_id]:
            if isinstance(c, Alignment) and not c.check_address(addr):
                return False
        return True

    def ops_for_rule(self, rule_id: str) -> tuple[str, ...]:
        return tuple(op_id for op_id, op in self.ops.items()
                     if rule_id in op.rule_refs)

    # -- 采样 ---------------------------------------------------------------
    def sample(self, rng: random.Random, op_id: str) -> dict:
        doms = self.domains[op_id]
        for _ in range(20000):
            values = {name: rng.choice(dom) for name, dom in doms.items()}
            if not self.check(op_id, values):
                return values
        raise RuntimeError(f"{op_id}: rejection sampling failed")

    # -- 单规则见证 / 反例 ---------------------------------------------------
    def witness(self, rule_id: str):
        ops = self.ops_for_rule(rule_id)
        rng = random.Random("witness:" + rule_id)
        if rule_id == "excp_malign" and ops:
            ctx = {"op": ops[0], "addr": self.ram_base}
            if self.check_context(rule_id, ctx):  # pragma: no cover - self test
                raise RuntimeError(f"{rule_id}: aligned witness rejected")
            return ("context", rule_id, None, ctx)
        if ops:
            op_id = ops[0]
            values = self.sample(rng, op_id)
            if self.check(op_id, values):  # pragma: no cover - self test
                raise RuntimeError(f"{rule_id}: witness violates own constraints")
            return ("insn", op_id, self.encode(op_id, values), values)
        ctx = _orphan_witness(self, rule_id)
        if self.check_context(rule_id, ctx):
            raise RuntimeError(f"{rule_id}: witness context violates rule")
        return ("context", rule_id, None, ctx)

    def violation_example(self, rule_id: str):
        ops = self.ops_for_rule(rule_id)
        rng = random.Random("violate:" + rule_id)
        for op_id in ops:
            cons = [c for c in self.constraints[op_id] if c.rule_id == rule_id]
            if not cons:
                continue
            values = self.sample(rng, op_id)
            for c in cons:
                values.update(c.bad_example())
            bad = self.check(op_id, values)
            if any(v.rule_id == rule_id for v in bad):
                return ("insn", op_id, self.encode(op_id, values), values, bad)
        if rule_id == "excp_malign" and ops:
            ctx = {"op": ops[0], "addr": self.ram_base + 1}
            bad = self.check_context(rule_id, ctx)
            if any(v.rule_id == rule_id for v in bad):
                return ("context", rule_id, None, ctx, bad)
        if not ops:
            ctx = _orphan_violation(self, rule_id)
            bad = self.check_context(rule_id, ctx)
            if any(v.rule_id == rule_id for v in bad):
                return ("context", rule_id, None, ctx, bad)
        raise RuntimeError(f"{rule_id}: no reachable violation example")

    # -- 孤儿规则（0 引用）的上下文判定 -------------------------------------
    def check_context(self, rule_id: str, ctx: dict) -> list[Violation]:
        if rule_id == "excp_malign":
            op_id = ctx["op"]
            addr = int(ctx["addr"])
            if not self.check_address(op_id, addr):
                return [Violation(rule_id, f"addr=0x{addr:x} misaligned for {op_id}")]
            return []
        if rule_id == "excp_ialign":
            pc = int(ctx["pc"])
            if pc % 4:
                return [Violation(rule_id, f"pc=0x{pc:x} not 4-byte aligned")]
            return []
        if rule_id == "excp_undi":
            word = int(ctx["word"])
            if self.decode(word) is None:
                return [Violation(rule_id, f"0x{word:08x} is not in the opcode table")]
            return []
        if rule_id in ("excp_rasof", "excp_rasuf"):
            ra0 = int(ctx["ra0"])
            racnt = (ra0 >> 48) & 0x3F
            mrptr = ra0 & _MASK48
            rec = (int(ctx.get("ra63", 0)) >> 48) & 0xFFFF
            if ctx["op"] == "push":
                if racnt == 63 and mrptr == 0:
                    return [Violation(rule_id, "RAS full (RACNT=63, MRPTR=0)")]
                return []
            if ctx["op"] == "pop":
                if racnt > 0 and rec == 0:
                    return [Violation(rule_id, "top entry recursion count is 0")]
                if racnt == 0 and mrptr == 0:
                    return [Violation(rule_id, "RAS empty (RACNT=0, MRPTR=0)")]
                return []
        raise KeyError(f"unknown orphan rule {rule_id}")


def _orphan_witness(catalog: Catalog, rule_id: str) -> dict:
    if rule_id == "excp_ialign":
        return {"pc": catalog.ram_base + 0x2000}
    if rule_id == "excp_undi":
        first = next(iter(catalog.ops))
        values = catalog.sample(random.Random("witness:" + rule_id), first)
        return {"word": catalog.encode(first, values)}
    if rule_id == "excp_rasof":
        return {"op": "push", "ra0": 0, "ra63": 0}
    if rule_id == "excp_rasuf":
        return {"op": "pop", "ra0": 1 << 48, "ra63": 1 << 48}
    raise KeyError(rule_id)


def _orphan_violation(catalog: Catalog, rule_id: str) -> dict:
    if rule_id == "excp_ialign":
        return {"pc": catalog.ram_base + 2}
    if rule_id == "excp_undi":
        return {"word": 0}
    if rule_id == "excp_rasof":
        return {"op": "push", "ra0": 63 << 48, "ra63": 0}
    if rule_id == "excp_rasuf":
        return {"op": "pop", "ra0": 0, "ra63": 0}
    raise KeyError(rule_id)


def _parse_bits(bits: str) -> tuple[int, int]:
    nums = [int(x) for x in re.findall(r"\d+", bits)]
    if len(nums) != 2:
        raise ValueError(f"unsupported bits {bits!r}")
    hi, lo = nums
    return lo, hi


def _load_ops(path: Path) -> dict[str, Instr]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    ops: dict[str, Instr] = {}
    for item in raw:
        fields = []
        for f in item["fields"]:
            lo, hi = _parse_bits(f["bits"])
            fields.append(Field(
                name=f["name"], lo=lo, hi=hi, role=f["role"],
                bank=f.get("bank", ""), signed=bool(f.get("signed", False)),
            ))
        op = Instr(
            id=item["id"], mnemonic=item["mnemonic"], fmt=item["format"],
            mask=int(item["mask"], 0), value=int(item["value"], 0),
            fields=tuple(fields), rule_refs=tuple(item.get("rule_refs") or ()),
            scope=item.get("scope", ""),
        )
        if op.id in ops:
            raise ValueError(f"duplicate op id {op.id}")
        ops[op.id] = op
    return ops


def _load_rules(path: Path) -> dict[str, Rule]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))["rules"]
    return {r["id"]: Rule(r["id"], r["fault"], r["kind"], r["status"]) for r in raw}


def _load_machine(path: Path, profile: str) -> tuple[int, int]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    ram = raw["profiles"][profile]["ram"]
    return int(ram["base"]), int(ram["size"])


def _load_cfx_scalars(path: Path) -> tuple[int, ...]:
    values = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if parts and parts[0] == "scalar":
            values.add(int(parts[2], 0))
    return tuple(sorted(values))


def _base_domain(f: Field) -> tuple:
    if f.is_reg:
        return tuple(range(64))
    if f.role == "wyde_pos":
        return tuple(range(4))
    if f.role in ("cfxcode", "cfx_cg", "cfx_rc"):
        return tuple(range(64))
    return tuple(range(1 << f.width))


def _roots(mnemonic: str) -> tuple[str, str]:
    parts = mnemonic.split(".")
    return (parts[0], parts[-1] if len(parts) > 1 else "")


def _reg_fields(op: Instr) -> list[Field]:
    return [f for f in op.fields if f.is_reg]


def _window_fields(op: Instr) -> list[Field]:
    """多寄存器指令的「窗口起始」字段。

    `rrri` 形式：起始在 `[23:18]`（其余寄存器字段是基址/索引）；
    `orri` 形式：所有寄存器字段都是窗口起始（块赋值/分类）。
    """
    regs = _reg_fields(op)
    if op.fmt == "rrri":
        wins = [f for f in regs if f.lo == 18]
    else:
        wins = list(regs)
    if not wins:
        raise ValueError(f"{op.id}: no window start field")
    return wins


def _derive(op: Instr, cfx_allowed: tuple[int, ...]):
    domains = {f.name: _base_domain(f) for f in op.fields}
    cons: list[Constraint] = []
    alignment = None
    refs = set(op.rule_refs)

    def restrict(rule_id: str, field: Field, allowed_iter) -> None:
        allowed = frozenset(allowed_iter)
        domains[field.name] = tuple(v for v in domains[field.name] if v in allowed)
        cons.append(Allowed(rule_id, field.name, allowed, _base_domain(field)))

    dst_regs = [f for f in op.fields if f.role == "dst" and f.bank in BANKS]

    # ── 目的寄存器族 ───────────────────────────────────────────────────
    if "dst_rd0" in refs and "dst_dual_same" not in refs:
        for f in dst_regs:
            if f.bank == "rd":
                restrict("dst_rd0", f, range(1, 64))

    if "dst_rd0_nonzero" in refs:
        dst = [f for f in dst_regs if f.bank == "rd"]
        imm = [f for f in op.fields if f.name.startswith("imm")]
        if len(dst) != 1 or len(imm) != 1:
            raise ValueError(f"{op.id}: ret shape unexpected")
        cons.append(CondZero("dst_rd0_nonzero", dst[0].name, imm[0].name))

    if "dst_dual_same" in refs:
        dual = [f for f in dst_regs if f.bank == "rd"]
        if len(dual) != 2:
            raise ValueError(f"{op.id}: dual-dst shape unexpected")
        cons.append(NotBothZero("dst_rd0", dual[0].name, dual[1].name))
        cons.append(DualSame("dst_dual_same", dual[0].name, dual[1].name))

    if "dst_rb0" in refs:
        for f in dst_regs:
            if f.bank == "rb":
                restrict("dst_rb0", f, range(1, 64))

    if "dst_rf0" in refs:
        for f in dst_regs:
            if f.bank == "rf":
                restrict("dst_rf0", f, range(1, 64))

    # ── 多寄存器窗口族 ─────────────────────────────────────────────────
    count = next((f for f in op.fields if f.name == COUNT_FIELD), None)
    if "mreg_zero" in refs:
        if count is None:
            raise ValueError(f"{op.id}: mreg_zero without {COUNT_FIELD}")
        limit = 1 << count.width
        restrict("mreg_zero", count, range(1, limit))

    if "mreg_range_overflow" in refs:
        if count is None:
            raise ValueError(f"{op.id}: range rule without {COUNT_FIELD}")
        limit = 1 << count.width
        for win in _window_fields(op):
            cons.append(WindowLimit(
                "mreg_range_overflow", win.name, count.name, limit))

    if "mreg_range_overlap" in refs:
        if count is None:
            raise ValueError(f"{op.id}: overlap rule without {COUNT_FIELD}")
        dst = dst_regs
        src = [f for f in op.fields if f.role == "src" and f.bank in BANKS]
        if len(dst) != 1 or len(src) != 1 or dst[0].bank != src[0].bank:
            raise ValueError(f"{op.id}: same-bank block copy shape unexpected")
        cons.append(Disjoint(
            "mreg_range_overlap", dst[0].name, src[0].name, count.name))

    if "mreg_range_addr_overlap" in refs:
        if count is None:
            raise ValueError(f"{op.id}: addr-overlap rule without {COUNT_FIELD}")
        win = _window_fields(op)[0]
        cand = [f for f in op.fields
                if f.role == "src" and f.bank == win.bank and f.name != win.name]
        if len(cand) != 1:
            raise ValueError(f"{op.id}: address field derivation ambiguous")
        cons.append(AddrOutside(
            "mreg_range_addr_overlap", win.name, cand[0].name, count.name))

    # ── 异常族（动态规则在字层面只记录约束元数据） ─────────────────────
    if "excp_malign" in refs:
        suffix = _roots(op.mnemonic)[1]
        if suffix not in SUFFIX_ALIGN:
            raise ValueError(f"{op.id}: unknown alignment suffix {suffix!r}")
        alignment = SUFFIX_ALIGN[suffix]
        cons.append(Alignment("excp_malign", alignment))

    # ── 编码族 ─────────────────────────────────────────────────────────
    if "encode_sbz" in refs:
        root, suffix = _roots(op.mnemonic)
        if op.mnemonic == "escape":
            restrict("encode_sbz", op.field("imms18"), (0,))
        elif op.mnemonic in ("fence", "swym"):
            imm = op.field("immu18")
            restrict("encode_sbz", imm, range(1 << (imm.width - 6)))
        elif root == "lr":
            sf = [f for f in op.fields if f.role == "dst" and f.bank == "rd"]
            if len(sf) != 1:
                raise ValueError(f"{op.id}: lr SBZ field derivation failed")
            restrict("encode_sbz", sf[0], (0,))
        elif count is not None:
            # 移位后缀可能带符号位（`.ub/.sb/.uw/.sw/.ut/.st`），位宽取末字符
            if root in SHIFT_ROOTS and suffix[-1:] in ("b", "w", "t"):
                restrict("encode_sbz", count, range(SUFFIX_WIDTH[suffix[-1]]))
            else:
                restrict("encode_sbz", count, (0,))
        else:
            raise ValueError(f"{op.id}: encode_sbz shape unexpected")

    if "encode_cfx_reserved" in refs:
        cfx = [f for f in op.fields if f.role == "cfxcode"]
        if len(cfx) != 1:
            raise ValueError(f"{op.id}: cfxha field derivation failed")
        restrict("encode_cfx_reserved", cfx[0], cfx_allowed)

    if "encode_onehot" in refs:
        if count is None:
            raise ValueError(f"{op.id}: onehot rule without {COUNT_FIELD}")
        root, suffix = _roots(op.mnemonic)
        if root == "rev":
            width = SUFFIX_WIDTH[suffix[-1]]
            allowed = tuple(k for k in ONEHOT_K_VALUES if k < width)
        else:
            allowed = ONEHOT_K_VALUES
        restrict("encode_onehot", count, allowed)

    if "encode_fp_root_n" in refs:
        if count is None:
            raise ValueError(f"{op.id}: root rule without {COUNT_FIELD}")
        restrict("encode_fp_root_n", count, (FP_ROOT_N,))

    return domains, tuple(cons), alignment


def load() -> Catalog:
    ops = _load_ops(OPCODES_PATH)
    rules = _load_rules(LEGALITY_PATH)
    cfx_allowed = _load_cfx_scalars(CFX_ALIASES_PATH)
    ram_base, ram_size = _load_machine(MACHINE_PATH, PROFILE)

    unknown = {r for op in ops.values() for r in op.rule_refs} - set(rules)
    if unknown:
        raise ValueError(f"rule_refs not in legality_rules.yaml: {sorted(unknown)}")

    domains: dict[str, dict[str, tuple]] = {}
    constraints: dict[str, tuple[Constraint, ...]] = {}
    alignments: dict[str, int] = {}
    for op_id, op in ops.items():
        dom, cons, align = _derive(op, cfx_allowed)
        domains[op_id] = dom
        constraints[op_id] = cons
        if align is not None:
            alignments[op_id] = align

    decode_table = tuple((op.mask, op.value, op_id) for op_id, op in ops.items())
    return Catalog(
        ops=ops, rules=rules, domains=domains, constraints=constraints,
        alignments=alignments, decode_table=decode_table,
        ram_base=ram_base, ram_size=ram_size, cfx_allowed=cfx_allowed,
    )
