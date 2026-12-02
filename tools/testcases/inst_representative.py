#!/usr/bin/env python3
"""inst_representative — `tests/inst` 时序任务 oracle 图代表集清单（`m19-testcases-008`）。

真源是纯文本 `tests/inst/representative.txt`（一行一个 `tests/inst/**/*.S`，`#` 注释）。
本脚本只做**结构校验**，不跑镜像、不携带期望值：

  * 每行必须是 `tests/inst/` 下真实存在的 `.S`（相对仓库根）；
  * 不得重复；
  * 行数现场统计（不写死；`func` 镜像总数 = 行数 + 1 个零号探针）。

时序任务用 `load(root)` 取清单，或直接 `--list`；`--check` 适合放进证据脚本，
空清单 / 缺文件 / 重复行 / 越界路径均非零退出。

用法：
  python3 tools/testcases/inst_representative.py --check
  python3 tools/testcases/inst_representative.py --list
  python3 tools/testcases/inst_representative.py --self-test   # 注入反例
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "tests/inst/"


class Fail(Exception):
    pass


def _parse(text: str, root: Path) -> list[Path]:
    entries: list[Path] = []
    seen: set[str] = set()
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if not line.startswith(PREFIX) or not line.endswith(".S"):
            raise Fail(f"line {lineno}: {line!r} is not a tests/inst/**/*.S path")
        parts = PurePosixPath(line).parts
        if ".." in parts or parts[:2] != ("tests", "inst"):
            raise Fail(f"line {lineno}: {line!r} escapes tests/inst")
        if line in seen:
            raise Fail(f"line {lineno}: duplicate {line}")
        seen.add(line)
        path = root / line
        if not path.is_file():
            raise Fail(f"line {lineno}: {line} does not exist")
        entries.append(path)
    if not entries:
        raise Fail("representative list is empty")
    return entries


def load(root: Path = ROOT, list_path: Path | None = None) -> list[Path]:
    """Return the representative image paths, validated (raises ``Fail``)."""
    path = list_path or (root / "tests" / "inst" / "representative.txt")
    return _parse(path.read_text(encoding="utf-8"), root)


def _self_test() -> int:
    good = load()
    print(f"self-test: baseline {len(good)} images OK")
    cases = {
        "empty": "# only comments\n",
        "duplicate": "tests/inst/01-load-store/ld.o_rrii_rd.S\n"
                     "tests/inst/01-load-store/ld.o_rrii_rd.S\n",
        "missing": "tests/inst/01-load-store/not_a_carrier.S\n",
        "outside": "tests/arch/hart/cfx15.S\n",
        "traversal": "tests/inst/../arch/hart/cfx15.S\n",
    }
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "tests" / "inst" / "01-load-store").mkdir(parents=True)
        (root / "tests" / "inst" / "01-load-store" / "ld.o_rrii_rd.S").write_text("")
        for name, text in cases.items():
            try:
                _parse(text, root)
            except Fail as exc:
                print(f"self-test: {name} -> FAIL as expected ({exc})")
            else:
                print(f"self-test: {name} -> unexpectedly passed", file=sys.stderr)
                return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="validate the list")
    ap.add_argument("--list", action="store_true", help="print the list")
    ap.add_argument("--self-test", action="store_true", help="inject bad lists")
    args = ap.parse_args(argv)
    try:
        if args.self_test:
            return _self_test()
        images = load()
        if args.list:
            for p in images:
                print(p.relative_to(ROOT).as_posix())
        if args.check or not args.list:
            print(f"inst_representative: {len(images)} images "
                  f"(+1 zero probe = {len(images) + 1} func images)")
    except Fail as exc:
        print(f"inst_representative: FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
