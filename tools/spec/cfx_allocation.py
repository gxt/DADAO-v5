#!/usr/bin/env python3
"""cfxha 分配投影（单一真源：归一化合约 ``.tao/contracts/contract-cfx-aliases.md``）。

背景
----
M20（cfx 0.8.1）把 cfxha 分配改为 0–5 / 15 / 32 / 61–63（`cfx_llc` 删除、33–34 归
reserved、`cfx_uart` 61 / `cfx_time` 62 / `cfx_power` 63）。此前
``generate_opcodes.py`` 与 ``check_legality_invariants.py`` 各自把「保留编号」
表达式和范围文本**写死**——两处真源，spec 一改就得同步改代码，漏改则门控绿而语义错。
本模块把分配投影收敛到契约：从合约 §1 标量别名表（`gen_cfx_aliases.py` 从 spec
机械生成）读取已分配集合，再派生：

* ``allocated_expr()`` —— legality 用的「cfxha 属于已分配 cfx」谓词（保留 ⇒ 不满足 ⇒ ILLI）；
* ``reserved_text()``  —— 人读保留区间文本（`legality_rules.yaml` 描述用）；
* ``reserved_codes()`` / ``codes_from_text()`` —— 集合 ↔ 文本双向核对。

**tools/ 内不得再写死 cfxha 数值**；改分配只改 spec 与合约生成物。

用法
----
* 打印派生结果：``python3 tools/spec/cfx_allocation.py``
* 自检（合成 + 现场）：``python3 tools/spec/cfx_allocation.py --self-test``
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / ".tao/contracts/contract-cfx-aliases.md"

# cfxha 是 6 位编码（[23:18]）。
CFX_CODE_MAX = 63

_SCALAR_ROW_RE = re.compile(
    r"^\|\s*`(cfx_([a-z][a-z0-9_]*))`\s*\|\s*`(\d+)`\s*\|\s*([a-z][a-z0-9_]*)\s*\|\s*$"
)
_RANGE_RE = re.compile(r"(\d+)(?:\s*[–—\-]\s*(\d+))?")


def _scalar_section(text: str) -> str:
    """取合约 §1（标量别名表）正文；找不到 ⇒ 抛 ValueError（fail-closed）。"""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if start is None and line.startswith("## 1."):
            start = i
        elif start is not None and line.startswith("## "):
            return "\n".join(lines[start:i])
    if start is None:
        raise ValueError("合约缺 `## 1. 标量别名` 段")
    return "\n".join(lines[start:])


def parse_scalar_table(text: str) -> dict[str, int]:
    """解析 §1 标量别名表 → ``{cfxname: cfxha}``。

    只认 ``| `cfx_<name>` | `<code>` | <name> |`` 行；别名与 cfxname 列必须自洽。
    """
    result: dict[str, int] = {}
    for line in _scalar_section(text).splitlines():
        m = _SCALAR_ROW_RE.match(line.strip())
        if not m:
            continue
        alias, name, code_str, name_col = m.groups()
        if name != name_col:
            raise ValueError(f"标量别名行不自洽：{line.strip()!r}")
        code = int(code_str)
        if not 0 <= code <= CFX_CODE_MAX:
            raise ValueError(f"cfxha 越界（0..{CFX_CODE_MAX}）：{line.strip()!r}")
        if name in result and result[name] != code:
            raise ValueError(f"cfxname '{name}' 重复且编号不一致")
        result[name] = code
    if not result:
        raise ValueError("合约 §1 标量别名表为空（解析失败）")
    codes = list(result.values())
    if len(set(codes)) != len(codes):
        raise ValueError(f"cfxha 重复分配：{sorted(codes)}")
    return result


def load_allocated(path: Path = CONTRACT) -> dict[str, int]:
    """读合约 → ``{cfxname: cfxha}``（已分配 cfx）。"""
    return parse_scalar_table(path.read_text(encoding="utf-8"))


def _runs(codes) -> list[tuple[int, int]]:
    """把编号集合压成升序闭区间列表。"""
    runs: list[list[int]] = []
    for code in sorted(set(codes)):
        if runs and code == runs[-1][1] + 1:
            runs[-1][1] = code
        else:
            runs.append([code, code])
    return [(lo, hi) for lo, hi in runs]


def allocated_expr(allocated) -> str:
    """由已分配编号集合派生 legality 谓词（变量名 ``cfxha``）。"""
    runs = _runs(allocated)
    if not runs:
        raise ValueError("已分配 cfxha 集合为空")
    parts: list[str] = []
    for lo, hi in runs:
        if lo == 0 and hi == CFX_CODE_MAX:
            return "1"
        if lo == 0:
            parts.append(f"cfxha <= {hi}")
        elif hi == CFX_CODE_MAX:
            parts.append(f"cfxha >= {lo}")
        elif lo == hi:
            parts.append(f"cfxha == {lo}")
        else:
            parts.append(f"(cfxha >= {lo} && cfxha <= {hi})")
    return " || ".join(parts)


def reserved_codes(allocated) -> list[int]:
    """0..CFX_CODE_MAX 中未分配的编号（保留 cfx）。"""
    taken = set(allocated)
    return [c for c in range(CFX_CODE_MAX + 1) if c not in taken]


def reserved_text(allocated) -> str:
    """人读保留区间文本，如 ``6–14、16–31、33–60``。"""
    runs = _runs(reserved_codes(allocated))
    if not runs:
        return ""
    return "、".join(str(lo) if lo == hi else f"{lo}–{hi}" for lo, hi in runs)


def codes_from_text(text: str) -> set[int]:
    """解析 ``6–14、16–31、20`` 形式的区间/单编号文本 → 编号集合。"""
    codes: set[int] = set()
    for m in _RANGE_RE.finditer(text):
        lo = int(m.group(1))
        hi = int(m.group(2)) if m.group(2) is not None else lo
        if lo > hi:
            raise ValueError(f"区间倒置：{m.group(0)!r}")
        if hi > CFX_CODE_MAX:
            raise ValueError(f"区间越界（0..{CFX_CODE_MAX}）：{m.group(0)!r}")
        codes.update(range(lo, hi + 1))
    if not codes:
        raise ValueError(f"未解析到任何编号区间：{text!r}")
    return codes


def _expr_codes(expr: str) -> set[int]:
    """把派生谓词在 0..CFX_CODE_MAX 上求真值（自检用；表达式由本模块生成）。

    legality 表达式语法是 ``||`` / ``&&``；这里只做记号替换后求值。
    """
    py = expr.replace("||", " or ").replace("&&", " and ")
    ns = {"__builtins__": {}}
    return {c for c in range(CFX_CODE_MAX + 1)
            if eval(py, ns, {"cfxha": c})}  # noqa: S307 —— 自生成表达式


def _self_test() -> int:
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        if not ok:
            failures.append(f"{name}: {detail}")

    base = {0, 1, 2, 3, 4, 5, 15, 32, 61, 62, 63}
    check("expr/base", allocated_expr(base) ==
          "cfxha <= 5 || cfxha == 15 || cfxha == 32 || cfxha >= 61",
          allocated_expr(base))
    check("expr/low", allocated_expr({0, 1, 2}) == "cfxha <= 2", allocated_expr({0, 1, 2}))
    check("expr/high", allocated_expr({60, 61, 62, 63}) == "cfxha >= 60")
    check("expr/single", allocated_expr({7}) == "cfxha == 7")
    two_runs = allocated_expr({6, 7, 9, 10})
    check("expr/mid", two_runs == "(cfxha >= 6 && cfxha <= 7) || (cfxha >= 9 && cfxha <= 10)",
          two_runs)
    check("expr/eval", _expr_codes(allocated_expr(base)) == base,
          f"{sorted(set(_expr_codes(allocated_expr(base))) ^ base)}")
    check("text/base", reserved_text(base) == "6–14、16–31、33–60", reserved_text(base))
    check("text/roundtrip",
          codes_from_text(reserved_text(base)) == set(reserved_codes(base)))
    check("text/single", codes_from_text("20") == {20})
    check("text/split-ok",
          codes_from_text("6–14、16–31、33–34、35–60") == set(reserved_codes(base)))
    # 反例：区间少一段必须被识别为不等（证明比较可达 FAIL，不是恒真）。
    check("text/negative",
          codes_from_text("6–14、16–31、33–34") != set(reserved_codes(base)))

    try:
        live = load_allocated()
    except (OSError, ValueError) as exc:
        failures.append(f"live/load: {exc}")
    else:
        expr = allocated_expr(live.values())
        check("live/expr-roundtrip", _expr_codes(expr) == set(live.values()), expr)
        check("live/text-roundtrip",
              codes_from_text(reserved_text(live.values())) == set(reserved_codes(live.values())))

    if failures:
        for f in failures:
            print(f"FAIL: {f}", file=sys.stderr)
        print(f"cfx_allocation: FAIL ({len(failures)} case(s))", file=sys.stderr)
        return 1
    print("cfx_allocation: PASS (synthetic + live round-trip)")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--self-test" in argv:
        return _self_test()
    allocated = load_allocated()
    ordered = sorted(allocated.items(), key=lambda x: x[1])
    print(f"allocated: {', '.join(f'{n}={c}' for n, c in ordered)}")
    print(f"expr:      {allocated_expr(allocated.values())}")
    print(f"reserved:  {reserved_text(allocated.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
