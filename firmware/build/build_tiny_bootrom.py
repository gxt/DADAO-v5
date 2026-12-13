#!/usr/bin/env python3
"""Build the Kaiwu-Tiny 8 KiB fixed BootROM image.

Spec source: ``sdd/spec/Kaiwu-测试机运行环境.md``「BootROM 镜像的段拼接与构建期段
常量」/「Tiny 的 BootROM 布局与 hmon 装载契约」+ ``ADR-0043``:

  * the image is ``power`` + ``hmon`` flat binaries, each exported with
    ``objcopy``, concatenated at the next **8-byte aligned** offset;
  * there is no image table and no frozen offset: the builder computes
    ``HMON_OFF/HMON_SIZE`` and injects them into ``power`` with ``--defsym``;
  * ``power`` copies exactly ``HMON_SIZE`` bytes from ``BOOTROM_BASE +
    HMON_OFF`` to ``HMON_TARGET``; the runtime never parses a header;
  * the image is exactly 8 KiB; the hmon segment is <= 3 KiB (hmon SRAM code
    region) and stops below the 0x0C00 data page.

Two-pass link: link power once with placeholder ``HMON_*`` to learn its flat
size, then re-link with ``HMON_OFF = align8(power_size)`` and the hmon size.

The builder writes a ``<image>.layout.json`` sidecar with the computed
offsets/sizes/entry.  It is build metadata for host-side tools; firmware
never reads it.

Usage:
  build_tiny_bootrom.py --out-dir DIR \
      --power-src P.S --power-lds P.lds \
      --hmon-src H.S --hmon-lds H.lds \
      --llvm-mc MC --ld-lld LLD --llvm-objcopy OBJCOPY --llvm-nm NM \
      [--power-defsym K=V ...] [--hex-out FILE] [--self-test]
  build_tiny_bootrom.py --check-hex IMAGE HEX
  build_tiny_bootrom.py --dump IMAGE

Exit code: 0 iff the image was produced and every check passed.
"""

import argparse
import json
import os
import struct
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "testcases", "lib"))
import machine_profile  # noqa: E402

BOOTROM_SIZE = 0x2000
HMON_SEG_MAX = 0x0C00            # hmon SRAM code region (sdd/spec/Kaiwu「Tiny 的
                                 # BootROM 布局与 hmon 装载契约」)
HMON_CODE_MIN = 0x40
HMON_DATA_BASE = 0xC00           # data page start == code region limit
HMON_DATA_SIZE = 0x100
DEFAULT_BOOT_MAGIC = 0x30001

# data-page slots (firmware/framework contract; checked against the produced
# hmon code below).  Keep in sync with firmware/tiny/cfx_hmon_tiny.S.
HMON_SLOT_CAUSE_ID = 0x00
HMON_SLOT_CAUSE_IP = 0x08
HMON_SLOT_CAUSE_INFO = 0x10
HMON_SLOT_RETURN = 0x18
HMON_SLOT_RD63 = 0x20
HMON_SLOT_RB63 = 0x28
HMON_SLOT_ENTRY_MASK = 0x30
HMON_SLOT_RB4 = 0x38
HMON_SLOT_RB6 = 0x40
HMON_SLOT_RD4 = 0x48
HMON_SLOT_RD5 = 0x50
HMON_SLOT_RD6 = 0x58
HMON_SLOT_RD7 = 0x60
HMON_SLOT_RB17 = 0x68
HMON_SLOT_RD8 = 0x70
HMON_SLOT_REARM = 0x78
HMON_BODY = 0x500

LDO_RD, STO_RD, LDO_RB, STO_RB = 0x20, 0x21, 0x22, 0x23
LDST_OPS = (LDO_RD, STO_RD, LDO_RB, STO_RB)
JUMP_REL = 0x70
ESCAPE = 0x7E
RB0 = 0
RB_BASE = 63


class BuildError(Exception):
    pass


def be16(buf, off):
    return struct.unpack_from(">H", buf, off)[0]


def be32(buf, off):
    return struct.unpack_from(">I", buf, off)[0]


def be64(buf, off):
    return struct.unpack_from(">Q", buf, off)[0]


