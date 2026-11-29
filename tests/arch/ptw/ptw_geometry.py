#!/usr/bin/env python3
"""ptw_geometry — 从 `spec/DADAO-12` 现场派生页表几何与缺失类位名（m20-testcases-022）。

**为什么单独一份**：`arch-ptw-016`–`021` 需要**超页**（512 MiB / 64 MiB 小页）与
**普通页小页**（64 KiB / 8 KiB 小页）的几何：选哪一位 SPF/GPF、选哪个 VA 片段、
把哪一位清 0。这些只写在 spec 里；行内写死 `0xFE` 或 `VA[28:26]` 会让 spec
改动静默通过（AGENTS.md「Independent oracle」「验证脚本必须能失败」）。本模块
在运行期解析 spec，解析不到就 fail-closed（`SystemExit`）。

派生项（全部来自正文，不写魔数）：

  * fragment 字段位域（SPF/GPF）        — `§2.2.3` / `§2.2.4` 的 PTE 表行；
  * fragment 选择子（`VA[28:26]`/`VA[15:13]`）与 `bit = lo + VA[..]` — 同两节正文；
  * 页 / 小页 / 超页尺寸与片段数         — 同两节正文；
  * L1 索引字段（`VA[41:29]`）           — `§2.2.1` / `§2.2.2`；
  * PPN 掩码（页表 `PPN[55:16]`、超页 `PPN[55:29]`）— `§2.2.3` 表行与「超页为」句；
  * 缺失类细节位名（`MISSISP` 等 8 名）  — `§2.2.6` 优先级清单；取指/数据由
    `MISS` 后的 `I`/`D` 前缀判定，不假定清单里的先后顺序。

用法：
  ptw_geometry.py --selfcheck      # 打印派生几何；解析失败/自相矛盾 ⇒ rc=1
  （也可 `import ptw_geometry; ptw_geometry.parse(repo_root)`）
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

SPEC = pathlib.Path("spec") / "DADAO-12-SEE-主管系统运行环境.md"

# PTE 表行：`| bits[15:8]  | 超页小页存在位 | SPF   | ... |` / `| bit7 | READ | R | ... |`
_RE_ROW = re.compile(r"^\|\s*(?:bits\[(\d+):(\d+)\]|bit(\d+))\s*\|([^|]*)\|"
                     r"([^|]*)\|")
# `VA[28:26]` 选择对应位（`bit = 8 + VA[28:26]`）
_RE_SELECT = re.compile(r"`bit = (\d+) \+ VA\[(\d+):(\d+)\]`")
# `超页大小为2^29字节（512 MiB），划分为8个小页，每个小页大小为2^26字节（64 MiB）`
_RE_PAGE_SIZE = re.compile(r"(超页|普通页)大小为2\^(\d+)字节")
_RE_FRAG_COUNT = re.compile(r"划分为(\d+)个小页")
_RE_FRAG_SIZE = re.compile(r"每个小页大小为2\^(\d+)字节")
# `VA[41:29]` -> L1 index
_RE_L1_INDEX = re.compile(r"`VA\[(\d+):(\d+)\]`\s*->\s*L1 index")
# `超页为 `PPN[55:29]`（512MiB 对齐）`
_RE_SUPER_PPN = re.compile(r"超页为\s*`PPN\[(\d+):(\d+)\]`")
# `§2.2.6`：`... SP = 1`（超页缺失）→ `MISSISP`/`MISSDSP``
_RE_FETCH_DATA = re.compile(r"`([A-Z]+)`\s*/\s*`([A-Z]+)`")


def _section(text: str, start: str, end: str) -> str:
    lo = text.find(start)
    hi = text.find(end, lo + len(start)) if lo >= 0 else -1
    if lo < 0 or hi < 0:
        raise SystemExit("ptw_geometry: spec 找不到 %r … %r" % (start, end))
    return text[lo:hi]


def _rows(section: str) -> dict:
    """{缩写: (hi, lo)}；bitN 行给 (n, n)。"""
    out = {}
    for line in section.splitlines():
        m = _RE_ROW.match(line)
        if not m:
            continue
        if m.group(1) is not None:
            hi, lo = int(m.group(1)), int(m.group(2))
        else:
            hi = lo = int(m.group(3))
        name = m.group(5).strip()
        if not name or not re.fullmatch(r"[A-Z]+", name):
            continue
        if name in out and out[name] != (hi, lo):
            raise SystemExit("ptw_geometry: PTE 行 %s 给出两个位域 %r / %r"
                             % (name, out[name], (hi, lo)))
        out[name] = (hi, lo)
    return out


def _one(pattern, text: str, what: str):
    found = pattern.findall(text)
    if not found:
        raise SystemExit("ptw_geometry: spec 缺少 %s" % what)
    if len({tuple(x) if isinstance(x, tuple) else x for x in found}) != 1:
        raise SystemExit("ptw_geometry: spec 的 %s 不唯一: %r" % (what, found))
    return found[0]


class Geometry:
    """spec 派生的页表几何（读到即冻结；矛盾构造时即失败）。"""

    def __init__(self, root: pathlib.Path):
        path = pathlib.Path(root) / SPEC
        if not path.is_file():
            raise SystemExit("ptw_geometry: 缺件 %s" % path)
        text = path.read_text(encoding="utf-8")
        self.source = str(SPEC)
        s223 = _section(text, "#### 2.2.3", "#### 2.2.4")
        s224 = _section(text, "#### 2.2.4", "#### 2.2.5")
        s226 = _section(text, "#### 2.2.6", "## 3. 共有寄存器设计规范")

        # --- PTE 位域 -----------------------------------------------------
        self.field = {}
        for name, section in (("SPF", s223), ("GPF", s224)):
            rows = _rows(section)
            if name not in rows:
                raise SystemExit("ptw_geometry: %s 的 PTE 表没有 %s 行"
                                 % (section.splitlines()[0], name))
            self.field[name] = rows[name]
        ppn = _rows(s223).get("PPN")
        if ppn is None:
            raise SystemExit("ptw_geometry: §2.2.3 的 PTE 表没有 PPN 行")
        self.ppn_field = ppn                                # (55, 16)
        self.super_ppn = tuple(int(x) for x in
                               _one(_RE_SUPER_PPN, s223, "超页 PPN 位域"))

        # --- fragment 选择子 -------------------------------------------------
        self.select = {}
        for name, section in (("SPF", s223), ("GPF", s224)):
            base, hi, lo = (int(x) for x in
                            _one(_RE_SELECT, section, "%s 的选择子" % name))
            self.select[name] = (base, hi, lo)
            # 选择子取的是 **VA 位**（不是 PTE 位），只有两点必须成立：
            # 偏移基准 = fragment 字段的最低 PTE 位；索引宽度装得下全部片段。
            if base != self.field[name][1]:
                raise SystemExit(
                    "ptw_geometry: %s 的选择子基准 bit%d 与字段位域 %r 不符"
                    % (name, base, self.field[name]))
            if hi - lo + 1 > (self.field[name][0] - self.field[name][1] + 1):
                raise SystemExit("ptw_geometry: %s 的选择子 VA[%d:%d] 宽于字段 %r"
                                 % (name, hi, lo, self.field[name]))

        # --- 尺寸 -----------------------------------------------------------
        sizes = {}
        for name, shift in _RE_PAGE_SIZE.findall(s223 + s224):
            if name in sizes and sizes[name] != int(shift):
                raise SystemExit("ptw_geometry: 「%s大小」给了两个值 2^%d / 2^%s"
                                 % (name, sizes[name], shift))
            sizes[name] = int(shift)
        for name in ("超页", "普通页"):
            if name not in sizes:
                raise SystemExit("ptw_geometry: spec 缺少「%s大小为2^N字节」" % name)
        self.superpage_shift = sizes["超页"]
        self.page_shift = sizes["普通页"]
        frag_sizes = sorted(int(shift) for shift in
                            _RE_FRAG_SIZE.findall(s223 + s224))
        if len(frag_sizes) != 2:
            raise SystemExit("ptw_geometry: 期望两个「每个小页大小为2^N字节」, 实际 %r"
                             % (frag_sizes,))
        self.frag_shift, self.super_frag_shift = frag_sizes   # 普通页小页 < 超页小页
        counts = {int(n) for n in _RE_FRAG_COUNT.findall(s223 + s224)}
        if len(counts) != 1:
            raise SystemExit("ptw_geometry: 「划分为N个小页」不唯一: %r" % (counts,))
        self.frag_count = counts.pop()
        for name, page_shift, frag in (("SPF", self.superpage_shift,
                                        self.super_frag_shift),
                                       ("GPF", self.page_shift, self.frag_shift)):
            if page_shift - frag != (self.select[name][1] - self.select[name][2]
                                     + 1):
                raise SystemExit("ptw_geometry: %s 的页/小页尺寸比与选择子宽度不符"
                                 % name)
            if self.frag_count != 1 << (self.select[name][1] -
                                        self.select[name][2] + 1):
                raise SystemExit("ptw_geometry: %s 的片段数 %d 与选择子宽度不符"
                                 % (name, self.frag_count))
            width = self.field[name][0] - self.field[name][1] + 1
            # 字段 8 位 = 8 个片段的「存在」标记（不是 2^8 个片段）。
            if self.frag_count != width:
                raise SystemExit("ptw_geometry: %s 的字段宽 %d 位装不下 %d 个片段"
                                 % (name, width, self.frag_count))

        # --- L1 索引 --------------------------------------------------------
        s221 = _section(text, "#### 2.2.1", "#### 2.2.2")
        hi, lo = (int(x) for x in
                  _one(_RE_L1_INDEX, s221, "L1 索引字段"))
        self.va_bits = int(_one(re.compile(r"(\d+) 位的虚拟地址"), s221,
                                "VA 位宽"))
        entries = int(_one(re.compile(r"每个一级页表 2\^(\d+) 个页表项"), s221,
                           "一级页表项数"))
        if lo != self.superpage_shift or hi != self.va_bits - 1:
            raise SystemExit("ptw_geometry: L1 索引 VA[%d:%d] 与 VA 位宽 %d / "
                             "超页尺寸 2^%d 不符"
                             % (hi, lo, self.va_bits, self.superpage_shift))
        if hi - lo + 1 != entries:
            raise SystemExit("ptw_geometry: L1 索引宽 %d ≠ 一级页表项数 2^%d"
                             % (hi - lo + 1, entries))
        self.l1_field = (hi, lo)

        # --- 缺失类细节位名（§2.2.6，按 I/D 前缀分取指/数据）-----------------
        self.missing = {}
        rules = {
            "super_miss": r"SP = 1`（超页缺失）→\s*`([A-Z]+)`\s*/\s*`([A-Z]+)`",
            "super_frag": r"SPF 对应小页位 = 0 →\s*`([A-Z]+)`\s*/\s*`([A-Z]+)`",
            "page_miss": r"L2 `P = 0`（普通页缺失）→\s*`([A-Z]+)`\s*/\s*`([A-Z]+)`",
            "page_frag": r"GPF 对应小页位 = 0 →\s*`([A-Z]+)`\s*/\s*`([A-Z]+)`",
        }
        for kind, pattern in rules.items():
            pair = _one(re.compile(pattern), s226, "§2.2.6 的 %s 一行" % kind)
            by_access = {}
            for name in pair:
                # 「取指用 `I` 前缀的细节位、数据读写用 `D` 前缀的细节位」
                access = {"I": "fetch", "D": "data"}.get(name[len("MISS")])
                if access is None:
                    raise SystemExit("ptw_geometry: %s 不是 MISS{I,D} 前缀" % name)
                if access in by_access:
                    raise SystemExit("ptw_geometry: %s 的 %s 有两个位名 %r"
                                     % (kind, access, (by_access[access], name)))
                by_access[access] = name
            if set(by_access) != {"fetch", "data"}:
                raise SystemExit("ptw_geometry: %s 缺取指或数据位名: %r"
                                 % (kind, pair))
            self.missing[kind] = by_access
        if len({n for m in self.missing.values() for n in m.values()}) != 8:
            raise SystemExit("ptw_geometry: §2.2.6 的缺失类位名不是 8 个: %r"
                             % (self.missing,))

    # -- 查询 ---------------------------------------------------------------
    def frag_index(self, name: str, va: int) -> int:
        """该 VA 落在第几个小页（0 = 地址最低片段）。"""
        _base, hi, lo = self.select[name]
        return (va >> lo) & ((1 << (hi - lo + 1)) - 1)

    def frag_bit(self, name: str, va: int) -> int:
        """该 VA 选中的 SPF/GPF 位号（`§2.2.3`：`bit = lo + VA[..]`）。"""
        return self.select[name][0] + self.frag_index(name, va)

    def frags(self, name: str, missing_va=None) -> int:
        """PTE 的 fragment 字段值：全部存在 = 全 1；给 `missing_va` 则该片段清 0。"""
        hi, lo = self.field[name]
        value = (1 << (hi - lo + 1)) - 1
        if missing_va is not None:
            value &= ~(1 << (self.frag_bit(name, missing_va) - lo))
        return value

    def superpage_va(self, l1_index: int, frag: int = 0) -> int:
        """超页片段地址：L1 索引 × 超页 + 片段号 × 超页小页。"""
        return (l1_index << self.superpage_shift) + (frag << self.super_frag_shift)

    def page_frag_va(self, page_va: int, frag: int) -> int:
        """普通页内片段地址：页基址 + 片段号 × 8 KiB。"""
        return page_va + (frag << self.frag_shift)

    def missing_symbol(self, kind: str, access: str) -> str:
        try:
            return self.missing[kind][access]
        except KeyError:
            raise SystemExit("ptw_geometry: 未知缺失类 %r/%r" % (kind, access))

    def missing_symbols(self) -> set:
        return {n for m in self.missing.values() for n in m.values()}

    def ppn_mask(self) -> int:
        hi, lo = self.ppn_field
        return ((1 << (hi - lo + 1)) - 1) << lo

    def super_ppn_mask(self) -> int:
        hi, lo = self.super_ppn
        return ((1 << (hi - lo + 1)) - 1) << lo


def parse(root) -> Geometry:
    return Geometry(pathlib.Path(root))


def _selfcheck(root) -> int:
    geo = Geometry(pathlib.Path(root))
    print("ptw_geometry: spec = %s" % geo.source)
    print("  fragment 字段: SPF bits%s, GPF bits%s（%d 个片段）"
          % (geo.field["SPF"], geo.field["GPF"], geo.frag_count))
    for name in ("SPF", "GPF"):
        base, hi, lo = geo.select[name]
        print("  %s 选择子: VA[%d:%d], bit = %d + index" % (name, hi, lo, base))
    print("  尺寸: 超页 2^%d / 超页小页 2^%d；普通页 2^%d / 小页 2^%d"
          % (geo.superpage_shift, geo.super_frag_shift,
             geo.page_shift, geo.frag_shift))
    print("  L1 索引: VA[%d:%d]" % geo.l1_field)
    print("  PPN 掩码: 页表 %#x / 超页 %#x"
          % (geo.ppn_mask(), geo.super_ppn_mask()))
    for kind in ("super_miss", "super_frag", "page_miss", "page_frag"):
        print("  缺失位名 %-10s 取指 %-9s 数据 %s"
              % (kind, geo.missing[kind]["fetch"], geo.missing[kind]["data"]))
    # 自洽性：frags() 只清选中那一位，其余保持 1。
    for name in ("SPF", "GPF"):
        width = geo.field[name][0] - geo.field[name][1] + 1
        for frag in range(geo.frag_count):
            va = geo.superpage_va(1, frag) if name == "SPF" \
                else geo.page_frag_va(0, frag)
            got = geo.frags(name, va)
            want = ((1 << width) - 1) & ~(1 << (geo.frag_bit(name, va)
                                               - geo.field[name][1]))
            if geo.frag_index(name, va) != frag or got != want:
                print("ptw_geometry: FAIL frags(%s, VA %#x) = %#x ≠ %#x"
                      % (name, va, got, want))
                return 1
    print("ptw_geometry: selfcheck PASS")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=None, help="仓库根（缺省 = 本文件上三级）")
    ap.add_argument("--selfcheck", action="store_true")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root).resolve() if args.root else \
        pathlib.Path(__file__).resolve().parents[3]
    if not args.selfcheck:
        ap.error("--selfcheck 必填")
    return _selfcheck(root)


if __name__ == "__main__":
    sys.exit(main())
