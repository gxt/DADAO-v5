#!/usr/bin/env python3
"""check_tests_index.py — `tests/*.yaml` 根级索引门控（TESTCASES-071t，L1）。

规范来源：`docs/Process-09-测试组织规范.md` （四 scope 目录）与 （根级 case 清单）。
本门控只做**静态**校验，不跑被测语义（L1）。

检查（全部 fail-closed；计数一律现场派生，不写死）：
  1. 四个 scope 索引文件 `tests/{inst,arch,unit,tset}.yaml` 必须存在，且
     `tests/<scope>/` 目录必须存在；`tests/` 根下**任何** `*.yaml` 的 stem
     必须是合法 scope（禁止 `tests/index/`、`tests/manifest/` 之类旁路）。
  2. 顶层必须是 list（空文件视作空列表，`[]` 亦合法）。
  3. 字段按 scope 拆（`m20-testcases-057`）：inst/arch 必填 `id/file/profiles/
     level/requires`（`kind` 可选，arch 必填 asm|driver）；unit/tset 必填
     `id/file/platforms/level/requires`。`platforms` 只对 unit/tset 生效、
     `profiles` 只对 inst/arch 生效；`machine` 已移除（arch 的「固定 Vast」由
     `profiles: [vast]` 表达）。arch 另有可选 `smoke_platforms`
     （`m20-testcases-056`：qemu|gem5|chipyard 的非空无重复子集；`level: smoke`
     必填且须含 `qemu`，`level: full` 登记 gem5/chipyard 代表例时填、不得含
     `qemu`）。`kind: asm` 的 `file` 须是 .s/.S，`kind: driver`
     的 `file` 是驱动（存在即可，不限定后缀）。非 arch scope 的 `file` 同样只
     校验存在（如 `unit` 的 `.py` 驱动）。未知字段一律 FAIL。
  4. `id` 形如 `<scope>-<name>[-<name>...]-<nnn>`（三段以上），且前缀 scope
     必须等于所在索引的 scope。
  5. `file` 是 `tests/` 下的相对路径、位于 `<scope>/` 下、且实际存在（且为文件）。
     `m23-toolchain-001` 起允许**第二棵测试树**：同一相对路径在
     `toolchain/tests/` 下解析也算命中（工具链层测试随该任务迁出 `tests/`）；
     `m23-sim-001` 起再允许 **`sim/tests/`**（仿真器层单元测试迁出）。
     三棵树同时命中 ⇒ FAIL（歧义：注册项必须唯一落点）；都不命中 ⇒ FAIL。
     各棵树对同一 `<scope>/` 路径的**内容归属**由文件系统决定，门控打印实际
     落点计数，不做目录通配豁免。
  6. `profiles`（inst/arch）非空、无重复、取值 ⊆ {tiny,vast,user}；`user` 隐含
     `vast`（只有 user 没有 vast ⇒ FAIL）；`tiny` 与 `user` 不得共存；arch 条目
     必须恰好 `[vast]`（原「arch 只能 vast」按新语义改写）。`platforms`
     （unit/tset）非空、无重复、取值属于该 scope 的允许集：
     unit = host/toolchain/system（system = gem5 裸机 FS）；tset = user（hw 预留）。
  7. `level ∈ {smoke, full}`；`requires` = 无重复的非空字符串列表。
  8. `id` 在四份索引内**全局唯一**。
  9. **载体↔索引双向断言**：`tests/<scope>/**/*<后缀>` 现场派生的载体集合必须与
     该 scope 索引里同后缀的 `file:` 集合**完全相等**（`CARRIER_SUFFIXES`，目前
     `inst` 的 `.S`）。缺 = 载体未入索引（门控看不见、删索引无哨兵）；多 = 索引
     指向非载体/幽灵条目。两侧都逐条报出。
 10. **每 id 用例数 ≤ 127**（M13-TESTCASES-042；用户 2026-11-14 裁定「每条指令的
     测试用例不要超过 127 个，换言之一个汇编文件」）：按 id 汇总**全部载体**的用例数
     （`tests/inst/**/*.S` 检查点，复用 L2 `run_asm_suite.scan_source` 同一真源；
     YAML 载体已随 `m13-testcases-043` 全退役）。超限报 `id / 实际 / 上限` 并 FAIL；
     计数现场统计、不写死。
 11. **`.yaml` 载体不得残留**（`m13-testcases-043`：YAML 全退役）：`tests/inst/` 下出现
     任何 `*.yaml` ⇒ FAIL（载体模型只有 `.S` + 手工 C/LL 探针）。
 12. **非 id 载体显式登记**（`m13-testcases-043`）：`tests/inst/00-isa-design/undi_reserved.S`
     这类「文件 stem 不是 opcode id」的载体必须在 `NON_ID_CARRIERS` **逐文件**登记，
     且必须被 `tests/inst.yaml` 索引；同一目录里出现未登记的 `.S` ⇒ FAIL
     （不做「某目录任意放行」的目录级豁免）。

用法：
  python3 tools/testcases/check_tests_index.py               # 门控（默认）
  python3 tools/testcases/check_tests_index.py --self-test   # 干净基线 + 各类注入
  python3 tools/testcases/check_tests_index.py --root DIR    # 检查另一棵树
"""
from __future__ import annotations

import argparse
import contextlib
import io
import re
import shutil
import sys
import tempfile
from pathlib import Path, PurePosixPath

import yaml

_YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

ROOT = Path(__file__).resolve().parents[2]
TESTS_REL = "tests"
# 测试资产的三棵树（`m23-toolchain-001` / `m23-sim-001`）：顶层 `tests/` +
# 工具链层 `toolchain/tests/` + 仿真器层 `sim/tests/`。索引条目的 `file` 是
# **相对该 scope 的**路径，依次在三棵树解析；多棵同时命中 = 歧义 ⇒ FAIL。
TEST_TREE_BASES = ("tests", "toolchain/tests", "sim/tests")
SCOPES = ("inst", "arch", "unit", "tset")
# Process-09：unit/tset 仍用 `platforms`；inst/arch 改用 per-case `profiles`
# （`m20-testcases-057`，语义真源 = `contracts/exec-envs.yaml`，只读）。
# unit 的 system = gem5 Tiny FS 承载（`m16-testcases-008`）：hmon 用例依赖 gem5
# 构建，只做静态登记（file 存在/字段合法），`level: full` 不进 L2 `check-unit`。
SCOPE_PLATFORMS = {
    "unit": ("host", "toolchain", "system"),
    "tset": ("user", "hw"),
}
# 字段白名单按 scope 拆：inst/arch = profiles，unit/tset = platforms；`machine` 已废弃。
REQUIRED_FIELDS = {
    "inst": ("id", "file", "profiles", "level", "requires"),
    "arch": ("id", "file", "profiles", "level", "requires"),
    "unit": ("id", "file", "platforms", "level", "requires"),
    "tset": ("id", "file", "platforms", "level", "requires"),
}
ALLOWED_FIELDS = {
    "inst": ("id", "file", "profiles", "level", "requires", "kind"),
    "arch": ("id", "file", "profiles", "level", "requires", "kind",
             "smoke_platforms"),
    "unit": ("id", "file", "platforms", "level", "requires", "kind"),
    "tset": ("id", "file", "platforms", "level", "requires", "kind"),
}
LEVELS = ("smoke", "full")
KINDS = ("asm", "driver")
PROFILES = ("tiny", "vast", "user")
# arch smoke 的承载代表集（`m20-testcases-056`，用户 2026-11-22 选 A）：
# QEMU 段由 `level: smoke` 派生；gem5/chipyard 段由 Makefile 按本字段派生。
SMOKE_PLATFORMS = ("qemu", "gem5", "chipyard")
# arch 只测 Kaiwu-Vast：其唯一合法 profiles 集（引擎/模式由 exec-envs.yaml 决定）。
ARCH_PROFILES = ("vast",)
ASM_SUFFIXES = (".s", ".S")
ID_RE = re.compile(r"^(?P<scope>[a-z]+)-(?P<name>[a-z0-9]+(?:-[a-z0-9]+)*)-(?P<num>\d{3})$")

# ---------------------------------------------------------------------------
# 机器几何地址扫描 + profile↔lds 交叉核对（TESTCASES-091t）
# ---------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import machine_profile  # noqa: E402

# `.S` 载体检查点计数复用 L2 `check-inst-asm` / `validate_vectors` 的同一真源
# （`scan_source`），避免门控与执行侧各认一套语法（M13-TESTCASES-042）。
sys.path.insert(0, str(ROOT / "tests" / "ee-tiny"))   # m15-testcases-011
import run_inst_tiny as run_asm_suite  # noqa: E402

