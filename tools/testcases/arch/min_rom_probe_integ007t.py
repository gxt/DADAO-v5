#!/usr/bin/env python3
"""min_rom_probe_integ007t.py -- QEMU probe for the Tiny hmon save-and-jump handler.

Oracle for the user ruling of 2026-11-11 (algorithm:
``.tao/archive/M13/integ/m13-integ-007-hmon最小保存跳转算法.md``):

  * hmon SRAM layout (M19, ``m19-testcases-005``): entry at 0x00 is a relative
    ``jump`` into the body at 0x500; the data page is 0xC00-0xCFF (``spec/Kaiwu
    ) holding +0x00 cause_id / +0x08 cause_ip / +0x10 cause_info /
    +0x18 return address / +0x20 saved rd63 / +0x28 saved rb63; the image
    segment carries only the code, so data keeps its SRAM value;
  * the handler only saves the three cause registers, loads the framework's
    return address from +0x18, restores rd63/rb63 and escapes;
  * the framework (= the application ELF) decides where to resume: it writes
    address A to +0x18 and the fault must resume at A, then B at B;
  * no magic check, no IALIGN rewrite, no ``+4`` policy, no park loop.

The probe builds the 8 KiB BootROM from the current sources with the shared
builder, links ``sim/tests/unit/gem5/tiny_hmon/tiny_hmon_min.S`` as an SRAM-only application
at the fixed entry, runs QEMU ``kaiwu-tiny`` and compares the guest-exported
observation table against spec-derived values (one-hot cause ids from
spec/DADAO-12 , fault IPs from ELF symbols, and the instruction word
for ILLI/UNDI).

Usage:
  python3 tools/testcases/arch/min_rom_probe_integ007t.py [--qemu BIN]
      [--toolchain-bin DIR] [--work-dir DIR] [--timeout SEC]

Exit codes: 0 all checks pass; 1 any check fails; 2 missing build input.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import struct
import subprocess
import sys

REPO_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
)
sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "infra"))
sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "testcases", "lib"))
import machine_profile  # noqa: E402
import paths  # noqa: E402

TINY_FW = os.path.join(REPO_ROOT, "firmware", "tiny")
APP_SRC = os.path.join(REPO_ROOT, "sim", "tests", "unit", "gem5", "tiny_hmon", "tiny_hmon_min.S")
# 同一用例的布局头（`sim/tests/unit/gem5/**` 归 m19-gem5-003）：本探针只用它做
# 「数据页/槽值一致」对账，不把它的 `.equ` 注入本镜像（单一常量源仍是 machine-tiny.inc）。
LAYOUT_INC = os.path.join(REPO_ROOT, "sim", "tests", "unit", "gem5", "tiny_hmon",
                          "tiny_hmon_layout.inc")
APP_LDS = os.path.join(REPO_ROOT, "tests", "ee-tiny", "tests_freestanding_tiny.lds")
# 公共段已内联进 lds。
SHARED_ASM = os.path.join(REPO_ROOT, "tests", "shared", "asm")
BUILDER = os.path.join(REPO_ROOT, "firmware", "build",
                       "build_tiny_bootrom.py")

# spec/DADAO-12 (二): excp_cause_id is one-hot over the cause bit index;
# contract-see / (ADR-0056 D3) puts the sub-cause in its own wyde
# ([63:48] CFXMEM, [47:32] CFXPERM), so only [15:0] is compared here.
CAUSE_LOW16 = 0xFFFF
CAUSE_CFXTRAP = 1 << 0
CAUSE_CFXMEM = 1 << 1
CAUSE_ILLI = 1 << 8
CAUSE_UNDI = 1 << 9
CAUSE_MALIGN = 1 << 12
CAUSE_IALIGN = 1 << 13
# `trap cfx_hmon, boot_magic` / `trap cfx7, 0` instruction words
# (ciii: (0x7F<<24)|(cfxha<<18)|immu18; contracts/opcodes.yaml).
TRAP_HMON_WORD = (0x7F << 24) | (3 << 18) | 0x30001
TRAP_CFX7_WORD = (0x7F << 24) | (7 << 18)
# Reserved instruction word used by the UNDI case (same vector as the arch case).
UNDI_WORD = 0x08040001
# hmon 代码布局（`firmware/tiny/cfx_hmon_tiny.S`；`m19-testcases-005`）：入口在 0x00
# 是一条相对 `jump` → 处理体固定 0x500。处理体必须能在 `rb0` 相对 `imms12` 内够到
# 数据页（IP ≥ 0xC00 − 0x7FF = 0x401），故不在段首；数据页起点/页内槽来自构建器
# （`spec/Kaiwu` + `m19-testcases-005`），本文件不写裸偏移。
HMON_BODY = 0x500
# `jump [rb0, imm]`：opcode 0x70，immediate 以 4 B 字为单位（contracts/opcodes.yaml）。
HMON_ENTRY_JUMP = (0x70 << 24) | (HMON_BODY // 4)
# 8 字节 ld/st 的字段：opc[31:24] | rh[23:18] | rb[17:12] | imms12[11:0]
# （contracts/opcodes.yaml；st/ld 的 RD 源 0x21/0x20、RB 源 0x23/0x22）。
ST_O_RD, LD_O_RD, ST_O_RB, LD_O_RB = 0x21, 0x20, 0x23, 0x22


def _ldst(opc, reg, base, imm):
    return (opc << 24) | (reg << 18) | (base << 12) | (imm & 0xFFF)


def layout_inc_slots(bld):
    """`tiny_hmon_layout.inc` 的 HMON_* 常量 → (名字, 该文件值, 构建器值)。

    两处必须逐值相等：应用（本探针链接的 `tiny_hmon_min.S`）用生成的
    `machine-tiny.inc`，gem5 侧 `tiny_hmon.S` 用该布局头。
    """
    want = {"HMON_DATA": bld.HMON_DATA_BASE,
            "HMON_SLOT_CAUSE_ID": bld.HMON_SLOT_CAUSE_ID,
            "HMON_SLOT_CAUSE_IP": bld.HMON_SLOT_CAUSE_IP,
            "HMON_SLOT_CAUSE_INFO": bld.HMON_SLOT_CAUSE_INFO,
            "HMON_SLOT_RETURN": bld.HMON_SLOT_RETURN,
            "HMON_SLOT_RD63": bld.HMON_SLOT_RD63,
            "HMON_SLOT_RB63": bld.HMON_SLOT_RB63,
            "HMON_SLOT_ENTRY_MASK": bld.HMON_SLOT_ENTRY_MASK}
    have = {}
    with open(LAYOUT_INC, encoding="utf-8") as stream:
        for line in stream:
            line = line.split("@@", 1)[0].strip()
            if not line.startswith(".equ"):
                continue
            fields = [f.strip() for f in line[len(".equ"):].split(",")]
            if len(fields) != 2 or fields[0] not in want:
                continue
            have[fields[0]] = int(fields[1], 0)
    return [(name, have.get(name), value) for name, value in want.items()]


def hmon_layout_words(bld):
    """处理体内携带数据页偏移的指令字：期望值由**数据页契约**派生（非实测反推）。"""
    rd63 = rb63 = 63
    page = bld.HMON_DATA_BASE
    return {
        0x000: HMON_ENTRY_JUMP,
        HMON_BODY: _ldst(ST_O_RB, rb63, 0,
                         page + bld.HMON_SLOT_RB63 - HMON_BODY),
        HMON_BODY + 0x0C: _ldst(ST_O_RD, rd63, rb63, bld.HMON_SLOT_RD63),
        HMON_BODY + 0x10: _ldst(ST_O_RD, 8, rb63, bld.HMON_SLOT_RD8),
        0x600: _ldst(ST_O_RD, rd63, rb63, bld.HMON_SLOT_ENTRY_MASK),
        0x608: _ldst(LD_O_RD, rd63, rb63, bld.HMON_SLOT_RETURN),
        0x610: _ldst(LD_O_RD, rd63, rb63, bld.HMON_SLOT_RD63),
        0x614: _ldst(LD_O_RB, rb63, rb63, bld.HMON_SLOT_RB63),
    }
PASS_EXIT = 0x21
# spec/Kaiwu、DADAO-13： hmon SRAM base == initial exception
# vector.  power must not rewrite it (m13-integ-007 second revision).
HMON_BASE = 0x0FFF_0000_0000

FAILS = 0
CHECKS = 0


def report(ok: bool, name: str, expected, actual) -> None:
    global FAILS, CHECKS
    CHECKS += 1
    if ok:
        print(f"  [PASS] {name}: expected={expected} actual={actual}")
    else:
        FAILS += 1
        print(f"  [FAIL] {name}: expected={expected} actual={actual}")


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def need(path: str, what: str) -> str:
    if not os.path.isfile(path):
        print(f"integ007t: ERROR: {what} not found: {path}", file=sys.stderr)
        raise SystemExit(2)
    return path


def load_builder():
    spec = importlib.util.spec_from_file_location("build_tiny_bootrom", BUILDER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def assemble(tc, src, obj, includes, defs=()):
    cmd = [os.path.join(tc, "llvm-mc"), "--triple=dadao-unknown-elf",
           "-filetype=obj"]
    for inc in includes:
        cmd += ["-I", inc]
    cmd += list(defs)
    cmd += [src, "-o", obj]
    r = run(cmd)
    if r.returncode != 0:
        print(r.stdout + r.stderr, file=sys.stderr)
        raise SystemExit(2)


def link(tc, lds, objs, out):
    cmd = [os.path.join(tc, "ld.lld"), "-L", os.path.dirname(lds),
           "-T", lds] + objs + ["-o", out]
    r = run(cmd)
    if r.returncode != 0:
        print(r.stdout + r.stderr, file=sys.stderr)
        raise SystemExit(2)


def symbols(tc, elf):
    r = run([os.path.join(tc, "llvm-nm"), elf])
    if r.returncode != 0:
        print(r.stdout + r.stderr, file=sys.stderr)
        raise SystemExit(2)
    out = {}
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3:
            try:
                out[parts[2]] = int(parts[0], 16)
            except ValueError:
                continue
    return out


def build_firmware(bld, tc, work):
    out_dir = os.path.join(work, "img")
    os.makedirs(out_dir, exist_ok=True)
    cmd = [sys.executable,
           os.path.join(REPO_ROOT, "firmware/build/build_tiny_bootrom.py"),
           "--out-dir", out_dir,
           "--power-src", os.path.join(TINY_FW, "cfx_power_tiny.S"),
           "--power-lds", os.path.join(TINY_FW, "cfx_power_tiny.lds"),
           "--hmon-src", os.path.join(TINY_FW, "cfx_hmon_tiny.S"),
           "--hmon-lds", os.path.join(TINY_FW, "cfx_hmon_tiny.lds"),
           "--llvm-mc", os.path.join(tc, "llvm-mc"),
           "--ld-lld", os.path.join(tc, "ld.lld"),
           "--llvm-objcopy", os.path.join(tc, "llvm-objcopy"),
           "--llvm-nm", os.path.join(tc, "llvm-nm"),
           "--out-name", "bootrom_tiny.bin"]
    r = run(cmd)
    path = os.path.join(out_dir, "bootrom_tiny.bin")
    image = open(path, "rb").read()
    import json
    meta = json.load(open(os.path.join(out_dir, "bootrom_tiny.layout.json")))
    # power.elf is rebuilt here for the symbol table the probe reads.
    power_elf = os.path.join(work, "power.elf")
    hseg = meta["segments"]["hmon"]
    assemble(tc, os.path.join(TINY_FW, "cfx_power_tiny.S"),
             os.path.join(work, "power.o"), [REPO_ROOT],
             ("-defsym", "HMON_OFF=%d" % hseg["offset"],
              "-defsym", "HMON_SIZE=%d" % hseg["size"],
              "-defsym", "HMON_TARGET=%d" % hseg["entry"]))
    link(tc, os.path.join(TINY_FW, "cfx_power_tiny.lds"),
         [os.path.join(work, "power.o")], power_elf)
    return path, image, meta, power_elf


def build_app(tc, work):
    obj = os.path.join(work, "app.o")
    elf = os.path.join(work, "app.elf")
    assemble(tc, APP_SRC, obj, [SHARED_ASM])
    link(tc, APP_LDS, [obj], elf)
    return elf


def layout_checks(bld, image, meta):
    report(len(image) == bld.BOOTROM_SIZE, "BootROM size", bld.BOOTROM_SIZE,
           len(image))
    power = meta["segments"]["power"]
    hmon = meta["segments"]["hmon"]
    hlen = hmon["size"]
    report(power["offset"] == 0, "power at image offset 0", 0,
           hex(power["offset"]))
    report(hmon["offset"] % 8 == 0 and hmon["size"] % 8 == 0,
           "hmon offset/size 8-byte aligned", "8-aligned",
           f"{hmon['offset']:#x}/{hmon['size']:#x}")
    report(hmon["offset"] == (power["size"] + 7) & ~7,
           "hmon follows power at the aligned end",
           hex((power["size"] + 7) & ~7), hex(hmon["offset"]))
    report(hmon["size"] == hlen and 0 < hlen <= bld.HMON_SEG_MAX,
           "hmon segment size", f"{hlen} (8-aligned, <= {bld.HMON_SEG_MAX:#x})",
           hlen)

    hmon_code = image[hmon["offset"]:hmon["offset"] + hlen]
    report(len(hmon_code) >= bld.HMON_CODE_MIN, "hmon code present",
           f">= {bld.HMON_CODE_MIN} B", f"{len(hmon_code)} B")
    report(len(hmon_code) <= bld.HMON_DATA_BASE, "hmon code stays below data base",
           f"<= {bld.HMON_DATA_BASE} B", f"{len(hmon_code)} B")
    for off, want in hmon_layout_words(bld).items():
        got = struct.unpack_from(">I", hmon_code, off)[0]
        report(got == want, f"hmon[{off:#04x}] layout word", hex(want), hex(got))
    report(hlen <= bld.HMON_DATA_BASE, "power copies only the code region",
           f"size <= {bld.HMON_DATA_BASE}", hlen)
    slots = layout_inc_slots(bld) if os.path.isfile(LAYOUT_INC) else []
    if slots and all(have is not None for _n, have, _w in slots):
        for name, have, want in slots:
            report(have == want, f"tiny_hmon_layout.inc {name}", hex(want),
                   hex(have))
    else:
        print("  [SKIP] tiny_hmon_layout.inc HMON_* 对账"
              "（该文件当前无这些常量；m19-gem5-003 合入后自动启用）")


def read_records(path, count):
    data = open(path, "rb").read()
    recs = []
    for i in range(count):
        if (i + 1) * 64 > len(data):
            break
        recs.append(tuple(int.from_bytes(data[i * 64 + j:i * 64 + j + 8], "big")
                          for j in range(0, 64, 8)))
    return recs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--qemu", default=str(paths.host_toolchain_bin()
                                          / "qemu-system-dadao"))
    ap.add_argument("--toolchain-bin", default=str(paths.host_toolchain_bin()))
    ap.add_argument("--work-dir", default=str(paths.test_artifacts_dir()
                                              / "arch" / "probes" / "integ007t"))
    ap.add_argument("--timeout", type=int, default=30)
    args = ap.parse_args()

    qemu = os.path.abspath(args.qemu)
    need(qemu, "qemu-system-dadao")
    tc = os.path.abspath(args.toolchain_bin)
    for tool in ("llvm-mc", "ld.lld", "llvm-objcopy", "llvm-nm"):
        need(os.path.join(tc, tool), tool)
    need(APP_SRC, "application source")
    need(APP_LDS, "application linker script")

    work = args.work_dir
    if os.path.isdir(work):
        shutil.rmtree(work)
    os.makedirs(work)
    run_dir = os.path.join(work, "run")
    os.makedirs(run_dir)

    bld = load_builder()
    prof = machine_profile.load("tiny")
    image_path, image, meta, power_elf = build_firmware(bld, tc, work)
    app_elf = build_app(tc, work)
    syms = symbols(tc, app_elf)
    psyms = symbols(tc, power_elf)
    for name in ("f_mem", "f_illi", "f_undi", "f_malign", "f_ialign",
                 "land_mem", "land_illi", "land_undi", "land_malign",
                 "land_ialign", "boot_magic_trap"):
        if name in syms:
            continue
        if name in psyms:
            syms[name] = psyms[name]
            continue
        print(f"integ007t: ERROR: symbol {name} not found", file=sys.stderr)
        return 2

    print("integ007t: layout")
    layout_checks(bld, image, meta)

    print("integ007t: run")
    r = run([qemu, "-machine",
             "kaiwu-tiny,bootrom-image=" + os.path.abspath(image_path),
             "-kernel", os.path.abspath(app_elf), "-semihosting-config",
             "enable=on,target=native", "-display", "none", "-nographic"],
            cwd=run_dir, timeout=args.timeout)
    (open(os.path.join(work, "qemu.stdout"), "w")
     .write(r.stdout))
    (open(os.path.join(work, "qemu.stderr"), "w")
     .write(r.stderr))
    report(r.returncode == PASS_EXIT, "guest exit code", hex(PASS_EXIT),
           hex(r.returncode & 0xFF))
    report("hmon-min-ok" in r.stderr, "semihosting console", "hmon-min-ok",
           "found" if "hmon-min-ok" in r.stderr else "missing")

    result_path = os.path.join(run_dir, "hmon_min_results.bin")
    if not os.path.isfile(result_path):
        report(False, "observation table exported", "hmon_min_results.bin",
               "missing")
        print(f"\ninteg007t: FAIL ({FAILS}/{CHECKS})")
        return 1
    recs = read_records(result_path, 6)
    report(len(recs) == 6, "record count", 6, len(recs))
    if len(recs) != 6:
        print(f"\ninteg007t: FAIL ({FAILS}/{CHECKS})")
        return 1

    # ---- record 0: power -> hmon hand-over (CFXTRAP) --------------------
    handover = recs[0]
    report(handover[0] == 0, "record 0 id", 0, handover[0])
    report((handover[1] & CAUSE_LOW16) == CAUSE_CFXTRAP, "handover cause_id",
           hex(CAUSE_CFXTRAP), hex(handover[1]))
    report(handover[2] == syms["boot_magic_trap"], "handover cause_ip",
           hex(syms["boot_magic_trap"]), hex(handover[2]))
    report(handover[3] == TRAP_HMON_WORD, "handover cause_info",
           hex(TRAP_HMON_WORD), hex(handover[3]))
    report(handover[4] == syms["boot_magic_trap"] + 4,
           "power default return address", hex(syms["boot_magic_trap"] + 4),
           hex(handover[4]))
    report(handover[6] == HMON_BASE, "power leaves hmon vector untouched",
           hex(HMON_BASE), hex(handover[6]))

    # ---- five synchronous fault classes ----------------------------------
    cases = [
        (1, CAUSE_CFXMEM, "f_mem", "land_mem", 0x10_0000_0000,
         0x1111222233334444),
        (2, CAUSE_ILLI, "f_illi", "land_illi", TRAP_CFX7_WORD,
         0x2222333344445555),
        (3, CAUSE_UNDI, "f_undi", "land_undi", UNDI_WORD,
         0x3333444455556666),
        (4, CAUSE_MALIGN, "f_malign", "land_malign", prof.ram_base + 1,
         0x4444555566667777),
        (5, CAUSE_IALIGN, "f_ialign", "land_ialign",
         prof.entry + 0x1D01, 0x5555666677778888),
    ]
    for idx, cause, fault, land, info, sentinel in cases:
        rec = recs[idx]
        report(rec[0] == idx, f"record {idx} id", idx, rec[0])
        report((rec[1] & CAUSE_LOW16) == cause, f"record {idx} cause_id",
               hex(cause), hex(rec[1]))
        # IALIGN is the one cause whose cause_ip is the illegal target itself
        # (spec/DADAO-12 : IP stays at the illegal address); every other
        # cause records the faulting instruction address.
        ip = info if cause == CAUSE_IALIGN else syms[fault]
        report(rec[2] == ip, f"record {idx} cause_ip", hex(ip), hex(rec[2]))
        report(rec[3] == info, f"record {idx} cause_info", hex(info),
               hex(rec[3]))
        report(rec[4] == sentinel, f"record {idx} rd63 after", hex(sentinel),
               hex(rec[4]))
        report(rec[5] == sentinel, f"record {idx} saved rd63", hex(sentinel),
               hex(rec[5]))
        report(rec[6] == syms[land], f"record {idx} return slot",
               hex(syms[land]), hex(rec[6]))
        report(rec[7] == 0, f"record {idx} no +4 poison", 0, hex(rec[7]))

    # ---- the framework's A/B targets are not fault+4 ---------------------
    report(syms["land_mem"] != syms["f_mem"] + 4,
           "A target != fault+4", hex(syms["f_mem"] + 4), hex(syms["land_mem"]))
    report(syms["land_illi"] != syms["f_illi"] + 4,
           "B target != fault+4", hex(syms["f_illi"] + 4),
           hex(syms["land_illi"]))

    if FAILS:
        print(f"\ninteg007t: FAIL ({FAILS}/{CHECKS})")
        return 1
    print(f"\ninteg007t: PASS ({CHECKS} checks)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.TimeoutExpired:
        print("\ninteg007t: FAIL (QEMU timeout)", file=sys.stderr)
        sys.exit(1)
