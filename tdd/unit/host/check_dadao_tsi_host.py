#!/usr/bin/env python3
"""check_dadao_tsi_host -- end-to-end acceptance for the Tiny host tool.

Uses only the ``mock:<file>`` transport (a 256 KiB flat image), so it needs no
board and no simulator.  The test plays the guest: it writes the tohost
request (and the parameter block) into the image, waits for fromhost, then
reads the result word -- the exact protocol frozen.

Covered acceptance items:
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
    """Flat file image shared with the host process (default 256 KiB)."""

    def __init__(self, path: Path, big_endian: bool, size: int = SRAM_SIZE):
        self.path = path
        self.size = size
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fmt = ">Q" if big_endian else "<Q"
        self.fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_TRUNC, 0o644)
        os.ftruncate(self.fd, size)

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
        # The real crt writes EXIT_BLOCK before the SYS_EXIT trap; the host
        # validates it (sdd/spec/Kaiwu §5.5/§6.2.1).  ``skip_exit_block`` models
        # a direct sys_semihost_exit call (no crt0 commit): the host accepts
        # an all-zero block (re-arm cleared it) and commits the request, but
        # still rejects a non-zero mismatched block.
        self.skip_exit_block = False

    def put_bytes(self, off: int, data: bytes) -> None:
        self.image.write(off, data)

    def put_cstr(self, off: int, text: bytes) -> None:
        self.image.write(off, text + b"\0")

    def request(self, service: int, args=(), block_off: int = PARAM_OFF,
                timeout: float = 10.0) -> int:
        words = [service] + list(args)
        words += [0] * (8 - len(words))
        if service in (0x18, 0x20) and not self.skip_exit_block:
            # Guest-side commit word, exactly like crt0/inst_test: the reason
            # goes to +0x30 and the exit code to +0x38 *before* the trap.
            reason = words[1]
            code = words[2]
            self.image.put64(EXIT_BLOCK_OFF, reason)
            self.image.put64(EXIT_BLOCK_OFF + 8, code)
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


def case_uart_desync(host: Path, work: Path, big: bool) -> None:
    """transport failures are DESYNC (rc=4), never retried."""
    del big, work
    import pty
    import select
    import tty as tty_mod

    print("[case] UART backend: frame atomicity + DESYNC classification")

    def exchange(extra: bytes, timeout_ms: int, respond: bool):
        master, slave = pty.openpty()
        tty_mod.setraw(master)
        slave_name = os.ttyname(slave)
        proc = subprocess.Popen(
            [str(host), f"--transport=uart:{slave_name}:115200",
             "--read=0x0@8", f"--uart-timeout-ms={timeout_ms}"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            # The whole 20-byte frame must arrive in one go (one write).
            req = b""
            deadline = time.time() + 5.0
            while len(req) < 20 and time.time() < deadline:
                r, _, _ = select.select([master], [], [], 0.2)
                if r:
                    req += os.read(master, 20 - len(req))
            if respond:
                os.write(master, bytes(range(0x11, 0x19)) + extra)
            out, err = proc.communicate(timeout=10.0)
            return proc.returncode, out, err, len(req)
        finally:
            proc.kill() if proc.poll() is None else None
            os.close(master)
            os.close(slave)

    rc, out, err, n = exchange(b"", 300, respond=False)
    check("uart timeout rc == 4 (DESYNC)", rc == 4, 4, rc)
    check("uart timeout says DESYNC", b"DESYNC" in err, True,
          err.decode("utf-8", "replace").strip()[-120:])

    rc, out, err, n = exchange(b"\xde\xad\xbe", 2000, respond=True)
    check("request frame arrives as one 20-byte write", n == 20, 20, n)
    check("uart overrun rc == 4 (DESYNC)", rc == 4, 4, rc)
    check("uart overrun says DESYNC", b"DESYNC" in err, True,
          err.decode("utf-8", "replace").strip()[-120:])

    rc, out, err, n = exchange(b"", 2000, respond=True)
    check("uart normal rc == 0", rc == 0, 0, rc)
    check("uart normal READ payload", b"1112131415161718" in out, True,
          out.decode("utf-8", "replace").strip())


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


def _trace_ops(path: Path):
    ops = []
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] in ("R", "W"):
            ops.append((parts[0], int(parts[1], 16), int(parts[2])))
    return ops


def _seed_previous_case(image: MockImage) -> None:
    """Leave a completed case's state in the SRAM image."""
    image.write(0x2000, b"\xAA" * 256)
    image.put64(VERSION_OFF, 1)
    image.put64(MAILBOX_OFF, MAILBOX_MAGIC)
    image.put64(EXIT_BLOCK_OFF, ADP_STOPPED_APPLICATION_EXIT)
    image.put64(EXIT_BLOCK_OFF + 8, 7)
    image.put64(TOHOST_OFF, (0xFF << 56) | 1)
    image.put64(FROMHOST_OFF, (0xFF << 56) | 1)


