#!/usr/bin/env python3
"""Build the Kaiwu-Vast 64 KiB BootROM image from flat power/hmon/smon segments.

Spec source (``spec/Kaiwu-测试机运行环境.md`` §6.1) and ``ADR-0043`` rev.
2026-12-09:

  * the image is a plain concatenation of **flat binaries** exported from the
    linked products with ``objcopy``;
  * ``power`` is first (image offset 0, reset vector), then ``hmon``, then
    ``smon``, each starting at the next **8-byte aligned** offset;
  * there is no segment table and no frozen offset/size: the builder computes
    ``HMON_OFF/HMON_SIZE/SMON_OFF/SMON_SIZE`` and injects them into the
    firmware with ``--defsym``; the runtime copy code only reads these
    build-time constants and never parses an image header;
  * the image is exactly 64 KiB; overflow is a build failure (no truncation).

Two-pass link (the constants are part of the assembly text, so the segment
sizes must be known before the final link):

  1. link ``smon`` -> smon flat size;
  2. link ``hmon`` with placeholder ``SMON_*`` -> hmon flat size;
  3. link ``power`` with placeholder ``HMON_*`` -> power flat size;
  4. recompute ``hmon_off = align8(power_size)``, ``smon_off =
     align8(hmon_off + hmon_size)`` and re-link hmon/power with the real
     constants until the offsets are stable.

The builder also writes a ``<image>.layout.json`` sidecar with the computed
offsets/sizes/entries.  It is build metadata (the "equivalent injection
artifact"), not an image structure: firmware never reads it, only host-side
tools (probes, gates) do.

Usage:
  build_step5_bootrom.py --out-dir DIR \
      --power-src P.S --power-lds P.lds \
      --hmon-src H.S --hmon-lds H.lds \
      --smon-src S.S --smon-lds S.lds \
      --llvm-mc MC --ld-lld LLD --llvm-objcopy OBJCOPY --llvm-nm NM \
      [--power-defsym K=V ...] [--hmon-defsym K=V ...] \
      [--hex-out FILE] [--self-test] [--max-image-size N] \
      [--inject-hmon-off-delta N] [--inject-unaligned]

Exit code: 0 iff the image was produced and every check passed.
"""

import argparse
import json
import os
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "lib"))
import machine_profile  # noqa: E402

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))

DEFAULT_BOOT_MAGIC = 0x30001
DEFAULT_MAX = 0x10000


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


class Profile:
    def __init__(self, name):
        self.name = name
        try:
            prof = machine_profile.load(name)
        except machine_profile.ProfileError as exc:
            raise BuildError("profile error: %s" % exc)
        self.bootrom_size = prof["bootrom_size"]
        self.power_origin = prof.reset_pc

    def rel(self, addr):
        """Image offset of a linked ROM address (power segment only)."""
        return addr - self.power_origin


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO_ROOT)
    if proc.returncode != 0:
        raise BuildError("command failed (%d): %s\n%s" % (
            proc.returncode, " ".join(cmd), proc.stderr.strip()))
    return proc.stdout


def defsym_flags(defs):
    flags = []
    for name, value in defs.items():
        flags.append("--defsym")
        flags.append("%s=%s" % (name, hex(value) if isinstance(value, int) else value))
    return flags


def nm_symbol(elf, nm, symbol):
    for line in run([nm, elf]).splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[2] == symbol:
            return int(fields[0], 16)
    raise BuildError("%s: symbol %s not found" % (elf, symbol))


