#!/usr/bin/env python3
"""llvm-test-suite user-mode runner (TESTCASES-048t; static round first).

Drives the manifest-locked ``llvm-test-suite`` corpus (``LLVM-093t``; lock
``2919e551...``, ``patchless`` -> the source tree is read-only) through the
**user-mode** (``qemu-dadao``) flow, one link mode per round
(``--link-mode static|dynamic``, no default: the two rounds are separate runs
by design, static first; ``--link-mode both`` runs static to completion and
then dynamic over the *same* enumeration snapshot, which is what the full run
uses).

Enumeration (live, never hard-coded)
------------------------------------
Scope A -- the only tree this task runs:

* ``SingleSource/Benchmarks/**/*.c``: one case per translation unit that
  carries ``main`` (upstream's ``llvm_singlesource`` builds one executable
  per source file);
* ``MultiSource/Benchmarks/**`` and ``MultiSource/Applications/**``: one case
  per **program directory** (a directory with an immediate ``*.c`` that
  defines ``main``).  The translation units of a program are upstream's own
  curated ``llvm_multisource(<target> <sources...>)`` list when the program's
  CMakeLists has one (``jpeg-6a`` -> ``cjpeg`` + the jpeg library sources,
  ``lua`` -> ``lua`` but not ``luac``, ``cfrac`` -> not ``pfactor`` ...);
  otherwise every immediate ``*.c`` of the directory.  The task book's
  shorthand "every .c in the directory" would put a *second* ``main`` on the
  link line for ``lua``/``jpeg-6a``/``cfrac`` -- a driver artefact, not a
  suite result; the curated list is upstream's own statement of the program.

Scope B -- counted only, declared not run in this task: ``SingleSource/
Regression``, ``SingleSource/UnitTests``, ``MultiSource/{UnitTests,Examples}.

Scope C -- structural exclusions with a live count and a per-entry reason:
``External/**`` (excluded by the user's 2026-10-15 ruling), non-C suffixes
(no C++ standard library in the sysroot, no Fortran front end), and
``MicroBenchmarks/**`` (live ``.c`` count, of which 0 carry ``main``).

Neither B nor C is ever counted as a pass.

Per-case pipeline::

    clang --target=dadao-unknown-elf -nostdinc <musl user headers> \
          <upstream CMake flags> -O2 -DNDEBUG -w -DSMALL_PROBLEM_SIZE \
          -c <TU>  -> <TU>.o            # one per TU of the program

    # static round: P1 musl products, lld DEFAULT base (never -T tests_freestanding_tiny.lds)
    ld.lld -o <p>.elf <musl>/lib/crt1.o <objs> \
           --start-group <musl>/lib/libc.a <clang -print-libgcc-file-name> \
           --end-group
    qemu-dadao <p>.elf <upstream RUN_OPTIONS>

    # dynamic round: P2 musl products, next round; the compile line adds
    # -fPIC (see below) but no other flag changes
    ld.lld -o <p>.elf <musl>/lib/crt1.o <objs> \
           --start-group <musl>/lib/libc.so <builtins archive> --end-group \
           -dynamic-linker /lib/ld-musl-dadao.so.1
    qemu-dadao -L <guest-root> <p>.elf <upstream RUN_OPTIONS>

The compiler-rt builtins archive is the one clang's own driver would use
(``clang -target dadao-unknown-elf -print-libgcc-file-name``; installed by
INFRA-088t) and is linked in both rounds: complex-arithmetic programs emit
``__muldc3``/``__divdc3`` calls (mandel, RSBench) that neither musl nor the
programs provide.  libc and builtins are wrapped in one lld ``--start-group``
because they reference each other.

Test glue (TESTCASES-080t, extended by TESTCASES-078t): *declared, per-case,
auditable* adaptations that live in ``toolchain/tests/tset/llvm-ts/patches/glue/`` and are
applied to the per-case run copy only -- the corpus stays ``patchless`` and the
target's semantics (byte order, ABI) are never changed.  Nothing is relaxed: the
oracle comparison stays byte-exact / md5-exact.

* ``CASE_PRNG_GLUE`` -- ``obsequi`` and ``ft`` build their entire output from
  ``random`` (obsequi: ``init.c:63srandom(1)``, ``init.c:66`` seeds the
  Zobrist tables; ft: ``graph.c:43(random + 1) % MAX_WEIGHT`` with the
  generator's *default* state, since its two-argument ``RUN_OPTIONS`` never
  reach ``ft.c:86``'s ``srandom``).  C does not specify that generator, so their
  output is libc-defined; upstream's references pin glibc's.  A host ``-O2``
  build of the unmodified corpus reproduces both references byte for byte
  (``.work/log/testcases/TESTCASES-080t-host-*.log``), i.e. the oracle is not
  stale -- musl's ``random`` is simply a different generator.  The glue
  translation unit ``glibc_prng.c`` implements glibc's exact algorithm
  (degree-31 TYPE_3 additive feedback, Schrage seeding, the 310-value warm-up,
  and glibc's "unseeded state == srandom(1)" rule) and is linked into those two
  cases ahead of ``libc.a``, so the references are reachable without weakening
  the comparison.  Its fidelity is verified independently against the host
  glibc by ``patches/glue/verify_glibc_prng.py`` (default state + 7 seeds x 100
  draws, byte-identical).
* ``CASE_LE32_INPUTS`` -- 8b10b's ``input.txt`` is a **little-endian** u32 word
  stream (calc.c's own header) and ``testbench.c:59`` reads it with
  ``fread(..., sizeof(unsigned int), ...)``, so on the big-endian target
   every word is byte-swapped and ``calc.c:170-173``'s table
  indices leave ``lookupTable5B[64]``/``lookupTable3B[16]``.  The
  glue script ``le32_to_be32.py`` rewrites the run copy of that file as the
  **same words** in big endian (pure 4-byte swap, sha256 before/after printed,
  read-back verified), and the driver then re-reads the converted file and
  checks every word's indices against the bounds declared in the case's own
  sources -- so the 65536-word stream is proven in range, not assumed.
* ``CASE_SOURCE_PATCHES`` (TESTCASES-078t) -- ``SPASS`` and ``lemon`` contain
  real C undefined behaviour that x86-64/riscv64 hide but the bank-separated
  ABI exposes (calling ``symbol_Equal(int,int)`` through a
  ``BOOL(*)(POINTER,POINTER)`` pointer; calling a pointer-parameter function
  declared with an empty parameter list as ``f(0)``).  Each case's patch is
  applied to its run copy (dry-run first; every declared file must really
  change, sha256 before/after recorded), and the *patched run copy* is what
  gets compiled; the corpus and every other compile line stay byte-identical.
  A failing or empty patch is ``blocked`` (harness gap), never a silent pass.
  The patches only restore the prototypes the corpus itself intends:
  SPASS's comparator calls the original ``symbol_Equal`` after converting the
  ``POINTER`` payload back to ``SYMBOL``; lemon's prototype makes ``0`` a null
  pointer argument.  Both references stay reachable and are reproduced
  independently: a host ``gcc`` build of the *unmodified* corpus gives SPASS
  ``b0b56c51...`` (``SPASS.reference_output.small``) and lemon
  ``8c485439...`` (``lemon.reference_output``), and so does the fixed build --
  the proof is in the TESTCASES-078t evidence run, including the finding that
  the ``74365d61...`` hash recorded in TESTCASES-069t is the same build run with
  an extra ``-DocProof`` argument that upstream's RUN_OPTIONS does not pass.

The dynamic round compiles with ``-fPIC`` (documented deviation from "same
compile section"): without it a user TU that takes the address of a libc.so
data object (``stdout``/``stderr`` -- every program that prints) needs an
``R_DADAO_COPY`` copy relocation, which lld refuses by design (contract-dynlink); measured in the pilot:
``ld.lld: error: cannot create a copy relocation for symbol 'stdout'``.
The image stays a non-PIE ``ET_EXEC`` (no ``-pie``); the flag only changes how
the data address is formed.  The static command line stays byte-identical, and
every compile command is recorded in the JSON, so the split is auditable.
Same finding as TESTCASES-047t / TESTCASES-049t (candidate (2)).

The static link line names ``libc.a`` **explicitly**: ``-L <musl>/lib -lc``
would pick ``libc.so`` from the same directory (no ``PT_INTERP``, but
``PT_DYNAMIC`` present) and ``qemu-user`` then segfaults (TESTCASES-046t /
QEMU-062t).  Base address: no ``-T``/linker script is passed, so
lld's default base is used; ``tests/ee-tiny/tests_freestanding_tiny.lds`` (``RAM ORIGIN =
the old high RAM base``) cannot be loaded by ``qemu-user`` on this 47-bit host VA.
Every image's minimum ``PT_LOAD`` and its ``PT_INTERP`` are read back from the
file (the modality is asserted, not assumed).

Run configuration (upstream CMake, parsed live)
-----------------------------------------------
Upstream's per-directory ``CFLAGS``/``CPPFLAGS``/``add_definitions`` and
``RUN_OPTIONS`` are what make a reference output reproducible (Polybench's
``-DPOLYBENCH_DUMP_ARRAYS`` + ``-DSMALL_DATASET``, Olden's small
``RUN_OPTIONS``, FreeBench's ``-DVERSION=...``, ``-fcommon`` ...).  The driver
therefore evaluates the CMake directives on the path from the tree root to
the program directory with a small, documented evaluator:

* the platform variables are pinned to this target: ``SMALL_PROBLEM_SIZE=ON``,
  ``LARGE_PROBLEM_SIZE=OFF``, ``TARGET_OS=Linux``, ``ENDIAN=big``
``ARCH=Dadao``, ``CMAKE_SYSTEM_NAME=Linux``, plus
  ``TEST_SUITE_SUPPRESS_WARNINGS=ON`` and
  ``COMPILER_HAS_NO_DEFINE_TARGET_OS_MACROS=ON``;
* ``set``/``list(APPEND|REMOVE)``/``add_definitions``/
  ``target_compile_options``/``include_directories`` and
  ``target_include_directories``/``llvm_test_data`` are tracked for ``CFLAGS``,
  ``CPPFLAGS``, ``RUN_OPTIONS``, the ``-I`` set and the run inputs; ``if``/
  ``elseif``/``else``
  support ``NOT``/``AND``/``OR``/``DEFINED``/``STREQUAL``/``MATCHES``.  An
  undefined variable is false -- CMake's own rule, not a guess;
* a construct the evaluator cannot parse makes the case **blocked**
  (``upstream CMake configuration not derivable``), never a silent
  guess-and-run;
* include paths (TESTCASES-050t): the ``-I`` set is the one upstream declares
  on the unit's CMakeLists chain (``include_directories`` /
  ``target_include_directories``), with ``${CMAKE_CURRENT_SOURCE_DIR}``
  expanded and relative entries resolved against the declaring directory.  A
  unit whose chain declares none is compiled with ``-I<unit_dir>`` (CMake's
  ``CMAKE_CURRENT_SOURCE_DIR`` view) and the record says which of the two
  applied (``cmake.include_dir_source``).  A literal ``${...}`` never reaches a
  compile line: an unexpanded variable makes the case blocked;
* the compiler line keeps upstream's global -DNDEBUG -w``. ``-Werror=
 date-time`` is *not* taken over: it is an upstream reproducibility policy
  that would turn a ``__DATE__`` use into a build error unrelated to the
  target (recorded here, no case in scope A trips it);
* ``-l<name>`` link flags from upstream are not passed: musl keeps libm
  inside ``libc.a``/``libc.so`` and the lock has no separate ``libsocket``/
  ``libnsl``; the dropped flags are recorded per case.

``RUN_OPTIONS`` is a shell fragment upstream (``< input``, quoted argument
groups, ``%S`` substitution).  It is parsed with ``shlex`` plus an explicit
``< file`` stdin redirection -- **not** run through a shell -- so the timeout
kills exactly the guest process.  Each case runs in a per-case *copy* of its
program directory, because upstream's ``WORKDIR %S`` lets programs write
their outputs next to the sources and the corpus is ``patchless``.
``llvm_test_data`` inputs are copied into that same per-case directory, the
way CMake copies them next to the executable: mediabench's ``testimg.ppm`` and
``mei16v2.m2v`` live in ``../data`` and are named relatively by ``RUN_OPTIONS``.

Independent oracle (AGENTS.md "Independent oracle")
---------------------------------------------------
The expectation comes from upstream's own reference file, never from LLVM,
QEMU or anything in this repository:

* ``reference_for`` order: ``.reference_output.small`` (the
  ``SMALL_PROBLEM_SIZE`` build) > ``.reference_output.big-endian`` (this
  machine is big-endian) > ``.reference_output``.  Upstream's
  own ``llvm_test_traditional`` uses the same precedence; the combined
  ``.<endian>-endian.<size>`` variant never exists in the locked corpus;
* a reference file is upstream's whole output *document*: the program's
  interleaved stdout+stderr plus a bare ``exit N\\n`` tail that
  ``RunSafely.sh:257`` appends (no separator -- a binary program's last byte
  is glued to ``exit``).  The comparison is **per channel** (TESTCASES-006):
  ``ref_split.py`` partitions that one document once, from the program's own
  ``fprintf(stderr, ...)`` format strings, into ``.ref.stdout`` /
  ``.ref.stderr`` under ``toolchain/tests/tset/llvm-ts/refs/`` (indexed with the
  upstream document's sha256).  The driver compares stdout against
  ``.ref.stdout`` and stderr against ``.ref.stderr``, each byte-exact, plus the
  exit code -- the two channels are never merged, so libc buffering order is
  not part of the verdict.  Three forms occur in scope A:
  - channel document (156 units): stdout/stderr compared byte-for-byte; the
    exit status comes from the reference tail;
  - a single md5 line (52 units, ``HASH_PROGRAM_OUTPUT``): a digest carries no
    bytes, so it is only a valid per-channel check when exactly one channel is
    non-empty (upstream's single stream is then that channel); with both
    channels non-empty the case is ``blocked`` (the interleaving is unknowable
    from a digest,residual);
  - a binary document (3 units, ``oggenc``/``imp``/``cjpeg``): the same
    per-channel comparison (``raw`` only records that the reference is not
    UTF-8, it does not relax the bytes);
  Upstream's ``RunSafely.sh`` points stdout and stderr at the *same* file
  (``timeit --redirect-output``, tools/timeit.c:891-894); Polybench dumps its
  arrays to ``stderr``, so its stdout channel is empty and its reference hash
  is a per-channel check;
* the reference file is named after upstream's ``TEST_NAME`` -- the
  ``llvm_multisource`` target name, which differs from the directory name for
  29 programs (``jpeg-6a`` -> ``cjpeg.reference_output``,
 ``SMALL_PROBLEM_SIZE``-era source paths ...). Reading <dir>/<dir>.
 reference_output`` would silently lose those oracles;
* no reference file (6 units): the only achievable verdict is "ran to
  completion with exit 0"; the output sha256 is recorded and the result is
  marked ``exit-only`` in the record/report.  **This is not an output
  equivalence verdict** and is counted separately (``pass_exit_only``).

Classification (counted live, never hard-coded)
-----------------------------------------------
* ``pass``        built + linked + ran; the oracle matched (see three forms
                  above), or exit 0 for the exit-only units.
* ``fail``        built + ran, the oracle did NOT match (output document /
                  md5 / exit tail mismatch).  A real defect; the first line of
                  the program's own output is recorded.
* ``known-fail``  the failure is explained by a row of the **per-case basis
                  table** (``KNOWN_FAIL_BASES``) with that row's evidence
                  recomputed live.  Two causes are admitted:
 * (``__thread``: clang ``thread-local storage is
 not supported for the current target`` / backend
                    ``GlobalTLSAddress``) -- requires a live TLS declaration
                    scan hit in the case's *own* sources **and** that exact
                    diagnostic.  Expected 0 here: the suite's C programs do not
                    use TLS.
                  *  (upstream references that encode glibc
                    semantics) -- admission is **per case, never per class**:
                    ``ISS265_ADMISSION`` is a closed table, **empty** since
                    TESTCASES-081t (ClamAV now reaches its reference through
                    the declared ``CASE_STDIO_GLUE``), and a row's live check
                    would have to hold: same size and same line multiset (only
                    order differs).  ``obsequi``/``ft`` (musl-vs-glibc
                    PRNG) were removed from this table in TESTCASES-080t: their
                    references are now reachable through the declared
                    ``CASE_PRNG_GLUE`` (see "Test glue" above), so a mismatch
                    there must stay ``fail``.
                  *  (8b10b) was removed in TESTCASES-080t: the
                    declared ``CASE_LE32_INPUTS`` endianness glue makes the
                    case reach its own reference, so no SIGSEGV row is needed.
                  No other cause is admitted (the older "sole basis ="
                  wording is superseded by INFRA-087t's per-case-evidence
                  rule; a row whose evidence does not hold leaves the case
                  ``fail``, so the round stays red).
* ``blocked``     a build/run gap prevents the case from reaching its own
                  verdict: compile/link failure, missing symbol, an image at
                  the scripted base, a wrong PT_INTERP/modality, qemu killed
                  by a host signal **that is not a forwarded guest fault**,
                  timeout (``--timeout`` seconds; the ``124``/timeout case is
                  *blocked*, never pass/fail), or non-derivable upstream CMake
                  configuration.
                  ``qemu-user`` re-raises the *target* signal as a host signal
                  (``dump_core_and_abort`` -> ``die_with_signal``), so
                  ``returncode < 0`` alone cannot tell a guest fault from an
                  emulator fault (QEMU-075t).  A host-signal death is therefore
 re-probed with -strace``: a ``--- SIGxxx {si_signo=...,
 si_code=..., si_addr=...} --- delivery line and no
                  ``QEMU internal`` means the guest ran to its own signal
                  verdict and the case is a ``fail`` (a real defect), never
                  ``blocked``.
                  ``blocked > 0 => rc = 1`` (gate rule: incomplete
                  coverage must not look green).  A completed run whose
                  oracle mismatch is caused by the platform never executing
                  the work (``PLATFORM_GAP_SIGNATURES``, live signature
                  required) is filed as ``blocked`` too, never as ``fail``.
* ``excluded``    declared up front, structural, with a reason.  Scope A's
  entries are ``MultiSource/Applications/siod`` (BSD ``d_namlen`` on a target
  without the ``linux`` predefine),
  ``MultiSource/Benchmarks/MiBench/office-ispell`` (BSD ``<sgtty.h>``, absent
  from musl and from the corpus) -- both are missing *platform APIs*, not
  missing include paths (TESTCASES-050t items 1/4) --,
  ``MultiSource/Benchmarks/Prolangs-C/archie-client`` and
  ``.../plot2fig`` (TESTCASES-081t: upstream's own CMakeLists wraps both
  targets in ``check_function_exists(re_comp HAVE_RE_COMP)``; musl has no
  BSD ``re_comp``/``re_exec``, so upstream's configuration does not build
  them for this libc), the three ``MultiSource/Benchmarks/MallocBench``
  directories upstream never adds -- ``gawk``/``make``/``p2c``
  (``MallocBench/CMakeLists.txt:1-4`` builds only ``espresso``/``gs``/
  ``cfrac``; user ruling 2026-10-27 option 1) --, and
  ``SingleSource/Benchmarks/Misc/aarch64-init-cpu-features`` (TESTCASES-077t:
  upstream builds it only under ``if(ARCH STREQUAL "AArch64")`` and only after
  ``check_symbol_exists(__init_cpu_features)``; the unit calls that AArch64
  libc entry point and reads ``__aarch64_cpu_features``).  Excluded cases are
  counted live, keep their reason in the JSON/report, and never count as a
  pass; a registry entry that no longer matches a discovered unit fails the
  census audit.  B/C are reported as counts and are **not** passes.

Per-case run timeouts (TESTCASES-050t item 2) are the ``CASE_TIMEOUTS`` table:
values measured on this host (``run_seconds`` in the JSON) plus a 120 s
margin, rounded up to the next minute, applied in addition to ``--timeout``
(effective timeout = ``max``).  ``DEFAULT_TIMEOUT`` stays at the baseline
300 s; it is not raised globally because only a handful of programs need more,
and every other case would then be able to burn that budget before a hang is
reported.  ``unix-smail`` is not in the table because it completes: measured
0.11 s in both link modes (TESTCASES-054t), far below the 300 s baseline.
``mafft``'s row was re-measured in TESTCASES-077t (the 1620 s value from
TESTCASES-050t no longer held: the case timed out in the 2026-10-27 full run).

Per-case compile-line additions (TESTCASES-077t item 2) are the ``CASE_CFLAGS``
table: the few C89-era units whose dialect upstream itself declares (or whose
code predates C99) are compiled in that dialect (``-std=gnu90`` / ``-std=gnu89``)
instead of clang's default gnu17, where their K&R definitions and implicit
declarations are hard errors.  Nothing is relaxed globally and every other
case's compile command stays byte-identical.

Every case record keeps: compile command lines, link command, run argv, work
directory, oracle file, stdout sha256 + size, min ``PT_LOAD``, ``PT_INTERP``
and the derived upstream flags -- so the report can be audited line by line.

A round's summary carries the six numbers
``total/pass/fail/known-fail/blocked/excluded``.  ``pass`` is also split into
``pass_reference`` (real oracle) and ``pass_exit_only`` (exit-only, not an
equivalence verdict).

Exit status: 0 = no ``fail`` and no ``blocked`` and the census/closure audit
holds; 1 = otherwise; 2 = setup error (missing tool / source / library
product / zero cases).

Structural closure (AGENTS.md「验证脚本反例门控」): the driver enumerates live, requires the
executed set to equal the discovered scope-A set (minus ``--only``/``--limit``
pilot selection) and prints both numbers; a silently skipped case makes the
run fail.  Counts are printed, never hard-coded.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import struct
import subprocess
import time
import sys

REPO_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
)

sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "infra"))
sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "testcases"))
sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "testcases", "lib"))
import paths as _paths  # noqa: E402
import writer_guard  # noqa: E402
import run_artifacts as _run_artifacts  # noqa: E402
import proc_reap  # noqa: E402  (TESTCASES-085t: reap qemu on external signals)
import gem5_se_engine  # noqa: E402  (GEM5-021t: second engine, driver layer)
import gem5se_ref_split_user as ref_split  # noqa: E402  (per-channel reference split, TESTCASES-006)
import suite_build_cache  # noqa: E402  (m20-infra-050: shared fpcmp cache)

TOOLCHAIN_BIN = str(_paths.host_toolchain_bin())

DEFAULT_CLANG = os.path.join(TOOLCHAIN_BIN, "clang")
DEFAULT_LDLD = os.path.join(TOOLCHAIN_BIN, "ld.lld")
DEFAULT_QEMU = os.path.join(TOOLCHAIN_BIN, "qemu-dadao")
DEFAULT_SRC = ".work/source/llvm-test-suite"
DEFAULT_MUSL = ".work/source/musl"
DEFAULT_WORK_DIR = str(_paths.test_artifacts_dir() / "llvm-ts-user")
# Baseline budget (the value TESTCASES-048t's full runs used).  It is *not*
# raised globally: only the few genuinely slow programs need more, and a global
# raise would let every other case burn that time before a hang is reported.
# The genuinely slow programs get their own measured budgets in
# ``CASE_TIMEOUTS`` instead.  ``unix-smail`` is not one of them: it completes in
# 0.11 s in both link modes (TESTCASES-054t), well inside this baseline.
DEFAULT_TIMEOUT = 300
DEFAULT_JOBS = 4
DEFAULT_GEM5_TIMEOUT = 120
BUILD_TIMEOUT = 300

# Per-case run timeouts (TESTCASES-050t, re-measured in TESTCASES-054t): six
# programs need more than the default on this host; their 300 s truncation in
# TESTCASES-048t was a timeout *setting*, not a property of the program.
# Formula (documented, not guessed):
#
#     value = ceil((measured run_seconds + 120 s margin) / 60) * 60
#
# with ``run_seconds`` measured at jobs=1 on this host (recorded per case in
# the run JSON and in CASE_TIMEOUT_BASIS below).  ``--timeout`` stays a floor:
# the effective timeout is ``max(--timeout, table value)``.  ``unix-smail`` is
# deliberately absent because it completes in 0.11 s (both link modes,
# TESTCASES-054t), far below the 300 s baseline, so it needs no entry.
CASE_TIMEOUTS = {
    "MultiSource/Applications/lemon": 480,      # 331.43 -> 451.43 -> 480
    "MultiSource/Applications/lua": 1320,       # 1141.74/1167.14 -> 1320
    "MultiSource/Benchmarks/DOE-ProxyApps-C/SimpleMOC": 480,  # 349.54 -> 480
    "MultiSource/Benchmarks/DOE-ProxyApps-C/XSBench": 720,  # 533.44/541.58 -> 720
    "MultiSource/Benchmarks/mafft": 1800,       # 1587.7/1604.3 -> 1740 -> 1800
    "MultiSource/Benchmarks/nbench": 480,       # 312.20 -> 432.20 -> 480
}

# Why the table above holds these values (quoted in the report; the measured
# seconds live in the run JSON, so this string is provenance, not a number).
CASE_TIMEOUT_BASIS = {
    "MultiSource/Applications/lemon":
        "measured run 331.43 s (guest children die of SIGSEGV; see "
        "PLATFORM_GAP_SIGNATURES) + 120 s margin, rounded up to 60 s -> 480 s",
    "MultiSource/Applications/lua":
        "measured complete run 1141.74 s (static) / 1167.14 s (dynamic) at "
        "jobs=1 + 120 s margin -> 1287.14 s, rounded up to 60 s -> 1320 s "
        "(TESTCASES-054t; both rounds PASS with the md5 oracle)",
    "MultiSource/Benchmarks/DOE-ProxyApps-C/SimpleMOC":
        "measured complete run 349.54 s + 120 s margin, rounded up to 60 s "
        "-> 480 s",
    "MultiSource/Benchmarks/DOE-ProxyApps-C/XSBench":
        "measured complete run 533.44 s (static) / 541.58 s (dynamic) at "
        "jobs=1 + 120 s margin -> 661.58 s, rounded up to 60 s -> 720 s "
        "(TESTCASES-054t; both rounds PASS, stdout byte-exact)",
    "MultiSource/Benchmarks/mafft":
        "re-measured 2026-10-27 (TESTCASES-077t): the TESTCASES-050t value of "
        "1452.82 s no longer held -- that full run truncated the case at "
        "1620 s.  Complete runs measured now: 1587.7 s (isolated, jobs=1, "
        "static) and 1604.3 s (dynamic, same round as the gate); "
        "1604.3 + 120 s margin = 1724.3 -> rounded up to 60 s = 1740 s, then "
        "raised to 1800 s (next half hour) because the 1620 s budget was "
        "already exhausted under the 09:01 full run's jobs=4 load, i.e. the "
        "120 s formula margin is consumed by load variance on this host.  The "
        "same input on the host (gcc -O2, 18.1 s, md5 identical to the "
        "upstream reference) proves the program is finite: the guest is slow "
        "(~90x), not hung, and its completed output (47567152 B, md5 == the "
        "reference) is byte-identical",
    "MultiSource/Benchmarks/nbench":
        "measured complete run 312.20 s + 120 s margin, rounded up to 60 s "
        "-> 480 s",
}

TARGET = "dadao-unknown-elf"
DYNAMIC_LINKER = "/lib/ld-musl-dadao.so.1"

# Public include set for *user* translation units (the same header view the
# sister driver tests/ee-user/run_libc_test_user.py uses, and for the
# same verified reason): musl's own build view (src/include/errno.h) maps
# ``errno`` to the hidden ``___errno_location``, which libc.a defines but
# libc.so keeps LOCAL HIDDEN -- a user TU compiled with the internal headers
# links statically and fails dynamically with ``undefined hidden symbol:
# ___errno_location``. That would be a driver include bug, not a suite result.
MUSL_USER_INCLUDE_DIRS = ("arch/dadao", "arch/generic", "obj/include",
                          "include")

# Upstream's global compiler policy (CMakeLists.txt:59-66) minus
# ``-Werror=date-time`` (see the module docstring).
BASE_CFLAGS = ("-O2", "-DNDEBUG", "-w")

# cmake/modules/TestSuite.cmake:49-50 -- the verification (not scoring) size
# knob; it changes the workload size, never the program's own verdict.
SMALL_PROBLEM_CFLAGS = ("-DSMALL_PROBLEM_SIZE",)

# Per-case compile-line additions (TESTCASES-077t item 2).  Minimal and per
# case, never global: every other case keeps a byte-identical compile command
# (the full run's per-case ``compile`` lines are recorded in the JSON, so the
# split is auditable).  Only the *dialect* a case was written in is restored;
# no diagnostic is silenced and no expectation changes.
#
#   * Burg -- MultiSource/Applications/Burg/CMakeLists.txt:7 declares
#     ``set_property(TARGET burg PROPERTY C_STANDARD 90)``; CMake maps C_STANDARD
#     90 to ``-std=gnu90`` (C_EXTENSIONS defaults to ON).  The driver does not
#     evaluate C_STANDARD, so the unit was compiled at clang's default (gnu17)
#     where be.c:333's K&R definition ``static int seminal(from, to)`` is the
#     C99 ``-Wimplicit-int`` *error* (log: be.c:335 "parameter 'to' was not
#     declared, defaults to 'int'").  Restoring the declared dialect is the
#     smallest flag that is upstream's own statement about the program.
#   * cdecl -- same cause, same upstream statement:
#     MultiSource/Benchmarks/Prolangs-C/cdecl/CMakeLists.txt:3
#     ``set_property(TARGET cdecl PROPERTY C_STANDARD 90)``; the unit was
#     compiled at gnu17 and the yacc-generated cdgram.y:1022 has the C99
#     ``-Wimplicit-int`` error.
#   * OptimizerEval -- C89-era program with no C_STANDARD declaration upstream
#     (MultiSource/Benchmarks/OptimizerEval/CMakeLists.txt: only LDFLAGS -lm +
#     NO_REFERENCE_OUTPUT): main.c:394 calls ``noisy`` before its definition
#     (no prototype anywhere), a C99 ``-Wimplicit-function-declaration`` error
#     at gnu17 and a diagnosis in the dialect the code was written for.
#     ``-std=gnu89`` is the measured minimal flag (the alternative
#     ``-Wno-error=implicit-function-declaration`` keeps a dialect the program
#     was never written for); the case then PASSes exit-only (its own
#     NO_REFERENCE_OUTPUT rule).
CASE_CFLAGS = {
    "MultiSource/Applications/Burg": ("-std=gnu90",),
    "MultiSource/Benchmarks/Prolangs-C/cdecl": ("-std=gnu90",),
    "MultiSource/Benchmarks/OptimizerEval": ("-std=gnu89",),
}

A_MULTI_TREES = ("MultiSource/Benchmarks", "MultiSource/Applications")
B_TREES = ("SingleSource/Regression", "SingleSource/UnitTests",
           "MultiSource/UnitTests", "MultiSource/Examples")
SCAN_TREES = ("SingleSource", "MultiSource", "MicroBenchmarks")
C_SUFFIXES = (".cc", ".cpp", ".cxx", ".C", ".m", ".mm",
              ".f", ".f77", ".f90", ".F", ".F90")

MAIN_RE = re.compile(r"\b(?:int|void)\s+main\s*\(")
EXIT_TAIL_RE = re.compile(rb"exit (\d+)\n$")
HEX32_RE = re.compile(r"^[0-9a-f]{32}$")

#is the only compile-time cause the per-case basis table admits; see
# ISS265_ADMISSION below for the run-time (reference portability) rows.
ISS246_ID = "compile-time TLS gap"
ISS246_PATTERNS = (
    "thread-local storage is not supported",
    "GlobalTLSAddress",
)
TLS_RE = re.compile(r"__thread|_Thread_local|\bthread_local\b")

# (user ruling 2026-10-18: known-fail).  Admission is **per case** and
# closed: only the cases named here can be reclassified, and only while that
# row's live check holds.  An unlisted failing case never reaches this table, so
# no class-wide escape hatch exists.  ``kind`` selects the check:
#   interleave -- same bytes and same line multiset, only the line order differs
#                 (upstream compares one interleaved stdout+stderr stream).
# TESTCASES-080t removed the two ``prng`` rows (obsequi, ft): their references
# are now reachable through ``CASE_PRNG_GLUE`` below, so a mismatch there is a
# real ``fail`` again and the ``prng`` evidence machinery was deleted with them.
ISS265_ID = "per-case admission"
# TESTCASES-081t emptied the table: ClamAV was its last row and now reaches
# its reference through ``CASE_STDIO_GLUE`` (glibc's 4096-byte stdout buffer),
# so the interleaving no longer differs and a mismatch there must stay
# ``fail``.  The per-case admission machinery stays in place (closed table,
# live evidence) for any future row, but admits nothing today.
ISS265_ADMISSION = {}

KNOWN_FAIL_BASES = {
    ISS246_ID: "live TLS declaration scan hit in the case's own sources + "
               "clang thread-local-storage diagnostic",
    ISS265_ID: "per-case admission table ISS265_ADMISSION (empty as of "
               "TESTCASES-081t: ClamAV now passes via CASE_STDIO_GLUE)",
}

# ---------------------------------------------------------------------------
# Test glue (TESTCASES-080t): declared, per-case, auditable adaptations applied
# to the per-case run copy / link line only.  The corpus stays ``patchless``
# and the target's own semantics (byte order, ABI) are not changed; every
# comparison stays byte-exact / md5-exact.
# ---------------------------------------------------------------------------
GLUE_DIR = os.path.join(REPO_ROOT, "toolchain", "tests", "tset", "llvm-ts",
                        "patches", "glue")

# Cases whose output is produced by ``random`` and whose upstream reference
# pins glibc's generator (see the module docstring).  The glue translation unit
# is compiled with the case's own compile line and linked ahead of ``libc.a``,
# so musl's own ``random.o`` is never pulled in.
CASE_PRNG_GLUE = {
    "MultiSource/Applications/obsequi": dict(
        source="glibc_prng.c",
        why="init.c:63 srandom(1); init.c:66 seeds the Zobrist tables with "
            "random(), so every node/cutoff counter in the reference is "
            "glibc-generator-defined"),
    "MultiSource/Benchmarks/Ptrdist/ft": dict(
        source="glibc_prng.c",
        why="graph.c:43 GET_WEIGHT = (random() + 1) % MAX_WEIGHT; the "
            "two-argument RUN_OPTIONS never reach ft.c:86's srandom(), so the "
            "default (glibc: seed 1) state defines the whole graph"),
}

# Cases whose own source contains undefined behaviour that the bank-separated
# ABI exposes but x86-64/riscv64 hide (TESTCASES-078t, user ruling 2026-10-27:
# "A: test-glue patch").  The patch is applied to the per-case run copy only;
# the corpus stays ``patchless`` and every other compile line stays
# byte-identical.  ``files`` are the unit-relative paths the patch must change:
# the driver re-checks each file's sha256 before/after, so an empty or stale
# patch is a harness error (``blocked``), never a silent pass.  The patched run
# copy (not the corpus file) is what gets compiled.
CASE_SOURCE_PATCHES = {
    "MultiSource/Applications/SPASS": dict(
        patch="spass_symbol_equal_ptr.patch",
        files=("cnf.c",),
        why="cnf.c:2760 passes (BOOL (*)(POINTER,POINTER))symbol_Equal to "
            "list_Member, but symbol_Equal is BOOL symbol_Equal(SYMBOL,SYMBOL) "
            "with SYMBOL = int (symbol.h:112/176): calling it through an "
            "incompatible function type is C11 6.5.2.2p9 undefined behaviour. "
            "clang passes the POINTER arguments in rb16/rb17 while the "
            "out-of-line callee reads rd16/rd17, so the free-variable filter "
            "compares stale values and SPASS later dereferences list_Top(NULL) "
            ".  The patch adds a comparator with the "
            "prototype list_Member declares and calls the original "
            "symbol_Equal after converting the POINTER values back to SYMBOL "
            "(semantics preserved: the list stores symbols as POINTER casts)."),
    "MultiSource/Applications/lemon": dict(
        patch="lemon_configtable_clear_prototype.patch",
        files=("lemon.c",),
        why="lemon.c:334 declares Configtable_clear with an empty parameter "
            "list (no prototype) and lemon.c:1132 calls "
            "Configtable_clear(0) with int 0; the definition "
            "(lemon.c:4839-4840) takes int(*f)(struct config *).  C11 "
            "6.5.2.2p6/p8: with no prototype 0 stays int, no pointer is "
            "formed, and the call is undefined behaviour -- on the "
            "bank-separated ABI the callee reads a stale pointer. "
            "The patch restores the prototype the source's own comment "
            "already spells out, so 0 is converted to a null pointer "
            "argument."),
}

# Cases whose upstream reference was produced with glibc's stdio buffering and
# whose *only* difference is where the buffered stdout text lands relative to
# stderr (TESTCASES-081t).  ``puts`` writes to stdout; musl gives stdio a
# 1024-byte buffer (BUFSIZ), glibc gives the redirected file a buffer of the
# file's ``st_blksize`` (4096 here), so musl flushes the first stdout block
# *before* the stderr database-age warnings while glibc flushes it at exit --
# the reference's line order.  The glue object requests glibc's buffer size
# (``setvbuf(stdout, <static 4096-byte buffer>, _IOFBF, 4096)``; musl's setvbuf
# ignores the size unless a caller buffer is supplied) in a constructor, i.e.
# it emulates the reference's libc, not a relaxed comparison.
CASE_STDIO_GLUE = {
    "MultiSource/Applications/ClamAV": dict(
        source="glibc_stdio_buffer.c",
        why="upstream's reference interleaves puts()/stdout with the stderr "
            "database-age warnings at glibc's 4096-byte stdio buffer size "
            "(st_blksize of the redirected output file); musl's 1024-byte "
            "BUFSIZ flushes the first stdout block before those warnings, "
            "which moves only the 'Initializing the engine' line to the top "
            "while the bytes and line multiset stay identical.  "
            "The constructor asks for the reference's buffer size so the "
            "interleaving is reproduced without weakening the byte-exact "
            "comparison."),
}

# Cases whose data file is a little-endian u32 word stream read by
# ``fread(..., sizeof(unsigned int), ...)`` on a big-endian target.
CASE_LE32_INPUTS = {
    "MultiSource/Benchmarks/VersaBench/8b10b": dict(
        file="input.txt",
        why="testbench.c:59 fread(theInputArray, numberOfWords, "
            "sizeof(unsigned int), ...) reads host-order words; the corpus "
            "file is little-endian (calc.c's header) and the target is "
            "big-endian, so the run copy is rewritten as the "
            "same words in big endian"),
}
# Table declarations read from the case's own sources: name -> bound.
B10B_TABLE_RE = re.compile(r"\b(lookupTable5B|lookupTable3B)\s*\[\s*(\d+)\s*\]")

# Programs upstream does not add under ``SMALL_PROBLEM_SIZE`` (its tree
# CMakeLists guards the ``add_subdirectory`` with ``if(NOT DEFINED
# SMALL_PROBLEM_SIZE)): the task book's scope A is "every program directory",
# so they stay in the set and are run; the note keeps the deviation auditable.
UPSTREAM_SMALL_PRUNE = {
    "MultiSource/Applications/lua":
        "upstream skips this program when SMALL_PROBLEM_SIZE is defined "
        "(MultiSource/Applications/CMakeLists.txt: 'if(NOT DEFINED "
        "SMALL_PROBLEM_SIZE) add_subdirectory(lua)'); kept in scope A per the "
        "task book's program-directory rule and run anyway",
    "MultiSource/Benchmarks/mafft":
        "upstream skips this program when SMALL_PROBLEM_SIZE is defined "
        "(MultiSource/Benchmarks/CMakeLists.txt: 'if(NOT DEFINED "
        "SMALL_PROBLEM_SIZE) add_subdirectory(mafft)'); kept in scope A per "
        "the task book's program-directory rule and run anyway",
}

# Upstream's Polybench template lives under SingleSource/Benchmarks but
# ``Polybench/utilities/`` has no CMakeLists.txt, so upstream never builds it.
# The book's enumeration rule (".c with main under SingleSource/Benchmarks")
# counts it; it is executed and its result reported like any other case.
POLYBENCH_TEMPLATE = "SingleSource/Benchmarks/Polybench/utilities/template-for-new-benchmark"

# Declared structural exclusions inside the enumerated scope-A set
# (TESTCASES-050t item 4).  Only causes that cannot be fixed on the driver
# side belong here -- a missing *path* is a driver bug (see the include
# mechanism below), a missing *platform API* is not.  Each entry needs a
# reason that names the corpus source and the platform fact; the corpus and
# the headers are read-only (patchless), so no shim is added.
STRUCTURAL_EXCLUSIONS = {
    "MultiSource/Applications/siod":
        "siod's slibu.c:733 selects ``namlen = r->d_namlen`` in its BSD "
        "branch (``#if defined(sun) || defined(sgi) || defined(linux)`` is "
        "false) -- ``linux``/``unix`` are GCC/clang *host* predefines that "
        "this bare-metal target does not have (clang -target "
        "dadao-unknown-elf -dM: no linux/unix/__linux__), so the branch "
        "cannot be selected without adding a macro upstream never sets; "
        "musl's struct dirent (arch/generic/bits/dirent.h:5) has no "
        "``d_namlen`` field at all.  Corpus and headers are read-only, so "
        "the case is excluded with this reason instead of patched.",
    "MultiSource/Benchmarks/MiBench/office-ispell":
        "office-ispell's term.c:91 includes <sgtty.h>, the BSD terminal "
        "interface header (sgtty/gtty).  musl has no such header and the "
        "locked corpus does not ship one either (no sgtty.h under "
        "MultiSource/Benchmarks/MiBench/office-ispell), so this is a missing "
        "*platform API*, not a missing include path: no -I can supply it.  "
        "The case is excluded with this reason; no shim header is added "
        "(corpus is patchless, task book forbids a fake header).",
    # TESTCASES-081t: both Prolangs-C units are guarded by upstream's own
    # ``check_function_exists(re_comp)`` -- the BSD regex entry points are not
    # a platform API this libc provides, so upstream's configuration does not
    # build these targets here (the reason is the CMake source line, not a
    # driver limitation).  Keeping them ``blocked`` would report a missing
    # platform API as an unfinished harness item forever; the CMake guard is
    # the upstream statement that the unit does not apply to this target.
    "MultiSource/Benchmarks/Prolangs-C/archie-client":
        "upstream guards the target itself: Prolangs-C/archie-client/"
 "CMakeLists.txt:4 calls ``check_function_exists(re_comp "
 "HAVE_RE_COMP) and :15 wraps both ``llvm_multisource(archie)`` and "
        "the ``target_include_directories()`` providing <copyright.h> in "
        "``if(HAVE_RE_COMP)``.  musl provides no re_comp/re_exec (the BSD "
        "regex API; absent from its headers and libc), so upstream's own "
        "configuration never builds this target for this libc -- the link "
        "stops at ``undefined symbol: re_comp`` only because the driver "
        "enumerates the program directory directly.  The corpus' regex.c "
        "implements re_comp only under NOREGEX, which pmachine.h defines for "
        "legacy platforms only (u3b2/hpux/ISC/CUTCP/OS2/MSDOS), not Linux.  "
        "Excluded with this CMake evidence; no stub is invented.",
    "MultiSource/Benchmarks/Prolangs-C/plot2fig":
        "upstream guards the target itself: Prolangs-C/plot2fig/"
 "CMakeLists.txt:2 calls ``check_function_exists(re_comp "
 "HAVE_RE_COMP) and :5 wraps ``llvm_multisource(plot2fig)`` in "
        "``if(HAVE_RE_COMP)``.  musl has no re_comp/re_exec (BSD regex API), "
        "so upstream's own configuration does not build this target on this "
        "libc.  The driver's program-directory enumeration still counts it, "
        "which is why the link reported ``undefined symbol: re_comp``.  "
        "Excluded with this CMake evidence; no stub is invented.",
    # TESTCASES-081t (user ruling 2026-10-27, option 1): gawk/make/p2c are
    # program directories the locked corpus never adds to the build.  Upstream's
    # own MallocBench/CMakeLists.txt builds exactly espresso (1), gs (2) and
    # cfrac (3-5); there is no add_subdirectory(gawk|make|p2c) anywhere in the
    # tree.  Their per-directory CMakeLists.txt files are dead entries, so the
    # references/exit-only rules were never exercised upstream and the corpus
    # defects below are corpus-level, not DADAO results.
    "MultiSource/Benchmarks/MallocBench/gawk":
        "upstream never builds this program directory: "
        "MultiSource/Benchmarks/MallocBench/CMakeLists.txt:1-4 adds exactly "
        "``espresso`` (:1), ``gs`` (:2) and ``cfrac`` (:4, guarded at :3-5); "
        "there is no ``add_subdirectory(gawk)``.  The unit's own "
        "CMakeLists.txt is therefore a dead corpus entry.  Its bundled "
        "regex.c also fails on any bracket pattern on this 64-bit target "
        "('Regular expression too big' for ``^[a]+$``, reproduced with a "
        "host gcc build of the unmodified corpus), i.e. a corpus defect that "
        "upstream's build never exercised.  Excluded with the upstream CMake "
        "source as evidence; no stub or diagnostic relaxation is added.",
    "MultiSource/Benchmarks/MallocBench/make":
        "upstream never builds this program directory: "
        "MultiSource/Benchmarks/MallocBench/CMakeLists.txt:1-4 adds exactly "
        "``espresso`` (:1), ``gs`` (:2) and ``cfrac`` (:4, guarded at :3-5); "
        "there is no ``add_subdirectory(make)``.  The unit's own "
        "CMakeLists.txt is a dead corpus entry, and the corpus lacks the "
        "``glob/glob.h`` that read.c:30 includes on non-glibc systems (the "
        "directory is not shipped) and uses glibc-only ``sys_siglist`` "
        "(job.c:136, enabled by the CMake ``-DHAVE_SIGLIST``).  Excluded with "
        "the upstream CMake source as evidence; no fake header/stub is added.",
    "MultiSource/Benchmarks/MallocBench/p2c":
        "upstream never builds this program directory: "
        "MultiSource/Benchmarks/MallocBench/CMakeLists.txt:1-4 adds exactly "
        "``espresso`` (:1), ``gs`` (:2) and ``cfrac`` (:4, guarded at :3-5); "
        "there is no ``add_subdirectory(p2c)``.  The unit's own CMakeLists.txt "
        "is a dead corpus entry, and the corpus ships no ``p2crc``: p2c's "
        "initrc() (trans.c:92-113) zeroes every 'C' name, so FORNAME is empty "
        "and maketempvar (decl.c:5338) loops generating names forever (host "
        "gdb stack and a 300 s timeout reproduce it).  Excluded with the "
        "upstream CMake source as evidence; no config file or code patch is "
        "invented.",
    # TESTCASES-077t item 1: the corpus' *architecture-specific* unit.  Not a
    # DADAO semantic result -- upstream itself does not build this file for any
    # other architecture.
    "SingleSource/Benchmarks/Misc/aarch64-init-cpu-features":
        "AArch64-only runtime-feature probe, and upstream only builds it for "
        "ARCH=AArch64: SingleSource/Benchmarks/Misc/CMakeLists.txt:37 selects "
        "the branch with ``if(ARCH STREQUAL \"AArch64\")`` and :45-51 appends "
        "the source only after ``check_symbol_exists(__init_cpu_features ...)`` "
        "succeeds (Darwin: :38-44 ``__init_cpu_features_resolver``); for "
        "ARCH=Dadao upstream's own configuration never adds it to the target.  "
        "The unit itself is unimplementable off AArch64: "
        "aarch64-init-cpu-features.c:3-5 declares "
        "``extern struct { ... } __aarch64_cpu_features;`` and :7-11 defines "
        "RUNTIME_INIT as ``__init_cpu_features_resolver``/``__init_cpu_features``, "
        "so at :13/:17-25 it calls that AArch64 libc entry point and reads the "
        "AArch64 feature word.  Neither the symbol nor the struct exists for "
        "dadao-unknown-elf (no AArch64 libc; musl/dadao has no "
        "__init_cpu_features), which is the recorded link failure "
        "``ld.lld: error: undefined symbol: RUNTIME_INIT`` -- a missing "
        "*platform ABI*, not a missing path or a compiler defect.  Excluded "
        "with this reason instead of patched (corpus is patchless); the "
        "upstream reference output is not a verdict for this target.",
}

# Dynamic round only (TESTCASES-049t, candidate (2), the same finding
# tests/ee-user/run_libc_test_user.py records): a user TU that takes the
# address of a libc.so data object (``stdout``/``stderr``/``environ`` -- every
# program that prints) otherwise needs an ``R_DADAO_COPY`` copy relocation,
# which lld refuses by design (contract-dynlink):
#   ld.lld: error: cannot create a copy relocation for symbol 'stdout':
#   R_DADAO_COPY is not emitted by this implementation ...
# With -fPIC the data address is formed through the GOT and the image stays a
# plain non-PIE ET_EXEC (no -pie).  The static round is untouched, so its
# command line stays byte-identical; every compile command is recorded per
# case, so the split is auditable.
DYNAMIC_USER_CFLAGS = ("-fPIC",)

# Per-case run preparation that upstream performs through CMake custom
# commands (documented; not a general generator framework).  sqlite3's
# CMakeLists builds ``${CMAKE_CURRENT_BINARY_DIR}/test15.sql`` by running
# ``${TCL_TCLSH} smalltest.tcl`` before the test; the tcl script also writes
# test1.sql..test5.sql, which ``commands`` reads.  Without it the program
# cannot reach its own verdict ("can't open test1.sql"), which would be a
# harness artefact, not a suite result.
CASE_PREPARE = {
    "MultiSource/Applications/sqlite3": (
        ["tclsh", "smalltest.tcl"],
        "upstream CMake runs ${TCL_TCLSH} smalltest.tcl (SMALL_PROBLEM_SIZE) "
        "to generate test1.sql..test5.sql before the test"),
    # lua's CMakeLists declares an add_custom_command/target (lua_input) that
    # copies bench/test/input + *.lua into the binary dir and runs
    # generate_inputs.sh, which *generates* the large inputs
    # (moments-input400000.txt, regexmatch-input2000.txt, wc-input3000.txt ...).
    # Without it alltests.lua aborts at bench/moments.lua with
    # "input/moments-input400000.txt: No such file or directory" -- an
    # upstream-build artefact, not a program result (TESTCASES-050t).
    "MultiSource/Applications/lua": (
        ["sh", "generate_inputs.sh"],
        "upstream's lua_input custom command runs generate_inputs.sh in the "
        "build dir to generate input/moments-input400000.txt and the other "
        "large benchmark inputs"),
}

# Directories the program expects beside its sources but never names on the
# command line: JM/lencod reads ``data/encoder_small.cfg``, whose
# ``ReconFile``/``OutputFile`` are ``Output/test_rec.yuv``/``Output/test.264``
# (encoder_small.cfg:18-19) and opens them without creating ``Output/``.
# Upstream's ``WORKDIR %S`` runs the binary in a copy of the program directory
# of a build tree where that directory exists, so it has to be pre-created in
# the per-case copy; without it the case fails for a missing directory, not
# because of the code under test.  The table is deliberately
# per-case -- no config-file parser -- and names exactly the relative path the
# corpus declares.
CASE_PREPARE_DIRS = {
    "MultiSource/Applications/JM/lencod": ("Output",),
}

# Root-cause notes for non-pass cases (documentation only -- the class is still
# decided by the oracle/classification rules above).
CASE_NOTES = {
    "MultiSource/Benchmarks/Prolangs-C/archie-client":
        "upstream guards the target: CMakeLists.txt:4 "
        "``check_function_exists(re_comp HAVE_RE_COMP)`` and :15 "
        "``if(HAVE_RE_COMP)`` around llvm_multisource(archie) + "
        "target_include_directories(); musl provides no re_comp/re_exec, so "
        "upstream does not build it for this libc (TESTCASES-081t: recorded as "
        "a declared exclusion, see STRUCTURAL_EXCLUSIONS).",
    "SingleSource/Benchmarks/Misc/aarch64-init-cpu-features":
        "AArch64-only test: it calls __init_cpu_features and reads "
        "__aarch64_cpu_features, runtime symbols only AArch64's libc provides; "
        "upstream adds the file to the target only when "
        "check_symbol_exists(__init_cpu_features) succeeds.  Not buildable "
        "for dadao-unknown-elf.",
    "MultiSource/Applications/ClamAV":
        "TESTCASES-081t: the reference's first line order is glibc stdio "
        "buffering, not program behaviour.  cli_dbgmsg -> puts() (stdout, "
        "libclamav_others.c:112-116) while the database-age warnings go to "
        "stderr; glibc buffers the redirected stdout at the file's "
        "st_blksize (4096) and flushes at exit, musl at its 1024-byte BUFSIZ "
        "and flushes earlier.  CASE_STDIO_GLUE's constructor requests the "
        "glibc size, so the byte-exact comparison reaches the reference.",
}

# Run-completion gaps that make a *completed* run unable to reach the case's
# own verdict: the program runs and exits, but the work itself never executes.
# Same idea as run_libc_test_user_suite.py's gap signatures, but keyed per case
# because the evidence is a corpus-specific diagnostic.  An entry is used only
# when its live signature is actually present in the run output; without it the
# case keeps the oracle's verdict (``fail``).  A gap can be a platform defect
# or corpus-level undefined behaviour that only manifests on this ABI; the
# per-case reason carries the attribution.
PLATFORM_GAP_SIGNATURES = {
    # TESTCASES-078t removed lemon's row: its root cause (the missing
    # Configtable_clear prototype) is now fixed by the declared
    # ``CASE_SOURCE_PATCHES`` source glue, so the "Error while running on:"
    # signature can no longer legitimately appear -- if it does, the case must
    # be a real ``fail``, not a blocked gap.
}

# Cases whose host-signal death is a known qemu defect (reason pointer).  A
# forwarded guest fault is *not* one of these: it is classified ``fail`` by the
# ``-strace`` probe in ``guest_signal_probe`` (QEMU-075t criterion).
QEMU_SIGNAL_ISSUES = {
}

# Attributions for guest faults, documentation only -- the class is decided by
# the forwarded-signal probe.  Each entry records what TESTCASES-069t determined
# (the gdb/-strace/disassembly evidence is in .work/log/testcases).
GUEST_FAULT_NOTES = {
    "MultiSource/Applications/SPASS":
        "corpus undefined behaviour exposed by the bank-separated ABI: "
        "cnf.c:2760 calls list_Member(Symbols, ..., "
        "(BOOL (*)(POINTER,POINTER))symbol_Equal) while symbol_Equal is "
        "int symbol_Equal(int,int).  clang passes the two POINTER arguments in "
        "rb16/rb17 (contract-abi), the out-of-line symbol_Equal "
        "reads rd16/rd17 (SPASS.elf: call at 0x510fc, callee 0x46758), so the "
        "free-variable filter compares stale data-register values and the "
        "skolemization bookkeeping diverges from the intended set (host "
        "x86-64, where ints and pointers share one register file, completes; "
        "both -O0 and -O2 DADAO builds diverge identically).  Same class as "
        "the lemon undefined-behaviour class; guest SIGSEGV at list_Top(NULL) is the symptom, not "
        "the cause.  TESTCASES-078t fixes this UB through the declared "
        "``CASE_SOURCE_PATCHES`` glue (``cnf.c`` comparator wrapper); a guest "
        "fault seen from now on is a different defect.",
    "MultiSource/Benchmarks/MiBench/consumer-typeset":
        "corpus does not check catopen() failure: z01.c:229 stores the result "
        "in MsgCat and z01.c:856 calls catclose(MsgCat) unconditionally.  The "
        "catalog does not exist in the guest (-strace: "
        "openat(\"lout.lib/locale/C/LC_MESSAGES/errors.C\") = -1 ENOENT), so "
        "musl's catopen returns (nl_catd)-1 (POSIX), and musl's catclose has "
        "no -1 guard: it dereferences map+8, i.e. address 0x7 (guest SIGBUS). "
        "glibc's catclose((nl_catd)-1) returns -1/EBADF (live probe on this "
        "host), which is why the upstream reference was produced without a "
        "crash.  Corpus error-ignoring call + musl-vs-glibc difference; not "
        "qemu instruction semantics and not a backend miscompile.",
}

# Machine-fault exits (spec/Kaiwu): monitor 0xC0-0xFF (run mode +
# cause index) and other cfx 0x80-0xBF (cfxHA).
#
# Only the cfx resources SEE defines can be an "other cfx" target
# (spec/DADAO-12 §1: 0-5, 15, 32, 33, 61-63); 6-14, 16-31, 34-60 are
# reserved and a reserved cfxha never names an exception target.  A
# full-range table would invent CFX6..CFX14/CFX16..CFX31/CFX34..CFX60
# faults, and 0x8D (cfxHA 13) is also the Linux 128+SIGPIPE status gem5 SE
# uses for a guest killed by an uncaught signal (ISS-m21-010).  Signal
# deaths are recognised from the simulator log first
# (``guest_signal_death``), so a real CFX status keeps its name.
_OTHER_CFX_HA = frozenset((0, 1, 2, 3, 4, 5, 15, 32, 33, 61, 62, 63))

_MONITOR_FAULT_NAMES = {
    0: "CFXTRAP", 1: "CFXMEM", 2: "CFXREG", 3: "CFXESC", 7: "CFXPERM",
    8: "ILLI", 9: "UNDI", 10: "RASOF", 11: "RASUF", 12: "MALIGN",
    13: "IALIGN",
}
FAULT_NAMES = {0xC0 | (mode << 4) | idx: name
               for mode in range(4)
               for idx, name in _MONITOR_FAULT_NAMES.items()}
FAULT_NAMES.update({code: "CFX%d" % (code & 0x3F)
                    for code in range(0x80, 0xC0)
                    if (code & 0x3F) in _OTHER_CFX_HA})

#: gem5 SE ends a guest whose last process took an uncaught fatal signal
#: with the Linux 128+signo status and names the signal in the log.
GUEST_SIGNAL_RE = re.compile(
    r"DADAO SE: signal (\d+) terminates the guest \(default action\)")


def guest_signal_death(sim_log, rc):
    """Signal number when ``rc`` is the SE ``128+signo`` guest-death status.

    ``sim_log`` may be a path (gem5 SE engine stores the file name) or raw
    text; both are accepted, a missing/unreadable log is "no evidence".
    Only the *last* signal-termination line can explain the final status.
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