def case_rearm(host: Path, work: Path, big: bool) -> None:
    print("[case] --rearm: revoke -> payload -> VERSION -> MAILBOX on one bitstream")
    d = work / "rearm"
    d.mkdir(parents=True, exist_ok=True)
    img = d / "image.bin"
    nxt = d / "next.bin"
    trace = d / "trace.txt"
    payload = bytes((i * 7) & 0xFF for i in range(64)) + b"next-case"
    nxt.write_bytes(payload)
    image = MockImage(img, big)
    _seed_previous_case(image)
    rc, out, err = run_host_once(
        host, img,
        extra=["--rearm", f"--load={nxt}@0x2000", "--exit-after-release",
               f"--trace={trace}"], timeout=5.0)
    check("rearm host rc", rc == 0, 0, rc)
    check("rearm VERSION == 1", image.get64(VERSION_OFF) == 1, 1,
          image.get64(VERSION_OFF))
    check("rearm MAILBOX == magic", image.get64(MAILBOX_OFF) == MAILBOX_MAGIC,
          MAILBOX_MAGIC, image.get64(MAILBOX_OFF))
    check("rearm cleared EXIT_BLOCK reason",
          image.get64(EXIT_BLOCK_OFF) == 0, 0, image.get64(EXIT_BLOCK_OFF))
    check("rearm cleared EXIT_BLOCK code",
          image.get64(EXIT_BLOCK_OFF + 8) == 0, 0,
          image.get64(EXIT_BLOCK_OFF + 8))
    check("rearm cleared tohost/fromhost",
          image.get64(TOHOST_OFF) == 0 and image.get64(FROMHOST_OFF) == 0,
          (0, 0), (image.get64(TOHOST_OFF), image.get64(FROMHOST_OFF)))
    check("rearm payload bytes intact", image.read(0x2000, len(payload)) == payload,
          f"{len(payload)} bytes",
          "ok" if image.read(0x2000, len(payload)) == payload else "mismatch")
    ops = _trace_ops(trace)
    writes = [(a, n) for kind, a, n in ops if kind == "W"]
    reads = [(a, n) for kind, a, n in ops if kind == "R"]

    def idx(pred):
        return [i for i, x in enumerate(writes) if pred(*x)]

    mb_clear = idx(lambda a, n: a == SRAM_BASE + MAILBOX_OFF and n == 8)
    exit_clear = idx(lambda a, n: a == SRAM_BASE + EXIT_BLOCK_OFF and n == 8)
    th_clear = idx(lambda a, n: a == SRAM_BASE + TOHOST_OFF and n == 8)
    fh_clear = idx(lambda a, n: a == SRAM_BASE + FROMHOST_OFF and n == 8)
    ver_all = idx(lambda a, n: a == SRAM_BASE + VERSION_OFF and n == 8)
    low = idx(lambda a, n: a == SRAM_BASE + MAILBOX_OFF + 4 and n == 4)
    high = idx(lambda a, n: a == SRAM_BASE + MAILBOX_OFF and n == 4)
    pay = idx(lambda a, n: SRAM_BASE + 0x2000 <= a < SRAM_BASE + 0x2000 + len(payload))
    check("rearm trace: MAILBOX cleared with an 8-byte write", len(mb_clear) == 1,
          1, mb_clear)
    check("rearm trace: EXIT_BLOCK/tohost/fromhost clears present",
          len(exit_clear) == 1 and len(th_clear) == 1 and len(fh_clear) == 1,
          (1, 1, 1), (len(exit_clear), len(th_clear), len(fh_clear)))
    check("rearm trace: VERSION written twice (clear then release)",
          len(ver_all) == 2, 2, ver_all)
    if ver_all and pay and mb_clear and low and high:
        release = ver_all[-1]
        check("rearm trace: revoke precedes payload", max(mb_clear) < min(pay),
              f"< {min(pay)}", max(mb_clear))
        mb_clear_ops = [i for i, (k, a, n) in enumerate(ops)
                        if k == "W" and a == SRAM_BASE + MAILBOX_OFF and n == 8]
        mb_read_ops = [i for i, (k, a, n) in enumerate(ops)
                       if k == "R" and a == SRAM_BASE + MAILBOX_OFF and n == 8]
        pay_ops = [i for i, (k, a, n) in enumerate(ops)
                   if k == "W" and SRAM_BASE + 0x2000 <= a
                   < SRAM_BASE + 0x2000 + len(payload)]
        after = [i for i in mb_read_ops if i > max(mb_clear_ops)]
        check("rearm trace: MAILBOX clear read back before payload",
              bool(after) and min(after) < min(pay_ops),
              "read before payload", (mb_clear_ops, mb_read_ops, pay_ops))
        check("rearm trace: payload precedes VERSION=1", max(pay) < release,
              f"< {release}", max(pay))
        check("rearm trace: VERSION precedes MAILBOX low", release < low[0],
              f"< {low[0]}", release)
        check("rearm trace: MAILBOX low precedes high", low[0] < high[0],
              f"< {high[0]}", low[0])
        check("rearm trace: MAILBOX high is the final write",
              high[0] == len(writes) - 1, len(writes) - 1, high[0])
    if err:
        print(f"  [info] stderr: {err.decode('utf-8', 'replace').strip()}")
    image.close()

    # Contrast: the same command without --rearm never clears MAILBOX with an
    # 8-byte write (the flag is what inserts the revoke), so a no-op --rearm
    # would fail the checks above.
    img2 = d / "image2.bin"
    image2 = MockImage(img2, big)
    _seed_previous_case(image2)
    trace2 = d / "trace2.txt"
    rc, out, err = run_host_once(
        host, img2,
        extra=[f"--load={nxt}@0x2000", "--exit-after-release",
               f"--trace={trace2}"], timeout=5.0)
    ops2 = _trace_ops(trace2)
    writes2 = [(a, n) for kind, a, n in ops2 if kind == "W"]
    check("no-rearm contrast: no 8-byte MAILBOX clear write",
          not any(a == SRAM_BASE + MAILBOX_OFF and n == 8 for a, n in writes2),
          "none", [(hex(a), n) for a, n in writes2
                   if a == SRAM_BASE + MAILBOX_OFF])
    image2.close()

    # Pure revoke: --rearm alone clears the previous case and never re-releases.
    img3 = d / "image3.bin"
    image3 = MockImage(img3, big)
    _seed_previous_case(image3)
    rc, out, err = run_host_once(host, img3, extra=["--rearm"], timeout=5.0)
    check("pure revoke rc", rc == 0, 0, rc)
    check("pure revoke leaves VERSION/MAILBOX clear",
          image3.get64(VERSION_OFF) == 0 and image3.get64(MAILBOX_OFF) == 0,
          (0, 0), (image3.get64(VERSION_OFF), image3.get64(MAILBOX_OFF)))
    check("pure revoke cleared EXIT_BLOCK",
          image3.get64(EXIT_BLOCK_OFF) == 0, 0, image3.get64(EXIT_BLOCK_OFF))
    image3.close()


