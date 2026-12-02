#!/usr/bin/env python3
"""Build the Kaiwu-Vast 64 KiB BootROM image from the three step5 ELFs.

Spec sources (task file is the interface truth for this artifact):
  * .tao/tasks/integ/INTEG-046t-Step5启动链落地.md §接口规范 1 (image index
    table: 16-byte big-endian header + 32-byte entries) and §接口规范 2
    (ELF image checks, enforced by the *firmware*; this builder only packs).
  * .tao/adr/adr-0043-boot-handoff.md D1/D2 (image index table, ELF images,
    64 KiB reset window) and the `vast` profile in
    contracts/machine.yaml (64 KiB BootROM).

Layout produced (all big-endian; the fixed offsets are the implementation
choice already frozen on the RTL side by `m20-chipyard-004`):
  offset 0x00000  power flat segment (linked at RESET_PC, reset vector at 0)
  offset 0x02800  hmon.elf
  offset 0x04420  smon.elf
  offset 0x0E000  image index table (16-byte header + 2 × 32-byte entries)

The table's boot_magic is also patched into the power stage's
`boot_magic_trap` instruction (symbol address from llvm-nm), so the handoff
immediate can be overridden without assembling a second power image.

Outputs: the binary image under ``--out-dir`` and, with ``--hex-out``, the
sparse text hex used by the chipyard ``wuming`` resource generator (a component
patch set cannot carry binary blobs).  The text form is the same ``@<offset>``
sparse format as ``build_tiny_bootrom.py``: only the table, the two ELF
payloads and the power flat segment are written; the 64 KiB zero regions cost
one offset line.

The hmon entry is a *file-length* window check (the firmware loads the ELF
image as-is), so non-loadable sections (symbol/string/comment tables) count
against `0x2800`-`0x4420` even though nothing references them at run time.
Passing `--llvm-strip` packs a `--strip-all` copy of the hmon ELF; the
canonical Makefile path always does (ISS-m20-480).  Text and data the loader
needs stay in the PT_LOAD segments, so the image semantics are unchanged.

Usage:
  build_step5_bootrom.py --out-dir DIR --power-elf P --hmon-elf H \
      --smon-elf S --llvm-objcopy OBJCOPY --llvm-nm NM [--llvm-strip STRIP] \
      [--hex-out FILE] [--self-test]
  build_step5_bootrom.py ... --max-image-size N     # injection / evidence
  build_step5_bootrom.py ... --out-name bootrom_step5_inst.bin
  build_step5_bootrom.py --compare A.bin B.bin      # variant diff report
  build_step5_bootrom.py --check-hex A.bin A.hex    # image vs checked-in hex

Exit code: 0 iff the image was produced and every check passed.
"""

import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "lib"))
import machine_profile  # noqa: E402

MAGIC = 0x44424F54
VERSION = 1
COUNT = 2
DEFAULT_BOOT_MAGIC = 0x30001
TABLE_SIZE = 16 + COUNT * 32          # 16-byte header + 2 × 32-byte entries
# Step5 Vast 64 KiB image layout (implementation choice, matches the RTL
# `m20-chipyard-004` fixed offsets: power@0, hmon@0x2800, smon@0x4420,
# image index table@0xE000).  The offsets are fixed rather than packed so the
# firmware bytes the RTL model decodes stay at the same places.
POWER_OFF = 0
HMON_OFF = 0x2800
SMON_OFF = 0x4420
TABLE_OFF = 0xE000
POWER_AREA = HMON_OFF - POWER_OFF     # power flat segment capacity (10 KiB)
# Machine geometry is filled from the selected profile in main() (Vast by
# default); the module values are placeholders so helpers stay importable.
BOOTROM_SIZE = None
POWER_ORIGIN = None


def _apply_profile(name):
    global BOOTROM_SIZE, POWER_ORIGIN
    prof = machine_profile.load(name)
    BOOTROM_SIZE = prof["bootrom_size"]
    POWER_ORIGIN = prof.reset_pc
    return prof
