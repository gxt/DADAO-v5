#!/usr/bin/env python3
"""Shared plumbing for the `tools/chipyard/{fma,mul}` probes (m21-chipyard-002).

The probes are Kaiwu-Tiny images that write one 8-byte slot per measured value
into a result buffer; the harness prints the buffer through the semihosting
signature stream (`tests/shared/asm/signature.inc`).  This module owns the
mechanical parts: assembler/linker invocation, the simulator run and its
`SYS_EXIT` line, slot decoding, md5, and the pinned-oracle file format.

Nothing here decides semantics: expected values live in the caller
(`ieee_fma.py` from `spec/SimRISC-07`, integer arithmetic from
`spec/SimRISC-04`) and the *pre-change RTL* pins (`*.json`, written only by
`--pin` on a binary built from the pre-change patch set).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LDS = ROOT / "tools/chipyard/fma/probe.lds"
SYS_EXIT_RE = re.compile(
    r"SYS_EXIT\(0x[0-9a-fA-F]+\) reason=0x[0-9a-fA-F]+ "
    r"code=0x([0-9a-fA-F]+) cycle=(\d+) -> host exit status (-?\d+)")


class Fail(Exception):
    pass


def md5(path: pathlib.Path) -> str:
    return hashlib.md5(pathlib.Path(path).read_bytes()).hexdigest()


def run(cmd, timeout=1800, cwd=ROOT):
    p = subprocess.run([str(c) for c in cmd], cwd=str(cwd), capture_output=True,
                       text=True, timeout=timeout)
    if p.returncode != 0:
        raise Fail("command failed rc=%d: %s\n%s\n%s"
                   % (p.returncode, " ".join(str(c) for c in cmd),
                      p.stdout[-2000:], p.stderr[-4000:]))
    return p


def build(src: pathlib.Path, elf: pathlib.Path, llvm: pathlib.Path,
          lds: pathlib.Path = LDS) -> None:
    obj = elf.with_suffix(".o")
    run([llvm / "llvm-mc", "--triple=dadao-unknown-elf", "-filetype=obj",
         src, "-o", obj])
    run([llvm / "ld.lld", "-T", lds, obj, "-o", elf])


def sim_run(sim: pathlib.Path, elf: pathlib.Path, out: pathlib.Path,
            log: pathlib.Path, timeout=1800) -> tuple[int, str]:
    p = subprocess.run(
        [str(sim), "+permissive", "+loadmem=%s" % elf, "+semiout=%s" % out,
         "+max-cycles=8000000", "+permissive-off", "none"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=timeout)
    log.write_text(p.stdout + p.stderr, encoding="utf-8")
    return p.returncode, p.stdout + p.stderr


def exit_code(text: str, name: str) -> tuple[int, int]:
    """(SYS_EXIT code, cycle) of the run; raises when it did not exit cleanly."""
    m = SYS_EXIT_RE.search(text)
    if not m:
        raise Fail("%s: no SYS_EXIT line" % name)
    return int(m.group(1), 16), int(m.group(2))


def slots(blob: bytes, count: int, name: str) -> list[int]:
    if len(blob) != 8 * count:
        raise Fail("%s: signature length %d != 8*%d"
                   % (name, len(blob), 8 * count))
    return [int.from_bytes(blob[i:i + 8], "big") for i in range(0, len(blob), 8)]


def probe(sim, llvm, work, klass, emit, nsig, timeout=1800) -> list[int]:
    """Emit one probe class, run it on `sim`, return its signature slots."""
    work.mkdir(parents=True, exist_ok=True)
    src = work / (klass + ".S")
    elf = work / (klass + ".elf")
    sig = work / (klass + ".sig")
    log = work / (klass + ".log")
    emit(klass, src)
    build(src, elf, llvm)
    rc, text = sim_run(sim, elf, sig, log, timeout)
    code, _ = exit_code(text, klass)
    if rc != 0 or code != 0:
        raise Fail("%s: sim rc=%d SYS_EXIT code=%d (log %s)"
                   % (klass, rc, code, log))
    return slots(sig.read_bytes(), nsig, klass)


TAIL = """
\tset.rb\trb16, EXIT_BLOCK
\tset.rd\trd4, 0x20026
\tst.o\trd4, [rb16, 0]
\tset.rd\trd4, 0
\tst.o\trd4, [rb16, 8]
\tset.zw\trd16, wp0, 0x18
\ttrap\tcfx_hmon, 0x3FF18
\t.dd.t32\t0
\t.section .note.GNU-stack, "", @progbits
"""


def emit_image(path: pathlib.Path, header: list[str], nslots: int,
               body: list[str]) -> None:
    """Write a probe image: header comments, buffer setup, body, exit block."""
    lines = list(header)
    lines += [
        '\t.include "tests/shared/asm/machine-tiny.inc"',
        "\t.equ\tTEST_BUF, RAM_BASE + 0x1000",
        '\t.include "tests/shared/asm/signature.inc"',
        "\t.text",
        "\t.globl\t_start",
        "_start:",
        "\tSIG_BEGIN TEST_BUF, %d" % nslots,
    ]
    lines += body
    lines += ["\tSIG_DUMP TEST_BUF, %d" % nslots]
    path.write_text("\n".join(lines) + TAIL, encoding="utf-8")


def load_oracle(path: pathlib.Path) -> dict:
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def save_oracle(path: pathlib.Path, data: dict) -> None:
    pathlib.Path(path).write_text(
        json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def hexslots(vs) -> list[str]:
    return ["%016x" % v for v in vs]