def case_exit_block_missing(host: Path, work: Path, big: bool) -> None:
    # a direct sys_semihost_exit bypasses the crt0 `_exit`
    # override, so EXIT_BLOCK stays 0/0.  The re-arm cleared it, so 0/0 cannot
    # be a stale result: the host accepts the request and commits it.  A
    # non-zero mismatched block must still be rejected (stale/corrupt commit).
    print("[case] SYS_EXIT without EXIT_BLOCK (0/0) -> accepted and committed")
    case = Case(host, work / "no_exit_block", big)
    case.guest.skip_exit_block = True
    case.start()
    case.guest.request(0x18, [ADP_STOPPED_APPLICATION_EXIT, 0])
    rc, out, err = case.finish()
    check("exit without EXIT_BLOCK: host rc == 0", rc == 0, 0, rc)
    check("exit without EXIT_BLOCK: no host error",
          b"before EXIT_BLOCK was written" not in err, True,
          err.decode("utf-8", "replace").strip())
    check("exit without EXIT_BLOCK: block committed",
          case.image.get64(EXIT_BLOCK_OFF) == ADP_STOPPED_APPLICATION_EXIT
          and case.image.get64(EXIT_BLOCK_OFF + 8) == 0,
          ADP_STOPPED_APPLICATION_EXIT,
          case.image.get64(EXIT_BLOCK_OFF))
    case.disconnect()

    print("[case] stale non-zero EXIT_BLOCK mismatch -> still rejected (FAIL)")
    case = Case(host, work / "stale_exit_block", big)
    case.guest.skip_exit_block = True
    case.start()
    case.image.put64(EXIT_BLOCK_OFF, 0xDEAD)
    case.image.put64(EXIT_BLOCK_OFF + 8, 0xBEEF)
    case.guest.request(0x18, [ADP_STOPPED_APPLICATION_EXIT, 0])
    rc, out, err = case.finish()
    check("stale EXIT_BLOCK: host rc != 0", rc != 0, "!= 0", rc)
    check("stale EXIT_BLOCK: explicit host error",
          b"before EXIT_BLOCK was written" in err, True,
          err.decode("utf-8", "replace").strip())
    case.disconnect()


