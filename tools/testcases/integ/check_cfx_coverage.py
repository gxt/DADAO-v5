#!/usr/bin/env python3
"""Static coverage checker for the M20 three-engine cfx register matrix.

Reads only committed text:
  * tests/data/cfx/cfx-register-matrix.tsv        (expectation matrix, cg/rc partition)
  * tests/data/cfx/cfx-platform-applicability.tsv (per-cfx platform status + basis)
  * contracts/cfx-aliases.txt                     (spec-generated register aliases)
  * spec/DADAO-12-SEE-主管系统运行环境.md          (cfxha table + register tables)
  * spec/Kaiwu-测试机运行环境.md                   (profile implementation ranges)
  * .tao/contracts/contract-see.md                (profile ranges / async sources)
  * contracts/machine.yaml, contracts/exec-envs.yaml

Checks (each has a reachable FAIL path; counts are derived live):
  machine-caps    contracts/machine.yaml capability bits agree with applicability
  matrix-fields   schema / value domain of every row
  applicability   per-cfx platform table: status vocabulary, basis citations,
                  reserved-cfxha ranges equal to DADAO-12
  partition       every non-reserved cfxha partitions cg0-63 x rc0-63 exactly once
  alias-bijection matrix implemented rows <=> contracts/cfx-aliases.txt registers
  reserved        arch=reserved  <=>  class=reserved  <=>  access=CFXREG, never implemented
  scratch-window  cg7 scratch/reserved boundary frozen at default N=2 (rc62-63), and
                  cfx_scratch_regs_num reset=2; N=2..16 moves the window
  platform-derive per-row platform status == status derived from applicability
  consistency     implemented on one platform => implemented elsewhere or explicit basis;
                  implemented on no platform => explicit basis on every platform
  sources         every row source resolves to a real spec/contract section + anchor
  profile-ranges  Kaiwu §3 and contract-see §3 Tiny/Vast implemented cfx sets
                  each == applicability tiny/vast=implemented (per document,
                  both directions; no union)

Exit: 0 = all checks pass; 1 = any check fails; 2 = unreadable input.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MATRIX = ROOT / "tests/data/cfx/cfx-register-matrix.tsv"
APPLIC = ROOT / "tests/data/cfx/cfx-platform-applicability.tsv"
ALIASES = ROOT / "contracts/cfx-aliases.txt"

DOCS = {
    "DADAO-12": ROOT / "spec/DADAO-12-SEE-主管系统运行环境.md",
    "Kaiwu": ROOT / "spec/Kaiwu-测试机运行环境.md",
    "contract-see": ROOT / ".tao/contracts/contract-see.md",
    "contract-cfx-aliases": ROOT / ".tao/contracts/contract-cfx-aliases.md",
    "machine": ROOT / "contracts/machine.yaml",
    "exec-envs": ROOT / "contracts/exec-envs.yaml",
}

MATRIX_COLS = ["cfxha", "cfx", "cg", "rc", "regname", "access", "class", "reset",
               "arch", "tiny", "vast", "qemu_user", "basis", "source", "anchor"]
APPLIC_COLS = ["cfxha", "cfx", "tiny", "vast", "qemu_user", "effect",
               "basis_tiny", "basis_vast", "basis_qemu_user", "note"]
PLATFORMS = ("tiny", "vast", "qemu_user")
STATUS = {"implemented", "reserved", "not-applicable"}
ARCH = {"implemented", "reserved"}
ACCESS = {"RW", "RO", "WO", "HW", "HW/RO", "HW/RW", "CFXREG"}
MAX_CG = 64
MAX_RC = 64

SECTION_RE = re.compile(r"^§?\s*([0-9]+(?:\.[0-9]+)*)\.?(?:\s|$)")
CITE_RE = re.compile(r"([A-Za-z][A-Za-z0-9-]*)\s*(?:§([0-9]+(?:\.[0-9]+)*)|#([A-Za-z0-9_.-]+))")
DOC_RE = re.compile(r"^([A-Za-z][A-Za-z0-9-]*)\s+§([0-9]+(?:\.[0-9]+)*)$")
RC_TERM_RE = re.compile(r"^(\d+)(?:-(\d+))?(?:/(\d+))?$")
PROFILE_HEADER = "测试机 cfx 实现范围"
PROFILE_MARKERS = {"Tiny": "Kaiwu-Tiny", "Vast": "Kaiwu-Vast"}
# one cfx id plus optional `/N` shorthand (e.g. cfx0/2/3/63); a letter/digit
# immediately after the last number means the token is not a cfx id (cfx2rd).
CFX_TOKEN_RE = re.compile(r"cfx\s*(\d+(?:\s*/\s*(?:cfx\s*)?\d+)*)(?![A-Za-z0-9])")
NEG_RE = re.compile(r"不实现|未实现|不启用")
POS_RE = re.compile(r"(?<![不未])实现|(?<!因)为\s*`{0,2}cfx")


class Failure(Exception):
    pass


# --------------------------------------------------------------------------
# document section index
# --------------------------------------------------------------------------
def index_sections(path: Path):
    """Return {number: (level, start, end)} with spans including subsections."""
    lines = path.read_text(encoding="utf-8").splitlines()
    heads = []
    for i, line in enumerate(lines):
        m = re.match(r"^(#{2,4})\s+(.*)$", line)
        if not m:
            continue
        num_m = SECTION_RE.match(m.group(2))
        if not num_m:
            continue
        heads.append((len(m.group(1)), i, num_m.group(1)))
    sections = {}
    for idx, (level, start, number) in enumerate(heads):
        end = len(lines)
        for level2, start2, _ in heads[idx + 1:]:
            if level2 <= level:
                end = start2
                break
        sections[number] = (level, start, end)
    return lines, sections


_doc_cache = {}


def doc(docname: str):
    if docname not in DOCS:
        raise Failure(f"unknown source document {docname!r}")
    path = DOCS[docname]
    if not path.is_file():
        raise Failure(f"source document missing: {docname}")
    if docname not in _doc_cache:
        _doc_cache[docname] = index_sections(path)
    return _doc_cache[docname]


def has_basis(text: str) -> bool:
    return text.strip() not in ("", "—")


def basis_error(text: str) -> str | None:
    """Validate a basis cell: at least one citation, all citations resolvable."""
    tokens = list(CITE_RE.finditer(text))
    if not tokens:
        return f"no citation in {text!r}"
    for tok in tokens:
        err = check_citation(tok.group(0))
        if err:
            return err
    return None


def check_citation(token: str) -> str | None:
    """Validate one citation token; return None when valid, else an error text."""
    m = CITE_RE.fullmatch(token.strip())
    if not m:
        return f"unparsable citation {token!r}"
    name, section, key = m.group(1), m.group(2), m.group(3)
    if name not in DOCS:
        return f"unknown document {name!r}"
    if not DOCS[name].is_file():
        return f"missing document {name!r}"
    if section is not None:
        _, sections = doc(name)
        if section not in sections:
            return f"{name} has no section §{section}"
        return None
    text = DOCS[name].read_text(encoding="utf-8")
    if key not in text:
        return f"{name} does not contain key {key!r}"
    return None


def resolve_source(source: str) -> tuple[str, str] | str:
    m = DOC_RE.fullmatch(source.strip())
    if not m:
        return f"unparsable source {source!r} (want '<doc> §<sec>')"
    name, section = m.group(1), m.group(2)
    _, sections = doc(name)
    if section not in sections:
        return f"{name} has no section §{section}"
    return name, section


def section_text(name: str, section: str) -> str:
    lines, sections = doc(name)
    _, start, end = sections[section]
    return "\n".join(lines[start:end])


# --------------------------------------------------------------------------
# parsers
# --------------------------------------------------------------------------
def parse_rc(expr: str) -> list[int]:
    out = []
    for term in expr.split(","):
        m = RC_TERM_RE.fullmatch(term.strip())
        if not m:
            raise Failure(f"bad rc expression {expr!r}")
        lo = int(m.group(1))
        hi = int(m.group(2)) if m.group(2) else lo
        step = int(m.group(3)) if m.group(3) else 1
        if hi < lo or lo < 0 or hi >= MAX_RC or step < 1:
            raise Failure(f"bad rc expression {expr!r}")
        out.extend(range(lo, hi + 1, step))
    return out


def parse_cg(expr: str) -> list[int]:
    out = []
    for term in expr.split(","):
        m = RC_TERM_RE.fullmatch(term.strip())
        if not m or m.group(3):
            raise Failure(f"bad cg expression {expr!r}")
        lo = int(m.group(1))
        hi = int(m.group(2)) if m.group(2) else lo
        if hi < lo or lo < 0 or hi >= MAX_CG:
            raise Failure(f"bad cg expression {expr!r}")
        out.extend(range(lo, hi + 1))
    return out


def read_tsv(path: Path, cols: list[str]) -> list[dict]:
    if not path.is_file():
        raise Failure(f"missing data file {path}")
    rows = []
    header = None
    for ln, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        fields = line.split("\t")
        if header is None:
            header = fields
            if header != cols:
                raise Failure(f"{path.name}: header {header} != expected {cols}")
            continue
        if len(fields) != len(cols):
            raise Failure(f"{path.name}:{ln}: {len(fields)} fields != {len(cols)}")
        rows.append(dict(zip(cols, fields)))
    if header is None:
        raise Failure(f"{path.name}: empty")
    return rows


def alias_docs():
    """Return (scalars{ha:name}, regs{(ha,cg,rc): name})."""
    scalars, regs = {}, {}
    for line in ALIASES.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        f = line.split()
        if f[0] == "scalar":
            scalars[int(f[2])] = f[1].removeprefix("cfx_")
        elif f[0] == "reg":
            name, ha, cg, base, cnt = f[1], int(f[2]), int(f[3]), int(f[4]), int(f[5])
            for i in range(cnt):
                nm = name if cnt == 1 else f"{name}[{i}]"
                regs[(ha, cg, base + i)] = nm
        elif f[0] == "array":
            name, ha, cg, base, cnt, stride = (
                f[1], int(f[2]), int(f[3]), int(f[4]), int(f[5]), int(f[6]))
            for i in range(cnt):
                regs[(ha, cg, base + i * stride)] = f"{name}[{i}]"
        else:
            raise Failure(f"{ALIASES.name}: unknown record {f[0]!r}")
    return scalars, regs


def machine_capabilities():
    """Parse contracts/machine.yaml profiles.<tiny|vast>.capabilities booleans."""
    caps = {}
    profile = None
    in_caps = False
    for line in DOCS["machine"].read_text(encoding="utf-8").splitlines():
        m = re.match(r"^  (tiny|vast|user):\s*$", line)
        if m:
            profile = m.group(1)
            in_caps = False
            continue
        if re.match(r"^    capabilities:\s*$", line):
            in_caps = True
            continue
        if in_caps:
            cm = re.match(r"^      ([a-z_]+):\s*(true|false)\s*$", line)
            if cm:
                caps[(profile, cm.group(1))] = (cm.group(2) == "true")
            elif line.strip() and not line.startswith("      "):
                in_caps = False
    return caps


def spec_cfx_table():
    """Parse DADAO-12 cfxha table into ({allocated ha: name}, [reserved ranges])."""
    allocated, reserved = {}, []
    text = section_text("DADAO-12", "1")
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or not re.fullmatch(r"[\d-]+", cells[0]):
            continue
        parts = [x for x in cells[0].split("-") if x]
        if not parts or len(parts) > 2:
            continue
        ids = [int(x) for x in parts]
        lo, hi = ids[0], ids[-1]
        name = cells[1].strip("`")
        if not (0 <= lo <= hi < 64) or hi - lo > 60:
            continue
        if name == "reserved":
            reserved.append((lo, hi))
        else:
            for ha in range(lo, hi + 1):
                allocated[ha] = name
    return allocated, reserved


def fmt_ids(ids) -> str:
    return "{" + ",".join(str(x) for x in sorted(ids)) + "}"


def enclosing_paren(text: str, idx: int) -> tuple[int, int] | None:
    """Span of the full-width parenthesis enclosing text[idx], if any."""
    depth = 0
    open_at = None
    for i in range(idx, -1, -1):
        ch = text[i]
        if ch == "）":
            depth += 1
        elif ch == "（":
            if depth == 0:
                open_at = i
                break
            depth -= 1
    if open_at is None:
        return None
    depth = 0
    for j in range(idx, len(text)):
        ch = text[j]
        if ch == "（":
            depth += 1
        elif ch == "）":
            if depth == 0:
                return open_at, j
            depth -= 1
    return None


def profile_range_region(docname: str) -> str:
    """The '测试机 cfx 实现范围（按 profile）' bullet and its sub-bullets."""
    lines = section_text(docname, "3").splitlines()
    for i, line in enumerate(lines):
        if PROFILE_HEADER in line and "按 profile" in line:
            region = [line]
            for nxt in lines[i + 1:]:
                if nxt.startswith("- "):
                    break
                region.append(nxt)
            return "\n".join(region)
    raise Failure(f"{docname} §3: no '{PROFILE_HEADER}（按 profile）' bullet")


def profile_impl_set(docname: str, segment: str, profile: str) -> set[int]:
    """Parsed implemented cfx ids of one profile bullet.

    Positive lists (实现/为 ...) are read; ids inside a negated parenthetical
    (不实现/未实现/不启用) are dropped, and a bare negation ends the list.
    """
    m = POS_RE.search(segment)
    if not m:
        raise Failure(f"{docname} §3 {profile}: no implementation clause")
    start = m.start()
    neg_spans = []
    stop_at = len(segment)
    for neg in NEG_RE.finditer(segment, start):
        span = enclosing_paren(segment, neg.start())
        if span is None:
            stop_at = neg.start()
            break
        neg_spans.append(span)
    ids = set()
    for tok in CFX_TOKEN_RE.finditer(segment, start, stop_at):
        if any(lo <= tok.start() <= hi for lo, hi in neg_spans):
            continue
        for part in tok.group(1).split("/"):
            body = re.sub(r"(?i)^cfx\s*", "", part.strip())
            if not body.isdigit():
                raise Failure(f"{docname} §3 {profile}: unparsable cfx token {tok.group(0)!r}")
            ids.add(int(body))
    if not ids:
        raise Failure(f"{docname} §3 {profile}: implementation set parsed empty")
    return ids


def parse_profile_ranges(docname: str) -> dict[str, set[int]]:
    region = profile_range_region(docname)
    starts = []
    for profile, marker in PROFILE_MARKERS.items():
        pos = region.find(marker)
        if pos < 0:
            raise Failure(f"{docname} §3: profile marker {marker!r} missing")
        starts.append((pos, profile))
    starts.sort()
    out = {}
    for k, (pos, profile) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(region)
        out[profile] = profile_impl_set(docname, region[pos:end], profile)
    return out


# --------------------------------------------------------------------------
# check driver
# --------------------------------------------------------------------------
class Report:
    def __init__(self):
        self.failures = []

    def check(self, name, fn):
        try:
            detail = fn()
            ok = True
        except Failure as exc:
            detail = str(exc)
            ok = False
        except Exception as exc:  # noqa: BLE001 - report, never crash silently
            detail = f"unexpected {type(exc).__name__}: {exc}"
            ok = False
        if ok:
            print(f"PASS {name}: {detail}")
            return True
        self.failures.append((name, detail))
        print(f"FAIL {name}: {detail}")
        return False


def main() -> int:
    rep = Report()
    global _APPLIC

    # ---- load everything up front (unreadable input => rc 2) --------------
    try:
        rows = read_tsv(MATRIX, MATRIX_COLS)
        applic = read_tsv(APPLIC, APPLIC_COLS)
        scalars, aliases = alias_docs()
        allocated, reserved_ranges = spec_cfx_table()
        _APPLIC = applic
    except Failure as exc:
        print(f"FAIL load: {exc}")
        return 2

    def matrix_fields():
        problems = []
        for i, row in enumerate(rows, 1):
            if not re.fullmatch(r"\d+", row["cfxha"]):
                problems.append(f"row{i}: bad cfxha {row['cfxha']!r}")
                continue
            ha = int(row["cfxha"])
            if scalars.get(ha) != row["cfx"]:
                problems.append(f"row{i}: cfx {row['cfx']!r} != alias scalar {scalars.get(ha)!r}")
            if not row["reset"]:
                problems.append(f"row{i}: empty reset")
            for key in ("cg", "rc"):
                try:
                    (parse_cg if key == "cg" else parse_rc)(row[key])
                except Failure as exc:
                    problems.append(f"row{i}: {exc}")
            if row["access"] not in ACCESS:
                problems.append(f"row{i}: access {row['access']!r}")
            if not row["class"]:
                problems.append(f"row{i}: empty class")
            if row["arch"] not in ARCH:
                problems.append(f"row{i}: arch {row['arch']!r}")
            for p in PLATFORMS:
                if row[p] not in STATUS:
                    problems.append(f"row{i}: {p} status {row[p]!r}")
            if not row["source"] or not row["anchor"]:
                problems.append(f"row{i}: empty source/anchor")
            if row["regname"] == "":
                problems.append(f"row{i}: empty regname (use '—')")
        if problems:
            raise Failure(f"{len(problems)} problem(s); first: {problems[:3]}")
        return f"{len(rows)} rows; cfx set {sorted({int(r['cfxha']) for r in rows})}"

    def applicability():
        problems = []
        seen = []
        for i, a in enumerate(applic, 1):
            ids = [int(x) for x in a["cfxha"].split("-")] if "-" in a["cfxha"] else \
                  [int(a["cfxha"])]
            if len(ids) > 2:
                problems.append(f"row{i}: bad cfxha {a['cfxha']!r}")
                continue
            lo, hi = ids[0], ids[-1]
            want_effect = "ILLI" if a["cfx"] == "reserved" else "CFXREG"
            if a["effect"] != want_effect:
                problems.append(f"row{i}: effect {a['effect']!r} != {want_effect!r}")
            for ha in range(lo, hi + 1):
                seen.append(ha)
            for p in PLATFORMS:
                if a[p] not in STATUS:
                    problems.append(f"row{i}: {p} status {a[p]!r}")
                elif a[p] != "implemented":
                    err = basis_error(a["basis_" + p])
                    if err:
                        problems.append(f"row{i}: {p}={a[p]} basis: {err}")
        if sorted(seen) != list(range(64)):
            missing = sorted(set(range(64)) - set(seen))
            dup = sorted({x for x in seen if seen.count(x) > 1})
            problems.append(f"applicability does not cover 0-63 once (missing {missing}, dup {dup})")
        # reserved ranges must equal the DADAO-12 table
        got_reserved = {a["cfxha"] for a in applic if a["cfx"] == "reserved"}
        want_reserved = {f"{lo}-{hi}" for lo, hi in reserved_ranges}
        if got_reserved != want_reserved:
            problems.append(f"reserved cfxha ranges {sorted(got_reserved)} != spec {sorted(want_reserved)}")
        alloc_rows = {a["cfx"]: a for a in applic if a["cfx"] != "reserved"}
        if set(alloc_rows) != set(scalars.values()):
            problems.append(f"allocated cfx names {sorted(alloc_rows)} != aliases {sorted(set(scalars.values()))}")
        want_alloc = {f"{ha}": name for ha, name in allocated.items()}
        got_alloc = {a["cfxha"]: a["cfx"] for a in applic if a["cfx"] != "reserved"}
        if got_alloc != want_alloc:
            problems.append(f"allocated cfxha map {sorted(got_alloc.items())} != "
                            f"DADAO-12 §1 {sorted(want_alloc.items())}")
        if problems:
            raise Failure(f"{len(problems)} problem(s); first: {problems[:3]}")
        return (f"{len(applic)} cfx rows; reserved ranges "
                f"{sorted(want_reserved)}; allocated {len(alloc_rows)}")

    def profile_ranges():
        derived = {name: parse_profile_ranges(name)
                   for name in ("Kaiwu", "contract-see")}
        matrix = {p: set() for p in ("tiny", "vast")}
        for a in applic:
            ids = [int(x) for x in a["cfxha"].split("-")] if "-" in a["cfxha"] else \
                  [int(a["cfxha"])]
            for p in matrix:
                if a[p] == "implemented":
                    matrix[p].update(range(ids[0], ids[-1] + 1))
        # Kaiwu §3 and contract-see §3 are both normative statements of the
        # test-machine scope.  Compare each document on its own: a union would
        # hide one document lagging while the other covers the cfx (reviewer F1
        # on m23-infra-002).
        problems = []
        labels = {"Kaiwu": "kaiwu", "contract-see": "contract"}
        for name in ("Kaiwu", "contract-see"):
            for prof, key in (("Tiny", "tiny"), ("Vast", "vast")):
                got, want = derived[name][prof], matrix[key]
                if got != want:
                    problems.append(
                        f"{labels[name]}-{key}: §3 {fmt_ids(got)} != "
                        f"applicability {fmt_ids(want)} "
                        f"(missing {fmt_ids(want - got)}, extra {fmt_ids(got - want)})")
        if problems:
            raise Failure(f"{len(problems)} problem(s): " + " | ".join(problems[:4]))
        return (f"kaiwu tiny={fmt_ids(derived['Kaiwu']['Tiny'])} "
                f"vast={fmt_ids(derived['Kaiwu']['Vast'])}; contract tiny="
                f"{fmt_ids(derived['contract-see']['Tiny'])} vast="
                f"{fmt_ids(derived['contract-see']['Vast'])}; applicability tiny="
                f"{fmt_ids(matrix['tiny'])} vast={fmt_ids(matrix['vast'])}")

    def partition():
        problems = []
        coverage = {}
        for r in rows:
            ha = int(r["cfxha"])
            cells = coverage.setdefault(ha, {})
            names = expand_names(r)
            for cg in parse_cg(r["cg"]):
                for rc in parse_rc(r["rc"]):
                    key = (cg, rc)
                    if key in cells:
                        problems.append(f"cfx{ha} cg{cg} rc{rc} claimed twice "
                                        f"({cells[key]!r} / {r['regname']!r})")
                    cells[key] = r["regname"]
            if len(names) != len(parse_cg(r["cg"])) * len(parse_rc(r["rc"])):
                problems.append(f"cfx{ha} {r['regname']} name count mismatch")
        for ha in scalars:
            cells = coverage.get(ha, {})
            missing = [(cg, rc) for cg in range(MAX_CG) for rc in range(MAX_RC)
                       if (cg, rc) not in cells]
            if missing:
                problems.append(f"cfx{ha}: {len(missing)} uncovered cell(s); "
                                f"first cg{missing[0][0]} rc{missing[0][1]}")
        if problems:
            raise Failure(f"{len(problems)} problem(s); first: {problems[:3]}")
        total = sum(len(v) for v in coverage.values())
        want = len(scalars) * MAX_CG * MAX_RC
        if total != want:
            raise Failure(f"covered {total} cells != {want}")
        return f"{total} cells = {len(scalars)} cfx x 64 cg x 64 rc, each owned once"

    def alias_bijection():
        problems = []
        matrix_regs = {}
        for r in rows:
            if r["arch"] != "implemented":
                continue
            ha = int(r["cfxha"])
            names = expand_names(r)
            if r["regname"] == "—" or r["class"] == "scratch":
                # spec-defined but deliberately unaliased: cfx_ptw cg8 rc4 (no
                # regname) and cg7 scratch (DADAO-12 : 无符号别名)
                continue
            pairs = [(cg, rc) for cg in parse_cg(r["cg"]) for rc in parse_rc(r["rc"])]
            if len(names) != len(pairs):
                problems.append(f"cfx{ha} {r['regname']}: {len(names)} names != {len(pairs)} cells")
                continue
            for (cg, rc), nm in zip(pairs, names):
                key = (ha, cg, rc)
                if key in matrix_regs:
                    problems.append(f"{key} duplicated in matrix")
                matrix_regs[key] = nm
        missing = sorted(set(aliases) - set(matrix_regs))
        extra = sorted(set(matrix_regs) - set(aliases))
        mismatch = sorted(k for k in set(aliases) & set(matrix_regs)
                          if aliases[k] != matrix_regs[k])
        if missing:
            problems.append(f"{len(missing)} alias register(s) absent from matrix; "
                            f"first {aliases[missing[0]]} at {missing[0]}")
        if extra:
            problems.append(f"{len(extra)} implemented row(s) not in aliases; "
                            f"first {matrix_regs[extra[0]]} at {extra[0]}")
        if mismatch:
            problems.append(f"{len(mismatch)} name mismatch(es); first {mismatch[0]}: "
                            f"{aliases[mismatch[0]]} != {matrix_regs[mismatch[0]]}")
        if problems:
            raise Failure(f"{len(problems)} problem(s); first: {problems[:3]}")
        return f"{len(aliases)} spec registers matched 1:1"

    def reserved_semantics():
        bad = [r for r in rows
               if (r["class"] == "reserved") != (r["arch"] == "reserved")
               or (r["arch"] == "reserved") != (r["access"] == "CFXREG")]
        if bad:
            r = bad[0]
            raise Failure(f"{len(bad)} reserved row(s) inconsistent; first "
                          f"cfx{r['cfxha']} cg{r['cg']} rc{r['rc']}")
        aliased = 0
        for r in rows:
            if r["arch"] != "reserved":
                continue
            for cg in parse_cg(r["cg"]):
                for rc in parse_rc(r["rc"]):
                    if (int(r["cfxha"]), cg, rc) in aliases:
                        aliased += 1
        if aliased:
            raise Failure(f"{aliased} reserved cell(s) carry a spec alias")
        for r in rows:
            if r["arch"] == "reserved" and any(r[p] == "implemented" for p in PLATFORMS):
                raise Failure(f"reserved row cfx{r['cfxha']} cg{r['cg']} rc{r['rc']} "
                              f"marked implemented on a platform")
        n = sum(1 for r in rows if r["arch"] == "reserved")
        return f"{n} reserved rows, all access=CFXREG, none implemented/aliased"

    def scratch_window():
        """cg7 is N-dependent: assert the matrix is exactly the default N=2 view.

        scratch_regs_num (cg7 rc6) = N in 2..16, window = rc 64-N..63.  At reset
        N = 2, so rc62/rc63 are scratch and rc48-61 are unallocated (CFXREG).
        A larger N legally turns part of rc48-61 into scratch; the matrix must
        not be read as N-independent, and this check freezes the N=2 view.
        """
        problems = []
        for ha in sorted(scalars):
            cells = {}
            for r in rows:
                if int(r["cfxha"]) != ha:
                    continue
                if 7 not in parse_cg(r["cg"]):
                    continue
                for rc in parse_rc(r["rc"]):
                    cells[rc] = r
            missing = [rc for rc in range(MAX_RC) if rc not in cells]
            if missing:
                problems.append(f"cfx{ha}: cg7 rc{missing[0]} not covered")
                continue
            cfg = cells[6]
            if cfg["regname"] != f"cfx_{scalars[ha]}_scratch_regs_num":
                problems.append(f"cfx{ha} cg7 rc6 is {cfg['regname']!r}")
            if cfg["reset"] != "2":
                problems.append(f"cfx{ha} cg7 rc6 reset={cfg['reset']!r} != default 2")
            if cfg["arch"] != "implemented":
                problems.append(f"cfx{ha} cg7 rc6 arch={cfg['arch']!r}")
            for rc in range(7, 48):
                if cells[rc]["class"] != "reserved":
                    problems.append(f"cfx{ha} cg7 rc{rc} class="
                                    f"{cells[rc]['class']!r} != reserved")
            for rc in range(48, 62):
                if cells[rc]["class"] != "reserved" or cells[rc]["arch"] != "reserved":
                    problems.append(f"cfx{ha} cg7 rc{rc} must be reserved at N=2")
            for rc in (62, 63):
                if cells[rc]["class"] != "scratch" or cells[rc]["arch"] != "implemented":
                    problems.append(f"cfx{ha} cg7 rc{rc} must be scratch at N=2")
            if cells[62]["rc"] != "62-63" or cells[62]["regname"] != cells[63]["regname"]:
                problems.append(f"cfx{ha}: scratch row must group rc62-63")
        if problems:
            raise Failure(f"{len(problems)} problem(s); first: {problems[:3]}")
        return (f"cg7 window frozen at default N=2 for {len(scalars)} cfx "
                f"(rc62-63 scratch, rc48-61 reserved); N=2..16 moves the boundary")

    def derived_status(ha: int, arch: str) -> dict:
        a = [x for x in applic if covers(int(x["cfxha"].split("-")[0]),
                                         int(x["cfxha"].split("-")[-1]), ha)][0]
        out = {}
        for p in PLATFORMS:
            if a[p] == "implemented":
                out[p] = "implemented" if arch == "implemented" else "reserved"
            else:
                out[p] = "not-applicable"
        return out

    def platform_derive():
        problems = []
        exceptions = 0
        for r in rows:
            want = derived_status(int(r["cfxha"]), r["arch"])
            for p in PLATFORMS:
                if r[p] == want[p]:
                    continue
                # documented platform-specific unimplemented register:
                # derived implemented -> row reserved, with a resolvable basis
                if (want[p] == "implemented" and r[p] == "reserved"
                        and has_basis(r["basis"]) and basis_error(r["basis"]) is None):
                    exceptions += 1
                    continue
                problems.append(f"cfx{r['cfxha']} cg{r['cg']} rc{r['rc']} {p}: "
                                f"{r[p]} != derived {want[p]}")
        if problems:
            raise Failure(f"{len(problems)} problem(s); first: {problems[:3]}")
        return f"{len(rows)} rows match applicability ({exceptions} documented exception(s))"

    def consistency():
        problems = []
        documented_nowhere = 0
        for r in rows:
            if r["arch"] != "implemented":
                continue
            impl = [p for p in PLATFORMS if r[p] == "implemented"]
            if not impl:
                # A spec-defined register may be deliberately implemented on no
                # platform (user ruling 2026-11-29: Vast does not implement
                # cfx1 jmon).  Accept it only when every platform's
                # non-implementation carries an explicit resolvable basis.
                a = applicability_row(int(r["cfxha"]))
                missing = [p for p in PLATFORMS
                           if not (has_basis(a["basis_" + p])
                                   and basis_error(a["basis_" + p]) is None)]
                if missing:
                    problems.append(f"cfx{r['cfxha']} cg{r['cg']} rc{r['rc']} "
                                    f"implemented nowhere without basis for {missing}")
                else:
                    documented_nowhere += 1
                continue
            a = applicability_row(int(r["cfxha"]))
            for p in PLATFORMS:
                if p in impl:
                    continue
                ok = has_basis(a["basis_" + p]) and basis_error(a["basis_" + p]) is None
                if not ok and has_basis(r["basis"]):
                    ok = basis_error(r["basis"]) is None
                if not ok:
                    problems.append(f"cfx{r['cfxha']} cg{r['cg']} rc{r['rc']}: "
                                    f"{p}={r[p]} without explicit basis")
        if problems:
            raise Failure(f"{len(problems)} problem(s); first: {problems[:3]}")
        return (f"no platform silently diverges from an implemented peer "
                f"({documented_nowhere} row(s) documented as implemented on no platform)")

    def sources():
        problems = []
        checked = 0
        for r in rows:
            res = resolve_source(r["source"])
            if isinstance(res, str):
                problems.append(f"cfx{r['cfxha']} {r['regname']}: {res}")
                continue
            name, section = res
            text = section_text(name, section)
            if r["anchor"] not in text:
                problems.append(f"cfx{r['cfxha']} cg{r['cg']} rc{r['rc']}: anchor "
                                f"{r['anchor']!r} not in {name} §{section}")
            elif r["arch"] == "reserved" and not any(
                    kw in text for kw in ("保留", "未定义", "reserved")):
                problems.append(f"cfx{r['cfxha']} cg{r['cg']} rc{r['rc']}: reserved row "
                                f"cites {name} §{section} without a reserved/undefined statement")
            checked += 1
        if problems:
            raise Failure(f"{len(problems)} problem(s); first: {problems[:3]}")
        return f"{checked} row citations resolved to section + anchor"

    def machine_caps():
        caps = machine_capabilities()
        # cfx5/cache is intentionally not mapped: machine.yaml still says
        # vast.cache=false while Kaiwu + contract-see say Vast implements
        # cfx5 (stale capability bit, tracked in the task's 待裁定).
        mapping = {"umon": 0, "smon": 2, "hmon": 3, "ptw": 4}
        problems = []
        for profile in ("tiny", "vast"):
            for cap, ha in mapping.items():
                key = (profile, cap)
                if key not in caps:
                    problems.append(f"machine.yaml missing {profile}.capabilities.{cap}")
                    continue
                a = applicability_row(ha)
                status = a[profile]
                if caps[key] and status != "implemented":
                    problems.append(f"machine.yaml {profile}.{cap}=true but cfx{ha} {profile}={status}")
                if not caps[key] and status == "implemented":
                    problems.append(f"machine.yaml {profile}.{cap}=false but cfx{ha} {profile}=implemented")
        if problems:
            raise Failure(f"{len(problems)} problem(s); first: {problems[:3]}")
        return f"{len(mapping)} capability bits agree with applicability (tiny/vast)"

    rep.check("machine-caps", machine_caps)
    rep.check("matrix-fields", matrix_fields)
    rep.check("applicability", applicability)
    rep.check("profile-ranges", profile_ranges)
    rep.check("partition", partition)
    rep.check("alias-bijection", alias_bijection)
    rep.check("reserved", reserved_semantics)
    rep.check("scratch-window", scratch_window)
    rep.check("platform-derive", platform_derive)
    rep.check("consistency", consistency)
    rep.check("sources", sources)

    # ---- live counts (derived, never hard-coded) -------------------------
    per_cfx = {}
    for r in rows:
        per_cfx.setdefault(int(r["cfxha"]), {p: 0 for p in PLATFORMS})
        for p in PLATFORMS:
            if r[p] == "implemented":
                per_cfx[int(r["cfxha"])][p] += 1
    print("INFO matrix rows (live):", len(rows))
    print("INFO platform implemented-row totals (live):",
          {p: sum(v[p] for v in per_cfx.values()) for p in PLATFORMS})
    for ha in sorted(per_cfx):
        print(f"INFO cfx{ha:02d} {scalars[ha]}: "
              + ", ".join(f"{p}={per_cfx[ha][p]}" for p in PLATFORMS))

    if rep.failures:
        print(f"FAILED {len(rep.failures)} check(s)")
        return 1
    print("PASS all checks")
    return 0


def covers(lo: int, hi: int, ha: int) -> bool:
    return lo <= ha <= hi


def applicability_row(ha: int) -> dict:
    for a in _APPLIC:
        ids = [int(x) for x in a["cfxha"].split("-")] if "-" in a["cfxha"] else \
              [int(a["cfxha"])]
        if len(ids) == 1:
            if ids[0] == ha:
                return a
        elif ids[0] <= ha <= ids[-1]:
            return a
    raise Failure(f"cfx{ha} absent from applicability")


def expand_names(row: dict) -> list[str]:
    """Per-cell register names for one row (arrays use the [i] index order)."""
    n = len(parse_cg(row["cg"])) * len(parse_rc(row["rc"]))
    name = row["regname"]
    if name == "—":
        return ["—"] * n
    if "[i]" in name:
        base = name.replace("[i]", "")
        return [f"{base}[{i}]" for i in range(n)]
    return [name] * n


_APPLIC: list[dict] = []


if __name__ == "__main__":
    try:
        rows = read_tsv(MATRIX, MATRIX_COLS)
        _APPLIC = read_tsv(APPLIC, APPLIC_COLS)
    except Failure as exc:
        print(f"FAIL load: {exc}")
        sys.exit(2)
    except (OSError, ValueError) as exc:
        print(f"FAIL load: {exc}")
        sys.exit(2)
    sys.exit(main())