SCAN_ROOTS = ("tests", "tools/testcases")
TEXT_SUFFIXES = (
    ".py", ".yaml", ".yml", ".s", ".S", ".md", ".lds", ".c", ".h",
    ".test", ".txt", ".sh", ".inc", ".tsv", ".ll", ".cfg", ".ld",
    ".toml", ".json",
)
OLD_RAM_LO = 0xFC00_0000_0000
OLD_RAM_HI = 0xFC00_00FF_FFFF
FORBIDDEN_EXACT = {
    0xFC00: "old RAM high wyde",
    0x00FF0000: "old 16 MiB top offset",
    0xFFFF00001000: "old BINARY_BASE alias",
    0xFFFFFFFC0000: "old 256 KiB BootROM base",
}
# 唯一预登记例外（任务书）：049t 的负例目标语义就是“旧别名未映射”。
ALLOWED = {
    "tools/testcases/arch/min_rom_probe_049t.py": {
        "0xffff_0000_0000": "negative target: legacy RAM removed => UNMAPPED",
        "0xFFFF_0000_0000": "negative target: legacy RAM removed => UNMAPPED",
        "0xFFFF00000000": "negative target: legacy RAM removed => UNMAPPED",
    },
    # tests/ee-user 的 qemu-user 驱动属 qemu-user/gem5 SE，非 Kaiwu FS profile
    # （任务书 §范围；m15-testcases-012 起集中到 `tests/ee-user/`）。
    "tests/ee-user/run_llvm_ts_user.py": {
        "0xFC0000000000": "qemu-user scripted VA base; out of Kaiwu scope",
    },
    "tests/ee-user/run_libc_test_user.py": {
        "0xFC0000000000": "qemu-user scripted VA base; out of Kaiwu scope",
    },
    "tests/ee-user/run_embench_user.py": {
        "0xFC0000000000": "qemu-user scripted VA base; out of Kaiwu scope",
    },
}

_HEX_TOKEN_RE = re.compile(r"0[xX][0-9a-fA-F_]+")


def _iter_text_files(root: Path):
    for rel_root in SCAN_ROOTS:
        base = root / rel_root
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            rel = path.relative_to(root).as_posix()
            if rel == "tools/testcases/check_tests_index.py":
                continue  # the scanner's own forbidden-pattern table
            if path.suffix not in TEXT_SUFFIXES:
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            if b"\x00" in data:
                continue
            yield path


def _old_geometry_reason(literal: str):
    """Return a reason when a 0x literal is old Kaiwu geometry, else None."""
    try:
        val = int(literal.replace("_", ""), 16)
    except ValueError:
        return None
    low48 = val & 0xFFFF_FFFF_FFFF
    if OLD_RAM_LO <= low48 <= OLD_RAM_HI:
        return "old 0xFC00 RAM address"
    if val in FORBIDDEN_EXACT:
        return FORBIDDEN_EXACT[val]
    return None


def scan_addresses(root: Path):
    """Return (checked_files, hits). hits = [(relpath, lineno, literal, reason)]."""
    checked = 0
    hits = []
    for path in _iter_text_files(root):
        checked += 1
        rel = path.relative_to(root).as_posix()
        allowed = {k.lower() for k in ALLOWED.get(rel, {})}
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for lineno, line in enumerate(lines, 1):
            for m in _HEX_TOKEN_RE.finditer(line):
                literal = m.group(0)
                reason = _old_geometry_reason(literal)
                if reason is None:
                    continue
                if literal.lower() in allowed:
                    continue
                hits.append((rel, lineno, literal, reason))
    return checked, hits


def _parse_lds_memory(text: str):
    out = {}
    for m in re.finditer(
            r"([A-Za-z_][A-Za-z0-9_]*)\s*\([a-z]+\)\s*:\s*ORIGIN\s*=\s*"
            r"(0x[0-9a-fA-F_]+)\s*,\s*LENGTH\s*=\s*(0x[0-9a-fA-F_]+|\d+[KkMm])",
            text):
        name, origin, length = m.group(1), m.group(2), m.group(3)
        oval = int(origin.replace("_", ""), 16)
        if length[-1] in "KkMm":
            lval = int(length[:-1]) * (1024 if length[-1] in "Kk" else 1024 * 1024)
        else:
            lval = int(length.replace("_", ""), 16)
        out[name] = (oval, lval)
    return out


def _parse_lds_entry(text: str):
    m = re.search(r"ENTRY\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)", text)
    return m.group(1) if m else None


def _read_runtime_layout(root: Path, env: str) -> dict:
    """Read ``tests/ee-<env>/runtime.yaml`` (test-side layout) for one env."""
    path = root / TESTS_REL / ("ee-%s" % env) / "runtime.yaml"
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def check_profile_lds(root: Path):
    """Cross-check profile table ↔ linker scripts (counts derived live)."""
    print("-" * 72)
    print("  地址静态扫描 + profile↔lds 交叉核对")
    profs = machine_profile.all_profiles()
    errors = []
    checked, hits = scan_addresses(root)
    for rel, lineno, literal, reason in hits:
        errors.append(f"OLD GEOMETRY: {rel}:{lineno}: {literal} ({reason})")
    if not hits:
        print(f"  地址扫描: {checked} 个文本文件，旧几何残留 0")

    lds_map = {"tiny": "tests/ee-tiny/tests_freestanding_tiny.lds",
               "vast": "tests/ee-vast/kernel_vast.lds"}
    for name, rel in lds_map.items():
        path = root / rel
        if not path.is_file():
            errors.append(f"LDS MISSING: {rel}")
            continue
        text = path.read_text(encoding="utf-8")
        mem = _parse_lds_memory(text)
        prof = profs[name]
        if "RAM" not in mem:
            errors.append(f"LDS: {rel} missing RAM MEMORY region")
        else:
            origin, length = mem["RAM"]
            if origin != prof.ram_base:
                errors.append(f"LDS: {rel} RAM ORIGIN {origin:#x} != "
                              f"profile {name} ram_base {prof.ram_base:#x}")
            if length != prof["ram_size"]:
                errors.append(f"LDS: {rel} RAM LENGTH {length:#x} != "
                              f"profile {name} ram_size {prof['ram_size']:#x}")
        if "ROM" in mem:
            origin, length = mem["ROM"]
            if origin != prof.bootrom_base:
                errors.append(f"LDS: {rel} ROM ORIGIN {origin:#x} != "
                              f"profile {name} bootrom_base {prof.bootrom_base:#x}")
            if length != prof["bootrom_size"]:
                errors.append(f"LDS: {rel} ROM LENGTH {length:#x} != "
                              f"profile {name} bootrom_size {prof['bootrom_size']:#x}")
        if _parse_lds_entry(text) != "_start":
            errors.append(f"LDS: {rel} ENTRY must be _start")
        mheap = re.search(r"__heap_end\s*=\s*(0x[0-9a-fA-F_]+)\s*;", text)
        if name == "tiny":
            # Plan B (m19-testcases-018, user 2026-12-04): heap capped at the
            # 4 KiB guard hole below the 24 KiB stack; one canary word at
            # STACK_BASE (STACK_BASE-8 is inside the unmapped guard hole).
            # Both are registered in runtime.yaml.
            layout = _read_runtime_layout(root, "tiny")
            stack_size = layout.get("stack_size")
            guard_size = layout.get("guard_size")
            if not stack_size or not guard_size:
                errors.append("LDS: tiny runtime.yaml must register stack_size "
                              "and guard_size (m19-testcases-018)")
            else:
                stack_base = prof.sp - stack_size
                expected_heap = stack_base - guard_size
                expected_canary = stack_base
                if not mheap:
                    errors.append(f"LDS: {rel} missing __heap_end (expected "
                                  f"guard base {expected_heap:#x})")
                elif int(mheap.group(1).replace("_", ""), 16) != expected_heap:
                    errors.append(f"LDS: {rel} __heap_end {mheap.group(1)} != "
                                  f"guard base {expected_heap:#x}")
                mcanary = re.search(
                    r"__guard_canary\s*=\s*(0x[0-9a-fA-F_]+)\s*;", text)
                if not mcanary:
                    errors.append(f"LDS: {rel} missing __guard_canary = "
                                  f"{expected_canary:#x}")
                elif int(mcanary.group(1).replace("_", ""), 16) != expected_canary:
                    errors.append(f"LDS: {rel} __guard_canary "
                                  f"{mcanary.group(1)} != {expected_canary:#x}")
        else:
            expected_heap = prof.sp - 0x1000
            if not mheap:
                errors.append(f"LDS: {rel} missing __heap_end = sp - 0x1000")
            elif int(mheap.group(1).replace("_", ""), 16) != expected_heap:
                errors.append(f"LDS: {rel} __heap_end {mheap.group(1)} != "
                              f"sp-0x1000 {expected_heap:#x}")
    common_syms = ("__bss_start = .;", "__bss_end = .;",
                   "PROVIDE(__heap_start = __end);")
    for rel in lds_map.values():
        text = (root / rel).read_text(encoding="utf-8")
        for sym in common_syms:
            if sym not in text:
                errors.append(f"LDS: {rel} missing inline common symbol {sym!r}")
    print(f"  profile↔lds: {len(lds_map)} 份链接脚本 + 内联公共段逐项核对")

    # BootROM 复位窗口：power.lds ORIGIN == vast reset_pc。
    power_lds = root / "firmware/vast/power_vast.lds"
    if power_lds.is_file():
        mem = _parse_lds_memory(power_lds.read_text(encoding="utf-8"))
        prof = profs["vast"]
        origin = mem.get("ROM", (None, None))[0]
        if origin != prof.reset_pc:
            errors.append(f"BOOTROM: power.lds ORIGIN {origin} != vast reset_pc "
                          f"{prof.reset_pc:#x}")
        offset = prof.reset_pc - prof.bootrom_base
        if not (0 <= offset <= prof["bootrom_size"] - 0x10000):
            errors.append(f"BOOTROM: vast reset offset {offset:#x} outside "
                          f"{prof['bootrom_size']:#x} image")

    # Assembler headers must match the profile table (generated by
    # tools/testcases/arch/gen_machine_inc.py).
    for name, prof in profs.items():
        inc = root / ("tests/shared/asm/machine-%s.inc" % name)
        if not inc.is_file():
            errors.append(f"ASM HEADER MISSING: {inc.relative_to(root)}")
            continue
        text = inc.read_text(encoding="utf-8")
        for sym, val in (("RAM_BASE", prof.ram_base), ("RAM_END", prof.ram_end),
                         ("ENTRY", prof.entry), ("SP", prof.sp),
                         ("BOOTROM_BASE", prof.bootrom_base),
                         ("RESET_PC", prof.reset_pc)):
            expected = ".equ %s, %#x" % (sym, val)
            if expected not in text:
                errors.append(f"ASM HEADER DRIFT: {inc.relative_to(root)} "
                              f"missing {expected!r}")

    # picolibc Tiny layout: the harness must use the installed
    # `lib/picolibc_noflash.ld` (cross-file defaults carry the Tiny map), never a
    # checked-in copy.
    pico_harness = root / "tests/ee-tiny/run_picolibc_tests_tiny.py"
    if pico_harness.is_file():
        htext = pico_harness.read_text(encoding="utf-8")
        if '"picolibc_noflash.ld"' not in htext:
            errors.append("PICOLIBC LDS: harness does not use lib/picolibc_noflash.ld")

    # Harness must not carry a RAM base literal (profile-derived only).
    harness = root / "tools/testcases/lib/build_test_binary.py"
    if harness.is_file():
        text = harness.read_text(encoding="utf-8")
        if re.search(r"BINARY_BASE\s*=\s*0x[0-9a-fA-F_]+", text):
            errors.append("HARNESS: build_test_binary.py BINARY_BASE literal "
                          "(must be profile-derived)")
    return errors