def exit_code_note(rc, sim_log):
    """Attribution for a 128..192 exit: signal death vs machine fault.

    Returns ``""`` when the exit code is not in the machine-fault/signal
    window, so callers can append it unconditionally.
    """
    signal = guest_signal_death(sim_log, rc)
    if signal is not None:
        return f"guest died from signal {signal}"
    if rc in FAULT_NAMES:
        return f"machine fault {FAULT_NAMES[rc]} (0x{rc:02X})"
    if rc > 128:
        sig = rc - 128
        if sig <= 64:
            return f"guest died from signal {sig}"
        return f"guest exit 0x{rc:02X} (unrecognised machine-fault code)"
    return ""

# The scripted base of tests/ee-tiny/tests_freestanding_tiny.lds.
SCRIPTED_BASE = 0xFC0000000000

PT_LOAD = 1
PT_DYNAMIC = 2
PT_INTERP = 3


class SetupError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def abspath(path: str) -> str:
    return path if os.path.isabs(path) else os.path.join(REPO_ROOT, path)


def run_bytes(cmd, timeout=None, cwd=None, stdin_path=None):
    """Run cmd; return (rc, stdout_bytes, stderr_bytes, timed_out).

    ``timed_out`` is True when the timeout fired (the process group is killed,
    so the guest itself dies, not only a wrapper); ``rc`` is then the killed
    process' return code and must not be interpreted as a program verdict.
    """
    stdin = subprocess.DEVNULL
    if stdin_path:
        stdin = open(stdin_path, "rb")
    try:
        proc = proc_reap.popen_tracked(cmd, cwd=cwd, stdin=stdin,
                                       stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE,
                                       start_new_session=True)
    except OSError as exc:
        if stdin_path:
            stdin.close()
        return 127, b"", str(exc).encode(), False
    try:
        out, err = proc.communicate(timeout=timeout)
        timed = False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        out, err = proc.communicate()
        timed = True
    finally:
        proc_reap.release(proc)
        if stdin_path:
            stdin.close()
    return proc.returncode, out, err, timed