def align8(x):
    return (x + 7) & ~7


def sign_extend(value, bits):
    sign = 1 << (bits - 1)
    return (value & (sign - 1)) - (value & sign)


def ldst_base(word):
    return (word >> 12) & 0x3F


def ldst_imm(word):
    return sign_extend(word & 0xFFF, 12)


def hmon_layout_problems(hmon):
    """Static re-read of the hmon code against the data-page contract."""
    problems = []
    allowed_slots = {
        HMON_SLOT_CAUSE_ID, HMON_SLOT_CAUSE_IP, HMON_SLOT_CAUSE_INFO,
        HMON_SLOT_RETURN, HMON_SLOT_RD63, HMON_SLOT_RB63,
        HMON_SLOT_ENTRY_MASK, HMON_SLOT_RB4, HMON_SLOT_RB6,
        HMON_SLOT_RD4, HMON_SLOT_RD5, HMON_SLOT_RD6, HMON_SLOT_RD7,
        HMON_SLOT_RB17, HMON_SLOT_RD8, HMON_SLOT_REARM,
    }
    required = {
        (STO_RD, HMON_SLOT_RD63),
        (STO_RD, HMON_SLOT_CAUSE_ID),
        (STO_RD, HMON_SLOT_CAUSE_IP),
        (STO_RD, HMON_SLOT_CAUSE_INFO),
        (STO_RD, HMON_SLOT_ENTRY_MASK),
        (STO_RD, HMON_SLOT_RD8),
        (LDO_RD, HMON_SLOT_RD8),
        (LDO_RD, HMON_SLOT_RETURN),
        (LDO_RD, HMON_SLOT_RD63),
        (LDO_RB, HMON_SLOT_RB63),
        (LDO_RD, HMON_SLOT_CAUSE_ID),
        (LDO_RD, HMON_SLOT_CAUSE_INFO),
        (LDO_RD, HMON_SLOT_CAUSE_IP),
    }
    for slot in (HMON_SLOT_RB4, HMON_SLOT_RB6, HMON_SLOT_RD4,
                 HMON_SLOT_RD5, HMON_SLOT_RD6, HMON_SLOT_RD7,
                 HMON_SLOT_RB17):
        required.add((STO_RB if slot in (HMON_SLOT_RB4, HMON_SLOT_RB6,
                                         HMON_SLOT_RB17) else STO_RD, slot))
        required.add((LDO_RB if slot in (HMON_SLOT_RB4, HMON_SLOT_RB6,
                                         HMON_SLOT_RB17) else LDO_RD, slot))

    words = [be32(hmon, off) for off in range(0, len(hmon) - 3, 4)]
    while words and words[-1] == 0:
        words.pop()
    if not words:
        return ["hmon code is empty"]

    def name(off):
        return "%#06x" % off

    entry = words[0]
    entry_target = None
    if (entry >> 24) != JUMP_REL:
        problems.append("entry %s is %#010x, not `jump [rb0, ...]`"
                        % (name(0), entry))
    else:
        entry_target = sign_extend(entry & 0xFFFFFF, 24) * 4
        if entry_target != HMON_BODY:
            problems.append("entry jump target %#x is not the handler body at %#x"
                            % (entry_target, HMON_BODY))

    rb0_accesses, data_accesses = [], []
    for off, word in enumerate(words):
        if off * 4 < HMON_BODY:
            continue
        if (word >> 24) not in LDST_OPS:
            continue
        base = ldst_base(word)
        if base == RB0:
            rb0_accesses.append((off * 4, word, (off * 4) + ldst_imm(word)))
        elif base == RB_BASE:
            data_accesses.append((off * 4, word, ldst_imm(word)))
        elif base not in (4, 16):
            problems.append("8-byte ld/st at %s uses base rb%d (only rb0 for the "
                            "bootstrap, rb%d for the data page, rb4/rb16 for the "
                            "tohost client)"
                            % (name(off * 4), base, RB_BASE))

    if len(rb0_accesses) != 1:
        problems.append("%d rb0-relative 8-byte ld/st instructions, expected "
                        "exactly 1 (the bootstrap saving rb63)"
                        % len(rb0_accesses))
    else:
        off, word, eff = rb0_accesses[0]
        if (word >> 24) != STO_RB:
            problems.append("bootstrap at %s is not `st.o rb63, [rb0, ...]` "
                            "(%#010x)" % (name(off), word))
        elif (word >> 18) & 0x3F != RB_BASE:
            problems.append("bootstrap at %s stores rb%d, expected rb%d"
                            % (name(off), (word >> 18) & 0x3F, RB_BASE))
        if entry_target is not None and entry_target != off:
            problems.append("entry jump target %#x is not the bootstrap at %#x "
                            "(the body must start with the rb63 save)"
                            % (entry_target, off))
        want = HMON_DATA_BASE + HMON_SLOT_RB63
        if eff != want:
            problems.append("bootstrap at %s reaches %#x, expected %#x "
                            "(data page + rb63 slot)" % (name(off), eff, want))

    got = [(w >> 24, imm) for _off, w, imm in data_accesses]
    for off, word, imm in data_accesses:
        if imm not in allowed_slots or imm % 8 or not 0 <= imm < HMON_DATA_SIZE:
            problems.append("rb%d access at %s uses +%#x, not a data-page slot"
                            % (RB_BASE, name(off), imm))
    missing = required - set(got)
    if missing:
        problems.append("missing data-page accesses: " + ", ".join(
            "%s.o %+d" % ({LDO_RD: "ld", STO_RD: "st", LDO_RB: "ld",
                           STO_RB: "st"}[op], imm)
            for op, imm in sorted(missing)))
    if data_accesses and got[-1] != (LDO_RB, HMON_SLOT_RB63):
        problems.append("the rb%d restore is not the last data-page access "
                        "(rb%d must stay valid until it is restored)"
                        % (RB_BASE, RB_BASE))

    if words[-1] != ((ESCAPE << 24) | (3 << 18)):
        problems.append("last word is %#010x, not `escape cfx_hmon`"
                        % words[-1])
    return problems


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO_ROOT)
    if proc.returncode != 0:
        raise BuildError("command failed (%d): %s\n%s" % (
            proc.returncode, " ".join(cmd), proc.stderr.strip()))
    return proc.stdout


