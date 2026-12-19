#!/usr/bin/env python3
"""Cross-engine prctl semantics probe.

``prctl_probe.c`` asserts the prctl(2) subset gem5 SE models (dumpable
values, parent-death signal, child-subreaper) and prints one line per
assertion.  This driver builds the probe, runs it on:

    host     cc + the host kernel -- the oracle (this really is Linux)
    gem5-se  gem5 SE
    qemu     qemu-user

and requires every engine to reproduce the *host*'s assertion lines in order
and to end with ``SUMMARY fails=0``.  The probe receives its own executable
path so the execve(2) check runs the same image on every engine: dumpable is
reset to 1, while pdeathsig and child-subreaper are preserved.

Exit status: 0 only when every check passes; 2 on a setup error.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")))
sys.path.insert(0, str(REPO_ROOT / "sdd" / "flow"))
import paths as _paths  # noqa: E402

PROBE = Path(__file__).resolve().parent / "prctl_probe.c"

DEFAULT_WORK_DIR = str(_paths.test_artifacts_dir() / "se-prctl")
DEFAULT_MUSL = ".work/source/musl"
DEFAULT_GEM5 = ".work/source/gem5/build/DADAO/gem5.opt"
DEFAULT_SE = ".work/source/gem5/configs/dadao/se.py"
DEFAULT_CLANG = ".dadao/cross-toolchain/bin/clang"
DEFAULT_LDL = ".dadao/cross-toolchain/bin/ld.lld"
DEFAULT_QEMU = ".dadao/cross-toolchain/bin/qemu-dadao"
BUILTINS = (
    ".dadao/cross-toolchain/lib/clang/23/lib/"
    "dadao-unknown-unknown-elf/libclang_rt.builtins.a",
    ".dadao/cross-toolchain/lib/clang/23/lib/"
    "dadao-unknown-unknown-linux/libclang_rt.builtins.a",
)

ASSERTION_RE = re.compile(r"^(PASS|FAIL|SKIP) (\S+) ")
SUMMARY_RE = re.compile(r"^SUMMARY fails=(\d+)$", re.MULTILINE)
# Every report() call site outside the execve(2) and clone(CLONE_VM) modes is
# exercised once by one `check` run (main image + fork child + thread).  Those
# two modes are counted through their own reference runs instead.
CALL_RE = re.compile(r'\breport(?:_rc|_int)?\("(?!exec|clonevm)', re.MULTILINE)

failures = 0
checks = 0
floor = 0


class SetupError(RuntimeError):
    pass


def check(name: str, expected, actual) -> None:
    global failures, checks
    checks += 1
    ok = expected == actual
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: "
          f"expected={expected} actual={actual}")
    if not ok:
        failures += 1


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else REPO_ROOT / p


def run(cmd: list[str], cwd: Path | None, out: Path, err: Path,
        timeout: int) -> int:
    """Run cmd; return its own exit code (None on timeout -> -1)."""
    with out.open("wb") as stdout, err.open("wb") as stderr:
        try:
            proc = subprocess.run(cmd, cwd=cwd, stdout=stdout, stderr=stderr,
                                  timeout=timeout)
        except subprocess.TimeoutExpired:
            return -1
    return proc.returncode


def shared(out: Path) -> list[str]:
    """The assertion lines of one run, in order."""
    if not out.exists():
        return []
    lines = []
    for line in out.read_text(errors="replace").splitlines():
        if ASSERTION_RE.match(line):
            lines.append(line)
    return lines


def evaluate(engine: str, rc: int, out: Path,
             ref: list[str] | None = None,
             floor_check: bool = True) -> None:
    check(f"{engine}-rc", 0, rc)
    text = out.read_text(errors="replace") if out.exists() else ""
    summary = SUMMARY_RE.search(text)
    check(f"{engine}-summary-present", True, summary is not None)
    check(f"{engine}-summary-fails", 0,
          int(summary.group(1)) if summary else -1)
    check(f"{engine}-no-fail", 0,
          sum(1 for line in text.splitlines() if line.startswith("FAIL ")))
    lines = shared(out)
    if ref is None:
        if floor_check:
            check(f"{engine}-shared-count-floor", True, len(lines) >= floor)
        return
    check(f"{engine}-shared-count", len(ref), len(lines))
    diff = [(want, got) for want, got in zip(ref, lines) if want != got]
    check(f"{engine}-agrees-with-host", 0, len(diff))
    for want, got in diff[:8]:
        print(f"       host:      {want}")
        print(f"       {engine}: {got}")


def main() -> int:
    global floor

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--work-dir", default=DEFAULT_WORK_DIR,
                    help="runtime directory for binaries and logs")
    ap.add_argument("--musl", default=DEFAULT_MUSL)
    ap.add_argument("--clang", default=DEFAULT_CLANG)
    ap.add_argument("--ldl", default=DEFAULT_LDL)
    ap.add_argument("--qemu", default=DEFAULT_QEMU)
    ap.add_argument("--gem5", default=DEFAULT_GEM5)
    ap.add_argument("--gem5-config", default=DEFAULT_SE)
    ap.add_argument("--timeout", type=int, default=300)
    args = ap.parse_args()

    work = resolve(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    floor = len(CALL_RE.findall(PROBE.read_text(errors="replace")))
    musl = resolve(args.musl)
    clang = resolve(args.clang)
    ldl = resolve(args.ldl)
    qemu = resolve(args.qemu)
    gem5 = resolve(args.gem5)
    se = resolve(args.gem5_config)
    builtins = next((resolve(p) for p in BUILTINS if resolve(p).is_file()),
                    None)
    for path, what in ((clang, "clang"), (ldl, "ld.lld"), (qemu, "qemu-dadao"),
                       (gem5, "gem5.opt"), (se, "se.py"),
                       (musl / "lib/libc.a", "libc.a")):
        if not path.is_file():
            raise SetupError(f"{what} not found: {path}")

    host_elf = work / "probe-host"
    rc = run(["cc", "-std=c99", "-D_GNU_SOURCE", "-O1", "-Wall", "-pthread",
              str(PROBE), "-o", str(host_elf)], None, work / "cc-host.out",
             work / "cc-host.err", args.timeout)
    check("host-compile", 0, rc)
    obj = work / "probe.o"
    rc = run([str(clang), "-target", "dadao-unknown-elf", "-nostdinc",
              "-I", str(musl / "arch/dadao"),
              "-I", str(musl / "arch/generic"),
              "-I", str(musl / "obj/include"),
              "-I", str(musl / "include"),
              "-std=c99", "-D_GNU_SOURCE", "-O1", "-Wall", "-c",
              str(PROBE), "-o", str(obj)], None, work / "cc-guest.out",
             work / "cc-guest.err", args.timeout)
    check("guest-compile", 0, rc)
    guest_elf = work / "probe.elf"
    rc = run([str(ldl), "-o", str(guest_elf), str(musl / "lib/crt1.o"),
              str(obj), "--start-group", str(musl / "lib/libc.a"),
              str(builtins), "--end-group"], None, work / "ld.out",
             work / "ld.err", args.timeout)
    check("guest-link", 0, rc)
    if failures:
        print("\nsetup failed before running engines")
        return 2

    # The host is the oracle: run it first and use its lines as the reference.
    host_out = work / "host.out"
    rc = run([str(host_elf), "check"], work, host_out,
             work / "host.err", args.timeout)
    ref = shared(host_out)
    evaluate("host", rc, host_out)
    if not ref:
        raise SetupError("the host run produced no assertion lines")

    engine_runs = {
        "gem5-se": (
            [str(gem5), "--outdir", str(work / "m5-plain"), str(se),
             "--binary", str(guest_elf),
             "--guest-stdout", str(work / "gem5-se.out"),
             "--guest-stderr", str(work / "gem5-se.err"),
             "--guest-stdin", "/dev/null", "--args", "check"],
            work, work / "gem5-se.out",
            work / "gem5-se.sim.out", work / "gem5-se.sim.err"),
        "qemu": (
            [str(qemu), "-R", "4G", str(guest_elf), "check"],
            work, work / "qemu.out", work / "qemu.out",
            work / "qemu.err"),
    }
    for engine, (cmd, cwd, out, sim_out, sim_err) in engine_runs.items():
        rc = run(cmd, cwd, sim_out, sim_err, args.timeout)
        evaluate(engine, rc, out, ref)

    # execve(2) dumpable reset and preservation: host and gem5 SE only --
    # qemu-user has no guest-binary execve (it returns ENOEXEC), so it is not
    # an oracle here.
    host_exec_out = work / "host-exec.out"
    rc = run([str(host_elf), "exec", str(host_elf)], work, host_exec_out,
             work / "host-exec.err", args.timeout)
    exec_ref = shared(host_exec_out)
    evaluate("host-exec", rc, host_exec_out, floor_check=False)
    if not exec_ref:
        raise SetupError("the host exec run produced no assertion lines")
    gem5_exec_out = work / "gem5-exec.out"
    rc = run([
        str(gem5), "--outdir", str(work / "m5-exec"), str(se),
        "--binary", str(guest_elf),
        "--guest-stdout", str(gem5_exec_out),
        "--guest-stderr", str(work / "gem5-exec.err"),
        "--guest-stdin", "/dev/null",
        "--args", f"exec {guest_elf}"],
        work, work / "gem5-exec.sim.out", work / "gem5-exec.sim.err",
        args.timeout)
    evaluate("gem5-exec", rc, gem5_exec_out, exec_ref)

    # clone(CLONE_VM) without CLONE_THREAD shares the mm: host and gem5 SE
    # only -- qemu-user rejects that clone with EINVAL, so it is not an oracle.
    host_clonevm_out = work / "host-clonevm.out"
    rc = run([str(host_elf), "clonevm"], work, host_clonevm_out,
             work / "host-clonevm.err", args.timeout)
    clonevm_ref = shared(host_clonevm_out)
    evaluate("host-clonevm", rc, host_clonevm_out, floor_check=False)
    if not clonevm_ref:
        raise SetupError("the host clonevm run produced no assertion lines")
    gem5_clonevm_out = work / "gem5-clonevm.out"
    rc = run([
        str(gem5), "--outdir", str(work / "m5-clonevm"), str(se),
        "--binary", str(guest_elf),
        "--guest-stdout", str(gem5_clonevm_out),
        "--guest-stderr", str(work / "gem5-clonevm.err"),
        "--guest-stdin", "/dev/null", "--args", "clonevm"],
        work, work / "gem5-clonevm.sim.out", work / "gem5-clonevm.sim.err",
        args.timeout)
    evaluate("gem5-clonevm", rc, gem5_clonevm_out, clonevm_ref)

    print(f"\n{checks - failures}/{checks} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SetupError as exc:
        print(f"setup error: {exc}", file=sys.stderr)
        sys.exit(2)