def case_settle_probe(host: Path, work: Path, big: bool) -> None:
    print("[case] --settle-probe: measured poll read, no fixed sleep")
    d = work / "settle"
    d.mkdir(parents=True, exist_ok=True)
    path = d / "image.bin"
    image = MockImage(path, big)
    image.put64(VERSION_OFF, 0x1122334455667788)
    before = image.read(0, SRAM_SIZE)
    rc, out, err = run_host_once(host, path, extra=["--settle-probe=0x0@8"],
                                 timeout=5.0)
    lines = [ln for ln in out.decode().splitlines() if ln.startswith("SETTLE ")]
    check("settle probe rc", rc == 0, 0, rc)
    check("settle probe printed one SETTLE line", len(lines) == 1, 1, lines)
    if lines:
        parts = lines[0].split()
        check("settle probe reports elapsed ms", len(parts) == 3
              and parts[1].isdigit(), "<ms> <hex>", lines[0])
        check("settle probe read the requested bytes",
              parts[2] == "1122334455667788", "1122334455667788", parts[2])
    check("settle probe leaves the image unchanged", image.read(0, SRAM_SIZE) == before,
          "unchanged", "unchanged" if image.read(0, SRAM_SIZE) == before else "modified")
    rc, out, err = run_host_once(host, path, extra=["--settle-probe=0x40000@8"],
                                 timeout=5.0)
    check("settle probe outside SRAM rc == 2", rc == 2, 2, rc)
    check("settle probe outside SRAM names the range",
          b"outside the Tiny SRAM" in err, True,
          err.decode("utf-8", "replace").strip())
    image.close()


