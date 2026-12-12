#!/usr/bin/env python3
"""check_hmon_cfx_perm.py — permanent gate for the K0/K1 hmon cfx_blk permission.

`m23-testcases-003` opened `cfx_blk`'s supv row in
`tests/ee-vast/hmon_k0_vast.S` (`OPEN_SUPV_REGS cfx_blk` inside the
`OPEN_SUPV_ALL` block).  `m22-testcases-001` (`d5f5a22a8`) rewrote that
firmware and dropped the macro call, so the kernel's first block-device access
trapped with `CFXPERM` (`m23-userland-003`).  This gate keeps the permission
from silently disappearing again:

  1. **source**: exactly one `OPEN_SUPV_REGS cfx_blk` inside the
     `.if OPEN_SUPV_ALL` block, after `cfx_time` and before `cfx_power`;
  2. **final firmware**: build the K0/K6 BootROM through the shared builder
     (`sim/tools/qemu/k0_boot_probe.py::build_firmware`), export the hmon flat
     segment and assert its disassembly carries the `cfx_blk` references the
     `OPEN_SUPV_REGS` macro expands to (macro body, live-derived);
  3. **negative variant**: the same build with `--hmon-defsym OPEN_SUPV_ALL=0`
     carries no `cfx_blk` reference at all, and its hmon segment really differs
     (the block is what grants the permission).

As a linkage guard the exported hmon segment is compared byte-for-byte with the
hmon flat binary the gate re-links from the source with the builder's injected
`SMON_*`/`BOOT_INFO_PA` constants, so the disassembly is the final firmware.

Exit status: 0 = every check passed; 1 = at least one FAIL; 2 = setup error
(the source/builder/toolchain is missing).

Usage: check_hmon_cfx_perm.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
for _sub in (("sim", "tools", "qemu"), ("tools", "infra"), ("tools", "testcases", "lib")):
    _p = _REPO.joinpath(*_sub)
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import k0_boot_probe as k0  # noqa: E402

HMON_SRC = _REPO / "tests" / "ee-vast" / "hmon_k0_vast.S"
HMON_LDS = _REPO / "tests" / "ee-vast" / "hmon_k0_vast.lds"
CFX_NAME = "cfx_blk"
_OPEN_SUPV_REGS_RE = re.compile(r"^\s*OPEN_SUPV_REGS\s+(\S+)")
_CFX_BLK_RE = re.compile(r"\bcfx_blk(?:_[0-9a-z_]+)?\b")

_results: list[bool] = []


def check(name: str, expected, actual) -> bool:
    ok = expected == actual
    _results.append(ok)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name} | "
          f"期望={expected} 实际={actual}", flush=True)
    return ok


def open_supv_block(lines: list[str]) -> tuple[int, int]:
    """[start, end] line indices of `.if OPEN_SUPV_ALL` … matching `.endif`."""
    start = next((i for i, line in enumerate(lines)
                  if re.match(r"^\s*\.if\s+OPEN_SUPV_ALL\s*$", line)), None)
    if start is None:
        raise SystemExit("check_hmon_cfx_perm: no `.if OPEN_SUPV_ALL` in "
                         f"{HMON_SRC}")
    depth = 0
    for i in range(start, len(lines)):
        stripped = lines[i].strip()
        if stripped.startswith(".if"):        # includes `.ifndef`
            depth += 1
        elif re.match(r"^\.endif\b", stripped):
            depth -= 1
            if depth == 0:
                return start, i
    raise SystemExit("check_hmon_cfx_perm: unbalanced `.if OPEN_SUPV_ALL`")


def macro_cfx_refs(lines: list[str]) -> int:
    """Lines of the OPEN_SUPV_REGS body that touch the `\\cfx` argument."""
    start = next((i for i, line in enumerate(lines)
                  if re.match(r"^\s*\.macro\s+OPEN_SUPV_REGS\b", line)), None)
    if start is None:
        raise SystemExit("check_hmon_cfx_perm: no `.macro OPEN_SUPV_REGS`")
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].strip().startswith(".endm")), None)
    if end is None:
        raise SystemExit("check_hmon_cfx_perm: `.macro OPEN_SUPV_REGS` "
                         "has no `.endm`")
    return sum(1 for line in lines[start + 1:end] if "\\cfx" in line)


def build_firmware(workdir: Path, name: str, hmon_defs=()):
    workdir.mkdir(parents=True, exist_ok=True)
    k0.load_contract()
    rom = Path(k0.build_firmware(str(workdir), hmon_defs=hmon_defs, name=name))
    meta = json.loads(rom.with_suffix(".layout.json").read_text(encoding="utf-8"))
    return rom, meta


def exported_hmon(workdir: Path, rom: Path, meta: dict, hmon_defs=()):
    """(firmware hmon segment, re-linked flat, disassembly) of one build."""
    workdir.mkdir(parents=True, exist_ok=True)
    seg = meta["segments"]
    hmon, smon = seg["hmon"], seg["smon"]
    k0.load_contract()
    defs = {
        "BOOT_INFO_PA": k0.ABI["boot_info_va"] - k0.ABI["va_pa_offset"],
        "SMON_OFF": smon["offset"],
        "SMON_SIZE": smon["size"],
        "SMON_TARGET": smon["entry"],
    }
    for item in hmon_defs:
        key, value = item.split("=", 1)
        defs[key] = int(value, 0)
    obj, elf, flat = workdir / "hmon.o", workdir / "hmon.elf", workdir / "hmon.bin"
    cmd = [k0.tool("llvm-mc"), "--triple=dadao-unknown-elf", "-filetype=obj",
           "-I", str(_REPO)]
    for key, value in defs.items():
        cmd += ["--defsym", f"{key}={value}"]
    cmd += [str(HMON_SRC), "-o", str(obj)]
    k0.run(cmd)
    k0.run([k0.tool("ld.lld"), "-z", "max-page-size=0x1000",
            "-T", str(HMON_LDS), str(obj), "-o", str(elf)])
    k0.run([k0.tool("llvm-objcopy"), "-O", "binary", str(elf), str(flat)])
    image = rom.read_bytes()
    segment = image[hmon["offset"]:hmon["offset"] + hmon["size"]]
    disasm = subprocess.run([k0.tool("llvm-objdump"), "-d", str(elf)],
                            capture_output=True, text=True, check=True).stdout
    return segment, flat.read_bytes(), disasm


def main() -> int:
    if not HMON_SRC.is_file() or not HMON_LDS.is_file():
        print(f"check_hmon_cfx_perm: missing {HMON_SRC} / {HMON_LDS}",
              file=sys.stderr)
        return 2
    lines = HMON_SRC.read_text(encoding="utf-8").splitlines()
    start, end = open_supv_block(lines)
    names = [_OPEN_SUPV_REGS_RE.match(line).group(1)
             for line in lines[start:end + 1]
             if _OPEN_SUPV_REGS_RE.match(line)]
    check("源：OPEN_SUPV_ALL 块内 OPEN_SUPV_REGS cfx_blk 恰 1 条",
          1, names.count(CFX_NAME))
    order = [CFX_NAME in names]
    if CFX_NAME in names:
        idx = names.index(CFX_NAME)
        order = [("cfx_time" in names[:idx]),
                 ("cfx_power" in names[idx + 1:])]
    check("源：cfx_blk 在 cfx_time 之后、cfx_power 之前", [True, True], order)
    refs = macro_cfx_refs(lines)
    check("源：OPEN_SUPV_REGS 宏体的 cfx 引用数（现场派生）", True, refs > 0)

    with tempfile.TemporaryDirectory(prefix="hmon-cfx-perm-") as tmp:
        tmp = Path(tmp)
        rom, meta = build_firmware(tmp / "default", "bootrom_cfx_perm.bin")
        segment, flat, disasm = exported_hmon(tmp / "default", rom, meta)
        pad = segment[len(flat):]
        check("默认固件 hmon 段 == 本次重链 flat（尾部零填充）",
              (True, b"\x00" * len(pad)),
              (segment[:len(flat)] == flat, pad))
        check("默认固件 hmon 段反汇编的 cfx_blk 引用数 == 宏展开引用数",
              refs, len(_CFX_BLK_RE.findall(disasm)))

        neg_defs = ("OPEN_SUPV_ALL=0",)
        rom_neg, meta_neg = build_firmware(tmp / "negative",
                                           "bootrom_cfx_perm_neg.bin",
                                           hmon_defs=neg_defs)
        segment_neg, flat_neg, disasm_neg = exported_hmon(
            tmp / "negative", rom_neg, meta_neg, hmon_defs=neg_defs)
        pad_neg = segment_neg[len(flat_neg):]
        check("负例固件 hmon 段 == 本次重链 flat（尾部零填充）",
              (True, b"\x00" * len(pad_neg)),
              (segment_neg[:len(flat_neg)] == flat_neg, pad_neg))
        check("OPEN_SUPV_ALL=0 负例固件 hmon 段反汇编的 cfx_blk 引用数",
              0, len(_CFX_BLK_RE.findall(disasm_neg)))
        check("负例 hmon 段与默认段不同（不是空注入）", True,
              segment_neg != segment and len(segment_neg) < len(segment))

    failed = _results.count(False)
    print(f"check_hmon_cfx_perm: {len(_results) - failed}/{len(_results)} passed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