def defsym_flags(defs):
    flags = []
    for name, value in defs.items():
        flags += ["--defsym", "%s=%s" % (name, hex(value))]
    return flags


def nm_symbol(elf, nm, symbol=None):
    for line in run([nm, elf]).splitlines():
        fields = line.split()
        if len(fields) == 3 and (symbol is None or fields[2] == symbol):
            return int(fields[0], 16)
    if symbol is None:
        raise BuildError("%s: no symbols" % elf)
    raise BuildError("%s: symbol %s not found" % (elf, symbol))


def link_flat(src, lds, defs, work, stem, mc, lld, objcopy, nm):
    obj = os.path.join(work, stem + ".o")
    elf = os.path.join(work, stem + ".elf")
    out = os.path.join(work, stem + ".bin")
    run([mc, "--triple=dadao-unknown-elf", "-filetype=obj",
         "-I", REPO_ROOT] + defsym_flags(defs) + [src, "-o", obj])
    run([lld, "-z", "max-page-size=0x1000", "-T", lds, obj, "-o", elf])
    entry = nm_symbol(elf, nm, "_start")
    run([objcopy, "-O", "binary", elf, out])
    with open(out, "rb") as f:
        return f.read(), entry


def patch_power_magic(power_bin, symbol_off, boot_magic):
    word_off = symbol_off - BOOTROM_BASE
    if word_off < 0 or word_off + 4 > len(power_bin) or word_off % 4:
        raise BuildError("boot_magic_trap symbol outside the flat power segment")
    word = struct.unpack_from(">I", power_bin, word_off)[0]
    if (word >> 24) != 0x7F or ((word >> 18) & 0x3F) != 3:
        raise BuildError("boot_magic_trap is not `trap cfx_hmon, ...` (%#x)" % word)
    if (word & 0x3FFFF) != DEFAULT_BOOT_MAGIC:
        raise BuildError("boot_magic_trap immediate %#x is not the source "
                         "boot_magic %#x" % (word & 0x3FFFF, DEFAULT_BOOT_MAGIC))
    patched = (word & ~0x3FFFF) | (boot_magic & 0x3FFFF)
    out = bytearray(power_bin)
    struct.pack_into(">I", out, word_off, patched)
    return bytes(out)