def run_channels(cmd, outdir, timeout=None, cwd=None, stdin_path=None):
    """Run cmd with guest fd1 and fd2 captured to SEPARATE files.

    The two channels are never merged: ``stdout.out`` and ``stderr.out`` are
    compared against the matching reference channels byte for byte
    (TESTCASES-006).  Mixing them with ``2>&1`` would make the verdict depend
    on libc buffering order, which is not ISA behaviour.

    Returns (rc, stdout_bytes, stderr_bytes, timed_out); rc is None on
    timeout.
    """
    out_path = os.path.join(outdir, "stdout.out")
    err_path = os.path.join(outdir, "stderr.out")
    stdin = subprocess.DEVNULL
    if stdin_path:
        stdin = open(stdin_path, "rb")
    proc = None
    try:
        with open(out_path, "wb") as out, open(err_path, "wb") as err:
            proc = proc_reap.popen_tracked(cmd, cwd=cwd, stdin=stdin,
                                           stdout=out, stderr=err,
                                           start_new_session=True)
            try:
                proc.wait(timeout=timeout)
                timed = False
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
                proc.wait()
                timed = True
    except OSError as exc:
        return 127, str(exc).encode(), b"", False
    finally:
        if proc is not None:
            proc_reap.release(proc)
        if stdin_path:
            stdin.close()
    with open(out_path, "rb") as fh:
        out = fh.read()
    with open(err_path, "rb") as fh:
        err = fh.read()
    return proc.returncode, out, err, timed


def build_fpcmp(suite_root: str, work_dir: str):
    """Build upstream's own fpcmp (host tool) from the locked corpus.

    ``llvm_test_traditional`` compares with ``${FPCMP}`` and adds ``-r``/``-a``/
    ``-i`` when the program's CMake sets the tolerance knobs.  Reusing the
    corpus' ``tools/fpcmp.c`` keeps the comparison exactly upstream's instead
    of a re-implementation.
    """
    source = os.path.join(suite_root, "tools", "fpcmp.c")
    if not os.path.isfile(source):
        return None, "tools/fpcmp.c missing from the corpus"
    cc = shutil.which("cc") or shutil.which("gcc")
    if not cc:
        return None, "host cc/gcc not found"

    def build(outdir):
        out = os.path.join(str(outdir), "fpcmp")
        rc, _o, err_b, timed = run_bytes(
            [cc, "-O2", "-o", out, source, "-lm"], timeout=120)
        if timed or rc != 0:
            raise RuntimeError("fpcmp build failed rc=%s: %s"
                               % (rc, err_b.decode("utf-8", "replace")[:160]))

    key, _manifest = suite_build_cache.fingerprint(
        sources=[source], compilers=[cc], options=["-O2", "-lm"],
        extra={"suite": "llvm-ts", "kind": "fpcmp"})
    try:
        entry = suite_build_cache.get_or_build(
            "llvm-ts", key, build,
            log=lambda msg: sys.stderr.write(msg + "\n"))
    except RuntimeError as exc:
        return None, str(exc)
    return str(entry.path / "fpcmp"), ""


def require_file(path: str, what: str) -> None:
    if not os.path.isfile(path):
        raise SetupError(f"{what} not found: {path}")


def require_exec(path: str, what: str) -> None:
    if not (os.path.isfile(path) and os.access(path, os.X_OK)):
        raise SetupError(f"{what} not executable: {path}")


def read_text(path: str) -> str:
    with open(path, "r", errors="replace") as fh:
        return fh.read()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def first_tool_error(stderr: str) -> str:
    for line in stderr.splitlines():
        if "error:" in line or "undefined symbol" in line:
            return line.strip()
    for line in stderr.splitlines():
        if line.strip():
            return line.strip()
    return "(no stderr)"


def first_output_line(stdout: bytes, stderr: bytes) -> str:
    for blob in (stdout, stderr):
        text = blob.decode("utf-8", errors="replace")
        for line in text.splitlines():
            if line.strip():
                return line.strip()[:240]
    return "(no output)"


def elf_program_headers(path: str):
    """Minimal ELF64 big-endian program-header reader (independent of QEMU)."""
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:4] != b"\x7fELF":
        raise ValueError(f"{path}: not an ELF file")
    if data[4] != 2 or data[5] != 2:
        raise ValueError(f"{path}: expected ELFCLASS64/ELFDATA2MSB, "
                         f"got class={data[4]} data={data[5]}")
    (e_phoff,) = struct.unpack_from(">Q", data, 32)
    (e_phentsize, e_phnum) = struct.unpack_from(">HH", data, 54)
    phdrs = []
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        p_type, _p_flags, p_offset, p_vaddr, _p_paddr, p_filesz, p_memsz, \
            _p_align = struct.unpack_from(">IIQQQQQQ", data, off)
        phdrs.append(dict(type=p_type, offset=p_offset, vaddr=p_vaddr,
                          filesz=p_filesz, memsz=p_memsz))
        if p_type == PT_INTERP:
            phdrs[-1]["interp"] = data[p_offset:p_offset + p_filesz]
    return phdrs


