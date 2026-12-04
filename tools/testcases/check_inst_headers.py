#!/usr/bin/env python3
r"""check_inst_headers.py — `tests/inst/**/*.S` 头注释**最小字段集**门控（L1；m20-testcases-058）。

口径（用户 2026-12-04 裁定 N18 选 A）：头注释**只统一字段、尽量缩减、不引入生成器**。
`tests/inst.yaml` 是唯一真源，头注释不再重复 `id/file/profiles/level/requires`、
`opc/mask/value`、合法性、数据块、链接布局、用例/点号、覆盖率矩阵等字段。

每个 `.S` 首个 `.include` 之前的 `@@` 注释块必须满足：

  1. 前三个注释行**恰为**以下三个必填字段，顺序固定、各 1 行：
       `@@ id：<stem>.S — <助记符> <格式>`
           `<stem>` = 文件名（去 `.S`）。若 stem 是 `contracts/opcodes.yaml` 的 id，
           `<助记符> <格式>` 必须与合约的 `mnemonic`/`format` 一致；非 opcode 载体
           （`tests/inst.yaml` 已登记的非 id 载体）只要求 `<stem>.S — ` 后非空。
       `@@ 语义：<一句话>`
       `@@ 清单：` + 固定指针模板（`tests/inst.yaml` 五字段 + `inventory.md` 矩阵）。
  2. 三个字段各出现**恰一次**；之后只允许**不带字段标签**的自由注释行
     （人工说明/约束；如 `GAP（...）：` 或纯散文）。任何短字段标签行
     （`大类：`/`形式：`/`opc：`/`mask：`/`value：`/`合法性：`/`编码：`/`数据块：`/
     `链接布局：`/`用例：`/`失败点号`/`链例`/`探针：`/`边界`/`覆盖` 等）⇒ 红。

**不做生成、不比对正文**（不读 `.include` 之后内容）。

用法：
    python3 tools/testcases/check_inst_headers.py              # 门控（默认）
    python3 tools/testcases/check_inst_headers.py --root DIR   # 检查另一棵树
    python3 tools/testcases/check_inst_headers.py --selfcheck  # 干净基线 + 注入（可失败）
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
INST_REL = "tests/inst"
LIST_TEMPLATE = (
    "清单字段见 tests/inst.yaml（id/file/profiles/level/requires 唯一真源）；"
    "覆盖率矩阵见 tests/inst/inventory.md"
)
# 头注释只允许这三个字段名。
FIELDS = ("id", "语义", "清单")
FIELD_CAP = {
    "id": re.compile(r"^@@\s+id\s*[：:]\s*(.+)$"),
    "语义": re.compile(r"^@@\s+语义\s*[：:]\s*(.+)$"),
    "清单": re.compile(r"^@@\s+清单\s*[：:]\s*(.+)$"),
}
# 任何「短标签 + 冒号」都视为字段标签（白名单只有 FIELDS，另允许带括号的
# 人工说明前缀如 `GAP（...）：` —— 括号意味着不是机器字段名）。
LABEL_RE = re.compile(r"^@@\s+([^\s：:（(]{1,20})\s*[：:]")
ID_LINE_RE = re.compile(r"^@@\s+id\s*[：:]\s*([^\s]+\.S)\s*—\s*(.*)$")


def load_opcodes(root: Path) -> dict:
    path = root / "contracts/opcodes.yaml"
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return {item["id"]: item for item in data}


def header_comments(text: str) -> list[str]:
    """首个 `.include` 之前的注释行（只保留以 `@@` 开头的行）。"""
    out: list[str] = []
    for line in text.split("\n"):
        if ".include" in line:
            break
        if line.startswith("@@"):
            out.append(line.rstrip())
    return out


def check_text(rel: str, text: str, opcodes: dict) -> list[str]:
    errs: list[str] = []
    stem = Path(rel).name
    stem_id = stem[:-2]
    lines = header_comments(text)
    if len(lines) < 3:
        return [f"{rel}: 头注释不足 3 行（实际 {len(lines)}）"]

    # 1) 前三个字段顺序/内容
    for idx, field in enumerate(FIELDS):
        if idx >= len(lines):
            errs.append(f"{rel}: 缺少必填字段 `{field}`")
            continue
        if not FIELD_CAP[field].match(lines[idx]):
            errs.append(
                f"{rel}: 第 {idx + 1} 个注释行不是 `@@ {field}：...`（实际: {lines[idx][:60]}）"
            )

    # 2) 必填字段恰一次
    for field in FIELDS:
        hits = sum(1 for line in lines if FIELD_CAP[field].match(line))
        if hits != 1:
            errs.append(f"{rel}: 字段 `{field}` 出现 {hits} 次（要求恰 1 次）")

    # 3) id 内容
    m = ID_LINE_RE.match(lines[0]) if lines else None
    if not m:
        if lines:
            errs.append(f"{rel}: `id` 行不匹配 `<stem>.S — <助记符> <格式>`")
    else:
        got_stem, rest = m.group(1), m.group(2).strip()
        if got_stem != stem:
            errs.append(f"{rel}: `id` 的文件名 `{got_stem}` != 实际 `{stem}`")
        item = opcodes.get(stem_id)
        if item is not None:
            want = f'{item["mnemonic"]} {item["format"]}'
            if rest != want:
                errs.append(f"{rel}: `id` 内容 `{rest}` != 合约 `{want}`")
        elif not rest:
            errs.append(f"{rel}: 非 opcode 载体的 `id` 描述为空")

    # 4) 语义非空 + 清单固定模板
    sem = FIELD_CAP["语义"].match(lines[1]) if len(lines) > 1 else None
    if sem and not sem.group(1).strip():
        errs.append(f"{rel}: `语义` 为空")
    lst = FIELD_CAP["清单"].match(lines[2]) if len(lines) > 2 else None
    if lst and lst.group(1).strip() != LIST_TEMPLATE:
        errs.append(f"{rel}: `清单` 不是固定模板（实际: {lst.group(1).strip()[:80]}）")

    # 5) 3 字段之后不得出现字段标签
    for line in lines[3:]:
        lm = LABEL_RE.match(line)
        if lm:
            errs.append(f"{rel}: 出现白名单外字段标签 `{lm.group(1)}`")
    return errs


def iter_sources(root: Path):
    base = root / INST_REL
    for path in sorted(base.rglob("*.S")):
        yield path.relative_to(root).as_posix(), path


def check_tree(root: Path) -> tuple[list[str], int, int]:
    opcodes = load_opcodes(root)
    errs: list[str] = []
    nfiles = 0
    nlines = 0
    for rel, path in iter_sources(root):
        nfiles += 1
        text = path.read_text(encoding="utf-8")
        nlines += len(header_comments(text))
        errs.extend(check_text(rel, text, opcodes))
    return errs, nfiles, nlines


def _mutate_injections(text: str) -> list[tuple[str, str]]:
    """基于真实文件的注入样本（每条都必须可达 FAIL）。"""
    lines = text.split("\n")
    include_i = next(i for i, l in enumerate(lines) if ".include" in l)
    hdr = lines[:include_i]
    body = lines[include_i:]

    def rebuild(h):
        return "\n".join(h + body)

    idx = {f: next(i for i, l in enumerate(hdr) if FIELD_CAP[f].match(l)) for f in FIELDS}
    cases: list[tuple[str, str]] = []

    # 删必填字段（语义）
    h = [l for i, l in enumerate(hdr) if i != idx["语义"]]
    cases.append(("delete-semantic", rebuild(h)))

    # 加多余字段（大类）
    h = list(hdr)
    h.insert(idx["语义"], "@@ 大类：注入多余字段")
    cases.append(("extra-field", rebuild(h)))

    # 乱序（交换语义/清单）
    h = list(hdr)
    i, j = idx["语义"], idx["清单"]
    h[i], h[j] = h[j], h[i]
    cases.append(("reorder", rebuild(h)))

    # 清单模板漂移
    h = list(hdr)
    h[idx["清单"]] = "@@ 清单：tests/inst.yaml 是唯一真源"
    cases.append(("bad-template", rebuild(h)))

    # 多一个 id 字段
    h = list(hdr)
    h.insert(idx["清单"], "@@ id：dup.S — dup rrii")
    cases.append(("duplicate-id", rebuild(h)))
    return cases


def selfcheck() -> int:
    opcodes = load_opcodes(ROOT)
    sources = list(iter_sources(ROOT))
    if not sources:
        print("check-inst-headers: selfcheck FAIL（无 .S 载体）")
        return 1
    rel, path = sources[0]
    text = path.read_text(encoding="utf-8")

    base_errs = check_text(rel, text, opcodes)
    ok = True
    print(f"  [selfcheck] baseline: rc={1 if base_errs else 0} 期望 0 / {rel}")
    if base_errs:
        ok = False
        for e in base_errs:
            print(f"    - {e}")

    for name, mutated in _mutate_injections(text):
        errs = check_text(rel, mutated, opcodes)
        rc = 1 if errs else 0
        print(f"  [selfcheck] {name}: rc={rc} 期望 1 / 判据 {errs[0] if errs else '(无)'}")
        if rc != 1:
            ok = False

    print(f"check-inst-headers: selfcheck {'PASS' if ok else 'FAIL'}（{len(_mutate_injections(text)) + 1} 项）")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--root", type=Path, default=ROOT, help="检查另一棵树（默认仓库根）")
    ap.add_argument("--selfcheck", action="store_true", help="干净基线 + 注入自检")
    args = ap.parse_args()
    if args.selfcheck:
        return selfcheck()

    root = args.root.resolve()
    errs, nfiles, nlines = check_tree(root)
    if errs:
        for e in errs:
            print(f"[FAIL] {e}")
        print(f"check-inst-headers: FAIL（{len(errs)} 项，{nfiles} 文件，{nlines} 头注释行）")
        return 1
    print(f"check-inst-headers: OK（{nfiles} 文件，{nlines} 头注释行）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
