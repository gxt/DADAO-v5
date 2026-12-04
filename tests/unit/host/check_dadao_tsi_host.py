#!/usr/bin/env python3
"""check_dadao_tsi_host -- end-to-end acceptance for the M19 Tiny host tool.

Uses only the ``mock:<file>`` transport (a 256 KiB flat image), so it needs no
board and no simulator.  The test plays the guest: it writes the tohost
request (and the parameter block) into the image, waits for fromhost, then
reads the result word -- the exact protocol frozen by m19-spec-005.

Covered acceptance items (task m19-infra-003):
  2. big-endian decode works and the same logical little-endian request does
     not trigger a service (contrast; no coincidence).
  3. SYS_WRITE0 byte-exact output (non-ASCII + NUL terminator), SYS_WRITE
     (fd=1), OPEN/WRITE/FLEN/SEEK/READ/CLOSE round-trip, SYS_EXIT exit 0,
     SYS_EXIT_EXTENDED exit 3 + EXIT_BLOCK big-endian placement, undefined
     service -> -1 + stderr, out-of-SRAM payload -> explicit failure without
     any transfer.
  4. release handshake: after --load the image has VERSION==1,
     MAILBOX==0xDADA_0000_0000_ADAD, byte-identical payload, and the trace
     proves payload < VERSION < MAILBOX low < MAILBOX high.

Injection support: ``--target-endian=little`` builds every request in little
endian, which is the diagnostic contrast for the "get_target_endianness() ->
little" injection (a correct build must then fail the big-endian case).

Exit codes: 0 all checks pass; 1 any check fails; 2 missing build input.
"""
from __future__ import annotations

import argparse
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRAM_BASE = 0xFFFF_FF00_0000
SRAM_SIZE = 0x4_0000
VERSION_OFF = 0x0000
EXIT_BLOCK_OFF = 0x0030
MAILBOX_OFF = 0x0100
TOHOST_OFF = 0x0110
FROMHOST_OFF = 0x0118
PARAM_OFF = 0x0140
MAILBOX_MAGIC = 0xDADA_0000_0000_ADAD
ADP_STOPPED_APPLICATION_EXIT = 0x20026

CHECKS = 0
FAILS = 0
LIVE_PROCS = []


def reap_procs() -> None:
    for proc in list(LIVE_PROCS):
        if proc.poll() is None:
            proc.kill()
            try:
                proc.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                pass
        LIVE_PROCS.remove(proc)


def check(name: str, ok: bool, expected=None, actual=None) -> bool:
    global CHECKS, FAILS
    CHECKS += 1
    if ok:
        print(f"  [PASS] {name}" + (f": expected={expected!r} actual={actual!r}"
                                    if expected is not None else ""))
    else:
        FAILS += 1
        print(f"  [FAIL] {name}: expected={expected!r} actual={actual!r}")
    return ok


def signed64(value: int) -> int:
    return value - (1 << 64) if value & (1 << 63) else value


class MockImage:
    """256 KiB file image shared with the host process."""

    def __init__(self, path: Path, big_endian: bool):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fmt = ">Q" if big_endian else "<Q"
        self.fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_TRUNC, 0o644)
        os.ftruncate(self.fd, SRAM_SIZE)

    def close(self) -> None:
        os.close(self.fd)

    def write(self, off: int, data: bytes) -> None:
        os.pwrite(self.fd, data, off)

    def read(self, off: int, size: int) -> bytes:
        return os.pread(self.fd, size, off)

    def put64(self, off: int, value: int) -> None:
        self.write(off, struct.pack(self.fmt, value & 0xFFFF_FFFF_FFFF_FFFF))

    def get64(self, off: int) -> int:
        return struct.unpack(self.fmt, self.read(off, 8))[0]

    def addr(self, off: int) -> int:
        return SRAM_BASE + off