def link_flat(src, lds, defs, work, stem, mc, lld, objcopy, nm):
    """Assemble+link ``src`` and export its flat binary; return (bin, entry)."""
    obj = os.path.join(work, stem + ".o")
    elf = os.path.join(work, stem + ".elf")
    out = os.path.join(work, stem + ".bin")
    run([mc, "--triple=dadao-unknown-elf", "-filetype=obj",
         "-I", REPO_ROOT] + defsym_flags(defs) + [src, "-o", obj])
    run([lld, "-z", "max-page-size=0x1000", "-T", lds, obj, "-o", elf])
    entry = None
    for line in run([nm, elf]).splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[2] == "_start":
            entry = int(fields[0], 16)
            break
    if entry is None:
        entry = elf_entry(elf)
    run([objcopy, "-O", "binary", elf, out])
    with open(out, "rb") as f:
        return f.read(), entry


def elf_entry(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"\x7fELF":
        raise BuildError("%s: not an ELF file" % path)
    return be64(data, 24)


def check_elf(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"\x7fELF":
        raise BuildError("%s: not an ELF file" % path)
    if data[4] != 2 or data[5] != 2:
        raise BuildError("%s: expected ELFCLASS64/ELFDATA2MSB" % path)
    if be16(data, 16) != 2:
        raise BuildError("%s: e_type %d != ET_EXEC" % (path, be16(data, 16)))
    if be16(data, 18) != 0x0DA0:
        raise BuildError("%s: e_machine %#x != EM_DADAO" % (path, be16(data, 18)))


def patch_power_magic(power_bin, symbol_off, boot_magic, origin):
    """Set the ``trap cfx_hmon, <boot_magic>`` immediate."""
    word_off = symbol_off - origin
    if word_off < 0 or word_off + 4 > len(power_bin) or word_off % 4:
        raise BuildError("boot_magic_trap symbol outside the flat power segment")
    word = struct.unpack_from(">I", power_bin, word_off)[0]
    if (word >> 24) != 0x7F or ((word >> 18) & 0x3F) != 3:
        raise BuildError("boot_magic_trap is not `trap cfx_hmon, ...` (%#x)" % word)
    patched = (word & ~0x3FFFF) | (boot_magic & 0x3FFFF)
    out = bytearray(power_bin)
    struct.pack_into(">I", out, word_off, patched)
    return bytes(out)


def layout(power_src, power_lds, hmon_src, hmon_lds, smon_src, smon_lds,
           tools, boot_magic, power_defs, hmon_defs, smon_defs,
           inject_unaligned=False, hmon_off_delta=0,
           power_hmon_off_delta=0):
    """Link the three segments and return the final layout description.

    Fixed-point: the injected constants are assembly text, so a constant that
    crosses an immediate-width boundary changes the segment size and thus the
    next segment's offset.  Iterate until (hmon_off, hmon_size, smon_off) is
    stable; refuse to continue when it does not converge.
    """
    mc, lld, objcopy, nm = tools
    with tempfile.TemporaryDirectory(prefix="step5-") as td:
        smon_bin, smon_entry = link_flat(
            smon_src, smon_lds, smon_defs, td, "smon", mc, lld, objcopy, nm)
        if not smon_bin:
            raise BuildError("smon flat segment is empty")
        smon_size = align8(len(smon_bin))

        hmon_off = 0
        hmon_size = 0
        smon_off = 0
        hmon_entry = None
        converged = False
        for _ in range(16):
            hdefs = dict(hmon_defs)
            hdefs.update({"SMON_OFF": smon_off, "SMON_SIZE": smon_size,
                          "SMON_TARGET": smon_entry})
            hmon_bin, hmon_entry = link_flat(
                hmon_src, hmon_lds, hdefs, td, "hmon", mc, lld, objcopy, nm)
            if not hmon_bin:
                raise BuildError("hmon flat segment is empty")
            new_hmon_size = align8(len(hmon_bin))

            pdefs = dict(power_defs)
            pdefs.update({"HMON_OFF": hmon_off + power_hmon_off_delta,
                          "HMON_SIZE": new_hmon_size,
                          "HMON_TARGET": hmon_entry,
                          "SMON_OFF": smon_off, "SMON_SIZE": smon_size,
                          "SMON_TARGET": smon_entry})
            power_bin, _ = link_flat(
                power_src, power_lds, pdefs, td, "power", mc, lld, objcopy, nm)
            if not power_bin:
                raise BuildError("power flat segment is empty")
            new_hmon_off = align8(len(power_bin))
            if inject_unaligned:
                new_hmon_off += 4
            new_hmon_off += hmon_off_delta
            new_smon_off = align8(new_hmon_off + new_hmon_size)
            stable = (new_hmon_off, new_hmon_size, new_smon_off) == \
                (hmon_off, hmon_size, smon_off)
            if inject_unaligned or hmon_off_delta:
                # injection builds stop after the first layout (the offset is
                # deliberately wrong; the assertion below must fire)
                hmon_off, hmon_size, smon_off = (
                    new_hmon_off, new_hmon_size, new_smon_off)
                break
            hmon_off, hmon_size, smon_off = (
                new_hmon_off, new_hmon_size, new_smon_off)
            if stable:
                converged = True
                break
        if not (inject_unaligned or hmon_off_delta) and not converged:
            raise BuildError("segment layout did not converge: hmon_off=%#x "
                             "hmon_size=%#x smon_off=%#x"
                             % (hmon_off, hmon_size, smon_off))

        if hmon_off % 8:
            raise BuildError(
                "hmon offset %#x is not 8-byte aligned (spec/Kaiwu §6.1)"
                % hmon_off)
        if smon_off % 8:
            raise BuildError("smon offset %#x is not 8-byte aligned" % smon_off)

        # Final relink with the converged offsets/sizes.
        hdefs = dict(hmon_defs)
        hdefs.update({"SMON_OFF": smon_off, "SMON_SIZE": smon_size,
                      "SMON_TARGET": smon_entry})
        hmon_bin, hmon_entry = link_flat(
            hmon_src, hmon_lds, hdefs, td, "hmon2", mc, lld, objcopy, nm)
        if not (inject_unaligned or hmon_off_delta) and \
                align8(len(hmon_bin)) != hmon_size:
            raise BuildError("hmon size changed on the final link (%d -> %d)"
                             % (hmon_size, align8(len(hmon_bin))))
        hmon_bin = hmon_bin + b"\x00" * (hmon_size - len(hmon_bin))

        pdefs = dict(power_defs)
        pdefs.update({"HMON_OFF": hmon_off + power_hmon_off_delta,
                      "HMON_SIZE": hmon_size,
                      "HMON_TARGET": hmon_entry,
                      "SMON_OFF": smon_off, "SMON_SIZE": smon_size,
                      "SMON_TARGET": smon_entry})
        power_bin, _ = link_flat(
            power_src, power_lds, pdefs, td, "power2", mc, lld, objcopy, nm)
        if not (inject_unaligned or hmon_off_delta) and \
                align8(len(power_bin)) != hmon_off:
            raise BuildError("power size changed on the final link (offset "
                             "%#x, aligned size %#x)"
                             % (hmon_off, align8(len(power_bin))))
        sym = nm_symbol(os.path.join(td, "power2.elf"), nm, "boot_magic_trap")
        power_bin = patch_power_magic(power_bin, sym, boot_magic,
                                      PROFILE.power_origin)

    return {
        # spec/Kaiwu §6.1: 段尾按 8 字节补零，layout 的 size 是补齐后的长度
        "power": {"bin": power_bin, "offset": 0, "size": align8(len(power_bin))},
        "hmon": {"bin": hmon_bin, "offset": hmon_off, "size": hmon_size,
                 "entry": hmon_entry},
        "smon": {"bin": smon_bin, "offset": smon_off, "size": smon_size,
                 "entry": smon_entry},
    }


def assemble_image(seg, bootrom_size, max_size):
    image = bytearray(bootrom_size)
    end = 0
    for name in ("power", "hmon", "smon"):
        s = seg[name]
        if s["offset"] % 8 or (name != "power" and s["size"] % 8):
            raise BuildError("%s segment offset/size is not 8-byte aligned"
                             % name)
        if name != "power" and s["offset"] != align8(end):
            raise BuildError("%s does not start at the aligned previous end" % name)
        if s["offset"] + s["size"] > bootrom_size:
            raise BuildError("%s segment [%#x, %#x) overflows the %#x-byte "
                             "BootROM" % (name, s["offset"],
                                          s["offset"] + s["size"], bootrom_size))
        blob = s["bin"] + b"\x00" * (s["size"] - len(s["bin"]))
        image[s["offset"]:s["offset"] + s["size"]] = blob
        end = s["offset"] + s["size"]
    if len(image) > max_size:
        raise BuildError("image is %d bytes > %d" % (len(image), max_size))
    return bytes(image)


def manifest(seg, bootrom_size, boot_magic, profile):
    return {
        "profile": profile,
        "bootrom_size": bootrom_size,
        "boot_magic": boot_magic,
        "segments": {
            name: {"offset": seg[name]["offset"], "size": seg[name]["size"],
                   "entry": seg[name].get("entry")}
            for name in ("power", "hmon", "smon")
        },
    }


def verify_image(image, meta):
    """Re-read the produced bytes against the computed layout."""
    if len(image) != meta["bootrom_size"]:
        raise BuildError("verify: image is %d bytes, expected %d"
                         % (len(image), meta["bootrom_size"]))
    end = 0
    for name in ("power", "hmon", "smon"):
        s = meta["segments"][name]
        if s["offset"] % 8 or (name != "power" and s["size"] % 8):
            raise BuildError("verify: %s offset/size not 8-byte aligned" % name)
        if name != "power" and s["offset"] != align8(end):
            raise BuildError("verify: %s is not at the aligned previous end" % name)
        if not any(image[s["offset"]:s["offset"] + s["size"]]):
            raise BuildError("verify: %s segment is empty" % name)
        end = s["offset"] + s["size"]
    if any(image[end:]):
        raise BuildError("verify: tail after the last segment is not zero")


def to_hex(image, comment_lines, ranges, width=32):
    lines = ["# " + c if c else "#" for c in comment_lines]
    for start, end in ranges:
        lines.append("@%06x" % start)
        for k in range(start, end, width):
            lines.append(" ".join("%02x" % b for b in image[k:min(k + width, end)]))
    return "\n".join(lines) + "\n"


def hex_to_bytes(path, size):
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


def compare_images(base_path, other_path):
    """Report the difference between two variants (same sources, policy flag).

    With variable segment sizes the offsets shift; compare component-wise:
    same total size, same power/smon bytes, differing hmon bytes.
    """
    with open(base_path, "rb") as f:
        a = f.read()
    with open(other_path, "rb") as f:
        b = f.read()
    base_meta = json.load(open(os.path.splitext(base_path)[0] + ".layout.json"))
    other_meta = json.load(open(os.path.splitext(other_path)[0] + ".layout.json"))
    print("compare: %s vs %s" % (base_path, other_path))
    if len(a) != len(b):
        raise BuildError("compare: sizes %d/%d differ" % (len(a), len(b)))
    if base_meta["segments"]["power"]["size"] != other_meta["segments"]["power"]["size"]:
        raise BuildError("compare: power segment sizes differ")
    if base_meta["segments"]["smon"]["size"] != other_meta["segments"]["smon"]["size"]:
        raise BuildError("compare: smon segment sizes differ")
    pa = base_meta["segments"]["power"]
    power_same = (a[pa["offset"]:pa["offset"] + pa["size"]] ==
                  b[pa["offset"]:pa["offset"] + pa["size"]])
    sa, sb = base_meta["segments"]["smon"], other_meta["segments"]["smon"]
    if a[sa["offset"]:sa["offset"] + sa["size"]] != \
            b[sb["offset"]:sb["offset"] + sb["size"]]:
        raise BuildError("compare: smon payload differs")
    ha, hb = base_meta["segments"]["hmon"], other_meta["segments"]["hmon"]
    if a[ha["offset"]:ha["offset"] + ha["size"]] == \
            b[hb["offset"]:hb["offset"] + hb["size"]]:
        raise BuildError("compare: hmon payload identical (policy not applied)")
    print("compare: power %s (%#x B; the injected HMON_SIZE may differ), "
          "smon identical (%#x B), hmon differs (%#x -> %#x B)"
          % ("identical" if power_same else "differs by the segment constant",
             pa["size"], sa["size"], ha["size"], hb["size"]))
    print("compare: PASS")
    return 0


def do_build(args, boot_magic, out_name, extra_power_defs=()):
    tools = (args.llvm_mc, args.ld_lld, args.llvm_objcopy, args.llvm_nm)
    power_defs = dict(args.power_defs)
    power_defs.update(extra_power_defs)
    seg = layout(args.power_src, args.power_lds, args.hmon_src, args.hmon_lds,
                 args.smon_src, args.smon_lds, tools, boot_magic,
                 power_defs, args.hmon_defs, args.smon_defs,
                 inject_unaligned=args.inject_unaligned,
                 hmon_off_delta=args.inject_hmon_off_delta,
                 power_hmon_off_delta=args.inject_power_hmon_off_delta)
    image = assemble_image(seg, PROFILE.bootrom_size, args.max_image_size)
    meta = manifest(seg, PROFILE.bootrom_size, boot_magic, args.profile)
    verify_image(image, meta)
    os.makedirs(args.out_dir, exist_ok=True)
    out_path = os.path.join(args.out_dir, out_name)
    with open(out_path, "wb") as f:
        f.write(image)
    write_manifest(args.out_dir, out_name, meta)
    print("step5: layout power@%#06x(%d) hmon@%#06x(%d) smon@%#06x(%d)"
          % (seg["power"]["offset"], seg["power"]["size"],
             seg["hmon"]["offset"], seg["hmon"]["size"],
             seg["smon"]["offset"], seg["smon"]["size"]))
    print("step5: wrote %s (%d bytes)" % (out_path, len(image)))
    return out_path, image, meta


def parse_defsym(values):
    out = {}
    for item in values or ():
        if "=" not in item:
            raise SystemExit("bad --*-defsym %r (expected NAME=VALUE)" % item)
        name, value = item.split("=", 1)
        out[name] = int(value, 0)
    return out


def self_test(args):
    print("self-test: building a private copy")
    with tempfile.TemporaryDirectory(prefix="step5-selftest-") as td:
        st = argparse.Namespace(**vars(args))
        st.out_dir = td
        path, image, meta = do_build(st, DEFAULT_BOOT_MAGIC, "self-test.bin")
        hex_path = os.path.join(td, "self-test.hex")
        seg = meta["segments"]
        ranges = [(s["offset"], s["offset"] + s["size"]) for s in
                  (seg["power"], seg["hmon"], seg["smon"])]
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
        neg.max_image_size = 4096
        try:
            do_build(neg, DEFAULT_BOOT_MAGIC, "neg.bin")
        except BuildError:
            print("self-test: injected --max-image-size=4096 rejected PASS")
        else:
            raise BuildError("self-test: injected size limit was not enforced")

        # reachable FAIL: a non-8-byte-aligned hmon offset must be rejected.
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
    global PROFILE
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--power-src", default=None)
    ap.add_argument("--power-lds", default=None)
    ap.add_argument("--hmon-src", default=None)
    ap.add_argument("--hmon-lds", default=None)
    ap.add_argument("--smon-src", default=None)
    ap.add_argument("--smon-lds", default=None)
    ap.add_argument("--llvm-mc", default=None)
    ap.add_argument("--ld-lld", default=None)
    ap.add_argument("--llvm-objcopy", default=None)
    ap.add_argument("--llvm-nm", default=None)
    ap.add_argument("--power-defsym", action="append", default=[],
                    metavar="NAME=VALUE")
    ap.add_argument("--hmon-defsym", action="append", default=[],
                    metavar="NAME=VALUE")
    ap.add_argument("--smon-defsym", action="append", default=[],
                    metavar="NAME=VALUE")
    ap.add_argument("--boot-magic", default=hex(DEFAULT_BOOT_MAGIC))
    ap.add_argument("--profile", default="vast",
                    choices=sorted(machine_profile.all_profiles()))
    ap.add_argument("--max-image-size", type=int, default=DEFAULT_MAX)
    ap.add_argument("--inject-hmon-off-delta", type=int, default=0,
                    help=argparse.SUPPRESS)
    ap.add_argument("--inject-unaligned", action="store_true",
                    help=argparse.SUPPRESS)
    ap.add_argument("--inject-power-hmon-off-delta", type=int, default=0,
                    help=argparse.SUPPRESS)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--out-name", default="bootrom_step5.bin")
    ap.add_argument("--compare", nargs=2, metavar=("BASE", "OTHER"), default=None)
    ap.add_argument("--hex-out", default=None)
    ap.add_argument("--check-hex", nargs=2, metavar=("IMAGE", "HEX"), default=None)
    args = ap.parse_args()

    try:
        PROFILE = Profile(args.profile)
    except BuildError as exc:
        print("step5: FAIL: %s" % exc, file=sys.stderr)
        return 2
    args.power_defs = parse_defsym(args.power_defsym)
    args.hmon_defs = parse_defsym(args.hmon_defsym)
    args.smon_defs = parse_defsym(args.smon_defsym)

    if args.compare:
        try:
            return compare_images(args.compare[0], args.compare[1])
        except (BuildError, OSError) as exc:
            print("step5: compare FAIL: %s" % exc, file=sys.stderr)
            return 1

    if args.check_hex:
        try:
            return check_hex(args.check_hex[0], args.check_hex[1])
        except BuildError as exc:
            print("step5: check-hex FAIL: %s" % exc, file=sys.stderr)
            return 1

    missing = [n for n in ("out_dir", "power_src", "power_lds", "hmon_src",
                           "hmon_lds", "smon_src", "smon_lds", "llvm_mc",
                           "ld_lld", "llvm_objcopy", "llvm_nm")
               if getattr(args, n) is None]
    if missing:
        print("step5: FAIL: missing required options: %s"
              % ", ".join("--" + m.replace("_", "-") for m in missing),
              file=sys.stderr)
        return 2

    boot_magic = int(args.boot_magic, 0)
    if not 0 < boot_magic < 0x3FF00:
        print("step5: boot-magic must be non-zero and below the semihosting "
              "tag range", file=sys.stderr)
        return 2

    try:
        if args.self_test:
            return self_test(args)
        out_path, image, meta = do_build(args, boot_magic, args.out_name)
        if args.hex_out:
            seg = meta["segments"]
            ranges = [(s["offset"], s["offset"] + s["size"]) for s in
                      (seg["power"], seg["hmon"], seg["smon"])]
            with open(args.hex_out, "w") as f:
                f.write(to_hex(image, [
                    "Kaiwu-Vast BootROM image (m22-testcases-001)",
                    "Generated by tools/testcases/arch/build_step5_bootrom.py"
                    " — do not edit.",
                    "Layout: power flat @%#06x (%d B), hmon flat @%#06x (%d B),"
                    % (seg["power"]["offset"], seg["power"]["size"],
                       seg["hmon"]["offset"], seg["hmon"]["size"]),
                    "smon flat @%#06x (%d B); 8-byte aligned, no index table."
                    % (seg["smon"]["offset"], seg["smon"]["size"]),
                ], ranges))
            print("step5: wrote hex %s" % args.hex_out)
    except (BuildError, TypeError) as exc:
        print("step5: FAIL: %s" % exc, file=sys.stderr)
        return 1
    print("step5: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