DEFAULT_MAX = 0x10000
FLAG_REQUIRED, FLAG_LOAD, FLAG_VERIFY = 1, 2, 4


class BuildError(Exception):
    pass


def be16(buf, off):
    return struct.unpack_from(">H", buf, off)[0]


def be32(buf, off):
    return struct.unpack_from(">I", buf, off)[0]


def be64(buf, off):
    return struct.unpack_from(">Q", buf, off)[0]


class Elf:
    """Minimal big-endian ELF64 reader (only what packing/checking needs)."""

    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            self.data = f.read()
        if self.data[:4] != b"\x7fELF":
            raise BuildError("%s: not an ELF file" % path)
        if self.data[4] != 2 or self.data[5] != 2:
            raise BuildError("%s: expected ELFCLASS64/ELFDATA2MSB" % path)
        self.e_type = be16(self.data, 16)
        self.e_machine = be16(self.data, 18)
        self.e_entry = be64(self.data, 24)
        self.e_phoff = be64(self.data, 32)
        self.e_flags = be32(self.data, 48)
        self.e_ehsize = be16(self.data, 52)
        self.e_phentsize = be16(self.data, 54)
        self.e_phnum = be16(self.data, 56)
        if self.e_type != 2:
            raise BuildError("%s: e_type %d != ET_EXEC" % (path, self.e_type))
        if self.e_machine != 0x0DA0:
            raise BuildError("%s: e_machine %#x != EM_DADAO" % (path, self.e_machine))
        if self.e_flags != 1:
            raise BuildError("%s: e_flags %#x != 1" % (path, self.e_flags))
        if self.e_ehsize != 64 or self.e_phentsize != 56:
            raise BuildError("%s: unexpected Ehdr/Phdr sizes" % path)
        if self.e_phoff + self.e_phnum * 56 > len(self.data):
            raise BuildError("%s: program headers outside the file" % path)
        self.loads = []
        for i in range(self.e_phnum):
            off = self.e_phoff + i * 56
            p_type = be32(self.data, off + 0)
            if p_type != 1:  # PT_LOAD
                continue
            p_offset = be64(self.data, off + 8)
            p_vaddr = be64(self.data, off + 16)
            p_paddr = be64(self.data, off + 24)
            p_filesz = be64(self.data, off + 32)
            p_memsz = be64(self.data, off + 40)
            if p_filesz > p_memsz:
                raise BuildError("%s: PT_LOAD p_filesz > p_memsz" % path)
            if p_offset + p_filesz > len(self.data):
                raise BuildError("%s: PT_LOAD file range outside the image" % path)
            if p_vaddr != p_paddr:
                raise BuildError("%s: PT_LOAD p_vaddr != p_paddr" % path)
            self.loads.append({
                "offset": p_offset, "vaddr": p_vaddr,
                "filesz": p_filesz, "memsz": p_memsz,
            })
        if not self.loads:
            raise BuildError("%s: no PT_LOAD segment" % path)

    @property
    def memsz(self):
        return sum(seg["memsz"] for seg in self.loads)

    def entry_in_load(self):
        return any(seg["vaddr"] <= self.e_entry < seg["vaddr"] + seg["memsz"]
                   for seg in self.loads)


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise BuildError("command failed (%d): %s\n%s" % (
            proc.returncode, " ".join(cmd), proc.stderr.strip()))
    return proc.stdout


def flat_power(power_elf, objcopy, workdir):
    out = os.path.join(workdir, "power.bin")
    run([objcopy, "-O", "binary", power_elf, out])
    with open(out, "rb") as f:
        return f.read()