class Guest:
    """Protocol driver: writes a request into the image and waits for fromhost."""

    def __init__(self, image: MockImage):
        self.image = image
        self.last_fromhost = 0

    def put_bytes(self, off: int, data: bytes) -> None:
        self.image.write(off, data)

    def put_cstr(self, off: int, text: bytes) -> None:
        self.image.write(off, text + b"\0")

    def request(self, service: int, args=(), block_off: int = PARAM_OFF,
                timeout: float = 10.0) -> int:
        words = [service] + list(args)
        words += [0] * (8 - len(words))
        for i, word in enumerate(words):
            self.image.put64(block_off + i * 8, word)
        tohost = (0xFF << 56) | self.image.addr(block_off)
        self.image.put64(TOHOST_OFF, tohost)
        deadline = time.time() + timeout
        while time.time() < deadline:
            fromhost = self.image.get64(FROMHOST_OFF)
            if fromhost != 0:
                self.last_fromhost = fromhost
                result = signed64(self.image.get64(block_off))
                self.image.put64(FROMHOST_OFF, 0)
                return result
            time.sleep(0.001)
        raise TimeoutError(f"no fromhost reply for service 0x{service:02x}")


class Case:
    def __init__(self, host: Path, work: Path, big_endian: bool):
        self.host = host
        self.work = work
        self.big = big_endian
        self.image_path = work / "image.bin"
        self.image = MockImage(self.image_path, big_endian)
        self.guest = Guest(self.image)
        self.proc = None

    def start(self, extra=()):
        cmd = [str(self.host), f"--transport=mock:{self.image_path}", *extra]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE)
        LIVE_PROCS.append(self.proc)
        return self.proc

    def finish(self, timeout: float = 10.0):
        assert self.proc is not None
        try:
            out, err = self.proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            out, err = self.proc.communicate()
            if self.proc in LIVE_PROCS:
                LIVE_PROCS.remove(self.proc)
            return -999, out, err
        if self.proc in LIVE_PROCS:
            LIVE_PROCS.remove(self.proc)
        return self.proc.returncode, out, err

    def disconnect(self) -> None:
        self.image.close()


def run_cmd(cmd, timeout=10.0):
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=timeout)
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        return -999, exc.stdout or b"", exc.stderr or b""


def run_host_once(host: Path, image_path: Path, extra=(), timeout=10.0):
    cmd = [str(host), f"--transport=mock:{image_path}", *extra]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=timeout)
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        return -999, exc.stdout or b"", exc.stderr or b""


def case_be_decode(host: Path, work: Path, big: bool) -> None:
    print(f"[case] big-endian request triggers WRITE0 (target_endian="
          f"{'big' if big else 'little'})")
    case = Case(host, work / "be_decode", big)
    text = b"dadao-be:\xff\x01\n"
    case.guest.put_cstr(0x300, text)
    case.start()
    result = case.guest.request(0x04, [case.image.addr(0x300)])
    first_fromhost = case.guest.last_fromhost
    case.guest.request(0x18, [ADP_STOPPED_APPLICATION_EXIT, 0])
    rc, out, err = case.finish()
    check("WRITE0 result word0", result == 0, 0, result)
    check("WRITE0 fromhost echo", first_fromhost == ((0xFF << 56) | 1),
          (0xFF << 56) | 1, first_fromhost)
    check("WRITE0 bytes (incl NUL/non-ASCII)", out == text, text, out)
    check("SYS_EXIT(0x20026,0) host rc", rc == 0, 0, rc)
    check("EXIT_BLOCK reason", case.image.get64(EXIT_BLOCK_OFF) ==
          ADP_STOPPED_APPLICATION_EXIT, ADP_STOPPED_APPLICATION_EXIT,
          case.image.get64(EXIT_BLOCK_OFF))
    check("EXIT_BLOCK code", case.image.get64(EXIT_BLOCK_OFF + 8) == 0, 0,
          case.image.get64(EXIT_BLOCK_OFF + 8))
    if err:
        print(f"  [info] stderr: {err.decode('utf-8', 'replace').strip()}")
    case.disconnect()


