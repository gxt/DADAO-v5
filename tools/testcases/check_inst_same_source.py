#!/usr/bin/env python3
r"""check_inst_same_source.py — inst 用例「同源寄存器」覆盖检测器（m20-testcases-073/077）。

只做**检测与清单**：统计 `tests/inst/**/*.S` 里「两个（或以上）源寄存器」的指令
是否至少有一条「两源为同一寄存器且数值参数相同」的用例。本工具不改任何 `.S`。

缺口按**三类判据**分类（`criterion_of`），供 `--check-reg` / `--report` 分别消费：
  - `reg`  ：同一 bank 的两个寄存器源——同源 = 寄存器名 + 数值实参都相同；**唯一**由
             L1 `check-inst-same-source` 阻断的类别；
  - `imm`  ：寄存器位其实是立即数值（`DIVREM_REL` 固定装 rd10/rd11）——永不计同源，
             只列清单、不阻断（避免 a==b 报假阳性）；
  - `note` ：跨 bank 双源（`BBD` rb/rd、`FPSCLB` rf/rd）——同一寄存器不可能，只列清单、
             不阻断（是否改用「同寄存器号」口径留待后续裁定）。
`--check-reg`（L1 用法）只在 `reg` 缺口 >0 时 rc=1；`imm`/`note` 只打印计数。
`--check` 保留旧语义（任一缺口 ⇒ rc=1），供人工全量盘查。

口径
====
1. 宏定义从 `tests/inst/**/*.inc` 与 `tests/inst/**/*.S` 的 `.macro` 行解析；
   参数名取自定义行（`=默认值` / `:vararg` 剥掉）。**未登记的宏定义一律
   fail-closed 报错**：每个名字必须落在 `SOURCE_MACROS`、`EXEMPT_MACROS` 或
   任务书显式豁免的家族（`TEST_FAULT_*` / `__CHECK_*` / `__SET_*`）里。
2. `SOURCE_MACROS` 显式声明每个源宏的「源」参数名对与判据类型，参数位置从**实际定义**
   解析（不写死列号）：
   - `kind="reg"`：两个源都是寄存器参数；同源 = 两源的寄存器实参相同 **且** 数值实参
     相同（对应宏体里 `.ifnc \d, \c` 跳过重复装载的语义；同寄存器但数值不同 = 用例
     不自洽，不算同源）。
   - `kind="imm"`：`(None, 数值参数)`，宏体把该数值装进**固定寄存器**
     （`TEST_AR_DIVREM_REL` 的 `a`/`b` 装进 rd10/rd11）⇒ **永不计同源**，只作为
     `imm` 类缺口列出（避免 a==b 报假阳性）。
   - 跨 bank 宏（`TEST_AR_BBD` rb/rd、`TEST_FPSCLB` rf/rd）带 `note`：同一寄存器
     不可能，缺口按 `note` 分类，不混入 `reg` 缺口。
3. 扫描 `.S` 正文（跳过 `.macro`..`.endm` 宏体，与 `check_inst_macro_scope` 同口径），
   剥 `@@` 注释、按 `;` 分语句（Toolchain-01：`;` 是语句分隔符）。点号 = 调用的
   第 1 个实参。只要出现**任一源对**同源，该 `(file, macro)` 记 `both_same=1`，
   并收集命中的点号。
4. 缺口 = 某 `(file, macro)` 有调用但 `both_same=0`（含 `reg`/`imm`/`note` 三类）。
   `--check` 任一缺口 rc=1；`--check-reg` 仅 `reg` 缺口 rc=1（`imm`/`note` 只打印计数、
   不阻断）。分类只做机械搬运，不改变 `--report`/`--tsv` 的计数。
5. `--report` 打印按册/按宏汇总（按宏表带「判据」列）并追加
   「缺口按判据：reg N / imm M / note K」；`--tsv PATH` 写
   `file<TAB>macro<TAB>both_same<TAB>points`（首行表头，仍四列）。

已知限制（详见任务书「新发现/坑」）
==================================
- `TEST_AR_BBD` / `TEST_FPSCLB` 的两源分属不同 bank（rb/rd、rf/rd），按「同一寄存器
  （全名相同）」永远不可能同源；缺口归类为 `note`（不混入 `reg`），交后续任务决定是否
  改用「同寄存器号」口径或豁免。
- `TEST_AR_DIVREM_REL` 的 `a`/`b` 是立即数值（宏内固定 rd10/rd11），归类为 `imm`；
  即使两值相同也不计同源，只作为 `imm` 类缺口列出。
- 任务书的 `TEST_AR_CS1` / `TEST_AR_CS2` 是笔误，实际宏名为 `TEST_CS1` / `TEST_CS2`
  （已按实际名登记，并含 `TEST_CS1_RF`）。
- 只登记「指令操作数直接取自宏参数」的双源宏；`TEST_FPENC*` / `TEST_FPCMP_ENC` /
  `TEST_FPSGN_ENC` / `TEST_FPSCLB_ENC` / `TEST_FPCLS*` 等编码字/块分类宏的源寄存器
  由编码字或固定块决定，不在本检测口径内（显式豁免）。

用法
====
    python3 tools/testcases/check_inst_same_source.py --report [--tsv out.tsv]
    python3 tools/testcases/check_inst_same_source.py --check
    python3 tools/testcases/check_inst_same_source.py --check-reg   # L1
    python3 tools/testcases/check_inst_same_source.py --selfcheck
    python3 tools/testcases/check_inst_same_source.py --root DIR --report
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INST_REL = "tests/inst"
# 自测临时树：只允许 `/tmp/opencode/<任务ID>/`（全局规则）
SELFCHECK_TMP = Path(tempfile.gettempdir()) / "opencode" / "m20-testcases-073"

MACRO_DEF_RE = re.compile(r"^\s*\.macro\s+(\w+)\s*(.*)$")
MACRO_END_RE = re.compile(r"^\s*\.endm\b")
CALL_RE = re.compile(r"^([A-Za-z_]\w*)\b(.*)$")

# ---------------------------------------------------------------------------
# 登记表：源宏（本任务口径）
# 每项 = {"kind": "reg"|"imm", "sources": [(寄存器参数名, 数值参数名), ...],
#         "note": 可选说明}
#   reg  = 两个源都是寄存器参数（同 bank；同源 = 寄存器名 + 数值实参都相同）
#   imm  = 寄存器位为 None（源位其实是立即数值，宏内装进固定寄存器）⇒ **永不计同源**，
#          只作为 imm 类缺口列出（避免 a==b 时报假阳性）
#   note = 跨 bank 的寄存器双源（rb/rd、rf/rd）⇒ 同一寄存器不可能；缺口按 note 分类
# ---------------------------------------------------------------------------
SOURCE_MACROS: dict[str, dict] = {
    # 任务书明确登记
    "TEST_AR_ORRR": {"kind": "reg", "sources": [("c", "cval"), ("d", "dval")]},
    "TEST_AR_BBD": {"kind": "reg", "note": "跨 bank（rb/rd），同一寄存器不可能",
                    "sources": [("c", "cval"), ("d", "dval")]},
    "TEST_AR_DBB": {"kind": "reg", "sources": [("c", "cval"), ("d", "dval")]},
    "TEST_AR_DUAL": {"kind": "reg", "sources": [("c", "cval"), ("d", "dval")]},
    "TEST_AR_DIVREM_REL": {"kind": "imm", "sources": [(None, "a"), (None, "b")]},
    # 任务书写 TEST_AR_CS1/CS2，实际宏名是 TEST_CS1/CS2；CS1_RF 同型（rf + 偏移）
    "TEST_CS1": {"kind": "reg", "sources": [("tc", "tcval"), ("td", "tdval")]},
    "TEST_CS1_RF": {"kind": "reg", "sources": [("tc", "tcoff"), ("td", "tdoff")]},
    "TEST_CS2": {"kind": "reg", "sources": [("a", "aval"), ("b", "bval")]},
    "TEST_BR2": {"kind": "reg", "sources": [("a", "aval"), ("b", "bval")]},
    "TEST_FP3": {"kind": "reg", "sources": [("a", "aval"), ("b", "bval")]},
    "TEST_FP4": {"kind": "reg", "sources": [("a", "aval"), ("b", "bval"),
                                            ("c", "cval")]},
    # 任务书「至少包括」：扫描时发现的其它「指令操作数直接取自宏参数」的双源宏
    "TEST_FPCMP": {"kind": "reg", "sources": [("a", "aval"), ("b", "bval")]},
    "TEST_FPSGN": {"kind": "reg", "sources": [("src", "sval"), ("d", "dval")]},
    "TEST_FPSCLB": {"kind": "reg", "note": "跨 bank（rf/rd），同一寄存器不可能",
                    "sources": [("src", "sval"), ("ereg", "eval")]},
}


def criterion_of(name: str) -> str:
    """缺口分类：imm（值源）/ note（跨 bank）/ reg（普通同 bank 双源）。"""
    entry = SOURCE_MACROS[name]
    if entry["kind"] == "imm":
        return "imm"
    return "note" if entry.get("note") else "reg"


def reg_gap_rc(res: dict) -> int:
    """`--check-reg` 判定：仅 `kind=reg` 缺口 >0 ⇒ rc=1；imm/note 只计数、不阻断。"""
    return 1 if res["stats"]["gap_by_criterion"]["reg"] > 0 else 0


def _names(reason: str, names: str) -> dict[str, str]:
    return {n: reason for n in names.split()}


# ---------------------------------------------------------------------------
# 显式豁免（每个非源宏都要有登记；家族豁免见 is_exempt_family）
# ---------------------------------------------------------------------------
_EXEMPT_GROUPS = [
    ("单源/单寄存器宏（无两个源寄存器）",
     "TEST_AR_ORRI TEST_AR_CMPI TEST_MOV1 TEST_MOV_RF0 TEST_BR1 TEST_BR1_RB "
     "TEST_AR_SI TEST_AR_RB_SI "
     "TEST_WI_RD TEST_WI_RB TEST_WI_RD_MEM TEST_WI_RB_MEM TEST_WI_RF "
     "TEST_WI_RF_MEM TEST_WI_RF0_NOOP TEST_WI_RF0_WRITE "
     "TEST_FPRND TEST_FPRND_ENC TEST_FPROOT "
     "TEST_FPCVT_F2I TEST_FPCVT_I2F TEST_FPCVT_F2F "
     "TEST_FPCVT_ENC_RD TEST_FPCVT_ENC_RF TEST_FPCVT_ENC_F2F "
     "TEST_FPCLS1 TEST_FPCLS1_IDX TEST_FPCLS_RF0"),
    ("编码字例（`.dd.t32`，源寄存器由编码字固定）",
     "TEST_FPENC TEST_FPENC4 TEST_FPENC_ROOT TEST_FPCMP_ENC TEST_FPSGN_ENC "
     "TEST_FPSCLB_ENC TEST_FPCLS_ENC1"),
    ("块分类多值宏（多个独立测试值，非同一指令双源）",
     "TEST_FPCLS2 TEST_FPCLS3 TEST_FPCLS4 TEST_FPCLS_TOP4"),
    ("访存宏（基址/数据角色不同，非同源双操作数）",
     "TEST_LD TEST_LD_RA TEST_LD_RB TEST_LD_RF TEST_LD_RF_LO32 TEST_LD_RF_FULL "
     "TEST_ST TEST_ST_RF TEST_ST_RA TEST_ST_RB TEST_LDM TEST_STM TEST_LDM_RF_FULL2"),
    ("内部辅助/准备/检查宏（非用例双源宏）",
     "__EXIT __REC __TEST_BEGIN __TEST_END __TEST_SECTIONS "
     "__FAULT_GUARD __FAULT_BODY_BEGIN __FAULT_BODY_END __FAULT_LOAD_SRC "
     "__VERIFY_RD __VERIFY_MEM __VERIFY_EQ_RD __VERIFY_RB_MSTORE __VERIFY_MEM_RF "
     "__FP_ENV __FP_CHECK __FP_CHK64 __FP_RD1 __FP_RD2 __FP_RD3 __FP_CHECK_RD "
     "__LAND_IP __PREP_LAND_JUMP __PREP_MEM2 __PREP_LI_ADDR __PREP_ST_ADDR "
     "__PREP_ST_VERIFY __PRE_LDM __DMP_STM "
     "__PT_ST_INIT __PT_LRSC_PREP __PT_LRSC_LD __PT_LRSC_LD2 __PT_LRSC_LD2L "
     "__PT_LRSC_CLEAR __PT_SC_ENC __PT_SC_LD __PT_SC_NORESV __PT_SC_LOADED "
     "__PT_SC_LD2 __PT_SC_LD2_FAIL __PT_SC_LD2L __PT_SC_2SC __PT_SC_2SC_SELF "
     "__PT_SC_STORE_PREP __PT_SC_EXC_ENTRY __PT_SC_LR_WIDTH "
     "__PT_SET_RB_RD __PT_SET_RB_RB __PT_SET_RB_RD0 "
     "__REC_FRAME __PREP_ESC __PACK_CAUSE __TRAP_CHKINFO SEMI_CALL"),
]
EXEMPT_MACROS: dict[str, str] = {}
for _reason, _names_ in _EXEMPT_GROUPS:
    EXEMPT_MACROS.update(_names(_reason, _names_))

_EXEMPT_FAMILIES = (
    ("TEST_FAULT_", "故障例宏（任务书显式豁免）"),
    ("__CHECK_", "只读/断言宏（任务书显式豁免）"),
    ("__SET_", "装载宏（任务书显式豁免）"),
)


def is_exempt_family(name: str) -> str | None:
    # `TEST_FAULT`（基名）与其 `TEST_FAULT_*` 变体同属故障例家族
    if name == "TEST_FAULT":
        return _EXEMPT_FAMILIES[0][1]
    for prefix, reason in _EXEMPT_FAMILIES:
        if name.startswith(prefix):
            return reason
    return None


def registry_reason(name: str) -> str | None:
    if name in SOURCE_MACROS:
        return "source"
    if name in EXEMPT_MACROS:
        return EXEMPT_MACROS[name]
    return is_exempt_family(name)


# ---------------------------------------------------------------------------
# 解析
# ---------------------------------------------------------------------------
def strip_comment(line: str) -> str:
    """去掉 `@@` 行注释（本仓库汇编注释语法；`;` 是语句分隔符，不剥）。"""
    i = line.find("@@")
    return line if i < 0 else line[:i]


def parse_params(text: str) -> list[str]:
    """`.macro` 右侧参数表 -> 参数名列表（去 `=默认值` / `:vararg`）。"""
    if not text.strip():
        return []
    out = []
    for raw in text.split(","):
        p = raw.strip()
        if not p:
            continue
        p = p.split("=", 1)[0]
        p = p.split(":", 1)[0]
        out.append(p.strip())
    return out


def collect_macro_defs(root: Path) -> tuple[dict[str, list[str]], list[str]]:
    """所有 `.inc`/`.S` 的宏定义：宏名 -> 参数名列表；另返回重复定义名。"""
    defs: dict[str, list[str]] = {}
    dup: list[str] = []
    base = root / INST_REL
    paths = sorted(base.rglob("*.inc")) + sorted(base.rglob("*.S"))
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            m = MACRO_DEF_RE.match(strip_comment(line))
            if not m:
                continue
            name = m.group(1)
            if name in defs:
                dup.append(name)
            defs[name] = parse_params(m.group(2))
    return defs, dup


def split_statements(line: str) -> list[str]:
    """按顶层 `;` 切语句（尊重 `{}`/`[]`/`()` 嵌套）。"""
    out, buf, depth = [], [], 0
    for ch in line:
        if ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
        if ch == ";" and depth == 0:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return [s for s in (x.strip() for x in out) if s]


def split_args(rest: str) -> list[str]:
    """逗号切参数（尊重 `{}`/`[]`/`()` 嵌套）；空 rest -> []。"""
    if not rest.strip():
        return []
    out, buf, depth = [], [], 0
    for ch in rest:
        if ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf).strip())
    return out


def code_lines(text: str):
    """`.S` 正文行（跳过 `.macro`..`.endm` 宏体；`@@` 注释已剥）。"""
    depth = 0
    for raw in text.splitlines():
        s = strip_comment(raw)
        if MACRO_DEF_RE.match(s):
            depth += 1
            continue
        if MACRO_END_RE.match(s):
            depth = max(0, depth - 1)
            continue
        if depth:
            continue
        yield s


# ---------------------------------------------------------------------------
# 分析
# ---------------------------------------------------------------------------
def validate_registry(defs: dict[str, list[str]]) -> list[str]:
    """校验登记表：未登记宏 fail-closed + 源宏参数名必须存在于定义。"""
    errs: list[str] = []
    for name in sorted(defs):
        if registry_reason(name) is None:
            errs.append(f"未登记宏 `{name}`（fail-closed：请在 SOURCE_MACROS 或 "
                        "EXEMPT_MACROS 显式登记，或按任务书家族豁免）")
    for name, entry in SOURCE_MACROS.items():
        params = defs.get(name)
        if params is None:
            continue  # 登记但当前树未定义（如任务书笔误名），不报错
        for reg, val in entry["sources"]:
            for p in (reg, val):
                if p is not None and p not in params:
                    errs.append(f"源宏 `{name}` 的定义参数表 {params} 缺少登记的 "
                                f"参数 `{p}`（签名漂移，需同步登记表）")
    return errs


def call_sources(args: list[str], params: list[str],
                 specs: list[tuple[str | None, str | None]]) -> list[tuple]:
    """把一次调用的源参数解析成可比较的元组 (寄存器实参, 数值实参)。"""
    vals = []
    for reg, val in specs:
        r = args[params.index(reg)] if reg is not None else None
        v = args[params.index(val)] if val is not None else None
        vals.append((r, v))
    return vals


def analyze(root: Path) -> dict:
    """返回 rows（每 file/macro 一行）、gaps、errors、stats。"""
    defs, dup = collect_macro_defs(root)
    errors = [f"宏 `{n}` 重复定义" for n in sorted(set(dup))]
    errors.extend(validate_registry(defs))
    if errors:
        return {"rows": [], "gaps": [], "errors": errors, "stats": {}}

    # 预解析每个源宏的登记项（kind/sources/note）
    src_entries: dict[str, dict] = {}
    for name, entry in SOURCE_MACROS.items():
        if name not in defs:
            continue
        src_entries[name] = entry

    base = root / INST_REL
    s_files = sorted(base.glob("*/*.S"))
    # 每 (file, macro) -> 调用点号列表（全部）与同源点号列表
    calls: dict[tuple[str, str], list[str]] = defaultdict(list)
    same: dict[tuple[str, str], list[str]] = defaultdict(list)
    key_errors: list[str] = []

    for path in s_files:
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        for line in code_lines(text):
            for stmt in split_statements(line):
                m = CALL_RE.match(stmt)
                if not m:
                    continue
                name, rest = m.group(1), m.group(2)
                if name not in SOURCE_MACROS:
                    continue
                if name not in defs:
                    key_errors.append(f"{rel}: 调用了未定义的源宏 `{name}`")
                    continue
                params = defs[name]
                entry = src_entries[name]
                specs = entry["sources"]
                args = split_args(rest)
                need = max(i for spec in specs for i in
                           (params.index(p) for p in spec if p is not None)) + 1
                if len(args) < need:
                    key_errors.append(
                        f"{rel}: `{name}` 实参不足（{len(args)} < 需要 {need}）：{stmt}")
                    continue
                pt = args[0]
                calls[(rel, name)].append(pt)
                if entry["kind"] == "imm":
                    # 源位是立即数值（固定寄存器），永远不算「源寄存器相同」；
                    # 只作为 imm 类缺口进入清单（避免 a==b 报假阳性）。
                    continue
                vals = call_sources(args, params, specs)
                hit = any(vals[i] == vals[j]
                          for i in range(len(vals)) for j in range(i + 1, len(vals)))
                if hit:
                    same[(rel, name)].append(pt)

    rows = []
    gaps = []
    for key in sorted(calls):
        rel, macro = key
        hit_pts = same.get(key, [])
        pts = list(dict.fromkeys(hit_pts))
        rows.append({
            "file": rel,
            "macro": macro,
            "both_same": 1 if hit_pts else 0,
            "calls": len(calls[key]),
            "points": pts,
        })
        if not hit_pts:
            gaps.append(rows[-1])

    stats = _stats(s_files, calls, same, gaps)
    return {"rows": rows, "gaps": gaps, "errors": key_errors, "stats": stats}


def _stats(s_files: list[Path], calls: dict, same: dict,
           gaps: list[dict]) -> dict:
    files_with_calls = {f for (f, _m) in calls}
    files_with_same = {f for (f, _m), pts in same.items() if pts}
    per_book: dict[str, dict[str, int]] = defaultdict(
        lambda: {"files": 0, "with_same": 0, "gaps": 0, "calls": 0})
    for rel in files_with_calls:
        d = per_book[rel.split("/")[2]]
        d["files"] += 1
        if rel in files_with_same:
            d["with_same"] += 1
    for (rel, _m), pts in calls.items():
        per_book[rel.split("/")[2]]["calls"] += len(pts)
    for g in gaps:
        per_book[g["file"].split("/")[2]]["gaps"] += 1
    per_macro: dict[str, dict[str, int]] = defaultdict(
        lambda: {"calls": 0, "files": 0, "with_same": 0, "gaps": 0})
    for (rel, macro), pts in calls.items():
        d = per_macro[macro]
        d["calls"] += len(pts)
        d["files"] += 1
        if same.get((rel, macro)):
            d["with_same"] += 1
    for g in gaps:
        per_macro[g["macro"]]["gaps"] += 1
    gap_by_criterion = {"reg": 0, "imm": 0, "note": 0}
    for g in gaps:
        gap_by_criterion[criterion_of(g["macro"])] += 1
    return {
        "s_files": len(s_files),
        "files_with_calls": len(files_with_calls),
        "files_with_same": len(files_with_same),
        "files_missing": len(files_with_calls - files_with_same),
        "pairs": len(calls),
        "pairs_with_same": len(calls) - len(gaps),
        "gaps": len(gaps),
        "gap_by_criterion": gap_by_criterion,
        "per_book": dict(per_book),
        "per_macro": dict(per_macro),
    }


# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------
def print_report(res: dict) -> None:
    st = res["stats"]
    print(f"check-inst-same-source: 扫描 {st['s_files']} 个 `.S`；"
          f"源宏 {len(SOURCE_MACROS)} 个；源宏调用文件 {st['files_with_calls']} 个")
    print(f"  文件：有同源 {st['files_with_same']} / 缺同源 {st['files_missing']}；"
          f"(file, macro) 组 {st['pairs']}，有同源 {st['pairs_with_same']}，"
          f"缺口 {st['gaps']}")
    by = st["gap_by_criterion"]
    print(f"  缺口按判据：reg {by['reg']} / imm {by['imm']} / note {by['note']}")
    print("按册（有源宏调用文件 / 有同源文件 / 缺口组 / 调用数）：")
    for book in sorted(st["per_book"]):
        d = st["per_book"][book]
        if not d["calls"] and not d["gaps"] and not d["with_same"]:
            continue
        print(f"  {book}: {d['files']} / {d['with_same']} / {d['gaps']} / {d['calls']}")
    print("按宏（调用数 / 文件数 / 有同源文件 / 缺口组 / 判据）：")
    for macro in sorted(st["per_macro"]):
        d = st["per_macro"][macro]
        print(f"  {macro}: {d['calls']} / {d['files']} / {d['with_same']} / "
              f"{d['gaps']} / {criterion_of(macro)}")


def write_tsv(res: dict, path: Path) -> None:
    with path.open("w", encoding="utf-8") as fh:
        fh.write("file\tmacro\tboth_same\tpoints\n")
        for r in res["rows"]:
            pts = ",".join(r["points"])
            fh.write(f"{r['file']}\t{r['macro']}\t{r['both_same']}\t{pts}\n")


def print_errors(errors: list[str]) -> None:
    for e in errors:
        print(f"[FAIL] {e}", file=sys.stderr)
    if errors:
        print(f"check-inst-same-source: FAIL（{len(errors)} 条登记/解析错误；"
              "未登记宏必须 fail-closed）", file=sys.stderr)


def print_check_reg(res: dict) -> int:
    """`--check-reg` 输出：只阻断 `reg` 缺口；`imm`/`note` 只打印计数。"""
    by = res["stats"]["gap_by_criterion"]
    for g in res["gaps"]:
        if criterion_of(g["macro"]) == "reg":
            print(f"[GAP-REG] {g['file']} {g['macro']}（调用 {g['calls']} 处，无同源）")
    if by["reg"]:
        print(f"check-inst-same-source: FAIL（reg 缺口 {by['reg']} 个；"
              f"imm {by['imm']} / note {by['note']} 只计数、不阻断）")
        return 1
    print(f"check-inst-same-source: PASS（reg 缺口 0；"
          f"imm {by['imm']} / note {by['note']} 只计数、不阻断）")
    return 0


# ---------------------------------------------------------------------------
# 自测（5 类：同源命中 / 不同源 / 别名 rd0 与三类判据 reg/imm/note / 未登记 fail-closed /
# --check-reg 门控语义）
# ---------------------------------------------------------------------------
FIXTURE_INC = (
    ".macro TEST_AR_ORRR pt, mnem, dst, dstinit, c, cval, d, dval, exp\n"
    "\t\\mnem\t\\dst, \\c, \\d\n"
    ".endm\n"
    ".macro TEST_AR_DIVREM_REL pt, divm, remm, a, b, q, r\n"
    "\tset.rd\trd10, \\a\n"
    "\tset.rd\trd11, \\b\n"
    ".endm\n"
    ".macro TEST_BR2 pt, mnem, a, aval, b, bval, want\n"
    "\t\\mnem\t{\\a, \\b}?, [rb0, 0]\n"
    ".endm\n"
    ".macro TEST_AR_BBD pt, mnem, dst, c, cval, d, dval, exp\n"
    "\t\\mnem\t\\dst, \\c, \\d\n"
    ".endm\n"
    ".macro TEST_FAULT_ALU3 pt, mnem, fault, dst, c, d\n"
    "\tnop\n"
    ".endm\n"
)


def _write_tree(dst: Path, s_text: str, extra: str = "") -> None:
    if dst.exists():
        shutil.rmtree(dst)
    (dst / "tests/inst/macros").mkdir(parents=True)
    (dst / "tests/inst/aa").mkdir(parents=True)
    (dst / "tests/inst/macros/inst_test.inc").write_text(
        FIXTURE_INC + extra, encoding="utf-8")
    (dst / "tests/inst/aa/one.S").write_text(s_text, encoding="utf-8")


def _row(res: dict, macro: str) -> dict | None:
    for r in res["rows"]:
        if r["macro"] == macro:
            return r
    return None


def selfcheck() -> int:
    SELFCHECK_TMP.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="inst-same-source-", dir=SELFCHECK_TMP))
    ok = True

    def check(name: str, cond: bool, detail: str) -> None:
        nonlocal ok
        if not cond:
            ok = False
        print(f"  [selfcheck] {name}: {'PASS' if cond else 'FAIL'} / {detail}")

    try:
        # ① 同源命中（c==d 且数值相同）
        _write_tree(tmp / "t1",
                    "\t.include \"tests/inst/macros/inst_test.inc\"\n"
                    "\tTEST_AR_ORRR 1, m, rd5, 0, rd6, 0x10, rd6, 0x10, 0\n")
        r = analyze(tmp / "t1")
        row = _row(r, "TEST_AR_ORRR")
        check("① 同源命中", row is not None and row["both_same"] == 1
              and row["points"] == ["1"], f"row={row}")
        check("① reg 判据", criterion_of("TEST_AR_ORRR") == "reg"
              and r["stats"]["gap_by_criterion"]["reg"] == 0,
              f"criterion={criterion_of('TEST_AR_ORRR')} "
              f"stats={r['stats']['gap_by_criterion']}")

        # ② 不同源（c!=d）
        _write_tree(tmp / "t2",
                    "\t.include \"tests/inst/macros/inst_test.inc\"\n"
                    "\tTEST_AR_ORRR 2, m, rd5, 0, rd6, 0x10, rd7, 0x20, 0\n")
        r = analyze(tmp / "t2")
        row = _row(r, "TEST_AR_ORRR")
        check("② 不同源不误报", row is not None and row["both_same"] == 0
              and row["points"] == [], f"row={row}")
        check("② 缺口计入 reg", r["stats"]["gap_by_criterion"]["reg"] == 1,
              f"stats={r['stats']['gap_by_criterion']}")

        # ③ 寄存器别名 rd0 同源命中；同寄存器但数值不同不误报
        _write_tree(tmp / "t3",
                    "\t.include \"tests/inst/macros/inst_test.inc\"\n"
                    "\tTEST_BR2 3, br.eq, rd0, 0, rd0, 0, 1\n"
                    "\tTEST_AR_ORRR 4, m, rd5, 0, rd6, 0x10, rd6, 0x20, 0\n")
        r = analyze(tmp / "t3")
        br = _row(r, "TEST_BR2")
        ar = _row(r, "TEST_AR_ORRR")
        check("③ rd0 同源命中", br is not None and br["both_same"] == 1
              and br["points"] == ["3"], f"row={br}")
        check("③ 同寄存器异值不算同源", ar is not None and ar["both_same"] == 0,
              f"row={ar}")

        # ③b 值源宏（DIVREM_REL）：宏内固定 rd10/rd11，a==b 也不得算「寄存器同源」；
        #     只作为 imm 类缺口，不计入 reg 缺口（避免未来 a==b 报假阳性）。
        _write_tree(tmp / "t4",
                    "\t.include \"tests/inst/macros/inst_test.inc\"\n"
                    "\tTEST_AR_DIVREM_REL 5, div.so, rem.so, 7, 7, 1, 0\n")
        r = analyze(tmp / "t4")
        row = _row(r, "TEST_AR_DIVREM_REL")
        gb = r["stats"]["gap_by_criterion"]
        check("③ imm 宏 a==b 不算同源", row is not None and row["both_same"] == 0
              and row["points"] == [], f"row={row}")
        check("③ imm 不计入 reg 缺口", gb["imm"] == 1 and gb["reg"] == 0
              and criterion_of("TEST_AR_DIVREM_REL") == "imm", f"stats={gb}")

        # ③c 跨 bank 宏（BBD/FPSCLB）：rb/rd 同号也不是同一寄存器 ⇒ note 类缺口
        _write_tree(tmp / "t7",
                    "\t.include \"tests/inst/macros/inst_test.inc\"\n"
                    "\tTEST_AR_BBD 6, m, rb5, rb6, 1, rd6, 1, 0\n")
        r = analyze(tmp / "t7")
        row = _row(r, "TEST_AR_BBD")
        gb = r["stats"]["gap_by_criterion"]
        check("③ note 宏跨 bank 不算同源", row is not None and row["both_same"] == 0,
              f"row={row}")
        check("③ note 分类", gb["note"] == 1 and gb["reg"] == 0
              and criterion_of("TEST_AR_BBD") == "note"
              and criterion_of("TEST_FPSCLB") == "note", f"stats={gb}")

        # ④ 未登记宏 fail-closed
        _write_tree(tmp / "t5",
                    "\t.include \"tests/inst/macros/inst_test.inc\"\n"
                    "\tFOO 6, rd1, rd2\n",
                    extra=".macro FOO a, b\n\tnop\n.endm\n")
        r = analyze(tmp / "t5")
        check("④ 未登记宏 fail-closed",
              any("未登记宏 `FOO`" in e for e in r["errors"]), f"errors={r['errors']}")

        # ⑤ 故障/断言家族豁免：不应触发未登记错误，也不进清单
        _write_tree(tmp / "t6",
                    "\t.include \"tests/inst/macros/inst_test.inc\"\n"
                    "\tTEST_FAULT_ALU3 7, m, ILLI, rd0, rd6, rd7\n")
        r = analyze(tmp / "t6")
        check("家族豁免不报错", not r["errors"], f"errors={r['errors']}")
        check("非源宏不进清单", r["rows"] == [], f"rows={r['rows']}")

        # ⑥ `--check-reg` 门控语义：仅 reg 缺口阻断；imm/note 只计数不阻断
        rc_reg = reg_gap_rc(analyze(tmp / "t2"))
        check("⑥ 模拟 reg 缺口 ⇒ rc=1", rc_reg == 1, f"rc={rc_reg}")
        _write_tree(tmp / "t8",
                    "\t.include \"tests/inst/macros/inst_test.inc\"\n"
                    "\tTEST_AR_DIVREM_REL 8, div.so, rem.so, 7, 8, 1, 0\n"
                    "\tTEST_AR_BBD 9, m, rb5, rb6, 1, rd6, 1, 0\n")
        r = analyze(tmp / "t8")
        gb = r["stats"]["gap_by_criterion"]
        rc_immnote = reg_gap_rc(r)
        check("⑥ 只剩 imm/note ⇒ rc=0", rc_immnote == 0
              and gb["imm"] == 1 and gb["note"] == 1 and gb["reg"] == 0,
              f"rc={rc_immnote}, stats={gb}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"check-inst-same-source: selfcheck {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=None, help="检查另一棵树（默认仓库根）")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--report", action="store_true", help="打印按册/按宏汇总（默认）")
    mode.add_argument("--check", action="store_true", help="任一缺口 rc=1")
    mode.add_argument("--check-reg", action="store_true",
                      help="仅 reg 缺口 rc=1（imm/note 只计数；L1 用法）")
    mode.add_argument("--selfcheck", action="store_true", help="5 类自测")
    ap.add_argument("--tsv", type=Path, default=None, help="把清单写成 TSV")
    args = ap.parse_args()

    if args.selfcheck:
        return selfcheck()

    root = args.root.resolve() if args.root else ROOT
    if not (root / INST_REL).is_dir():
        print(f"check-inst-same-source: ERROR: 找不到 {INST_REL}（root={root}）",
              file=sys.stderr)
        return 2

    res = analyze(root)
    if res["errors"]:
        print_errors(res["errors"])
        return 2

    if args.check:
        if res["gaps"]:
            for g in res["gaps"]:
                print(f"[GAP] {g['file']} {g['macro']}（调用 {g['calls']} 处，"
                      "无同源）")
            print(f"check-inst-same-source: FAIL（{len(res['gaps'])} 个缺口）")
            return 1
        print("check-inst-same-source: PASS（所有源宏调用均有同源用例）")
        return 0

    if args.check_reg:
        return print_check_reg(res)

    print_report(res)
    if args.tsv:
        write_tsv(res, args.tsv)
        print(f"TSV: {args.tsv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