def case_settle_probe_actions(host: Path, work: Path, big: bool) -> None:
    print("[case] --settle-probe continues into follow-up actions")
    d = work / "settle-actions"
    d.mkdir(parents=True, exist_ok=True)

    committed = d / "committed.img"
    img = MockImage(committed, big)
    img.put64(VERSION_OFF, 0x1122334455667788)
    img.put64(EXIT_BLOCK_OFF, ADP_STOPPED_APPLICATION_EXIT)
    rc, out, err = run_host_once(host, committed, extra=[
        "--settle-probe=0x0@8", "--wait-exit=0x30@1000"], timeout=5.0)
    lines = out.decode("utf-8", "replace").splitlines()
    settle = [ln for ln in lines if ln.startswith("SETTLE ")]
    exit_lines = [ln for ln in lines if ln.startswith("EXITBLOCK ")]
    check("settle-probe + wait-exit committed rc", rc == 0, 0, rc)
    check("settle-probe + wait-exit ran both actions",
          len(settle) == 1 and len(exit_lines) == 1,
          "1 SETTLE + 1 EXITBLOCK", lines)

    rc, out, err = run_host_once(host, committed, extra=[
        "--settle-probe=0x0@8", "--read=0x0@8"], timeout=5.0)
    lines = out.decode("utf-8", "replace").splitlines()
    settle = [ln for ln in lines if ln.startswith("SETTLE ")]
    reads = [ln for ln in lines if ln.startswith("READ ")]
    check("settle-probe + read rc", rc == 0, 0, rc)
    check("settle-probe + read ran both actions",
          len(settle) == 1 and len(reads) == 1,
          "1 SETTLE + 1 READ", lines)
    img.close()

    zero = d / "zero.img"
    img = MockImage(zero, big)
    t0 = time.monotonic()
    rc, out, err = run_host_once(host, zero, extra=[
        "--settle-probe=0x0@8", "--wait-exit=0x30@300"], timeout=5.0)
    elapsed_ms = (time.monotonic() - t0) * 1000
    check("settle-probe + wait-exit zero rc == 3", rc == 3, 3, rc)
    check("settle-probe + wait-exit zero waited >= 280 ms",
          elapsed_ms >= 280, ">=280 ms", round(elapsed_ms, 1))
    img.close()

    rc, out, err = run_host_once(host, committed, extra=[
        "--settle-probe=0x0@8", "--wait-exit=0x40000@100"], timeout=5.0)
    check("settle-probe + out-of-range wait-exit rc == 2", rc == 2, 2, rc)
    check("settle-probe + out-of-range wait-exit names the range",
          b"outside the Tiny SRAM" in err, True,
          err.decode("utf-8", "replace").strip())

    rearm_img = d / "rearm.img"
    img = MockImage(rearm_img, big)
    img.put64(VERSION_OFF, 1)
    img.put64(MAILBOX_OFF, MAILBOX_MAGIC)
    rc, out, err = run_host_once(host, rearm_img, extra=[
        "--settle-probe=0x0@8", "--rearm"], timeout=5.0)
    check("settle-probe + rearm rc", rc == 0, 0, rc)
    check("settle-probe + rearm cleared VERSION/MAILBOX",
          img.get64(VERSION_OFF) == 0 and img.get64(MAILBOX_OFF) == 0,
          "0/0", (img.get64(VERSION_OFF), img.get64(MAILBOX_OFF)))
    check("settle-probe + rearm printed rearm line",
          b"rearm:" in err, True, err.decode("utf-8", "replace").strip())
    img.close()

    semi = d / "semihost.img"
    img = MockImage(semi, big)
    script = d / "input.txt"
    script.write_bytes(b"")
    rc, out, err = run_host_once(host, semi, extra=[
        "--profile=vast", "--mock-base=0xfff00000000", "--mock-size=0x10000",
        "--settle-probe=0x0@8", "--semihost-vast",
        f"--semihost-input={script}", "--semihost-timeout-ms=300"], timeout=5.0)
    check("settle-probe + semihost-vast idle timeout rc == 5", rc == 5, 5, rc)
    check("settle-probe + semihost-vast printed TIMEOUT",
          b"semihost TIMEOUT" in err, True,
          err.decode("utf-8", "replace").strip())
    img.close()