def min_pt_load(path: str) -> int:
    return min(p["vaddr"] for p in elf_program_headers(path)
               if p["type"] == PT_LOAD)


def pt_interp(path: str) -> bytes:
    for p in elf_program_headers(path):
        if p["type"] == PT_INTERP:
            return p.get("interp", b"")
    return b""


def has_pt_dynamic(path: str) -> bool:
    return any(p["type"] == PT_DYNAMIC for p in elf_program_headers(path))


# ---------------------------------------------------------------------------
# upstream CMake: a small, documented evaluator (CFLAGS/CPPFLAGS/RUN_OPTIONS)
# ---------------------------------------------------------------------------
CMAKE_ARG_RE = re.compile(r'"(?:[^"\\]|\\.)*"|\(|\)|[^\s()]+')
CMAKE_CMD_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)\s*$", re.S)
CMAKE_VAR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
FALSE_CONSTANTS = {"", "0", "OFF", "NO", "FALSE", "N", "IGNORE", "NOTFOUND"}

CMAKE_PLATFORM_VARS = {
    "SMALL_PROBLEM_SIZE": ["ON"],
    "LARGE_PROBLEM_SIZE": ["OFF"],
    "TARGET_OS": ["Linux"],
    "ENDIAN": ["big"],
    "ARCH": ["Dadao"],
    "CMAKE_SYSTEM_NAME": ["Linux"],
    "TEST_SUITE_SUPPRESS_WARNINGS": ["ON"],
    "TEST_SUITE_BENCHMARKING_ONLY": ["OFF"],
    "COMPILER_HAS_NO_DEFINE_TARGET_OS_MACROS": ["ON"],
}


def strip_cmake_comment(line: str) -> str:
    out, quote = [], False
    for ch in line:
        if ch == '"':
            quote = not quote
        if ch == "#" and not quote:
            break
        out.append(ch)
    return "".join(out)


def cmake_commands(text: str):
    """Yield (command, args_string) for each logical CMake command.

    Commands may span lines (ClamAV's multi-line source list, multi-line
    ``set``); the parenthesis depth tells us when the command ends.
    """
    buf, depth = "", 0
    for raw in text.splitlines():
        line = strip_cmake_comment(raw).strip()
        if not buf and not line:
            continue
        buf = (buf + " " + line).strip() if buf else line
        depth += line.count("(") - line.count(")")
        if depth <= 0:
            m = CMAKE_CMD_RE.match(buf)
            if m:
                yield m.group(1).lower(), m.group(2)
            buf, depth = "", 0
    if buf:
        m = CMAKE_CMD_RE.match(buf)
        if m:
            yield m.group(1).lower(), m.group(2)


def cmake_tokens(args: str):
    """Split a CMake argument list the way CMake stores the values.

    A wholly quoted argument (``"-n 30 15 30"``) loses its quotes; quotes
    embedded in an unquoted argument (``-DVERSION="1.00"``) are kept -- that
    is what CMake itself does (verified with cmake 3.28 against this suite's
    FreeBench directive).
    """
    tokens = []
    for token in CMAKE_ARG_RE.findall(args):
        if len(token) >= 2 and token.startswith('"') and token.endswith('"'):
            token = token[1:-1]
        tokens.append(token)
    return tokens


def expand_cmake_arg(arg: str, variables) -> list:
    """CMake unquoted ``${VAR}`` expansion: a list becomes several arguments."""
    if "${" not in arg:
        return [arg]
    value = CMAKE_VAR_RE.sub(
        lambda m: ";".join(variables.get(m.group(1), [])), arg)
    return value.split(";")


def cmake_truth(value: str) -> bool:
    return value.upper() not in FALSE_CONSTANTS


class _CondParser:
    """Recursive-descent evaluator for the CMake condition subset in use."""

    def __init__(self, tokens, variables):
        self.tokens = tokens
        self.pos = 0
        self.vars = variables

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self):
        value = self.or_expr()
        if self.pos != len(self.tokens):
            raise ValueError(f"trailing tokens: {self.tokens[self.pos:]}")
        return value

    def or_expr(self):
        value = self.and_expr()
        while self.peek() is not None and self.peek().upper() == "OR":
            self.take()
            rhs = self.and_expr()
            value = value or rhs
        return value

    def and_expr(self):
        value = self.unary()
        while self.peek() is not None and self.peek().upper() == "AND":
            self.take()
            rhs = self.unary()
            value = value and rhs
        return value

    def unary(self):
        tok = self.peek()
        if tok is None:
            raise ValueError("unexpected end of condition")
        if tok.upper() == "NOT":
            self.take()
            return not self.unary()
        if tok.upper() == "DEFINED":
            self.take()
            name = self.take().strip('"')
            return name in self.vars
        return self.comparison()

    def atom_value(self):
        tok = self.take()
        if tok == "(":
            value = self.or_expr()
            self.take()  # ')'
            return "1" if value else "0"
        if tok.startswith('"') and tok.endswith('"'):
            return tok[1:-1]
        return ";".join(self.vars.get(tok, []))

    def comparison(self):
        left = self.atom_value()
        tok = self.peek()
        if tok is not None and tok.upper() in ("STREQUAL", "MATCHES", "EQUAL"):
            op = self.take().upper()
            right = self.atom_value()
            if op == "STREQUAL":
                return left == right
            if op == "MATCHES":
                return re.search(right, left) is not None
            try:
                return float(left) == float(right)
            except ValueError:
                return False
        return cmake_truth(left)


def eval_cmake_condition(expr: str, variables) -> bool:
    expanded = CMAKE_VAR_RE.sub(
        lambda m: ";".join(variables.get(m.group(1), [])), expr)
    tokens = [t for t in CMAKE_ARG_RE.findall(expanded) if t]
    return _CondParser(tokens, variables).parse()


class CMakeConfig:
    """Derived per-program upstream build/run configuration."""

    __slots__ = ("definitions", "cflags", "ldflags", "run_options", "notes",
                 "unresolved", "fp_tolerance", "fp_abstolerance",
                 "fp_ignorewhitespace", "test_data", "include_dirs",
                 "include_dir_decls", "include_dir_source")

    def __init__(self):
        self.definitions = []   # add_definitions / target_compile_options
        self.cflags = []
        self.ldflags = []
        self.run_options = []
        self.notes = []
        self.unresolved = []
        self.include_dirs = []  # include_directories / target_include_directories
        # Which CMakeLists.txt declared each include dir (audit trail).
        self.include_dir_decls = []
        # "cmake" when the -I set comes from upstream's own declarations,
        # "unit-dir-fallback" when the unit declares none (CMake's
        # CMAKE_CURRENT_SOURCE_DIR view, see prepare_cases).
        self.include_dir_source = ""
        # upstream llvm_test_data: (source file, destination name) pairs that
        # CMake copies next to the executable before the run.
        self.test_data = []
        # upstream's fpcmp knobs (llvm_test_traditional: FP_TOLERANCE,
        # FP_ABSTOLERANCE, FP_IGNOREWHITESPACE)
        self.fp_tolerance = ""
        self.fp_abstolerance = ""
        self.fp_ignorewhitespace = False

    def as_dict(self):
        return dict(cflags=self.cflags, ldflags=self.ldflags,
                    run_options=" ".join(self.run_options),
                    test_data=[d for _s, d in self.test_data],
                    include_dirs=self.include_dirs,
                    include_dir_decls=self.include_dir_decls,
                    include_dir_source=self.include_dir_source,
                    fp_tolerance=self.fp_tolerance,
                    fp_abstolerance=self.fp_abstolerance,
                    fp_ignorewhitespace=self.fp_ignorewhitespace,
                    notes=self.notes, unresolved=self.unresolved)


def derive_cmake_config(suite_root: str, tree_root: str, unit_dir: str):
    """Evaluate the CMakeLists chain ``tree_root -> unit_dir`` (inclusive)."""
    variables = {k: list(v) for k, v in CMAKE_PLATFORM_VARS.items()}
    variables["CMAKE_SOURCE_DIR"] = [suite_root]
    config = CMakeConfig()

    chain = []
    rel = os.path.relpath(unit_dir, tree_root)
    parts = [] if rel == "." else rel.split(os.sep)
    for i in range(len(parts) + 1):
        chain.append(os.path.join(tree_root, *parts[:i]))

    for directory in chain:
        path = os.path.join(directory, "CMakeLists.txt")
        if not os.path.isfile(path):
            continue
        variables["CMAKE_CURRENT_SOURCE_DIR"] = [directory]
        # The driver compiles in a per-case *copy* of this directory, so the
        # source directory is what a generated-header style -I must name.
        variables["CMAKE_CURRENT_BINARY_DIR"] = [directory]
        stack = []  # (parent_active, this_branch_active, branch_taken)

        def active():
            return all(frame[1] for frame in stack)

        for command, argstr in cmake_commands(read_text(path)):
            args = [a for t in cmake_tokens(argstr) for a in
                    expand_cmake_arg(t, variables)]
            try:
                if command in ("if", "elseif"):
                    condition = CMAKE_ARG_RE.findall(argstr)
                    condition = " ".join(condition)
                    truth = eval_cmake_condition(condition, variables)
                    if command == "if":
                        stack.append((active(), truth, truth))
                    else:
                        if not stack:
                            raise ValueError("elseif without if")
                        parent, _cur, taken = stack[-1]
                        branch = (not taken) and truth
                        stack[-1] = (parent, branch, taken or truth)
                elif command == "else":
                    if not stack:
                        raise ValueError("else without if")
                    parent, _cur, taken = stack[-1]
                    stack[-1] = (parent, not taken, True)
                elif command == "endif":
                    if not stack:
                        raise ValueError("endif without if")
                    stack.pop()
                elif not active():
                    continue
                elif command == "set":
                    if not args:
                        raise ValueError("set without variable")
                    variables[args[0]] = args[1:]
                elif command == "list" and args:
                    if args[0].upper() in ("APPEND", "REMOVE") and len(args) > 1:
                        name = args[1]
                        current = list(variables.get(name, []))
                        if args[0].upper() == "APPEND":
                            current.extend(args[2:])
                        else:
                            current = [a for a in current if a not in args[2:]]
                        variables[name] = current
                elif command == "add_definitions":
                    config.definitions.extend(args)
                elif command in ("include_directories",
                                 "target_include_directories"):
                    # Upstream's own -I set (archie-client's <copyright.h>,
                    # Burg's BINARY_DIR); target_include_directories' PRIVATE/
                    # PUBLIC/... keywords are qualifiers, not paths.
                    #
                    # CMake resolves a relative include dir against the
                    # *current source dir* of the CMakeLists that declares
                    # it, and ${CMAKE_CURRENT_SOURCE_DIR} has already been
                    # expanded above; a leftover ${...} is an unexpanded
                    # variable, i.e. a path the driver cannot derive -- that
                    # must surface as ``blocked``, never as a literal -I.
                    dirs = list(args)
                    if command == "target_include_directories":
                        dirs = dirs[1:]
                    for d in dirs:
                        if d in ("PRIVATE", "PUBLIC", "INTERFACE",
                                 "SYSTEM", "BEFORE", "AFTER"):
                            continue
                        if "${" in d:
                            raise ValueError(
                                f"unexpanded variable in include dir {d!r}")
                        resolved = d if os.path.isabs(d) else \
                            os.path.join(directory, d)
                        resolved = os.path.normpath(resolved)
                        if resolved in config.include_dirs:
                            continue
                        rel_cml = os.path.relpath(path, suite_root)
                        config.include_dirs.append(resolved)
                        config.include_dir_decls.append(
                            f"{rel_cml}:({command})")
                elif command == "llvm_test_data":
                    # TestSuite.cmake: llvm_test_data(<target> [MUST_COPY]
                    #   [SOURCE_DIR <dir>] [DEST_SUFFIX <s>] <file>...)
                    # copies the named inputs next to the executable (the
                    # directory RUN_OPTIONS' WORKDIR %S selects).
                    if not args:
                        raise ValueError("llvm_test_data without target")
                    source_dir = variables["CMAKE_CURRENT_SOURCE_DIR"][0]
                    dest_suffix = ""
                    rest = list(args[1:])
                    i = 0
                    while i < len(rest):
                        arg = rest[i]
                        if arg == "MUST_COPY":
                            i += 1
                            continue
                        if arg in ("SOURCE_DIR", "DEST_SUFFIX"):
                            if i + 1 >= len(rest):
                                raise ValueError(f"{arg} without value")
                            if arg == "SOURCE_DIR":
                                source_dir = rest[i + 1]
                            else:
                                dest_suffix = rest[i + 1]
                            i += 2
                            continue
                        config.test_data.append(
                            (os.path.join(source_dir, arg),
                             arg + dest_suffix))
                        i += 1
                elif command == "target_compile_options":
                    config.definitions.extend(
                        a for a in args[1:]
                        if a not in ("PRIVATE", "PUBLIC", "INTERFACE"))
            except ValueError as exc:
                config.unresolved.append(f"{path}: ({command} {argstr[:80]}) "
                                         f"-> {exc}")
            except Exception as exc:  # noqa: BLE001 - never guess silently
                config.unresolved.append(f"{path}: ({command} {argstr[:80]}) "
                                         f"-> {type(exc).__name__}: {exc}")
        if stack:
            config.unresolved.append(f"{path}: unbalanced if/endif")

    config.cflags = (list(config.definitions)
                     + list(variables.get("CFLAGS", []))
                     + list(variables.get("CPPFLAGS", [])))
    config.ldflags = list(variables.get("LDFLAGS", []))
    config.run_options = list(variables.get("RUN_OPTIONS", []))
    config.fp_tolerance = " ".join(variables.get("FP_TOLERANCE", []))
    config.fp_abstolerance = " ".join(variables.get("FP_ABSTOLERANCE", []))
    config.fp_ignorewhitespace = cmake_truth(
        "".join(variables.get("FP_IGNOREWHITESPACE", [])))
    return config


# ---------------------------------------------------------------------------
# enumeration
# ---------------------------------------------------------------------------
class Case:
    __slots__ = ("cid", "tree", "kind", "unit_dir", "sources", "target",
                 "cmake", "run_argv", "stdin_name", "oracle",
                 "oracle_kind", "oracle_path", "expected_exit",
                 "expected_doc", "expected_hash", "klass", "exit",
                 "reason", "first_error", "elf", "min_pt_load", "interp",
                 "compile_cmds", "link_cmd", "run_cmd", "outdir", "stdout",
                 "stderr", "ref_stdout", "ref_stderr",
                 "ref_stdout_bytes", "ref_stderr_bytes", "split_note",
                 "seconds", "compare", "compare_cmd",
                 "stdout_sha256", "stdout_size",
                 "stderr_sha256", "stderr_size", "tls_hits",
                 "known_fail_basis", "known_fail_evidence", "notes",
                 "run_seconds", "run_timeout", "guest_signal",
                 "guest_signal_detail", "engine", "gap", "sim_log")

    def __init__(self, cid, tree, kind, unit_dir, sources, target=None):
        self.cid = cid
        self.tree = tree
        self.kind = kind                 # "single" | "multi"
        self.unit_dir = unit_dir
        self.sources = sources
        self.target = target or os.path.basename(unit_dir)
        self.cmake = None
        self.run_argv = []
        self.stdin_name = None
        self.oracle = None
        self.oracle_kind = "none"        # stdout | md5 | raw | none
        self.oracle_path = ""
        self.expected_exit = 0
        self.expected_doc = b""
        self.expected_hash = ""
        self.klass = "blocked"
        self.exit = None
        self.reason = ""
        self.first_error = ""
        self.elf = ""
        self.min_pt_load = None
        self.interp = ""
        self.compile_cmds = []
        self.link_cmd = []
        self.run_cmd = []
        self.outdir = ""
        self.stdout = b""
        self.stderr = b""
        # Per-channel reference (upstream's single stream is split once by
        # ref_split.py; the driver never re-merges the two channels).
        self.ref_stdout = ""
        self.ref_stderr = ""
        self.ref_stdout_bytes = b""
        self.ref_stderr_bytes = b""
        self.split_note = ""
        self.seconds = 0.0
        self.compare = "bytes"           # "bytes" | "fpcmp"
        self.compare_cmd = []
        self.stdout_sha256 = ""
        self.stdout_size = 0
        self.stderr_sha256 = ""
        self.stderr_size = 0
        self.tls_hits = []
        self.known_fail_basis = ""
        self.known_fail_evidence = ""
        self.notes = []
        self.run_seconds = 0.0   # guest run wall clock (timeout-table basis)
        self.run_timeout = None  # effective run timeout used for this case
        self.guest_signal = ""   # e.g. "SIGSEGV" when qemu forwarded one
        self.guest_signal_detail = ""  # the -strace delivery line
        # GEM5-021t: engine + the capability gap of a BLOCKED SE result.
        self.engine = ""
        self.gap = None
        self.sim_log = ""

    def as_dict(self, mode):
        return dict(mode=mode, case=self.cid, tree=self.tree, kind=self.kind,
                    unit_dir=self.unit_dir, target=self.target,
                    sources=[os.path.relpath(s, self.unit_dir) for s in
                             self.sources],
                    klass=self.klass, exit=self.exit,
                    expected_exit=self.expected_exit,
                    reason=self.reason, first_error=self.first_error,
                    oracle_kind=self.oracle_kind,
                    oracle_file=self.oracle_path,
                    stdout_sha256=self.stdout_sha256,
                    stdout_size=self.stdout_size,
                    stderr_sha256=self.stderr_sha256,
                    stderr_size=self.stderr_size,
                    ref_stdout=os.path.relpath(self.ref_stdout, REPO_ROOT)
                    if self.ref_stdout else None,
                    ref_stderr=os.path.relpath(self.ref_stderr, REPO_ROOT)
                    if self.ref_stderr else None,
                    split_note=self.split_note,
                    seconds=round(self.seconds, 2),
                    compare=self.compare, compare_cmd=self.compare_cmd,
                    elf=self.elf,
                    run_seconds=round(self.run_seconds, 2),
                    run_timeout=self.run_timeout,
                    min_pt_load=(None if self.min_pt_load is None
                                 else hex(self.min_pt_load)),
                    pt_interp=self.interp,
                    known_fail_basis=self.known_fail_basis,
                    known_fail_evidence=self.known_fail_evidence,
                    engine=self.engine, gap=self.gap, sim_log=self.sim_log,
                    guest_signal=self.guest_signal,
                    guest_signal_detail=self.guest_signal_detail,
                    tls_hits=self.tls_hits,
                    compile_cmd=self.compile_cmds,
                    link_cmd=self.link_cmd, run_cmd=self.run_cmd,
                    cmake=self.cmake.as_dict() if self.cmake else None,
                    notes=self.notes, work_dir=self.outdir)


def has_main(path: str) -> bool:
    return bool(MAIN_RE.search(read_text(path)))


def multi_target_name(unit_dir: str) -> str:
    """Upstream's TEST_NAME: the ``llvm_multisource(<target> ...)`` argument."""
    path = os.path.join(unit_dir, "CMakeLists.txt")
    if os.path.isfile(path):
        for command, argstr in cmake_commands(read_text(path)):
            if command != "llvm_multisource":
                continue
            tokens = cmake_tokens(argstr)
            if tokens:
                return tokens[0]
    return os.path.basename(unit_dir)


def curated_sources(unit_dir: str, target: str):
    """Upstream's ``llvm_multisource(<target> <sources...>)`` list, if any."""
    path = os.path.join(unit_dir, "CMakeLists.txt")
    if not os.path.isfile(path):
        return None
    variables = {k: list(v) for k, v in CMAKE_PLATFORM_VARS.items()}
    variables["CMAKE_CURRENT_SOURCE_DIR"] = [unit_dir]
    variables["CMAKE_SOURCE_DIR"] = [unit_dir]
    for command, argstr in cmake_commands(read_text(path)):
        if command == "set" or command == "list":
            args = [a for t in cmake_tokens(argstr) for a in
                    expand_cmake_arg(t, variables)]
            if command == "set" and args:
                variables[args[0]] = args[1:]
            elif args and args[0].upper() == "APPEND" and len(args) > 1:
                variables.setdefault(args[1], []).extend(args[2:])
            continue
        if command != "llvm_multisource":
            continue
        args = [a for t in cmake_tokens(argstr) for a in
                expand_cmake_arg(t, variables)]
        if not args or args[0] != target:
            continue
        listed = [a for a in args[1:] if a.endswith(".c")]
        if not listed:
            return None
        resolved = []
        for item in listed:
            path = item if os.path.isabs(item) else os.path.join(unit_dir, item)
            resolved.append(os.path.normpath(path))
        return resolved
    return None