BOOTROM_BASE = None
HMON_BASE = None


def apply_profile(name="tiny"):
    global BOOTROM_BASE, HMON_BASE, BOOTROM_SIZE
    prof = machine_profile.load(name)
    BOOTROM_BASE = prof["bootrom_base"]
    BOOTROM_SIZE = prof["bootrom_size"]
    HMON_BASE = machine_profile.HMON_BASE


def layout(power_src, power_lds, hmon_src, hmon_lds, tools, boot_magic,
           power_defs, inject_unaligned=False, hmon_off_delta=0,
           power_hmon_off_delta=0):
    mc, lld, objcopy, nm = tools
    with tempfile.TemporaryDirectory(prefix="tinyboot-") as td:
        hmon_bin, hmon_entry = link_flat(
            hmon_src, hmon_lds, {}, td, "hmon", mc, lld, objcopy, nm)
        if not hmon_bin:
            raise BuildError("hmon flat segment is empty")
        hmon_size = align8(len(hmon_bin))
        if hmon_size > HMON_SEG_MAX:
            raise BuildError("hmon segment is %d bytes > the 3 KiB code region "
                             "(%#x)" % (hmon_size, HMON_SEG_MAX))
        hmon_bin = hmon_bin + b"\x00" * (hmon_size - len(hmon_bin))
        layout_problems = hmon_layout_problems(hmon_bin)
        if layout_problems:
            raise BuildError("hmon code does not match the §6.2 data-page "
                             "contract: " + "; ".join(layout_problems))

        hmon_off = 0
        power_bin = b""
        converged = False
        for _ in range(8):
            pdefs = dict(power_defs)
            pdefs.update({"HMON_OFF": hmon_off + power_hmon_off_delta,
                          "HMON_SIZE": hmon_size,
                          "HMON_TARGET": hmon_entry})
            power_bin, _ = link_flat(
                power_src, power_lds, pdefs, td, "power", mc, lld, objcopy, nm)
            if not power_bin:
                raise BuildError("power flat segment is empty")
            new_off = align8(len(power_bin)) + hmon_off_delta
            if inject_unaligned:
                new_off += 4
            if new_off == hmon_off:
                converged = True
                break
            hmon_off = new_off
        if not converged and not (inject_unaligned or hmon_off_delta):
            raise BuildError("Tiny layout did not converge (power segment "
                             "size oscillates around the aligned hmon offset)")
        if hmon_off % 8:
            raise BuildError("hmon offset %#x is not 8-byte aligned "
                             "(sdd/spec/Kaiwu §6.1)" % hmon_off)
        if hmon_off + hmon_size > BOOTROM_SIZE:
            raise BuildError("hmon segment [%#x, %#x) overflows the %#x-byte "
                             "BootROM" % (hmon_off, hmon_off + hmon_size,
                                          BOOTROM_SIZE))
        # final relink with the real offset
        pdefs = dict(power_defs)
        pdefs.update({"HMON_OFF": hmon_off + power_hmon_off_delta,
                      "HMON_SIZE": hmon_size,
                      "HMON_TARGET": hmon_entry})
        power_bin, _ = link_flat(
            power_src, power_lds, pdefs, td, "power2", mc, lld, objcopy, nm)
        if not (inject_unaligned or hmon_off_delta) and \
                align8(len(power_bin)) != hmon_off:
            raise BuildError("power size changed after the final link "
                             "(offset %#x, aligned size %#x)"
                             % (hmon_off, align8(len(power_bin))))
        sym = nm_symbol(os.path.join(td, "power2.elf"), nm, "boot_magic_trap")
        power_bin = patch_power_magic(power_bin, sym, boot_magic)
    return {
        "power": {"bin": power_bin, "offset": 0, "size": len(power_bin)},
        "hmon": {"bin": hmon_bin, "offset": hmon_off, "size": hmon_size,
                 "entry": hmon_entry},
    }