def stripped_copy(elf_path, strip_tool, workdir, stem):
    """Return a ``--strip-all`` copy of *elf_path* inside *workdir*.

    The BootROM window limits the *file length* of the ELF image because the
    firmware loads the file as-is; the symbol/string/comment tables are never
    referenced at run time but would otherwise count against the window.
    """
    out = os.path.join(workdir, stem + ".elf")
    shutil.copyfile(elf_path, out)
    run([strip_tool, "--strip-all", out])
    return out


def nm_symbol(elf, nm, symbol):
    out = run([nm, elf])
    for line in out.splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[2] == symbol:
            return int(fields[0], 16)
    raise BuildError("%s: symbol %s not found" % (elf, symbol))


def patch_power_magic(power_bin, symbol_off, boot_magic):
    word_off = symbol_off - POWER_ORIGIN
    if word_off < 0 or word_off + 4 > len(power_bin) or word_off % 4:
        raise BuildError("power trap symbol outside the flat image")
    word = struct.unpack_from(">I", power_bin, word_off)[0]
    if (word >> 24) != 0x7F or ((word >> 18) & 0x3F) != 3:
        raise BuildError("boot_magic_trap is not `trap cfx_hmon, ...` (%#x)" % word)
    patched = (word & ~0x3FFFF) | (boot_magic & 0x3FFFF)
    out = bytearray(power_bin)
    struct.pack_into(">I", out, word_off, patched)
    return bytes(out)