def case_little_contrast(host: Path, work: Path, big: bool) -> None:
    print("[case] little-endian bytes must NOT trigger a service "
          "(big-endian tool)")
    assert big, "the contrast case only makes sense for the real big-endian tool"
    path = work / "le_contrast" / "image.bin"
    path.parent.mkdir(parents=True, exist_ok=True)
    image = MockImage(path, big_endian=False)  # deliberately little-endian
    guest = Guest(image)
    guest.put_cstr(0x300, b"must-not-appear")
    guest.image.put64(PARAM_OFF, 0x04)
    guest.image.put64(PARAM_OFF + 8, image.addr(0x300))
    guest.image.put64(TOHOST_OFF, (0xFF << 56) | image.addr(PARAM_OFF))
    rc, out, err = run_host_once(host, path, timeout=5.0)
    check("little-endian request rejected (rc != 0)", rc != 0, "!= 0", rc)
    check("little-endian request produced no guest output", out == b"", b"", out)
    check("little-endian request left fromhost clear",
          image.get64(FROMHOST_OFF) == 0, 0, image.get64(FROMHOST_OFF))
    image.close()


def case_write(host: Path, work: Path, big: bool) -> None:
    print("[case] SYS_WRITE(fd=1) byte-exact")
    case = Case(host, work / "write", big)
    data = b"\x00\xffA\n\x80"
    case.guest.put_bytes(0x300, data)
    case.start()
    result = case.guest.request(0x05, [1, case.image.addr(0x300), len(data)])
    case.guest.request(0x18, [ADP_STOPPED_APPLICATION_EXIT, 0])
    rc, out, err = case.finish()
    check("SYS_WRITE result", result == 0, 0, result)
    check("SYS_WRITE stdout bytes", out == data, data, out)
    check("SYS_WRITE host rc", rc == 0, 0, rc)
    case.disconnect()


def case_file_roundtrip(host: Path, work: Path, big: bool) -> None:
    print("[case] SYS_OPEN/WRITE/FLEN/SEEK/READ/CLOSE round-trip")
    name_off = 0x300
    data_off = 0x380
    readback_off = 0x3C0
    name_capacity = data_off - name_off
    host_file = work / "file" / "roundtrip.bin"
    name = str(host_file).encode()
    fits = len(name) <= name_capacity
    check("SYS_OPEN filename fits its SRAM buffer", fits,
          f"<= {name_capacity} bytes",
          f"{len(name)} bytes: {name.decode('utf-8', 'replace')}")
    if not fits:
        print("  [info] filename and data buffers must not overlap; "
              "use a shorter --work-dir")
        return
    if host_file.exists():
        host_file.unlink()
    case = Case(host, work / "file", big)
    data = b"hello\x00world\xff" * 3
    case.guest.put_bytes(name_off, name)
    case.guest.put_bytes(data_off, data)
    case.start()
    handle = case.guest.request(0x01, [case.image.addr(name_off), 6, len(name)])
    check("SYS_OPEN returns a handle >= 3", handle >= 3, ">= 3", handle)
    written = case.guest.request(0x05, [handle, case.image.addr(data_off), len(data)])
    check("SYS_WRITE(file) result", written == 0, 0, written)
    length = case.guest.request(0x0C, [handle])
    check("SYS_FLEN", length == len(data), len(data), length)
    seek = case.guest.request(0x0A, [handle, 0])
    check("SYS_SEEK(0)", seek == 0, 0, seek)
    read_back = case.guest.request(0x06, [handle, case.image.addr(readback_off), len(data)])
    check("SYS_READ result", read_back == 0, 0, read_back)
    check("SYS_READ bytes in SRAM", case.image.read(readback_off, len(data)) == data,
          data, case.image.read(readback_off, len(data)))
    closed = case.guest.request(0x02, [handle])
    check("SYS_CLOSE", closed == 0, 0, closed)
    case.guest.request(0x18, [ADP_STOPPED_APPLICATION_EXIT, 0])
    rc, out, err = case.finish()
    check("file round-trip host rc", rc == 0, 0, rc)
    check("host file content", (host_file.read_bytes() if host_file.exists() else b"") == data,
          data, host_file.read_bytes() if host_file.exists() else b"")
    case.disconnect()