# ---------------------------------------------------------------------------
# 载体↔索引双向断言（M13-TESTCASES-041）
# ---------------------------------------------------------------------------
# 040 实测：删掉一条索引后本门控仍 PASS ⇒ 缺「删除哨兵」，索引可无提示缩水。
# 判据是**集合相等**（不是计数）：载体由文件系统现场派生，索引由 YAML 现场派生，
# 两侧差集都逐条报出。只纳入「一载体一索引」的 scope：
#   * inst 的执行型载体 = `tests/inst/<册>/<id>.S`（与 validate-vectors 同一现场扫描）；
#   * arch/unit 的载体模型不同（unit 的 `.s` 多为 `.ll` 派生、arch 有辅助 `.S` 头），
#     其覆盖由各自门控承担，不在此处按后缀断言。
CARRIER_SUFFIXES = {"inst": (".S",)}

# 非 opcode 身份的载体（`m13-testcases-043`）：文件名不是 id，不能当 id 载体断言，
# 但仍是索引必须覆盖的现场载体。**逐文件登记**（键 = `tests/` 下相对路径），
# 不做「某目录下任意 `.S` 豁免」。
NON_ID_CARRIERS = {
    "inst/00-isa-design/undi_reserved.S":
        "保留编码（QFC 空白格）⇒ UNDI；无 opcode 身份，索引 id = inst-00-isa-design-001",
    "inst/00-isa-design/pseudo_set.rd_imm.S":
        "伪指令 set.rd rd, imm64 的展开；伪指令不是硬件指令（SimRISC-00 §5），"
        "索引 id = inst-00-isa-design-002",
    "inst/00-isa-design/pseudo_set.rd_reg.S":
        "伪指令 set.rd rd, rs 的展开（rb2rd/rf2rd/ra2rd/rd2rd），"
        "索引 id = inst-00-isa-design-003",
    "inst/00-isa-design/pseudo_set.rb_imm.S":
        "伪指令 set.rb rb, imm64 的展开（rb 无 set.ow），"
        "索引 id = inst-00-isa-design-004",
    "inst/00-isa-design/pseudo_set.rb_reg.S":
        "伪指令 set.rb rb, rs 的展开（rd2rb/rb2rb），"
        "索引 id = inst-00-isa-design-005",
    "inst/00-isa-design/pseudo_set.ft_imm32.S":
        "伪指令 set.ft rf, imm32 的展开（2× set.w，窄写：高 32 保持），"
        "索引 id = inst-00-isa-design-006",
    "inst/00-isa-design/pseudo_set.fo_imm64.S":
        "伪指令 set.fo rf, imm64 的展开（整 64 位；imm=0 ⇒ rd2rf rd0），"
        "索引 id = inst-00-isa-design-007",
    "inst/00-isa-design/pseudo_set.rf_reg.S":
        "伪指令 set.rf rf, rs 的展开（rd2rf/rf2rf，整 64 位：高 32 被覆盖），"
        "索引 id = inst-00-isa-design-008",
    "inst/00-isa-design/atomic_rmw.S":
        "原子 RMW 的合成序（lr→计算→sc→失败重试），跨 24 条 lr/sc 身份而非单个 id"
        "⇒ 无 opcode 身份，索引 id = inst-00-isa-design-009",
    "inst/00-isa-design/trap_semihosting.S":
        "semihosting 通路（trap cfx_hmon + immu18 窗口，服务号 rd16/参数 rb16/返回 rd8）"
        "⇒ 不是单条 opcode 的语义，无 opcode 身份，索引 id = inst-00-isa-design-010",
    "inst/11-cfx/cfxreg_deny_cfxperm.S":
        "cfxreg 来源掩码拒绝（cfx2rc 置位 + cfx2rd 被拒 + 异常进入）⇒ CFXPERM；"
        "跨两条 cfx2* 指令与异常流程，无单一 opcode 身份，索引 id = inst-11-cfx-006",
    "inst/11-cfx/cfxtrap_deny_cfxperm.S":
        "cfxtrap 来源掩码拒绝（cfx2rc 置位 + trap 被拒 + 异常进入）⇒ CFXPERM；"
        "跨 cfx2rc/trap 与异常流程，无单一 opcode 身份，索引 id = inst-11-cfx-007",
    # `m17-idl-020`：`11-cfx` 目录新增 2 个「跨 id」的非 id 载体 ⇒ 按「登记目录不得有
    # 未登记的 `.S`」的目录完备性规则，同目录另 5 个 **id 载体**一并逐条登记；它们
    # 本身仍是 id 载体（stem = opcode id），登记只满足完备性、不放宽任何断言。
    "inst/11-cfx/cfx2rc_crrr_cfx.S":
        "id 载体（stem = opcode id，inst-11-cfx-001）；因同目录有非 id 载体而登记",
    "inst/11-cfx/cfx2rd_crrr_cfx.S":
        "id 载体（stem = opcode id，inst-11-cfx-002）；因同目录有非 id 载体而登记",
    "inst/11-cfx/escape_ciii_cfx.S":
        "id 载体（stem = opcode id，inst-11-cfx-003）；因同目录有非 id 载体而登记",
    "inst/11-cfx/fence_ciii_cfx.S":
        "id 载体（stem = opcode id，inst-11-cfx-004）；因同目录有非 id 载体而登记",
    "inst/11-cfx/trap_ciii_cfx.S":
        "id 载体（stem = opcode id，inst-11-cfx-005）；因同目录有非 id 载体而登记",
}


# ---------------------------------------------------------------------------
# 每 id 用例数上限（M13-TESTCASES-042；用户 2026-11-14 裁定）
# ---------------------------------------------------------------------------
# 规则原文：「无特殊情况下，每条指令的测试用例不要超过127个，换言之，一个汇编文件」。
# 计数 = 该 id 在**全部载体**上的用例数：YAML 用例条目 + `.S` 载体检查点（链例 +
# 故障例）。`.S` 一侧复用 `inst/run_asm_suite.scan_source`（与 L2 `check-inst-asm`
# 和 `validate_vectors` 同一真源），不另写一套语法。
# 上限 127 是**规则**本身（不是基线计数），故为常量；其余计数一律现场派生。
CASE_LIMIT = 127


def _asm_case_counts(root: Path) -> dict[str, dict[str, int]]:
    """`inst` `.S` 载体的检查点数（链例 `checks` + 故障例），按 id（= 文件 stem）。"""
    per_id: dict[str, dict[str, int]] = {}
    for rel in sorted(_carrier_files(root, "inst")):
        path = root / TESTS_REL / rel
        try:
            info = run_asm_suite.scan_source(path)
        except (OSError, UnicodeDecodeError):
            continue
        n = info["checks"] + len(info["faults"])
        if n:
            per_id.setdefault(path.stem, {})[rel] = n
    return per_id


def check_case_limit(root: Path) -> list[str]:
    """每 id 用例数 ≤ `CASE_LIMIT`；超限逐条报 `id / 实际 / 上限`。"""
    errors: list[str] = []
    per_id: dict[str, dict[str, int]] = {}
    for cid, srcs in _asm_case_counts(root).items():
        bucket = per_id.setdefault(cid, {})
        for rel, n in srcs.items():
            bucket[rel] = bucket.get(rel, 0) + n
    if not per_id:
        return errors
    worst = max(per_id.items(), key=lambda kv: sum(kv[1].values()))
    for cid in sorted(per_id):
        total = sum(per_id[cid].values())
        if total > CASE_LIMIT:
            detail = ", ".join("%s=%d" % kv for kv in sorted(per_id[cid].items()))
            errors.append("CASE LIMIT: id=%s 用例 %d > 上限 %d（%s）"
                          % (cid, total, CASE_LIMIT, detail))
    print(f"  每 id 用例上限（≤{CASE_LIMIT}）: {len(per_id)} 个 id，最大 "
          f"{worst[0]}={sum(worst[1].values())}（现场统计）")
    return errors


