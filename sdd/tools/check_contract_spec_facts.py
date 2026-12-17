#!/usr/bin/env python3
"""check-contract-spec-facts: 契约↔spec↔yaml 的**内容级事实**双向比对 + 代码手抄区间扫描.

背景：现有门控只覆盖结构/溯源（`check-spec-refs`/`check-spec-drift`）
与各领域专用事实（`check_boot_contract.py`/`check-contract-relocs`/`check-fp-contract`
/`check-legality-invariants` 等），**没有**横切层保证「集合/区间/编号/位域/枚举/几何」
这类通用事实在 `sdd/spec/`、`sdd/contracts/`、`sdd/data/*.yaml` 与**代码里的手抄值**
之间一致。同一类漂移近期出现三次：`contract-see` 的 reserved cfx 集、`Kaiwu` 的
reserved 集、gem5 `cfxReserved()` 仍是 `35–61`（`ISS-m20-048`）。

本门控**不内置期望值**：两侧现场派生后做**关系断言**（集合相等 / 字典相等 /
片段相等 / 补集覆盖 0..N），期望值的唯一形态是「两侧抽取结果相等」。

A 类（可机械判，判红）：
  A1 运行模式编码 contract-see ↔ DADAO-12
  A2 reserved cfx 集 contract-see / + legality_rules + opcodes
                                                ↔ DADAO-12 ↔ Kaiwu 正文 ↔ 合约 派生
  A3 同步 cause 位图 contract-see ↔ DADAO-12 ↔ Kaiwu
  A4 退出码分段 contract-see ↔ Kaiwu
  A5 地址窗口几何 machine.yaml ↔ Kaiwu ↔ contract-see
  A6 PTE 位域 contract-see ↔ DADAO-12 /
  A7 异步源 cfxha 表 contract-see ↔ DADAO-12 / ↔ 合约分配
  A8 profile 能力 machine.yaml ↔ 合约 分配
  A9 代码手抄保留集      `hdl/**/*.patch`, `sim/{gem5,qemu}/**/*.patch`,
                         `toolchain/{llvm-project,musl,picolibc}/**/*.patch`,
                         `sim/**`, `sdd/flow/**`, `tdd/**`, `toolchain/{tools,tests}/**` 中的
                         `cfxReserved`/`IS_RESERVED` 谓词 ↔ 合约派生保留集

C 类（两侧冲突、待用户裁定，**只登记不判红**）：`assert_address_windows()` 现场打印。
历史/附录区（spec 各册附录、`.tao/archive/**`、`.tao/tasks/**`）**排除**在现行事实
之外，只统计豁免条数——历史值不得当现行值（reviewer 2026-11-29 误报的根因）。

扫描面（写死，完成区列明）：
  契约：`sdd/contracts/contract-see.md`（A 类正文；生成投影 contract-cfx-aliases.md
        仅作分配真源）；spec：`DADAO-12`、`Kaiwu`；yaml：`machine.yaml`、
        `legality_rules.yaml`、`opcodes.yaml`（分配表达式交叉引用）。
  代码：`hdl/**/*.patch` + `sim/{gem5,qemu}/**/*.patch`
        + `toolchain/{llvm-project,musl,picolibc}/**/*.patch`
        （只扫 `+` 新增行）、`sim/**`、`sdd/flow/**`、`tdd/**`、`toolchain/{tools,tests}/**`。
  排除：`.tao/archive/**`、`.tao/tasks/**`、`sdd/spec/`（非代码根，附录另计）、
        `docs/`、`.work/`、组件 README/changelog（非 `*.patch`）、本脚本自身。

豁免（`--strict` 关闭）：`CODE_EXEMPTIONS` 只允许「写者独占且他任务在修」的行为
定义，逐条带 issue 并打印；**新增手抄值不得加豁免**。豁免命不中只告警
（合入后应删行），不会静默扩大。

用法：
    python3 sdd/tools/check_contract_spec_facts.py [--root DIR] [--strict]
        [--strict-comments] [--emit-b-checklist PATH]
    python3 sdd/tools/check_contract_spec_facts.py --self-test

退出码：A 类断言失败 / 非豁免代码定义失败 / 自检有未达预期 ⇒ 1；否则 0。
C 类冲突与注记性提及（注释/文档里的旧值）默认不判红；`--strict-comments` 把
注记性提及的旧值也判红。
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from sdd.tools.cfx_allocation import (  # noqa: E402
    CFX_CODE_MAX,
    allocated_expr,
    parse_scalar_table,
    reserved_codes,
)

# ── 扫描面（写死；改动须同步完成区与任务书）─────────────────────────────────
CONTRACT_CFX = "sdd/contracts/contract-cfx-aliases.md"
CONTRACT_SEE = "sdd/contracts/contract-see.md"
DADAO12 = "sdd/spec/DADAO-12-SEE-主管系统运行环境.md"
KAIWU = "sdd/spec/Kaiwu-测试机运行环境.md"
MACHINE = "sdd/data/machine.yaml"
OPCODES = "sdd/data/opcodes.yaml"
LEGALITY = "sdd/data/legality_rules.yaml"

CODE_ROOTS = ("hdl", "sim", "sdd/flow", "tdd", "toolchain")
CODE_EXTS = frozenset({
    ".patch", ".py", ".sh", ".yaml", ".yml", ".toml",
    ".c", ".cc", ".hh", ".h", ".inc", ".scala", ".md",
})
# 代码根内仍排除的目录（生成/缓存/第三方）。sdd/spec/.tao/docs 不在代码根内。
CODE_EXCLUDE_PREFIXES = (
    "sim/__pycache__", "sdd/flow/__pycache__", "tdd/__pycache__",
    "toolchain/__pycache__",
)
# 组件补丁树只扫 `*.patch`（README/changelog/series 不是代码；与 `hdl/`
# 同一口径）。`sim/`、`toolchain/` 下的组件树随目录归位迁出。
COMPONENT_TREE_PREFIXES = (
    "hdl/",
    "sim/gem5/",
    "sim/qemu/",
    "toolchain/llvm-project/",
    "toolchain/musl/",
    "toolchain/picolibc/",
)
SELF_REL = "sdd/tools/check_contract_spec_facts.py"

# 临时豁免：仅限「写者独占、他任务在修」的行为定义。`--strict` 不读本表。
# 合入后若命不中，门控打印 STALE 告警（提醒删行），但不判红。
CODE_EXEMPTIONS = ()

# 契约正文覆盖表：每份契约的「本件 A 类」或「既有门控/叙述承担」落点。
# 14 份正文 + 生成投影逐条登记，避免「只扫了 contract-see」的静默漏扫。
CONTRACT_COVERAGE = (
    ("contract-see.md", "本件 A1–A9"),
    ("contract-isa.md", "check-rule-refs / check-opcodes-repro / validate-encoding / check-legality-invariants"),
    ("contract-elf.md", "check-contract-relocs（与 contract-dynlink 双向）"),
    ("contract-dynlink.md", "check-contract-relocs"),
    ("contract-fp.md", "check-fp-contract"),
    ("contract-linux-boot.md", "check-linux-boot-contract（三方）"),
    ("contract-syscall.md", "check-syscall-abi（参数 bank 表）+ B 类语义"),
    ("contract-abi.md", "B 类语义（寄存器/DataLayout；abi.yaml ↔ spec 人工）"),
    ("contract-tlb.md", "B 类语义 + tdd/arch/ptw 载体"),
    ("contract-cache.md", "B 类语义（cache 维护命令）"),
    ("contract-semihosting.md", "B 类语义（服务表/调用约定）"),
    ("contract-cfx-aliases.md", "生成投影；本件用作 A2 分配真源 + check-cfx-aliases"),
    ("contract-asm-list.md", "生成投影；check-asm-list-drift"),
    ("contract-asm.md", "check-asm-prose / check-asm-list"),
)

# B 类：只能人读的叙述/边界约定。每条 = (编号, 断言, 契约小节, spec 章节, 判断)。
B_ITEMS = (
    ("B1", "HSJU 与 R/W/X 正交（取指 X、读 R、写 W）", "contract-see §2",
     "DADAO-12 §2.2.5", "一致（叙述型）"),
    ("B2", "A/D 原子 OR 回写、clean/flush/invalid 差异", "contract-see §2",
     "DADAO-12 §2.2.5/§4.5", "一致（叙述型）"),
    ("B3", "异步进入不携带 cause_info 的理由与回源读法", "contract-see §6.3",
     "DADAO-12 §5.4", "一致（叙述型）"),
    ("B4", "退出码 monitor 段 bit5:4/bit3:0 语义", "contract-see §2",
     "Kaiwu §7.1", "一致（A4 只比区间；位域语义人工）"),
    ("B5", "Tiny BootROM 8 KiB 低于上游 64 KiB 下限的 profile 偏离",
     "contract-see §2", "Kaiwu §1.1", "一致（偏离已在 spec 注明）"),
    ("B6", "内核 IE 单旋钮 = 当前运行模式 monitor cg15 rc3", "contract-see §6.4",
     "DADAO-12 §5.4", "一致（叙述型）"),
    ("B7", "reserved cfx 触发 ILLI 的指令域由 SEE 定义", "contract-see §3",
     "SimRISC-11 §1", "一致（SimRISC-11 委托 DADAO-12）"),
    ("B8", "Vast 首张页表 1 个 512 MiB 超页的映射", "contract-see §2",
     "Kaiwu §6.3", "一致（人工核）"),
    ("B9", "cg6 空间描述各块 start/size/attr 取值", "contract-see §3",
     "DADAO-12 §3.7 + Kaiwu §1.1", "一致（测试机约定）"),
    ("B10", "DMA 与 D-cache 一致性责任划分", "contract-see §2",
     "DADAO-12 §4.8", "一致（叙述型）"),
)

_RANGE_RE = re.compile(r"(\d+)\s*[-–—]\s*(\d+)")
_HEX = re.compile(r"0x[0-9A-Fa-f][0-9A-Fa-f_]*")
_SIZE_RE = re.compile(r"(\d+)\s*(KiB|MiB|GiB|B)\b")
_CFX_TOKEN = re.compile(r"(?<![A-Za-z])cfx(?=ha\b|\d|_|\b)", re.I)
_RESERVED_CTX = re.compile(r"reserved|保留", re.I)
# cfxha 区间：左端点前不得紧贴字母/数字/下划线（排除 cg0-63 / rc48–61 / bit2-3）。
_CFX_RANGE_RE = re.compile(r"(?<![A-Za-z0-9_])(\d+)\s*[-–—]\s*(\d+)(?![A-Za-z0-9_])")


# ── 通用读取/切片 ────────────────────────────────────────────────────────────
def _read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def _slice(text: str, start_re: str, stop_re: str) -> tuple[int, list[str]] | None:
    """返回 (起始行号 1-based, 行列表)，从匹配 start_re 的行到下一个 stop_re 行前。"""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if start is None:
            if re.search(start_re, line):
                start = i
        elif re.search(stop_re, line):
            return start + 1, lines[start:i]
    if start is not None:
        return start + 1, lines[start:]
    return None


def _current_body(text: str) -> str:
    """去掉规范/契约的附录/变更记录：只保留现行正文。"""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^##\s*(附录|§7\b|§7[.、]|变更记录)", line):
            return "\n".join(lines[:i])
    return text


def _size_bytes(text: str) -> int:
    m = _SIZE_RE.search(text)
    if not m:
        raise ValueError(f"无法解析大小：{text!r}")
    value = int(m.group(1))
    return value * {"B": 1, "KiB": 1024, "MiB": 1024 ** 2, "GiB": 1024 ** 3}[m.group(2)]


def _hex_int(text: str) -> int:
    m = _HEX.search(text)
    if not m:
        raise ValueError(f"无法解析地址：{text!r}")
    return int(m.group(0).replace("_", ""), 16)


# ── 报告 ─────────────────────────────────────────────────────────────────────
@dataclass
class Report:
    checks: int = 0
    groups: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    c_conflicts: list[str] = field(default_factory=list)
    info_lines: list[str] = field(default_factory=list)
    strict_comments: bool = False
    strict: bool = False
    history_exempt: int = 0

    def info(self, msg: str) -> None:
        self.info_lines.append(msg)
        print(f"      {msg}")

    def check(self, group: str, desc: str, ok: bool, detail: str = "") -> None:
        if group not in self.groups:
            self.groups.append(group)
        self.checks += 1
        print(f"  [{'PASS' if ok else 'FAIL'}] {group} {desc}"
              + ("" if ok or not detail else f" — {detail}"))
        if not ok:
            self.failures.append(f"{group}: {desc} — {detail}")

    def conflict(self, cid: str, desc: str, left: str, right: str, note: str) -> None:
        line = f"{cid} {desc}: 契约侧={left} / spec 侧={right}（{note}）"
        self.c_conflicts.append(line)
        print(f"  [C-CONFLICT] {line}")


# ── A1 运行模式 ──────────────────────────────────────────────────────────────
def ext_run_modes_spec(text: str) -> dict[str, str]:
    got = _slice(text, r"^##\s*1\.\s", r"^##\s")
    if got is None:
        return {}
    out: dict[str, str] = {}
    for line in got[1]:
        m = re.match(r"\|\s*(0b[01]{2})\s*\|[^|]*\|\s*(user|jail|supv|hypv)\s*\|", line)
        if m:
            out[m.group(2)] = m.group(1)
    return out


def ext_run_modes_contract(text: str) -> dict[str, str]:
    body = _current_body(text)
    return {m.group(1): m.group(2) for m in re.finditer(
        r"`(user|jail|supv|hypv)`（`(0b[01]{2})`）", body)}


def assert_run_modes(root: Path, rep: Report) -> None:
    spec = ext_run_modes_spec(_read(root, DADAO12))
    con = ext_run_modes_contract(_read(root, CONTRACT_SEE))
    rep.info(f"A1 spec={spec}")
    rep.info(f"A1 contract={con}")
    rep.check("A1", "运行模式编码集合相等", bool(spec) and spec == con,
              f"spec={spec} contract={con}")


# ── A2 reserved cfx 集 ───────────────────────────────────────────────────────
def derived_reserved(root: Path) -> tuple[set[int], dict[str, int], str]:
    alloc = parse_scalar_table(_read(root, CONTRACT_CFX))
    return set(reserved_codes(alloc.values())), alloc, allocated_expr(alloc.values())


def ext_reserved_dadao_table(text: str) -> set[int]:
    got = _slice(text, r"^##\s*1\.\s", r"^##\s")
    out: set[int] = set()
    if got is None:
        return out
    for line in got[1]:
        m = re.match(r"\|\s*(\d+)\s*[-–]\s*(\d+)\s*\|\s*reserved\s*\|", line)
        if m:
            out |= set(range(int(m.group(1)), int(m.group(2)) + 1))
    return out


def ext_reserved_mentions(text: str, pattern: str) -> list[tuple[int, set[int]]]:
    """返回 [(行号, 集合)]；只收现行正文里的 `保留 cfx（<区间>）` 形态。"""
    body = _current_body(text)
    out: list[tuple[int, set[int]]] = []
    for i, line in enumerate(body.splitlines(), 1):
        for m in re.finditer(pattern, line, re.I):
            try:
                out.append((i, set(parse_reserved_text(m.group(1)))))
            except ValueError:
                continue
    return out


def parse_reserved_text(text: str) -> set[int]:
    text = text.replace("`", "")  # `6`–`14` 形式（反引号夹住编号）
    codes: set[int] = set()
    for m in _RANGE_RE.finditer(text):
        lo, hi = int(m.group(1)), int(m.group(2))
        if lo > hi or hi > CFX_CODE_MAX:
            raise ValueError(f"区间非法：{m.group(0)!r}")
        codes |= set(range(lo, hi + 1))
    for m in re.finditer(r"(?<![\d\-–—])(\d+)(?![\d\-–—])", text):
        code = int(m.group(1))
        if code <= CFX_CODE_MAX:
            codes.add(code)
    if not codes:
        raise ValueError(f"未解析到编号：{text!r}")
    return codes


def assert_reserved_cfx(root: Path, rep: Report) -> None:
    derived, alloc, alloc_expr = derived_reserved(root)
    rep.info(f"A2 合约 §1 派生：已分配 {sorted(alloc.values())} ⇒ reserved={_ranges(derived)}")

    spec_set = ext_reserved_dadao_table(_read(root, DADAO12))
    rep.info(f"A2 DADAO-12 §1 表={_ranges(spec_set)}")
    rep.check("A2", "DADAO-12 §1 reserved 表 == 合约派生", spec_set == derived,
              f"spec={_ranges(spec_set)} derived={_ranges(derived)}")

    for lineno, codes in ext_reserved_mentions(_read(root, KAIWU), r"保留\s*cfx(?:ha)?\s*[（(]([^）)]*)[)）]"):
        rep.info(f"A2 Kaiwu:{lineno}={_ranges(codes)}")
        rep.check("A2", f"Kaiwu:{lineno} 保留 cfx 集 == 合约派生", codes == derived,
                  f"spec={_ranges(codes)} derived={_ranges(derived)}")

    for lineno, codes in ext_reserved_mentions(
            _read(root, CONTRACT_SEE),
            r"(?:保留\s*cfx|reserved\s+cfxha)\s*[（(]([^）)]*)[)）]"):
        rep.info(f"A2 contract-see:{lineno}={_ranges(codes)}")
        rep.check("A2", f"contract-see:{lineno} 保留集 == 合约派生", codes == derived,
                  f"contract={_ranges(codes)} derived={_ranges(derived)}")

    rules = yaml.safe_load(_read(root, LEGALITY))
    rule = next((r for r in rules["rules"] if r.get("id") == "encode_cfx_reserved"), None)
    if rule is None:
        rep.check("A2", "legality_rules.encode_cfx_reserved 存在", False, "规则缺失")
        return
    m = re.search(r"保留[^（(]*[（(]([^）)]*)[)）]", rule.get("description") or "")
    legal_set = parse_reserved_text(m.group(1)) if m else set()
    rep.info(f"A2 legality_rules={_ranges(legal_set)}")
    rep.check("A2", "legality_rules reserved 集 == 合约派生", legal_set == derived,
              f"legality={_ranges(legal_set)} derived={_ranges(derived)}")

    opcodes = yaml.safe_load(_read(root, OPCODES))
    trap = next((e for e in opcodes if e.get("id") == "trap_ciii_cfx"), None)
    legal = (trap or {}).get("legality") or []
    rep.info(f"A2 opcodes trap_ciii_cfx.legality={legal}")
    rep.check("A2", "opcodes legality 表达式 == 合约派生 allocated_expr",
              legal == [alloc_expr], f"opcodes={legal} derived=[{alloc_expr!r}]")


def _ranges(codes: set[int]) -> str:
    runs: list[str] = []
    start = prev = None
    for c in sorted(codes):
        if start is None:
            start = prev = c
        elif c == prev + 1:
            prev = c
        else:
            runs.append(str(start) if start == prev else f"{start}-{prev}")
            start = prev = c
    if start is not None:
        runs.append(str(start) if start == prev else f"{start}-{prev}")
    return ",".join(runs)


# ── A3 cause 位图 ────────────────────────────────────────────────────────────
def ext_cause_contract(text: str) -> dict[str, int]:
    got = _slice(text, r"^###\s*§6\.1\b", r"^###\s")
    out: dict[str, int] = {}
    if got is None:
        return out
    for line in got[1]:
        m = re.match(r"\|\s*`1\s*<<\s*(\d+)`\s*\|\s*`([A-Z][A-Z0-9_]*)`\s*\|", line)
        if m:
            out[m.group(2)] = int(m.group(1))
    return out


def ext_cause_spec(text: str) -> tuple[dict[str, int], set[int]]:
    got = _slice(text, r"^###\s*3\.5\b", r"^###\s")
    if got is None:
        return {}, set()
    body = "\n".join(got[1])
    defined = {name: int(bit) for bit, name in
               re.findall(r"`1<<(\d+)\s+([A-Z][A-Z0-9_]*)`", body)}
    reserved: set[int] = set()
    m = re.search(r"`1<<(\d+)`–`1<<(\d+)`、`1<<(\d+)`\s*保留", body)
    if m:
        reserved |= set(range(int(m.group(1)), int(m.group(2)) + 1))
        reserved.add(int(m.group(3)))
    return defined, reserved


def ext_cause_kaiwu(text: str) -> dict[str, int]:
    got = _slice(text, r"^###\s*7\.1\b", r"^###\s")
    out: dict[str, int] = {}
    if got is None:
        return out
    for line in got[1]:
        m = re.match(r"\|\s*(\d+)\s*\|[^|]*\|\s*`bit3:0=(\d+)`\s*\|\s*`([A-Z][A-Z0-9_]*)`\s*\|", line)
        if m and int(m.group(1)) == int(m.group(2)):
            out[m.group(3)] = int(m.group(2))
    return out


def assert_cause_bitmap(root: Path, rep: Report) -> None:
    con = ext_cause_contract(_read(root, CONTRACT_SEE))
    spec, reserved = ext_cause_spec(_read(root, DADAO12))
    kai = ext_cause_kaiwu(_read(root, KAIWU))
    rep.info(f"A3 contract-see §6.1={con}")
    rep.info(f"A3 DADAO-12 §3.5={spec} reserved_bits={sorted(reserved)}")
    rep.info(f"A3 Kaiwu §7.1={kai}")
    rep.check("A3", "contract-see §6.1 == DADAO-12 §3.5 同步 cause 表", con == spec,
              f"contract={con} spec={spec}")
    union = set(con.values()) | set(spec.values()) | reserved
    rep.check("A3", "cause 定义位 ∪ 保留位 == [15:0] 全覆盖且不交",
              union == set(range(16)) and not (set(con.values()) & reserved),
              f"union={sorted(union)} reserved={sorted(reserved)}")
    expected_kai = {k: v for k, v in con.items() if k != "PTWFAULT"}
    rep.check("A3", "Kaiwu §7.1 monitor 位索引 == 契约表去掉 PTWFAULT", kai == expected_kai,
              f"kaiwu={kai} expected={expected_kai}")
    m = re.search(r"`PTWFAULT`（`1<<(\d+)`，低位索引 `0x([0-9A-Fa-f]+)`）",
                  _current_body(_read(root, KAIWU)))
    rep.check("A3", "Kaiwu PTWFAULT = 1<<15 且低位索引 0xF",
              bool(m) and int(m.group(1)) == 15 and int(m.group(2), 16) == 15,
              f"match={m.groups() if m else None}")


# ── A4 退出码分段 ────────────────────────────────────────────────────────────
def ext_exit_kaiwu(text: str) -> list[tuple[int, int]]:
    got = _slice(text, r"^###\s*7\.1\b", r"^###\s")
    out: list[tuple[int, int]] = []
    if got is None:
        return out
    for line in got[1]:
        m = re.match(r"\|\s*`(0x[0-9A-Fa-f]{2})`(?:\s*[–-]\s*`(0x[0-9A-Fa-f]{2})`)?\s*\|", line)
        if m:
            lo = int(m.group(1), 16)
            hi = int(m.group(2), 16) if m.group(2) else lo
            out.append((lo, hi))
    return out


def ext_exit_contract(text: str) -> list[tuple[int, int]]:
    m = re.search(
        r"guest PASS `(0x[0-9A-Fa-f]{2})`；guest FAIL `(0x[0-9A-Fa-f]{2})`–`(0x[0-9A-Fa-f]{2})`"
        r"[^；]*；其它 cfx `(0x[0-9A-Fa-f]{2})`–`(0x[0-9A-Fa-f]{2})`；"
        r"monitor `(0x[0-9A-Fa-f]{2})`–`(0x[0-9A-Fa-f]{2})`",
        _current_body(text))
    if not m:
        return []
    v = [int(x, 16) for x in m.groups()]
    return [(v[0], v[0]), (v[1], v[2]), (v[3], v[4]), (v[5], v[6])]


def assert_exit_codes(root: Path, rep: Report) -> None:
    spec = ext_exit_kaiwu(_read(root, KAIWU))
    con = ext_exit_contract(_read(root, CONTRACT_SEE))
    rep.info(f"A4 Kaiwu §7.1={[(hex(a), hex(b)) for a, b in spec]}")
    rep.info(f"A4 contract-see §2={[(hex(a), hex(b)) for a, b in con]}")
    rep.check("A4", "退出码四段（值/范围）逐个相等", bool(spec) and spec == con,
              f"kaiwu={spec} contract={con}")
    contiguous = bool(spec) and spec == sorted(spec) and spec[0] == (0, 0) \
        and spec[-1] == (0xC0, 0xFF) \
        and all(spec[i][1] + 1 == spec[i + 1][0] for i in range(len(spec) - 1))
    rep.check("A4", "四段连续覆盖 0x00–0xFF 且不重叠", contiguous, f"segments={spec}")


# ── A5 地址窗口几何 ─────────────────────────────────────────────────────────
def ext_kaiwu_regions(text: str) -> dict[str, dict[str, tuple[int, int, int | None]]]:
    out: dict[str, dict[str, tuple[int, int, int | None]]] = {}
    profile = None
    for line in text.splitlines():
        m = re.match(r"^\*\*`Kaiwu-(Tiny|Vast)`\*\*\s*$", line)
        if m:
            profile = m.group(1).lower()
            out[profile] = {}
            continue
        if profile is None:
            continue
        if line.startswith("- ") or line.startswith("## ") or line.startswith("---"):
            profile = None
            continue
        m = re.match(r"\|\s*\*\*([^*]+)\*\*\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", line)
        if not m:
            continue
        name = m.group(1).strip()
        start_txt, size_txt = m.group(2), m.group(3)
        try:
            start_cell = start_txt.replace("`", "")
            start = _hex_int(start_cell) if "0x" in start_cell.lower() else \
                int(re.match(r"\d+", start_cell).group(0))
            size = _size_bytes(size_txt)
        except (ValueError, AttributeError):
            continue
        reset = None
        rm = re.search(r"复位向量\s*=\s*起始\s*=\s*`(0x[0-9A-Fa-f_]+)`", line)
        if rm:
            reset = int(rm.group(1).replace("_", ""), 16)
        out[profile][name] = (start, size, reset)
    return out


def ext_contract_bootrom(text: str) -> dict[str, tuple[int, int]]:
    """contract-see 的 BootROM 大小 + 复位向量（line 35 形态）。"""
    body = _current_body(text)
    out: dict[str, tuple[int, int]] = {}
    for profile in ("Tiny", "Vast"):
        m = re.search(rf"`Kaiwu-{profile}`\s*(\d+\s*KiB)（`(0x[0-9A-Fa-f_]+)`", body)
        if not m:
            continue
        out[profile.lower()] = (_size_bytes(m.group(1)),
                                int(m.group(2).replace("_", ""), 16))
    rm = re.search(r"复位向量两 profile 均为 `(0x[0-9A-Fa-f_]+)`", body)
    if rm:
        reset = int(rm.group(1).replace("_", ""), 16)
        for key in out:
            out[key] = (out[key][0], reset)
    return out


def ext_contract_profile_line(text: str) -> dict[str, int]:
    """contract-see line 36 的 Tiny SRAM / hmon 大小（C 类判定用）。"""
    body = _current_body(text)
    out: dict[str, int] = {}
    m = re.search(r"`Kaiwu-Tiny`\s*为\s*BootROM\s*(\d+\s*KiB)\s*\+\s*SRAM\s*(\d+\s*MiB)", body)
    if m:
        out["tiny_bootrom"] = _size_bytes(m.group(1))
        out["tiny_sram"] = _size_bytes(m.group(2))
    m = re.search(r"\*\*hmon SRAM\s*(\d+\s*KiB)[^*]*\*\*", body)
    if m:
        out["tiny_hmon"] = _size_bytes(m.group(1))
    m = re.search(r"`Kaiwu-Vast`\s*为\s*BootROM\s*(\d+\s*KiB)\s*\+\s*PA RAM\s*(\d+\s*GiB)", body)
    if m:
        out["vast_bootrom"] = _size_bytes(m.group(1))
        out["vast_ram"] = _size_bytes(m.group(2))
    return out


def assert_address_windows(root: Path, rep: Report) -> None:
    kai = ext_kaiwu_regions(_read(root, KAIWU))
    con_boot = ext_contract_bootrom(_read(root, CONTRACT_SEE))
    con = ext_contract_profile_line(_read(root, CONTRACT_SEE))
    mach = yaml.safe_load(_read(root, MACHINE))["profiles"]

    def mval(profile: str, key: str, field: str) -> int:
        return int(mach[profile][key][field])

    # 先把两侧抽取值打印出来（现场证据）。
    for prof, region, key in (
        ("tiny", "BootROM", "bootrom"), ("tiny", "SRAM", "ram"),
        ("vast", "BootROM", "bootrom"), ("vast", "PA RAM", "ram"),
    ):
        reg = kai.get(prof, {}).get(region)
        rep.info(f"A5 Kaiwu {prof}.{region}={reg} machine.{key}="
                 f"base={mval(prof, key, 'base')} size={mval(prof, key, 'size')}")

    ok = True
    ok &= _eq(rep, "A5", "tiny BootROM 起始", mval("tiny", "bootrom", "base"),
              kai["tiny"]["BootROM"][0])
    ok &= _eq(rep, "A5", "tiny BootROM 大小", mval("tiny", "bootrom", "size"),
              kai["tiny"]["BootROM"][1])
    ok &= _eq(rep, "A5", "tiny SRAM 起始", mval("tiny", "ram", "base"),
              kai["tiny"]["SRAM"][0])
    ok &= _eq(rep, "A5", "tiny SRAM 大小", mval("tiny", "ram", "size"),
              kai["tiny"]["SRAM"][1])
    ok &= _eq(rep, "A5", "vast BootROM 起始", mval("vast", "bootrom", "base"),
              kai["vast"]["BootROM"][0])
    ok &= _eq(rep, "A5", "vast BootROM 大小", mval("vast", "bootrom", "size"),
              kai["vast"]["BootROM"][1])
    ok &= _eq(rep, "A5", "vast PA RAM 起始", mval("vast", "ram", "base"),
              kai["vast"]["PA RAM"][0])
    ok &= _eq(rep, "A5", "vast PA RAM 大小", mval("vast", "ram", "size"),
              kai["vast"]["PA RAM"][1])
    ok &= _eq(rep, "A5", "tiny reset_pc == Kaiwu 复位向量",
              mval("tiny", "bootrom", "reset_pc"), kai["tiny"]["BootROM"][2])
    ok &= _eq(rep, "A5", "vast reset_pc == Kaiwu 复位向量",
              mval("vast", "bootrom", "reset_pc"), kai["vast"]["BootROM"][2])

    rep.info(f"A5 contract-see BootROM/reset={con_boot}")
    for prof in ("tiny", "vast"):
        if prof in con_boot:
            ok &= _eq(rep, "A5", f"contract-see {prof} BootROM 大小",
                      con_boot[prof][0], mval(prof, "bootrom", "size"))
            ok &= _eq(rep, "A5", f"contract-see {prof} 复位向量",
                      con_boot[prof][1], mval(prof, "bootrom", "reset_pc"))
    rep.info(f"A5 contract-see line36 profile values={con}")

    # C 类：Tiny SRAM / hmon SRAM 大小两侧冲突 ⇒ 只登记。
    if "tiny_sram" in con and con["tiny_sram"] != kai["tiny"]["SRAM"][1]:
        rep.conflict("C1", "contract-see §2 Kaiwu-Tiny SRAM 大小",
                     str(con["tiny_sram"]), str(kai["tiny"]["SRAM"][1]),
                     f"machine.yaml tiny.ram.size={mval('tiny', 'ram', 'size')}；待裁定")
    if "tiny_hmon" in con and con["tiny_hmon"] != kai["tiny"]["hmon SRAM"][1]:
        rep.conflict("C2", "contract-see §2 Kaiwu-Tiny hmon SRAM 大小",
                     str(con["tiny_hmon"]), str(kai["tiny"]["hmon SRAM"][1]),
                     "待裁定")


def _eq(rep: Report, group: str, desc: str, actual: int | None, expected: int | None) -> bool:
    ok = actual == expected and actual is not None
    rep.check(group, desc, ok, f"actual={actual} expected={expected}")
    return ok


# ── A6 PTE 位域 ─────────────────────────────────────────────────────────────
def ext_pte_contract(text: str) -> dict[str, object]:
    body = _current_body(text)
    pte_line = next((ln for ln in body.splitlines()
                     if "HSJU[63:60]" in ln and "PPN[55:16]" in ln), "")
    out: dict[str, object] = {}
    m = re.search(r"HSJU\[(\d+):(\d+)\]", pte_line)
    if m:
        out["HSJU"] = (int(m.group(1)), int(m.group(2)))
    m = re.search(r"PPN\[(\d+):(\d+)\]", pte_line)
    if m:
        out["PPN"] = (int(m.group(1)), int(m.group(2)))
    m = re.search(r"SPF/GPF\[(\d+):(\d+)\]", pte_line)
    if m:
        out["SPF"] = (int(m.group(1)), int(m.group(2)))
    m = re.search(r"flags\s*`?\[(\d+):(\d+)\]`?\s*（`([^`]+)`）", pte_line)
    if m:
        out["flags_range"] = (int(m.group(1)), int(m.group(2)))
        names = [n for n in m.group(3).split("/") if n]
        out["flags"] = {name: i for i, name in enumerate(names)}
    return out


def ext_pte_spec(text: str, heading: str) -> dict[str, object]:
    got = _slice(text, heading, r"^####\s|^###\s|^##\s")
    out: dict[str, object] = {}
    if got is None:
        return out
    for line in got[1]:
        m = re.match(r"\|\s*bits?\[(\d+):(\d+)\]\s*\|[^|]*\|\s*([A-Z]+)\s*\|", line)
        if m:
            out[m.group(3)] = (int(m.group(1)), int(m.group(2)))
            continue
        m = re.match(r"\|\s*bit(\d+)\s*\|[^|]*\|\s*([A-Z]+)\s*\|", line)
        if m:
            out[m.group(2)] = int(m.group(1))
    return out


def assert_pte_fields(root: Path, rep: Report) -> None:
    con = ext_pte_contract(_read(root, CONTRACT_SEE))
    l1 = ext_pte_spec(_read(root, DADAO12), r"^####\s*2\.2\.3\b")
    l2 = ext_pte_spec(_read(root, DADAO12), r"^####\s*2\.2\.4\b")
    rep.info(f"A6 contract-see={con}")
    rep.info(f"A6 DADAO-12 §2.2.3 L1={l1}")
    rep.info(f"A6 DADAO-12 §2.2.4 L2={l2}")

    for name in ("HSJU", "PPN"):
        rep.check("A6", f"L1 {name} 位域 == 契约", l1.get(name) == con.get(name),
                  f"spec={l1.get(name)} contract={con.get(name)}")
        rep.check("A6", f"L2 {name} 位域 == 契约", l2.get(name) == con.get(name),
                  f"spec={l2.get(name)} contract={con.get(name)}")
    rep.check("A6", "L1 SPF 位域 == 契约 SPF/GPF", l1.get("SPF") == con.get("SPF"),
              f"spec={l1.get('SPF')} contract={con.get('SPF')}")
    rep.check("A6", "L2 GPF 位域 == 契约 SPF/GPF", l2.get("GPF") == con.get("SPF"),
              f"spec={l2.get('GPF')} contract={con.get('SPF')}")

    flags = con.get("flags") or {}
    for name, bit in flags.items():
        bit = int(bit)  # type: ignore[arg-type]
        spec_bit = l1.get(name)
        if name == "SP":
            spec_bit = l1.get("SP", l1.get("SP"))
        rep.check("A6", f"flags {name}@bit{bit} == L1", spec_bit == bit,
                  f"L1={spec_bit} contract={bit}")
    rep.check("A6", "flags 位域范围 [7:0] == L1 八位",
              con.get("flags_range") == (7, 0) and
              set(flags.values()) == set(range(8)),
              f"range={con.get('flags_range')} flags={flags}")


# ── A7 异步源 cfxha ─────────────────────────────────────────────────────────
_ASYNC_SRC_NAMES = ("TIMER", "PMEM_DMA", "BLK", "UART")
_ASYNC_PAIR_RE = re.compile(r"`?(TIMER|PMEM_DMA|BLK|UART)`?\s*[=⇒]\s*(\d+)")


def ext_async_pairs(text: str) -> dict[str, int]:
    body = _current_body(text)
    out: dict[str, int] = {}
    for m in _ASYNC_PAIR_RE.finditer(body):
        name, code = m.group(1), int(m.group(2))
        if code <= CFX_CODE_MAX:
            out.setdefault(name, code)
    return out


def _incomplete_async_lines(text: str) -> list[tuple[int, list[str]]]:
    """同一行登记 ≥2 个异步源时，必须四源齐全（防只删一处留下残缺清单）。"""
    bad: list[tuple[int, list[str]]] = []
    for lineno, line in enumerate(_current_body(text).splitlines(), 1):
        got = [m.group(1) for m in _ASYNC_PAIR_RE.finditer(line)]
        if len(got) >= 2 and set(got) != set(_ASYNC_SRC_NAMES):
            bad.append((lineno, got))
    return bad


def assert_async_sources(root: Path, rep: Report) -> None:
    spec = ext_async_pairs(_read(root, DADAO12))
    con = ext_async_pairs(_read(root, CONTRACT_SEE))
    rep.info(f"A7 DADAO-12={spec}")
    rep.info(f"A7 contract-see={con}")
    rep.check("A7", "TIMER/PMEM_DMA/BLK/UART 源 cfxha 相同", bool(spec) and spec == con,
              f"spec={spec} contract={con}")
    _, alloc, _ = derived_reserved(root)
    expected = {"TIMER": alloc.get("hart"), "PMEM_DMA": alloc.get("pmem"),
                "BLK": alloc.get("blk"), "UART": alloc.get("uart")}
    rep.check("A7", "异步源 cfxha == 合约 §1 的 hart/pmem/blk/uart", spec == expected,
              f"spec={spec} expected={expected}")
    for label, rel in (("DADAO-12", DADAO12), ("contract-see", CONTRACT_SEE)):
        bad = _incomplete_async_lines(_read(root, rel))
        rep.check("A7", f"{label} 多源同行异步源清单完整", not bad,
                  f"残缺行={bad}")


# ── A8 profile 能力 ↔ 合约分配 ─────────────────────────────────────────────
def assert_profile_caps(root: Path, rep: Report) -> None:
    _, alloc, _ = derived_reserved(root)
    codes = set(alloc.values())
    mach = yaml.safe_load(_read(root, MACHINE))["profiles"]
    name_to_code = {"umon": alloc.get("umon"), "smon": alloc.get("smon"),
                    "hmon": alloc.get("hmon"), "ptw": alloc.get("ptw"),
                    "cache": alloc.get("cache")}
    for prof in ("tiny", "vast", "user"):
        # 0.8.1 删除 cfx_llc ⇒ 任何 profile 都不得声明 llc 能力（无对应分配）。
        rep.check("A8", f"{prof}.llc=False（合约无 cfx_llc 分配）",
                  not mach[prof]["capabilities"].get("llc", False),
                  f"llc={mach[prof]['capabilities'].get('llc')}")
    for prof in ("tiny", "vast"):
        caps = mach[prof]["capabilities"]
        for cap, code in name_to_code.items():
            # 能力为 true ⇒ 该 cfx 必须在合约里有分配（反向不成立：
            # tiny 未实现已分配 cfx 是 profile 约定，不是分配漂移）。
            rep.check("A8", f"{prof}.{cap}={int(bool(caps[cap]))}（true ⇒ cfx{code} 已分配）",
                      (not caps[cap]) or (code in codes),
                      f"cap={caps[cap]} code={code} allocated={code in codes}")
            if prof == "vast":
                rep.check("A8", f"vast.{cap} 能力 == cfx{code} 已分配",
                          bool(caps[cap]) == (code in codes),
                          f"cap={caps[cap]} code={code} allocated={code in codes}")


# ── A9 代码手抄保留集 ───────────────────────────────────────────────────────
_PAIR_RE = re.compile(
    r"[()\s]*(?P<v1>[A-Za-z_]\w*)\s*\)*\s*(?P<op1>>=|>)\s*(?P<n1>\d+)(?:\.U)?\s*\)*"
    r"\s*(?:&&|\band\b)\s*[()\s]*(?P<v2>[A-Za-z_]\w*)\s*\)*\s*"
    r"(?P<op2><=|<)\s*(?P<n2>\d+)(?:\.U)?"
)
_SINGLE_RE = re.compile(r"[()\s]*(?P<v>[A-Za-z_]\w*)\s*\)*\s*==\s*(?P<n>\d+)(?:\.U)?")
_DERIVE_RE = re.compile(r"cfxAllocated|cfx_allocation|cfx_alloc|load_allocated|allocated_expr")
_RETURN_DERIVE = re.compile(r"\breturn\b[^;]*(?:reserved|RESERVED)", re.I)
_DEF_RE = re.compile(
    r"(?:\bbool\b|\bint\b|\bunsigned\b|\bvoid\b|\bstatic\b|\binline\b|\bconstexpr\b|"
    r"\bdef\b|\bval\b|#define\b)[^;{}\n]{0,120}?"
    r"\b(?P<name>\w*(?:[Rr]eserved|RESERVED)\w*)\s*\("
)


def _comment_start(ext: str) -> tuple[str, ...]:
    if ext in (".py", ".sh", ".yaml", ".yml", ".toml"):
        return ("#",)
    if ext in (".c", ".cc", ".hh", ".h", ".inc", ".scala", ".patch"):
        return ("//", "/*", "*")
    return ()


def _is_reserved_mention(line: str) -> bool:
    return bool(_CFX_TOKEN.search(line) and _RESERVED_CTX.search(line))


def _iter_lines(text: str, ext: str) -> list[tuple[int, str, bool]]:
    """[(1-based 行号, 文本, 是否注释/文档行)]；`.patch` 只取 `+` 新增行。"""
    out: list[tuple[int, str, bool]] = []
    markers = _comment_start(ext)
    for i, raw in enumerate(text.splitlines(), 1):
        if ext == ".patch":
            if not raw.startswith("+") or raw.startswith("+++"):
                continue
            body = raw[1:]
        else:
            body = raw
        stripped = body.lstrip()
        is_comment = ext == ".md" or any(stripped.startswith(c) for c in markers) or \
            stripped.startswith("<!--")
        out.append((i, body, is_comment))
    return out


def _parse_intervals(fragment: str) -> tuple[set[int], int]:
    """返回 (编号集合, 首个匹配位置)；只认 `v >= lo && v <= hi` 与 `v == n`。"""
    found: set[int] = set()
    first = -1
    for m in _PAIR_RE.finditer(fragment):
        if m.group("v1") != m.group("v2"):
            continue
        lo = int(m.group("n1")) + (1 if m.group("op1") == ">" else 0)
        hi = int(m.group("n2")) - (1 if m.group("op2") == "<" else 0)
        if lo > hi or hi > CFX_CODE_MAX:
            continue
        found |= set(range(lo, hi + 1))
        if first < 0:
            first = m.start()
    for m in _SINGLE_RE.finditer(fragment):
        code = int(m.group("n"))
        if code <= CFX_CODE_MAX:
            found.add(code)
            if first < 0:
                first = m.start()
    return found, first


@dataclass
class CodeScan:
    files: int = 0
    definitions: int = 0
    derived: list[str] = field(default_factory=list)
    violations: list[tuple[str, int, set[int]]] = field(default_factory=list)
    unverifiable: list[tuple[str, int]] = field(default_factory=list)
    exempted: list[tuple[str, int, set[int], dict]] = field(default_factory=list)
    stale_exemptions: list[dict] = field(default_factory=list)
    prose_hits: int = 0
    prose_stale: list[tuple[str, int, str]] = field(default_factory=list)


def _iter_code_files(root: Path):
    for base in CODE_ROOTS:
        base_dir = root / base
        if not base_dir.is_dir():
            continue
        for path in sorted(base_dir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if rel == SELF_REL or any(rel.startswith(p) for p in CODE_EXCLUDE_PREFIXES):
                continue
            if path.suffix not in CODE_EXTS:
                continue
            if any(rel.startswith(p) for p in COMPONENT_TREE_PREFIXES) \
                    and path.suffix != ".patch":
                continue
            yield path, rel


def scan_code(root: Path, rep: Report, derived: set[int], allocations: dict[str, int]) -> CodeScan:
    scan = CodeScan()
    for path, rel in _iter_code_files(root):
        scan.files += 1
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        ext = path.suffix
        lines = _iter_lines(text, ext)
        used: set[int] = set()

        # 1) 行为定义：`<类型> <cfx*Reserved>(...)` 形式的谓词。
        #    只认“定义名本身 = cfx + reserved”，避免把普通 reserved 注释/字段
        #    旁边的数值比较误当 cfx 保留集（曾产生 30+ 假阳性）。
        seen_defs: set[str] = set()
        code_lines = [(ln, body) for ln, body, jc in lines if not jc]
        for k in range(len(code_lines)):
            probe = " ".join(piece.strip() for _, piece in code_lines[k:k + 3])
            match = _DEF_RE.search(probe)
            if not match or "cfx" not in match.group("name").lower():
                continue
            lname = match.group("name").lower()
            if not (lname.endswith("reserved") or lname.startswith("isreserved")):
                continue
            if match.group("name") in seen_defs:
                continue
            window = code_lines[k:k + 3]
            def_lineno = next((ln for ln, body in window
                               if match.group("name") in body), code_lines[k][0])
            start_lineno = def_lineno
            if start_lineno in used:
                continue
            raw_index = next(i for i, (ln, _, _) in enumerate(lines) if ln == start_lineno)
            fragment_parts: list[str] = []
            for j in range(raw_index, min(raw_index + 16, len(lines))):
                _, body, jc = lines[j]
                if jc:
                    continue
                piece = body.strip().rstrip("\\").strip()
                if not piece:
                    if fragment_parts:
                        break
                    continue
                fragment_parts.append(piece)
                if piece.endswith(";") or piece.endswith("}"):
                    break
            found, _ = _parse_intervals(" ".join(fragment_parts))
            if not found:
                joined = " ".join(fragment_parts)
                if _DERIVE_RE.search(joined) or _RETURN_DERIVE.search(joined):
                    seen_defs.add(match.group("name"))
                    scan.derived.append(f"{rel}:{start_lineno}")
                elif re.search(r"\breturn\b", joined):
                    # 有 return 却既读不出区间、也没派生标记 ⇒ 无法核验（fail-closed）。
                    seen_defs.add(match.group("name"))
                    scan.definitions += 1
                    scan.unverifiable.append((rel, start_lineno))
                continue
            seen_defs.add(match.group("name"))
            used.add(start_lineno)
            scan.definitions += 1
            if found == derived:
                continue
            exemption = next((e for e in CODE_EXEMPTIONS
                              if e["path"] == rel and not rep.strict), None)
            if exemption:
                scan.exempted.append((rel, start_lineno, found, exemption))
            else:
                scan.violations.append((rel, start_lineno, found))

        # 2) 注记性提及：注释/文档里同时出现 cfx 与 reserved/保留 的区间。
        for lineno, body, is_comment in lines:
            if lineno in used or not _is_reserved_mention(body):
                continue
            for m in _CFX_RANGE_RE.finditer(body):
                lo, hi = int(m.group(1)), int(m.group(2))
                if hi > CFX_CODE_MAX or lo > hi:
                    continue
                scan.prose_hits += 1
                bad = sorted(c for c in range(lo, hi + 1) if c in allocations)
                if bad:
                    scan.prose_stale.append((rel, lineno, m.group(0)))
    return scan


def assert_code_literals(root: Path, rep: Report) -> CodeScan:
    derived, alloc, _ = derived_reserved(root)
    scan = scan_code(root, rep, derived, set(alloc.values()))
    matched = {e["path"] for _, _, _, e in scan.exempted}
    scan.stale_exemptions = [e for e in CODE_EXEMPTIONS if e["path"] not in matched]
    rep.info(f"A9 扫描文件 {scan.files} 个；行为定义 {scan.definitions} 条；"
             f"派生自 X {len(scan.derived)} 条；注记性提及 {scan.prose_hits} 处")
    rep.info(f"A9 合约派生 reserved={_ranges(derived)}")
    for rel, lineno, found in scan.violations:
        rep.check("A9", f"{rel}:{lineno} 手抄保留集 == 合约派生", False,
                  f"found={_ranges(found)} derived={_ranges(derived)}")
    for rel, lineno in scan.unverifiable:
        rep.check("A9", f"{rel}:{lineno} 保留谓词无法核验（无区间/无派生标记）", False,
                  "return 既非数值谓词也未读 cfx_allocation")
    for rel, lineno, found, ex in scan.exempted:
        rep.info(f"A9 豁免 {rel}:{lineno} found={_ranges(found)} [{ex['issue']}]")
    for ex in scan.stale_exemptions:
        rep.info(f"A9 STALE 豁免未命中：{ex['path']}（{ex['issue']}；合入后请删行）")
    if not scan.violations and not scan.unverifiable:
        rep.check("A9", "无可执行手抄保留集不一致", True)
    if scan.prose_stale:
        rep.info(f"A9 注记性旧值 {len(scan.prose_stale)} 处（默认仅提示；"
                 f"--strict-comments 判红）")
        for rel, lineno, frag in scan.prose_stale[:12]:
            rep.info(f"A9   {rel}:{lineno} {frag}")
        if rep.strict_comments:
            rep.check("A9", "注记性提及的旧值（--strict-comments）", False,
                      f"{len(scan.prose_stale)} 处，如 {scan.prose_stale[0][0]}:"
                      f"{scan.prose_stale[0][1]}")
    return scan


# ── 历史/附录区豁免计数 ─────────────────────────────────────────────────────
def count_history(root: Path) -> tuple[int, int]:
    """返回 (非代码历史材料命中, spec 附录命中) 的行数。"""
    hits_other = 0
    for sub in (".tao/archive", ".tao/tasks"):
        d = root / sub
        if not d.is_dir():
            continue
        for path in d.rglob("*.md"):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                if _is_reserved_mention(line) and _CFX_RANGE_RE.search(line):
                    hits_other += 1
    hits_appendix = 0
    spec_dir = root / "sdd" / "spec"
    if spec_dir.is_dir():
        for path in spec_dir.glob("*.md"):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            lines = text.splitlines()
            started = False
            for line in lines:
                if re.match(r"^##\s*(附录|变更记录)", line):
                    started = True
                if started and _is_reserved_mention(line) and _CFX_RANGE_RE.search(line):
                    hits_appendix += 1
    return hits_other, hits_appendix


# ── 主审计 ──────────────────────────────────────────────────────────────────
def audit(root: Path, strict: bool = False, strict_comments: bool = False) -> int:
    print("=" * 78)
    print("check-contract-spec-facts — 契约↔spec↔yaml 内容级事实 + 代码手抄区间")
    print("=" * 78)
    print("扫描面：")
    print(f"  契约：{CONTRACT_SEE}（分配真源 {CONTRACT_CFX}）")
    print(f"  spec：{DADAO12}、{KAIWU}")
    print(f"  yaml：{MACHINE}、{LEGALITY}、{OPCODES}")
    print(f"  代码：{'、'.join(b + '/**' for b in CODE_ROOTS)}"
          f"（组件只扫 *.patch 的 + 新增行）")
    print("  排除：.tao/archive/**、.tao/tasks/**、sdd/spec/ 附录、docs/、.work/、"
          "组件 README/changelog、本脚本自身")
    print(f"  契约覆盖 {len(CONTRACT_COVERAGE)} 份（本件 A 类 / 既有门控 / B 类落点）：")
    for name, where in CONTRACT_COVERAGE:
        print(f"    {name:<26} {where}")
    print("-" * 78)

    rep = Report(strict_comments=strict_comments, strict=strict)
    for fn in (assert_run_modes, assert_reserved_cfx, assert_cause_bitmap,
               assert_exit_codes, assert_address_windows, assert_pte_fields,
               assert_async_sources, assert_profile_caps):
        fn(root, rep)

    derived, _, _ = derived_reserved(root)
    scan = assert_code_literals(root, rep)

    hist_other, hist_appendix = count_history(root)
    rep.history_exempt = hist_other + hist_appendix
    print("-" * 78)
    print(f"C 类冲突（登记，不判红）：{len(rep.c_conflicts)} 项")
    for item in rep.c_conflicts:
        print(f"  {item}")
    print(f"历史/附录区豁免：{rep.history_exempt} 行"
          f"（.tao/archive+tasks {hist_other}，spec 附录 {hist_appendix}）")
    print(f"代码扫描：文件 {scan.files}；行为定义 {scan.definitions}；"
          f"派生 {len(scan.derived)}；豁免 {len(scan.exempted)}；"
          f"无法核验 {len(scan.unverifiable)}；"
          f"注记旧值 {len(scan.prose_stale)}/{scan.prose_hits}")
    print(f"A 类：逻辑断言 {len(rep.groups)} 组 / 比较检查 {rep.checks} 项；"
          f"失败 {len(rep.failures)}")
    print(f"B 类人工核对清单：{len(B_ITEMS)} 条（--emit-b-checklist 输出）")
    print("-" * 78)
    if rep.failures:
        for f in rep.failures:
            print(f"  VIOLATION: {f}")
        print(f"结果: FAIL ({len(rep.failures)} 项)")
        return 1
    print("结果: PASS (A 类双侧抽取一致；代码无可执行手抄漂移)")
    return 0


def emit_b_checklist(path: Path) -> int:
    lines = ["# B 类人工核对清单（运行期证据，非常驻文档）", ""]
    for cid, assertion, contract_sec, spec_sec, verdict in B_ITEMS:
        lines.append(f"- {cid} | {contract_sec} ↔ {spec_sec} | {assertion} | {verdict}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"B 类清单已写：{path}（{len(B_ITEMS)} 条）")
    return 0


# ── 自检（临时树注入；每条断言可达 FAIL）──────────────────────────────────
def _copy_tree_files(dst: Path) -> None:
    for rel in (CONTRACT_CFX, CONTRACT_SEE, MACHINE, OPCODES, LEGALITY,
                DADAO12, KAIWU):
        src = ROOT / rel
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
    for sub in ("hdl", "sim", "sdd/flow", "tdd", "toolchain"):
        (dst / sub).mkdir(parents=True, exist_ok=True)


def _mutate(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise AssertionError(f"注入锚点不存在：{path}: {old!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def _run_quiet(root: Path, *, strict: bool = False, strict_comments: bool = False) -> tuple[int, str]:
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = audit(root, strict=strict, strict_comments=strict_comments)
    return rc, buf.getvalue()


def self_test() -> int:
    print("=" * 78)
    print("check-contract-spec-facts --self-test（临时树注入；期望 FAIL 可达）")
    print("=" * 78)
    cases: list[tuple[str, bool]] = []

    def case(name: str, ok: bool) -> None:
        cases.append((name, ok))
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")

    with tempfile.TemporaryDirectory(prefix="csfacts-") as tmp:
        base = Path(tmp) / "base"
        _copy_tree_files(base)
        rc, out = _run_quiet(base)
        case("baseline（真实文件副本）rc=0", rc == 0)

        # 每条 A 类断言注入一处错误 ⇒ 期望 rc=1 且点名对应 group。
        injections = (
            ("A1", CONTRACT_SEE, "`user`（`0b00`）", "`user`（`0b01`）"),
            ("A2", CONTRACT_SEE, "保留 cfx（6–14、16–31、34–60）",
             "保留 cfx（6–14、16–31、34–59）"),
            ("A3", DADAO12, "`1<<7 CFXPERM`", "`1<<6 CFXPERM`"),
            ("A4", KAIWU, "| `0x80`–`0xBF` |", "| `0x81`–`0xBF` |"),
            ("A5", MACHINE, "size: 0x4_0000", "size: 0x8_0000"),
            ("A6", DADAO12, "| bits[63:60] | 访问模式掩码  | HSJU",
             "| bits[62:59] | 访问模式掩码  | HSJU"),
            ("A7", DADAO12, "PMEM_DMA=32", "PMEM_DMA=31"),
            ("A7", DADAO12, "TIMER=15", "TIMER=14"),
            ("A7", DADAO12, "UART=61", "UART=60"),
            ("A8", MACHINE, "llc: false", "llc: true"),
        )
        for idx, (group, rel, old, new) in enumerate(injections):
            tree = Path(tmp) / f"inj-{idx}-{group}"
            shutil.copytree(base, tree)
            _mutate(tree / rel, old, new)
            rc, out = _run_quiet(tree)
            case(f"{group} 注入 {rel} ⇒ rc=1 且点名 {group}",
                 rc == 1 and f"[FAIL] {group}" in out)

        # A7 另验「BLK 某处缺失」：删契约首个多源清单里的 BLK 对（其余处仍在，
        # 派生字典不变），由「多源同行清单完整」断言点名。
        tree = Path(tmp) / "inj-A7-blk-missing"
        shutil.copytree(base, tree)
        _mutate(tree / CONTRACT_SEE, "`BLK`⇒33、", "")
        rc, out = _run_quiet(tree)
        case("A7 删首处 BLK 对 ⇒ rc=1 且点名 A7（残缺）",
             rc == 1 and "[FAIL] A7" in out and "残缺" in out)

        # 代码层：合成一条手抄谓词 35–61 ⇒ 非豁免文件判红；改回 34–60 ⇒ 绿。
        tree = Path(tmp) / "code-bad"
        shutil.copytree(base, tree)
        (tree / "tdd").mkdir(exist_ok=True)
        fx = tree / "tdd" / "zz_facts_fixture.py"
        fx.write_text("def isReservedCfx(ha):\n"
                      "    return (ha >= 6 and ha <= 14) or (ha >= 16 and ha <= 31) or \\\n"
                      "        (ha >= 35 and ha <= 61)\n", encoding="utf-8")
        rc, out = _run_quiet(tree)
        case("A9 代码 35–61 ⇒ rc=1 点名 tdd/zz_facts_fixture.py",
             rc == 1 and "tdd/zz_facts_fixture.py" in out)
        fx.write_text("def isReservedCfx(ha):\n"
                      "    return (ha >= 6 and ha <= 14) or (ha >= 16 and ha <= 31) or \\\n"
                      "        (ha >= 34 and ha <= 60)\n", encoding="utf-8")
        rc, _ = _run_quiet(tree)
        case("A9 代码改回 34–60 ⇒ rc=0", rc == 0)
        fx.write_text("def isReservedCfx(ha):\n"
                      "    return False\n", encoding="utf-8")
        rc, out = _run_quiet(tree)
        case("A9 保留谓词无区间亦无派生 ⇒ rc=1（fail-closed）",
             rc == 1 and "无法核验" in out)

        # 注释/文档旧值：默认仅提示，--strict-comments 判红。
        tree = Path(tmp) / "comment"
        shutil.copytree(base, tree)
        (tree / "tdd").mkdir(exist_ok=True)
        (tree / "tdd" / "zz_doc.md").write_text(
            "reserved cfx (6-14, 16-31, 35-61) is documented\n", encoding="utf-8")
        rc, out = _run_quiet(tree)
        case("注记性旧值默认 rc=0 且计数", rc == 0 and "注记性旧值 1 处" in out)
        rc, _ = _run_quiet(tree, strict_comments=True)
        case("注记性旧值 --strict-comments rc=1", rc == 1)

        # 豁免：合成条目指向扫描根内（`sim/` 补丁树）夹具 ⇒ 默认 rc=0 且打印
        # 豁免命中；--strict 忽略豁免 ⇒ rc=1（不静默）。
        global CODE_EXEMPTIONS
        tree = Path(tmp) / "exempt"
        shutil.copytree(base, tree)
        ex_rel = "sim/gem5/patches/zz_self_test_exempt.patch"
        gem = tree / ex_rel
        gem.parent.mkdir(parents=True, exist_ok=True)
        gem.write_text("+bool cfxReserved(uint64_t cfxha)\n"
                       "+{\n"
                       "+    return (cfxha >= 35 && cfxha <= 61);\n"
                       "+}\n", encoding="utf-8")
        saved_exemptions = CODE_EXEMPTIONS
        CODE_EXEMPTIONS = ({"path": ex_rel, "issue": "ISS-m20-048"},)
        try:
            rc, out = _run_quiet(tree)
            case("豁免命中 ⇒ 默认 rc=0 且打印 ISS",
                 rc == 0 and f"A9 豁免 {ex_rel}:1" in out
                 and "ISS-m20-048" in out and "STALE" not in out)
            rc, out = _run_quiet(tree, strict=True)
            case("--strict 忽略豁免 ⇒ rc=1",
                 rc == 1 and f"[FAIL] A9 {ex_rel}:1" in out)
        finally:
            CODE_EXEMPTIONS = saved_exemptions

    bad = [n for n, ok in cases if not ok]
    print("-" * 78)
    print(f"--self-test: {len(cases) - len(bad)}/{len(cases)} 符合预期")
    return 0 if not bad else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=None, help="检查另一棵树（默认仓库根）")
    ap.add_argument("--strict", action="store_true", help="忽略 CODE_EXEMPTIONS（不豁免）")
    ap.add_argument("--strict-comments", action="store_true",
                    help="把注释/文档里的旧值也判红")
    ap.add_argument("--emit-b-checklist", type=Path, default=None,
                    help="把 B 类人工核对清单写到指定文件")
    ap.add_argument("--self-test", action="store_true", help="临时树注入自检")
    args = ap.parse_args()

    if args.self_test:
        return self_test()
    if args.emit_b_checklist is not None:
        return emit_b_checklist(args.emit_b_checklist)
    root = args.root.resolve() if args.root else ROOT
    if not root.is_dir():
        print(f"check-contract-spec-facts: ERROR: --root 不存在: {root}", file=sys.stderr)
        return 1
    return audit(root, strict=args.strict, strict_comments=args.strict_comments)


if __name__ == "__main__":
    raise SystemExit(main())