def assemble_image(seg, max_size):
    image = bytearray(BOOTROM_SIZE)
    for name in ("power", "hmon"):
        s = seg[name]
        if s["offset"] % 8 or s["size"] % 8:
            raise BuildError("%s offset/size is not 8-byte aligned" % name)
        if s["offset"] + s["size"] > BOOTROM_SIZE:
            raise BuildError("%s overflows the BootROM" % name)
        image[s["offset"]:s["offset"] + s["size"]] = s["bin"]
    if len(image) > max_size:
        raise BuildError("image is %d bytes > %d" % (len(image), max_size))
    return bytes(image)


def manifest(seg, boot_magic):
    return {
        "profile": "tiny",
        "bootrom_size": BOOTROM_SIZE,
        "boot_magic": boot_magic,
        "segments": {
            name: {"offset": seg[name]["offset"], "size": seg[name]["size"],
                   "entry": seg[name].get("entry")}
            for name in ("power", "hmon")
        },
    }


def verify_image(image, meta):
    if len(image) != meta["bootrom_size"]:
        raise BuildError("verify: image is %d bytes, expected %d"
                         % (len(image), meta["bootrom_size"]))
    seg = meta["segments"]
    if seg["power"]["offset"] != 0:
        raise BuildError("verify: power is not at image offset 0")
    end = 0
    for name in ("power", "hmon"):
        s = seg[name]
        if s["offset"] % 8 or s["size"] % 8:
            raise BuildError("verify: %s offset/size not 8-byte aligned" % name)
        if s["offset"] != end and name != "power":
            raise BuildError("verify: %s is not contiguous" % name)
        if not any(image[s["offset"]:s["offset"] + s["size"]]):
            raise BuildError("verify: %s segment is empty" % name)
        end = s["offset"] + s["size"]
    if seg["hmon"]["size"] > HMON_SEG_MAX:
        raise BuildError("verify: hmon segment exceeds the 3 KiB code region")
    if any(image[end:]):
        raise BuildError("verify: tail after hmon is not zero")
    hmon = image[seg["hmon"]["offset"]:seg["hmon"]["offset"] + seg["hmon"]["size"]]
    problems = hmon_layout_problems(hmon)
    if problems:
        raise BuildError("verify: " + "; ".join(problems))


def to_hex(image, comment_lines, ranges, width=32):
    lines = ["# " + c if c else "#" for c in comment_lines]
    for start, end in ranges:
        lines.append("@%06x" % start)
        for k in range(start, end, width):
            lines.append(" ".join("%02x" % b for b in image[k:min(k + width, end)]))
    return "\n".join(lines) + "\n"