def case_exit(host: Path, work: Path, big: bool, extended: bool, code: int) -> None:
    tag = "EXIT_EXTENDED" if extended else "EXIT"
    print(f"[case] SYS_{tag} reason=0x20026 code={code}")
    case = Case(host, work / f"exit_{code}", big)
    case.start()
    service = 0x20 if extended else 0x18
    case.guest.request(service, [ADP_STOPPED_APPLICATION_EXIT, code])
    rc, out, err = case.finish()
    check(f"SYS_{tag} propagated rc", rc == code, code, rc)
    check("EXIT_BLOCK reason (big-endian)",
          case.image.get64(EXIT_BLOCK_OFF) == ADP_STOPPED_APPLICATION_EXIT,
          ADP_STOPPED_APPLICATION_EXIT, case.image.get64(EXIT_BLOCK_OFF))
    check("EXIT_BLOCK code (big-endian)",
          case.image.get64(EXIT_BLOCK_OFF + 8) == code, code,
          case.image.get64(EXIT_BLOCK_OFF + 8))
    fromhost = case.guest.last_fromhost
    expected_fromhost = (0xFF << 56) | 1
    check("fromhost echo (device 0xFF, payload 1)",
          fromhost == expected_fromhost, expected_fromhost, fromhost)
    if err:
        print(f"  [info] stderr: {err.decode('utf-8', 'replace').strip()}")
    case.disconnect()


def case_illegal(host: Path, work: Path, big: bool) -> None:
    print("[case] undefined service -> -1 + stderr")
    case = Case(host, work / "illegal", big)
    case.start()
    result = case.guest.request(0x7F)
    rc, out, err = case.finish()
    check("undefined service word0 == -1", result == -1, -1, result)
    check("undefined service host rc != 0", rc != 0, "!= 0", rc)
    check("undefined service stderr mentions the service",
          b"undefined semihosting service" in err, True, err.decode(
              "utf-8", "replace").strip())
    case.disconnect()


def case_outside_sram(host: Path, work: Path, big: bool) -> None:
    print("[case] tohost payload outside the Tiny SRAM -> fail, no transfer")
    case_dir = work / "outside"
    case_dir.mkdir(parents=True, exist_ok=True)
    path = case_dir / "image.bin"
    image = MockImage(path, big)
    trace = case_dir / "trace.txt"
    tohost = (0xFF << 56) | (SRAM_BASE + SRAM_SIZE)  # one past the end
    image.put64(TOHOST_OFF, tohost)
    before = image.read(0, SRAM_SIZE)
    rc, out, err = run_host_once(host, path, extra=[f"--trace={trace}"],
                                 timeout=5.0)
    check("out-of-SRAM payload rc != 0", rc != 0, "!= 0", rc)
    check("out-of-SRAM payload stderr", b"outside the Tiny SRAM" in err
          or b"no transfer" in err, True,
          err.decode("utf-8", "replace").strip())
    check("out-of-SRAM payload left fromhost clear",
          image.get64(FROMHOST_OFF) == 0, 0, image.get64(FROMHOST_OFF))
    after = image.read(0, SRAM_SIZE)
    check("out-of-SRAM payload made no image writes", after == before,
          "identical", "identical" if after == before else "modified")
    writes = [line for line in trace.read_text().splitlines()
              if line.startswith("W ")]
    check("out-of-SRAM trace has no W lines", writes == [], [], writes)
    all_addrs = []
    for line in trace.read_text().splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] in ("R", "W"):
            all_addrs.append(int(parts[1], 16))
    check("every traced TSI access is inside the Tiny SRAM",
          all(SRAM_BASE <= addr < SRAM_BASE + SRAM_SIZE for addr in all_addrs),
          True, all_addrs)
    image.close()


