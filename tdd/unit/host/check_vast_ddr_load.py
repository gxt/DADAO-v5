#!/usr/bin/env python3
"""check_vast_ddr_load -- host TSI DDR loader acceptance (mock transport).

Drives the real ``dadao_tsi_host`` over a multi-region ``mock:`` image (DDR PA
window + hmon window) and checks, with expectations derived from
``sdd/data/linux-boot.yaml`` (never restated constants):

  * the Vast ``ddr`` window [0, 1 GiB) accepts ``--load``/``--write``/``--read``
    and reports md5 correctly; Tiny and the smon/hmon windows keep their old
    bounds;
  * host writes to the smon-owned page-table page [0, 0x10000) are rejected
    before any transfer;
  * ``--linux-kernel`` loads raw and ELF kernels to the contract PA, writes the
    15-field big-endian boot info with runtime ``kernel_size`` /
    ``initramfs_size``, zeroes the boot-info page tail, leaves PA 0 untouched
    and releases through the hmon VERSION/MAILBOX handshake after verification;
  * every contract loader rule rejects with a named error and no transfer:
    RAW-LENGTH, INITRAMFS-LIMIT/FORMAT, ELF-FORMAT/PT-LOAD/ALIGN/RANGE/
    NO-OVERLAP/ENTRY/VA-TO-PA, out-of-window writes, page-table writes;
  * a UART read timeout on the DDR window is a DESYNC (rc 4).

Exit 0 iff every check passes; 1 any check fails; 2 build/setup missing.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import pty
import struct
import subprocess
import sys
import tty as tty_mod
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
CONTRACT = REPO / "sdd" / "data" / "linux-boot.yaml"

DATA = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
VA_OFFSET = int(DATA["address_model"]["va_pa_offset"])
PARTS = {p["name"]: p for p in DATA["memory_map"] if p.get("start") is not None}
PAGE_TABLE_PA = int(PARTS["page_table"]["pa_start"])
BOOT_INFO_PA = int(PARTS["boot_info"]["pa_start"])
KERNEL_PA = int(PARTS["kernel"]["pa_start"])
INITRAMFS_PA = int(PARTS["initramfs"]["pa_start"])
KERNEL_BASE_VA = int(PARTS["kernel"]["start"])
KERNEL_END_VA = int(PARTS["kernel"]["end"])
INITRAMFS_BASE_VA = int(PARTS["initramfs"]["start"])
INITRAMFS_END_VA = int(PARTS["initramfs"]["end"])
BI_SIZE = int(DATA["boot_info"]["size"])
FIELDS = DATA["boot_info"]["fields"]
HMON_BASE = 0x0FFF_0000_0000
HMON_SIZE = 0x1_0000
MAILBOX_MAGIC = 0xDADA_0000_0000_ADAD
VERSION_OFF = 0x0
MAILBOX_OFF = 0x100

DDR_REGION_SIZE = 0x0800_0000  # 128 MiB mock window (subset of the 1 GiB PA map)
MOCK_FILE_SIZE = DDR_REGION_SIZE + HMON_SIZE

CHECKS = 0
FAILS = 0


def check(name: str, ok: bool, expected=None, actual=None) -> bool:
    global CHECKS, FAILS
    CHECKS += 1
    if ok:
        print(f"  [PASS] {name}")
    else:
        FAILS += 1
        print(f"  [FAIL] {name}: expected={expected!r} actual={actual!r}")
    return ok


def md5_bytes(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def _newc_entry(name: str, data: bytes, *, ino: int, mode: int = 0o100755) -> bytes:
    encoded = name.encode() + b"\0"
    header = b"070701" + b"".join(
        f"{value:08X}".encode() for value in (
            ino, mode, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(encoded), 0
        ))
    body = header + encoded
    body += b"\0" * (-len(body) % 4)
    body += data
    body += b"\0" * (-len(data) % 4)
    return body


def make_newc(files: dict[str, bytes]) -> bytes:
    """A valid cpio newc archive (entries + TRAILER!!!)."""
    out = bytearray()
    for index, (name, data) in enumerate(files.items(), start=1):
        out += _newc_entry(name, data, ino=index)
    out += _newc_entry("TRAILER!!!", b"", ino=0, mode=0)
    return bytes(out)


def expected_boot_info(kernel_size: int, initramfs_size: int) -> bytes:
    buf = bytearray(BI_SIZE)
    runtime = {"kernel_size": kernel_size, "initramfs_size": initramfs_size}
    for field in FIELDS:
        name = field["name"]
        val = runtime.get(name, field["value"])
        if not isinstance(val, int):
            raise SystemExit(f"check_vast_ddr_load: bad field value {name}={val!r}")
        off, width = int(field["offset"]), int(field["width"])
        buf[off:off + width] = int(val).to_bytes(width, "big")
    return bytes(buf)


def build_elf(segments, *, entry=KERNEL_BASE_VA, e_class=2, e_data=2,
              e_type=2, e_machine=0x0DA0, e_flags=1, phoff=64,
              phentsize=56, override_file_len=None) -> bytes:
    """Build a big-endian ELF64 with PT_LOAD segments (p_offset auto-placed)."""
    phnum = len(segments)
    hdr_end = phoff + phnum * phentsize
    data_off = max(0x1000, (hdr_end + 0xFFF) & ~0xFFF)
    blob = bytearray(data_off)
    phdrs = bytearray()
    cur = data_off
    for seg in segments:
        p_type = seg.get("type", 1)
        content = seg.get("data", b"")
        p_offset = seg.get("offset", cur)
        p_vaddr = seg["vaddr"]
        p_paddr = seg.get("paddr", p_vaddr - VA_OFFSET)
        p_filesz = seg.get("filesz", len(content))
        p_memsz = seg.get("memsz", max(p_filesz, len(content)))
        p_align = seg.get("align", 0x10000)
        p_flags = seg.get("flags", 0)
        phdrs += struct.pack(">IIQQQQQQ", p_type, p_flags, p_offset, p_vaddr,
                             p_paddr, p_filesz, p_memsz, p_align)
        if p_type == 1 and content:
            need = p_offset + len(content)
            if need > len(blob):
                blob.extend(b"\0" * (need - len(blob)))
            blob[p_offset:p_offset + len(content)] = content
            cur = max(cur, need)
    if phoff + len(phdrs) > len(blob):
        blob.extend(b"\0" * (phoff + len(phdrs) - len(blob)))
    blob[phoff:phoff + len(phdrs)] = phdrs
    ehdr = struct.pack(">16sHHIQQQIHHHHHH",
                       b"\x7fELF" + bytes([e_class, e_data, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
                       e_type, e_machine, 1, entry, phoff, 0, e_flags,
                       64, phentsize, phnum, 0, 0, 0)
    blob[0:len(ehdr)] = ehdr
    out = bytes(blob)
    if override_file_len is not None:
        out = out[:override_file_len]
    return out


class Mock:
    def __init__(self, path: Path, size: int = MOCK_FILE_SIZE,
                 ddr_size: int = DDR_REGION_SIZE):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            fh.truncate(0)
            fh.truncate(size)
        self.size = size
        self.ddr_size = ddr_size

    def read(self, off: int, n: int) -> bytes:
        with open(self.path, "rb") as fh:
            fh.seek(off)
            return fh.read(n)

    def write(self, off: int, data: bytes) -> None:
        with open(self.path, "r+b") as fh:
            fh.seek(off)
            fh.write(data)

    def hmon_off(self, off: int = 0) -> int:
        return self.ddr_size + off

    def regions(self):
        return [f"--mock-region=0x0:0x{self.ddr_size:x}:0",
                f"--mock-region=0x{HMON_BASE:x}:0x{HMON_SIZE:x}:0x{self.ddr_size:x}"]

    def hmon_words(self) -> tuple[int, int]:
        v = int.from_bytes(self.read(self.hmon_off(VERSION_OFF), 8), "big")
        m = int.from_bytes(self.read(self.hmon_off(MAILBOX_OFF), 8), "big")
        return v, m


def run_host(host: Path, mock: Mock, extra, timeout=30.0):
    cmd = [str(host), f"--transport=mock:{mock.path}", *mock.regions(), *extra]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def trace_ops(path: Path):
    out = []
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] in ("R", "W"):
            out.append((parts[0], int(parts[1], 16), int(parts[2])))
    return out


def case_windows_and_bounds(host: Path, work: Path) -> None:
    print("[case] Vast DDR window, page-table protection and bounds")
    d = work / "windows"
    d.mkdir(parents=True, exist_ok=True)
    mock = Mock(d / "mock.img")
    rc, out, err = run_host(host, mock, ["--profile=vast", "--window=ddr",
                                         "--read=0x0@8"])
    check("vast ddr window read rc", rc == 0, 0, rc)
    check("vast ddr READ line",
          [ln for ln in out.splitlines() if ln.startswith("READ ")]
          == [f"READ {PAGE_TABLE_PA:#x} 8 " + "00" * 8], True, out.strip())

    small = d / "small.bin"
    small.write_bytes(bytes(range(16)))
    trace = d / "pt.trace"
    trace.write_bytes(b"")
    rc, out, err = run_host(host, mock, ["--profile=vast", "--window=ddr",
                                         f"--write={small}@0x{PAGE_TABLE_PA:x}",
                                         f"--trace={trace}"])
    check("page-table write rc == 2", rc == 2, 2, rc)
    check("page-table write names the smon-owned page",
          b"page-table" in err.encode(), True, err.strip())
    check("page-table write made no transfer", trace.stat().st_size == 0, 0,
          trace.stat().st_size)
    check("page-table page stayed zero",
          mock.read(PAGE_TABLE_PA, 0x1_0000) == b"\x00" * 0x1_0000, "zero", "??")

    rc, out, err = run_host(host, mock, ["--profile=vast", "--window=ddr",
                                         f"--write={small}@0xfff8"])
    check("write crossing the page-table end (0xfff8+16) rc == 2", rc == 2, 2, rc)
    check("write crossing page-table still unnamed? names overlap",
          b"page-table" in err.encode(), True, err.strip())

    # Out-of-window: first byte past the 1 GiB DDR window, and crossing its end.
    trace.write_bytes(b"")
    rc, out, err = run_host(host, mock, ["--profile=vast", "--window=ddr",
                                         f"--write={small}@0x{PARTS['kernel']['end'] - VA_OFFSET + 0x3f00000 if False else 0x40000000:x}",
                                         f"--trace={trace}"])
    check("write at 0x40000000 rc == 2", rc == 2, 2, rc)
    check("write at 0x40000000 names the vast window",
          b"vast writable window" in err.encode(), True, err.strip())
    check("write at 0x40000000 made no transfer", trace.stat().st_size == 0, 0,
          trace.stat().st_size)
    rc, out, err = run_host(host, mock, ["--profile=vast", "--window=ddr",
                                         f"--write={small}@0x3ffffffc"])
    check("write crossing 1 GiB rc == 2", rc == 2, 2, rc)

    # Existing Tiny and smon/hmon windows keep their old bounds.
    tiny = work / "windows" / "tiny.img"
    with open(tiny, "wb") as fh:
        fh.truncate(0x4_0000)
    proc = subprocess.run([str(host), "--transport=mock:" + str(tiny),
                           "--read=0x0@8"], capture_output=True, text=True)
    check("tiny read rc unchanged", proc.returncode == 0, 0, proc.returncode)
    proc = subprocess.run([str(host), "--transport=mock:" + str(tiny),
                           "--read=0x40000@8"], capture_output=True, text=True)
    check("tiny out-of-SRAM rc preserved", proc.returncode == 2, 2,
          proc.returncode)
    proc = subprocess.run([str(host), "--transport=mock:" + str(mock.path),
                           "--mock-region=0x0:0x10000:0",
                           "--mock-region=0x0fff00000000:0x10000:0x10000",
                           "--profile=vast", "--read=0x10000@8"],
                          capture_output=True, text=True)
    check("vast hmon boundary preserved (0x10000 rejected)", proc.returncode == 2,
          2, proc.returncode)


def case_write_read_md5(host: Path, work: Path) -> None:
    print("[case] DDR --write/--read/--read-md5/--verify")
    d = work / "rw"
    d.mkdir(parents=True, exist_ok=True)
    mock = Mock(d / "mock.img")
    pattern = bytes((i * 37) & 0xFF for i in range(4096)) + b"\xde\xad\xbe\xef"
    pfile = d / "pattern.bin"
    pfile.write_bytes(pattern)
    addr = KERNEL_PA + 0x10000
    trace = d / "trace.txt"
    rc, out, err = run_host(host, mock, [
        "--profile=vast", "--window=ddr", f"--write={pfile}@0x{addr:x}",
        f"--verify", f"--trace={trace}"])
    check("ddr write+verify rc", rc == 0, 0, rc)
    check("ddr write bytes intact", mock.read(addr, len(pattern)) == pattern,
          "match", "mismatch")
    check("ddr write verify line md5",
          f"VERIFY 0x{addr:x} {len(pattern)} write OK md5={md5_bytes(pattern)}" in out,
          True, out.strip())
    rc, out, err = run_host(host, mock, ["--profile=vast", "--window=ddr",
                                         f"--read=0x{addr:x}@{len(pattern)}"])
    want_line = f"READ 0x{addr:x} {len(pattern)} {pattern.hex()}"
    check("ddr --read rc", rc == 0, 0, rc)
    check("ddr --read content", out.strip() == want_line, want_line,
          out.strip()[:200])
    rc, out, err = run_host(host, mock, ["--profile=vast", "--window=ddr",
                                         f"--read-md5=0x{addr:x}@{len(pattern)}"])
    check("ddr --read-md5 rc", rc == 0, 0, rc)
    check("ddr --read-md5 line",
          out.strip() == f"MD5 0x{addr:x} {len(pattern)} {md5_bytes(pattern)}",
          True, out.strip())
    # --load into DDR releases through hmon, never PA 0.
    payload = d / "payload.bin"
    payload.write_bytes(bytes(range(128)))
    fresh = Mock(d / "fresh.img")
    trace = d / "load.trace"
    rc, out, err = run_host(host, fresh, [
        "--profile=vast", "--window=ddr", f"--load={payload}@0x{addr:x}",
        "--verify", "--exit-after-release", f"--trace={trace}"])
    check("ddr --load release rc", rc == 0, 0, rc)
    check("ddr --load verify md5",
          f"VERIFY 0x{addr:x} 128 load OK md5={md5_bytes(payload.read_bytes())}" in out,
          True, out.strip())
    check("ddr --load payload bytes",
          fresh.read(addr, 128) == payload.read_bytes(), "match", "mismatch")
    check("ddr --load released at hmon VERSION/MAILBOX",
          fresh.hmon_words() == (1, MAILBOX_MAGIC), (1, hex(MAILBOX_MAGIC)),
          (fresh.hmon_words()[0], hex(fresh.hmon_words()[1])))
    ops = trace_ops(trace)
    writes = [(a, n) for k, a, n in ops if k == "W"]
    pay_idx = [i for i, (a, n) in enumerate(writes)
               if addr <= a < addr + 128]
    ver_idx = [i for i, (a, n) in enumerate(writes)
               if a == HMON_BASE + VERSION_OFF and n == 8]
    lo_idx = [i for i, (a, n) in enumerate(writes)
              if a == HMON_BASE + MAILBOX_OFF + 4 and n == 4]
    hi_idx = [i for i, (a, n) in enumerate(writes)
              if a == HMON_BASE + MAILBOX_OFF and n == 4]
    check("ddr load trace has payload/version/mailbox writes",
          bool(pay_idx) and len(ver_idx) == 1 and len(lo_idx) == 1 and len(hi_idx) == 1,
          "/1/1/1", (len(pay_idx), len(ver_idx), len(lo_idx), len(hi_idx)))
    if pay_idx and ver_idx and lo_idx and hi_idx:
        check("ddr load order payload < VERSION < MAILBOX low < high",
              max(pay_idx) < ver_idx[0] < lo_idx[0] < hi_idx[0],
              True, (max(pay_idx), ver_idx[0], lo_idx[0], hi_idx[0]))
    # Too-small file / truncated read are explicit errors.
    rc, out, err = run_host(host, mock, ["--profile=vast", "--window=ddr",
                                         "--write=/nonexistent/file@0x100000"])
    check("missing write input rc == 2", rc == 2, 2, rc)


def case_linux_raw_and_initramfs(host: Path, work: Path) -> None:
    print("[case] --linux-kernel raw + initramfs + boot info + verify/release")
    d = work / "raw"
    d.mkdir(parents=True, exist_ok=True)
    kernel = d / "kernel.bin"
    kbytes = bytes((i * 13 + 7) & 0xFF for i in range(4099))
    kernel.write_bytes(kbytes)
    initrd = d / "initramfs.cpio"
    ibytes = make_newc({"payload.bin": bytes((i * 5) & 0xFF for i in range(517))})
    initrd.write_bytes(ibytes)
    mock = Mock(d / "mock.img")
    trace = d / "trace.txt"
    rc, out, err = run_host(host, mock, [
        "--profile=vast", "--window=ddr", f"--linux-kernel={kernel}",
        f"--linux-initramfs={initrd}", "--verify", f"--trace={trace}"])
    check("linux raw load rc", rc == 0, 0, rc)
    if rc != 0:
        print(err[-1000:])
    check("boot info all 15 fields",
          mock.read(BOOT_INFO_PA, BI_SIZE) == expected_boot_info(len(kbytes), len(ibytes)),
          expected_boot_info(len(kbytes), len(ibytes)).hex(),
          mock.read(BOOT_INFO_PA, BI_SIZE).hex())
    tail = mock.read(BOOT_INFO_PA + BI_SIZE, 0x1_0000 - BI_SIZE)
    check("boot info page tail zero", all(b == 0 for b in tail), True,
          "nonzero" if any(tail) else "zero")
    check("page-table page untouched",
          mock.read(PAGE_TABLE_PA, 0x1_0000) == b"\x00" * 0x1_0000, "zero",
          "nonzero")
    check("kernel bytes at kernel PA", mock.read(KERNEL_PA, len(kbytes)) == kbytes,
          "match", "mismatch")
    check("initramfs bytes at initramfs PA",
          mock.read(INITRAMFS_PA, len(ibytes)) == ibytes, "match", "mismatch")
    check("raw load released at hmon",
          mock.hmon_words() == (1, MAILBOX_MAGIC), hex(MAILBOX_MAGIC),
          (mock.hmon_words()[0], hex(mock.hmon_words()[1])))
    check("verify lines cover kernel/initramfs/bootinfo",
          f"VERIFY 0x{KERNEL_PA:x} {len(kbytes)} kernel OK md5={md5_bytes(kbytes)}" in out
          and f"VERIFY 0x{INITRAMFS_PA:x} {len(ibytes)} initramfs OK md5={md5_bytes(ibytes)}" in out
          and f"VERIFY 0x{BOOT_INFO_PA:x} {BI_SIZE} bootinfo OK md5=" in out,
          True, out.strip().splitlines())
    ops = trace_ops(trace)
    last_w = [a for k, a, n in ops if k == "W"][-3:]
    check("release writes are the last three writes",
          last_w == [HMON_BASE + VERSION_OFF, HMON_BASE + MAILBOX_OFF + 4,
                     HMON_BASE + MAILBOX_OFF],
          [hex(HMON_BASE + VERSION_OFF), hex(HMON_BASE + MAILBOX_OFF + 4),
           hex(HMON_BASE + MAILBOX_OFF)],
          [hex(a) for a in last_w])
    # --linux-no-release: everything is written, hmon stays zero.
    mock2 = Mock(d / "mock2.img")
    rc, out, err = run_host(host, mock2, [
        "--profile=vast", "--window=ddr", f"--linux-kernel={kernel}",
        "--linux-no-release"])
    check("linux raw no-release rc", rc == 0, 0, rc)
    check("linux raw no-release still wrote boot info",
          mock2.read(BOOT_INFO_PA, BI_SIZE)
          == expected_boot_info(len(kbytes), 0), True, "mismatch")
    check("linux raw no-release keeps hmon zero",
          mock2.hmon_words() == (0, 0), (0, 0), mock2.hmon_words())


def case_linux_elf(host: Path, work: Path) -> None:
    print("[case] --linux-kernel ELF path (PT_LOAD + .bss zero fill)")
    d = work / "elf"
    d.mkdir(parents=True, exist_ok=True)
    seg0 = bytes((i * 3 + 1) & 0xFF for i in range(0x180))
    seg1 = bytes((i * 7 + 2) & 0xFF for i in range(0x20))
    elf = build_elf([
        {"vaddr": KERNEL_BASE_VA, "data": seg0, "memsz": 0x2000},
        {"vaddr": KERNEL_BASE_VA + 0x10000, "data": seg1, "memsz": 0x100},
    ])
    efile = d / "kernel.elf"
    efile.write_bytes(elf)
    mock = Mock(d / "mock.img")
    rc, out, err = run_host(host, mock, [
        "--profile=vast", "--window=ddr", f"--linux-kernel={efile}", "--verify"])
    check("linux ELF load rc", rc == 0, 0, rc)
    if rc != 0:
        print(err[-1000:])
    want_size = (KERNEL_BASE_VA + 0x10000 + 0x100) - KERNEL_BASE_VA
    check("ELF boot info kernel_size = max(vaddr+memsz)-base",
          mock.read(BOOT_INFO_PA, BI_SIZE) == expected_boot_info(want_size, 0),
          True, mock.read(BOOT_INFO_PA, BI_SIZE).hex())
    check("ELF segment 0 data", mock.read(KERNEL_PA, len(seg0)) == seg0,
          "match", "mismatch")
    check("ELF segment 0 bss zeroed",
          mock.read(KERNEL_PA + len(seg0), 0x2000 - len(seg0)) == b"\x00" * (0x2000 - len(seg0)),
          "zero", "nonzero")
    check("ELF segment 1 data",
          mock.read(KERNEL_PA + 0x10000, len(seg1)) == seg1, "match", "mismatch")
    check("ELF segment 1 bss zeroed",
          mock.read(KERNEL_PA + 0x10000 + len(seg1), 0x100 - len(seg1))
          == b"\x00" * (0x100 - len(seg1)), "zero", "nonzero")
    check("ELF load released at hmon",
          mock.hmon_words() == (1, MAILBOX_MAGIC), hex(MAILBOX_MAGIC),
          (mock.hmon_words()[0], hex(mock.hmon_words()[1])))
    # p_paddr is not a load address: a segment whose p_paddr differs is still
    # loaded at p_vaddr - 2 TiB, and the p_paddr target stays untouched.
    pfile = d / "paddr.elf"
    pfile.write_bytes(build_elf([
        {"vaddr": KERNEL_BASE_VA, "paddr": 0, "data": seg1,
         "memsz": len(seg1)}]))
    pmock = Mock(d / "mock-paddr.img")
    rc, out, err = run_host(host, pmock, [
        "--profile=vast", "--window=ddr", f"--linux-kernel={pfile}"])
    check("ELF differing p_paddr ignored rc", rc == 0, 0, rc)
    if rc != 0:
        print(err[-1000:])
    check("ELF differing p_paddr still loads at p_vaddr PA",
          pmock.read(KERNEL_PA, len(seg1)) == seg1, "match", "mismatch")
    check("ELF differing p_paddr leaves PA 0 untouched",
          pmock.read(PAGE_TABLE_PA, 0x1_0000) == b"\x00" * 0x1_0000,
          "zero", "nonzero")


def case_linux_negatives(host: Path, work: Path) -> None:
    print("[case] explicit failure semantics (rules named, no transfer)")
    d = work / "neg"
    d.mkdir(parents=True, exist_ok=True)
    kernel = d / "kernel.bin"
    kernel.write_bytes(b"\x01\x02\x03\x04" * 8)
    good_init = d / "good.cpio"
    good_init.write_bytes(make_newc({"good.txt": b"good"}))

    def expect_fail(name: str, extra, need: bytes):
        mock = Mock(d / f"mock-{name}.img", size=0x200_000 + HMON_SIZE,
                    ddr_size=0x200_000)
        trace = d / f"trace-{name}.txt"
        trace.write_bytes(b"")
        cmd = [str(host), f"--transport=mock:{mock.path}",
               "--mock-region=0x0:0x200000:0",
               f"--mock-region=0x{HMON_BASE:x}:0x{HMON_SIZE:x}:0x200000",
               f"--trace={trace}", "--profile=vast", *extra]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        check(f"{name}: rejected rc != 0", proc.returncode != 0, "!=0",
              proc.returncode)
        check(f"{name}: names {need!r}", need in proc.stderr.encode(), True,
              proc.stderr.strip()[-240:])
        check(f"{name}: made no TSI write",
              not any(k == "W" for k, _a, _n in trace_ops(trace)), "no W",
              [x for x in trace_ops(trace) if x[0] == "W"][:4])
        check(f"{name}: left hmon unreleased", mock.hmon_words() == (0, 0),
              (0, 0), mock.hmon_words())

    # Raw / initramfs size and format rules.
    big_raw = d / "big.bin"
    with open(big_raw, "wb") as fh:
        fh.truncate(KERNEL_END_VA - KERNEL_BASE_VA + 1)
    expect_fail("raw-too-large",
                ["--window=ddr", f"--linux-kernel={big_raw}"], b"RAW-LENGTH")
    big_init = d / "big.cpio"
    with open(big_init, "wb") as fh:
        fh.truncate(INITRAMFS_END_VA - INITRAMFS_BASE_VA + 1)
    expect_fail("initramfs-too-large",
                ["--window=ddr", f"--linux-kernel={kernel}",
                 f"--linux-initramfs={big_init}"], b"INITRAMFS-LIMIT")
    bad_init = d / "bad.cpio"
    bad_init.write_bytes(b"not-a-cpio" * 8)
    expect_fail("initramfs-bad-magic",
                ["--window=ddr", f"--linux-kernel={kernel}",
                 f"--linux-initramfs={bad_init}"], b"INITRAMFS-FORMAT")
    valid = make_newc({"payload.bin": bytes(range(64))})
    trunc_body = d / "trunc-body.cpio"
    trunc_body.write_bytes(valid[:len(valid) - 24])
    expect_fail("initramfs-truncated-entry",
                ["--window=ddr", f"--linux-kernel={kernel}",
                 f"--linux-initramfs={trunc_body}"], b"INITRAMFS-FORMAT")
    missing_trailer = d / "missing-trailer.cpio"
    missing_trailer.write_bytes(_newc_entry("payload.bin", b"ok", ino=1))
    expect_fail("initramfs-missing-trailer",
                ["--window=ddr", f"--linux-kernel={kernel}",
                 f"--linux-initramfs={missing_trailer}"], b"TRAILER")
    tail_garbage = d / "tail-garbage.cpio"
    tail_garbage.write_bytes(valid + b"\x01")
    expect_fail("initramfs-nonzero-tail",
                ["--window=ddr", f"--linux-kernel={kernel}",
                 f"--linux-initramfs={tail_garbage}"], b"TRAILER")
    expect_fail("initramfs-without-kernel",
                ["--window=ddr", f"--linux-initramfs={good_init}"], b"requires")
    expect_fail("kernel-on-tiny",
                ["--profile=tiny", f"--linux-kernel={kernel}"], b"profile=vast")

    # ELF rule negatives.
    good_seg = [{"vaddr": KERNEL_BASE_VA, "data": b"\xaa" * 0x100, "memsz": 0x100}]

    def elf_case(name: str, segments=None, mutate=None, need=b"ELF-"):
        blob = bytearray(build_elf(segments if segments is not None else good_seg))
        if mutate:
            mutate(blob)
        path = d / f"elf-{name}.elf"
        path.write_bytes(bytes(blob))
        expect_fail(name, ["--window=ddr", f"--linux-kernel={path}"], need)

    def set16(off, val):
        return lambda b: b.__setitem__(slice(off, off + 2),
                                       struct.pack(">H", val))

    def set32(off, val):
        return lambda b: b.__setitem__(slice(off, off + 4),
                                       struct.pack(">I", val))

    def set64(off, val):
        return lambda b: b.__setitem__(slice(off, off + 8),
                                       struct.pack(">Q", val))

    elf_case("bad-class", mutate=lambda b: b.__setitem__(4, 1),
             need=b"ELF-FORMAT")
    elf_case("bad-data", mutate=lambda b: b.__setitem__(5, 1),
             need=b"ELF-FORMAT")
    elf_case("bad-machine", mutate=set16(18, 0x0DA1), need=b"ELF-FORMAT")
    elf_case("bad-type", mutate=set16(16, 3), need=b"ELF-FORMAT")
    elf_case("bad-flags", mutate=set32(48, 2), need=b"ELF-FORMAT")
    elf_case("bad-entry", mutate=set64(24, KERNEL_BASE_VA + 4),
             need=b"ELF-ENTRY")
    elf_case("bad-align", segments=[{"vaddr": KERNEL_BASE_VA + 0x100,
                                     "data": b"\xaa" * 0x10,
                                     "memsz": 0x10}],
             need=b"ELF-ALIGN")
    elf_case("bad-palign", segments=[{"vaddr": KERNEL_BASE_VA,
                                      "data": b"\xaa" * 0x10,
                                      "memsz": 0x10, "align": 0x1000}],
             need=b"ELF-ALIGN")
    elf_case("bad-vaddr-unmapped", segments=[{"vaddr": KERNEL_BASE_VA - VA_OFFSET,
                                              "paddr": 0,
                                              "data": b"\xaa" * 0x10,
                                              "memsz": 0x10}],
             need=b"ELF-VA-TO-PA")
    elf_case("bad-range-high", segments=[{"vaddr": KERNEL_END_VA,
                                          "data": b"\xaa" * 0x10,
                                          "memsz": 0x10}],
             need=b"ELF-RANGE")
    elf_case("bad-range-low", segments=[{"vaddr": KERNEL_BASE_VA - 0x10000,
                                         "data": b"\xaa" * 0x10,
                                         "memsz": 0x10}],
             need=b"ELF-RANGE")
    elf_case("bad-reserved-overlap", segments=[{"vaddr": BOOT_INFO_PA + VA_OFFSET,
                                                "data": b"\xaa" * 0x10,
                                                "memsz": 0x10}],
             need=b"ELF-NO-OVERLAP")
    elf_case("bad-filesz-gt-memsz", segments=[{"vaddr": KERNEL_BASE_VA,
                                               "data": b"\xaa" * 0x20,
                                               "filesz": 0x20, "memsz": 0x10}],
             need=b"ELF-PT-LOAD")
    elf_case("bad-phdr-outside", mutate=set64(32, 1 << 20), need=b"ELF-PT-LOAD")
    elf_case("bad-truncated-seg",
             mutate=set64(64 + 8, 0x8000), need=b"ELF-PT-LOAD")
    blob = build_elf([{"vaddr": KERNEL_BASE_VA, "data": b"\xaa" * 0x100,
                       "memsz": 0x100, "offset": 0x8000}])
    tpath = d / "elf-truncated.elf"
    tpath.write_bytes(blob[:0x4000])
    expect_fail("bad-truncated-file",
                ["--window=ddr", f"--linux-kernel={tpath}"], b"ELF-PT-LOAD")

    # two PT_LOAD entries pointing at the same VA
    overlap = bytearray(build_elf([
        {"vaddr": KERNEL_BASE_VA, "data": b"\xaa" * 0x10, "memsz": 0x10},
        {"vaddr": KERNEL_BASE_VA + 0x10000, "data": b"\xbb" * 0x10,
         "memsz": 0x10},
    ]))
    seg2 = struct.pack(">IIQQQQQQ", 1, 0, 0x1000, KERNEL_BASE_VA,
                       KERNEL_BASE_VA - VA_OFFSET, 0x10, 0x10, 0x10000)
    overlap[64 + 56:64 + 112] = seg2
    opath = d / "elf-overlap.elf"
    opath.write_bytes(bytes(overlap))
    expect_fail("bad-segment-overlap",
                ["--window=ddr", f"--linux-kernel={opath}"], b"ELF-NO-OVERLAP")

    # no non-empty PT_LOAD
    no_load = bytearray(build_elf([{"type": 4, "vaddr": KERNEL_BASE_VA,
                                    "data": b"", "memsz": 0}]))
    npath = d / "elf-noload.elf"
    npath.write_bytes(bytes(no_load))
    expect_fail("bad-no-ptload",
                ["--window=ddr", f"--linux-kernel={npath}"], b"ELF-PT-LOAD")


def case_uart_timeout(host: Path, work: Path) -> None:
    print("[case] UART DDR read timeout -> DESYNC rc 4")
    master, slave = pty.openpty()
    tty_mod.setraw(master)
    slave_name = os.ttyname(slave)
    proc = subprocess.run([
        str(host), f"--transport=uart:{slave_name}:115200", "--profile=vast",
        "--window=ddr", "--read-md5=0x100000@16", "--uart-timeout-ms=300",
    ], capture_output=True, text=True, timeout=10)
    check("ddr uart timeout rc == 4", proc.returncode == 4, 4, proc.returncode)
    check("ddr uart timeout says DESYNC", "DESYNC" in proc.stderr, True,
          proc.stderr.strip()[-140:])
    os.close(master)
    os.close(slave)


CASES = {
    "windows": case_windows_and_bounds,
    "rw": case_write_read_md5,
    "linux-raw": case_linux_raw_and_initramfs,
    "linux-elf": case_linux_elf,
    "linux-neg": case_linux_negatives,
    "uart-timeout": case_uart_timeout,
}


def resolve_host(args) -> Path:
    if args.host_bin:
        host = Path(args.host_bin).resolve()
    elif os.environ.get("DADAO_HOST_BIN"):
        host = Path(os.environ["DADAO_HOST_BIN"]).resolve()
    else:
        host = REPO / ".work" / "build" / "host" / "dadao_tsi_host"
    if not host.is_file():
        print(f"check_vast_ddr_load: building {host} ...")
        env = dict(os.environ)
        env.setdefault("HOST_BUILD_DIR", str(host.parent))
        built = subprocess.run([str(REPO / "hdl" / "host" / "build.sh")],
                               cwd=REPO, capture_output=True, text=True, env=env)
        if built.returncode != 0:
            print(built.stdout + built.stderr, file=sys.stderr)
            raise SystemExit(2)
        print(built.stdout.strip())
    if not host.is_file() or not os.access(host, os.X_OK):
        print(f"check_vast_ddr_load: ERROR: host binary not found: {host}",
              file=sys.stderr)
        raise SystemExit(2)
    return host


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host-bin", default=None)
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--only", default=None,
                    help="comma-separated case ids: " + ",".join(CASES))
    args = ap.parse_args()
    host = resolve_host(args)
    work = Path(args.work_dir) if args.work_dir else Path(
        f"/tmp/opencode/vast-ddr-load/check-{os.getpid()}")
    work.mkdir(parents=True, exist_ok=True)
    selected = list(CASES) if not args.only else [
        x.strip() for x in args.only.split(",") if x.strip()]
    unknown = [x for x in selected if x not in CASES]
    if unknown:
        print(f"check_vast_ddr_load: unknown cases: {unknown}", file=sys.stderr)
        return 2
    print(f"host={host}")
    for name in selected:
        try:
            CASES[name](host, work)
        except Exception as exc:
            check(f"case {name} completed", False, "no exception", str(exc))
    print(f"\nsummary: {CHECKS - FAILS}/{CHECKS} checks passed, {FAILS} failed")
    return 0 if FAILS == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