def _carrier_files(root: Path, scope: str) -> set[str]:
    """现场派生 `<scope>` 下的载体文件（相对 `tests/` 的 posix 路径）。"""
    tests_root = root / TESTS_REL
    scope_dir = tests_root / scope
    if not scope_dir.is_dir():
        return set()
    out: set[str] = set()
    for suffix in CARRIER_SUFFIXES.get(scope, ()):
        for path in scope_dir.rglob(f"*{suffix}"):
            if path.is_file():
                out.add(path.relative_to(tests_root).as_posix())
    return out


def check_carrier_bijection(
    root: Path,
    indexed_files: dict[str, list[str]],
) -> list[str]:
    """载体集合 == 索引集合；不等则逐条报「缺 / 多」。计数一律现场派生。"""
    errors: list[str] = []
    for scope, suffixes in CARRIER_SUFFIXES.items():
        carriers = _carrier_files(root, scope)
        idx_list = [f for f in indexed_files.get(scope, [])
                    if PurePosixPath(f).suffix in suffixes]
        in_index = set(idx_list)
        dup = sorted({f for f in idx_list if idx_list.count(f) > 1})
        missing = sorted(carriers - in_index)
        ghost = sorted(in_index - carriers)
        for rel in dup:
            errors.append(
                f"tests/{scope}.yaml: 同一载体被多条索引重复引用（多）: {rel}")
        for rel in missing:
            errors.append(
                f"tests/{scope}.yaml: 载体未入索引（缺）: {rel}")
        for rel in ghost:
            errors.append(
                f"tests/{scope}.yaml: 索引指向非载体（多）: {rel}")
        print(f"  载体↔索引（{scope} {''.join(suffixes)}）: 载体 {len(carriers)} 个 / "
              f"索引 {len(idx_list)} 条 / 缺 {len(missing)} / 多 {len(ghost)}")
    return errors


def check_no_yaml_carriers(root: Path) -> list[str]:
    """`tests/inst/` 下不得再有 YAML 载体（`m13-testcases-043`：YAML 全退役）。

    载体模型收敛为 `.S`（+ 手工 C/LL 探针）；残留的 `*.yaml` 会让「载体集」被两套
    语法解释（有的门控认、有的不认）⇒ 直接判红，由人决定是删还是登记。
    """
    inst = root / TESTS_REL / "inst"
    if not inst.is_dir():
        return []
    stray = sorted(p.relative_to(root).as_posix() for p in inst.rglob("*.yaml")
                   if p.is_file())
    return [f"YAML CARRIER RESIDUE: {rel}（tests/inst 下只允许 .S 载体；"
            f"YAML 载体已于 m13-testcases-043 全退役）" for rel in stray]


def check_non_id_carriers(
    root: Path,
    registry: dict[str, str],
    indexed_files: dict[str, list[str]],
) -> list[str]:
    """非 id 载体：**逐文件**登记 + 必须在索引里；同目录不含未登记 `.S`。

    不做目录级豁免：登记目录里出现未登记的 `.S` ⇒ FAIL；登记项缺失/未入索引 ⇒ FAIL。
    """
    errors: list[str] = []
    for rel, why in sorted(registry.items()):
        path = root / TESTS_REL / rel
        if not rel.startswith("inst/"):
            errors.append(f"NON-ID CARRIER: `{rel}` 必须位于 `inst/` 下（登记理由: {why}）")
            continue
        if not path.is_file():
            errors.append(f"NON-ID CARRIER MISSING: 登记的非 id 载体不存在: tests/{rel}"
                          f"（理由: {why}）")
            continue
        if rel not in set(indexed_files.get("inst", [])):
            errors.append(f"tests/inst.yaml: 非 id 载体未入索引（缺）: {rel}")
        parent = path.parent
        for other in sorted(parent.glob("*.S")):
            other_rel = other.relative_to(root / TESTS_REL).as_posix()
            if other_rel not in registry:
                errors.append(
                    f"NON-ID CARRIER UNSET: {rel} 所在目录存在未登记的 .S: {other_rel}"
                    "（非 id 载体须逐文件登记，不做目录级豁免）")
    if registry:
        print(f"  非 id 载体（显式登记）: {len(registry)} 个")
    return errors


def _load_index(path: Path) -> tuple[object, str | None]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"无法读取: {exc}"
    try:
        return yaml.load(text, Loader=_YAML_LOADER), None
    except yaml.YAMLError as exc:
        return None, f"YAML 解析失败: {exc}"