def hex_to_bytes(path, size=BOOTROM_SIZE):
    image = bytearray(size)
    pos = 0
    with open(path) as f:
        for lineno, raw in enumerate(f, 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            if line.startswith("@"):
                try:
                    pos = int(line[1:], 16)
                except ValueError:
                    raise BuildError("%s:%d: bad offset line %r" % (path, lineno, line))
                if pos > size:
                    raise BuildError("%s:%d: offset %#x is past the image" % (path, lineno, pos))
                continue
            digits = "".join(line.split())
            if len(digits) % 2:
                raise BuildError("%s:%d: odd number of hex digits" % (path, lineno))
            for k in range(0, len(digits), 2):
                if pos >= size:
                    raise BuildError("%s:%d: data runs past the image" % (path, lineno))
                image[pos] = int(digits[k:k + 2], 16)
                pos += 1
    return bytes(image)


def check_hex(image_path, hex_path):
    with open(image_path, "rb") as f:
        image = f.read()
    decoded = hex_to_bytes(hex_path, len(image))
    if decoded == image:
        print("check-hex: %s matches %s (%d bytes)" % (hex_path, image_path, len(image)))
        return 0
    if len(decoded) != len(image):
        print("check-hex: FAIL: %s decodes to %d bytes, image is %d"
              % (hex_path, len(decoded), len(image)), file=sys.stderr)
        return 1
    for i in range(len(image)):
        if decoded[i] != image[i]:
            print("check-hex: FAIL: first difference at offset %#06x (hex=%02x image=%02x)"
                  % (i, decoded[i], image[i]), file=sys.stderr)
            return 1
    return 1


def write_manifest(out_dir, out_name, meta):
    path = os.path.join(out_dir, os.path.splitext(out_name)[0] + ".layout.json")
    with open(path, "w") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    return path


def do_build(args, boot_magic, out_name, extra_power_defs=()):
    tools = (args.llvm_mc, args.ld_lld, args.llvm_objcopy, args.llvm_nm)
    power_defs = dict(args.power_defs)
    power_defs.update(extra_power_defs)
    seg = layout(args.power_src, args.power_lds, args.hmon_src, args.hmon_lds,
                 tools, boot_magic, power_defs,
                 inject_unaligned=args.inject_unaligned,
                 hmon_off_delta=args.inject_hmon_off_delta,
                 power_hmon_off_delta=args.inject_power_hmon_off_delta)
    image = assemble_image(seg, args.max_segment_size)
    meta = manifest(seg, boot_magic)
    verify_image(image, meta)
    os.makedirs(args.out_dir, exist_ok=True)
    out_path = os.path.join(args.out_dir, out_name)
    with open(out_path, "wb") as f:
        f.write(image)
    write_manifest(args.out_dir, out_name, meta)
    print("tiny-bootrom: layout power@%#06x(%d) hmon@%#06x(%d)"
          % (seg["power"]["offset"], seg["power"]["size"],
             seg["hmon"]["offset"], seg["hmon"]["size"]))
    print("tiny-bootrom: wrote %s (%d bytes)" % (out_path, len(image)))
    return out_path, image, meta


def dump(image_path):
    meta_path = os.path.splitext(image_path)[0] + ".layout.json"
    try:
        with open(meta_path) as f:
            meta = json.load(f)
    except OSError:
        raise BuildError("%s: missing layout sidecar %s" % (image_path, meta_path))
    with open(image_path, "rb") as f:
        image = f.read()
    print("dump: %s = %d bytes" % (image_path, len(image)))
    if len(image) != meta["bootrom_size"]:
        print("dump: FAIL: size is not %d" % meta["bootrom_size"], file=sys.stderr)
        return 1
    for name, s in meta["segments"].items():
        print("dump: %-5s offset=%#06x size=%d entry=%s"
              % (name, s["offset"], s["size"],
                 hex(s["entry"]) if s.get("entry") is not None else "-"))
    nonzero = sum(1 for b in image if b)
    print("dump: non-zero bytes = %d of %d" % (nonzero, len(image)))
    return 0


def parse_defsym(values):
    out = {}
    for item in values or ():
        if "=" not in item:
            raise SystemExit("bad --power-defsym %r (expected NAME=VALUE)" % item)
        name, value = item.split("=", 1)
        out[name] = int(value, 0)
    return out


def self_test(args):
    print("self-test: building a private copy")
    with tempfile.TemporaryDirectory(prefix="tinyboot-selftest-") as td:
        st = argparse.Namespace(**vars(args))
        st.out_dir = td
        path, image, meta = do_build(st, DEFAULT_BOOT_MAGIC, "self-test.bin")
        seg = meta["segments"]
        ranges = [(s["offset"], s["offset"] + s["size"])
                  for s in (seg["power"], seg["hmon"])]
        hex_path = os.path.join(td, "self-test.hex")
        with open(hex_path, "w") as f:
            f.write(to_hex(image, ["self-test"], ranges))
        if check_hex(path, hex_path) != 0:
            raise BuildError("self-test: hex round-trip did not match")
        print("self-test: hex round-trip PASS")
        bad = bytearray(image)
        bad[seg["hmon"]["offset"]] ^= 0xFF
        bad_hex = os.path.join(td, "bad.hex")
        with open(bad_hex, "w") as f:
            f.write(to_hex(bad, ["injected"], ranges))
        if check_hex(path, bad_hex) == 0:
            raise BuildError("self-test: hex check accepted a corrupted image")
        print("self-test: injected hex corruption rejected PASS")

        neg = argparse.Namespace(**vars(st))
        neg.max_segment_size = 64
        try:
            do_build(neg, DEFAULT_BOOT_MAGIC, "neg.bin")
        except BuildError:
            print("self-test: injected --max-segment-size=64 rejected PASS")
        else:
            raise BuildError("self-test: injected size limit was not enforced")

        neg2 = argparse.Namespace(**vars(st))
        neg2.inject_unaligned = True
        try:
            do_build(neg2, DEFAULT_BOOT_MAGIC, "unaligned.bin")
        except BuildError as exc:
            print("self-test: injected unaligned hmon offset rejected PASS (%s)"
                  % str(exc).splitlines()[0])
        else:
            raise BuildError("self-test: unaligned offset was not rejected")
    print("self-test: PASS")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--power-src", default=None)
    ap.add_argument("--power-lds", default=None)
    ap.add_argument("--hmon-src", default=None)
    ap.add_argument("--hmon-lds", default=None)
    ap.add_argument("--llvm-mc", default=None)
    ap.add_argument("--ld-lld", default=None)
    ap.add_argument("--llvm-objcopy", default=None)
    ap.add_argument("--llvm-nm", default=None)
    ap.add_argument("--power-defsym", action="append", default=[],
                    metavar="NAME=VALUE")
    ap.add_argument("--boot-magic", default=hex(DEFAULT_BOOT_MAGIC))
    ap.add_argument("--max-segment-size", type=int,
                    default=max(BOOTROM_SIZE, HMON_SEG_MAX))
    ap.add_argument("--inject-hmon-off-delta", type=int, default=0,
                    help=argparse.SUPPRESS)
    ap.add_argument("--inject-unaligned", action="store_true",
                    help=argparse.SUPPRESS)
    ap.add_argument("--inject-power-hmon-off-delta", type=int, default=0,
                    help=argparse.SUPPRESS)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--out-name", default="bootrom_tiny.bin")
    ap.add_argument("--hex-out", default=None)
    ap.add_argument("--check-hex", nargs=2, metavar=("IMAGE", "HEX"), default=None)
    ap.add_argument("--dump", default=None, help="print a layout report for IMAGE")
    args = ap.parse_args()

    try:
        apply_profile("tiny")
        if args.check_hex:
            return check_hex(args.check_hex[0], args.check_hex[1])
        if args.dump:
            return dump(args.dump)
    except BuildError as exc:
        print("tiny-bootrom: FAIL: %s" % exc, file=sys.stderr)
        return 1

    missing = [n for n in ("out_dir", "power_src", "power_lds", "hmon_src",
                           "hmon_lds", "llvm_mc", "ld_lld", "llvm_objcopy",
                           "llvm_nm")
               if getattr(args, n) is None]
    if missing:
        print("tiny-bootrom: FAIL: missing required options: %s"
              % ", ".join("--" + m.replace("_", "-") for m in missing),
              file=sys.stderr)
        return 2

    boot_magic = int(args.boot_magic, 0)
    if not 0 < boot_magic < 0x3FF00:
        print("tiny-bootrom: boot-magic must be non-zero and below the "
              "semihosting tag range", file=sys.stderr)
        return 2
    args.power_defs = parse_defsym(args.power_defsym)

    try:
        if args.self_test:
            return self_test(args)
        path, image, meta = do_build(args, boot_magic, args.out_name)
        if args.hex_out:
            seg = meta["segments"]
            ranges = [(s["offset"], s["offset"] + s["size"])
                      for s in (seg["power"], seg["hmon"])]
            with open(args.hex_out, "w") as f:
                f.write(to_hex(image, [
                    "Kaiwu-Tiny fixed BootROM image",
                    "Generated by firmware/build/build_tiny_bootrom.py"
                    " — do not edit.",
                    "Layout: power flat @%#06x (%d B), hmon flat @%#06x (%d B);"
                    % (seg["power"]["offset"], seg["power"]["size"],
                       seg["hmon"]["offset"], seg["hmon"]["size"]),
                    "8-byte aligned, no index table.",
                ], ranges))
            print("tiny-bootrom: wrote hex %s" % args.hex_out)
    except (BuildError, TypeError) as exc:
        print("tiny-bootrom: FAIL: %s" % exc, file=sys.stderr)
        return 1
    print("tiny-bootrom: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