def case_vast_profile(host: Path, work: Path, big: bool) -> None:
    print("[case] Vast profile: hmon/smon windows, boundaries, load window")
    del big
    HMON = 0x0FFF_0000_0000
    SMON = 0x0BFF_0000_0000
    SIZE = 0x1_0000
    d = work / "vast-profile"
    d.mkdir(parents=True, exist_ok=True)

    def img(name: str, base: int) -> MockImage:
        path = d / name
        if path.exists():
            path.unlink()
        path.write_bytes(b"")
        # Create the file at the requested base by opening it normally: the
        # mock transport's `base` is a host-side parameter, the file is flat.
        return MockImage(path, True, SIZE)

    # 1. hmon window is the default `--load` window: payload + VERSION +
    #    MAILBOX land at hmon base, and the VERSION read uses that base.
    image = img("hmon.img", HMON)
    payload = d / "payload.bin"
    payload.write_bytes(bytes(range(64)))
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image.path}",
                            f"--mock-base={HMON:#x}", f"--mock-size={SIZE:#x}",
                            "--profile=vast", f"--load={payload}@0x2000",
                            "--exit-after-release"], timeout=5.0)
    blob = image.read(0, SIZE)
    check("vast load rc", rc == 0, 0, rc)
    check("vast payload at hmon+0x2000", blob[0x2000:0x2040] == bytes(range(64)),
          "64 bytes", blob[0x2000:0x2040].hex()[:32] + "...")
    check("vast VERSION=1 at hmon+0x0000", blob[0:8] == b"\x00" * 7 + b"\x01",
          (b"\x00" * 7 + b"\x01").hex(), blob[0:8].hex())
    check("vast MAILBOX magic at hmon+0x0100",
          blob[0x100:0x108] == bytes.fromhex("dada00000000adad"),
          "dada00000000adad", blob[0x100:0x108].hex())
    image.close()

    # 2. Window-boundary rejection: one byte past hmon -> rc=2, no transfer.
    trace = d / "outside.trace"
    trace.write_bytes(b"")
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image.path}",
                            f"--mock-base={HMON:#x}", f"--mock-size={SIZE:#x}",
                            "--profile=vast", "--read=0x10000@8",
                            f"--trace={trace}"], timeout=5.0)
    check("vast outside hmon rc == 2", rc == 2, 2, rc)
    check("vast outside hmon names the profile",
          b"vast writable window" in err, True, err.decode("utf-8", "replace").strip())
    check("vast outside hmon made no transfer", trace.stat().st_size == 0, 0,
          trace.stat().st_size)

    # 3. Exact boundary: [0xFFF8, 0x10000) is legal, [0xFFFC, +8) is not.
    trace.write_bytes(b"")
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image.path}",
                            f"--mock-base={HMON:#x}", f"--mock-size={SIZE:#x}",
                            "--profile=vast", "--read=0xfff8@8",
                            f"--trace={trace}"], timeout=5.0)
    check("vast last 8 bytes rc", rc == 0, 0, rc)
    check("vast last 8 bytes read one line",
          out.decode().count("READ ") == 1, 1, out.decode().strip())
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image.path}",
                            f"--mock-base={HMON:#x}", f"--mock-size={SIZE:#x}",
                            "--profile=vast", "--read=0xfffc@8"], timeout=5.0)
    check("vast crossing the end rc == 2", rc == 2, 2, rc)

    # 4. smon is a writable window too; --window selects it explicitly.
    smon = img("smon.img", SMON)
    rc, out, err = run_cmd([str(host), f"--transport=mock:{smon.path}",
                            f"--mock-base={SMON:#x}", f"--mock-size={SIZE:#x}",
                            "--profile=vast", "--window=smon", "--read=0x0@8"],
                           timeout=5.0)
    check("vast smon read rc", rc == 0, 0, rc)
    check("vast smon READ base", f"READ {SMON:#x} 8 ".encode() in out, True,
          out.decode().strip())
    smon.close()

    # 5. A window name the profile does not have is an explicit error.
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image.path}",
                            f"--mock-base={HMON:#x}", f"--mock-size={SIZE:#x}",
                            "--profile=vast", "--window=umon", "--read=0x0@8"],
                           timeout=5.0)
    check("vast unknown window rc == 2", rc == 2, 2, rc)
    check("vast unknown window names it", b"no window 'umon'" in err, True,
          err.decode("utf-8", "replace").strip())

    # 6. --wait-exit: committed EXIT_BLOCK -> one line; zero -> rc=3.
    img = MockImage(d / "wait-exit.img", True, SIZE)
    img.write(0x30, (0x20026).to_bytes(8, "big") + (0).to_bytes(8, "big"))
    rc, out, err = run_cmd([str(host), f"--transport=mock:{img.path}",
                            f"--mock-base={HMON:#x}", f"--mock-size={SIZE:#x}",
                            "--profile=vast", "--wait-exit=0x30@1000"],
                           timeout=10.0)
    lines = [ln for ln in out.decode().splitlines() if ln.startswith("EXITBLOCK ")]
    check("vast wait-exit committed rc", rc == 0, 0, rc)
    check("vast wait-exit line",
          lines == ["EXITBLOCK " + "0000000000020026" + "0000000000000000"],
          "one EXITBLOCK line", lines)
    img.close()
    zero = MockImage(d / "wait-exit-zero.img", True, SIZE)
    t0 = time.monotonic()
    rc, out, err = run_cmd([str(host), f"--transport=mock:{zero.path}",
                            f"--mock-base={HMON:#x}", f"--mock-size={SIZE:#x}",
                            "--profile=vast", "--wait-exit=0x30@300"],
                           timeout=10.0)
    check("vast wait-exit zero rc == 3", rc == 3, 3, rc)
    check("vast wait-exit zero waited >= 300 ms",
          (time.monotonic() - t0) * 1000 >= 280, ">=280 ms",
          round((time.monotonic() - t0) * 1000, 1))
    zero.close()

    # 7. Unknown profile must not silently fall back to Tiny.
    rc, out, err = run_cmd([str(host), f"--transport=mock:{image.path}",
                            "--profile=bogus", "--read=0x0@8"], timeout=5.0)
    check("unknown profile rc == 2", rc == 2, 2, rc)
    check("unknown profile names it", b"unknown profile 'bogus'" in err, True,
          err.decode("utf-8", "replace").strip())


CASES = {
    "rearm": lambda h, w, b: case_rearm(h, w, b),
    "exit-block-missing": lambda h, w, b: case_exit_block_missing(h, w, b),
    "settle-probe": lambda h, w, b: case_settle_probe(h, w, b),
    "settle-probe-actions": lambda h, w, b: case_settle_probe_actions(h, w, b),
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
    "uart-desync": lambda h, w, b: case_uart_desync(h, w, b),
    "vast-profile": lambda h, w, b: case_vast_profile(h, w, b),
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
        built = subprocess.run([str(ROOT / "hdl" / "host" / "build.sh")],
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
                        help="scratch directory (default: /tmp/opencode/dadao-tsi-host)")
    parser.add_argument("--only", default=None,
                        help="comma-separated case ids: " + ",".join(CASES))
    parser.add_argument("--target-endian", choices=("big", "little"),
                        default="big",
                        help="request endianness (little is the injection contrast)")
    args = parser.parse_args()

    host = resolve_host(args)
    big = args.target_endian == "big"
    work = Path(args.work_dir) if args.work_dir else Path(
        f"/tmp/opencode/dadao-tsi-host/check-{os.getpid()}")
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