def _check_entry(
    entry: object,
    scope: str,
    idx: int,
    root: Path,
    stats: dict[str, int],
    errors: list[str],
) -> str | None:
    """校验单条目；返回 id（供全局唯一性检查；无效时为 None）。"""
    where = f"tests/{scope}.yaml 第 {idx} 条"
    if not isinstance(entry, dict):
        errors.append(f"{where}: 条目必须是映射，实为 {type(entry).__name__}")
        return None

    keys = set(entry)
    required = REQUIRED_FIELDS[scope]
    missing = [f for f in required if f not in keys]
    unknown = sorted(keys - set(ALLOWED_FIELDS[scope]))
    if missing:
        errors.append(f"{where}: 缺字段 {missing}")
    if unknown:
        errors.append(f"{where}: 未知字段 {unknown}（允许: {list(ALLOWED_FIELDS[scope])}）")

    cid = entry.get("id")
    if not isinstance(cid, str) or not cid:
        errors.append(f"{where}: `id` 必须是非空字符串")
        cid = None
    else:
        m = ID_RE.match(cid)
        if not m:
            errors.append(f"{where}: `id`=`{cid}` 不合 `<scope>-<name>[-<name>...]-<nnn>`")
        elif m.group("scope") != scope:
            errors.append(
                f"{where}: `id` 前缀 `{m.group('scope')}` ≠ 所在索引 scope `{scope}`")

    rel = entry.get("file")
    if not isinstance(rel, str) or not rel:
        errors.append(f"{where}: `file` 必须是非空字符串")
    else:
        pure = PurePosixPath(rel)
        if pure.is_absolute():
            errors.append(f"{where}: `file`=`{rel}` 必须是 `tests/` 下相对路径（禁绝对路径）")
        elif ".." in pure.parts:
            errors.append(f"{where}: `file`=`{rel}` 含 `..`（禁止越出测试树）")
        elif not pure.parts or pure.parts[0] != scope:
            errors.append(f"{where}: `file`=`{rel}` 不在 scope 目录 `{scope}/` 下")
        else:
            found: list[tuple[str, Path]] = []
            for base_rel in TEST_TREE_BASES:
                base = root / base_rel
                target = base / pure
                try:
                    target.resolve().relative_to(base.resolve())
                except (ValueError, OSError):
                    errors.append(
                        f"{where}: `file`=`{rel}` 解析后越出 {base_rel}/")
                    continue
                if target.exists():
                    found.append((base_rel, target))
            if not found:
                errors.append(
                    f"{where}: `file` 不存在: "
                    + " 或 ".join(f"{b}/{rel}" for b in TEST_TREE_BASES))
            elif len(found) > 1:
                errors.append(
                    f"{where}: `file`=`{rel}` 在多棵测试树同时存在（歧义，注册项必须"
                    f"唯一落点）: " + ", ".join(b for b, _ in found))
            else:
                base_rel, target = found[0]
                if not target.is_file():
                    errors.append(f"{where}: `file` 不是文件: {base_rel}/{rel}")
                else:
                    stats[base_rel] = stats.get(base_rel, 0) + 1

    # `platforms` 只对 unit/tset 生效（inst/arch 用 `profiles`；出现即未知字段）。
    if "platforms" in required:
        platforms = entry.get("platforms")
        got_platforms: list[str] = []
        if not isinstance(platforms, list) or not platforms:
            errors.append(f"{where}: `platforms` 必须是非空列表")
        else:
            got_platforms = [p for p in platforms if isinstance(p, str)]
            if len(got_platforms) != len(platforms):
                errors.append(f"{where}: `platforms` 只能含字符串: {platforms}")
            if len(set(got_platforms)) != len(got_platforms):
                errors.append(f"{where}: `platforms` 有重复: {got_platforms}")
            bad = [p for p in got_platforms if p not in SCOPE_PLATFORMS[scope]]
            if bad:
                errors.append(
                    f"{where}: `platforms` 非法 {bad}（scope `{scope}` 允许 "
                    f"{list(SCOPE_PLATFORMS[scope])}）")

    # `profiles`（inst/arch，`m20-testcases-057`）：取值 {tiny,vast,user}；
    # `user` 隐含 `vast`，`tiny` 只能裸机/内核（不得与 `user` 组合）；
    # arch 固定 Vast（引擎/模式由 contracts/exec-envs.yaml 决定，不写用例上）。
    if "profiles" in required:
        profiles = entry.get("profiles")
        got_profiles: list[str] = []
        if not isinstance(profiles, list) or not profiles:
            errors.append(f"{where}: `profiles` 必须是非空列表")
        else:
            got_profiles = [p for p in profiles if isinstance(p, str)]
            if len(got_profiles) != len(profiles):
                errors.append(f"{where}: `profiles` 只能含字符串: {profiles}")
            if len(set(got_profiles)) != len(got_profiles):
                errors.append(f"{where}: `profiles` 有重复: {got_profiles}")
            bad = [p for p in got_profiles if p not in PROFILES]
            if bad:
                errors.append(
                    f"{where}: `profiles` 非法 {bad}（允许 {list(PROFILES)}）")
            else:
                if "user" in got_profiles and "vast" not in got_profiles:
                    errors.append(
                        f"{where}: `profiles` 含 user 但缺 vast（user 隐含 vast）")
                if "tiny" in got_profiles and "user" in got_profiles:
                    errors.append(
                        f"{where}: `profiles` 不能同时含 tiny 与 user"
                        "（tiny 只能裸机/内核）")
            if scope == "arch" and got_profiles != list(ARCH_PROFILES):
                errors.append(
                    f"{where}: arch 条目 `profiles` 必须 == {list(ARCH_PROFILES)}"
                    "（arch 只测 Kaiwu-Vast）")

    level = entry.get("level")
    if level not in LEVELS:
        errors.append(f"{where}: `level`=`{level!r}` 须为 {list(LEVELS)}")

    # `smoke_platforms`（`m20-testcases-056`）：arch 专用（其它 scope 为未知
    # 字段）；`level: smoke`（QEMU 代表集，由 level 派生）必填且含 qemu；
    # `level: full` 条目登记 gem5/chipyard 代表例时填，不得含 qemu（否则该登记
    # 对 QEMU 段是死字段）。
    if "smoke_platforms" in keys:
        raw_smoke = entry.get("smoke_platforms")
        if scope != "arch":
            errors.append(f"{where}: `smoke_platforms` 只允许 arch scope")
        elif not isinstance(raw_smoke, list) or not raw_smoke:
            errors.append(f"{where}: `smoke_platforms` 必须是非空列表")
        else:
            got_smoke = [p for p in raw_smoke if isinstance(p, str)]
            if len(got_smoke) != len(raw_smoke):
                errors.append(
                    f"{where}: `smoke_platforms` 只能含字符串: {raw_smoke}")
            if len(set(got_smoke)) != len(got_smoke):
                errors.append(f"{where}: `smoke_platforms` 有重复: {got_smoke}")
            bad_smoke = [p for p in got_smoke if p not in SMOKE_PLATFORMS]
            if bad_smoke:
                errors.append(
                    f"{where}: `smoke_platforms` 非法 {bad_smoke}"
                    f"（允许 {list(SMOKE_PLATFORMS)}）")
            if level == "smoke" and "qemu" not in got_smoke:
                errors.append(
                    f"{where}: `level: smoke` 的 `smoke_platforms` 必须含 "
                    f"`qemu`（QEMU 代表集由 level 派生）")
            if level == "full" and "qemu" in got_smoke:
                errors.append(
                    f"{where}: `level: full` 的 `smoke_platforms` 不得含 "
                    f"`qemu`（QEMU 代表例请用 `level: smoke`）")
    elif scope == "arch" and level == "smoke":
        errors.append(
            f"{where}: `level: smoke` 条目必须写 `smoke_platforms`"
            f"（QEMU 段由 level 派生，其它承载按本字段派生）")

    requires = entry.get("requires")
    if not isinstance(requires, list):
        errors.append(f"{where}: `requires` 必须是列表（可为空）")
    else:
        bad_req = [r for r in requires if not isinstance(r, str) or not r]
        if bad_req:
            errors.append(f"{where}: `requires` 含非字符串/空串: {bad_req!r}")
        reqs = [r for r in requires if isinstance(r, str)]
        if len(set(reqs)) != len(reqs):
            errors.append(f"{where}: `requires` 有重复: {reqs}")

    # `kind`（`m16-testcases-006`）：arch 条目必填 asm|driver；`kind: asm` 的
    # `file` 是执行向量（.s/.S），`kind: driver` 的 `file` 是驱动（存在即可）。
    # 其余 scope 只在字段出现时校验取值。`machine` 已随 `m20-testcases-057` 移除，
    # 残留即未知字段（由上面 unknown 检查报出）。
    kind = entry.get("kind", "asm")
    if "kind" in entry and kind not in KINDS:
        errors.append(f"{where}: `kind`=`{kind!r}` 须为 {list(KINDS)}")
    if scope == "arch":
        if "kind" not in entry:
            errors.append(f"{where}: arch 条目必须写 `kind: asm|driver`")
        elif kind == "asm" and isinstance(rel, str) and rel:
            suffix = PurePosixPath(rel).suffix
            if suffix not in ASM_SUFFIXES:
                errors.append(
                    f"{where}: `kind: asm` 的 `file` 须是 .s/.S 执行向量，"
                    f"实为 `{rel}`（驱动请用 `kind: driver`）")

    return cid


def audit(root: Path, registry: dict[str, str] | None = None) -> int:
    print("=" * 72)
    print("check-tests-index — tests/ 根级索引（L1）")
    print("=" * 72)
    errors: list[str] = []
    tests_root = root / TESTS_REL
    resolved: dict[str, int] = {}

    if not tests_root.is_dir():
        print(f"  ERROR: `tests/` 不存在: {tests_root} ⇒ fail-closed")
        print("结果: FAIL (1 项)")
        return 1

    # ── 1. tests/ 根下 *.yaml 必须都是 scope 索引；四个索引/目录必须存在 ──
    root_yamls = sorted(p for p in tests_root.glob("*.yaml") if p.is_file())
    for path in root_yamls:
        if path.stem not in SCOPES:
            errors.append(
                f"tests/{path.name}: 根级 `*.yaml` 的 scope `{path.stem}` 不合法"
                f"（允许 {list(SCOPES)}；禁止 `tests/index/`、`tests/manifest/` 等旁路）")

    counts: dict[str, int] = {}
    seen_ids: dict[str, str] = {}
    indexed_files: dict[str, list[str]] = {s: [] for s in SCOPES}
    for scope in SCOPES:
        index_path = tests_root / f"{scope}.yaml"
        scope_dir = tests_root / scope
        if not scope_dir.is_dir():
            errors.append(f"tests/{scope}/: scope 目录不存在")
        if not index_path.is_file():
            errors.append(f"tests/{scope}.yaml: 索引文件不存在")
            continue

        data, err = _load_index(index_path)
        if err:
            errors.append(f"tests/{scope}.yaml: {err}")
            continue
        if data is None:
            data = []  # 空文件 = 空列表
        if not isinstance(data, list):
            errors.append(
                f"tests/{scope}.yaml: 顶层必须是列表（空列表亦合法），实为 "
                f"{type(data).__name__}")
            continue

        counts[scope] = len(data)
        for idx, entry in enumerate(data, 1):
            if isinstance(entry, dict):
                rel = entry.get("file")
                if isinstance(rel, str) and rel:
                    indexed_files[scope].append(rel)
            cid = _check_entry(entry, scope, idx, root, resolved, errors)
            if cid is None:
                continue
            if cid in seen_ids:
                errors.append(
                    f"tests/{scope}.yaml 第 {idx} 条: `id`=`{cid}` 重复"
                    f"（已在 {seen_ids[cid]} 出现）")
            else:
                seen_ids[cid] = f"tests/{scope}.yaml 第 {idx} 条"

    total = sum(counts.values())
    print(f"  scope 索引文件（现场统计）: {len(root_yamls)} 个根级 *.yaml；"
          f"合法 scope 索引 {len(counts)}/{len(SCOPES)}")
    print("  条目计数（现场派生）: " + " / ".join(
        f"{s}={counts.get(s, 0)}" for s in SCOPES) + f" / total={total}")
    print("  file 落点（三棵测试树，现场派生）: " + " / ".join(
        f"{b}={resolved.get(b, 0)}" for b in TEST_TREE_BASES))

    errors.extend(check_carrier_bijection(root, indexed_files))
    errors.extend(check_non_id_carriers(
        root, NON_ID_CARRIERS if registry is None else registry, indexed_files))
    errors.extend(check_no_yaml_carriers(root))
    errors.extend(check_case_limit(root))

    geo_errors = check_profile_lds(root)
    errors.extend(geo_errors)
    if not geo_errors:
        print("  机器几何: 旧地址残留 0；profile↔lds 一致")

    print("-" * 72)
    if errors:
        for e in errors:
            print(f"  VIOLATION: {e}")
        print(f"结果: FAIL ({len(errors)} 项)")
        return 1
    print(f"结果: PASS（{total} 条；ID 唯一 / file 存在 / 字段·profiles/platforms·"
          f"level 合法 / scope 合法）")
    return 0


# ---------------------------------------------------------------------------
# self-test：临时树 + 干净基线 + 各类注入（每条断言均有可达 FAIL）
# ---------------------------------------------------------------------------