def case_handshake(host: Path, work: Path, big: bool) -> None:
    print("[case] release handshake (payload -> VERSION -> MAILBOX low -> high)")
    case_dir = work / "handshake"
    case_dir.mkdir(parents=True, exist_ok=True)
    image_path = case_dir / "image.bin"
    payload_path = case_dir / "payload.bin"
    trace_path = case_dir / "trace.txt"
    payload = bytes(range(256)) * 2 + b"tail"
    payload_path.write_bytes(payload)
    image = MockImage(image_path, big)
    rc, out, err = run_host_once(
        host, image_path,
        extra=[f"--load={payload_path}@0x2000", "--exit-after-release",
               f"--trace={trace_path}"], timeout=5.0)
    check("load/release host rc", rc == 0, 0, rc)
    check("VERSION == 1", image.get64(VERSION_OFF) == 1, 1,
          image.get64(VERSION_OFF))
    check("MAILBOX == magic", image.get64(MAILBOX_OFF) == MAILBOX_MAGIC,
          MAILBOX_MAGIC, image.get64(MAILBOX_OFF))
    check("MAILBOX raw bytes",
          image.read(MAILBOX_OFF, 8) == bytes.fromhex("DADA00000000ADAD"),
          bytes.fromhex("DADA00000000ADAD"),
          image.read(MAILBOX_OFF, 8).hex())
    check("payload bytes intact", image.read(0x2000, len(payload)) == payload,
          f"{len(payload)} bytes", "mismatch" if image.read(0x2000, len(payload)) != payload else "ok")
    writes = []
    for line in trace_path.read_text().splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == "W":
            writes.append((int(parts[1], 16), int(parts[2])))
    version_idx = [i for i, (a, n) in enumerate(writes)
                   if a == SRAM_BASE + VERSION_OFF and n == 8]
    low_idx = [i for i, (a, n) in enumerate(writes)
               if a == SRAM_BASE + MAILBOX_OFF + 4 and n == 4]
    high_idx = [i for i, (a, n) in enumerate(writes)
                if a == SRAM_BASE + MAILBOX_OFF and n == 4]
    payload_idx = [i for i, (a, n) in enumerate(writes)
                   if SRAM_BASE + 0x2000 <= a < SRAM_BASE + 0x2000 + len(payload)]
    check("trace has VERSION write", len(version_idx) == 1, 1, version_idx)
    check("trace has MAILBOX low/high writes",
          len(low_idx) == 1 and len(high_idx) == 1, (1, 1),
          (len(low_idx), len(high_idx)))
    if version_idx and low_idx and high_idx and payload_idx:
        v, lo, hi = version_idx[0], low_idx[0], high_idx[0]
        check("payload writes precede VERSION", max(payload_idx) < v,
              f"< {v}", max(payload_idx))
        check("VERSION precedes MAILBOX low", v < lo, f"< {lo}", v)
        check("MAILBOX low precedes high (last commit word)", lo < hi,
              f"< {hi}", lo)
        check("MAILBOX high is the final write", hi == len(writes) - 1,
              len(writes) - 1, hi)
    if err:
        print(f"  [info] stderr: {err.decode('utf-8', 'replace').strip()}")
    image.close()


def case_uart_open_fail(host: Path, work: Path, big: bool) -> None:
    print("[case] UART backend: argument parsing + explicit open failure")
    del big
    rc, out, err = run_cmd([str(host), "--transport=uart:/nonexistent/dadao-tty:115200"],
                           timeout=5.0)
    check("uart missing tty rc == 2", rc == 2, 2, rc)
    check("uart missing tty reports open failure", b"cannot open" in err, True,
          err.decode("utf-8", "replace").strip())
    rc, out, err = run_cmd([str(host), "--transport=uart:/dev/null:12345"], timeout=5.0)
    check("uart bad baud rc == 2", rc == 2, 2, rc)
    check("uart bad baud reports the rate", b"unsupported baud rate" in err, True,
          err.decode("utf-8", "replace").strip())
    rc, out, err = run_cmd([str(host), "--transport=bogus"], timeout=5.0)
    check("unknown transport rc == 2", rc == 2, 2, rc)
    check("unknown transport reports the spec", b"unknown transport" in err, True,
          err.decode("utf-8", "replace").strip())


