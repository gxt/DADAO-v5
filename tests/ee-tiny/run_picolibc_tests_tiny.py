#!/usr/bin/env python3
"""picolibc self-test harness for the DADAO-v5 ``dadao-unknown-elf`` target
(TESTCASES-042t).

Drives the *picolibc upstream self-tests* (the tests picolibc's own Meson build
registers) through the project's compile/link/run flow and reports a
per-test ``pass`` / ``fail`` / ``excluded`` / ``blocked`` classification.

Design
------
* **Inventory is authoritative, not transcribed.**  The harness configures the
 upstream Meson build once (--tests=true --crt0-test=semihost
 --oslib-test=semihost``) purely to obtain the *exact* set of registered test
  executables together with their per-test compile/link arguments and source
  lists (``meson-info/intro-tests.json`` + ``intro-targets.json``).  No test
  list is duplicated here, so the harness follows picolibc as upstream defines
  its tests.  This is the "reuse picolibc's own Meson test mechanism" option;
  the build/link/run below is the "minimal equivalent flow" (Meson cannot run
  or even link the binaries itself: the DADAO port has no ``exe_wrapper``, its
  generated ``picolibc.ld`` overlaps .text/.data for a single-RAM target, and
  there is no ``picocrt/machine/dadao`` start-up that sets the stack pointer).

* **Independent oracle.**  A test *passes* iff it exits 0 (or, for the Meson
  ``should_fail`` set, iff it exits non-zero) — i.e. the verdict comes from the
  test's own assertions, never from any DADAO-side expectation.

* **Run path.**  Two engines run the same built ELF (``--engine``):
  ``qemu`` (default) boots the fixed 8 KiB Kaiwu-Tiny BootROM firmware
  (``-machine kaiwu-tiny,bootrom-image=...``) and loads the test ELF into SRAM
  (spec/Kaiwu: power -> hmon -> fixed entry 0xffff_ff00_2000).
  picolibc's own
  ``crt0-semihost.o`` assumes the architecture start-up code already set the
  stack, so the harness links it with ``--redefine-sym _start=_picolibc_start``
  behind ``tests/ee-tiny/crt0_tiny_picolibc.S`` (the stack-setup stub).  The
  image uses the installed ``lib/picolibc_noflash.ld`` directly (its defaults
  are the Tiny address map; ``.stack`` is kept out of every PT_LOAD), so
  ``malloc``/``sbrk`` link and the loadable image stays a few KiB.  ``--engine chipyard`` runs the identical image on
  the Verilator Tiny harness (``+loadmem=`` / ``+semiout=`` / ``+max-cycles=``,
  see ``tools/testcases/lib/chipyard_engine.py``); the guest's semihosting
  calls are answered by the harness responder, and the command line the
  ``argv`` tests expect is passed with ``+semicmdline=`` (QEMU's
  ``-semihosting-config arg=`` equivalent).  Per-engine fail-closed guards
  live in that module: an exhausted ``+max-cycles`` budget or a simulator
  binary replaced mid-run is a ``fail``, and a service the harness does not
  implement is ``blocked`` with the service number.  picolibc is
  Tiny-only: selecting a non-picolibc profile is an explicit error.  The test's own link arguments (``--defsym`` for the
  printf/scanf float/int/long variants) and semihosting command line
  (``COMMAND_LINE`` for the argv tests) are honoured.

Classification
--------------
* ``pass``     — the test's own verdict is success.
* ``fail``     — the test ran and its own assertion failed.  **Zero is the
  goal**; a ``fail`` is a real defect, never a harness limitation.
* ``excluded`` — either a task-declared out-of-scope category (dynamic linking,
  threads, hosted), a test whose single image structurally cannot fit the
  target (``math_test``: ~1.5 MiB > Tiny 244 KiB SRAM), **or** a test that
  *itself* returns 77 (picolibc's Meson SKIP convention: exit 77 == "not
  applicable to this target").  Every entry carries its own reason; none is a
  silent skip.
* ``skipped`` (never a verdict) — another runner pool owns the case and no
  matching ``.done`` was observed.  It is **not** counted as a pass: a skip
  whose other-pool verdict is unavailable fails the run (fail-closed).
* ``blocked``  — a *backend / library / toolchain gap* prevents building or
  running the test (LLVM lowering, missing libc symbol, linker relocation
  overflow, machine fault, QEMU crash, timeout).  Reported separately from
  ``excluded`` with a root-cause pointer and, where quantifiable, the unlock
  condition; never merged into ``excluded``.  **A non-zero ``blocked`` count is
  a gate failure**: the run's coverage is incomplete, so the harness must not
  report PASS.  Fix the gap, or -- only when the case is structurally out of
  scope with a stated reason -- move it to ``EXCLUDED`` (never relabel a real
  gap just to make the gate green).

Exit status: 0 = no failures *and* nothing blocked; 1 = one or more ``fail``
or ``blocked``; 2 = setup error.  ``--inject`` corrupts one test's expected
exit status so the ``fail`` path is reachable (used by the evidence script).

Reuse key
---------
A finished case's ``.done`` verdict is reused **only** when the content
fingerprint of every input that can change it matches (``libc.a``,
``libsemihost.a``, the installed ``picolibc_noflash.ld``, both crt0 variants,
the compiler/linker/assembler binaries, the BootROM and, for ``chipyard``, the
simulator).  Both engines use the same fingerprint; a field that cannot be read
carries a stable placeholder and is printed in the run header.  A ``.done``
written before this key existed has no fingerprint and is always stale.
``--force`` / ``--no-reuse`` re-runs every selected case regardless.

Counting is always live (no hard-coded totals).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

# `tests/ee-tiny/run_picolibc_tests_tiny.py`（m15-testcases-011 从 `tools/testcases/` 迁入）
# ⇒ 仓库根在 2 层之上；驱动仍复用 `tools/{infra,testcases/lib}` 的共享件。
_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT / "tools" / "infra"))
import paths  # noqa: E402
import writer_guard  # noqa: E402
sys.path.insert(0, str(_REPO_ROOT / "tools" / "testcases" / "lib"))
import chipyard_engine  # noqa: E402
import machine_profile  # noqa: E402
import suite_build_cache  # noqa: E402  (m20-infra-050: shared crt0 prelude)

REPO_ROOT = paths.repo_root()
TOOLCHAIN_BIN = paths.host_toolchain_bin()
SYSROOT = paths.picolibc_sysroot_dir()
PICOLIBC_SRC = REPO_ROOT / ".work" / "source" / "picolibc"
CROSS_FILE = PICOLIBC_SRC / "scripts" / "cross-dadao.txt"
TEST_BUILD = REPO_ROOT / ".work" / "build" / "picolibc-tests"
CRT0_STUB = REPO_ROOT / "tests" / "ee-tiny" / "crt0_tiny_picolibc.S"
PICOLIBC_LDS = SYSROOT / "lib" / "picolibc_noflash.ld"
# Test programs/artifacts live under <test-artifacts>/ (`.dadao/tests/...`), not
# under the component build tree (user 2026-12-06 20:39).
DEFAULT_WORK_DIR = paths.test_artifacts_dir() / "picolibc-tests"

CLANG = TOOLCHAIN_BIN / "clang"
CLANGXX = TOOLCHAIN_BIN / "clang++"
LLVM_MC = TOOLCHAIN_BIN / "llvm-mc"
LLVM_OBJCOPY = TOOLCHAIN_BIN / "llvm-objcopy"
LLD = TOOLCHAIN_BIN / "ld.lld"
QEMU = TOOLCHAIN_BIN / "qemu-system-dadao"
# Fixed Kaiwu-Tiny BootROM firmware (make build-bootrom).
TINY_BOOTROM = paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"

DEFAULT_TIMEOUT = 60
DEFAULT_JOBS = int(os.environ.get("JOBS") or max(1, (os.cpu_count() or 1) * 3 // 4))
DEFAULT_ENGINE = "qemu"
# Chipyard Tiny (m12-chipyard-016): the Verilator harness runs the same ELF.
CHIPYARD_SIM = chipyard_engine.default_sim(REPO_ROOT)
DEFAULT_MAX_CYCLES = 2_000_000_000
# The Verilator harness runs ~10-50x slower than qemu TCG: scale the per-test
# budget instead of raising every individual number.
DEFAULT_TIMEOUT_SCALE = 4.0

# Machine-fault exit codes (spec/Kaiwu): monitor 0xC0-0xFF (run
# mode + cause index) and other cfx 0x80-0xBF (cfxHA).  Only the cfx resources
# the SEE actually defines get a CFX<..> name (spec/DADAO-12 section 1: cfxha
# 0-5, 15, 32, 33, 61-63); 6-14/16-31/34-60 are reserved and must never be
# spelled as a fault name (a 128+signo guest-death status such as 141 would
# otherwise be mislabelled CFX13).
_OTHER_CFX_HA = frozenset((0, 1, 2, 3, 4, 5, 15, 32, 33, 61, 62, 63))

_MONITOR_FAULT_NAMES = {
    0: "CFXTRAP", 1: "CFXMEM", 2: "CFXREG", 3: "CFXESC", 7: "CFXPERM",
    8: "ILLI", 9: "UNDI", 10: "RASOF", 11: "RASUF", 12: "MALIGN",
    13: "IALIGN",
}
FAULT_CODES = {0xC0 | (mode << 4) | idx: name
               for mode in range(4)
               for idx, name in _MONITOR_FAULT_NAMES.items()}
FAULT_CODES.update({code: "CFX%d" % (code & 0x3F)
                    for code in range(0x80, 0xC0)
                    if (code & 0x3F) in _OTHER_CFX_HA})

#: gem5 SE ends a guest whose last process took an uncaught fatal signal with
#: the Linux 128+signo status and names the signal in the log.
GUEST_SIGNAL_RE = re.compile(
    r"DADAO SE: signal (\d+) terminates the guest \(default action\)")


def guest_signal_death(sim_log, rc):
    """Signal number when ``rc`` is the SE ``128+signo`` guest-death status.

    ``sim_log`` may be a path (the gem5 SE engine stores the file name) or raw
    text; both are accepted, a missing/unreadable log is "no evidence".  Only
    the *last* signal-termination line can explain the final status.
    """
    if not sim_log or not 128 < rc <= 128 + 64:
        return None
    if os.path.isfile(sim_log):
        try:
            with open(sim_log, "r", encoding="utf-8",
                      errors="replace") as fh:
                text = fh.read()
        except OSError:
            return None
    else:
        text = sim_log
    sig = rc - 128
    last_sig = None
    for m in GUEST_SIGNAL_RE.finditer(text):
        last_sig = int(m.group(1))
    return sig if last_sig == sig else None


# Meson SKIP convention: a test returning 77 declares itself not applicable.
SKIP_CODE = 77

# Meson-declared should-fail tests (test/meson.build tests_should_fail +
# subdir tests_failure / semihost_fail_tests), picolibc 1.8.12.
SHOULD_FAIL = {
    "test-except", "test-except-no-flash", "test-hosted-exit-fail",
    "test-abort-failure",
    "semihost-exit-failure", "semihost-exit-extended-failure",
    "semihost-system-failure",
}

# Tests whose failure is a documented, deliberate "unsupported feature" stub in
# the DADAO port: the stub aborts (SYS_EXIT with a non-zero status) rather than
# silently succeed (a contract-conformant explicit failure).  These are
# capability gaps, not test failures.
#
# Empty since INFRA-068t: `test-setjmp` is no longer a stub -- setjmp/longjmp
# are a real implementation, so the test must be judged on its own exit status
# (a regression that aborts must show up as `fail`, not be masked as `blocked`).
UNSUPPORTED_TESTS = {}

# Task-declared out-of-scope categories (INTEG-033k §排除项) plus tests whose
# image structurally exceeds the target's RAM.  Name -> reason.
EXCLUDED = {
    "test-thread-safety": "thread-safety annotations require a threading host runtime (task exclusion: threads)",
    "test-tls": "thread-local storage is a threading feature; the DADAO port has no TLS start-up (task exclusion: threads)",
    "test-tls-no-flash": "thread-local storage is a threading feature (task exclusion: threads)",
    "semihost-system": "SYS_SYSTEM executes a host command (hosted/pk-like; task exclusion)",
    "semihost-system-failure": "SYS_SYSTEM executes a host command (hosted/pk-like; task exclusion)",
    #/ m20-testcases-019: structural, not a backend gap.  The
    # single Meson image is ~1.5 MiB of `.text`+`.rodata`; Kaiwu-Tiny has
    # 244 KiB of main SRAM (picolibc_noflash.ld `ram` LENGTH 0x3d000), so it
    # cannot be loaded at all.  Upstream `-Dsplit-large-tests=true` splits
    # only the large vector arrays (17 parts) and each part is still
    # ~0.8-0.9 MiB (measured), i.e. still 3-4x the whole Tiny RAM; the
    # common drivers (`dvec`, `iconv`, `test_is`, `string`, ...) are not
    # split.  There is no link flag that makes a 1.5 MiB image fit 244 KiB.
    "math_test": "single image ~1.5 MiB (.text+.rodata) exceeds Kaiwu-Tiny "
                 "244 KiB SRAM; upstream split-large-tests still leaves "
                 "~0.8-0.9 MiB per part (measured) - structurally "
                 "un-runnable on this target",
}

# m20-testcases-072: the same structural class for the upstream test-math
# vector tests.  With ``-D_TEST_LONG_DOUBLE`` (picolibc's default
# ``test-long-double=true``) one translation unit carries the f32/f64/binary128
# vector tables; the numbers below are the ``ld.lld`` region-'ram' overflow
# from the 2026-12-08 longrace logs (``picolibc_noflash.ld`` ``ram`` LENGTH
# 0x3d000 = 244 KiB; a 2026-12-09 local re-link reproduces the same class
# within ~100 B).  ``test-atan2``'s object alone is 281392 B of ``.rodata``;
# no link flag shrinks the table (upstream only splits ``math_test``) and there
# is no flash region large enough to hold it, so the image cannot run on
# Kaiwu-Tiny.
_TINY_RAM_OVERFLOW = {
    "test-atan2": 73512,
    "test-cexp": 32736,
    "test-pow": 94232,
    "test-remainder": 76936,
    "test-fma": 835608,
    "test-hypot": 73944,
    "test-math-errhandling": 154824,
    "test-remquo-quo": 13176,
}
for _test, _overflow in _TINY_RAM_OVERFLOW.items():
    EXCLUDED[_test] = (
        "single Meson image exceeds Kaiwu-Tiny 244 KiB SRAM: ld.lld reports "
        "an overflow of %d bytes in region 'ram' (long-double vector tables; "
        "picolibc_noflash.ld) - structural, no link flag shrinks it"
        % _overflow)

# m20-llvm-012: these three used to fail *before* the linker because the
# DADAO backend had no f128 CEIL/NEARBYINT/FMIN/FMAX/MODF libcalls.  With that
# gap fixed they reach ld.lld and turn out to be structurally too large for
# Kaiwu-Tiny as well; the numbers are the qemu-engine link overflow measured
# after the fix (``picolibc_noflash.ld`` ram LENGTH 0x3d000 = 244 KiB):
#   test-ceil        1945320 B (.text alone is 2 170 087 B; the 25 776-entry
#                    f32/f64/binary128 vector tables are 932 043 B even with
#                    -D_TEST_LONG_DOUBLE *off*)
#   test-long-double 1336536 B (1 447 083 B test object)
#   test-math-funcs  712 B (.bss; the .text also overlaps .stack by 0xA9F)
# Same structural class as _TINY_RAM_OVERFLOW; no link flag shrinks the
# tables (upstream split-large-tests only handles math_test), so the driver
# reports them 'excluded' rather than letting them show up as a FAIL.
_TINY_F128_FIXED_OVERFLOW = {
    "test-ceil": 1945320,
    "test-long-double": 1336536,
    "test-math-funcs": 712,
    # m20-llvm-012 follow-up (2026-12-10): same class, reached the linker
    # only after the f128 libcalls existed (ld.lld: .bss/.heap overflowed by
    # 1947456 B, .rodata overlaps .stack).
    "test-floor": 1947456,
}
for _test, _overflow in _TINY_F128_FIXED_OVERFLOW.items():
    EXCLUDED[_test] = (
        "single Meson image exceeds Kaiwu-Tiny 244 KiB SRAM after the f128 "
        "libcall gap was fixed: ld.lld reports an overflow of %d bytes in "
        "region 'ram' (test-math vector tables; picolibc_noflash.ld) - "
        "structural, no link flag shrinks it" % _overflow)

# Semihost tests invoked with the Meson ``--args 'hello world'`` command line
# (semihost/meson.build): argv[0] = program-name, argv[1..] = hello world.
# semihost-no-argv is deliberately *not* here (it expects argc == 1).
SEMIHOST_ARGS_TESTS = {
    "semihost-argv", "semihost-exit", "semihost-exit-extended", "semihost-clock",
    "semihost-close", "semihost-errno", "semihost-flen", "semihost-get-cmdline",
    "semihost-gettimeofday", "semihost-iserror", "semihost-istty", "semihost-open",
    "semihost-read", "semihost-remove", "semihost-rename", "semihost-seek",
    "semihost-system", "semihost-time", "semihost-times", "semihost-writec",
    "semihost-write0",
}
SEMIHOST_ARGV = ["program-name", "hello", "world"]

# Tests linked with a different crt0 variant (test/meson.build): constructor-skip
# uses the minimal crt0 (no constructors) so the "skipped" constructor must not
# run.  Everything else uses crt0-semihost.
CRT0_VARIANT_TESTS = {"constructor-skip": "minimal"}

# Tests whose upstream workload is O(64k) libc calls; far beyond the Meson 60 s
# budget on a TCG emulator (measured, see the task completion notes).
SLOW_TESTS = {"test-memmem": 1200}

# Root-cause classification for build/run failures (backend / library gaps).
# Signature -> (pointers string).
_BLOCK_SIGS = [
    (re.compile(r"unsupported floating-point (branch|select/setcc) condition"),
     "FP predicate lowering (SETO/SETUO/SETUNO) not implemented"),
    (re.compile(r"no libcall available for \w+"),
     "f32 libcall missing"),
    (re.compile(r"unable to lower stackguard"),
     "stack-guard lowering unsupported"),
    (re.compile(r"unsupported library call operation"),
     "unsupported library call (long double / stack guard)"),
    (re.compile(r"Cannot select: .*bswap"),
     "backend ISel gap (i64 bswap)"),
    (re.compile(r"Cannot select"),
     "backend ISel gap (i64 bswap backlog)"),
    (re.compile(r"relocation R_DADAO_REL26 out of range"),
     "linker: R_DADAO_REL26 to an undefined weak function is out of range "
     "(relative-only call needs a veneer/weak stub)"),
    (re.compile(r"undefined symbol: memset_explicit|undefined symbol: memset_s"),
     "'r' inline-asm constraint rejects pointer (memset_s/memset_explicit)"),
    (re.compile(r"undefined symbol: (?:sf_)?(acos|acosh|asin|asinh|hypot|pow|j0|j1|jn)f?\b"),
     "FP predicate lowering: {sym} from a source excluded by the backend-gap filter"),
    (re.compile(r"undefined symbol: \w+"),
     "{sym} (source excluded by the backend-gap filter; see meson.build)"),
]


def run(cmd, *, timeout=None, env=None, cwd=None):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, timeout=timeout, env=env, cwd=cwd)


@contextlib.contextmanager
def meson_lock(exclusive: bool = True):
    """Process lock around the shared Meson build tree.

    The Meson tree (``TEST_BUILD``) is shared by every per-case item on a node
    (the tests themselves build into their own ``--work-dir``).  Meson fails
    immediately with ``Some other Meson process is already using this build
    directory`` when two items configure concurrently (m20-infra-052: picolibc
    135/235 ``meson setup failed rc=1``).  Configure holds an exclusive lock,
    inventory readers a shared one, so a read never overlaps a reconfigure.
    The kernel releases the lock if a driver dies.
    """
    TEST_BUILD.parent.mkdir(parents=True, exist_ok=True)
    lock_path = TEST_BUILD.parent / (TEST_BUILD.name + ".meson-setup.lock")
    with open(lock_path, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def configure_meson(env) -> None:
    args = [
        "-Dmultilib=false", "-Dtests=true", "-Dpicocrt=true", "-Ddebug=false",
        "-Dio-float-exact=false", "-Dcrt0-test=semihost", "-Doslib-test=semihost",
        "-Dnative-tests=false", "-Dtests-enable-stack-protector=false",
    ]
    with meson_lock():
        setup = ["meson", "setup"]
        if (TEST_BUILD / "meson-private" / "coredata.dat").is_file():
            setup.append("--reconfigure")
        setup += [str(TEST_BUILD), str(PICOLIBC_SRC), "--cross-file",
                  str(CROSS_FILE), *args]
        res = run(setup, env=env)
        if res.returncode != 0:
            print(f"picolibc-tests: ERROR: meson setup failed rc={res.returncode}\n{res.stdout}",
                  file=sys.stderr)
            raise SystemExit(2)


def load_inventory():
    with meson_lock(exclusive=False):
        tests = json.loads((TEST_BUILD / "meson-info" / "intro-tests.json").read_text())
        targets = {t["name"]: t for t in json.loads((TEST_BUILD / "meson-info" / "intro-targets.json").read_text())}
    inv = []
    for t in tests:
        suite = (t.get("suite") or ["?"])[0]
        if suite == "picolibc:headers":
            continue  # header self-checks, not target programs
        inv.append({"name": t["name"], "suite": suite.replace("picolibc:", "")})
    return inv, targets


def _link_defsyms(target):
    """Return ``--defsym`` linker options declared by the Meson target."""
    out = []
    for so in target.get("target_sources", []):
        if so.get("language") is not None:
            continue
        for p in (so.get("parameters") or []):
            m = re.match(r"-Wl,(--defsym=\S+)$", p)
            if m:
                out.append(m.group(1))
    return out


def compile_target(name, target, out_dir, env):
    cc = {"c": CLANG, "cpp": CLANGXX, "c++": CLANGXX}
    objs = []
    for so in target.get("target_sources", []):
        lang = so.get("language")
        if lang not in cc:
            continue
        params = so.get("parameters", [])
        for src in so.get("sources", []):
            if src.endswith((".h", ".inc", ".hpp", ".def")):
                continue
            obj = out_dir / f"{name}.{Path(src).stem}.o"
            res = run([str(cc[lang]), "-target", "dadao-unknown-elf", *params,
                       "-c", src, "-o", str(obj)], env=env)
            if res.returncode != 0:
                return None, res.stdout
            objs.append(obj)
    if not objs:
        return None, "target has no compilable sources"
    return objs, ""


_BUILTINS_ARCHIVE: Path | None = None


def builtins_archive() -> Path:
    """The independent DADAO compiler-rt builtins archive.

    ``libc.a`` no longer vendors ``__muldc3``/``__mulsc3`` (INFRA-079t), and
    this harness links with ``ld.lld`` directly instead of the clang driver, so
    the archive has to be named explicitly.  The path is asked from the driver
    (single source of truth, no hard-coded resource-dir layout).
    """
    global _BUILTINS_ARCHIVE
    if _BUILTINS_ARCHIVE is None:
        res = run([str(CLANG), "-target", "dadao-unknown-elf",
                   "-rtlib=compiler-rt", "-print-libgcc-file-name"])
        lines = res.stdout.strip().splitlines()
        path = Path(lines[0]) if res.returncode == 0 and lines else None
        if path is None or not path.is_file():
            print(f"picolibc-tests: ERROR: compiler-rt builtins archive not found "
                  f"(driver said {path!r}) — run 'make install-host'",
                  file=sys.stderr)
            raise SystemExit(2)
        _BUILTINS_ARCHIVE = path
    return _BUILTINS_ARCHIVE


def link_target(name, objs, prelude, defsyms, out_dir):
    elf = out_dir / f"{name}.elf"
    # libsemihost.a 在 libc.a 前：libc.a 的 sysconf 是弱兜底（返回 -1），
    # libsemihost.a 的强 sysconf 后置时不会被拉入（ISS-m20-800）。
    res = run([str(LLD), "-L", str(SYSROOT / "lib"),
               "-L", str(PICOLIBC_LDS.parent), *defsyms, "-T", str(PICOLIBC_LDS),
               *[str(o) for o in prelude], *[str(o) for o in objs],
               str(SYSROOT / "lib" / "libsemihost.a"), str(SYSROOT / "lib" / "libc.a"),
               str(builtins_archive()), "-o", str(elf)])
    if res.returncode != 0:
        return None, res.stdout
    return elf, ""


def run_qemu(elf, argv=None, timeout=DEFAULT_TIMEOUT, cwd=None):
    """Run one ELF under qemu-system-dadao (``cwd`` = the case directory).

    m20-testcases-072: semihosting ``target=native`` resolves host paths
    against the *driver's* working directory.  Tests that create files
    (``test-stat``/``test-dirent``/... ``fopen(TEST_FILE_NAME, "w")``) therefore
    wrote into whatever directory the caller happened to use; when that was
    not writable ``fopen`` returned NULL and the case failed for a reason that
    is not the target's.  Run every case in its own per-case directory, as the
    chipyard engine already does (``run_chipyard``), so the test owns its
    ``TEST_FILE_NAME`` and a read-only checkout cannot fail it.
    """
    cfg = "enable=on,target=native"
    if argv:
        cfg = ",".join([cfg, *[f"arg={a}" for a in argv]])
    if not TINY_BOOTROM.is_file():
        raise SystemExit(f"picolibc-tests: ERROR: Tiny BootROM firmware not found: "
                         f"{TINY_BOOTROM} (run 'make build-bootrom')")
    cmd = [str(QEMU), "-machine", "kaiwu-tiny,bootrom-image=" + str(TINY_BOOTROM),
           "-kernel", str(elf),
           "-semihosting-config", cfg, "-display", "none", "-nographic", "-monitor", "none"]
    try:
        res = run(cmd, timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        return None, ""
    return res.returncode, res.stdout


def _case_dir(out_dir, name):
    return Path(out_dir) / "run" / name


def input_fingerprint(engine, sim_md5, guard=None):
    """Content fingerprint of every input that can change a test verdict.

    The ``.done`` reuse key is this digest -- *not* the simulator md5 alone
    (under ``qemu`` the simulator md5 was always ``None``, so a
    changed ``libc.a`` / installed ``picolibc_noflash.ld`` still reused the old
    verdict).  Both engines call this same function; an unreadable field keeps
    the stable ``writer_guard.md5_of`` placeholder (``missing`` /
    ``unreadable:<errno>``) and the simulator slot says ``n/a (engine=qemu)``,
    so the report always states what the key was built from.
    """
    def fp(path):
        key = str(path)
        if guard is not None and key in guard.before:
            return guard.before[key]  # the read guard already hashed it
        return writer_guard.md5_of(path)

    inputs = {
        "engine": engine,
        # m20-testcases-072: the harness itself decides every verdict (link
        # order, argv, cwd, fault/should-fail classification) and the Meson
        # inventory decides what/with which flags is built, so both are part of
        # the reuse key.  Without them a verdict written before a harness fix
        # was reused verbatim: the longrace 2026-12-08 round reported a stale
        # 2026-12-07 `test-stat` failure ("reused (same input fingerprint)")
        # even though the same case passes when it actually runs.
        "harness": fp(Path(__file__).resolve()),
        "meson-tests": fp(TEST_BUILD / "meson-info" / "intro-tests.json"),
        "meson-targets": fp(TEST_BUILD / "meson-info" / "intro-targets.json"),
        "libc.a": fp(SYSROOT / "lib" / "libc.a"),
        "libsemihost.a": fp(SYSROOT / "lib" / "libsemihost.a"),
        "picolibc.ld": fp(PICOLIBC_LDS),
        "crt0-semihost.o": fp(SYSROOT / "lib" / "crt0-semihost.o"),
        "crt0-minimal.o": fp(SYSROOT / "lib" / "crt0-minimal.o"),
        "crt0 stub": fp(CRT0_STUB),
        "clang": fp(CLANG),
        "ld.lld": fp(LLD),
        "llvm-mc": fp(LLVM_MC),
        "llvm-objcopy": fp(LLVM_OBJCOPY),
        "bootrom": (fp(TINY_BOOTROM) if engine == "qemu"
                    else "n/a (engine=chipyard)"),
        "qemu": (fp(QEMU) if engine == "qemu"
                 else "n/a (engine=chipyard)"),
        "simulator": ("md5:" + sim_md5 if sim_md5
                      else "n/a (engine=%s)" % engine),
    }
    digest = hashlib.sha256(
        json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {"digest": digest, "inputs": inputs}


def claim_case(out_dir, name, fingerprint, force=False):
    """Atomically take a case, so several runner processes can share a queue.

    * a ``.done`` written for the *same input fingerprint* ⇒ **reuse** the
      stored verdict instead of re-running.  A ``.done`` without a fingerprint
      (written before) or with a different one is stale, never reused;
    * ``--force`` ignores ``.done`` and a stale ``.claim``, so the case is
      re-run even when its inputs are unchanged (a *live* simulator is still
      rejected below -- two writers must not share one ``+semiout``);
    * otherwise ``os.open(..., O_CREAT|O_EXCL)`` on ``.claim`` ⇒ **ok** (we own
      it); a second pool hitting the same case gets ``FileExistsError`` and
      reports ``skipped``.
    """
    d = _case_dir(out_dir, name)
    d.mkdir(parents=True, exist_ok=True)
    done = d / ".done"
    if done.is_file() and not force:
        try:
            info = json.loads(done.read_text())
        except (OSError, ValueError):
            info = {}
        if (info.get("fingerprint") == fingerprint
                and info.get("status") in ("pass", "fail", "blocked",
                                           "excluded")):
            return "reused", info
    # A pool started before the claim protocol existed holds no `.claim`: the
    # simulator process itself is the evidence that the case is in flight.
    if _elf_running(Path(out_dir) / (name + ".elf")):
        return "claimed", None
    if not force:
        # ... and a finished `sim.log` (SYS_EXIT seen) means the other pool
        # already judged it: its verdict is in that pool's JSON / progress log,
        # so this process reports `skipped` and the report unions the two pools.
        log = d / "sim.log"
        if log.is_file():
            try:
                if "SYS_EXIT(" in log.read_text(errors="replace"):
                    return "finished", None
            except OSError:
                pass
    else:
        # A leftover claim from a crashed run must not hide the forced re-run.
        try:
            (d / ".claim").unlink()
        except OSError:
            pass
    claim = d / ".claim"
    try:
        fd = os.open(str(claim), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        # A claim written by a process that has since died is stale: before
        # m20-testcases-072 it was only cleared by ``--force``, so one crashed
        # worker left the case "in flight" for every later round (the longrace
        # 2026-12-08 round reported five qemu picolibc cases as ``skipped``
        # from 2026-12-07 claims whose PIDs were long gone).  Take over a dead
        # claim; a live owner still means another pool owns the case.
        if not _claim_is_stale(claim):
            return "claimed", None
        try:
            claim.unlink()
        except OSError:
            pass
        try:
            fd = os.open(str(claim), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return "claimed", None
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    return "ok", None


def _claim_is_stale(claim):
    """True when ``.claim`` names a PID that no longer exists (or is garbage).

    ``PermissionError`` means the PID is alive but owned by someone else --
    still a live claim, never stolen.  A claim file that cannot be parsed was
    never written correctly (the owner writes 4-8 bytes then closes), so it is
    treated as stale.
    """
    try:
        text = claim.read_text().strip()
    except OSError:
        return True
    try:
        pid = int(text)
    except ValueError:
        return True
    if pid <= 0:
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    except OSError:
        return True
    return False


def _elf_running(elf):
    """True when some process is already running the simulator on this ELF."""
    needle = ("+loadmem=" + str(elf)).encode()
    proc = "/proc"
    try:
        pids = [d for d in os.listdir(proc) if d.isdigit()]
    except OSError:
        return False
    for pid in pids:
        try:
            with open(os.path.join(proc, pid, "cmdline"), "rb") as fh:
                if needle in fh.read():
                    return True
        except OSError:
            continue
    return False


def finish_case(out_dir, name, row, fingerprint):
    """Publish the verdict (``.done``) and drop the claim."""
    d = _case_dir(out_dir, name)
    info = {"status": row.get("status"), "rc": row.get("rc"),
            "cycles": row.get("cycles"), "fingerprint": fingerprint,
            "sim_md5": row.get("sim_md5"),
            "reason": (row.get("reason") or "")[:200]}
    tmp = d / ".done.tmp"
    try:
        tmp.write_text(json.dumps(info))
        os.replace(str(tmp), str(d / ".done"))
    except OSError:
        pass
    try:
        (d / ".claim").unlink()
    except OSError:
        pass


def release_claim(out_dir, name):
    try:
        (_case_dir(out_dir, name) / ".claim").unlink()
    except OSError:
        pass


def resolve_skipped(out_dir, results, fingerprint):
    """Replace a ``skipped`` row by the other pool's published verdict.

    ``skipped`` means *this* process did not judge the case (another runner
    pool claimed it, or its ``sim.log`` already showed SYS_EXIT).  The old
    code counted it separately and still returned PASS, so a case that the
    other pool judged ``blocked``/``fail`` could be masked by an in-flight
    skip.  Here the other pool's ``.done`` is honoured only
    when its fingerprint matches; a skip that cannot be resolved stays
    ``skipped`` and makes the run fail-closed below -- never a silent PASS.
    """
    for row in results:
        if row.get("status") != "skipped":
            continue
        done = _case_dir(out_dir, row["name"]) / ".done"
        try:
            info = json.loads(done.read_text())
        except (OSError, ValueError):
            continue
        status = info.get("status")
        if (info.get("fingerprint") != fingerprint
                or status not in ("pass", "fail", "blocked", "excluded")):
            continue
        row["status"] = status
        row["rc"] = info.get("rc")
        row["cycles"] = info.get("cycles")
        row["reason"] = ("resolved from the other runner pool's .done: "
                         + (info.get("reason") or "")[:80])


def run_chipyard(elf, case_dir, argv, timeout, sim, max_cycles, env):
    """Run one ELF on the chipyard Tiny harness; return ``(rc, out, obs)``.

    ``rc`` is the guest exit status the harness reported on its ``SYS_EXIT``
    line (``None`` when the platform stopped the case first); ``obs`` carries
    the guard verdict, the executed cycles, the wall clock and the simulator
    md5 for the report.
    """
    os.makedirs(case_dir, exist_ok=True)
    obs = chipyard_engine.evaluate(
        str(elf), case_dir, sim=str(sim), timeout=timeout,
        max_cycles=max_cycles,
        cmdline=(" ".join(argv) if argv else None),
        env_extra=env, cwd=case_dir)
    out = obs["semiout"].decode("utf-8", "replace")
    return obs["exit"], out, obs


def _match(text):
    for pat, why in _BLOCK_SIGS:
        m = pat.search(text)
        if m:
            if "{sym}" in why:
                return why.format(sym=(m.group(1) if m.groups() else m.group(0)))
            return why
    return None


def classify_status(name, actual_rc, out, should_fail=False, expected_rc=None):
    """(status, reason) for one finished picolibc case.

    ``status`` is pass/fail/excluded/blocked.  A machine fault (monitor
    0xC0-0xFF / other cfx 0x80-0xBF) is blocked -- the target could not run
    the case -- but only for the cfx resources the SEE defines.  A
    128+signo guest-death status is a *guest* failure (signal death); the
    simulator log decides when such a status collides with a defined cfxha
    (e.g. 143 = signal 15 vs cfx15).
    """
    if expected_rc is not None:
        return ("pass" if actual_rc == expected_rc else "fail",
                f"injected expectation rc={expected_rc} actual={actual_rc}")
    if actual_rc is None:
        return "blocked", "QEMU timeout (workload exceeds the test budget)"
    if actual_rc < 0:
        return "blocked", f"QEMU terminated by signal {-actual_rc} (emulator crash)"
    if actual_rc == SKIP_CODE:
        msg = out.strip().splitlines()[0] if out.strip() else "no message"
        return "excluded", f"picolibc self-skip (exit 77; Meson SKIP convention): {msg}"
    if should_fail:
        # m20-testcases-072: a ``tests_should_fail`` case may terminate
        # through a fatal signal rather than a plain exit --
        # ``test-abort-failure`` calls abort(), which ends the guest on
        # SIGABRT (observed rc=134 = 128+6; there is no "monitor CFX6":
        # 0x86 is the *reserved* cfxHA 6).  That is exactly the non-zero
        # termination the test asks for, so the should_fail rule must be
        # applied before the machine-fault classification; only a *zero*
        # exit fails it.  (Host signals above stay blocked: those mean the
        # emulator died, not the guest.)
        return ("pass" if actual_rc != 0 else "fail",
                "should_fail: non-zero exit as expected" if actual_rc != 0 else "should_fail test exited 0")
    if name in UNSUPPORTED_TESTS and actual_rc == 134:
        return "blocked", UNSUPPORTED_TESTS[name]
    signal = guest_signal_death(out, actual_rc)
    if signal is not None:
        return "fail", f"guest died from signal {signal}"
    if actual_rc in FAULT_CODES:
        return "blocked", f"machine fault {FAULT_CODES[actual_rc]} (0x{actual_rc:02X})"
    if actual_rc > 128:
        # 128+signo and the 0x80-0xBF cfx segment overlap; the named
        # faults above win, everything else in 129..192 is a signal
        # death and >192 cannot be a signal number (sig > 64).
        sig = actual_rc - 128
        if sig <= 64:
            return "fail", f"guest died from signal {sig}"
        return "fail", (f"guest exit 0x{actual_rc:02X} "
                        "(unrecognised machine-fault code)")
    if actual_rc == 0:
        return "pass", "exit 0"
    return "fail", f"exit {actual_rc}"


def classify_test(entry, targets, out_dir, preludes, env, inject_name,
                  engine_cfg=None, fingerprint=None, force=False):
    name = entry["name"]
    engine_cfg = engine_cfg or {"engine": "qemu", "scale": 1.0}
    should_fail = name in SHOULD_FAIL
    expected_rc = None
    if name == inject_name:
        expected_rc = 7 if not should_fail else 0

    def verdict(actual_rc, out):
        return classify_status(name, actual_rc, out, should_fail, expected_rc)

    if name in EXCLUDED:
        return {"name": name, "suite": entry["suite"], "status": "excluded",
                "reason": EXCLUDED[name]}

    claimed_state, done_info = claim_case(out_dir, name, fingerprint, force)
    if claimed_state in ("claimed", "finished"):
        return {"name": name, "suite": entry["suite"], "status": "skipped",
                "reason": ("in flight in another runner pool"
                           if claimed_state == "claimed"
                           else "already finished by another runner pool")}
    if claimed_state == "reused":
        return {"name": name, "suite": entry["suite"],
                "status": done_info.get("status", "pass"),
                "reason": "reused (same input fingerprint %s): "
                          % fingerprint[:12]
                          + (done_info.get("reason") or "")[:80],
                "rc": done_info.get("rc"),
                "cycles": done_info.get("cycles")}

    target = targets.get(name)
    if target is None:
        return {"name": name, "suite": entry["suite"], "status": "blocked",
                "reason": "no Meson target (harness map miss)"}

    variant = CRT0_VARIANT_TESTS.get(name, "semihost")
    prelude = preludes[variant]

    objs, err = compile_target(name, target, out_dir, env)
    if objs is None:
        why = _match(err) or "build error (unclassified)"
        return {"name": name, "suite": entry["suite"], "status": "blocked",
                "reason": why, "log": err[-600:]}

    elf, err = link_target(name, objs, prelude, _link_defsyms(target), out_dir)
    if elf is None:
        why = _match(err) or "link error (unclassified)"
        return {"name": name, "suite": entry["suite"], "status": "blocked",
                "reason": why, "log": err[-600:]}

    argv = SEMIHOST_ARGV if name in SEMIHOST_ARGS_TESTS else None
    budget = SLOW_TESTS.get(name, DEFAULT_TIMEOUT) * engine_cfg["scale"]
    obs = None
    if engine_cfg["engine"] == "chipyard":
        case_dir = out_dir / "run" / name
        rc, out, obs = run_chipyard(elf, case_dir, argv, budget,
                                    engine_cfg["sim"], engine_cfg["max_cycles"],
                                    env)
        if obs["status"] == "FAIL":
            return {"name": name, "suite": entry["suite"], "status": "fail",
                    "reason": "guard: " + obs["reason"], "log": out[-300:],
                    "cycles": obs["cycles"], "seconds": obs["seconds"],
                    "sim_md5": obs["md5"]}
        if obs["status"] == "BLOCKED":
            # The platform stopped the case before its own verdict: a gap, not
            # the test's failure (the harness names the missing service).
            return {"name": name, "suite": entry["suite"], "status": "blocked",
                    "reason": "platform: " + obs["reason"], "log": out[-300:],
                    "cycles": obs["cycles"], "seconds": obs["seconds"],
                    "sim_md5": obs["md5"]}
    else:
        case_dir = out_dir / "run" / name
        case_dir.mkdir(parents=True, exist_ok=True)
        rc, out = run_qemu(elf, argv, budget, cwd=case_dir)
    status, why = verdict(rc, out)
    row = {"name": name, "suite": entry["suite"], "status": status,
           "reason": why, "log": out[-300:], "rc": rc}
    if obs is not None:
        row.update(cycles=obs["cycles"], seconds=obs["seconds"],
                   sim_md5=obs["md5"],
                   semi_out=os.path.join(str(case_dir), "semi.out"),
                   sim_log=os.path.join(str(case_dir), "sim.log"))
    finish_case(out_dir, name, row, fingerprint)
    return row


def representative_names(inv):
    """One representative per suite, first in Meson order (mechanical)."""
    seen, out = set(), []
    for e in inv:
        if e["suite"] not in seen:
            seen.add(e["suite"])
            out.append(e["name"])
    return out


def _build_prelude_into(outdir, variant, env):
    """Assemble the stack stub and the renamed picolibc crt0 variant."""
    outdir = Path(outdir)
    wrap = outdir / f"picolibc_test_crt0.{variant}.o"
    res = run([str(LLVM_MC), "--triple=dadao-unknown-elf", "-filetype=obj",
               str(CRT0_STUB), "-o", str(wrap)], env=env)
    if res.returncode != 0:
        print(f"picolibc-tests: ERROR: assembling {CRT0_STUB.name}: {res.stdout}", file=sys.stderr)
        raise SystemExit(2)
    src = SYSROOT / "lib" / (f"crt0-{variant}.o" if variant != "semihost" else "crt0-semihost.o")
    crt = outdir / f"crt0-{variant}-renamed.o"
    res = run([str(LLVM_OBJCOPY), "--redefine-sym", "_start=_picolibc_start", str(src), str(crt)], env=env)
    if res.returncode != 0:
        print(f"picolibc-tests: ERROR: renaming crt0 {src.name}: {res.stdout}", file=sys.stderr)
        raise SystemExit(2)


def build_prelude(out_dir, variant, env):
    """Return the crt0 prelude from the node-wide build cache (m20-infra-050).

    The same two objects are needed by every per-case item; building them per
    item made 20 concurrent drivers assemble the same crt0 20 times.
    """
    src = SYSROOT / "lib" / (f"crt0-{variant}.o" if variant != "semihost" else "crt0-semihost.o")
    crt0_includes = [REPO_ROOT / "tests" / "shared" / "asm" / name
                     for name in ("machine-tiny.inc", "power_rearm.inc")]
    key, _manifest = suite_build_cache.fingerprint(
        sources=[CRT0_STUB, src] + crt0_includes,
        compilers=[LLVM_MC, LLVM_OBJCOPY],
        options=["--triple=dadao-unknown-elf", "redefine-sym _start=_picolibc_start",
                 "variant=" + variant],
        extra={"suite": "picolibc", "kind": "prelude"})
    entry = suite_build_cache.get_or_build(
        "picolibc", key,
        lambda out: _build_prelude_into(out, variant, env),
        log=lambda msg: sys.stderr.write(msg + "\n"))
    return [entry.path / f"picolibc_test_crt0.{variant}.o",
            entry.path / f"crt0-{variant}-renamed.o"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=("fast", "full"), default="full")
    ap.add_argument("--profile",
                    default=os.environ.get("DADAO_TEST_PROFILE") or "tiny",
                    choices=sorted(machine_profile.all_profiles()),
                    help="machine profile (picolibc is Tiny-only)")
    ap.add_argument("--engine", default=os.environ.get("DADAO_TEST_ENGINE")
                    or DEFAULT_ENGINE, choices=("qemu", "chipyard"),
                    help="run engine: qemu (kaiwu-tiny) or chipyard (Verilator "
                         "Tiny harness; m12-chipyard-016)")
    ap.add_argument("--chipyard", default=None,
                    help="simulator-chipyard harness binary (engine chipyard)")
    ap.add_argument("--max-cycles", dest="max_cycles", type=int,
                    default=int(os.environ.get("DADAO_CHIPYARD_MAX_CYCLES")
                                or DEFAULT_MAX_CYCLES),
                    help="+max-cycles budget; tripping it is a FAIL")
    ap.add_argument("--timeout-scale", dest="timeout_scale", type=float,
                    default=None,
                    help="multiply every per-test time budget (default: 1 for "
                         "qemu, %g for chipyard)" % DEFAULT_TIMEOUT_SCALE)
    ap.add_argument("--jobs", type=int, default=DEFAULT_JOBS)
    ap.add_argument("--work-dir", default=str(DEFAULT_WORK_DIR))
    ap.add_argument("--only", default=None, help="comma-separated test names")
    ap.add_argument("--skip", default=None,
                    help="comma-separated test names to leave out of this run")
    ap.add_argument("--list-cases", dest="list_cases", action="store_true",
                    help="print the test inventory ids (one per line) and "
                         "exit: reads the existing Meson inventory only, "
                         "nothing is configured/built/run (longrace "
                         "scheduling)")
    ap.add_argument("--json", default=None, help="write full per-test report JSON here")
    ap.add_argument("--force", "--no-reuse", dest="force", action="store_true",
                    help="re-run selected cases even when a .done verdict with "
                         "the same input fingerprint exists (alias --no-reuse)")
    ap.add_argument("--inject", action="store_true",
                    help="corrupt one expectation to make the FAIL path reachable")
    ap.add_argument("--inject-test", default="basename")
    writer_guard.add_arguments(ap)
    args = ap.parse_args()
    if args.list_cases:
        # Discovery only: the inventory is the authoritative test set the
        # Meson configuration already produced.  A missing inventory is a setup
        # error (fail closed), never a silent empty catalog.
        tests_json = TEST_BUILD / "meson-info" / "intro-tests.json"
        if not tests_json.is_file():
            print(f"picolibc-tests: ERROR: test inventory not found: "
                  f"{tests_json}\n  run the driver once (it configures Meson) "
                  f"or 'make build-picolibc'", file=sys.stderr)
            return 2
        try:
            inv, _targets = load_inventory()
        except (OSError, ValueError) as exc:
            print(f"picolibc-tests: ERROR: cannot read the test inventory: "
                  f"{exc}", file=sys.stderr)
            return 2
        if args.skip:
            dropped = set(args.skip.split(","))
            inv = [e for e in inv if e["name"] not in dropped]
        if args.only:
            wanted = set(args.only.split(","))
            inv = [e for e in inv if e["name"] in wanted]
        for entry in inv:
            print(entry["name"])
        return 0
    prof = machine_profile.load(args.profile)
    if not machine_profile.suite_enabled(prof, "unit/picolibc"):
        print("picolibc-tests: ERROR: profile %r does not run picolibc "
              "(contracts/tests-matrix.yaml)" % prof.name,
              file=sys.stderr)
        return 2

    sim = (Path(os.path.abspath(args.chipyard)) if args.chipyard
           else Path(CHIPYARD_SIM))
    need = [CLANG, CLANGXX, LLVM_MC, LLVM_OBJCOPY, LLD]
    if args.engine == "qemu":
        need.append(QEMU)
    else:
        need.append(sim)
    for tool in need:
        if not tool.exists():
            print(f"picolibc-tests: ERROR: {tool} not found — run 'make install-host'",
                  file=sys.stderr)
            return 2
    if shutil.which("meson") is None:
        print("picolibc-tests: ERROR: 'meson' not found on PATH", file=sys.stderr)
        return 2
    if not (SYSROOT / "lib" / "libc.a").is_file():
        print(f"picolibc-tests: ERROR: {SYSROOT / 'lib' / 'libc.a'} missing — run 'make build-picolibc'",
              file=sys.stderr)
        return 2

    #refuse on an active writer, then hash what we read at both ends.
    sim_md5 = chipyard_engine.md5_of(sim) if args.engine == "chipyard" else None
    if args.engine == "chipyard" and sim_md5 is None:
        print(f"picolibc-tests: ERROR: cannot read the chipyard simulator: {sim}",
              file=sys.stderr)
        return 2
    guard = writer_guard.start_guard(
        args, [str(CLANG), str(CLANGXX), str(LLVM_MC), str(LLVM_OBJCOPY),
               str(LLD), str(QEMU), str(TINY_BOOTROM),
               str(SYSROOT / "lib" / "libsemihost.a"),
               str(SYSROOT / "lib" / "libc.a"), str(PICOLIBC_LDS),
               str(SYSROOT / "lib" / "crt0-semihost.o"),
               str(SYSROOT / "lib" / "crt0-minimal.o")],
        label="picolibc_tests")

    env = dict(os.environ)
    env["PATH"] = str(TOOLCHAIN_BIN) + os.pathsep + env.get("PATH", "")
    # Configure first: the fingerprint below includes the Meson inventory
    # (intro-tests/intro-targets), which this step writes.  A fresh node would
    # otherwise key its first run on "missing" and re-run every case once.
    configure_meson(env)
    #the `.done` reuse key is the input fingerprint, identical for
    # both engines; reuse the read guard's hashes (clang is 4 GiB).
    fingerprint = input_fingerprint(args.engine, sim_md5, guard)
    inv, targets = load_inventory()

    # The chipyard engine starts the simulator with cwd=<case dir>; a relative
    # --work-dir would make every +loadmem/+semiout path relative to that dir
    # and unopenable (m20-infra-058: 140 picolibc cases blocked).  Resolve once
    # here so the ELF, the per-case dirs and _elf_running's argv needle all
    # carry the same absolute path.
    out_dir = Path(os.path.abspath(args.work_dir))
    out_dir.mkdir(parents=True, exist_ok=True)
    preludes = {
        "semihost": build_prelude(out_dir, "semihost", env),
        "minimal": build_prelude(out_dir, "minimal", env),
    }

    if args.skip:
        dropped = set(args.skip.split(","))
        inv = [e for e in inv if e["name"] not in dropped]
    if args.only:
        wanted = set(args.only.split(","))
        inv = [e for e in inv if e["name"] in wanted]
    elif args.stage == "fast":
        reps = set(representative_names(inv))
        inv = [e for e in inv if e["name"] in reps]

    scale = args.timeout_scale
    if scale is None:
        scale = DEFAULT_TIMEOUT_SCALE if args.engine == "chipyard" else 1.0
    engine_cfg = {"engine": args.engine, "sim": sim, "md5": sim_md5,
                  "max_cycles": args.max_cycles, "scale": scale}
    print(f"picolibc-tests: engine={args.engine} jobs={args.jobs} "
          f"timeout-scale={scale:g}"
          + (f" sim={sim} md5={sim_md5} max-cycles={args.max_cycles}"
             if args.engine == "chipyard" else ""))
    print("picolibc-tests: input-fingerprint=%s %s"
          % (fingerprint["digest"],
             " ".join(f"{k}={v}" for k, v in sorted(fingerprint["inputs"].items()))))

    inject_name = args.inject_test if args.inject else None
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(classify_test, e, targets, out_dir, preludes, env,
                          inject_name, engine_cfg, fingerprint["digest"],
                          args.force): e
                for e in inv}
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            row = fut.result()
            results.append(row)
            done += 1
            # One line per completed case on stderr: a long batch must be
            # observable while it runs (the table on stdout is the report).
            sys.stderr.write("  [%d/%d] %-24s %-8s cyc=%-9s rc=%-3s %s\n"
                             % (done, len(inv), row["name"], row["status"],
                                row.get("cycles") if row.get("cycles") is not None
                                else "-",
                                row.get("rc") if row.get("rc") is not None else "-",
                                (row.get("reason") or "")[:70]))
            sys.stderr.flush()

    order = {e["name"]: i for i, e in enumerate(inv)}
    results.sort(key=lambda r: order.get(r["name"], 1 << 30))
    resolve_skipped(out_dir, results, fingerprint["digest"])

    counts = {"pass": 0, "fail": 0, "excluded": 0, "blocked": 0, "skipped": 0}
    for r in results:
        counts[r["status"]] += 1

    width = max((len(r["name"]) for r in results), default=10)
    for r in results:
        print(f"  {r['name']:<{width}}  {r['suite']:<16}  {r['status']:<8}  {r['reason'][:110]}")

    print()
    print(f"picolibc-tests: stage={args.stage} engine={args.engine} "
          f"total={len(results)} pass={counts['pass']} fail={counts['fail']} "
          f"excluded={counts['excluded']} blocked={counts['blocked']} "
          f"skipped={counts['skipped']}")
    if args.engine == "chipyard":
        cyc = [r["cycles"] for r in results if r.get("cycles") is not None]
        secs = sum(r.get("seconds") or 0.0 for r in results)
        if cyc:
            print(f"picolibc-tests: chipyard cycles min={min(cyc)} "
                  f"max={max(cyc)} sum={sum(cyc)}; summed wall {secs:.1f}s; "
                  f"sim md5={sim_md5}")
    if args.json:
        json_path = Path(os.path.abspath(args.json))
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(
            {"stage": args.stage, "engine": args.engine, "counts": counts,
             "total": len(results), "inject": bool(args.inject),
             "force": bool(args.force),
             "input_fingerprint": fingerprint,
             "sim_md5": sim_md5, "max_cycles": args.max_cycles,
             "results": results}, indent=1))

    # Structural self-assertions (fail-closed, AGENTS.md Validation-script rules): every test
    # lands in exactly one bucket and the buckets sum to the live total.
    # A remaining `skipped` row means this process never observed a verdict:
    # it must not be counted as PASS (iss-m20-020), so it fails below.
    if sum(counts.values()) != len(results) or len(results) == 0:
        print("picolibc-tests: FAIL (bucket sum != total or empty inventory)", file=sys.stderr)
        return 2
    guard_ok = writer_guard.finish_guard(guard)
    if counts["fail"] > 0:
        print(f"picolibc-tests: FAIL ({counts['fail']} test(s) failed)", file=sys.stderr)
        return 1
    #a `blocked` case is a *gap*, not a skip -- the gate must not
    # report PASS while the feature it claims to cover was never exercised.
    # Structurally out-of-scope cases belong in EXCLUDED with a stated reason
    # (never a relabel of a live gap).
    if counts["blocked"] > 0:
        print(f"picolibc-tests: FAIL ({counts['blocked']} test(s) blocked -- "
              "build/run gap; coverage is incomplete)", file=sys.stderr)
        return 1
    if counts["skipped"] > 0:
        print(f"picolibc-tests: FAIL ({counts['skipped']} test(s) skipped -- "
              "another runner pool held the case and no matching .done verdict "
              "was observed; an in-flight skip must not mask PASS)",
              file=sys.stderr)
        return 1
    if not guard_ok:
        return 1
    # Anti-false-green (m12-chipyard-016): the whole batch must have run against
    # one simulator binary.
    if args.engine == "chipyard":
        md5_end = chipyard_engine.md5_of(sim)
        if md5_end != sim_md5:
            print(f"picolibc-tests: FAIL (simulator binary changed during the "
                  f"run: md5 {sim_md5} -> {md5_end})", file=sys.stderr)
            return 1
    print("picolibc-tests: PASS (fail=0, blocked=0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