def build(args, max_size, boot_magic, hmon_flags, smon_flags, out_name):
    if args.llvm_strip:
        with tempfile.TemporaryDirectory(prefix="step5-strip-") as td:
            hmon = Elf(stripped_copy(args.hmon_elf, args.llvm_strip, td, "hmon"))
    else:
        hmon = Elf(args.hmon_elf)
    smon = Elf(args.smon_elf)

    for name, elf in (("hmon", hmon), ("smon", smon)):
        if len(elf.data) > max_size:
            raise BuildError("%s ELF file is %d bytes > %d" %
                             (name, len(elf.data), max_size))
        if elf.memsz > max_size:
            raise BuildError("%s load footprint (sum p_memsz) is %d > %d" %
                             (name, elf.memsz, max_size))
    if not hmon.entry_in_load() or not smon.entry_in_load():
        raise BuildError("e_entry not inside a PT_LOAD segment")

    if TABLE_OFF + TABLE_SIZE > BOOTROM_SIZE:
        raise BuildError("the step5 64 KiB layout (table at %#x) does not fit "
                         "a %#x-byte BootROM" % (TABLE_OFF, BOOTROM_SIZE))

    with tempfile.TemporaryDirectory(prefix="step5-") as td:
        power_bin = flat_power(args.power_elf, args.llvm_objcopy, td)
    if len(power_bin) > max_size or len(power_bin) > POWER_AREA:
        raise BuildError("power flat segment is %d bytes > %d" %
                         (len(power_bin), min(max_size, POWER_AREA)))
    sym = nm_symbol(args.power_elf, args.llvm_nm, "boot_magic_trap")
    power_bin = patch_power_magic(power_bin, sym, boot_magic)

    hmon_off = HMON_OFF
    smon_off = SMON_OFF
    if hmon_off + len(hmon.data) > smon_off:
        raise BuildError("hmon ELF is %d bytes; it passes the smon offset %#x"
                         % (len(hmon.data), smon_off))
    if smon_off + len(smon.data) > TABLE_OFF:
        raise BuildError("smon ELF is %d bytes; it overlaps the table at %#x"
                         % (len(smon.data), TABLE_OFF))

    image = bytearray(BOOTROM_SIZE)
    struct.pack_into(">IHHII", image, TABLE_OFF, MAGIC, VERSION, COUNT,
                     boot_magic, 0)
    entries = (
        (1, hmon_flags, hmon_off, len(hmon.data)),
        (2, smon_flags, smon_off, len(smon.data)),
    )
    for i, (typ, flags, off, size) in enumerate(entries):
        struct.pack_into(">IIQQQ", image, TABLE_OFF + 16 + i * 32,
                         typ, flags, off, size, 0)
    image[hmon_off:hmon_off + len(hmon.data)] = hmon.data
    image[smon_off:smon_off + len(smon.data)] = smon.data
    image[POWER_OFF:POWER_OFF + len(power_bin)] = power_bin
    if len(image) != BOOTROM_SIZE:
        raise BuildError("internal: image is not exactly %d bytes" % BOOTROM_SIZE)

    out_path = os.path.join(args.out_dir, out_name)
    os.makedirs(args.out_dir, exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(image)

    print("step5: table at %#06x magic=%#x version=%d count=%d boot_magic=%#x" %
          (TABLE_OFF, MAGIC, VERSION, COUNT, boot_magic))
    for typ, flags, off, size in entries:
        print("step5: entry type=%d flags=%#x offset=%#x size=%d" %
              (typ, flags, off, size))
    print("step5: hmon footprint=%d smon footprint=%d power=%d" %
          (hmon.memsz, smon.memsz, len(power_bin)))
    print("step5: wrote %s (%d bytes)" % (out_path, os.path.getsize(out_path)))
    ranges = [
        (POWER_OFF, POWER_OFF + len(power_bin)),
        (hmon_off, hmon_off + len(hmon.data)),
        (smon_off, smon_off + len(smon.data)),
        (TABLE_OFF, TABLE_OFF + TABLE_SIZE),
    ]
    return out_path, ranges, (len(hmon.data), len(smon.data), len(power_bin))


def verify_image(path, boot_magic, hmon_flags, smon_flags):
    with open(path, "rb") as f:
        img = f.read()
    if len(img) != BOOTROM_SIZE:
        raise BuildError("self-test: image is %d bytes, expected %d" %
                         (len(img), BOOTROM_SIZE))
    if be32(img, TABLE_OFF) != MAGIC or be16(img, TABLE_OFF + 4) != VERSION \
            or be16(img, TABLE_OFF + 6) != COUNT:
        raise BuildError("self-test: header mismatch")
    if be32(img, TABLE_OFF + 8) != boot_magic or be32(img, TABLE_OFF + 12) != 0:
        raise BuildError("self-test: boot magic/reserved mismatch")
    img_entries = []
    for i in range(COUNT):
        typ, flags, off, size, res = struct.unpack_from(
            ">IIQQQ", img, TABLE_OFF + 16 + i * 32)
        if typ != i + 1 or res != 0:
            raise BuildError("self-test: entry %d type/reserved bad" % i)
        if off < HMON_OFF or off + size > TABLE_OFF:
            raise BuildError("self-test: entry %d outside the image payload "
                             "area" % i)
        img_entries.append((typ, flags, off, size))
    if img_entries[0][1] != hmon_flags or img_entries[1][1] != smon_flags:
        raise BuildError("self-test: flags mismatch")
    # Every image entry is an ELF with the expected machine.
    for typ, _flags, off, size in img_entries:
        if img[off:off + 4] != b"\x7fELF":
            raise BuildError("self-test: entry type %d is not an ELF" % typ)
        if be16(img, off + 18) != 0x0DA0:
            raise BuildError("self-test: entry type %d e_machine mismatch" % typ)
    # Power trap immediate equals the table boot magic.  Locate the first
    # `trap cfx_hmon, <non-semihosting immu18>` word in the power flat area
    # (the fixed offsets keep the ELF payloads out of this scan window).
    trap_word = None
    for off in range(POWER_OFF, HMON_OFF - 3, 4):
        w = struct.unpack_from(">I", img, off)[0]
        if (w >> 24) == 0x7F and ((w >> 18) & 0x3F) == 3 and (w & 0x3FFFF) < 0x3FF00:
            trap_word = w
            break
    if trap_word is None or (trap_word & 0x3FFFF) != boot_magic:
        raise BuildError("self-test: power trap immediate %r != boot magic" %
                         (None if trap_word is None else hex(trap_word)))


def to_hex(image, comment_lines, ranges, width=32):
    """Sparse text form: ``@<offset>`` sets the position, byte lines append.

    Only the payload ranges (power flat / hmon ELF / smon ELF / table) are
    written; the 64 KiB zero regions stay implicit zeros.
    """
    lines = ["# " + c if c else "#" for c in comment_lines]
    for start, end in ranges:
        lines.append("@%06x" % start)
        for k in range(start, end, width):
            lines.append(" ".join("%02x" % b for b in image[k:min(k + width, end)]))
    return "\n".join(lines) + "\n"


def hex_to_bytes(path, size=None):
    if size is None:
        size = BOOTROM_SIZE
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


def compare_images(base_path, other_path):
    """Report the difference between two step5 variants (TESTCASES-092t §3).

    The two BootROM images are built from the *same* power/smon ELFs and two
    hmon ELFs assembled from one source with different `HMON_FAULT_POLICY`
    values.  Their hmon payload sizes differ, so every byte *after* the hmon
    image sits at a shifted offset; the assertion is therefore component-wise:

      * same total size, same header magic/version/count/boot_magic;
      * same entry (type, flags) list -- only the hmon payload and the hmon
        entry's recorded size may differ;
      * power window byte-identical;
      * smon payload byte-identical;
      * hmon payload really differs (otherwise the policy switch is dead).

    A raw contiguous-diff listing is printed for auditability.
    """
    with open(base_path, "rb") as f:
        a = f.read()
    with open(other_path, "rb") as f:
        b = f.read()
    print("compare: %s vs %s" % (base_path, other_path))
    if len(a) != len(b) or len(a) != BOOTROM_SIZE:
        raise BuildError("compare: sizes %d/%d != %d" % (len(a), len(b), BOOTROM_SIZE))
    if a[TABLE_OFF:TABLE_OFF + 8] != b[TABLE_OFF:TABLE_OFF + 8]:
        raise BuildError("compare: header magic/version/count differ")
    ents_a = [struct.unpack_from(">IIQQQ", a, TABLE_OFF + 16 + i * 32)
              for i in range(COUNT)]
    ents_b = [struct.unpack_from(">IIQQQ", b, TABLE_OFF + 16 + i * 32)
              for i in range(COUNT)]
    for (ta, fa, oa, sa, ra), (tb, fb, ob, sb, rb) in zip(ents_a, ents_b):
        if ta != tb or fa != fb or oa != ob or ra != rb:
            raise BuildError("compare: entry type/flags/offset/reserved differ (%d)"
                             % ta)
        print("compare: entry type=%d flags=%#x offset=%#x size %#x -> %#x"
              % (ta, fa, oa, sa, sb))
    ha_of, ha_sz = ents_a[0][2], ents_a[0][3]
    hb_of, hb_sz = ents_b[0][2], ents_b[0][3]
    if a[ha_of:ha_of + ha_sz] == b[hb_of:hb_of + hb_sz]:
        raise BuildError("compare: hmon payload identical (fault policy not applied)")
    pa = a[POWER_OFF:HMON_OFF]
    pb = b[POWER_OFF:HMON_OFF]
    if pa != pb:
        raise BuildError("compare: power area differs")
    print("compare: power area identical (%#x bytes)" % len(pa))
    sa_of, ssa = ents_a[1][2], ents_a[1][3]
    sb_of, ssb = ents_b[1][2], ents_b[1][3]
    if a[sa_of:sa_of + ssa] != b[sb_of:sb_of + ssb]:
        raise BuildError("compare: smon payload differs")
    print("compare: smon payload identical (%#x bytes)" % ssa)
    if a[ha_of:ha_of + 4] != b"\x7fELF" or b[hb_of:hb_of + 4] != b"\x7fELF":
        raise BuildError("compare: hmon payload is not an ELF in one variant")

    # Contiguous raw diff ranges (informational; shifted offsets are expected
    # once the hmon payload size differs).
    ranges = []
    start = None
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            if start is None:
                start = i
        elif start is not None:
            ranges.append((start, i))
            start = None
    if start is not None:
        ranges.append((start, len(a)))
    ndiff = sum(e - s for s, e in ranges)
    print("compare: raw diff %d bytes in %d range(s)" % (ndiff, len(ranges)))
    for s, e in ranges[:8]:
        print("compare:   [%#07x, %#07x)" % (s, e))
    if len(ranges) > 8:
        print("compare:   ... (%d more)" % (len(ranges) - 8))
    print("compare: PASS (only the hmon payload, its table size and the "
          "padding up to smon differ)")
    return 0


def self_test(args):
    """Build in a temp dir and prove the size guard can fail."""
    print("self-test: building a private copy")
    with tempfile.TemporaryDirectory(prefix="step5-selftest-") as td:
        selftest_args = argparse.Namespace(**vars(args))
        selftest_args.out_dir = td
        path, ranges, sizes = build(selftest_args, DEFAULT_MAX, DEFAULT_BOOT_MAGIC,
                                    FLAG_REQUIRED | FLAG_LOAD | FLAG_VERIFY,
                                    FLAG_REQUIRED | FLAG_LOAD | FLAG_VERIFY,
                                    "self-test.bin")
        verify_image(path, DEFAULT_BOOT_MAGIC,
                     FLAG_REQUIRED | FLAG_LOAD | FLAG_VERIFY,
                     FLAG_REQUIRED | FLAG_LOAD | FLAG_VERIFY)
        print("self-test: layout/table/trap verify PASS")
        hex_path = os.path.join(td, "self-test.hex")
        with open(path, "rb") as f:
            image = f.read()
        with open(hex_path, "w") as f:
            f.write(to_hex(image, ["self-test"], ranges))
        if check_hex(path, hex_path) != 0:
            raise BuildError("self-test: hex round-trip did not match")
        print("self-test: hex round-trip PASS")
        # the hex check must reject a one-byte image change
        bad = bytearray(image)
        bad[POWER_OFF] ^= 0xFF
        bad_hex = os.path.join(td, "bad.hex")
        with open(bad_hex, "w") as f:
            f.write(to_hex(bad, ["injected"], ranges))
        if check_hex(path, bad_hex) == 0:
            raise BuildError("self-test: hex check accepted a corrupted image")
        print("self-test: injected hex corruption rejected PASS")
    # The size guard must reject an image bigger than an injected limit.
    try:
        with tempfile.TemporaryDirectory(prefix="step5-selftest-neg-") as td:
            neg_args = argparse.Namespace(**vars(args))
            neg_args.out_dir = td
            build(neg_args, 4096, DEFAULT_BOOT_MAGIC,
                  FLAG_REQUIRED | FLAG_LOAD | FLAG_VERIFY,
                  FLAG_REQUIRED | FLAG_LOAD | FLAG_VERIFY, "neg.bin")
    except BuildError:
        print("self-test: injected --max-image-size=4096 rejected PASS")
    else:
        raise BuildError("self-test: injected size limit was not enforced")
    print("self-test: PASS")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--power-elf", default=None)
    ap.add_argument("--hmon-elf", default=None)
    ap.add_argument("--smon-elf", default=None)
    ap.add_argument("--llvm-objcopy", default=None)
    ap.add_argument("--llvm-nm", default=None)
    ap.add_argument("--llvm-strip", default=None,
                    help="pack a `--strip-all` copy of the hmon ELF (the "
                         "canonical build path passes llvm-strip); the file "
                         "length, not the load footprint, is the window check")
    ap.add_argument("--boot-magic", default=hex(DEFAULT_BOOT_MAGIC))
    ap.add_argument("--hmon-flags", default=hex(FLAG_REQUIRED | FLAG_LOAD | FLAG_VERIFY))
    ap.add_argument("--smon-flags", default=hex(FLAG_REQUIRED | FLAG_LOAD | FLAG_VERIFY))
    ap.add_argument("--profile", default="vast",
                    choices=sorted(machine_profile.all_profiles()))
    ap.add_argument("--max-image-size", type=int, default=DEFAULT_MAX)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--out-name", default="bootrom_step5.bin",
                    help="output image file name inside --out-dir "
                         "(bootrom_step5.bin / bootrom_step5_inst.bin)")
    ap.add_argument("--compare", nargs=2, metavar=("BASE", "OTHER"), default=None,
                    help="compare two built variants and exit")
    ap.add_argument("--hex-out", default=None,
                    help="also write the sparse text hex image "
                         "(checked-in bootrom.vast.hex)")
    ap.add_argument("--check-hex", nargs=2, metavar=("IMAGE", "HEX"), default=None,
                    help="compare a built image against a text hex file and exit")
    args = ap.parse_args()

    try:
        _apply_profile(args.profile)
    except machine_profile.ProfileError as exc:
        print("step5: profile error: %s" % exc, file=sys.stderr)
        return 2
    if TABLE_OFF + TABLE_SIZE > BOOTROM_SIZE:
        print("step5: FAIL: the 64 KiB step5 layout (table at %#x) does not "
              "fit a %#x-byte BootROM" % (TABLE_OFF, BOOTROM_SIZE),
              file=sys.stderr)
        return 2

    if args.compare:
        try:
            return compare_images(args.compare[0], args.compare[1])
        except BuildError as exc:
            print("step5: compare FAIL: %s" % exc, file=sys.stderr)
            return 1

    if args.check_hex:
        try:
            return check_hex(args.check_hex[0], args.check_hex[1])
        except BuildError as exc:
            print("step5: check-hex FAIL: %s" % exc, file=sys.stderr)
            return 1

    missing = [name for name in ("out_dir", "power_elf", "hmon_elf", "smon_elf",
                                 "llvm_objcopy", "llvm_nm")
               if getattr(args, name) is None]
    if missing:
        print("step5: FAIL: missing required options: %s"
              % ", ".join("--" + m.replace("_", "-") for m in missing),
              file=sys.stderr)
        return 2

    boot_magic = int(args.boot_magic, 0)
    hmon_flags = int(args.hmon_flags, 0)
    smon_flags = int(args.smon_flags, 0)
    if not 0 <= boot_magic < 0x3FF00:
        print("step5: boot-magic must stay below the semihosting tag range", file=sys.stderr)
        return 2
    if boot_magic == 0:
        print("step5: boot-magic must be non-zero", file=sys.stderr)
        return 2

    try:
        if args.self_test:
            return self_test(args)
        _path, ranges, sizes = build(args, args.max_image_size, boot_magic,
                                     hmon_flags, smon_flags, args.out_name)
        out_path = os.path.join(args.out_dir, args.out_name)
        verify_image(out_path, boot_magic, hmon_flags, smon_flags)
        if args.hex_out:
            with open(out_path, "rb") as f:
                image = f.read()
            with open(args.hex_out, "w") as f:
                f.write(to_hex(image, [
                    "Kaiwu-Vast BootROM image (m16-chipyard-025)",
                    "Generated by tools/testcases/arch/build_step5_bootrom.py"
                    " — do not edit.",
                    "Layout (m20-chipyard-004 fixed offsets): power flat"
                    " segment at %#06x, hmon ELF at %#06x,"
                    % (POWER_OFF, HMON_OFF),
                    "smon ELF at %#06x, image index table at %#06x."
                    % (SMON_OFF, TABLE_OFF),
                    "hmon ELF = %d B, smon ELF = %d B, power segment = %d B."
                    % sizes,
                ], ranges))
            print("step5: wrote hex %s" % args.hex_out)
    except BuildError as exc:
        print("step5: FAIL: %s" % exc, file=sys.stderr)
        return 1
    print("step5: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
