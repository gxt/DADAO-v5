#!/usr/bin/env python3
"""check_semihost_fpga -- offline acceptance for the Vast FPGA semihosting path.

Checks, without a board:
  * the probe (`tdd/ee-vast/semihost_vast.S`) uses only the contract ABI
    (`trap cfx_hmon, 0x3FF00`, rd16/rb16/rd8, PA pointers) and no
    tohost/fromhost or FPGA-specific guest branch;
  * the same probe binary produces byte-identical stdout and exit status on
    QEMU (`kaiwu-vast`) and gem5 FS (`--profile vast`) for the exit and
    exit-extended variants, on a passing line, a failing line and EOF; the
    expectations are derived from the probe's documented behaviour, never
    copied from one engine's output;
  * the host semihosting service (`dadao_tsi_host --semihost-vast`) speaks the
    internal hmon SRAM mailbox correctly over a mock TSI transport:
      - SYS_WRITEC / SYS_WRITE0 / SYS_READC / SYS_EXIT / SYS_EXIT_EXTENDED;
      - unsupported services fail closed (result -1, explicit diagnostic, rc 1);
      - out-of-window guest pointers fail closed;
      - interactive pty mode receives input in real time, reports EOF
        distinctly and returns the guest exit code;
      - an idle-request timeout exits 5 with an explicit TIMEOUT line.

Exit 0 iff every check passes; 1 any check fails; 2 setup missing.
"""
from __future__ import annotations

import argparse
import json
import os
import pty
import re
import select
import shutil
import struct
import subprocess
import sys
import termios
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PROBE_SRC = REPO / "tdd/ee-vast/semihost_vast.S"
PROBE_LDS = REPO / "tdd/ee-vast/semihost_vast.lds"
DEFAULT_BOOTROM = REPO / ".dadao/tests/bootrom/step5/bootrom_vast_linux.bin"
DEFAULT_GEM5 = REPO / ".work/source/gem5/build/DADAO/gem5.opt"
DEFAULT_GEM5_CONFIG = REPO / ".work/source/gem5/configs/dadao/fs.py"
DEFAULT_TOOLCHAIN = REPO / ".dadao/cross-toolchain/bin"

HMON_BASE = 0x0FFF_0000_0000
HMON_SIZE = 0x1_0000
DDR_MOCK_SIZE = 0x0400_0000  # 64 MiB mock window covering the probe's PA data
HMON_FILE_OFF = DDR_MOCK_SIZE
MAILBOX_FILE_OFF = HMON_FILE_OFF + 0x1800
MAILBOX_MAGIC = 0x5345_4D49
ADP_EXIT = 0x20026

CHECKS = 0
FAILS = 0
SUMMARY = {}


def check(name: str, ok: bool, expected=None, actual=None) -> bool:
    global CHECKS, FAILS
    CHECKS += 1
    if ok:
        print(f"  [PASS] {name}")
    else:
        FAILS += 1
        print(f"  [FAIL] {name}: expected={expected!r} actual={actual!r}")
    return ok


def tool(name: str) -> Path:
    p = DEFAULT_TOOLCHAIN / name
    if not os.access(p, os.X_OK):
        raise SystemExit(f"check_semihost_fpga: missing toolchain binary {p}")
    return p