def case_sram_probe(host: Path, work: Path, big: bool) -> None:
    print("[case] raw SRAM probe: --read / --write without release + whitelist")
    del big
    image = work / "sram-probe.img"
    if image.exists():
        image.unlink()
    image.write_bytes(bytes(SRAM_SIZE))
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image}", "--read=0x0@8"],
                           timeout=5.0)
    line = [ln for ln in out.decode().splitlines() if ln.startswith("READ ")]
    check("probe read VERSION rc", rc == 0, 0, rc)
    check("probe read VERSION line", line == [f"READ {SRAM_BASE:#x} 8 " + "00" * 8],
          f"READ {SRAM_BASE:#x} 8 " + "00" * 8, line)
    check("probe read does not release", image.read_bytes()[MAILBOX_OFF:MAILBOX_OFF + 8]
          == b"\x00" * 8, b"\x00" * 8,
          image.read_bytes()[MAILBOX_OFF:MAILBOX_OFF + 8])

    pattern = bytes(i & 0xFF for i in range(256))
    pattern_path = work / "sram-probe.bin"
    pattern_path.write_bytes(pattern)
    trace = work / "sram-probe.trace"
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image}",
                            f"--write={pattern_path}@0x10000",
                            "--read=0x10000@256", f"--trace={trace}"], timeout=5.0)
    lines = [ln for ln in out.decode().splitlines() if ln.startswith("READ ")]
    expected_line = f"READ {SRAM_BASE + 0x10000:#x} 256 " + pattern.hex()
    check("probe write/read rc", rc == 0, 0, rc)
    check("probe write/read printed pattern", lines == [expected_line],
          expected_line, lines[-1] if lines else None)
    check("probe write/read image bytes",
          image.read_bytes()[0x10000:0x10100] == pattern, "pattern",
          image.read_bytes()[0x10000:0x10100].hex())
    check("probe --write does not release",
          image.read_bytes()[VERSION_OFF:VERSION_OFF + 8] == b"\x00" * 8,
          b"\x00" * 8, image.read_bytes()[VERSION_OFF:VERSION_OFF + 8])
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image}",
                            f"--write={pattern_path}@0x10200"], timeout=5.0)
    check("probe standalone --write rc", rc == 0, 0, rc)
    check("probe standalone --write bytes",
          image.read_bytes()[0x10200:0x10300] == pattern, "pattern",
          image.read_bytes()[0x10200:0x10300].hex())
    trace.write_bytes(b"")
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image}",
                            f"--write={pattern_path}@0x40000", f"--trace={trace}"],
                           timeout=5.0)
    check("probe whitelist rc", rc == 2, 2, rc)
    check("probe whitelist message", b"outside the Tiny SRAM" in err, True,
          err.decode("utf-8", "replace").strip())
    check("probe whitelist no transfer", trace.stat().st_size == 0, 0,
          trace.stat().st_size)
    check("probe whitelist image unchanged",
          image.read_bytes()[0x10000:0x10100] == pattern, "pattern",
          image.read_bytes()[0x10000:0x10100].hex())
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image}", "--read=0x0@6"],
                           timeout=5.0)
    check("probe unaligned read rc", rc == 2, 2, rc)


def case_misc_services(host: Path, work: Path, big: bool) -> None:
    print("[case] misc table entries: HEAPINFO / ELAPSED / TICKFREQ / SYSTEM")
    case = Case(host, work / "misc", big)
    case.start()
    out_off = 0x320
    sentinels = [0x1111111111111111, 0x2222222222222222,
                 0x3333333333333333, 0x4444444444444444]
    for i, value in enumerate(sentinels):
        case.image.put64(out_off + i * 8, value)
    before = [case.image.get64(out_off + i * 8) for i in range(4)]
    check("SYS_HEAPINFO sentinel prefill is non-zero",
          before == sentinels, sentinels, before)
    heap = case.guest.request(0x16, [case.image.addr(out_off)])
    heap_words = [case.image.get64(out_off + i * 8) for i in range(4)]
    check("SYS_HEAPINFO result", heap == 0, 0, heap)
    check("SYS_HEAPINFO wrote four zero words at the caller block",
          heap_words == [0, 0, 0, 0], [0, 0, 0, 0], heap_words)
    elapsed = case.guest.request(0x30, [case.image.addr(out_off)])
    ticks = case.image.get64(out_off)
    check("SYS_ELAPSED result", elapsed == 0, 0, elapsed)
    check("SYS_ELAPSED wrote positive ticks into the caller cell",
          ticks > 0, "> 0", ticks)
    close1 = case.guest.request(0x02, [1])
    close2 = case.guest.request(0x02, [2])
    check("SYS_CLOSE(1) unopened standard handle is a no-op", close1 == 0, 0, close1)
    check("SYS_CLOSE(2) unopened standard handle is a no-op", close2 == 0, 0, close2)
    freq = case.guest.request(0x31)
    check("SYS_TICKFREQ", freq == 1_000_000_000, 1_000_000_000, freq)
    command = b"true"
    case.guest.put_bytes(0x300, command)
    system = case.guest.request(0x12, [case.image.addr(0x300), len(command)])
    check("SYS_SYSTEM rejected by default", system == -1, -1, system)
    case.guest.request(0x18, [ADP_STOPPED_APPLICATION_EXIT, 0])
    rc, out, err = case.finish()
    check("misc host rc", rc == 0, 0, rc)
    check("SYS_SYSTEM rejection on stderr", b"SYS_SYSTEM rejected" in err,
          True, err.decode("utf-8", "replace").strip())
    case.disconnect()