def discover(suite_root: str):
    """Return (cases, census) with scope A live counts and B/C census."""
    cases = []
    seen = set()

    # A1: SingleSource/Benchmarks, one case per .c carrying main.
    single_root = os.path.join(suite_root, "SingleSource", "Benchmarks")
    single_files = sorted(glob.glob(os.path.join(single_root, "**", "*.c"),
                                    recursive=True))
    single_units = [p for p in single_files if has_main(p)]
    for path in single_units:
        cid = os.path.relpath(path, suite_root).replace(os.sep, "/")[:-2]
        cases.append(Case(cid, "SingleSource/Benchmarks", "single",
                          os.path.dirname(path), [path],
                          os.path.splitext(os.path.basename(path))[0]))
    for case in cases:
        if case.cid == POLYBENCH_TEMPLATE:
            case.notes.append(
                "upstream's Polybench template: Polybench/utilities/ has no "
                "CMakeLists.txt, so upstream never builds it; counted by the "
                "book's .c-with-main rule and executed here")

    # A2: MultiSource trees, one case per program directory.
    multi_dirs = {}
    for tree in A_MULTI_TREES:
        root = os.path.join(suite_root, tree)
        found = []
        for directory, _dirs, files in os.walk(root):
            c_files = sorted(f for f in files if f.endswith(".c"))
            if not c_files:
                continue
            if not any(has_main(os.path.join(directory, f)) for f in c_files):
                continue
            found.append(directory)
        # A nested program directory would be a second main in the parent's
        # target; none exists in the locked corpus -- assert instead of guess.
        found.sort()
        for a, b in zip(found, found[1:]):
            if b.startswith(a + os.sep):
                raise SetupError(f"nested program directories: {a} / {b}")
        multi_dirs[tree] = found
        for directory in found:
            if directory in seen:
                raise SetupError(f"duplicate program directory: {directory}")
            seen.add(directory)
            target = multi_target_name(directory)
            sources = curated_sources(directory, target)
            listing = os.path.join(directory, "CMakeLists.txt")
            if sources is None:
                sources = sorted(glob.glob(os.path.join(directory, "*.c")))
                if os.path.isfile(listing):
                    note = ("TU set: upstream's llvm_multisource() names no "
                            "source list; all immediate *.c compiled together")
                else:
                    note = ("TU set: no CMakeLists.txt; all immediate *.c "
                            "compiled together")
            else:
                note = (f"TU set: upstream llvm_multisource({target} ...) "
                        f"curated list")
            cid = os.path.relpath(directory, suite_root).replace(os.sep, "/")
            case = Case(cid, tree, "multi", directory, sources, target)
            case.notes.append(note)
            if cid in UPSTREAM_SMALL_PRUNE:
                case.notes.append(UPSTREAM_SMALL_PRUNE[cid])
            cases.append(case)

    cases.sort(key=lambda c: c.cid)

    # Declared structural exclusions (TESTCASES-050t item 4): removed from the
    # executed set, counted live, and every declared id must still reproduce --
    # a registry entry that no longer matches a discovered unit is a FAIL, not
    # a silent no-op.
    excluded = []
    kept = []
    for case in cases:
        reason = STRUCTURAL_EXCLUSIONS.get(case.cid)
        if reason is None:
            kept.append(case)
        else:
            excluded.append((case.cid, reason))
    cases = kept
    unmatched_exclusions = sorted(set(STRUCTURAL_EXCLUSIONS)
                                  - {cid for cid, _r in excluded})

    # A round census: recomputed from the same raw scans, never from len.
    census = {}
    census["a_single_c_files"] = len(single_files)
    census["a_single_units"] = len(single_units)
    audit = {
        "a_single_c_files": len(single_files),
        "a_single_units": len(single_units),
        "a_single_units_without_main": len(single_files) - len(single_units),
        "a_multi_units": {tree: len(multi_dirs[tree])
                          for tree in A_MULTI_TREES},
    }
    # ``a_units`` = executed set; ``a_discovered`` = raw enumeration, so
    # ``total == discovered - excluded`` can be checked from the JSON.
    census["a_units"] = len(cases)
    census["a_discovered"] = len(cases) + len(excluded)
    census["a_excluded"] = [dict(id=cid, reason=reason)
                            for cid, reason in excluded]
    census["a_unmatched_exclusions"] = unmatched_exclusions
    census["a_audit"] = audit

    # B: counted, declared not run.
    def count_single_with_main(tree):
        root = os.path.join(suite_root, tree)
        files = glob.glob(os.path.join(root, "**", "*.c"), recursive=True)
        return len(files), sum(1 for p in files if has_main(p))

    def count_multi_units(tree):
        root = os.path.join(suite_root, tree)
        units = 0
        for directory, _dirs, files in os.walk(root):
            c_files = [f for f in files if f.endswith(".c")]
            if c_files and any(has_main(os.path.join(directory, f))
                               for f in c_files):
                units += 1
        return units

    b = {}
    for tree in B_TREES:
        if tree.startswith("SingleSource/"):
            total, with_main = count_single_with_main(tree)
            b[tree] = dict(rule=".c translation unit with main",
                           c_files=total, units=with_main)
        else:
            b[tree] = dict(rule="program directory (immediate .c with main)",
                           units=count_multi_units(tree))
    census["b"] = b
    census["b_units"] = sum(v["units"] for v in b.values())

    # C: structural exclusions, live counts.
    external_root = os.path.join(suite_root, "External")
    external_c = glob.glob(os.path.join(external_root, "**", "*.c"),
                           recursive=True)
    suffix_counts = {}
    for tree in SCAN_TREES:
        for path in glob.glob(os.path.join(suite_root, tree, "**", "*"),
                              recursive=True):
            if not os.path.isfile(path):
                continue
            suffix = os.path.splitext(path)[1]
            if suffix in C_SUFFIXES:
                suffix_counts[suffix] = suffix_counts.get(suffix, 0) + 1
    micro_root = os.path.join(suite_root, "MicroBenchmarks")
    micro_c = glob.glob(os.path.join(micro_root, "**", "*.c"), recursive=True)
    c = {
        "External": dict(rule="user ruling 2026-10-15: excluded",
                         c_files=len(external_c),
                         units_with_main=sum(1 for p in external_c
                                             if has_main(p))),
        "non-c-suffixes": dict(rule="no C++ stdlib in sysroot / no Fortran "
                                    "front end", counts=suffix_counts,
                               total=sum(suffix_counts.values())),
        "MicroBenchmarks": dict(rule="no .c with main (0 objects this batch)",
                                c_files=len(micro_c),
                                units_with_main=sum(1 for p in micro_c
                                                    if has_main(p))),
    }
    census["c"] = c

    # Census self-check: the executed set plus the declared exclusions must be
    # exactly the raw A enumeration.
    expected = (audit["a_single_units"]
                + sum(audit["a_multi_units"].values()))
    census["a_census_ok"] = (len(cases) + len(excluded) == expected
                             and not unmatched_exclusions)
    return cases, excluded, census


# ---------------------------------------------------------------------------
# oracle
# ---------------------------------------------------------------------------
def reference_for(case: Case):
    """Upstream reference output, same precedence as llvm_test_traditional."""
    base = os.path.join(case.unit_dir, case.target)
    for suffix in (".reference_output.small", ".reference_output.big-endian",
                   ".reference_output"):
        path = base + suffix
        if os.path.isfile(path):
            return path
    return None


def load_oracle(case: Case, suite_root: str, load_channels=True):
    """Fill case.oracle_* from upstream's reference file (or leave exit-only).

    Upstream's reference *is* the whole output file produced by RunSafely:
    the program's interleaved stdout+stderr plus a bare ``exit N\\n`` tail
    (RunSafely.sh:257; no separator is inserted, so a binary program's last
    byte is glued to ``exit``).  The hash form (``HASH_PROGRAM_OUTPUT``)
    hashes that same file, so its reference is a single md5 line.
    """
    path = reference_for(case)
    if path is None:
        case.oracle_kind = "none"
        case.expected_exit = 0
        case.notes.append("oracle: exit-only (no upstream reference output; "
                          "NOT an output-equivalence verdict)")
        return
    case.oracle = path
    case.oracle_path = os.path.relpath(path, suite_root).replace(os.sep, "/")
    with open(path, "rb") as fh:
        data = fh.read()
    tail = EXIT_TAIL_RE.search(data)
    if tail:
        case.expected_exit = int(tail.group(1))
    text = None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    if text is not None and len(text.strip().splitlines()) == 1 \
            and HEX32_RE.match(text.strip()):
        case.oracle_kind = "md5"
        case.expected_hash = text.strip()
        # The hash pins the whole document including RunSafely's "exit N"
        # tail, so the expected exit code cannot be read out of this form.
        case.expected_exit = None
        return
    case.expected_doc = data
    case.oracle_kind = "stdout" if text is not None else "raw"
    if case.cid in ref_split.UNSPLITTABLE:
        case.oracle_kind = "unsplittable"
        case.notes.append("oracle: declared unsplittable -- "
                          + ref_split.UNSPLITTABLE[case.cid])
    elif load_channels:
        load_split(case)


_SPLIT_INDEX = None


def _split_index():
    global _SPLIT_INDEX
    if _SPLIT_INDEX is None:
        _SPLIT_INDEX = ref_split.read_index()
    return _SPLIT_INDEX


def load_split(case: Case):
    """Attach the committed per-channel reference (TESTCASES-006).

    Upstream ships one interleaved stream; ``ref_split.py`` partitions it once
    into ``.ref.stdout`` / ``.ref.stderr`` from the program's own stderr
    format strings.  The index pins the upstream document's sha256 and both
    channel hashes, so a stale split (corpus lock moved, splitter rule changed)
    is a setup error, never a silent verdict on the wrong bytes.
    """
    row = _split_index().get(case.cid)
    if row is None:
        raise SetupError(
            f"no committed channel split for {case.cid}; run "
            "tests/ee-user/gem5se_ref_split_user.py --write")
    digest = sha256_bytes(case.expected_doc)
    if digest != row.get("reference_sha256"):
        raise SetupError(
            f"channel split for {case.cid} is stale: upstream reference "
            f"sha256 {digest[:16]} != index {str(row.get('reference_sha256'))[:16]}"
            " (re-run ref_split.py --write)")
    out_path, err_path = ref_split.split_paths(case.cid)
    try:
        with open(out_path, "rb") as fh:
            ref_out = fh.read()
        with open(err_path, "rb") as fh:
            ref_err = fh.read()
    except OSError as exc:
        raise SetupError(f"channel split file for {case.cid}: {exc}")
    if (sha256_bytes(ref_out) != row.get("stdout_sha256")
            or sha256_bytes(ref_err) != row.get("stderr_sha256")):
        raise SetupError(
            f"channel split file for {case.cid} does not match the index "
            "(re-run ref_split.py --write)")
    case.ref_stdout = out_path
    case.ref_stderr = err_path
    case.ref_stdout_bytes = ref_out
    case.ref_stderr_bytes = ref_err
    case.split_note = (f"per-channel reference: stdout {len(ref_out)} B / "
                       f"stderr {len(ref_err)} B ({row.get('lines')} lines)")


def parse_run_options(case: Case, cmake: CMakeConfig):
    """Turn upstream's RUN_OPTIONS shell fragment into argv + stdin file."""
    fragment = " ".join(cmake.run_options).replace("%S", case.unit_dir)
    try:
        tokens = shlex.split(fragment)
    except ValueError as exc:
        cmake.unresolved.append(f"RUN_OPTIONS {fragment!r}: {exc}")
        return
    argv = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token == "<":
            i += 1
            if i >= len(tokens):
                cmake.unresolved.append(f"RUN_OPTIONS {fragment!r}: '<' "
                                        f"without file")
                return
            target = tokens[i]
            path = target if os.path.isabs(target) else os.path.join(
                case.unit_dir, target)
            if not os.path.isfile(path):
                cmake.unresolved.append(f"RUN_OPTIONS input not found: "
                                        f"{target}")
                return
            case.stdin_name = target
            i += 1
            continue
        if token in (">", ">>", "2>", "2>&1", "|", "&&"):
            cmake.unresolved.append(f"RUN_OPTIONS {fragment!r}: unsupported "
                                    f"shell operator {token!r}")
            return
        argv.append(token)
        i += 1
    case.run_argv = argv