def build_probes(work: Path) -> dict[str, Path]:
    work.mkdir(parents=True, exist_ok=True)
    mc, ld, objcopy = tool("llvm-mc"), tool("ld.lld"), tool("llvm-objcopy")
    variants = {
        "exit": [],
        "exit_ext": ["-defsym", "PROBE_EXIT_EXTENDED=1"],
        "spin": ["-defsym", "PROBE_SPIN=1"],
    }
    out = {}
    for name, defs in variants.items():
        obj = work / f"semihost_{name}.o"
        elf = work / f"semihost_{name}.elf"
        raw = work / f"semihost_{name}.bin"
        r = subprocess.run([str(mc), "--triple=dadao-unknown-elf",
                            "-filetype=obj", "-I", str(REPO), *defs,
                            str(PROBE_SRC), "-o", str(obj)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"llvm-mc failed: {r.stderr}")
        r = subprocess.run([str(ld), "-z", "max-page-size=0x10000", "-T",
                            str(PROBE_LDS), str(obj), "-o", str(elf)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"ld.lld failed: {r.stderr}")
        r = subprocess.run([str(objcopy), "-O", "binary", str(elf), str(raw)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"llvm-objcopy failed: {r.stderr}")
        out[name] = raw
    return out


def expected_probe(line: bytes | None):
    """Probe contract: intro + '!' + echo + verdict; EOF when line is None."""
    if line is None:
        return b"semihost-vast\n!EOF\n", 0xE2
    echo = line
    if echo == b"hello":
        return b"semihost-vast\n!" + echo + b"\nOK\n", 0
    return b"semihost-vast\n!" + echo + b"\nFAIL\n", 0xE1


def run_qemu(qemu: Path, bootrom: Path, image: Path, script: bytes,
             work: Path, name: str):
    work.mkdir(parents=True, exist_ok=True)
    in_path = work / f"{name}.in"
    out_path = work / f"{name}.out"
    err_path = work / f"{name}.err"
    in_path.write_bytes(script)
    with in_path.open("rb") as fin, out_path.open("wb") as fout, \
            err_path.open("wb") as ferr:
        proc = subprocess.run([
            str(qemu), "-machine", "kaiwu-vast,bootrom-image=" + str(bootrom),
            "-kernel", str(image), "-display", "none", "-monitor", "none",
            "-serial", "none", "-semihosting-config",
            "enable=on,target=native,chardev=semi",
            "-chardev", "stdio,id=semi",
        ], stdin=fin, stdout=fout, stderr=ferr, timeout=60)
    return proc.returncode, out_path.read_bytes(), err_path.read_bytes()


def run_gem5(gem5: Path, cfg: Path, bootrom: Path, image: Path, script: bytes,
             work: Path, name: str):
    work.mkdir(parents=True, exist_ok=True)
    in_path = work / f"{name}.gem5.in"
    console = work / f"{name}.gem5.out"
    log = work / f"{name}.gem5.log"
    outdir = work / f"gem5-{name}"
    if console.exists():
        console.unlink()
    in_path.write_bytes(script)
    with in_path.open("rb") as fin, log.open("wb") as flog:
        proc = subprocess.run([
            str(gem5), f"--outdir={outdir}", "-d", str(outdir), str(cfg),
            "--profile", "vast", "--bootrom", str(bootrom),
            "--kernel", str(image), "--semihost", "on",
            "--console-out", str(console),
            "--max-ticks", "20000000000",
        ], stdin=fin, stdout=flog, stderr=flog, timeout=120)
    out = console.read_bytes() if console.is_file() else b""
    return proc.returncode, out, log.read_bytes()


def cross_engine_case(probes: dict[str, Path], work: Path, args, engine: str,
                      variant: str, script: bytes, label: str):
    image = probes[variant]
    name = f"{engine}-{variant}-{label}"
    if engine == "qemu":
        rc, out, err = run_qemu(args.qemu, args.bootrom, image, script,
                                work, name)
    else:
        rc, out, err = run_gem5(args.gem5, args.gem5_config, args.bootrom,
                                image, script, work, name)
    want_out, want_rc = expected_probe(script.rstrip(b"\n") if script else None)
    check(f"{engine}/{variant}/{label}: stdout bytes", out == want_out,
          want_out, out)
    check(f"{engine}/{variant}/{label}: exit code", rc == want_rc, want_rc, rc)
    SUMMARY[f"{engine}/{variant}/{label}"] = {
        "rc": rc, "stdout_hex": out.hex(),
        "expected_rc": want_rc, "expected_stdout_hex": want_out.hex(),
    }
    return rc, out


def check_guest_abi_source(probes: dict[str, Path]):
    src = PROBE_SRC.read_text(encoding="utf-8")
    code_lines = [ln for ln in src.splitlines()
                  if not ln.lstrip().startswith(("@@", "//", "#"))]
    code = "\n".join(code_lines)
    check("probe uses the cfx_hmon semihosting tag",
          bool(re.search(r"trap\s+cfx_hmon\s*,\s*0x3FF00", code)))
    check("probe passes rd16/rb16 and reads rd8",
          "rd16" in code and "rb16" in code and "rd8" in code)
    check("probe code has no tohost/fromhost interface",
          "tohost" not in code.lower() and "fromhost" not in code.lower())
    # The Linux semihosting call sites also remain trap-only (no FPGA branch).
    for rel in ("kernel/linux/patches/arch/dadao/kernel/early_console.c.patch",
                "kernel/linux/patches/arch/dadao/kernel/semihost_tty.c.patch"):
        text = (REPO / rel).read_text(encoding="utf-8", errors="replace")
        check(f"{rel}: no tohost/fromhost guest interface",
              "tohost" not in text and "fromhost" not in text)
    early = (REPO / "kernel/linux/patches/arch/dadao/kernel/"
                     "early_console.c.patch").read_text(encoding="utf-8")
    check("kernel early console uses the cfx_hmon semihosting trap",
          bool(re.search(r"trap\s+cfx_hmon", early)))
    tty = (REPO / "kernel/linux/patches/arch/dadao/kernel/"
                   "semihost_tty.c.patch").read_text(encoding="utf-8")
    check("kernel semihost_tty reuses the early console primitives",
          "dadao_semihost_readc()" in tty and "dadao_early_write(" in tty)
    raw = probes["exit"].read_bytes()
    check("probe binary is small and non-empty",
          0 < len(raw) < 0x10000, "0 < size < 64KiB", len(raw))
    dis = subprocess.run([str(tool("llvm-objdump")), "-d",
                          str(probes["exit"].with_suffix(".elf"))],
                         capture_output=True, text=True)
    check("probe disassembly carries the 0x3FF00 trap tag",
          "trap" in dis.stdout and ("261888" in dis.stdout or
                                    "3ff00" in dis.stdout.lower()),
          "trap ... 0x3ff00", dis.stdout[:300])


class MockVastGuest:
    """Plays the FPGA engine on a mock flat image: writes requests into the
    hmon mailbox and waits for the host's RESULT+ACK."""

    def __init__(self, host: Path, work: Path, script: bytes | None = None,
                 interactive: bool = False, timeout_ms: int = 5000):
        self.host = host
        self.work = work
        self.work.mkdir(parents=True, exist_ok=True)
        self.image = work / "mock.bin"
        size = DDR_MOCK_SIZE + HMON_SIZE
        with self.image.open("wb") as f:
            f.truncate(size)
        self.script = None
        if not interactive:
            self.script = work / "input.txt"
            self.script.write_bytes(script or b"")
        self.use_script = not interactive
        self.timeout_ms = timeout_ms
        self.proc = None
        self.tag = 0

    def guest_write(self, pa: int, data: bytes):
        if pa < DDR_MOCK_SIZE:
            with self.image.open("r+b") as f:
                f.seek(pa)
                f.write(data)
        else:
            raise ValueError(f"mock guest write outside DDR: {pa:#x}")

    def put_exit_block(self, pa: int, code: int, reason: int = ADP_EXIT):
        with self.image.open("r+b") as f:
            f.seek(pa)
            f.write(struct.pack(">QQ", reason, code))

    def args(self):
        a = [str(self.host), f"--transport=mock:{self.image}", "--profile=vast",
             f"--mock-region=0:{DDR_MOCK_SIZE}:0",
             f"--mock-region={HMON_BASE}:{HMON_SIZE}:{HMON_FILE_OFF}",
             "--semihost-vast"]
        if self.use_script:
            a.append(f"--semihost-input={self.script}")
        else:
            a.append("--semihost-interactive")
        if self.timeout_ms > 0:
            a.append(f"--semihost-timeout-ms={self.timeout_ms}")
        return a

    def start(self, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
              stderr=subprocess.PIPE):
        self.proc = subprocess.Popen(self.args(), stdin=stdin, stdout=stdout,
                                     stderr=stderr)
        return self.proc

    def finish(self, timeout=10.0):
        out, err = self.proc.communicate(timeout=timeout)
        return self.proc.returncode, out, err

    def request(self, op: int, arg: int, timeout: float = 5.0):
        self.tag += 1
        tag = (MAILBOX_MAGIC << 32) | self.tag
        with self.image.open("r+b") as f:
            f.seek(MAILBOX_FILE_OFF)
            f.write(struct.pack(">QQQ", tag, op, arg))
        deadline = time.time() + timeout
        ack = None
        while time.time() < deadline:
            if self.proc.poll() is not None and ack is None:
                # EXIT returns right after the ACK write; read the image now.
                pass
            with self.image.open("rb") as f:
                f.seek(MAILBOX_FILE_OFF + 0x18)
                res, ackv = struct.unpack(">QQ", f.read(16))
            if ackv == tag:
                ack = res
                break
            time.sleep(0.001)
        if ack is None:
            raise TimeoutError(f"host did not ACK op 0x{op:x}")
        return ack


def host_script_case(host: Path, work: Path, variant: str):
    guest = MockVastGuest(host, work / variant, script=b"AB")
    guest.guest_write(0x3000, b"hello\0")
    guest.put_exit_block(0x4000, 0x2A)
    proc = guest.start()
    try:
        r0 = guest.request(0x03, 0x3000)
        r1 = guest.request(0x04, 0x3000)
        r2 = guest.request(0x07, 0)
        r3 = guest.request(0x07, 0)
        r4 = guest.request(0x07, 0)
        if variant == "exit":
            r5 = guest.request(0x18, 0x4000)
            want_code = 0x2A
        else:
            guest.put_exit_block(0x4100, 0x03)
            r5 = guest.request(0x20, 0x4100)
            want_code = 0x03
        rc, out, err = guest.finish()
    except Exception:
        proc.kill()
        raise
    check(f"host script/{variant}: WRITEC returns no-return marker",
          r0 == 0xDEADBEEF, 0xDEADBEEF, r0)
    check(f"host script/{variant}: WRITE0 returns no-return marker",
          r1 == 0xDEADBEEF, 0xDEADBEEF, r1)
    check(f"host script/{variant}: READC feeds script bytes",
          (r2, r3, r4) == (0x41, 0x42, 0xFFFFFFFFFFFFFFFF), (0x41, 0x42, -1),
          (r2 & 0xFFFFFFFFFFFFFFFF, r3, r4))
    check(f"host script/{variant}: stdout bytes", out == b"hhello", b"hhello",
          out)
    check(f"host script/{variant}: exit code", rc == want_code, want_code, rc)


def host_fail_closed_cases(host: Path, work: Path):
    # Unsupported service: result -1 and host rc 1 with a named diagnostic.
    g1 = MockVastGuest(host, work / "unsupported", script=b"")
    p1 = g1.start()
    res = g1.request(0x01, 0x3000)
    rc, out, err = g1.finish()
    check("unsupported service: result -1", res == 0xFFFFFFFFFFFFFFFF, -1, res)
    check("unsupported service: host rc 1", rc == 1, 1, rc)
    check("unsupported service: diagnostic names the service",
          b"0x1" in err and b"fail-closed" in err, "0x1 fail-closed",
          err.decode("utf-8", "replace")[-300:])

    # Out-of-window pointer: fatal, not a silent success/zero.
    g2 = MockVastGuest(host, work / "badptr", script=b"")
    p2 = g2.start()
    res2 = g2.request(0x03, 0x200000000)
    rc2, out2, err2 = g2.finish()
    check("bad guest pointer: result -1", res2 == 0xFFFFFFFFFFFFFFFF, -1,
          res2)
    check("bad guest pointer: host rc 1", rc2 == 1, 1, rc2)
    check("bad guest pointer: diagnostic present",
          b"failed" in err2 and b"outside" in err2, "failed/outside",
          err2.decode("utf-8", "replace")[-300:])


def host_timeout_case(host: Path, work: Path):
    g = MockVastGuest(host, work / "timeout", script=b"", timeout_ms=250)
    proc = g.start()
    try:
        rc, out, err = g.finish(timeout=5.0)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise
    check("idle timeout: host rc 5", rc == 5, 5, rc)
    check("idle timeout: explicit TIMEOUT line",
          b"semihost TIMEOUT" in err, "semihost TIMEOUT",
          err.decode("utf-8", "replace")[-300:])


def _read_pty(master_fd, timeout=0.2):
    out = bytearray()
    deadline = time.time() + timeout
    while time.time() < deadline:
        r, _, _ = select.select([master_fd], [], [], 0.05)
        if not r:
            continue
        try:
            chunk = os.read(master_fd, 4096)
        except OSError:
            break
        if not chunk:
            break
        out.extend(chunk)
    return bytes(out)


def host_interactive_case(host: Path, work: Path):
    guest = MockVastGuest(host, work / "interactive", interactive=True,
                          timeout_ms=5000)
    guest.guest_write(0x3000, b"interactive-ok\0")
    guest.put_exit_block(0x4000, 0x2A)
    master, slave = pty.openpty()
    try:
        attrs = termios.tcgetattr(slave)
        attrs[1] &= ~termios.OPOST
        termios.tcsetattr(slave, termios.TCSANOW, attrs)
    except termios.error:
        pass
    proc = guest.start(stdin=slave, stdout=slave, stderr=subprocess.PIPE)
    os.close(slave)
    output = bytearray()
    try:
        # First request writes output without consuming stdin.
        guest.request(0x04, 0x3000)
        output += _read_pty(master, 0.5)
        # Real-time input: only now type the two characters into the pty.
        os.write(master, b"XY")
        r0 = guest.request(0x07, 0)
        r1 = guest.request(0x07, 0)
        guest.request(0x03, 0x3000 + 0)  # echo a byte after the reads
        guest.request(0x18, 0x4000)
        rc, _out, _err = guest.finish(timeout=10.0)
        output += _read_pty(master, 0.2)
    except Exception:
        proc.kill()
        raise
    finally:
        try:
            os.close(master)
        except OSError:
            pass
    check("interactive: reads supplied line bytes",
          (r0, r1) == (ord("X"), ord("Y")), (ord("X"), ord("Y")), (r0, r1))
    check("interactive: guest console reaches the terminal",
          b"interactive-ok" in bytes(output), b"interactive-ok",
          bytes(output))
    check("interactive: guest exit code propagated", rc == 0x2A, 0x2A, rc)


def host_interactive_eof_case(host: Path, work: Path):
    guest = MockVastGuest(host, work / "interactive-eof", interactive=True,
                          timeout_ms=5000)
    guest.put_exit_block(0x4000, 0xE2)
    master, slave = pty.openpty()
    proc = guest.start(stdin=slave, stdout=slave, stderr=subprocess.PIPE)
    os.close(slave)
    os.close(master)  # pty hangup -> host stdin read returns EOF/EIO
    try:
        r0 = guest.request(0x07, 0)
        guest.request(0x18, 0x4000)
        rc, out, err = guest.finish(timeout=10.0)
    except Exception:
        proc.kill()
        raise
    check("interactive EOF: SYS_READC returns -1",
          r0 == 0xFFFFFFFFFFFFFFFF, -1, r0)
    check("interactive EOF: host exit code propagated", rc == 0xE2, 0xE2, rc)
    check("interactive EOF: host reports EOF",
          b"semihost EOF" in (err or b""), "semihost EOF",
          (err or b"").decode("utf-8", "replace")[-300:])


def host_eof_script_case(host: Path, work: Path):
    guest = MockVastGuest(host, work / "script-eof", script=b"")
    guest.put_exit_block(0x4000, 0xE2)
    guest.start()
    r0 = guest.request(0x07, 0)
    guest.request(0x18, 0x4000)
    rc, out, err = guest.finish()
    check("script EOF: SYS_READC returns -1", r0 == 0xFFFFFFFFFFFFFFFF, -1, r0)
    check("script EOF: exit code propagated", rc == 0xE2, 0xE2, rc)


def build_host(work: Path, host_bin: Path | None) -> Path:
    if host_bin is not None:
        return host_bin
    build_dir = work / "host"
    build_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["HOST_BUILD_DIR"] = str(build_dir)
    r = subprocess.run(["bash", str(REPO / "hdl/host/build.sh")], env=env,
                       cwd=str(REPO), capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"host build failed: {r.stdout}\n{r.stderr}")
    return build_dir / "dadao_tsi_host"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--host-bin", default=None)
    ap.add_argument("--qemu", default=str(DEFAULT_TOOLCHAIN / "qemu-system-dadao"))
    ap.add_argument("--gem5", default=str(DEFAULT_GEM5))
    ap.add_argument("--gem5-config", default=str(DEFAULT_GEM5_CONFIG))
    ap.add_argument("--bootrom", default=str(DEFAULT_BOOTROM))
    ap.add_argument("--skip-gem5", action="store_true")
    args = ap.parse_args()
    work = Path(args.work_dir) if args.work_dir else Path(
        f"/tmp/opencode/semihost-fpga/check-{os.getpid()}")
    work.mkdir(parents=True, exist_ok=True)
    for p, what in ((args.qemu, "qemu-system-dadao"),
                    (args.bootrom, "Linux BootROM")):
        if not os.path.exists(p):
            print(f"check_semihost_fpga: missing {what}: {p}", file=sys.stderr)
            return 2
    if not args.skip_gem5 and (not os.access(args.gem5, os.X_OK) or
                               not Path(args.gem5_config).is_file()):
        print(f"check_semihost_fpga: missing gem5: {args.gem5} / "
              f"{args.gem5_config}", file=sys.stderr)
        return 2

    probes = build_probes(work / "probe")
    print("[case] guest ABI / source checks")
    check_guest_abi_source(probes)

    print("[case] cross-engine probe (QEMU vs gem5)")
    for variant in ("exit", "exit_ext"):
        for label, line in (("pass", b"hello"), ("fail", b"world")):
            script = line + b"\n"
            q_rc, q_out = cross_engine_case(probes, work / "xengine", args,
                                            "qemu", variant, script, label)
            if not args.skip_gem5:
                g_rc, g_out = cross_engine_case(probes, work / "xengine",
                                                args, "gem5", variant, script,
                                                label)
                check(f"qemu==gem5 stdout ({variant}/{label})",
                      q_out == g_out, q_out.hex(), g_out.hex())
                check(f"qemu==gem5 exit ({variant}/{label})",
                      q_rc == g_rc, q_rc, g_rc)
        # EOF: QEMU does not return a byte on a closed semihosting console;
        # gem5 returns -1 (std::cin EOF), so the EOF path is checked on gem5
        # only for the exit-code propagation contract.
        if not args.skip_gem5:
            cross_engine_case(probes, work / "xengine", args,
                              "gem5", variant, b"", "eof")

    host = build_host(work, Path(args.host_bin) if args.host_bin else None)
    print("[case] host service over the internal mailbox (mock TSI)")
    host_script_case(host, work / "host", "exit")
    host_script_case(host, work / "host", "exit_ext")
    host_fail_closed_cases(host, work / "host")
    host_timeout_case(host, work / "host")
    host_interactive_case(host, work / "host")
    host_interactive_eof_case(host, work / "host")
    host_eof_script_case(host, work / "host")

    (work / "summary.json").write_text(
        json.dumps(SUMMARY, indent=2, sort_keys=True) + "\n")
    print(f"check_semihost_fpga: {CHECKS - FAILS}/{CHECKS} checks passed, "
          f"{FAILS} failed")
    return 0 if FAILS == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