def _write_profile_lds(root: Path, tamper: str | None = None,
                       canary_tamper: bool = False) -> None:
    """Write minimal, profile-consistent linker scripts for the self-test tree."""
    profs = machine_profile.all_profiles()
    for name, rel in (("tiny", "ee-tiny/tests_freestanding_tiny.lds"),
                      ("vast", "ee-vast/kernel_vast.lds")):
        prof = profs[name]
        origin, length = prof.ram_base, prof["ram_size"]
        rom_origin, rom_len = prof.bootrom_base, prof["bootrom_size"]
        if tamper == rel:
            origin += 0x1000
        if name == "tiny":
            real_layout = _read_runtime_layout(ROOT, "tiny")
            stack_size = real_layout["stack_size"]
            guard_size = real_layout["guard_size"]
            heap_end = prof.sp - stack_size - guard_size
            canary = prof.sp - stack_size + (8 if canary_tamper else 0)
            guard_lines = f"__guard_canary = 0x{canary:X};\n"
        else:
            heap_end = prof.sp - 0x1000
            guard_lines = ""
        text = (
            "ENTRY(_start)\nMEMORY\n{\n"
            f"  RAM (rwx) : ORIGIN = 0x{origin:X}, LENGTH = 0x{length:X}\n"
            f"  ROM (rx)  : ORIGIN = 0x{rom_origin:X}, LENGTH = 0x{rom_len:X}\n"
            "}\nSECTIONS\n{\n  .text : ALIGN(4) { *(.text) } > RAM\n"
            "  .rodata : ALIGN(8) { *(.rodata) } > RAM\n"
            "  .data : ALIGN(8) { *(.data) } > RAM\n"
            "  .bss : ALIGN(8) { __bss_start = .; *(.bss) __bss_end = .; } > RAM\n"
            f"  .rom : ALIGN(4) {{ *(.rom) }} > ROM\n}}\n"
            f"PROVIDE(__heap_start = __end);\n"
            f"__heap_end = 0x{heap_end:X};\n"
            f"{guard_lines}")
        path = root / TESTS_REL / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    tiny_rt = _read_runtime_layout(ROOT, "tiny")
    rt_path = root / TESTS_REL / "ee-tiny" / "runtime.yaml"
    rt_path.parent.mkdir(parents=True, exist_ok=True)
    rt_path.write_text(
        yaml.safe_dump({"stack_size": tiny_rt["stack_size"],
                        "guard_size": tiny_rt["guard_size"]}), encoding="utf-8")
    common = root / TESTS_REL / "ee-user" / "dadao-common.lds"
    common.parent.mkdir(parents=True, exist_ok=True)
    common.write_text(
        "  .bss : ALIGN(8) { __bss_start = .; *(.bss) __bss_end = .; } > RAM\n"
        "  PROVIDE(__heap_start = __end);\n", encoding="utf-8")
    (root / TESTS_REL / "ee-tiny" / "picolibc-tiny.ld").write_text(
        # 测试侧 Tiny 布局（`spec/Kaiwu`）：BootROM 8 KiB、主 SRAM 256 KiB、
        # entry 0x2000、签名 0x1000、EXIT 0x30、DUMP 0x800、栈/MemRAS 见下。
        "MEMORY { flash (rx!w) : ORIGIN = 0xffffffff0000, LENGTH = 0x2000\n"
        "         ram (rwx) : ORIGIN = 0xffffff000000, LENGTH = 0x40000 }\n"
        "__stack = 0xffffff03f000;\n"
        "__entry = 0xffffff002000;\n"
        "__signature = 0xffffff001000;\n"
        "__exit_block = 0xffffff000030;\n"
        "__dump = 0xffffff000800;\n"
        "__memras = 0xffffff03f000;\n"
        "__mrptr = 0xffffff040000;\n"
        "SECTIONS { .text.start : { *(.text.start) } > flash }\n",
        encoding="utf-8")


def _write_tree(
    root: Path,
    indexes: dict[str, str],
    extra_files: dict[str, str] | None = None,
) -> None:
    for scope in SCOPES:
        (root / TESTS_REL / scope).mkdir(parents=True, exist_ok=True)
    for scope, text in indexes.items():
        (root / TESTS_REL / f"{scope}.yaml").write_text(text, encoding="utf-8")
    for rel, text in (extra_files or {}).items():
        # 以 `toolchain/tests/` 或 `sim/tests/` 开头的键写到对应测试树
        # （相对仓库根）；其余写到顶层 `tests/`。
        if rel.startswith(("toolchain/tests/", "sim/tests/")):
            path = root / rel
        else:
            path = root / TESTS_REL / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _write_profile_lds(root)
    src_asm = ROOT / "tests" / "shared" / "asm"
    if src_asm.is_dir():
        dst_asm = root / TESTS_REL / "shared" / "asm"
        dst_asm.mkdir(parents=True, exist_ok=True)
        for inc in src_asm.glob("*.inc"):
            shutil.copyfile(inc, dst_asm / inc.name)


def _empty_indexes() -> dict[str, str]:
    return {scope: "[]\n" for scope in SCOPES}


VALID_ENTRY = """\
- id: inst-base-001
  file: inst/base/add.c
  profiles: [tiny]
  level: smoke
  requires: []
"""

VALID_ASM_ENTRY = """\
- id: inst-01-load-store-001
  file: inst/01-load-store/add.S
  profiles: [tiny]
  level: full
  requires: []
"""

VALID_ARCH_ASM_ENTRY = """\
- id: arch-umon-001
  file: arch/umon/x.s
  kind: asm
  profiles: [vast]
  level: smoke
  smoke_platforms: [qemu]
  requires: []
"""

VALID_ARCH_DRIVER_ENTRY = """\
- id: arch-ptw-002
  file: arch/ptw/check_tlb.py
  kind: driver
  profiles: [vast]
  level: full
  requires: [qemu]
"""

VALID_UNIT_DRIVER_ENTRY = """\
- id: unit-gem5-hmon-001
  file: unit/gem5/check_tiny_hmon.py
  kind: driver
  platforms: [system]
  level: full
  requires: [gem5-fs]
"""