CASES = {
    "be-decode": lambda h, w, b: case_be_decode(h, w, b),
    "le-no-trigger": lambda h, w, b: case_little_contrast(h, w, b),
    "write": lambda h, w, b: case_write(h, w, b),
    "file-roundtrip": lambda h, w, b: case_file_roundtrip(h, w, b),
    "exit0": lambda h, w, b: case_exit(h, w, b, False, 0),
    "exit3": lambda h, w, b: case_exit(h, w, b, True, 3),
    "illegal": lambda h, w, b: case_illegal(h, w, b),
    "outside-sram": lambda h, w, b: case_outside_sram(h, w, b),
    "handshake": lambda h, w, b: case_handshake(h, w, b),
    "misc": lambda h, w, b: case_misc_services(h, w, b),
    "sram-probe": lambda h, w, b: case_sram_probe(h, w, b),
    "uart-open-fail": lambda h, w, b: case_uart_open_fail(h, w, b),
}


def resolve_host(args) -> Path:
    if args.host_bin:
        host = Path(args.host_bin).resolve()
    elif os.environ.get("DADAO_HOST_BIN"):
        host = Path(os.environ["DADAO_HOST_BIN"]).resolve()
    else:
        host = ROOT / ".work" / "build" / "host" / "dadao_tsi_host"
    if not host.is_file():
        print(f"check_dadao_tsi_host: building {host} ...")
        built = subprocess.run([str(ROOT / "tools" / "host" / "build.sh")],
                               cwd=ROOT, capture_output=True, text=True)
        if built.returncode != 0:
            print(built.stdout + built.stderr, file=sys.stderr)
            raise SystemExit(2)
        print(built.stdout.strip())
    if not host.is_file() or not os.access(host, os.X_OK):
        print(f"check_dadao_tsi_host: ERROR: host binary not found: {host}",
              file=sys.stderr)
        raise SystemExit(2)
    return host


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-bin", default=None,
                        help="prebuilt dadao_tsi_host (default: build it)")
    parser.add_argument("--work-dir", default=None,
                        help="scratch directory (default: /tmp/opencode/m19-infra-003)")
    parser.add_argument("--only", default=None,
                        help="comma-separated case ids: " + ",".join(CASES))
    parser.add_argument("--target-endian", choices=("big", "little"),
                        default="big",
                        help="request endianness (little is the injection contrast)")
    args = parser.parse_args()

    host = resolve_host(args)
    big = args.target_endian == "big"
    work = Path(args.work_dir) if args.work_dir else Path(
        f"/tmp/opencode/m19-infra-003/check-{os.getpid()}")
    work.mkdir(parents=True, exist_ok=True)

    selected = list(CASES) if not args.only else [
        item.strip() for item in args.only.split(",") if item.strip()]
    unknown = [item for item in selected if item not in CASES]
    if unknown:
        print(f"check_dadao_tsi_host: unknown cases: {unknown}", file=sys.stderr)
        return 2

    print(f"host={host}")
    print(f"target_endian={args.target_endian} work={work}")
    for name in selected:
        try:
            CASES[name](host, work, big)
        except Exception as exc:  # keep going and make the failure visible
            check(f"case {name} completed", False, "no exception", str(exc))
        finally:
            reap_procs()

    print(f"\nsummary: {CHECKS - FAILS}/{CHECKS} checks passed, {FAILS} failed")
    return 0 if FAILS == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