# ---------------------------------------------------------------------------
# build / run
# ---------------------------------------------------------------------------
def _slug(cid: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", cid)


def copy_unit_tree(case: Case, run_dir: str):
    shutil.rmtree(run_dir, ignore_errors=True)
    shutil.copytree(case.unit_dir, run_dir)


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def apply_source_patches(case: Case, run_dir: str):
    """Apply the declared per-case source patch to the run copy.

    Returns ``(ok, reason, info)``.  The patch is first dry-run, then applied,
    and every file the declaration names must actually change (sha256 before
    != after) -- so a stale/empty patch is a harness gap (``blocked``), never a
    silent no-op that would let the old undefined behaviour through.  ``info``
    carries the patch's sha256 and per-file hashes for the run record.
    """
    entry = CASE_SOURCE_PATCHES.get(case.cid)
    if not entry:
        return True, "", None
    patch_path = os.path.join(GLUE_DIR, entry["patch"])
    # The declaration must match what the patch actually touches, otherwise a
    # hunk on an undeclared file would be applied but never compiled.
    patch_files = set()
    with open(patch_path, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("+++ b/"):
                patch_files.add(line[len("+++ b/"):].strip())
    if patch_files != set(entry["files"]):
        return False, (f"test glue declaration {sorted(entry['files'])} != "
                       f"patch files {sorted(patch_files)} "
                       f"({entry['patch']})"), None
    before = {rel: sha256_file(os.path.join(run_dir, rel))
              for rel in entry["files"]}
    base = ["patch", "--batch", "--forward", "-p1", "-d", run_dir,
            "-i", patch_path]
    for dry in (True, False):
        cmd = base + (["--dry-run"] if dry else [])
        rc, out, err_b, timed = run_bytes(cmd, timeout=BUILD_TIMEOUT,
                                          cwd=run_dir)
        detail = (out + err_b).decode("utf-8", errors="replace").strip()
        if timed or rc != 0:
            return False, (f"test glue source patch "
                           f"{'dry-run ' if dry else ''}failed "
                           f"(rc={rc} on {entry['patch']}): {detail[:240]}"), None
    after = {rel: sha256_file(os.path.join(run_dir, rel))
             for rel in entry["files"]}
    unchanged = sorted(rel for rel in entry["files"] if before[rel] == after[rel])
    if unchanged:
        return False, (f"test glue source patch did not change declared "
                       f"file(s) {unchanged} ({entry['patch']})"), None
    info = dict(patch=entry["patch"],
                patch_sha256=sha256_file(patch_path),
                files={rel: dict(before=before[rel], after=after[rel])
                       for rel in entry["files"]})
    return True, "", info


def platform_gap_reason(case: Case, docs):
    """Declared run-completion gap whose live signature is present, if any.

    ``docs`` is the ``(stdout, stderr)`` pair; every channel is searched on its
    own (the channels are never merged).  Returns (reason, matched_line) or
    None.  The matched line becomes the case's ``first_error`` so the record
    carries the program's own diagnostic.
    """
    gap = PLATFORM_GAP_SIGNATURES.get(case.cid)
    if not gap:
        return None
    signature, reason = gap
    for doc in docs:
        if signature not in doc:
            continue
        text = doc.decode("utf-8", errors="replace")
        line = next((ln.strip() for ln in text.splitlines()
                     if signature.decode() in ln), "")
        return reason, line
    return None


# ``-strace`` prints this from print_taken_signal for a *guest* signal
# delivery (the dashes are qemu's own markers); a host-side crash prints
# "QEMU internal SIGxxx" instead (QEMU-075t).  ``si_code`` is a symbolic name
# when qemu knows it (SEGV_MAPERR/...) and a number otherwise, so it is kept
# verbatim rather than parsed.  ``si_addr`` is 0x... for an address fault and
# the literal ``NULL`` for a null-pointer fault (TESTCASES-081t: gawk's own
# SIGSEGV handler dies on a guest NULL dereference and re-raises SIGIOT, so
# the delivery line is --- SIGSEGV {si_signo=SIGSEGV, si_code=SEGV_MAPERR,
# si_addr=NULL} ---; the old pattern only accepted ``0x...`` and filed a
# real forwarded guest fault as blocked).
SIG_DELIVERY_RE = re.compile(
    r"^--- (?P<name>SIG[A-Z0-9]+) \{si_signo=(?P<signo>SIG[A-Z0-9]+), "
    r"si_code=(?P<code>[^,}]+)"
    r"(?:, si_addr=(?P<addr>(?:0x[0-9a-fA-F]+|NULL)))?\} ---$", re.M)
QEMU_INTERNAL_MARK = "QEMU internal"


def signal_delivery_hit(text):
    """Apply the guest-signal rule to one ``-strace`` log.

    Returns ``(hit, why)``: ``hit`` is the last ``--- SIG...`` match when the
    log shows a forwarded guest signal, otherwise ``None`` with the reason.
    An emulator fault (``QEMU internal``) always wins, even if a delivery line
    was printed before the crash.
    """
    if QEMU_INTERNAL_MARK in text:
        return None, "'QEMU internal' present (emulator fault)"
    hits = list(SIG_DELIVERY_RE.finditer(text))
    if not hits:
        return None, "no '--- SIG...' delivery line"
    return hits[-1], ""


def signal_delivery_selfcheck():
    """Reachable checks for the guest-signal criterion (TESTCASES-081t).

    The classification rule is: a ``--- SIG...`` delivery line in the
    ``-strace`` log *and* no ``QEMU internal`` marker means the guest reached
    its own signal verdict (=> ``fail``); anything else stays ``blocked``.
    These probes exercise both branches, including the ``si_addr=NULL`` shape
    that gawk produces after its own SIGSEGV handler re-raises SIGIOT.
    """
    problems = []
    null_addr = ("--- SIGSEGV {si_signo=SIGSEGV, si_code=SEGV_MAPERR, "
                 "si_addr=NULL} ---\n")
    hit, _why = signal_delivery_hit(null_addr)
    if hit is None or hit.group("addr") != "NULL":
        problems.append("si_addr=NULL delivery line is not recognised")
    addrd = ("--- SIGSEGV {si_signo=SIGSEGV, si_code=SEGV_MAPERR, "
             "si_addr=0x8} ---\n")
    hit, _why = signal_delivery_hit(addrd)
    if hit is None:
        problems.append("si_addr=0x.. delivery line is not recognised")
    hit, _why = signal_delivery_hit("qemu: QEMU internal SIGSEGV\n" + null_addr)
    if hit is not None:
        problems.append("'QEMU internal' log accepted as a guest fault")
    hit, _why = signal_delivery_hit("qemu: unexpected host fault\n")
    if hit is not None:
        problems.append("a log without a delivery line is accepted")
    return problems


def run_to_file(cmd, stderr_path, timeout, cwd, stdin_path):
    """Run cmd with stdout discarded and stderr kept in ``stderr_path``.

    Only the host-signal probe uses this: the guest's output was already
    recorded by the first run, and ``-strace`` can be verbose, so it must not
    go through an in-memory pipe.  Returns (rc, timed_out, error_text).
    """
    stdin = subprocess.DEVNULL
    if stdin_path:
        stdin = open(stdin_path, "rb")
    proc = None
    try:
        with open(stderr_path, "wb") as err, open(os.devnull, "wb") as null:
            proc = proc_reap.popen_tracked(cmd, cwd=cwd, stdin=stdin,
                                           stdout=null, stderr=err,
                                           start_new_session=True)
            try:
                proc.wait(timeout=timeout)
                timed = False
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
                proc.wait()
                timed = True
    except OSError as exc:
        return 127, False, str(exc)
    finally:
        if proc is not None:
            proc_reap.release(proc)
        if stdin_path:
            stdin.close()
    return proc.returncode, timed, ""


def guest_signal_probe(case: Case):
    """Re-run a host-signal death with ``-strace``; return (info, why).

    qemu-user re-raises the target signal as a host signal
    (linux-user/signal.c: ``dump_core_and_abort`` -> ``die_with_signal``), so
    ``rc < 0`` alone cannot tell a guest fault from an emulator fault
    (QEMU-075t).  ``-strace`` (LOG_STRACE) prints
    ``--- SIGxxx {si_signo=..., si_code=..., si_addr=...} ---`` from
    ``print_taken_signal`` for a guest signal delivery, while an emulator
    fault prints ``QEMU internal SIGxxx``.

    ``info`` (a forwarded guest fault) is a dict with ``name``, ``signo``,
    ``detail`` and ``log``; ``why`` explains a negative probe.  The probe's
    stderr stays in ``<outdir>/qemu-strace.log`` so the criterion is auditable.
    The probe repeats the run up to the case's own timeout, so it doubles
    the wall clock only for cases that already died by a host signal.
    """
    cmd = list(case.run_cmd)
    cmd.insert(1, "-strace")   # qemu options precede the guest image
    log = os.path.join(case.outdir, "qemu-strace.log")
    run_dir = os.path.join(case.outdir, "run")
    stdin_path = (os.path.join(run_dir, case.stdin_name)
                  if case.stdin_name else None)
    rc, timed, err = run_to_file(cmd, log, case.run_timeout, run_dir,
                                 stdin_path)
    if err:
        return None, f"-strace probe could not start: {err}"
    try:
        with open(log, "rb") as fh:
            text = fh.read().decode("utf-8", errors="replace")
    except OSError as exc:
        return None, f"-strace probe log unreadable: {exc}"
    if QEMU_INTERNAL_MARK in text:
        return None, f"qemu reported 'QEMU internal' (emulator fault): {log}"
    if timed:
        return None, f"-strace probe timed out after {case.run_timeout}s: {log}"
    if rc >= 0:
        return None, (f"-strace probe exited {rc} instead of dying by a host "
                      f"signal: {log}")
    hit, why = signal_delivery_hit(text)
    if hit is None:
        return None, (f"-strace shows {why}, so this is not a forwarded "
                      f"guest fault: {log}")
    name = hit.group("name")
    try:
        signo = int(getattr(signal, name))
    except (AttributeError, ValueError):
        return None, f"unknown signal name {name!r} in the -strace log: {log}"
    detail = f"si_signo={hit.group('signo')}, si_code={hit.group('code')}"
    if hit.group("addr"):
        detail += f", si_addr={hit.group('addr')}"
    return dict(name=name, signo=signo, detail=detail, log=log), ""


def _build_and_run(case: Case, cfg, work_dir):
    """Compile -> link -> check image shape -> run -> classify one case."""
    outdir = os.path.join(work_dir, cfg["mode"], _slug(case.cid))
    run_dir = os.path.join(outdir, "run")
    objdir = os.path.join(outdir, "obj")
    case.outdir = outdir
    case.tls_hits = [os.path.relpath(p, case.unit_dir).replace(os.sep, "/")
                     for p in case.sources if TLS_RE.search(read_text(p))]
    if case.cmake is not None and case.cmake.unresolved:
        case.klass = "blocked"
        case.reason = ("upstream CMake configuration not derivable: "
                       + "; ".join(case.cmake.unresolved)[:400])
        return case

    try:
        copy_unit_tree(case, run_dir)
        shutil.rmtree(objdir, ignore_errors=True)
        os.makedirs(objdir, exist_ok=True)
        # Upstream llvm_test_data copies inputs into the target directory;
        # RUN_OPTIONS then names them relatively (mediabench's testimg.ppm /
        # mei16v2.m2v live in ../data, not in the program directory).
        for src_path, dest_name in (case.cmake.test_data if case.cmake else []):
            dest = os.path.join(run_dir, dest_name)
            if os.path.isdir(src_path):
                shutil.rmtree(dest, ignore_errors=True)
                shutil.copytree(src_path, dest)
            elif os.path.isfile(src_path):
                parent = os.path.dirname(dest)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                shutil.copyfile(src_path, dest)
            else:
                raise FileNotFoundError(
                    f"upstream llvm_test_data source missing: {src_path}")
    except OSError as exc:
        case.klass = "blocked"
        case.reason = f"work-tree setup failed: {exc}"
        return case

    # Test glue (TESTCASES-078t): declared per-case source patches applied to
    # the run copy only.  The corpus stays patchless; the patched run copy is
    # what gets compiled, and a patch that fails or changes nothing makes the
    # case ``blocked`` (a harness gap, not a program verdict).
    patch_ok, patch_reason, patch_info = apply_source_patches(case, run_dir)
    if not patch_ok:
        case.klass = "blocked"
        case.reason = patch_reason
        return case
    patched_files = set()
    if patch_info:
        patched_files = set(CASE_SOURCE_PATCHES[case.cid]["files"])
        case.notes.append(
            "test glue: source patch "
            f"{patch_info['patch']} (sha256 "
            f"{patch_info['patch_sha256'][:16]}...) applied to the run copy: "
            + ", ".join(f"{rel} {info['before'][:12]} -> "
                        f"{info['after'][:12]}"
                        for rel, info in patch_info["files"].items())
            + f"; {CASE_SOURCE_PATCHES[case.cid]['why']}")

    #a path the program names in its *config file* never appears in
    # RUN_OPTIONS, so the scan below cannot see it; CASE_PREPARE_DIRS holds
    # the explicit list.  Creating the directory changes no expectation -- the
    # oracle and classification stay as they are.
    for rel_dir in CASE_PREPARE_DIRS.get(case.cid, ()):
        target = os.path.join(run_dir, rel_dir)
        try:
            os.makedirs(target, exist_ok=True)
        except OSError as exc:
            case.klass = "blocked"
            case.reason = (f"work-tree setup failed: cannot create "
                           f"{rel_dir}/: {exc}")
            return case
        case.notes.append(f"created run-dir directory {rel_dir}/ "
                          "(declared in the program's config file)")

    # Upstream's WORKDIR %S lets programs write next to the sources; a path in
    # RUN_OPTIONS whose parent directory does not exist in the corpus (e.g.
    # JM/ldecod's 'Output/test_dec.yuv') is created in the per-case copy, never
    # in the read-only corpus.
    for token in case.run_argv:
        if token.startswith("-") or "=" in token or "/" not in token:
            continue
        parent = os.path.dirname(os.path.join(run_dir, token))
        if parent and not os.path.isdir(parent):
            try:
                os.makedirs(parent, exist_ok=True)
                case.notes.append(f"created run-dir output path "
                                  f"{os.path.relpath(parent, run_dir)}/")
            except OSError:
                pass

    # Test glue (TESTCASES-080t), part 1: declared per-case input rewrite on the
    # run copy (the corpus stays patchless).  The script is a pure word-wise
    # byte swap and verifies its own read-back; the driver then re-reads the
    # converted file and proves every word's table index is inside the bounds
    # the case's own sources declare.  A failure here is a harness gap, so the
    # case is ``blocked``, never pass/fail.
    le32 = CASE_LE32_INPUTS.get(case.cid)
    if le32:
        data_path = os.path.join(run_dir, le32["file"])
        script = os.path.join(GLUE_DIR, "le32_to_be32.py")
        rc, out, err_b, timed = run_bytes([sys.executable, script, data_path],
                                          timeout=BUILD_TIMEOUT, cwd=run_dir)
        if timed or rc != 0:
            case.klass = "blocked"
            detail = (err_b or out).decode("utf-8", errors="replace").strip()
            case.reason = (f"test glue failed (le32_to_be32.py rc={rc} on "
                           f"{le32['file']}): {detail[:240]}")
            return case
        summary = out.decode("utf-8", errors="replace").strip()
        try:
            info = json.loads(summary.splitlines()[-1])
            words = int(info["words"])
            before, after = info["sha256_before"], info["sha256_after"]
        except (ValueError, KeyError, IndexError) as exc:
            case.klass = "blocked"
            case.reason = (f"test glue produced no parsable summary "
                           f"({exc}): {summary[:200]}")
            return case
        ok, evidence = b10b_converted_index_check(case)
        if not ok:
            case.klass = "blocked"
            case.reason = f"test glue input check failed: {evidence}"
            return case
        case.notes.append(
            f"test glue: {le32['file']} rewritten {words} u32 words "
            f"little-endian -> big-endian (sha256 {before[:16]} -> "
            f"{after[:16]}); {le32['why']}")
        case.notes.append(f"test glue check: {evidence}")

    if case.cid in CASE_PREPARE:
        command, why = CASE_PREPARE[case.cid]
        rc, out, err_b, timed = run_bytes(command, timeout=BUILD_TIMEOUT,
                                          cwd=run_dir)
        if timed or rc != 0:
            case.klass = "blocked"
            detail = (err_b or out).decode("utf-8", errors="replace").strip()
            case.reason = (f"run-input generation failed ({' '.join(command)}, "
                           f"rc={rc}): {why}; {detail[:200]}")
            return case
        case.notes.append(f"run inputs generated: {' '.join(command)} ({why})")

    if cfg.get("snapshot_runs"):
        # Execution-backend hand-off (m20-testcases-040): record the exact
        # pre-run input tree.  This happens before the program runs, so the
        # snapshot cannot contain files the case itself produced.
        snap = os.path.join(cfg["snapshot_runs"], cfg["mode"], _slug(case.cid))
        try:
            shutil.rmtree(snap, ignore_errors=True)
            shutil.copytree(run_dir, snap, symlinks=True)
        except OSError as exc:
            case.klass = "blocked"
            case.reason = f"snapshot of the prepared run dir failed: {exc}"
            return case

    inc_flags = []
    if case.cmake:
        for directory in case.cmake.include_dirs:
            inc_flags += ["-I", directory]
    flags = (["-target", TARGET] + cfg["musl_incs"] + inc_flags
             + list(BASE_CFLAGS) + list(SMALL_PROBLEM_CFLAGS)
             + (list(DYNAMIC_USER_CFLAGS) if cfg["mode"] == "dynamic" else [])
             + (case.cmake.cflags if case.cmake else [])
             + list(CASE_CFLAGS.get(case.cid, ())))
    objs = []
    for idx, src in enumerate(case.sources):
        obj = os.path.join(objdir, f"{idx:03d}_"
                                   f"{os.path.splitext(os.path.basename(src))[0]}.o")
        compile_src = src
        rel = os.path.relpath(src, case.unit_dir).replace(os.sep, "/")
        if rel in patched_files:
            # TESTCASES-078t: compile the patched run copy, not the corpus.
            compile_src = os.path.join(run_dir, rel)
        cmd = [cfg["clang"]] + flags + ["-c", compile_src, "-o", obj]
        case.compile_cmds.append(cmd)
        rc, _out, err_b, timed = run_bytes(cmd, timeout=BUILD_TIMEOUT,
                                          cwd=run_dir)
        err = err_b.decode("utf-8", errors="replace")
        if timed or rc != 0:
            case.first_error = first_tool_error(err)
            hit = next((p for p in ISS246_PATTERNS if p in err), None)
            if hit and case.tls_hits:
                case.klass = "known-fail"
                case.known_fail_basis = ISS246_ID
                case.known_fail_evidence = (
                    f"live TLS scan hit {case.tls_hits}; clang diagnostic "
                    f"{hit!r} (rc={rc} on {os.path.basename(src)})")
                case.reason = (f"{ISS246_ID} {hit!r}: {case.first_error} "
                               f"(clang rc={rc} on {os.path.basename(src)})")
            elif timed:
                case.klass = "blocked"
                case.reason = (f"compile timeout after {BUILD_TIMEOUT}s on "
                               f"{os.path.basename(src)}")
            else:
                case.klass = "blocked"
                case.reason = (f"compile error rc={rc} on "
                               f"{os.path.basename(src)}: "
                               f"{case.first_error[:240]}")
            return case
        objs.append(obj)

    # Test glue (TESTCASES-080t), part 2: the ``random``/``srandom`` glue
    # object is compiled with the case's own compile line and placed ahead of
    # the program objects and of the libc group, so its strong definitions are
    # seen before ``libc.a`` is scanned and musl's ``random.o`` is never pulled
    # in (a stale/absent glue therefore fails loudly at link time instead of
    # silently reverting to musl's generator).
    glue_objs = []
    glue = (CASE_PRNG_GLUE.get(case.cid)
            or CASE_STDIO_GLUE.get(case.cid))
    if glue:
        glue_src = os.path.join(GLUE_DIR, glue["source"])
        glue_obj = os.path.join(objdir, "glue_" + glue["source"] + ".o")
        cmd = [cfg["clang"]] + flags + ["-c", glue_src, "-o", glue_obj]
        case.compile_cmds.append(cmd)
        rc, _out, err_b, timed = run_bytes(cmd, timeout=BUILD_TIMEOUT,
                                          cwd=run_dir)
        if timed or rc != 0:
            case.klass = "blocked"
            case.first_error = first_tool_error(
                err_b.decode("utf-8", errors="replace"))
            case.reason = (f"test glue compile error rc={rc} on "
                           f"{glue['source']}: {case.first_error[:240]}")
            return case
        glue_objs.append(glue_obj)
        case.notes.append(f"test glue: linked {glue['source']} "
                          f"({glue['why']})")

    elf = os.path.join(outdir, case.target + ".elf")
    # musl static archive and compiler-rt builtins reference each other
    # (libc's long-double helpers call builtins and vice versa), so they are
    # linked as one lld group; without builtins, complex-arithmetic programs
    # (mandel, RSBench) fail with "undefined symbol: __muldc3/__divdc3".
    libs = ["--start-group", cfg["libc"], cfg["builtins"], "--end-group"]
    if cfg["mode"] == "static":
        link = ([cfg["ldlld"], "-o", elf, cfg["crt1"]] + glue_objs + objs
                + libs)
    else:
        link = ([cfg["ldlld"], "-o", elf, cfg["crt1"]] + glue_objs + objs
                + libs + ["-dynamic-linker", DYNAMIC_LINKER])
    case.link_cmd = link
    rc, _out, err_b, timed = run_bytes(link, timeout=BUILD_TIMEOUT, cwd=run_dir)
    if timed or rc != 0:
        case.klass = "blocked"
        if timed:
            case.reason = f"link timeout after {BUILD_TIMEOUT}s"
        else:
            case.first_error = first_tool_error(
                err_b.decode("utf-8", errors="replace"))
            case.reason = f"link error rc={rc}: {case.first_error[:240]}"
        return case
    case.elf = elf

    # Image-shape checks straight from the file (base + modality).
    try:
        case.min_pt_load = min_pt_load(elf)
        case.interp = pt_interp(elf).decode("utf-8", errors="replace") \
            .rstrip("\0")
        dynamic = has_pt_dynamic(elf)
    except ValueError as exc:
        case.klass = "blocked"
        case.reason = f"ELF parse failed: {exc}"
        return case
    if case.min_pt_load == SCRIPTED_BASE:
        case.klass = "blocked"
        case.reason = ("ELF min PT_LOAD is the scripted tests_freestanding_tiny.lds base "
                       f"0x{SCRIPTED_BASE:x}")
        return case
    if cfg["mode"] == "static" and case.interp:
        case.klass = "blocked"
        case.reason = f"static image carries PT_INTERP {case.interp!r}"
        return case
    if cfg["mode"] == "static" and dynamic:
        case.klass = "blocked"
        case.reason = ("static image carries PT_DYNAMIC (library on the link "
                       "line is a shared object, not an archive)")
        return case
    if cfg["mode"] == "dynamic" and case.interp != DYNAMIC_LINKER:
        case.klass = "blocked"
        case.reason = (f"dynamic image PT_INTERP {case.interp!r} != "
                       f"{DYNAMIC_LINKER!r}")
        return case
    if cfg["mode"] == "dynamic" and not dynamic:
        case.klass = "blocked"
        case.reason = ("dynamic image has no PT_DYNAMIC (library on the link "
                       "line is an archive, not libc.so)")
        return case

    stdin_path = (os.path.join(run_dir, case.stdin_name)
                  if case.stdin_name else None)
    # Per-case timeout table (TESTCASES-050t): five programs are genuinely slow
    # and were truncated at 300 s in TESTCASES-048t; their measured durations
    # widen the budget for those cases only.  ``--timeout`` remains a floor.
    case.run_timeout = max(cfg["timeout"], CASE_TIMEOUTS.get(case.cid, 0))
    case.engine = cfg["engine"]
    if cfg["engine"] == "gem5-se":
        # GEM5-021t: same image, same argv/stdin/cwd through the SE path.  The
        # guest's fd 1/2 are separate host files there and stay separate
        # (TESTCASES-006): each one is compared against its own reference
        # channel, never merged into one document.
        # A dynamic round also hands the loader the guest root (`--interp-dir`
        # + `/lib` and `/bin` redirects; GEM5-027t / m20-testcases-069): the
        # cwd and every other absolute path stay on the host exactly as on
        # the qemu path.
        case.run_timeout = cfg["gem5_timeout"]
        # m20-testcases-069: static runs need the /bin redirect too.
        loader = (gem5_se_engine.loader_args(cfg["guest_root"])
                  if cfg["mode"] == "dynamic"
                  else gem5_se_engine.static_loader_args(cfg["guest_root"]))
        run_started = time.monotonic()
        se = gem5_se_engine.evaluate(
            elf, os.path.join(outdir, "gem5-se"),
            gem5=cfg["gem5"], config=cfg["gem5_config"],
            timeout=case.run_timeout, musl_root=cfg["musl_root"],
            argv=case.run_argv, stdin_path=stdin_path, cwd=run_dir,
            **loader)
        case.run_seconds = time.monotonic() - run_started
        case.run_cmd = se["cmd"]
        case.gap = se["gap"]
        case.sim_log = se["sim_log"] or ""
        rc, timed = se["exit"], False
        stdout, stderr = se["stdout"], se["stderr"]
        record_channels(case, stdout, stderr)
        if se["status"] == "BLOCKED":
            case.klass = "blocked"
            case.reason = se["reason"]
            case.first_error = first_output_line(stdout, stderr)
            return case
        if rc is not None and rc < 0:
            # A host signal is a simulator/host event, never a guest verdict;
            # the qemu -strace probe below does not apply to the SE engine.
            case.klass = "blocked"
            case.reason = f"gem5 killed by host signal {-rc} (not a verdict)"
            case.first_error = first_output_line(stdout, stderr)
            return case
    else:
        cmd = [cfg["qemu"]]
        if cfg["mode"] == "dynamic":
            cmd += ["-L", cfg["guest_root"]]
        cmd += [elf] + list(case.run_argv)
        case.run_cmd = cmd
        run_started = time.monotonic()
        rc, stdout, stderr, timed = run_channels(
            cmd, outdir, timeout=case.run_timeout, cwd=run_dir,
            stdin_path=stdin_path)
        case.run_seconds = time.monotonic() - run_started
    record_channels(case, stdout, stderr)
    if timed:
        case.klass = "blocked"
        case.reason = (f"timeout after {case.run_timeout}s (blocked, not "
                       f"pass/fail)")
        case.first_error = first_output_line(stdout, stderr)
        return case
    if rc is None:
        case.klass = "blocked"
        case.reason = "qemu did not return an exit code"
        return case
    if rc < 0:
        info, why = guest_signal_probe(case)
        if info:
            case.guest_signal = info["name"]
            case.guest_signal_detail = info["detail"]
            case.exit = 128 + info["signo"]
            case.first_error = first_output_line(stdout, stderr)
            case.klass = "fail"
            case.reason = (
                f"guest died of {info['name']} ({info['detail']}); qemu "
                f"forwarded the target signal and then re-raised it as host "
                f"signal {-rc}, so rc<0 is not an emulator fault -- the "
                f"'-strace' log {info['log']} carries the '--- SIG' delivery "
                f"line and no 'QEMU internal' (QEMU-075t criterion).  Guest "
                f"signal verdict => fail, not blocked")
            note = GUEST_FAULT_NOTES.get(case.cid)
            if note:
                case.reason += "; " + note
            return case
        case.klass = "blocked"
        case.reason = f"qemu killed by host signal {-rc}"
        issue = QEMU_SIGNAL_ISSUES.get(case.cid)
        if issue:
            case.reason += f" (qemu-user crash; see {issue})"
        case.reason += f"; {why}"
        case.first_error = first_output_line(stdout, stderr)
        return case
    case.exit = rc
    case.first_error = first_output_line(stdout, stderr)

    if case.oracle_kind == "none":
        if rc == case.expected_exit:
            case.klass = "pass"
            case.reason = (f"exit {rc}; exit-only (expected "
                           f"{case.expected_exit}), NOT an output-equivalence "
                           f"verdict; output sha256 recorded")
        else:
            case.klass = "fail"
            note = exit_code_note(rc, case.sim_log)
            case.reason = (f"guest exit {rc}, expected {case.expected_exit} "
                           f"(exit-only oracle)"
                           + (f"; {note}" if note else "")
                           + f"; first output: {case.first_error[:200]}")
        return case

    if case.oracle_kind == "unsplittable":
        case.klass = "blocked"
        case.reason = (
            "blocked: the upstream reference is one interleaved stream whose "
            "bytes cannot be attributed to a channel ("
            + ref_split.UNSPLITTABLE[case.cid] + ")")
        return case

    if case.oracle_kind == "md5":
        return compare_md5_oracle(case, rc)

    # Per-channel reference (TESTCASES-006).  Upstream ships one interleaved
    # document; its two channels were partitioned once by ref_split.py and are
    # compared separately here: stdout against ``.ref.stdout``, stderr against
    # ``.ref.stderr``, each byte-exact, plus the exit code.  The two channels
    # are never re-merged, so the verdict does not depend on libc buffering
    # order.  When the program's CMake sets FP_TOLERANCE/FP_ABSTOLERANCE/
    # FP_IGNOREWHITESPACE, upstream compares stdout with fpcmp (its own tool,
    # built here from the locked corpus' tools/fpcmp.c with the host
    # compiler); stderr stays byte-exact.
    fp = case.cmake
    use_fpcmp = bool(fp and (fp.fp_tolerance or fp.fp_abstolerance
                             or fp.fp_ignorewhitespace)
                     and cfg.get("fpcmp"))
    if use_fpcmp:
        actual_path = os.path.join(outdir, "actual.stdout")
        with open(actual_path, "wb") as fh:
            fh.write(case.stdout)
        cmd = [cfg["fpcmp"]]
        if fp.fp_tolerance:
            cmd += ["-r", fp.fp_tolerance]
        if fp.fp_abstolerance:
            cmd += ["-a", fp.fp_abstolerance]
        if fp.fp_ignorewhitespace:
            cmd += ["-i"]
        cmd += [actual_path, case.ref_stdout]
        case.compare = "fpcmp"
        case.compare_cmd = cmd
        _rc, _out, _err, timed = run_bytes(cmd, timeout=60)
        stdout_ok = (not timed and _rc == 0)
    else:
        stdout_ok = case.stdout == case.ref_stdout_bytes
    stderr_ok = case.stderr == case.ref_stderr_bytes
    exit_ok = rc == case.expected_exit

    if not stderr_ok and case.ref_stderr_bytes == b"" and case.stderr:
        # The committed split has an empty stderr channel, but the guest wrote
        # some: the source-derived partition is incomplete here, so this is a
        # gap in the reference split, not a content verdict.
        case.klass = "blocked"
        case.reason = (
            f"blocked: the guest wrote {len(case.stderr)} B to stderr but the "
            f"per-channel reference for {case.oracle_path} carries an empty "
            f"stderr channel (source-derived split incomplete; re-run "
            f"ref_split.py)")
        return case

    if stdout_ok and stderr_ok and exit_ok:
        case.klass = "pass"
        label = "raw channels" if case.oracle_kind == "raw" else "channels"
        how = "fpcmp+stderr byte-exact" if use_fpcmp else "byte-exact"
        case.reason = (f"{label} ({case.oracle_path}): stdout and stderr "
                       f"matched ({how}), exit {rc}")
    else:
        docs = (case.stdout, case.stderr)
        gap = platform_gap_reason(case, docs)
        if gap:
            case.klass = "blocked"
            case.reason = (f"blocked: the run completed (exit {rc}) but "
                           f"cannot reach the oracle -- {gap[0]}")
            case.first_error = gap[1] or case.first_error
            return case
        case.klass = "fail"
        detail = []
        if not stdout_ok:
            if use_fpcmp:
                detail.append("stdout differs (fpcmp reported a difference; "
                              f"tolerance={fp.fp_tolerance or '-'} "
                              f"abstol={fp.fp_abstolerance or '-'} "
                              f"ignore-ws={fp.fp_ignorewhitespace})")
            else:
                detail.append(
                    f"stdout differs ({len(case.stdout)} B vs "
                    f"{len(case.ref_stdout_bytes)} B, sha256 "
                    f"{case.stdout_sha256[:16]})")
        if not stderr_ok:
            detail.append(f"stderr differs ({len(case.stderr)} B vs "
                          f"{len(case.ref_stderr_bytes)} B, sha256 "
                          f"{case.stderr_sha256[:16]})")
        if not exit_ok:
            detail.append(f"exit {rc} != {case.expected_exit}")
        note = exit_code_note(rc, case.sim_log)
        if note:
            detail.append(note)
        case.reason = (f"oracle mismatch ({case.oracle_path}): "
                       + "; ".join(detail)
                       + f"; first output: {case.first_error[:160]}")
    return case


def compare_md5_oracle(case: Case, rc):
    """Hash-form reference (HASH_PROGRAM_OUTPUT): one md5 for one document.

    A digest carries no bytes, so it cannot be split into channels.  The
    sound case is when exactly one channel is non-empty: the upstream
    single-stream document is then that channel plus RunSafely's ``exit N``
    tail, and the hash *is* a per-channel check.  With both channels non-empty
    the interleaving is unknowable without an fd-write-order log, so the case
    is reported BLOCKED -- never silently passed and never failed as if the
    content differed.
    """
    if case.stdout and case.stderr:
        case.klass = "blocked"
        case.reason = (
            "blocked: the reference is a hash of upstream's *single stream* "
            f"({case.oracle_path}), but the guest wrote both channels "
            f"(stdout {len(case.stdout)} B / stderr {len(case.stderr)} B): "
            "the interleaving is not recoverable from a digest, so the "
            "per-channel criterion cannot be applied")
        return case
    channel = case.stdout if case.stdout else case.stderr
    actual_doc = channel + (b"exit %d\n" % rc)
    actual = hashlib.md5(actual_doc).hexdigest()
    if actual == case.expected_hash:
        case.klass = "pass"
        name = "stdout" if case.stdout else ("stderr" if case.stderr else
                                             "empty")
        case.reason = (f"md5({name}+exit) == {case.expected_hash} "
                       f"({case.oracle_path}); the other channel is empty, so "
                       f"upstream's single stream is exactly the {name} "
                       f"channel; exit {rc} is part of the hashed document")
        return case
    gap = platform_gap_reason(case, (case.stdout, case.stderr))
    if gap:
        case.klass = "blocked"
        case.reason = (f"blocked: the run completed (exit {rc}) but cannot "
                       f"reach the oracle -- {gap[0]}")
        case.first_error = gap[1] or case.first_error
        return case
    case.klass = "fail"
    note = exit_code_note(rc, case.sim_log)
    case.reason = (f"oracle mismatch ({case.oracle_path}): "
                   f"md5(channel+exit)={actual} expected {case.expected_hash},"
                   f" exit {rc} (the exit code is inside the hashed document; "
                   f"the other channel is empty)"
                   + (f"; {note}" if note else ""))
    return case


def record_channels(case: Case, stdout: bytes, stderr: bytes):
    """Store the two captured channels (never merged)."""
    case.stdout = stdout
    case.stderr = stderr
    case.stdout_sha256 = sha256_bytes(stdout)
    case.stdout_size = len(stdout)
    case.stderr_sha256 = sha256_bytes(stderr)
    case.stderr_size = len(stderr)


def build_and_run(case: Case, cfg, work_dir):
    """Time one case (the wall-clock evidence behind the duration estimate)."""
    started = time.monotonic()
    try:
        return _build_and_run(case, cfg, work_dir)
    finally:
        case.seconds = time.monotonic() - started


# ---------------------------------------------------------------------------
# known-fail audit
# ---------------------------------------------------------------------------
def iss246_evidence(case: Case):
    """Recompute the basis for one case; return (ok, evidence)."""
    if not case.tls_hits:
        return False, "no live TLS declaration in the case's own sources"
    if not any(p in case.first_error for p in ISS246_PATTERNS):
        return False, (f"first diagnostic is not the TLS one: "
                       f"{case.first_error or '(none)'}")
    return True, (f"live TLS scan hit {case.tls_hits}; diagnostic "
                  f"{next(p for p in ISS246_PATTERNS if p in case.first_error)!r}")


def iss265_evidence(case: Case):
    """Recompute one admission row; return (ok, evidence).

    A missing row is refused (the admission is per case), and so is any row
    whose live condition does not hold -- such a case stays ``fail``.
    """
    row = ISS265_ADMISSION.get(case.cid)
    if row is None:
        return False, ("not an admitted per-case row (admission is per case, "
                       "never per class)")
    if case.exit is None:
        return False, "no guest exit code (the run produced no verdict)"
    if case.oracle_kind == "md5":
        channel = case.stdout if case.stdout else case.stderr
        actual_doc = channel + (b"exit %d\n" % case.exit)
        mismatched = hashlib.md5(actual_doc).hexdigest() != case.expected_hash
        exit_ok = case.exit == 0
        exit_why = f"exit {case.exit} (ruled runs exit 0)"
    elif case.oracle_kind in ("stdout", "raw"):
        mismatched = (case.stdout != case.ref_stdout_bytes
                      or case.stderr != case.ref_stderr_bytes)
        exit_ok = case.exit == case.expected_exit
        exit_why = (f"exit {case.exit} == expected {case.expected_exit}"
                    if exit_ok else
                    f"exit {case.exit} != expected {case.expected_exit}")
    else:
        return False, (f"oracle form {case.oracle_kind!r} cannot carry this "
                       f"basis")
    if not mismatched:
        return False, "the oracle matched, so there is no failure to explain"
    if not exit_ok:
        return False, f"exit differs from the ruled runs: {exit_why}"
    if row["kind"] != "channel-interleave":
        return False, f"unknown admission kind {row['kind']!r}"
    return True, (f"stdout {len(case.stdout)} B / stderr "
                  f"{len(case.stderr)} B; {row['why']}")


def data_file_on_argv(case: Case):
    """The case's own data file actually read by the run (run copy first)."""
    for token in case.run_argv:
        if token.startswith("-") or "=" in token:
            continue
        for base in (os.path.join(case.outdir, "run"), case.unit_dir):
            path = os.path.join(base, token)
            if os.path.isfile(path):
                return path
    return ""


def b10b_indices(word: int):
    """The 8b10b table indices calc.c derives from one input word.

    testbench.c:72 calls ``calc(bits0&0xff, bits0>>8)``; calc.c:170-171
    builds ``index5 = ((theWord>>3)&0x1f)|(k<<5)`` and
    ``index3 = ((theWord)&0x7)|(k<<3)``.  Re-read here, never assumed.
    """
    k = word >> 8
    return (((word >> 3) & 0x1F) | (k << 5), (word & 0x7) | (k << 3))


def b10b_table_bounds(case: Case):
    """The ``lookupTable5B[...]``/``lookupTable3B[...]`` bounds (live)."""
    bounds = {}
    table_src = ""
    for src in case.sources:
        try:
            text = read_text(src)
        except OSError:
            continue
        for name, bound in B10B_TABLE_RE.findall(text):
            bounds.setdefault(name, int(bound))
            table_src = table_src or os.path.basename(src)
    return bounds, table_src


def b10b_converted_index_check(case: Case):
    """Re-read the converted run input and prove every index is in range.

    Returns (ok, evidence).  This is the positive counterpart of the
    evidence TESTCASES-080t removed: the file is now big-endian on disk, so a
    big-endian decode gives exactly the words the corpus author wrote, and each
    word's ``index5``/``index3`` must stay inside the bounds the case's own
    sources declare.  ``fread`` stopping at 2000 words does not shrink the
    claim: all 65536 words are checked.
    """
    bounds, table_src = b10b_table_bounds(case)
    missing = sorted({"lookupTable5B", "lookupTable3B"} - set(bounds))
    if missing:
        return False, (f"table declaration(s) {missing} not found in the "
                       f"case's own sources")
    data = data_file_on_argv(case)
    if not data:
        return False, "the case's data file named on the run argv is missing"
    try:
        with open(data, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        return False, f"cannot re-read the data file {data}: {exc}"
    if len(raw) < 4 or len(raw) % 4:
        return False, (f"data file {data} is {len(raw)} B, not a whole number "
                       f"of u32 words")
    words = [int.from_bytes(raw[i:i + 4], "big")
             for i in range(0, len(raw), 4)]
    worst5 = worst3 = 0
    bad = 0
    for word in words:
        i5, i3 = b10b_indices(word)
        worst5 = max(worst5, i5)
        worst3 = max(worst3, i3)
        if i5 >= bounds["lookupTable5B"] or i3 >= bounds["lookupTable3B"]:
            bad += 1
    if bad:
        return False, (f"{bad} of {len(words)} converted word(s) still index "
                       f"past lookupTable5B[{bounds['lookupTable5B']}]/"
                       f"lookupTable3B[{bounds['lookupTable3B']}] "
                       f"(worst index5={worst5}, index3={worst3})")
    return True, (f"{data}: {len(words)} big-endian words, all in range -- "
                  f"worst index5={worst5} < lookupTable5B"
                  f"[{bounds['lookupTable5B']}], worst index3={worst3} < "
                  f"lookupTable3B[{bounds['lookupTable3B']}] (bounds declared "
                  f"in {table_src})")


def iss265_admission_selfcheck():
    """Reverse check: the table is closed and refuses loose cases.

    Returns a list of problems (empty = ok).  Each negative probe is a
    reachable FAIL path: an unlisted case must be refused even when its
    documents look like an interleave, and a listed case whose oracle matched
    must be refused too.
    """
    problems = []
    expected = {}
    got = {cid: row.get("kind") for cid, row in ISS265_ADMISSION.items()}
    if got != expected:
        problems.append(f"admission table {got} != {expected}")

    unlisted = Case("MultiSource/Applications/lua", "MultiSource/Applications",
                    "multi", "", [])
    unlisted.klass = "fail"
    unlisted.oracle_kind = "stdout"
    unlisted.exit = 0
    unlisted.expected_exit = 0
    unlisted.stdout = b"b\na\n"
    unlisted.ref_stdout_bytes = b"a\nb\n"
    ok, why = iss265_evidence(unlisted)
    if ok:
        problems.append(f"unlisted case admitted: {why}")

    matched = Case("MultiSource/Applications/ClamAV",
                   "MultiSource/Applications", "multi", "", [])
    matched.klass = "fail"
    matched.oracle_kind = "stdout"
    matched.exit = 0
    matched.expected_exit = 0
    matched.stdout = b"a\n"
    matched.ref_stdout_bytes = b"a\n"
    ok, why = iss265_evidence(matched)
    if ok:
        problems.append(f"admitted case without a mismatch accepted: {why}")

    # A stderr-channel difference alone is a real mismatch for the per-channel
    # criterion (reachable FAIL path of the channel check).
    sized = Case("MultiSource/Applications/ClamAV",
                 "MultiSource/Applications", "multi", "", [])
    sized.klass = "fail"
    sized.oracle_kind = "stdout"
    sized.exit = 0
    sized.expected_exit = 0
    sized.stdout = b"a\n"
    sized.ref_stdout_bytes = b"a\n"
    sized.stderr = b"unexpected\n"
    sized.ref_stderr_bytes = b""
    ok, why = iss265_evidence(sized)
    if ok:
        problems.append(f"stderr-only difference accepted without a row: "
                        f"{why}")
    return problems


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def prepare_cases(cases, suite_root: str, load_channels=True):
    for case in cases:
        tree_root = os.path.join(suite_root, case.tree)
        case.cmake = derive_cmake_config(suite_root, tree_root, case.unit_dir)
        # Include path: upstream's own ``include_directories`` /
        # ``target_include_directories`` declarations on the unit's CMakeLists
        # chain (already expanded and resolved by the evaluator).  A unit that
        # declares none -- no CMakeLists.txt at all (Polybench's template), or
        # the declaration sits in a branch upstream would not take on this libc
        # (archie-client's ``check_function_exists(re_comp)``) -- is compiled
        # with ``-I<unit_dir>``, CMake's CMAKE_CURRENT_SOURCE_DIR view, and the
        # source of the -I set is recorded in the JSON.
        if case.cmake.include_dirs:
            case.cmake.include_dir_source = "cmake"
        else:
            case.cmake.include_dirs = [case.unit_dir]
            case.cmake.include_dir_source = (
                "unit-dir-fallback (no include_directories/"
                "target_include_directories declaration applies to this unit)")
        parse_run_options(case, case.cmake)
        dropped = [a for a in case.cmake.ldflags
                   if a.startswith("-l") and a != "-lm"]
        if dropped:
            case.notes.append(
                "upstream -l flags not passed (musl keeps libm in libc; the "
                "lock has no separate " + ", ".join(dropped) + ")")
        load_oracle(case, suite_root, load_channels=load_channels)
        if case.cid in CASE_NOTES:
            case.notes.append(CASE_NOTES[case.cid])
    return cases


def run_round(cases, cfg, work_dir, jobs, args, excluded, progress=None):
    """Execute one link-mode round; return (results, counts, audit)."""
    results = []
    total = len(cases)
    done = {"n": 0}

    def note(case):
        done["n"] += 1
        if progress:
            exit_txt = "?" if case.exit is None else str(case.exit)
            progress(f"[{done['n']}/{total}] {case.klass.upper():10s} "
                     f"{case.cid} exit={exit_txt} "
                     f"({case.seconds:.1f}s)")

    if jobs <= 1:
        for case in cases:
            build_and_run(case, cfg, work_dir)
            results.append(case)
            note(case)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(build_and_run, case, cfg, work_dir): case
                       for case in cases}
            for future in concurrent.futures.as_completed(futures):
                case = future.result()
                results.append(case)
                note(case)
    results.sort(key=lambda c: c.cid)

    #admission runs after the round: a ``fail`` may become
    # ``known-fail`` only when its own row's live evidence holds.
    iss265_refused = []
    for r in results:
        if r.klass != "fail" or r.cid not in ISS265_ADMISSION:
            continue
        basis_ok, evidence = iss265_evidence(r)
        if not basis_ok:
            iss265_refused.append(f"{r.cid}: {evidence}")
            continue
        r.klass = "known-fail"
        r.known_fail_basis = ISS265_ID
        r.known_fail_evidence = evidence
        r.reason = f"{ISS265_ID} (per-case basis holds): {r.reason}"

    counts = {k: sum(1 for r in results if r.klass == k)
              for k in ("pass", "fail", "known-fail", "blocked", "excluded")}
    counts["excluded"] = len(excluded)
    total = len(results)
    counts["total"] = total
    counts["pass_recorded"] = sum(1 for r in results
                                  if r.klass == "pass"
                                  and r.oracle_kind != "none")
    counts["pass_exit_only"] = sum(1 for r in results
                                   if r.klass == "pass"
                                   and r.oracle_kind == "none")

    executed = [r.cid for r in results]
    expected_ids = [c.cid for c in cases]
    closure_ok = executed == expected_ids and len(set(executed)) == len(executed)
    if not args.only and args.limit is None:
        closure_ok = closure_ok and len(cases) == args.expected_a_units

    bad_known = []
    for r in results:
        if r.klass != "known-fail":
            continue
        if r.known_fail_basis == ISS246_ID:
            basis_ok, _evidence = iss246_evidence(r)
        elif r.known_fail_basis == ISS265_ID:
            basis_ok, _evidence = iss265_evidence(r)
        else:
            basis_ok = False
        if not basis_ok:
            bad_known.append(f"{r.cid} (basis={r.known_fail_basis or 'none'} "
                             f"does not hold)")
    misrouted = [r.cid for r in results
                 if r.klass == "known-fail" and r.known_fail_basis == ISS265_ID
                 and r.cid not in ISS265_ADMISSION]
    if misrouted:
        bad_known.extend(f"{cid} (admission is per case)"
                         for cid in misrouted)
    admission_problems = iss265_admission_selfcheck()
    signal_problems = signal_delivery_selfcheck()
    unexplained = [r.cid for r in results if r.klass == "fail"]
    classification_ok = (not bad_known and not admission_problems
                         and not signal_problems)
    ok = (counts["fail"] == 0 and counts["blocked"] == 0 and closure_ok
          and classification_ok and cfg["census_ok"])
    return results, counts, dict(
        closure_ok=closure_ok, classification_ok=classification_ok,
        bad_known=bad_known, unexplained=unexplained,
        iss265_refused=iss265_refused,
        admission_problems=admission_problems,
        signal_problems=signal_problems, ok=ok)


def emit_round(cfg, cases, results, counts, audit, census, args, excluded,
               lines):
    mode = cfg["mode"]

    def emit(text=""):
        sys.stdout.write(text + "\n")
        sys.stdout.flush()
        lines.append(text)

    oracle_counts = {k: sum(1 for c in cases if c.oracle_kind == k)
                     for k in ("stdout", "md5", "raw", "none",
                               "unsplittable")}
    emit(f"run_llvm_ts_user: mode={mode} engine={cfg['engine']} "
         f"cases={len(cases)} (现场枚举, 非写死)")
    if cfg["engine"] == "gem5-se":
        emit(f"  engine: gem5 syscall emulation ({cfg['gem5_config']} "
             f"--binary <elf>; "
             + ("dynamic ET_EXEC+PT_INTERP via --interp-dir/--redirect"
                if mode == "dynamic" else "static ET_EXEC"))
        emit(f"  SE timeout: {cfg['gem5_timeout']}s per case "
             f"(timeout/syscall-gap => blocked, never a verdict)")
    emit(f"  suite: {cfg['src']} (patchless, manifest-locked)")
    emit(f"  link base: lld default (no -T / no linker script)")
    emit(f"  musl headers: -nostdinc + public user view "
         f"{', '.join(MUSL_USER_INCLUDE_DIRS)}")
    emit(f"  compile: -target {TARGET} {' '.join(BASE_CFLAGS)} "
         f"{' '.join(SMALL_PROBLEM_CFLAGS)} + upstream CMake flags")
    from_cmake = sum(1 for c in cases
                     if c.cmake.include_dir_source == "cmake")
    emit(f"  include dirs: from CMake declarations = {from_cmake} case(s); "
         f"unit-dir fallback = {len(cases) - from_cmake} case(s) "
         f"(per-case set + source in the JSON)")
    emit(f"  oracle: upstream reference, precedence "
         f".small > .big-endian > default; compared per channel "
         f"(TESTCASES-006).  forms: channels="
         f"{oracle_counts['stdout']} md5(one-channel hash)="
         f"{oracle_counts['md5']} raw={oracle_counts['raw']} "
         f"none(exit-only)={oracle_counts['none']} "
         f"unsplittable(declared)={oracle_counts['unsplittable']}")
    emit(f"  work dir: {cfg['work_dir']}")
    emit(f"  scope A census: SingleSource/Benchmarks "
         f"{census['a_audit']['a_single_units']}/"
         f"{census['a_audit']['a_single_c_files']} .c with main; "
         + ", ".join(f"{t} {n} program dirs"
                      for t, n in census["a_audit"]["a_multi_units"].items())
         + f"; A discovered {census['a_discovered']} = executed "
           f"{census['a_units']} + excluded {len(excluded)}")
    emit(f"  scope B census (NOT run): "
         + ", ".join(f"{t} {v['units']}"
                     for t, v in census["b"].items())
         + f"; B total {census['b_units']}")
    emit(f"  scope C census: External .c={census['c']['External']['c_files']} "
         f"(with main {census['c']['External']['units_with_main']}); "
         f"non-C suffixes "
         f"{census['c']['non-c-suffixes']['counts']}; MicroBenchmarks "
         f".c={census['c']['MicroBenchmarks']['c_files']} (with main "
         f"{census['c']['MicroBenchmarks']['units_with_main']})")
    emit(f"  known-fail admission: {', '.join(sorted(KNOWN_FAIL_BASES))} "
         f"(per-case evidence recomputed live)")
    emit(f"  test glue: PRNG {sorted(CASE_PRNG_GLUE)}; stdio "
         f"{sorted(CASE_STDIO_GLUE)}; LE32 input "
         f"{sorted(CASE_LE32_INPUTS)}; source patch "
         f"{sorted(CASE_SOURCE_PATCHES)} (declared per case, corpus patchless; "
         f"applied to the run copy / link line only)")
    emit(f"  tolerance comparison: "
         + (f"upstream fpcmp at {cfg['fpcmp']}"
            if cfg.get("fpcmp") else
            f"fpcmp unavailable ({cfg.get('fpcmp_note', '-')}); byte-exact "
            f"only"))

    for case in cases:
        base = "?" if case.min_pt_load is None else hex(case.min_pt_load)
        act = "?" if case.exit is None else str(case.exit)
        emit(f"  {case.klass.upper():10s} {case.cid} exit={act} base={base} "
             f"oracle={case.oracle_kind}  ({case.reason})")
        if case.klass == "known-fail":
            emit(f"             basis: {case.known_fail_basis} -- "
                 f"{case.known_fail_evidence}")
        for note in case.notes:
            emit(f"             note: {note}")

    if not audit["closure_ok"]:
        emit(f"[FAIL] closure: executed {len(results)} case(s) != discovered "
             f"scope-A set {len(cases)}")
    if audit["bad_known"]:
        emit(f"[FAIL] known-fail without live basis evidence: "
             f"{audit['bad_known']}")
    if audit.get("admission_problems"):
        emit(f"[FAIL] admission self-check (closed per-case table): "
             f"{audit['admission_problems']}")
    if audit.get("signal_problems"):
        emit(f"[FAIL] guest-signal criterion self-check: "
             f"{audit['signal_problems']}")
    if audit.get("iss265_refused"):
        emit(f"  admission rows refused (basis does not hold => stay fail): "
             f"{audit['iss265_refused']}")
    if audit["unexplained"]:
        emit(f"[FAIL] unclassified failure(s) remain: {audit['unexplained']}")

    emit(f"\nllvm-ts-user: mode={mode} engine={cfg['engine']} "
         f"total={counts['total']} "
         f"pass={counts['pass']} fail={counts['fail']} "
         f"known-fail={counts['known-fail']} blocked={counts['blocked']} "
         f"excluded={counts['excluded']}")
    emit(f"  pass split: reference oracle={counts['pass_recorded']} / "
         f"exit-only (NOT equivalence)={counts['pass_exit_only']}")
    for eid, reason in excluded:
        emit(f"  EXCLUDED {eid}: {reason}")
    for r in results:
        if r.klass in ("fail", "known-fail", "blocked"):
            emit(f"  {r.klass.upper()} {r.cid}: {r.reason}")
    if args.only or args.limit is not None:
        emit("  note: --only/--limit pilot run; counts are a subset "
             "(excluded is the declared scope-wide set)")
    emit("run_llvm_ts_user: " + ("PASS" if audit["ok"] else "FAIL"))
    return audit["ok"]


def _round_path(path: str, mode: str, both: bool):
    if not both:
        return path
    root, ext = os.path.splitext(path)
    return f"{root}-{mode}{ext}"


def write_artifacts(cfg, cases, results, counts, audit, census, args,
                    excluded):
    mode = cfg["mode"]
    both = cfg.get("both_rounds", False)
    json_out = abspath(args.json_out)
    report_out = abspath(args.report_out)
    json_out = _round_path(json_out, mode, both)
    report_out = _round_path(report_out, mode, both)
    record = dict(mode=mode, engine=cfg["engine"],
                  gem5=(cfg["gem5"] if cfg["engine"] == "gem5-se" else None),
                  gem5_timeout=(cfg["gem5_timeout"]
                                if cfg["engine"] == "gem5-se" else None),
                  gem5_output_order=("guest fd1 and fd2 kept in separate host "
                                    "files and compared per channel"
                                    if cfg["engine"] == "gem5-se" else None),
                  criterion=("per-channel: stdout==ref.stdout and "
                             "stderr==ref.stderr, each byte-exact, plus exit "
                             "(TESTCASES-006)"),
                  suite=cfg["src"],
                  seed=dict(target=TARGET, base="lld default",
                            musl_headers=list(MUSL_USER_INCLUDE_DIRS),
                            base_cflags=list(BASE_CFLAGS),
                            small_problem=list(SMALL_PROBLEM_CFLAGS),
                            case_timeouts=CASE_TIMEOUTS,
                            case_timeout_basis=CASE_TIMEOUT_BASIS),
                  discovered=census["a_discovered"],
                  excluded=[dict(id=cid, reason=reason)
                            for cid, reason in excluded],
                  total=counts["total"], counts=counts,
                  oracle_counts={k: sum(1 for c in cases
                                        if c.oracle_kind == k)
                                 for k in ("stdout", "md5", "raw", "none",
                                           "unsplittable")},
                  census=census, closure_ok=audit["closure_ok"],
                  classification_ok=audit["classification_ok"],
                  known_fail_bases=KNOWN_FAIL_BASES,
                  test_glue=dict(prng_glue=sorted(CASE_PRNG_GLUE),
                                 stdio_glue=sorted(CASE_STDIO_GLUE),
                                 le32_inputs=sorted(CASE_LE32_INPUTS),
                                 source_patches=sorted(CASE_SOURCE_PATCHES),
                                 dir=os.path.relpath(GLUE_DIR, REPO_ROOT)),
                  filtered=bool(args.only or args.limit is not None),
                  cases=[r.as_dict(mode) for r in results])
    os.makedirs(os.path.dirname(json_out) or ".", exist_ok=True)
    with open(json_out, "w") as fh:
        json.dump(record, fh, indent=2)
    return json_out, report_out, record


def main() -> int:
    ap = argparse.ArgumentParser(
        description="llvm-test-suite user-mode suite (TESTCASES-048t)")
    ap.add_argument("--link-mode", choices=("static", "dynamic", "both"),
                    required=False,
                    help="one link mode per round (no default); 'both' runs "
                         "static to completion, then dynamic, over the same "
                         "enumeration snapshot")
    ap.add_argument("--clang", default=DEFAULT_CLANG)
    ap.add_argument("--ldlld", default=DEFAULT_LDLD)
    ap.add_argument("--qemu", default=DEFAULT_QEMU)
    ap.add_argument("--suite-src", default=DEFAULT_SRC)
    ap.add_argument("--musl", default=DEFAULT_MUSL)
    ap.add_argument("--work-dir", default=DEFAULT_WORK_DIR)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT,
                    help="per-case run timeout in seconds (timeout => blocked); "
                         "a floor: CASE_TIMEOUTS entries win when larger")
    ap.add_argument("--jobs", type=int, default=DEFAULT_JOBS,
                    help="parallel cases (default 4; never all cores)")
    ap.add_argument("--engine", choices=gem5_se_engine.ENGINES, default="qemu",
                    help="run engine: qemu-user (default) or gem5 syscall "
                         "emulation (GEM5-021t; static ET_EXEC, or a dynamic "
                         "ET_EXEC+PT_INTERP run through the guest root).  The "
                         "corpus, build line and reference oracle do not change")
    ap.add_argument("--gem5", default=None,
                    help="gem5.opt binary (default: $GEM5_SE_BIN or the "
                         "component build tree)")
    ap.add_argument("--gem5-config", default=None,
                    help="SE configuration script (default: $GEM5_SE_CONFIG)")
    ap.add_argument("--gem5-timeout", type=int, default=DEFAULT_GEM5_TIMEOUT,
                    help="per-case SE timeout in seconds (BLOCKED, not a "
                         "verdict)")
    ap.add_argument("--only", action="append", default=None,
                    help="run only cases whose id matches this regex "
                         "(repeatable; pilots)")
    ap.add_argument("--limit", type=int, default=None,
                    help="run the first N enumerated cases (pilots)")
    ap.add_argument("--list", action="store_true",
                    help="print scope A/B/C census and per-unit derived "
                         "configuration, build nothing")
    ap.add_argument("--list-cases", dest="list_cases", action="store_true",
                    help="print the discovered runnable case ids (one per "
                         "line) and exit: discovery only, nothing is built or "
                         "run (longrace scheduling)")
    ap.add_argument("--snapshot-runs", default=None, metavar="DIR",
                    help="opt-in: after a case's run directory is prepared "
                         "(unit copy + llvm_test_data + test glue + generated "
                         "inputs) and before it is executed, copy that tree to "
                         "DIR/<mode>/<slug>/.  A second execution backend "
                         "(qemu-system) runs the case in this exact input "
                         "tree instead of re-deriving the preparation.  The "
                         "default (no flag) is unchanged")
    ap.add_argument("--json-out", required=False,
                    help="per-case JSON result file (required for a run; "
                         "relative paths "
                         "resolve against the caller's CWD).  With "
                         "--link-mode both the mode suffix is appended once "
                         "(<stem>-static.json / <stem>-dynamic.json).  Each "
                         "round also creates "
                         "<work-dir>/<UTC>-llvm-ts-user-<mode>/ with "
                         "run.json/run.log/meta.json (INFRA-093t)")
    ap.add_argument("--report-out", default=None,
                    help="human-readable report (default: same path as "
                         "--json-out with a .log extension)")
    ap.add_argument("--inject-wrong-oracle", default=None, metavar="REGEX",
                    help="evidence only: after loading the upstream oracle, "
                         "corrupt the expectation of matching cases so the "
                         "normal comparison must FAIL (proves the FAIL path)")
    args = ap.parse_args()
    if args.list_cases:
        # Discovery only (no toolchain, no work dir, nothing built/run).
        suite_root = abspath(args.suite_src)
        if not os.path.isdir(suite_root):
            sys.stderr.write(f"ERROR: llvm-test-suite source not found: "
                             f"{suite_root} (run 'make fetch' first)\n")
            return 2
        cases, _excluded, census = discover(suite_root)
        if not census.get("a_census_ok", False):
            sys.stderr.write("ERROR: discover() scope-A census is "
                             "inconsistent\n")
            return 2
        selected = cases
        if args.only:
            patterns = [re.compile(p) for p in args.only]
            selected = [c for c in cases
                        if any(p.search(c.cid) for p in patterns)]
            if not selected:
                sys.stderr.write(f"ERROR: no case matches --only "
                                 f"{args.only}\n")
                return 2
        if args.limit is not None:
            selected = selected[:args.limit]
            if not selected:
                sys.stderr.write("ERROR: --limit selected no case\n")
                return 2
        for case in selected:
            print(case.cid)
        return 0
    if not args.link_mode:
        sys.stderr.write("ERROR: --link-mode is required "
                         "(static|dynamic|both)\n")
        return 2
    if not args.json_out:
        sys.stderr.write("ERROR: --json-out is required for a run\n")
        return 2
    # TESTCASES-085t: reap own-session qemu children when an external
    # SIGTERM/SIGINT/SIGHUP kills this runner (must precede any spawn).
    proc_reap.install()
    # docs/Process-08: a subset run (--only/--limit) must never land in
    # authoritative/.  Reject before any directory is created.
    subset_bits = []
    if args.only:
        subset_bits.append(f"--only {args.only!r}")
    if args.limit is not None:
        subset_bits.append(f"--limit {args.limit}")
    guard = _run_artifacts.subset_authoritative_error(
        " ".join(subset_bits) or None, args.work_dir)
    if guard:
        sys.stderr.write(f"ERROR: {guard}\n")
        return 2
    json_out = abspath(args.json_out)
    report_out = (abspath(args.report_out) if args.report_out else
                  os.path.splitext(json_out)[0] + ".log")
    args.json_out = json_out
    args.report_out = report_out

    if args.jobs < 1:
        sys.stderr.write("ERROR: --jobs must be >= 1\n")
        return 2

    suite_root = abspath(args.suite_src)
    musl = abspath(args.musl)
    work_dir = abspath(args.work_dir)
    cfg = {
        "src": suite_root,
        "engine": args.engine,
        "clang": abspath(args.clang),
        "ldlld": abspath(args.ldlld),
        "qemu": abspath(args.qemu),
        "gem5": abspath(args.gem5 or gem5_se_engine.default_gem5()),
        "gem5_config": abspath(args.gem5_config
                               or gem5_se_engine.default_se_config()),
        "gem5_timeout": args.gem5_timeout,
        "musl_root": musl,
        "timeout": args.timeout,
        "work_dir": work_dir,
        "snapshot_runs": (abspath(args.snapshot_runs)
                          if args.snapshot_runs else None),
    }
    cfg["musl_incs"] = ["-nostdinc"]
    for d in MUSL_USER_INCLUDE_DIRS:
        cfg["musl_incs"] += ["-I", os.path.join(musl, d)]

    try:
        require_exec(cfg["clang"], "clang")
        require_exec(cfg["ldlld"], "ld.lld")
        if cfg["engine"] == "qemu":
            require_exec(cfg["qemu"], "qemu-dadao")
        else:
            require_exec(cfg["gem5"], "gem5.opt")
            require_file(cfg["gem5_config"], "gem5 SE configuration")
        require_file(os.path.join(musl, "lib", "crt1.o"), "musl crt1.o")
        require_file(os.path.join(musl, "lib", "libc.a"), "musl libc.a")
        require_file(os.path.join(musl, "lib", "libc.so"), "musl libc.so")
        for d in MUSL_USER_INCLUDE_DIRS:
            if not os.path.isdir(os.path.join(musl, d)):
                raise SetupError(f"musl include dir not found: {musl}/{d}")
        # TESTCASES-080t test glue (declared per case, applied to the run copy
        # / link line only): missing glue is a setup error, never a silent
        # fallback to musl's own PRNG or to the unconverted input.
        for name in sorted({row["source"] for row in CASE_PRNG_GLUE.values()}
                           | {row["source"] for row in CASE_STDIO_GLUE.values()}):
            require_file(os.path.join(GLUE_DIR, name), "test glue source")
        require_file(os.path.join(GLUE_DIR, "le32_to_be32.py"),
                     "test glue input script")
        for entry in sorted(CASE_SOURCE_PATCHES.values(),
                            key=lambda row: row["patch"]):
            require_file(os.path.join(GLUE_DIR, entry["patch"]),
                         "test glue source patch")
        # compiler-rt builtins: the same archive clang's driver would add
        # (INFRA-088t's installed toolchain), queried rather than guessed.
        b_rc, b_out, b_err, b_timed = run_bytes(
            [cfg["clang"], "-target", TARGET, "-print-libgcc-file-name"],
            timeout=60)
        builtins = b_out.decode("utf-8", "replace").strip()
        if b_rc != 0 or b_timed or not builtins:
            raise SetupError(
                "clang -print-libgcc-file-name failed: "
                + b_err.decode("utf-8", "replace").strip()[:300])
        require_file(builtins, "compiler-rt builtins archive")
        cfg["builtins"] = builtins

        #refuse on an active writer, then hash what we read at both ends.
        guard = writer_guard.start_guard(
            args, [cfg["clang"], cfg["ldlld"],
                   cfg["qemu"] if cfg["engine"] == "qemu" else cfg["gem5"],
                   os.path.join(musl, "lib", "libc.a"),
                   os.path.join(musl, "lib", "libc.so")],
            label="run_llvm_ts_user")
        if not os.path.isdir(suite_root):
            raise SetupError(f"llvm-test-suite source not found: {suite_root} "
                             "(run 'make fetch' first)")
        cases, excluded, census = discover(suite_root)
        if not cases:
            raise SetupError(f"no scope-A cases discovered under {suite_root}")
        prepare_cases(cases, suite_root)
        if args.inject_wrong_oracle:
            rx = re.compile(args.inject_wrong_oracle)
            hit = 0
            for case in cases:
                if not rx.search(case.cid):
                    continue
                hit += 1
                if case.oracle_kind == "md5":
                    case.expected_hash = "0" * 32
                elif case.oracle_kind in ("stdout", "raw"):
                    # Corrupt the per-channel reference, not the upstream
                    # document: the comparison must FAIL on the channels.
                    case.ref_stdout_bytes = case.ref_stdout_bytes + b"\x00injected"
                    case.ref_stderr_bytes = case.ref_stderr_bytes + b"\x00injected"
                elif case.oracle_kind == "none":
                    # exit-only expectation: make the expected exit unreachable
                    # (a one-shot program cannot return 77 by accident here).
                    case.expected_exit = 77
                    case.notes.append("INJECTED wrong expectation (evidence "
                                      "run): expected exit 77")
            if not hit:
                sys.stderr.write("ERROR: --inject-wrong-oracle matched no "
                                 "case\n")
                return 2
            sys.stderr.write(f"INJECTED wrong oracle into {hit} case(s)\n")
        cfg["census_ok"] = census["a_census_ok"]
        args.expected_a_units = len(cases)
        os.makedirs(work_dir, exist_ok=True)
        cfg["fpcmp"], cfg["fpcmp_note"] = build_fpcmp(suite_root, work_dir)
    except SetupError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 2

    selected = cases
    if args.only:
        patterns = [re.compile(p) for p in args.only]
        for pattern in patterns:
            if not any(pattern.search(c.cid) for c in cases):
                hit_excluded = [cid for cid in STRUCTURAL_EXCLUSIONS
                                if pattern.search(cid)]
                if hit_excluded:
                    sys.stderr.write(
                        f"ERROR: --only {pattern.pattern!r} matches declared "
                        f"exclusion(s) {hit_excluded}; excluded cases are not "
                        f"executed (see STRUCTURAL_EXCLUSIONS)\n")
                else:
                    sys.stderr.write(f"ERROR: --only {pattern.pattern!r} "
                                     f"matches no scope-A case\n")
                return 2
        selected = [c for c in cases
                    if any(p.search(c.cid) for p in patterns)]
        if not selected:
            sys.stderr.write(f"ERROR: no case matches --only {args.only}\n")
            return 2
    if args.limit is not None:
        selected = selected[:args.limit]
        if not selected:
            sys.stderr.write("ERROR: --limit selected no case\n")
            return 2

    if args.list:
        print(f"scope A: {census['a_units']} cases executed + "
              f"{len(excluded)} excluded = {census['a_discovered']} "
              f"discovered (SingleSource/Benchmarks "
              f"{census['a_audit']['a_single_units']}, "
              + ", ".join(f"{t} {n}" for t, n
                          in census["a_audit"]["a_multi_units"].items())
              + ")")
        for eid, reason in excluded:
            print(f"EXCLUDED {eid}: {reason}")
        print(f"scope B (NOT run): {census['b_units']} units: "
              + ", ".join(f"{t} {v['units']}" for t, v in census["b"].items()))
        print(f"scope C: External .c {census['c']['External']['c_files']}, "
              f"non-C suffixes {census['c']['non-c-suffixes']['counts']}, "
              f"MicroBenchmarks .c "
              f"{census['c']['MicroBenchmarks']['c_files']} (with main "
              f"{census['c']['MicroBenchmarks']['units_with_main']})")
        print(f"census_ok={census['a_census_ok']}")
        for case in selected:
            oracle = case.oracle_path or "exit-only"
            stdin = f" < {case.stdin_name}" if case.stdin_name else ""
            print(f"{case.cid}\tTUs={len(case.sources)}"
                  f"\toracle={case.oracle_kind}:{oracle}"
                  f"\trun={' '.join(case.run_argv) or '-'}{stdin}"
                  f"\tcflags={' '.join(case.cmake.cflags) or '-'}")
        return 0

    modes = ["static", "dynamic"] if args.link_mode == "both" else \
        [args.link_mode]
    cfg["both_rounds"] = len(modes) > 1
    rounds = []
    overall_ok = True
    for mode in modes:
        cfg["mode"] = mode
        cfg["libc"] = os.path.join(musl, "lib",
                                   "libc.a" if mode == "static"
                                   else "libc.so")
        cfg["crt1"] = os.path.join(musl, "lib", "crt1.o")
        # m20-testcases-069: the SE guest root carries DADAO /bin tools in
        # both link modes -- the corpus execve()s /bin/sh and /bin/echo, and
        # gem5 SE cannot load the host's x86 binaries those names resolve to.
        guest_root = os.path.join(work_dir, mode, "root")
        os.makedirs(guest_root, exist_ok=True)
        try:
            gem5_se_engine.provision_guest_bin(
                guest_root, clang=cfg["clang"], ldlld=cfg["ldlld"],
                musl_root=cfg["musl_root"])
        except RuntimeError as exc:
            sys.stderr.write(f"ERROR: {exc}\n")
            return 2
        if mode == "dynamic":
            os.makedirs(os.path.join(guest_root, "lib"), exist_ok=True)
            shutil.copyfile(cfg["libc"],
                            os.path.join(guest_root, "lib",
                                         "ld-musl-dadao.so.1"))
        cfg["guest_root"] = guest_root
        # INFRA-093t: each round (and therefore each mode) owns its directory;
        # the timestamp is taken before the round starts.
        round_started = _run_artifacts.iso_utc()
        run_dir = _run_artifacts.create_run_dir(
            work_dir, "llvm-ts-user", mode)
        lines = []
        results, counts, audit = run_round(
            selected, cfg, work_dir, args.jobs, args, excluded,
            progress=lambda msg: print(msg, flush=True))
        ok = emit_round(cfg, selected, results, counts, audit, census,
                        args, excluded, lines)
        json_out, report_out, record = write_artifacts(
            cfg, selected, results, counts, audit, census, args, excluded)
        lines.append(f"  artifacts: {json_out} , {report_out}")
        lines.append(f"  run dir: {run_dir} (run.json/run.log/meta.json)")
        report_text = "\n".join(lines) + "\n"
        for r in results:
            report_text += (
                f"{r.cid} {r.klass} exit={r.exit} "
                f"oracle={r.oracle_kind} base={r.min_pt_load} "
                f"run_seconds={r.run_seconds:.2f} "
                f"run_timeout={r.run_timeout} "
                f"reason={r.reason}\n")
            report_text += "  first_error: " + (r.first_error or "-") + "\n"
            if r.known_fail_basis:
                report_text += ("  known_fail_basis: "
                                + r.known_fail_basis + "\n")
                report_text += ("  known_fail_evidence: "
                                + r.known_fail_evidence + "\n")
            if r.tls_hits:
                report_text += "  tls_hits: " + ", ".join(r.tls_hits) + "\n"
            for note in r.notes:
                report_text += "  note: " + note + "\n"
            for cc in r.compile_cmds:
                report_text += "  compile: " + " ".join(cc) + "\n"
            report_text += "  link: " + " ".join(r.link_cmd) + "\n"
            report_text += "  run: " + " ".join(r.run_cmd) + "\n"
            report_text += (f"  stdout: {r.stdout_size} B sha256="
                            f"{r.stdout_sha256}\n")
            report_text += (f"  stderr: {r.stderr_size} B sha256="
                            f"{r.stderr_sha256}\n")
            if r.split_note:
                report_text += "  " + r.split_note + "\n"
        meta = _run_artifacts.build_meta(
            sys.argv, "llvm-ts-user", mode, run_dir, round_started,
            _run_artifacts.toolchain_summary(
                cfg["clang"], cfg["ldlld"], cfg["qemu"], cfg["libc"], musl))
        _run_artifacts.write_run_dir(run_dir, record, report_text, meta,
                                     json_out, report_out)
        overall_ok = overall_ok and ok
        rounds.append(dict(mode=mode, counts=counts, ok=ok,
                           json=json_out, report=report_out, run=run_dir))

    guard_ok = writer_guard.finish_guard(guard)
    if len(rounds) > 1:
        print("\nllvm-ts-user: both rounds finished (static first):")
        for item in rounds:
            c = item["counts"]
            print(f"  {item['mode']}: total={c['total']} pass={c['pass']} "
                  f"fail={c['fail']} known-fail={c['known-fail']} "
                  f"blocked={c['blocked']} excluded={c['excluded']} "
                  f"rc={'0' if item['ok'] else '1'}")
    return 0 if (overall_ok and guard_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