def _run(root: Path, registry: dict[str, str] | None = None) -> tuple[int, str]:
    """跑一次 audit。合成树默认**空登记表**（仓库自带的非 id 载体不在临时树里）。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = audit(root, {} if registry is None else registry)
    return rc, buf.getvalue()


def self_test() -> int:
    print("=" * 72)
    print("check-tests-index --self-test（干净基线 PASS + 注入各自 FAIL）")
    print("=" * 72)
    tmp_base = Path(tempfile.gettempdir()) / "opencode" / "TESTCASES-071t"
    tmp_base.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp(prefix="tests-index-", dir=tmp_base))
    ok = True
    try:
        case_no = 0

        def case(
            name: str,
            indexes: dict[str, str],
            marker: str | None,
            extra_files: dict[str, str] | None = None,
            expect_rc: int = 1,
        ) -> None:
            nonlocal ok, case_no
            case_no += 1
            work = tmpdir / f"case{case_no}"
            _write_tree(work, indexes, extra_files)
            rc, out = _run(work)
            hit = marker is None or marker in out
            good = rc == expect_rc and hit
            ok = ok and good
            print(f"  [{'PASS' if good else 'FAIL'}] self-test case{case_no} {name}: "
                  f"期望 rc={expect_rc} 实际 rc={rc} marker={hit}")

        # 干净基线①：四个空索引（`[]` 与空文件均合法）
        empty = _empty_indexes()
        empty["inst"] = ""
        case("干净基线·空索引", empty, None, expect_rc=0)
        # 干净基线②：一条合法条目
        good = _empty_indexes()
        good["inst"] = VALID_ENTRY
        case("干净基线·一条合法条目", good, None,
             extra_files={"inst/base/add.c": "/* demo */\n"}, expect_rc=0)

        # 干净基线③：载体与索引成对（.S 唯一时双向断言不得误报）
        paired = _empty_indexes()
        paired["inst"] = VALID_ASM_ENTRY
        case("干净基线·载体↔索引成对", paired, None,
             extra_files={"inst/01-load-store/add.S": "nop\n"}, expect_rc=0)

        # 注入·载体未入索引：磁盘有 .S、索引没有 ⇒ 缺（040 的删除缺口）
        bad = dict(_empty_indexes())
        case("注入·载体未入索引", bad, "载体未入索引（缺）: inst/01-load-store/only.S",
             extra_files={"inst/01-load-store/only.S": "nop\n"})

        # 注入·索引指向非载体：索引有 .S 条目、磁盘无该文件 ⇒ 多（幽灵条目）
        bad = dict(_empty_indexes())
        bad["inst"] = VALID_ASM_ENTRY
        case("注入·索引指向非载体", bad, "索引指向非载体（多）: inst/01-load-store/add.S")

        # 注入·同一载体被两条索引引用：集合相等而条数不等 ⇒ 必须红（不得只看集合）
        bad = dict(_empty_indexes())
        bad["inst"] = VALID_ASM_ENTRY + VALID_ASM_ENTRY.replace(
            "inst-01-load-store-001", "inst-01-load-store-002")
        case("注入·同一载体重复引用", bad,
             "重复引用（多）: inst/01-load-store/add.S",
             extra_files={"inst/01-load-store/add.S": "nop\n"})

        # `profiles`（m20-testcases-057）：inst/arch 用 `profiles`，arch 固定
        # `[vast]`；组合规则 `user⟹vast`、`¬(tiny∧user)`；`kind` 仍 arch 必填。
        arch_asm = _empty_indexes()
        arch_asm["arch"] = VALID_ARCH_ASM_ENTRY
        case("干净基线·arch asm 条目", arch_asm, None,
             extra_files={"arch/umon/x.s": "nop\n"}, expect_rc=0)

        arch_driver = _empty_indexes()
        arch_driver["arch"] = VALID_ARCH_DRIVER_ENTRY
        case("干净基线·arch driver 条目", arch_driver, None,
             extra_files={"arch/ptw/check_tlb.py": "#!/usr/bin/env python3\n"},
             expect_rc=0)

        # unit 的 `system` + `.py` 驱动（m16-testcases-008）：gem5 FS 承载只做静态
        # 登记，`file` 只校验存在；改动前 `[system]` 会因平台非法而 FAIL。
        unit_driver = _empty_indexes()
        unit_driver["unit"] = VALID_UNIT_DRIVER_ENTRY
        case("干净基线·unit system .py 驱动", unit_driver, None,
             extra_files={"unit/gem5/check_tiny_hmon.py": "#!/usr/bin/env python3\n"},
             expect_rc=0)

        # 两棵测试树（m23-toolchain-001）：`file` 只在 toolchain/tests 下解析也算命中；
        # 两棵同时命中 ⇒ 歧义 FAIL（注册项必须唯一落点）。
        second = _empty_indexes()
        second["unit"] = VALID_UNIT_DRIVER_ENTRY.replace(
            "unit/gem5/check_tiny_hmon.py", "unit/llvm/e2e/x.c")
        case("干净基线·file 落在 toolchain/tests", second, None,
             extra_files={"toolchain/tests/unit/llvm/e2e/x.c": "/* demo */\n"},
             expect_rc=0)
        case("干净基线·file 落在 sim/tests", second, None,
             extra_files={"sim/tests/unit/llvm/e2e/x.c": "/* demo */\n"},
             expect_rc=0)
        case("注入·file 两棵测试树同时存在（歧义）", second, "歧义",
             extra_files={"toolchain/tests/unit/llvm/e2e/x.c": "/* demo */\n",
                          "unit/llvm/e2e/x.c": "/* demo */\n"})

        bad = dict(unit_driver)
        bad["unit"] = VALID_UNIT_DRIVER_ENTRY.replace("[system]", "[linux]")
        case("注入·unit platform 非法", bad, "platforms",
             extra_files={"unit/gem5/check_tiny_hmon.py": "#!/usr/bin/env python3\n"})

        # 正例：inst 的 `[vast,user]`（需在 Vast 上先起内核再跑用户态）必须绿。
        pos = dict(good)
        pos["inst"] = VALID_ENTRY.replace("[tiny]", "[vast,user]")
        case("干净基线·inst profiles [vast,user]", pos, None,
             extra_files={"inst/base/add.c": "/* demo */\n"}, expect_rc=0)

        # 非法组合注入（用户裁定 2026-12-04）：`[user]`（无 vast）、
        # `[tiny,user]`（tiny 不得与 user 组合）、未知值。
        for marker, value in (("缺 vast", "[user]"),
                              ("不能同时含 tiny 与 user", "[tiny,user]"),
                              ("profiles", "[windows]")):
            bad = dict(good)
            bad["inst"] = VALID_ENTRY.replace("[tiny]", value)
            case("注入·inst profiles %s" % value, bad, marker,
                 extra_files={"inst/base/add.c": "/* demo */\n"})

        # `platforms` 不再对 inst 生效：残留即未知字段。
        bad = dict(good)
        bad["inst"] = VALID_ENTRY.replace("  profiles: [tiny]\n",
                                          "  platforms: [system]\n")
        case("注入·inst 残留 platforms 字段", bad, "未知字段",
             extra_files={"inst/base/add.c": "/* demo */\n"})

        # arch 的 `profiles` 必须恰好 `[vast]`；缺 profiles ⇒ 缺字段；
        # 残留 `machine` ⇒ 未知字段。
        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace("[vast]", "[tiny]")
        case("注入·arch profiles 非 vast", bad, "必须 == ['vast']",
             extra_files={"arch/umon/x.s": "nop\n"})

        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace("  profiles: [vast]\n", "")
        case("注入·arch 缺 profiles", bad, "缺字段",
             extra_files={"arch/umon/x.s": "nop\n"})

        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace(
            "  profiles: [vast]\n", "  machine: vast\n  profiles: [vast]\n")
        case("注入·arch 残留 machine 字段", bad, "未知字段",
             extra_files={"arch/umon/x.s": "nop\n"})

        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace("arch/umon/x.s",
                                                   "arch/umon/x.py")
        case("注入·arch asm 指向 .py", bad, "须是 .s/.S",
             extra_files={"arch/umon/x.py": "nop\n"})

        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace("kind: asm", "kind: harness")
        case("注入·kind 非法", bad, "`kind`",
             extra_files={"arch/umon/x.s": "nop\n"})

        # `smoke_platforms`（m20-testcases-056，架在 profiles 之外）：每类约束
        # 各自可达 FAIL。
        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace(
            "  smoke_platforms: [qemu]\n", "")
        case("注入·arch smoke 缺 smoke_platforms", bad, "必须写 `smoke_platforms`",
             extra_files={"arch/umon/x.s": "nop\n"})

        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace(
            "smoke_platforms: [qemu]", "smoke_platforms: [gem5]")
        case("注入·arch smoke 缺 qemu", bad, "必须含 `qemu`",
             extra_files={"arch/umon/x.s": "nop\n"})

        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace(
            "smoke_platforms: [qemu]", "smoke_platforms: [gem5, gem5]")
        case("注入·arch smoke 重复", bad, "`smoke_platforms` 有重复",
             extra_files={"arch/umon/x.s": "nop\n"})

        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace(
            "smoke_platforms: [qemu]", "smoke_platforms: [rtl]")
        case("注入·arch smoke 非法承载", bad, "`smoke_platforms` 非法",
             extra_files={"arch/umon/x.s": "nop\n"})

        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace(
            "smoke_platforms: [qemu]", "smoke_platforms: []")
        case("注入·arch smoke 空列表", bad, "`smoke_platforms` 必须是非空列表",
             extra_files={"arch/umon/x.s": "nop\n"})

        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace(
            "level: smoke", "level: full")
        case("注入·arch full 登记 qemu", bad, "不得含 `qemu`",
             extra_files={"arch/umon/x.s": "nop\n"})

        bad = dict(arch_asm)
        bad["arch"] = VALID_ARCH_ASM_ENTRY.replace(
            "smoke_platforms: [qemu]", "smoke_platforms: [qemu, 5]")
        case("注入·arch smoke 非字符串", bad, "只能含字符串",
             extra_files={"arch/umon/x.s": "nop\n"})

        bad = dict(good)
        bad["inst"] = VALID_ENTRY + "  smoke_platforms: [qemu]\n"
        case("注入·非 arch 带 smoke_platforms", bad, "未知字段",
             extra_files={"inst/base/add.c": "/* demo */\n"})

        # 注入①：ID 重复
        dup = dict(good)
        dup["inst"] = VALID_ENTRY + VALID_ENTRY
        case("注入① ID 重复", dup, "重复",
             extra_files={"inst/base/add.c": "/* demo */\n"})
        # 注入②：file 不存在
        bad = dict(_empty_indexes())
        bad["inst"] = VALID_ENTRY.replace("inst/base/add.c", "inst/base/nope.c")
        case("注入② file 不存在", bad, "不存在")

        # 注入③：profiles 非法（inst）
        bad = dict(good)
        bad["inst"] = VALID_ENTRY.replace("[tiny]", "[windows]")
        case("注入③ profiles 非法", bad, "profiles",
             extra_files={"inst/base/add.c": "/* demo */\n"})

        # 注入④：level 非法
        bad = dict(good)
        bad["inst"] = VALID_ENTRY.replace("level: smoke", "level: quick")
        case("注入④ level 非法", bad, "level",
             extra_files={"inst/base/add.c": "/* demo */\n"})

        # 注入⑤：ID 前缀与索引 scope 不一致
        bad = dict(good)
        bad["inst"] = VALID_ENTRY.replace("id: inst-base-001", "id: arch-base-001")
        case("注入⑤ ID 前缀错配", bad, "前缀",
             extra_files={"inst/base/add.c": "/* demo */\n"})

        # 注入⑥：缺字段
        bad = dict(good)
        bad["inst"] = VALID_ENTRY.replace("  requires: []\n", "")
        case("注入⑥ 缺字段", bad, "缺字段",
             extra_files={"inst/base/add.c": "/* demo */\n"})

        # 注入⑦：未知字段
        bad = dict(good)
        bad["inst"] = VALID_ENTRY + "  owner: nobody\n"
        case("注入⑦ 未知字段", bad, "未知字段",
             extra_files={"inst/base/add.c": "/* demo */\n"})

        # 注入⑧：file 不在本 scope 目录
        bad = dict(good)
        bad["inst"] = VALID_ENTRY.replace("inst/base/add.c", "arch/base/add.c")
        case("注入⑧ file 越 scope", bad, "不在 scope 目录",
             extra_files={"arch/base/add.c": "/* demo */\n"})

        # 注入⑨：tests/ 根下出现非法 scope 索引
        bad = dict(_empty_indexes())
        case("注入⑨ 非法 scope 索引文件", bad, "不合法",
             extra_files={"tst.yaml": "[]\n"})

        # 注入⑩：YAML 解析失败
        bad = dict(_empty_indexes())
        bad["inst"] = "- id: [unclosed\n"
        case("注入⑩ YAML 解析失败", bad, "YAML 解析失败")

        # 注入⑪：顶层不是列表
        bad = dict(_empty_indexes())
        bad["inst"] = "{}\n"
        case("注入⑪ 顶层非列表", bad, "顶层必须是列表")

        # 注入⑫：file 指向目录（不是文件）
        bad = dict(good)
        bad["inst"] = VALID_ENTRY.replace("inst/base/add.c", "inst/base")
        case("注入⑫ file 指向目录", bad, "不是文件",
             extra_files={"inst/base/add.c": "/* demo */\n"})

        # 注入⑬：scope 目录缺失
        bad = dict(_empty_indexes())
        case_dir_work = tmpdir / "case-dir"
        case_dir_work.mkdir()
        _write_tree(case_dir_work, bad)
        shutil.rmtree(case_dir_work / TESTS_REL / "tset")
        rc, out = _run(case_dir_work)
        good_dir = rc == 1 and "scope 目录不存在" in out
        ok = ok and good_dir
        print(f"  [{'PASS' if good_dir else 'FAIL'}] self-test case-dir "
              f"注入⑬ scope 目录缺失: rc={rc} marker={'scope 目录不存在' in out}")

        # 注入⑭：旧几何地址残留 ⇒ 地址扫描 FAIL
        case_no += 1
        work = tmpdir / f"case{case_no}"
        _write_tree(work, _empty_indexes())
        (work / TESTS_REL / "inst" / "old.txt").write_text(
            "address 0xFC0000001000\n", encoding="utf-8")
        rc, out = _run(work)
        good_old = rc == 1 and "OLD GEOMETRY" in out
        ok = ok and good_old
        print(f"  [{'PASS' if good_old else 'FAIL'}] self-test case{case_no} "
              f"注入⑭ 旧地址残留: rc={rc} marker={'OLD GEOMETRY' in out}")

        # 注入⑮：篡改 lds RAM ORIGIN ⇒ profile↔lds FAIL
        case_no += 1
        work = tmpdir / f"case{case_no}"
        _write_tree(work, _empty_indexes())
        _write_profile_lds(work, tamper="ee-tiny/tests_freestanding_tiny.lds")
        rc, out = _run(work)
        good_lds = rc == 1 and "RAM ORIGIN" in out
        ok = ok and good_lds
        print(f"  [{'PASS' if good_lds else 'FAIL'}] self-test case{case_no} "
              f"注入⑮ lds ORIGIN 篡改: rc={rc} marker={'RAM ORIGIN' in out}")

        # 注入⑮b：篡改 __guard_canary ⇒ 单 canary 口径 FAIL（m19-testcases-018）
        case_no += 1
        work = tmpdir / f"case{case_no}"
        _write_tree(work, _empty_indexes())
        _write_profile_lds(work, canary_tamper=True)
        rc, out = _run(work)
        good_canary = rc == 1 and "__guard_canary" in out
        ok = ok and good_canary
        print(f"  [{'PASS' if good_canary else 'FAIL'}] self-test case{case_no} "
              f"注入⑮b canary 篡改: rc={rc} marker={'__guard_canary' in out}")

        # 注入⑯：篡改生成的汇编头 ⇒ profile↔header FAIL
        case_no += 1
        work = tmpdir / f"case{case_no}"
        _write_tree(work, _empty_indexes())
        inc = work / TESTS_REL / "shared" / "asm" / "machine-tiny.inc"
        inc.write_text(
            inc.read_text(encoding="utf-8").replace(
                ".equ RAM_BASE, 0xffffff000000", ".equ RAM_BASE, 0x1000"),
            encoding="utf-8")
        rc, out = _run(work)
        good_inc = rc == 1 and "ASM HEADER DRIFT" in out
        ok = ok and good_inc
        print(f"  [{'PASS' if good_inc else 'FAIL'}] self-test case{case_no} "
              f"注入⑯ asm header 篡改: rc={rc} marker={'ASM HEADER DRIFT' in out}")

        # 每 id 用例上限（M13-TESTCASES-042）：127 PASS / 128 FAIL，两条都跑
        def limit_tree(work: Path, asm_n: int = 0) -> None:
            indexes = dict(_empty_indexes())
            if asm_n:
                indexes["inst"] = VALID_ASM_ENTRY.replace(
                    "inst/01-load-store/add.S",
                    "inst/01-load-store/zz_asmlimit.S")
            _write_tree(work, indexes)
            if asm_n:
                pts = "".join("\t__CHECK_RD\t%d, 1\n" % (i + 1)
                              for i in range(asm_n))
                (work / TESTS_REL / "inst" / "01-load-store").mkdir(
                    parents=True, exist_ok=True)
                (work / TESTS_REL / "inst" / "01-load-store" / "zz_asmlimit.S"
                 ).write_text(pts, encoding="utf-8")

        case_no += 1
        work = tmpdir / f"case{case_no}"
        limit_tree(work, 127)
        rc, out = _run(work)
        ok127 = rc == 0 and "每 id 用例上限" in out
        ok = ok and ok127
        print(f"  [{'PASS' if ok127 else 'FAIL'}] self-test case{case_no} "
              f"用例上限 127（.S 检查点）: rc={rc}")

        case_no += 1
        work = tmpdir / f"case{case_no}"
        limit_tree(work, 128)
        rc, out = _run(work)
        ok_asm = rc == 1 and "CASE LIMIT: id=zz_asmlimit 用例 128 > 上限 127" in out
        ok = ok and ok_asm
        print(f"  [{'PASS' if ok_asm else 'FAIL'}] self-test case{case_no} "
              f"注入⑱ 用例上限 128（.S 检查点）: rc={rc} marker={ok_asm}")

        # YAML 载体残留（M13-TESTCASES-043）：tests/inst 下出现 *.yaml ⇒ FAIL
        case_no += 1
        work = tmpdir / f"case{case_no}"
        _write_tree(work, _empty_indexes(),
                    extra_files={"inst/base/add.yaml": "- id: inst-base-001\n"})
        rc, out = _run(work)
        good_yaml = rc == 1 and "YAML CARRIER RESIDUE" in out
        ok = ok and good_yaml
        print(f"  [{'PASS' if good_yaml else 'FAIL'}] self-test case{case_no} "
              f"注入 YAML 载体残留: rc={rc} "
              f"marker={'YAML CARRIER RESIDUE' in out}")

        # 非 id 载体显式登记（M13-TESTCASES-043）：四条，各自可达 FAIL
        reg = {"inst/00-isa-design/undi_reserved.S": "self-test 登记项"}
        ent = VALID_ASM_ENTRY.replace("inst/01-load-store/add.S",
                                      "inst/00-isa-design/undi_reserved.S").replace(
            "inst-01-load-store-001", "inst-00-isa-design-001")

        case_no += 1
        work = tmpdir / f"case{case_no}"
        _write_tree(work, _empty_indexes())
        rc, out = _run(work, reg)
        good_missing = rc == 1 and "NON-ID CARRIER MISSING" in out
        ok = ok and good_missing
        print(f"  [{'PASS' if good_missing else 'FAIL'}] self-test case{case_no} "
              f"注入⑲ 登记的非 id 载体不存在: rc={rc} "
              f"marker={'NON-ID CARRIER MISSING' in out}")

        case_no += 1
        work = tmpdir / f"case{case_no}"
        idx = dict(_empty_indexes())
        idx["inst"] = ent
        _write_tree(work, idx,
                    extra_files={"inst/00-isa-design/undi_reserved.S": "nop\n"})
        rc, out = _run(work, reg)
        good_reg = rc == 0
        ok = ok and good_reg
        print(f"  [{'PASS' if good_reg else 'FAIL'}] self-test case{case_no} "
              f"干净基线·非 id 载体已登记且入索引: rc={rc}")

        case_no += 1
        work = tmpdir / f"case{case_no}"
        _write_tree(work, _empty_indexes(),
                    extra_files={"inst/00-isa-design/undi_reserved.S": "nop\n"})
        rc, out = _run(work, reg)
        good_unidx = rc == 1 and "非 id 载体未入索引" in out
        ok = ok and good_unidx
        print(f"  [{'PASS' if good_unidx else 'FAIL'}] self-test case{case_no} "
              f"注入⑳ 非 id 载体未入索引: rc={rc} "
              f"marker={'非 id 载体未入索引' in out}")

        case_no += 1
        work = tmpdir / f"case{case_no}"
        idx = dict(_empty_indexes())
        idx["inst"] = ent + VALID_ASM_ENTRY.replace(
            "inst/01-load-store/add.S", "inst/00-isa-design/extra.S")
        _write_tree(work, idx,
                    extra_files={"inst/00-isa-design/undi_reserved.S": "nop\n",
                                 "inst/00-isa-design/extra.S": "nop\n"})
        rc, out = _run(work, reg)
        good_unset = rc == 1 and "NON-ID CARRIER UNSET" in out
        ok = ok and good_unset
        print(f"  [{'PASS' if good_unset else 'FAIL'}] self-test case{case_no} "
              f"注入㉑ 同目录未登记 .S: rc={rc} "
              f"marker={'NON-ID CARRIER UNSET' in out}")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    print("-" * 72)
    print(f"self-test: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=None,
                    help="检查另一棵树（默认仓库根）")
    ap.add_argument("--self-test", action="store_true", help="跑内置注入自检")
    args = ap.parse_args()

    if args.self_test:
        return self_test()

    root = args.root.resolve() if args.root else ROOT
    if not root.is_dir():
        print(f"check-tests-index: ERROR: --root 不存在: {root}", file=sys.stderr)
        return 1
    return audit(root)


if __name__ == "__main__":
    raise SystemExit(main())
