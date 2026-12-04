#!/usr/bin/env python3
"""check_semihost_tohost -- m19-fpga-005 unit mock for the board semihosting client.

The guest runtime under test is the real assembly in
`tests/shared/asm/semihost_tohost.inc`, linked into
`tests/unit/host/semihost_tohost_probe.S` with `-defsym DADAO_SEMIHOST_TOHOST=1`.
It runs on the executable reference model (`idl/tools/idl_exec.py`) and talks to
a Python mock host that plays `tools/host/dadao_tsi_host`'s tohost poller.

Covered:
  * command word: device 0xFF / cmd 0 / payload = SRAM_BASE + 0x140, and the
    raw big-endian byte image at +0x110;
  * parameter block layout: word0 = service, word1 = string pointer for
    SYS_WRITE0, block args for SYS_EXIT; return value read from word0;
  * completion: fromhost != 0 ends the poll; the client clears fromhost before
    the next request (single request in flight);
  * guest-side SRAM whitelist: an out-of-SRAM pointer returns -1 and sends no
    request;
  * no response: the client stays in the fromhost poll (no false completion);
  * register preservation: every register the client writes (rd4/rd5/rd6 +
    rb4/rb5/rb6), the return point rb7, the untouched rb18 and SP (rb1) keep
    their caller values; the inputs rd16/rb16 are unchanged and only rd8 (the
    return value) differs -- checked for the whole rd/rb/ra/rf banks.

Exit 0 iff every check passes; 1 otherwise.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "idl" / "tools"))
import idl_exec  # noqa: E402

RAM = 0xFFFF_FF00_0000
TOHOST = RAM + 0x0110
FROMHOST = RAM + 0x0118
PARAM = RAM + 0x0140
DEVICE = 0xFF
CMD = 0
FROMHOST_DONE = (DEVICE << 56) | (CMD << 48) | 1
SYS_WRITE0 = 0x04
SYS_EXIT = 0x18
ADP_EXIT = 0x20026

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


def assemble(mc: Path, ld: Path, src: Path, lds: Path, out: Path, defs) -> bool:
    obj = out.with_suffix(".o")
    rc = subprocess.run([str(mc), "--triple=dadao-unknown-elf", "-filetype=obj",
                         "-defsym", "DADAO_SEMIHOST_TOHOST=1", *defs,
                         str(src), "-o", str(obj)],
                        capture_output=True, text=True)
    if rc.returncode != 0:
        print(rc.stderr)
        return False
    rc = subprocess.run([str(ld), "-z", "max-page-size=0x1000", "-T", str(lds),
                         str(obj), "-o", str(out)], capture_output=True, text=True)
    if rc.returncode != 0:
        print(rc.stderr)
        return False
    return True


def rd64(m, addr: int) -> int:
    return m.mem.read_memory(64, addr)


def wr64(m, addr: int, value: int) -> None:
    m.mem.write_memory(64, addr, value)


def rd_cstr(m, addr: int) -> bytes:
    out = bytearray()
    for off in range(0, 0x1000):
        c = m.mem.read_memory(8, addr + off)
        if c == 0:
            break
        out.append(c)
    return bytes(out)


class MockHost:
    def __init__(self, m, respond: bool = True):
        self.m = m
        self.respond = respond
        self.requests: list[dict] = []
        self.outstanding = False
        self.exited = False
        self.exit_code = None
        self.console = bytearray()

    def poll(self):
        raw = rd64(self.m, TOHOST)
        if raw == 0:
            self.outstanding = False
            return
        if self.outstanding:
            return
        self.outstanding = True
        device = (raw >> 56) & 0xFF
        cmd = (raw >> 48) & 0xFF
        payload = raw & 0x0000_FFFF_FFFF_FFFF
        words = [rd64(self.m, payload + 8 * i) for i in range(8)]
        req = {"raw": raw, "raw_bytes": bytes(self.m.mem.load_bytes(TOHOST, 8)),
               "device": device, "cmd": cmd, "payload": payload,
               "words": words, "fromhost_before": rd64(self.m, FROMHOST)}
        self.requests.append(req)
        if not self.respond:
            return
        service = words[0]
        if service == SYS_WRITE0:
            self.console += rd_cstr(self.m, words[1])
            result = 0
        elif service == 0x03:  # SYS_WRITEC: word1 = character pointer
            self.console.append(self.m.mem.read_memory(8, words[1]))
            result = 0
        elif service == 0x05:  # SYS_WRITE: word1 handle, word2 buf, word3 len
            n = words[3]
            self.console += bytes(self.m.mem.load_bytes(words[2], n))
            result = 0
        elif service == SYS_EXIT:
            self.exit_code = words[2]
            result = 0
            self.exited = True
        else:
            result = -1
        wr64(self.m, payload, result & 0xFFFF_FFFF_FFFF_FFFF)
        wr64(self.m, TOHOST, 0)
        wr64(self.m, FROMHOST, FROMHOST_DONE)

    def step_until_idle(self, limit=20000):
        steps = 0
        while not self.exited and steps < limit:
            if not self.m.step():
                break
            steps += 1
            self.poll()
        return steps


def load_probe(elf: Path):
    m = idl_exec.new_machine("tiny")
    idl_exec.load_elf(m, elf)
    return m


def case_normal(elf: Path) -> None:
    print("[case] SYS_WRITE0 + SYS_EXIT through tohost")
    m = load_probe(elf)
    host = MockHost(m)
    host.step_until_idle()
    check("two requests seen", len(host.requests) == 2, 2, len(host.requests))
    if len(host.requests) < 2:
        return
    w0, ex = host.requests[0], host.requests[1]
    want_cmd = (DEVICE << 56) | CMD << 48 | PARAM
    check("WRITE0 command word", w0["raw"] == want_cmd, hex(want_cmd), hex(w0["raw"]))
    check("WRITE0 device", w0["device"] == DEVICE, DEVICE, w0["device"])
    check("WRITE0 cmd", w0["cmd"] == CMD, CMD, w0["cmd"])
    check("WRITE0 payload", w0["payload"] == PARAM, hex(PARAM), hex(w0["payload"]))
    raw_cmd = w0["raw_bytes"]
    check("command word big-endian bytes", raw_cmd == bytes.fromhex("FF 00 FF FF FF 00 01 40"),
          "ff00ffffff000140", raw_cmd.hex())
    check("WRITE0 word0 = service", w0["words"][0] == SYS_WRITE0, SYS_WRITE0,
          w0["words"][0])
    check("WRITE0 console bytes", bytes(host.console) == b"hello-tohost\n",
          b"hello-tohost\n", bytes(host.console))
    check("SYS_EXIT word0 = service", ex["words"][0] == SYS_EXIT, SYS_EXIT,
          ex["words"][0])
    check("SYS_EXIT reason", ex["words"][1] == ADP_EXIT, ADP_EXIT, ex["words"][1])
    check("SYS_EXIT code", ex["words"][2] == 0x2A, 0x2A, ex["words"][2])
    check("fromhost cleared before next request", ex["fromhost_before"] == 0, 0,
          ex["fromhost_before"])
    check("host observed the probe pass", host.exit_code == 0x2A, 0x2A,
          host.exit_code)


def case_whitelist(elf: Path) -> None:
    print("[case] out-of-SRAM string pointer is rejected guest-side")
    m = load_probe(elf)
    host = MockHost(m)
    host.step_until_idle()
    check("only SYS_EXIT request sent", len(host.requests) == 1, 1,
          len(host.requests))
    if not host.requests:
        return
    req = host.requests[0]
    check("no WRITE0 request", req["words"][0] == SYS_EXIT, SYS_EXIT,
          req["words"][0])
    check("probe saw rd8 == -1", host.exit_code == 0x2B, 0x2B, host.exit_code)


def case_outblock_whitelist(elf: Path) -> None:
    print("[case] output-block services: alignment/end checks + pointer passthrough")
    m = load_probe(elf)
    host = MockHost(m)
    host.step_until_idle()
    outblock = [r for r in host.requests if r["words"][0] in (0x16, 0x30)]
    check("only the aligned in-range output-block request was sent",
          len(outblock) == 1, 1, len(outblock))
    check("total requests = one SYS_ELAPSED + SYS_EXIT",
          len(host.requests) == 2, 2, len(host.requests))
    if outblock:
        req = outblock[0]
        check("SYS_ELAPSED word1 = caller block pointer",
              req["words"][1] == RAM + 0x0300, hex(RAM + 0x0300),
              hex(req["words"][1]))
    check("probe exit code 0x2d", host.exit_code == 0x2D, 0x2D, host.exit_code)


def case_regs(elf: Path) -> None:
    print("[case] registers preserved across a tohost call")
    m = load_probe(elf)
    host = MockHost(m)
    host.step_until_idle()
    check("two requests (WRITE0 + SYS_EXIT)", len(host.requests) == 2, 2,
          len(host.requests))
    check("WRITE0 console bytes", bytes(host.console) == b"hello-tohost\n",
          b"hello-tohost\n", bytes(host.console))
    check("every sentinel preserved (exit 0x2c)", host.exit_code == 0x2C, 0x2C,
          host.exit_code)


def _symtab(nm: Path, elf: Path) -> dict:
    out = subprocess.run([str(nm), str(elf)], capture_output=True, text=True)
    syms = {}
    for line in out.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3:
            try:
                syms[parts[2]] = int(parts[0], 16)
            except ValueError:
                pass
    return syms


def case_regs_full(elf: Path, nm: Path) -> None:
    """Whole rd0:rd63 / rb0:rb63 (and ra/rf) equality across the call."""
    print("[case] full rd/rb banks unchanged across a tohost call")
    syms = _symtab(nm, elf)
    call, ret = syms.get("regs_call"), syms.get("regs_ret")
    check("regs_call/regs_ret symbols present", call is not None and ret is not None,
          "present", (call, ret))
    if call is None or ret is None:
        return
    m = load_probe(elf)
    host = MockHost(m)
    before = after = None
    steps = 0
    while not host.exited and steps < 200000:
        if m.ip == call and before is None:
            before = {b: list(m.banks[b]) for b in ("rd", "rb", "ra", "rf")}
        if m.ip == ret and before is not None and after is None:
            after = {b: list(m.banks[b]) for b in ("rd", "rb", "ra", "rf")}
        if not m.step():
            break
        steps += 1
        host.poll()
    check("snapshot taken before and after the call",
          before is not None and after is not None, "both", (before is not None, after is not None))
    if before is None or after is None:
        return
    diffs = []
    for bank in ("rd", "rb", "ra", "rf"):
        for i, (a, b) in enumerate(zip(before[bank], after[bank])):
            if a != b and not (bank == "rd" and i == 8):
                diffs.append(f"{bank}{i}:{a:#x}->{b:#x}")
    check("only rd8 may differ", not diffs, "no diffs", diffs[:6])
    check("rd8 = SYS_WRITE0 return value", after["rd"][8] == 0, 0, after["rd"][8])


def case_no_response(elf: Path) -> None:
    print("[case] no fromhost response: client must keep polling")
    m = load_probe(elf)
    host = MockHost(m, respond=False)
    steps = 0
    while steps < 4000:
        if not m.step():
            break
        steps += 1
        host.poll()
    check("request emitted once", len(host.requests) == 1, 1, len(host.requests))
    if host.requests:
        req = host.requests[0]
        check("no-response request is WRITE0", req["words"][0] == SYS_WRITE0,
              SYS_WRITE0, req["words"][0])
    check("tohost still outstanding", rd64(m, TOHOST) != 0, "!= 0", rd64(m, TOHOST))
    check("fromhost still clear", rd64(m, FROMHOST) == 0, 0, rd64(m, FROMHOST))
    check("guest did not halt", not m.halted, False, m.halted)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llvm-mc", required=True)
    ap.add_argument("--ld", required=True)
    ap.add_argument("--work", required=True)
    args = ap.parse_args()
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    lds = REPO / "tests/unit/host/semihost_tohost_probe.lds"
    src = REPO / "tests/unit/host/semihost_tohost_probe.S"
    normal = work / "probe_normal.elf"
    bad = work / "probe_bad.elf"
    regs = work / "probe_regs.elf"
    outblock = work / "probe_outblock.elf"
    if not assemble(Path(args.llvm_mc), Path(args.ld), src, lds, normal, ()):
        return 2
    if not assemble(Path(args.llvm_mc), Path(args.ld), src, lds, bad,
                    ("-defsym", "PROBE_BAD=1")):
        return 2
    if not assemble(Path(args.llvm_mc), Path(args.ld), src, lds, regs,
                    ("-defsym", "PROBE_REGS=1")):
        return 2
    if not assemble(Path(args.llvm_mc), Path(args.ld), src, lds, outblock,
                    ("-defsym", "PROBE_OUTBLOCK=1",
                     "-defsym", "DADAO_SEMIHOST_OUTPUT_BLOCK=1")):
        return 2
    case_normal(normal)
    case_whitelist(bad)
    case_no_response(normal)
    case_outblock_whitelist(outblock)
    case_regs(regs)
    case_regs_full(regs, Path(args.llvm_mc).with_name("llvm-nm"))
    print(f"check_semihost_tohost: {CHECKS - FAILS}/{CHECKS} checks passed")
    return 0 if FAILS == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
