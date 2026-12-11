#!/usr/bin/env python3
"""libc-test user-mode suite runner (TESTCASES-047t; static round first).

Drives the manifest-locked ``libc-test`` corpus (``TESTCASES-044t``) through the
**user-mode** (``qemu-dadao``) flow, one link mode per invocation
(``--link-mode static|dynamic``, no default: the two rounds are separate runs by
design, static first).

Enumeration (live, never hard-coded)
------------------------------------
A *case* is a translation unit that upstream itself builds into an executable:

* upstream's Makefile builds exactly ``$(wildcard src/*/*.c)`` (one level under
  ``src/``), so a recursive glob is **not** the corpus view;
* a case must carry ``main`` (the DSO helpers declared by ``*.mk`` and the
  compile-only ``src/api/*.c`` conformance units have none);
* ``src/common/`` is the suite's own harness (``test.h``, ``t_printf``,
  ``t_memfill`` ...), not a case.

``src/api/`` is the one exception, mirroring upstream: all ``src/api/*.c`` are
compiled and linked into the single ``api/main`` executable
(``$(B)/api/main.exe: $(api.OBJS)`` in upstream's Makefile), because those TUs
are declaration-conformance checks with no ``main`` of their own.

``src/math/gen/`` (depth 3, 26 ``.c`` with ``main``/templates) is upstream's
*test generator* ("tools for generating testcases", needs mpfr; the templates
contain ``___`` placeholders) and is not built by upstream either.  It is
collected as a structural exclusion with its reason and live count, never
silently dropped.

Pipeline per case::

    clang --target=dadao-unknown-elf -nostdinc <musl headers> -I src/common \
          -std=c99 -D_POSIX_C_SOURCE=200809L -fno-builtin -frounding-math \
          <dynamic round only: -fPIC> \
          -c <case>.c  -> <case>.o

    # static line: P1 musl products, lld DEFAULT base (never -T tests_freestanding_tiny.lds)
    # compiler-rt builtins are grouped with libc.a (they reference each other):
    ld.lld -o <case>.elf <musl>/lib/crt1.o <case>.o <libtest.a> \
           --start-group <musl>/lib/libc.a <builtins archive> --end-group
    qemu-dadao <case>.elf

    # dynamic line: P2 musl products (same driver, next round); the builtins
    # archive is appended for the same reason as the static line (binary128
    # TF libcalls; libc.so hides its own compiler-rt members)
    ld.lld -o <case>.elf <musl>/lib/crt1.o <case>.o <libtest.a> <musl>/lib/libc.so \
           <builtins archive> -dynamic-linker /lib/ld-musl-dadao.so.1
    qemu-dadao -L <guest-root> <case>.elf

``-fPIC`` is a **dynamic-round compile flag only** (TESTCASES-049t /
candidate (2)): a user TU that takes the *address* of a libc.so data object
(``environ``, ``signgam``, ``stdin``/``stdout``) otherwise needs an
``R_DADAO_COPY`` copy relocation, which lld refuses by design (contract-dynlink).  The image stays a non-PIE ``ET_EXEC`` (no ``-pie``);
the flag only changes how the data address is formed.  The static round is
**not** touched, so its command line stays byte-identical; each case's compile
command line is recorded in the JSON/report so the split is auditable per case
(``compile_cmd``).

Base address: the link line carries **no** ``-T``/linker script, so
lld's default base is used; ``tests/ee-tiny/tests_freestanding_tiny.lds`` (``RAM ORIGIN =
the old high RAM base``) cannot be loaded by ``qemu-user`` on this 47-bit host VA.
Every image's minimum ``PT_LOAD`` is read back from the file and an image at
the scripted base is rejected.

Static link modality: <musl>/lib/libc.a`` is named explicitly. ``-L
<musl>/lib -lc`` would pick ``libc.so`` from the same directory (no
``PT_INTERP``, ``PT_DYNAMIC`` present) and ``qemu-user`` then segfaults --
same finding as TESTCASES-046t / QEMU-062t.

TESTCASES-050t item 3: the static line also carries the compiler-rt builtins
archive that clang's own driver would use (``clang -target
dadao-unknown-elf -print-libgcc-file-name``, installed by INFRA-088t), inside
the same ``--start-group`` as ``libc.a``: ``functional/tgmath`` emits
``__muldc3``/``__divdc3`` complex-arithmetic helpers that neither musl nor the
program provides.  Both link lines carry that archive: with ``long double`` =
binary128 user TUs and the ``src/common/mtest.c`` harness emit TF
libcalls, and ``libc.so`` hides its own compiler-rt members
(``--exclude-libs=ALL``, upstream musl policy), so the archive must appear on
the dynamic line as well.

Independent oracle (AGENTS.md "Independent oracle")
--------------------------------------------------
The expectation is **never** derived from LLVM, QEMU or anything in this repo:

* a libc-test case reports through its own harness: ``t_error`` (src/common/
  print.c) sets ``t_status`` and ``main`` returns it, so *guest exit status 0*
  means the case's own checks passed.  The expected value is the constant ``0``
  fixed by the corpus source;
* the corpus is manifest-locked (component ``libc-test``); its v5 patch set
  lives with the suite at ``toolchain/tests/tset/libc-test/``;
* ``src/musl/pleval.c`` checks musl's own plural evaluator against values
  computed by the compiler from the same rule (``_w = e``) -- independent of
  this repository's toolchain beyond plain C semantics;
* the math cases compare against vectors baked into the corpus (``mtest``),
  not against anything we generate.

Classification (counted live, never hard-coded)
-----------------------------------------------
* ``pass``        built + ran + guest exit 0 (the case's own ``t_status``).
* ``fail``        built + ran, guest exit != 0 and no declared gap signature
                  explains it: a real defect.  A guest killed by a signal is a
                  ``fail`` too (the program died); the signal number is kept.
                  The SE ``128+signo`` status overlaps the machine-fault
                  encoding, so the simulator log is checked before a fault
                  name is attached (``guest_signal_death``).
* ``known-fail``  the failure is explained by a row of the **per-case basis
                  table** (``KNOWN_FAIL_BASES``), with that row's evidence
                  recomputed live:  (``__thread``: clang
 ``thread-local storage is not supported for the current
 target`` / backend ``GlobalTLSAddress``);
                  (musl's ``%s`` is parse-only -- ``src/time/strptime.c`` --
                  while the corpus asserts glibc's fill-``tm`` behaviour at
                  ``src/functional/strptime.c:112``).  A failure without a
                  registered basis stays a ``fail``; nothing else may be
                  relabelled.  The audit prints each row's basis and
                  rejects an unattributed ``known-fail`` and any unclassified
                  ``fail``.
* ``excluded``    declared up front, structural, with a per-entry reason and a
                  live count: upstream's test *generator* tree
                  (``src/math/gen/**``), the ``dlopen`` cases (a ``-static``
                  image carries no dynamic loader, so the static round cannot
                  run them; the dynamic round builds their per-case DSO
                  helpers -- ``HELPER_DSOS`` -- and runs them as ordinary
                  cases), and an ``src/api`` conformance TU
                  that names an identifier the locked musl does not provide.
* ``blocked``     a build/run gap prevents the case from reaching its own
                  verdict: compile/link failure, missing symbol, unloadable
                  image, host-signal kill of qemu, timeout, or a declared
                  **library capability gap** (``GAP_SIGNATURES``).  The
                  pre-INFRA-095t blanket rule "thread-dependent case => no
                  ``__clone`` => blocked" is gone: thread cases are
                  judged on their actual result, and the ``__clone`` signature
                  survives only as a precise regression check.
                  ``blocked > 0 => rc = 1`` (gate rule: incomplete
                  coverage must not look green).

Exit status: 0 = no ``fail`` and no ``blocked``; 1 = otherwise; 2 = setup error
(missing tool / source / library product / zero cases).

Structural closure (AGENTS.md「验证脚本反例门控」): the driver enumerates live, requires the
executed set to equal the discovered set minus the declared exclusions, and
prints both numbers.  A silently skipped case makes the run fail.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time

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
import suite_build_cache  # noqa: E402  (m20-infra-050: shared harness cache)

TOOLCHAIN_BIN = str(_paths.host_toolchain_bin())

DEFAULT_CLANG = os.path.join(TOOLCHAIN_BIN, "clang")
DEFAULT_LDLD = os.path.join(TOOLCHAIN_BIN, "ld.lld")
DEFAULT_QEMU = os.path.join(TOOLCHAIN_BIN, "qemu-dadao")
DEFAULT_SRC = ".work/source/libc-test"
DEFAULT_MUSL = ".work/source/musl"
DEFAULT_WORK_DIR = str(_paths.test_artifacts_dir() / "libc-test-user")
DEFAULT_TIMEOUT = 60
DEFAULT_GEM5_TIMEOUT = 120
DYNAMIC_LINKER = "/lib/ld-musl-dadao.so.1"

# qemu-user guest address-space reservation (TESTCASES-068t).
# Without ``-R`` qemu-user places guest memory into the *host* address space,
# so a case that fills its own VA -- ``setenv-oom`` / ``pthread_create-oom``
# call setrlimit(RLIMIT_AS) and then allocate until ENOMEM -- exhausts the host,
# qemu's own ``g_malloc`` fails and the process dies on a host SIGTRAP before
# the case reaches a verdict.  ``-R 4G`` reserves 4 GiB of guest VA, so guest
# exhaustion stays inside the reservation and the case reports its own t_status
# (limit shape measured by QEMU-075t, both link modes).
DEFAULT_RESERVED_VA = "4G"
RESERVED_VA_NONE = "none"
RESERVED_VA_RE = re.compile(r"^[1-9][0-9]*[KMGTP]?$", re.IGNORECASE)

# Public include set for *user* translation units -- the header view a program
# sees, not musl's own build view.  musl's internal headers must stay off this
# path: src/include/errno.h maps ``errno`` to the hidden ``___errno_location``
# (src/include/errno.h:9-12), which libc.a defines but libc.so keeps LOCAL
# HIDDEN (readelf -sW libc.so: ``___errno_location`` = LOCAL/HIDDEN, only
# ``__errno_location`` is exported).  A user TU compiled with the internal
# headers therefore links statically but fails dynamically with
# ``undefined hidden symbol: ___errno_location`` -- a driver-side include bug,
# not a target gap (verified: ipc_msg with this set links and exits 0).
MUSL_USER_INCLUDE_DIRS = ("arch/dadao", "arch/generic", "obj/include",
                          "include")

# Upstream config.mak.def minus the glibc-only block and the -Werror family
# (the task's stated口径: warnings are not build errors here).
#
# `-g` is dropped (it is in upstream's CFLAGS): the DADAO integrated assembler
# rejects the 4-byte relocations DWARF emits ("relocatable operand in a
# 1/2/4-byte data field ... use '.dd.o64'"), for *every* TU, independent of the
# test source.  Debug info is irrelevant to running the corpus; this is a
# toolchain gap, recorded in the task's findings, not a test failure.
BASE_CFLAGS = ("-std=c99", "-D_POSIX_C_SOURCE=200809L",
               "-Wall", "-Wno-unused-function", "-Wno-missing-braces",
               "-Wno-unused", "-Wno-overflow", "-Wno-unknown-pragmas",
               "-fno-builtin", "-frounding-math")

# src/api conformance units are compiled by upstream with -D_XOPEN_SOURCE=700.
API_CFLAGS = ("-D_XOPEN_SOURCE=700",)

# Per-case flags taken from upstream's <case>.mk files (the only two entries
# that matter for the enumerated set).  src/musl/pleval.mk: "$(N).CFLAGS := -w"
# with the comment "with gcc -Wno-parentheses -Wno-bool-compare is needed" --
# clang 23 classifies the chained comparison in that test as an *error*
# (-Wparentheses), which -w alone cannot demote, so -Wno-error=parentheses is
# the clang spelling of upstream's intent.
PER_CASE_CFLAGS = {
    "musl/pleval.c": ("-w", "-Wno-error=parentheses"),
}

# Dynamic round only (TESTCASES-049t, candidate (2)): the user TU is
# compiled position-independent.  Without it a data reference such as
# ``environ`` (functional/env), ``signgam`` (math/lgamma*) or ``stdin``/
# ``stdout`` (regression/fflush-exit, fgetwc-buffering, rewind-clear-error,
# setvbuf-unget) needs an R_DADAO_COPY copy relocation, which lld refuses by
# design (contract-dynlink) -- the case then never
# reaches its own verdict.  With -fPIC the data address is formed through the
# GOT and the same executable links as a plain non-PIE ET_EXEC (no -pie).
# The static round keeps its exact previous command line (this tuple is only
# appended when cfg["mode"] == "dynamic").
DYNAMIC_USER_CFLAGS = ("-fPIC",)

# The expected guest exit status for a passing case: libc-test's main returns
# t_status (0 = no t_error call).  Injected (wrong) by the evidence script.
EXPECTED_GUEST_EXIT = 0

# ---------------------------------------------------------------------------
# known-fail admission: a per-case evidence table (INFRA-087t).
#
# The rule stays "no unattributed known-fail" ; it is no longer
# hard-bound to a single issue.  Each admitted cause names the evidence that
# must hold for the specific case, and the audit recomputes it per row:
#
#compile-time ``__thread`` gap: a live TLS source scan must hit the
#            case *and* clang's first diagnostic must be the TLS one.
#musl semantics: ``%s`` is parse-only (musl 1.2.6
#            ``src/time/strptime.c``; the DADAO patch series does not touch
#            that file) while libc-test asserts glibc's fill-``tm`` behaviour
#            (``src/functional/strptime.c:112``, under the corpus' own
#            ``/* Glibc */`` heading).  Evidence: the musl parse-only comment,
#            the corpus call site, and the case's own ``%s`` diagnostic.
#corpus alignment: ``regression/flockfile-list`` interposes malloc
#            as a byte-granular bump allocator, so an 8-byte store can be
#            4 mod 8 and the target raises MALIGN.  qemu-user dies on host
#            SIGBUS before the verdict (blocked); gem5 SE delivers the guest
#            SIGBUS/BUS_ADRALN (m21-gem5-013), which is a *guest* signal death.
# ---------------------------------------------------------------------------
ISS246_ID = "compile-time TLS gap"
ISS246_PATTERNS = (
    "thread-local storage is not supported",
    "GlobalTLSAddress",
)

ISS251_ID = "musl %s parse-only"
ISS251_MUSL_COMMENT = (
    "Parse only. Effect on tm is unspecified",
    "and presently no effect is implemented",
)
ISS251_CALL_SITE = re.compile(
    r'checkStrptime\("683078400",\s*"%s",\s*&tm2\)')
ISS251_DIAGNOSTIC = '"%s": for "683078400"'

#``regression/flockfile-list`` dies on the alignment fault before it can
# report a verdict.  The corpus interposes malloc with a byte-granular bump
# allocator over ``static unsigned char buf[1<<20]`` (it must check that freed
# blocks are not clobbered, so it cannot reuse memory), and DADAO requires an
# 8-byte access to be 8-byte aligned: blocks land on arbitrary byte offsets, so
# an 8-byte store can be 4 mod 8 and the target raises MALIGN.  qemu-user's
# alignment check raises SIGBUS on the *host* (the case never reaches its
# verdict, ``blocked``); gem5 SE delivers the fault to the *guest* as
# SIGBUS/BUS_ADRALN (m21-gem5-013), whose default action terminates the guest
# with the Linux status 128+7 (``fail`` before this basis is applied).  Both
# engine observations, plus the corpus property, are the admitted evidence --
# never a blanket "any signal" rule.
ISS255_ID = "MALIGN SIGBUS alignment"
ISS255_CASE = "regression/flockfile-list"
ISS255_SIGNAL = "qemu killed by host signal 7"     # SIGBUS (alignment check)
ISS255_GUEST_SIGNAL = 7                            # guest SIGBUS (MALIGN action)
ISS255_GUEST_EXIT = 128 + ISS255_GUEST_SIGNAL      # Linux/QEMU status
ISS255_SOURCE_MARKERS = (
    "static unsigned char buf[1<<20];",   # the bump-allocator arena
    "void *p = buf + pos;",               # block start = raw byte offset
    "pos += n;",                          # no rounding to the access width
)
# The misalignment must be a *fault* on this target, not just bad style: the
# legality contract declares the MALIGN fault for unaligned data accesses.
ISS255_ALIGN_RULE = os.path.join(REPO_ROOT, "contracts", "legality_rules.yaml")
ISS255_ALIGN_LINE = "fault: MALIGN"

# The admitted causes, keyed by issue id: a case's ``known_fail_basis`` must be
# one of these keys and must satisfy the corresponding live evidence check.
KNOWN_FAIL_BASES = {
    ISS246_ID: "live TLS scan hit + clang thread-local-storage diagnostic",
    ISS251_ID: "musl %s parse-only comment + corpus call site + %s diagnostic",
    ISS255_ID: ("exact case + termination on the alignment fault "
                "(qemu host SIGBUS 7 / gem5 SE non-guest end / gem5 guest "
                "SIGBUS 7) + corpus byte-granular interpose malloc "
                "(8-byte store can be 4 mod 8)"),
}

# m20-testcases-072: two gem5 SE blocked rows that are *engine* gaps, not
# corpus failures.  The corpus cases pass under qemu-user; the gem5 SE syscall
# table has no implementation for the service they reach, so the guest stops
# before its own ``t_status`` verdict.  Declared here with the live evidence
# (engine + exact case + the fatal line naming the missing syscall); the gem5
# task that implements the service owns the removal of this basis.
GEM5_SE_SYSCALL_ID = "gem5 SE syscall table gap"
GEM5_SE_SYSCALL_CASES = {
    "functional/sem_open",
    "regression/sem_close-unmap",
}
GEM5_SE_SYSCALL_RE = re.compile(
    r"DADAO SE: syscall (\d+) \((\w+)\) not implemented")

# m20-testcases-072: ``api/main`` is the corpus' POSIX type-conformance
# executable.  It no longer compiles because the DADAO port deliberately
# deviates from POSIX here (m20-infra-028 D01/D02): ``ucontext_t.uc_mcontext``
# is the kernel-shaped ``struct sigcontext`` (2080 B) while ``mcontext_t``
# remains the 2048 B register image, so libc-test's ``F(mcontext_t,
# uc_mcontext)`` cannot type-check.  Not a toolchain/corpus bug and not
# fixable by a local patch: the conflict is the documented ABI.
ABI_UCONTEXT_ID = "ucontext.uc_mcontext ABI deviation (m20-infra-028)"
ABI_UCONTEXT_CASE = "api/main"
ABI_UCONTEXT_DIAGNOSTIC = "incompatible pointer types initializing 'mcontext_t *'"
ABI_UCONTEXT_HEADER = os.path.join("arch", "dadao", "bits", "signal.h")
ABI_UCONTEXT_DECL = "struct sigcontext uc_mcontext;"

# Live scan basis for the known-fail table (the task's rule 1: scan every
# enumerable case's sources for TLS declarations, print the hit list and the
# count).  A case's *extra* upstream-declared TUs are part of its sources, so
# `functional/tls_align` is hit through `tls_align_dso.c` -- exactly the TU
# that fails to compile.
TLS_RE = re.compile(r"__thread|_Thread_local|\bthread_local\b")

# Declared library capability gaps: a run-time failure whose first reported
# error line matches one of these is a *gap in the platform*, reported as
# `blocked` with the pointer below -- never as `pass`, never as `known-fail`.
# These are precise signatures on purpose: there is no blanket
# "this case uses threads" demotion any more -- that belonged to the
# pre-INFRA-095t single-thread port and hid the real root cause of every
# failing thread case once `__clone` existed.
GAP_SIGNATURES = (
    # Regression check for the pre-INFRA-095t state: should the arch __clone
    # ever disappear (generic src/thread/clone.c traps), pthread_create
    # translates the failure to EAGAIN and the case cannot reach a verdict.
    (re.compile(r"pthread_create\(.*failed: Resource temporarily unavailable"),
     "pthread_create -> EAGAIN: musl port has no __clone "
     "(src/thread/clone.c; src/thread/dadao/clone.s missing; INFRA-082t "
     "single-thread boundary; regression check after INFRA-095t)"),
    (re.compile(r"thrd_create\(.*failed: Resource temporarily unavailable"),
     "thrd_create -> EAGAIN: musl port has no __clone "
     "(INFRA-082t boundary; regression check after INFRA-095t)"),
    (re.compile(r"posix_spawnp?\(.*(?:failed, got 38|errno = 38)"),
     "posix_spawn -> ENOSYS: musl's posix_spawn calls __clone() "
     "(src/process/posix_spawn.c:198), which the port answers -ENOSYS "
     "(src/thread/clone.c; INFRA-082t boundary; regression check)"),
    (re.compile(r"popen\(.*failed \(errno = 38\)"),
     "popen -> ENOSYS: musl's popen uses posix_spawn -> __clone(), answered "
     "-ENOSYS by the port (src/thread/clone.c; INFRA-082t; regression check)"),
)

# Root-cause notes for non-pass cases (documentation only -- they never change
# the class).  Every entry was established from the corpus/libc/qemu/toolchain
# sources during the run, and is quoted in the task's report.
CASE_NOTES = {
    "functional/ipc_msg":
        "root cause: musl port __dadao_argmask (arch/dadao/syscall_arch.h:63) "
        "lists only read/write/readv/writev/brk/munmap/mmap/set_tid_address/"
        "set_robust_list/futex/getrandom/ioctl; msgctl/msgsnd/msgrcv get "
        "mask 0, so their pointer arguments are placed in the RD bank.",
    "functional/ipc_sem":
        "root cause (NOT the argmask table): the 8-byte `union semun` is a *variadic* "
        "which closed): the 8-byte `union semun` is a *variadic* "
        "and keeps that split for varargs), but clang's DADAO ABI inherited "
        "DefaultABIInfo::EmitVAArg, whose non-virtual classifyArgumentType "
        "calls every aggregate indirect -- so the callee dereferenced the "
        "save-area slot instead of reading it (arg.buf read as garbage => "
        "EFAULT).",
    "functional/ipc_shm":
        "root cause (NOT the argmask table): "
        "shmat() is `return (void *)syscall(...)`, so the tail-jump to "
        "__syscall_ret forwarded that call's i64 result in rd8 while the "
        "caller of shmat() reads a *pointer* from rb8 (contract-abi) -- "
        "`p` was a stale stack/image address => shmdt EINVAL.  A tail call is "
        "now demoted to call+ret when the callee's return locations differ "
        "from the function's own.",
    "functional/socket":
        "root cause: same __dadao_argmask gap -- sendto(206)/recvfrom(207) "
        "carry the sockaddr pointer in argument 4/5, unlisted => EINVAL/"
        "EFAULT (a native reproducer shows bind+getsockname work, sendto "
        "fails under qemu with the same arguments).",
    "functional/strptime":
        "known-fail basis (musl semantics, not a port defect): musl "
        "src/time/strptime.c:133-139 treats `%s` as parse-only -- \"Parse "
        "only. Effect on tm is unspecified and presently no effect is "
        "implemented.\" (upstream 1.2.6 verbatim; the DADAO patch series does "
        "not touch that file) -- while the corpus asserts glibc's fill-tm "
        "behaviour at src/functional/strptime.c:112 (under its own "
        "/* Glibc */ heading).  musl is kept as upstream; the corpus is "
        "read-only (patchless).",
    "functional/tgmath":
        "root cause (TESTCASES-047t static round, fixed by TESTCASES-050t): "
        "the static link line carried no compiler-rt builtins, so __muldc3 "
        "(complex multiply helper) was undefined.  The static line now links "
        "``clang -print-libgcc-file-name``'s archive inside the same "
        "--start-group as libc.a; the dynamic round always resolved it from "
        "libc.so.",
    "regression/mbsrtowcs-overflow":
        "root cause: musl's DADAO port declares 'typedef int wchar_t' "
        "(arch/dadao/bits/alltypes.h.in:29) while clang's target reports "
        "__WCHAR_TYPE__ = unsigned int; 'wchar_t ws[] = L\"XXXXX\"' is then "
        "an array-initializer type mismatch (the same signed/unsigned "
        "disagreement also makes wcscmp/wcsncmp prototypes clash).",
    "regression/flockfile-list":
        "known-fail basis (corpus, not a port defect): the case "
        "interposes malloc with a byte-granular bump allocator over `static "
        "unsigned char buf[1<<20]` (src/regression/flockfile-list.c:15,31,34), "
        "so an 8-byte block can land 4 mod 8; DADAO requires natural alignment "
        "for an 8-byte access (contracts/legality_rules.yaml MALIGN).  "
        "qemu-user's alignment check dies on host SIGBUS before the verdict; "
        "gem5 SE delivers the fault to the guest as SIGBUS 7 (m21-gem5-013), "
        "which terminates it before the case's own t_status.",
    "regression/setenv-oom":
        "root cause: the case sets "
        "RLIMIT_AS and then fills its address space; without `-R` that reached "
        "the host allocator (qemu's g_malloc failed -> QEMU internal SIGTRAP). "
        "The driver's default `-R 4G` caps guest VA at 4 GiB, so the case "
        "reaches its own verdict.",
}

# Notes that only hold in one link mode (documentation only).
MODE_CASE_NOTES = {}

# `musl/pleval` is excluded from the dynamic round up front (see discover):
# upstream src/musl/pleval.mk forbids the dynamic link test because __pleval
# is a hidden musl internal symbol.  The static round still runs it.

# Declared structural exclusions inside the discovered set (per entry reason).
# Everything is counted live; an entry that no longer reproduces is reported as
# such (never assumed).
STRUCTURAL_EXCLUSIONS = {
    "functional/dlopen.c":
        "static musl image has no dynamic loader: the case dlopen()s a sibling "
        "DSO, which a ``-static`` image cannot resolve; the dynamic round "
        "builds dlopen_dso.so (HELPER_DSOS) and runs it as an ordinary case.",
    "functional/tls_align_dlopen.c":
        "dlopen-based TLS case: it dlopen()s tls_align_dso.so and dlsyms its "
        "TLS variables.  A ``-static`` image has no dynamic loader, so the "
        "case cannot reach a verdict there; the dynamic round builds the DSO "
        "helper and runs it.",
    "functional/tls_init_dlopen.c":
        "dlopen-based TLS case (dlopen of tls_init_dso.so + dlsym).  A "
        "``-static`` image has no dynamic loader; the dynamic round builds the "
        "DSO helper and runs it.",
    "regression/tls_get_new-dtv.c":
        "dlopen-based dynamic-TLS regression test; a ``-static`` image has no "
        "dynamic loader.  The dynamic round builds its DSO helper and runs it.",
}

# Dynamic-round reasons for the same four entries (empty since LLVM-117t): the
# entries above are *ordinary* dynamic-round cases now.  LLVM-117t landed the
# dynamic TLS support they need (global-dynamic __tls_get_addr calls + the
# R_DADAO_TLS_DTPMOD/DTPREL slots) and the driver builds their per-case DSO
# helpers (HELPER_DSOS).  The table is kept (empty) as the documented place for
# future scope boundaries: every entry must come with a real .mk/contract
# basis, never a workaround.
DYNAMIC_EXCLUSION_REASONS = {}

# Extra translation units linked into a case, exactly as upstream's per-case
# .mk files declare them.  src/functional/tls_align.mk:
#   $(N)-static.LDLIBS := $(B)/$(D)/tls_align_dso.o
# (the DSO is built as a shared object for the dynamic binary and as a plain
# object for the -static one).  Without it the case cannot link: the test
# references the DSO's `t` symbol.
EXTRA_CASE_SOURCES = {
    "functional/tls_align": ["functional/tls_align_dso.c"],
}

# Per-case DSO helpers, exactly as upstream's <case>.mk declares them
# (LLVM-117t).  Only the dynamic round builds them: the static round has no
# dynamic loader, so every case in this table stays structurally excluded there
# (STRUCTURAL_EXCLUSIONS) and the TU is linked as a plain object instead where
# upstream does that (`functional/tls_align` -> EXTRA_CASE_SOURCES above).
#   functional/dlopen.c          -> dlopen_dso.so          (.mk: $(N).err dep)
#   functional/tls_align.c       -> tls_align_dso.so       (.mk: $(N).LDLIBS)
#   functional/tls_align_dlopen.c-> tls_align_dso.so       (.mk: $(N).err dep)
#   functional/tls_init_dlopen.c -> tls_init_dso.so        (.mk: $(N).err dep)
#   regression/tls_get_new-dtv.c -> tls_get_new-dtv_dso.so (.mk: $(N).err dep)
# Each entry is (source TU relative to <corpus>/src, shared-object name).
HELPER_DSOS = {
    "functional/dlopen": [("functional/dlopen_dso.c", "dlopen_dso.so")],
    "functional/tls_align": [("functional/tls_align_dso.c",
                              "tls_align_dso.so")],
    "functional/tls_align_dlopen": [("functional/tls_align_dso.c",
                                     "tls_align_dso.so")],
    "functional/tls_init_dlopen": [("functional/tls_init_dso.c",
                                    "tls_init_dso.so")],
    "regression/tls_get_new-dtv": [("regression/tls_get_new-dtv_dso.c",
                                    "tls_get_new-dtv_dso.so")],
}

# Dynamic-round helpers that are *linked* into the executable (DT_NEEDED)
# rather than dlopen'ed: upstream's tls_align.mk puts the DSO on the link line
# (`$(N).LDLIBS := $(B)/$(D)/tls_align_dso.so`), so the loader maps it at
# startup and its TLS lands in the static TLS block.
DYNAMIC_LINK_DSOS = {"functional/tls_align": "tls_align_dso.so"}

# Link flags the DSO mechanism needs, taken from the .mk files:
#   functional/dlopen.mk:         $(N).LDFLAGS := -rdynamic
#     -- the case dlsyms "main" from the reopened main program, which needs the
#     executable's dynamic symbol table;
#   regression/tls_get_new-dtv.mk: $(N).LDFLAGS := -Wl,-rpath='$ORIGIN'
#     -- the DSO is dlopen'ed by its bare name from the executable's directory;
#   functional/tls_align (dynamic) needs the same so the linked DSO is found.
# `$ORIGIN` is passed literally (subprocess does not expand it).
DYNAMIC_CASE_LDFLAGS = {
    "functional/dlopen": ("--export-dynamic",),
    "functional/tls_align": ("-rpath=$ORIGIN",),
    "regression/tls_get_new-dtv": ("-rpath=$ORIGIN",),
}

# dlopen paths that are spelled relative to the *source* tree by the case
# itself (`dlopen("src/functional/tls_align_dso.so", ...)`).  The case is run
# with its output directory as CWD, so the helper is placed under that same
# subdirectory.
DSO_SOURCE_RELATIVE_DIR = "src/functional"

# src/api TUs that the locked musl cannot compile: excluded per TU only if the
# declared signature really appears in the compiler output (otherwise reported
# as a mismatch, so the declaration cannot rot into a silent skip).
API_TU_GAPS = {
    "api/unistd.c":
        ("_PC_TIMESTAMP_RESOLUTION",
         "upstream libc-test api TU names _PC_TIMESTAMP_RESOLUTION, a "
         "POSIX.1-2024 addition absent from the locked musl 1.2.6 "
         "<unistd.h> (corpus newer than the libc); structural corpus/libc "
         "mismatch, not a target gap"),
}

# Machine-fault exits (spec/Kaiwu §7.1): monitor 0xC0-0xFF (run mode +
# cause index) and other cfx 0x80-0xBF (bit5:0 = cfxHA).
#
# Only the cfx resources SEE actually defines can be the target of an
# "other cfx" exit (spec/DADAO-12 §1: 0-5, 15, 32, 33, 61-63); 6-14,
# 16-31 and 34-60 are reserved and a reserved cfxha never names an
# exception target (`escape` to one is ILLI).  Naming the whole 0x80-0xBF
# range would claim CFX6..CFX14/CFX16..CFX31/CFX34..CFX60 faults the ISA
# cannot deliver -- and 0x8D (cfxHA 13, reserved) is also the Linux
# 128+SIGPIPE status the SE engines use for an uncaught guest signal
# (ISS-m21-008 / m21-testcases-003).  Signal deaths are recognised from
# the simulator log first (see ``guest_signal_death``), so a real CFX
# status still keeps its name.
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
#: with the Linux/QEMU status 128+signo (``se_workload.cc``
#: ``terminateWithSignal``) and names the signal in the simulator log.
#: That status overlaps the 0x80-0xFF machine-fault segment, so the raw
#: ``rc`` alone cannot tell a fault from a signal death; the log line is
#: the in-band evidence used to disambiguate.
GUEST_SIGNAL_RE = re.compile(
    r"DADAO SE: signal (\d+) terminates the guest \(default action\)")

# The scripted base of tests/ee-tiny/tests_freestanding_tiny.lds.
SCRIPTED_BASE = 0xFC0000000000

PT_LOAD = 1
PT_INTERP = 3

MAIN_RE = re.compile(r"\bmain\s*\(")
THREAD_RE = re.compile(r"\b(pthread_create|thrd_create)\s*\(")


class SetupError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def abspath(path: str) -> str:
    return path if os.path.isabs(path) else os.path.join(REPO_ROOT, path)


def run(cmd, timeout=None, stdin_data=None, cwd=None):
    """Run cmd; return (rc, stdout, stderr, timed_out). rc is None on timeout.

    ``cwd`` is used for the per-case run of a case with DSO helpers: the cases
    dlopen their sibling objects by a path relative to the working directory
    (upstream runs them from the build tree), so the executable's own output
    directory is the working directory for those.
    """
    try:
        proc = proc_reap.run_tracked(cmd, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, timeout=timeout,
                                     input=stdin_data, cwd=cwd)
        return (proc.returncode,
                proc.stdout.decode("utf-8", errors="replace"),
                proc.stderr.decode("utf-8", errors="replace"), False)
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or b"").decode("utf-8", errors="replace")
        err = (exc.stderr or b"").decode("utf-8", errors="replace")
        return None, out, err, True


def require_file(path: str, what: str) -> None:
    if not os.path.isfile(path):
        raise SetupError(f"{what} not found: {path}")


def require_exec(path: str, what: str) -> None:
    if not (os.path.isfile(path) and os.access(path, os.X_OK)):
        raise SetupError(f"{what} not executable: {path}")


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


def read_text(path: str) -> str:
    with open(path, "r", errors="replace") as fh:
        return fh.read()


def first_error_line(stdout: str, stderr: str) -> str:
    """First diagnostic the case itself printed (its t_error format is
    ``<file>:<line>: ...``); fall back to the first non-empty line."""
    for line in stdout.splitlines():
        if re.match(r"^\S+\.c:\d+: ", line.strip()):
            return line.strip()
    for text in (stdout, stderr):
        for line in text.splitlines():
            if line.strip():
                return line.strip()
    return "(no output)"


def first_tool_error(stderr: str) -> str:
    """First ``error:`` line of a compiler/linker diagnostic, which is what
    actually decided the exit status (warnings may precede it)."""
    for line in stderr.splitlines():
        if "error:" in line or "undefined symbol" in line:
            return line.strip()
    for line in stderr.splitlines():
        if line.strip():
            return line.strip()
    return "(no stderr)"


def gap_signature(stdout: str, stderr: str):
    text = stdout + "\n" + stderr
    for pat, why in GAP_SIGNATURES:
        m = pat.search(text)
        if m:
            return why, m.group(0)
    return None


def find_line(path: str, needle: str):
    """1-based line number of the first line containing ``needle``, or None."""
    for num, line in enumerate(read_text(path).splitlines(), 1):
        if needle in line:
            return num
    return None


def iss251_evidence(case, musl_root: str):
    """Recompute the basis for one case; return (ok, evidence).

    Three independent facts, none of them taken from the case's class:
    1. musl's ``%s`` branch carries the parse-only comment (the semantic
       authority; read from the locked musl tree);
    2. the corpus source carries the ``%s`` call site (assertion line);
    3. the case's own first diagnostic is that ``%s`` assertion -- so the
       basis explains *this* failure, not a look-alike.
    """
    musl_src = os.path.join(musl_root, "src", "time", "strptime.c")
    try:
        musl_text = read_text(musl_src)
    except OSError:
        return False, f"musl source missing: {musl_src}"
    first = ISS251_MUSL_COMMENT[0]
    second = ISS251_MUSL_COMMENT[1]
    c_line = find_line(musl_src, first)
    if c_line is None or second not in musl_text:
        return False, f"musl parse-only comment not found in {musl_src}"
    # The comment must sit in the '%s' branch, not somewhere else in the file.
    surrounded = musl_text.splitlines()[max(0, c_line - 5):c_line + 2]
    if not any("case 's':" in line for line in surrounded):
        return False, (f"musl parse-only comment at {musl_src}:{c_line} is "
                       f"not inside the '%s' branch")
    corpus_hit = None
    for path in case.sources:
        line = find_line(path, "683078400")
        if line is not None and ISS251_CALL_SITE.search(read_text(path)):
            rel = os.path.relpath(path, os.path.dirname(
                os.path.dirname(path))).replace(os.sep, "/")
            corpus_hit = (rel, line)
            break
    if corpus_hit is None:
        return False, "corpus %s call site not present in the case's sources"
    if ISS251_DIAGNOSTIC not in (case.first_error or ""):
        return False, (f"case diagnostic does not name the %s assertion: "
                       f"{case.first_error or '(none)'}")
    evidence = (f"musl src/time/strptime.c:{c_line} "
                f"\"{first} ...\"; corpus {corpus_hit[0]}:{corpus_hit[1]} "
                f"checkStrptime(\"683078400\", \"%s\", &tm2); observed: "
                f"{case.first_error}")
    return True, evidence


def iss255_guest_sigbus(case):
    """True when gem5 SE ended the guest with the MALIGN SIGBUS (7).

    m21-gem5-013 makes the SE platform deliver a misaligned data access to
    the guest as SIGBUS/BUS_ADRALN (the kernel's MALIGN mapping) instead of
    aborting the simulator host.  The guest's default action terminates it
    with the Linux/QEMU status ``128+7`` and the simulator log names the
    signal; both are recomputed from the observation, never from the class.
    """
    if case.engine != "gem5-se":
        return False
    if case.exit != ISS255_GUEST_EXIT:
        return False
    return guest_signal_death(case, case.exit) == ISS255_GUEST_SIGNAL


def iss255_evidence(case, musl_root: str):
    """Recompute the basis for ``regression/flockfile-list``.

    Three independent facts, none of them taken from the case's class:
    1. the case is exactly ``regression/flockfile-list``;
    2. the run died on the alignment fault before the corpus verdict --
       qemu-user's alignment check raises host SIGBUS (7); gem5 SE either
       aborts the host without a guest status (``non-guest simulation end``,
       m20-testcases-072) or, since m21-gem5-013, delivers the fault to the
       guest as SIGBUS (7) and the guest's default action terminates it;
    3. the corpus source carries the byte-granular interpose allocator: a bump
       pointer over ``static unsigned char buf[1<<20]`` with no rounding to the
       access width, so an 8-byte block can start 4 mod 8, which violates the
       target's natural-alignment rule (contracts/legality_rules.yaml MALIGN).
    """
    if case.cid != ISS255_CASE:
        return False, f"not {ISS255_CASE}"
    first = case.first_error or ""
    host_signal = ISS255_SIGNAL in first
    gem5_end = case.engine == "gem5-se" and "non-guest simulation end" in first
    guest_sigbus = iss255_guest_sigbus(case)
    if not (host_signal or gem5_end or guest_sigbus):
        return False, (f"no alignment-fault termination observed: "
                       f"{first or '(none)'}" + (f" (exit={case.exit})"
                                                 if case.exit is not None
                                                 else ""))
    if host_signal:
        death = "qemu host signal 7"
    elif gem5_end:
        death = "gem5 SE non-guest simulation end"
    else:
        death = (f"gem5 guest SIGBUS {ISS255_GUEST_SIGNAL} (exit "
                 f"{case.exit}; simulator log names signal "
                 f"{ISS255_GUEST_SIGNAL} as the guest's last termination)")
    src = case.sources[0]
    try:
        text = read_text(src)
    except OSError:
        return False, f"corpus source missing: {src}"
    missing = [m for m in ISS255_SOURCE_MARKERS if m not in text]
    if missing:
        return False, f"corpus interpose malloc markers missing: {missing}"
    try:
        rules = read_text(ISS255_ALIGN_RULE)
    except OSError:
        return False, f"alignment contract missing: {ISS255_ALIGN_RULE}"
    rule_line = find_line(ISS255_ALIGN_RULE, ISS255_ALIGN_LINE)
    if rule_line is None:
        return False, (f"{ISS255_ALIGN_RULE} no longer declares "
                       f"{ISS255_ALIGN_LINE!r}")
    line = find_line(src, ISS255_SOURCE_MARKERS[1])
    rel = os.path.relpath(src, os.path.dirname(os.path.dirname(src)))
    evidence = (f"corpus {rel.replace(os.sep, '/')}:{line} "
                f"\"void *p = buf + pos;\" over \"static unsigned char "
                f"buf[1<<20]\" (byte-granular, no width rounding) => an "
                f"8-byte store can be 4 mod 8; contracts/legality_rules.yaml:"
                f"{rule_line} declares the MALIGN fault for it; observed: "
                f"{death}")
    return True, evidence


def gem5_se_syscall_evidence(case, musl_root: str):
    """Recompute the basis for a gem5-SE-only syscall-table gap.

    Facts (none from the class): the run is gem5 SE, the case is one of the
    declared pair, and the simulator's own fatal line names the missing
    syscall.  The corpus source is untouched (patchless) and passes under the
    qemu-user leg; the gap is the SE table's, owned by a gem5 task.
    """
    if case.engine != "gem5-se":
        return False, "not a gem5-se run"
    if case.cid not in GEM5_SE_SYSCALL_CASES:
        return False, f"case {case.cid} is not a declared gem5-SE syscall gap"
    m = GEM5_SE_SYSCALL_RE.search(case.first_error or "")
    if not m:
        return False, (f"no missing-syscall fatal line: "
                       f"{case.first_error or '(none)'}")
    return True, (f"gem5 SE stopped before the guest verdict: syscall "
                  f"{m.group(1)} ({m.group(2)}) is not implemented in the SE "
                  f"syscall table; the same corpus case passes under "
                  f"qemu-user")


def abi_ucontext_evidence(case, musl_root: str):
    """Recompute the basis for the ``api/main`` compile-time ABI conflict.

    Facts: the case is ``api/main``, the first diagnostic is the
    ``mcontext_t *`` / ``struct sigcontext *`` type conflict, and the live
    musl header really declares ``uc_mcontext`` as ``struct sigcontext``
    (m20-infra-028 D01/D02).  That is the documented deviation, not a
    toolchain or corpus bug.
    """
    if case.cid != ABI_UCONTEXT_CASE:
        return False, f"not {ABI_UCONTEXT_CASE}"
    if ABI_UCONTEXT_DIAGNOSTIC not in (case.first_error or ""):
        return False, (f"no mcontext_t diagnostic: "
                       f"{case.first_error or '(none)'}")
    header = os.path.join(musl_root, ABI_UCONTEXT_HEADER)
    try:
        text = read_text(header)
    except OSError:
        return False, f"musl header missing: {header}"
    if ABI_UCONTEXT_DECL not in text:
        return False, (f"{header} no longer declares {ABI_UCONTEXT_DECL!r}")
    return True, (f"musl {ABI_UCONTEXT_HEADER} declares "
                  f"'{ABI_UCONTEXT_DECL}' while libc-test's api/signal.c "
                  f"conformance check assigns it to 'mcontext_t *' "
                  f"(m20-infra-028 kernel-shaped ucontext; deliberate ABI "
                  f"deviation, not a build bug)")


def attribute_known_fail_bases(case, musl_root: str):
    """Promote a *genuine* failure to ``known-fail`` when a registered basis
    explains it, with that basis' evidence recomputed live.

    Only genuine non-pass rows are eligible: a pass is never relabelled, and a
    failure that no basis explains stays ``fail`` (the audit rejects any
    known-fail row whose basis does not hold, and any leftover ``fail`` row).

    ``ISS255_ID`` admits both a **blocked** and a **fail** row: qemu-user
    dies on host SIGBUS before ``regression/flockfile-list`` can report a
    verdict (blocked), while gem5 SE delivers the same alignment fault to the
    guest as SIGBUS 7 after m21-gem5-013 (a guest signal death, i.e. fail).
    In both cases the traceability requirement is met by the basis itself
    (exact case + termination on the alignment fault + corpus allocator).
    ``m20-testcases-072`` adds two more blocked bases of the same shape: the
    gem5 SE syscall-table gap and the documented ``ucontext`` ABI deviation
    behind ``api/main``'s compile error.  Every other blocked row stays blocked.
    """
    if case.klass == "fail":
        bases = ((ISS251_ID, iss251_evidence),
                 (ISS255_ID, iss255_evidence))
    elif case.klass == "blocked":
        bases = ((ISS255_ID, iss255_evidence),
                 (GEM5_SE_SYSCALL_ID, gem5_se_syscall_evidence),
                 (ABI_UCONTEXT_ID, abi_ucontext_evidence))
    else:
        return
    for basis, evidence_fn in bases:
        ok, evidence = evidence_fn(case, musl_root)
        if ok:
            case.klass = "known-fail"
            case.known_fail_basis = basis
            case.known_fail_evidence = evidence
            case.reason = f"{basis}: {evidence}"
            return


# ---------------------------------------------------------------------------
# discovery
# ---------------------------------------------------------------------------
class Case:
    __slots__ = ("cid", "path", "sources", "klass", "exit", "reason",
                 "first_error", "elf", "min_pt_load", "interp", "uses_thread",
                 "tls_hits", "link_cmd", "compile_cmds", "outdir", "stdout",
                 "notes", "known_fail_basis", "known_fail_evidence",
                 "engine", "run_cmd", "gap", "seconds", "sim_log")

    def __init__(self, cid, path, sources=None):
        self.cid = cid                       # e.g. "functional/argv" / "api/main"
        self.path = path                     # e.g. "src/functional/argv.c"
        self.sources = sources or [path]
        self.klass = "blocked"
        self.exit = None
        self.reason = ""
        self.first_error = ""
        self.elf = ""
        self.min_pt_load = None
        self.interp = ""
        self.uses_thread = False
        self.tls_hits = []                   # source files matching TLS_RE
        self.link_cmd = []
        self.compile_cmds = []               # per-TU clang command lines
        self.outdir = ""
        self.stdout = ""
        self.notes = []
        self.known_fail_basis = ""           #/, else ""
        self.known_fail_evidence = ""        # live evidence for that basis
        # GEM5-021t: engine that produced this observation and, for gem5 SE,
        # the capability gap that stopped a BLOCKED case (None when the guest
        # really reached its own verdict).
        self.engine = ""
        self.run_cmd = []
        self.gap = None
        self.seconds = 0.0
        self.sim_log = ""

    def as_dict(self):
        return dict(case=self.cid, path=self.path, klass=self.klass,
                    exit=self.exit, reason=self.reason,
                    first_error=self.first_error, notes=self.notes,
                    elf=self.elf,
                    engine=self.engine, gap=self.gap,
                    run_seconds=self.seconds, sim_log=self.sim_log,
                    min_pt_load=(None if self.min_pt_load is None
                                 else hex(self.min_pt_load)),
                    pt_interp=self.interp,
                    uses_thread=self.uses_thread,
                    tls_hits=self.tls_hits,
                    known_fail_basis=self.known_fail_basis,
                    known_fail_evidence=self.known_fail_evidence,
                    compile_cmd=self.compile_cmds,
                    link_cmd=self.link_cmd, run_cmd=self.run_cmd,
                    work_dir=self.outdir)


def discover(src_root: str, dynamic: bool = False):
    """Return (cases, excluded, census).

    ``cases``    -- runnable cases, one per upstream-built TU with ``main``,
                    plus the composite ``api/main`` conformance executable.
    ``excluded`` -- (id, reason) pairs: discovered entries excluded up front.
    ``census``   -- live counts for the coverage-boundary statement.

    ``dynamic`` drops the entries that the dynamic round can now build: their
    STRUCTURAL_EXCLUSION reason is precisely "a static image has no dynamic
    loader", which does not hold there (LLVM-117t landed the dynamic TLS the
    DSO helpers need and HELPER_DSOS builds them).  The static round keeps
    every entry, so its command line and verdicts are unchanged.
    """
    structural = dict(STRUCTURAL_EXCLUSIONS)
    if dynamic:
        for cid in HELPER_DSOS:
            structural.pop(cid + ".c", None)
        # Upstream's own src/musl/pleval.mk says the dynamic link test must
        # not be built/run: __pleval is a hidden musl internal symbol and
        # libc.so does not export it.  Excluding it up front is faithful to
        # upstream (not a target-gap baseline); the static round keeps it.
        structural["musl/pleval.c"] = (
            "upstream src/musl/pleval.mk: do not build and run the dynamic "
            "link tests (__pleval is a hidden musl internal symbol, no "
            "longer public); the dynamic round cannot link it")
    all_c = sorted(glob.glob(os.path.join(src_root, "**", "*.c"),
                             recursive=True))
    built_glob = sorted(glob.glob(os.path.join(src_root, "*", "*.c")))

    cases, excluded = [], []
    per_dir = {}
    api_sources = []
    depth2_with_main = set()
    api_main_rel = "api/main.c"
    for path in built_glob:
        rel = os.path.relpath(path, src_root).replace(os.sep, "/")
        d = rel.split("/")[0]
        per_dir.setdefault(d, dict(total=0, with_main=0, no_main=0))
        per_dir[d]["total"] += 1
        has_main = bool(MAIN_RE.search(read_text(path)))
        if rel == api_main_rel:
            # Handled by the composite api case below (upstream links all
            # src/api/*.o + api/main.c into api/main.exe).
            if has_main:
                per_dir[d]["with_main"] += 1
                depth2_with_main.add(rel)
            continue
        if rel.startswith("common/"):
            per_dir[d]["with_main" if has_main else "no_main"] += 1
            continue
        if not has_main:
            per_dir[d]["no_main"] += 1
            if d == "api":
                api_sources.append(path)
            continue
        per_dir[d]["with_main"] += 1
        depth2_with_main.add(rel)
        if rel in structural:
            excluded.append((rel, structural[rel]))
            continue
        extra = [os.path.join(src_root, e)
                 for e in EXTRA_CASE_SOURCES.get(rel[:-2], ())]
        cases.append(Case(rel[:-2], path, [path] + extra))

    # Composite api case: upstream links all src/api/*.o + api/main.c into
    # api/main.exe, because the api TUs are declaration-conformance checks with
    # no main of their own.
    api_main = os.path.join(src_root, api_main_rel)
    if os.path.isfile(api_main) and api_main_rel in depth2_with_main:
        if api_main_rel in structural:
            excluded.append((api_main_rel, structural[api_main_rel]))
        else:
            cases.append(Case("api/main", api_main_rel,
                              sorted(api_sources + [api_main])))

    # Depth-3 corpus files with main: upstream does not build them (its glob is
    # src/*/*.c).  They are upstream's test generator + templates.
    deeper = [p for p in all_c
              if os.path.relpath(p, src_root).count(os.sep) >= 2
              and MAIN_RE.search(read_text(p))]
    for path in sorted(deeper):
        rel = os.path.relpath(path, src_root).replace(os.sep, "/")
        excluded.append((rel,
                         "upstream's Makefile builds only src/*/*.c; this file "
                         "lives under src/math/gen/ -- the suite's *test "
                         "generator* ('tools for generating testcases', needs "
                         "mpfr), not a test case (templates carry '___' "
                         "placeholders)"))

    cases.sort(key=lambda c: c.cid)
    # Self-consistency of the enumeration: every main-carrying file found by
    # the live scan must be either a case or a declared exclusion.  Computed
    # from the scan, not from the case list, so a dropped case cannot hide.
    census_ok = (len(cases) + len(excluded) == len(depth2_with_main) + len(deeper))
    census = dict(
        recursive_c=len(all_c),
        built_glob_c=len(built_glob),
        discovered_with_main=len(depth2_with_main) + len(deeper),
        deeper_with_main=len(deeper),
        per_dir=per_dir,
        census_ok=census_ok,
    )
    return cases, excluded, census


# ---------------------------------------------------------------------------
# build / run
# ---------------------------------------------------------------------------
def gen_api_options_h(cfg, work_dir):
    """Reproduce upstream's $(B)/common/options.h from src/common/options.h.in.

    Upstream pipes the preprocessor output through awk; the file is generated
    into our work dir (the source tree stays read-only: patchless corpus).
    """
    tpl = os.path.join(cfg["src"], "src", "common", "options.h.in")
    out = os.path.join(work_dir, "include", "options.h")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = [cfg["clang"], "-target", "dadao-unknown-elf"] + cfg["musl_incs"] + \
        ["-std=c99", "-D_POSIX_C_SOURCE=200809L", "-E", "-"]
    with open(tpl, "rb") as fh:
        rc, stdout, err, timed = run(cmd, stdin_data=fh.read())
    if timed or rc != 0:
        raise SetupError("preprocessing src/common/options.h.in failed: "
                         + (err.strip().splitlines() or ["(no stderr)"])[0])
    lines, started = [], False
    for line in stdout.splitlines():
        if "optiongroups_unistd_end" in line:
            started = True
            continue
        if not started or not line.strip() or line.strip().startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        lines.append(f"#define {parts[0]} {parts[-1]}")
    with open(out, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return os.path.dirname(out), len(lines)


def build_common_lib(cfg, work_dir):
    """Archive the suite's harness TUs (src/common/*.c minus runtest.c).

    runtest.c is the standalone fork/waitpid harness that embeds main -- the
    cases are run directly under qemu instead, exactly as the task states.
    """
    src_common = os.path.join(cfg["src"], "src", "common")
    outdir = os.path.join(work_dir, "common")
    # No rmtree: the caller points ``work_dir`` at a private temp dir (cache
    # build) or the cache entry itself is never rebuilt in place (m20-infra-050).
    os.makedirs(outdir, exist_ok=True)
    objs = []
    for path in sorted(glob.glob(os.path.join(src_common, "*.c"))):
        name = os.path.basename(path)
        if name == "runtest.c":
            continue
        obj = os.path.join(outdir, name[:-2] + ".o")
        cmd = ([cfg["clang"], "-target", "dadao-unknown-elf"] + cfg["musl_incs"]
               + ["-I", src_common] + list(BASE_CFLAGS)
               + ["-c", path, "-o", obj])
        rc, _o, err, timed = run(cmd)
        if timed or rc != 0:
            raise SetupError(f"harness TU {name} failed to compile: "
                             f"{first_tool_error(err)}")
        objs.append(obj)
    ar = shutil.which("ar")
    if not ar:
        raise SetupError("host 'ar' not found (needed to archive src/common)")
    lib = os.path.join(work_dir, "libtest.a")
    if os.path.exists(lib):
        os.unlink(lib)
    rc, _o, err, timed = run([ar, "rc", lib] + objs)
    if timed or rc != 0:
        raise SetupError("ar failed: " + (err.strip() or "(no stderr)"))
    return lib, [os.path.basename(o) for o in objs]


def build_and_run(case, cfg, work_dir, api_inc=None):
    outdir = os.path.join(work_dir, cfg["mode"], case.cid)
    shutil.rmtree(outdir, ignore_errors=True)
    os.makedirs(outdir, exist_ok=True)
    case.outdir = outdir
    case.uses_thread = any(THREAD_RE.search(read_text(p)) for p in case.sources)
    case.tls_hits = [os.path.relpath(p, cfg["src_root"]).replace(os.sep, "/")
                     for p in case.sources if TLS_RE.search(read_text(p))]

    incs = list(cfg["musl_incs"])
    if api_inc:
        incs += ["-I", api_inc]
    incs += ["-I", os.path.join(cfg["src"], "src", "common")]
    extra = list(API_CFLAGS) if case.cid.startswith("api/") else []
    # Dynamic-round-only PIC compile (TESTCASES-049t); static stays as before.
    mode_cflags = list(DYNAMIC_USER_CFLAGS) if cfg["mode"] == "dynamic" else []

    objs = []
    for idx, src in enumerate(case.sources):
        rel = os.path.relpath(src, cfg["src_root"]).replace(os.sep, "/")
        obj = os.path.join(outdir, f"{idx:03d}_{os.path.basename(src)[:-2]}.o")
        cmd = ([cfg["clang"], "-target", "dadao-unknown-elf"] + incs
               + list(BASE_CFLAGS) + extra + mode_cflags
               + list(PER_CASE_CFLAGS.get(rel, ())) + ["-c", src, "-o", obj])
        case.compile_cmds.append(cmd)
        rc, _o, err, timed = run(cmd)
        if timed or rc != 0:
            first = first_tool_error(err)
            hit = next((p for p in ISS246_PATTERNS if p in err), None)
            if hit:
                case.klass = "known-fail"
                case.known_fail_basis = ISS246_ID
                case.known_fail_evidence = (
                    f"live TLS scan hit {case.tls_hits}; clang diagnostic "
                    f"{hit!r} (clang rc={rc} on {os.path.basename(src)})")
                case.reason = (f"{ISS246_ID} {hit!r}: {first} "
                               f"(clang rc={rc} on {os.path.basename(src)})")
            elif rel in API_TU_GAPS and API_TU_GAPS[rel][0] in err:
                sig, why = API_TU_GAPS[rel]
                case.notes.append(f"excluded api TU {rel} ({sig}): {why}; "
                                  f"compiler said: {first[:160]}")
                continue
            elif timed:
                case.klass = "blocked"
                case.reason = f"compile timeout on {os.path.basename(src)}"
                case.first_error = first
                return case
            else:
                case.klass = "blocked"
                case.reason = (f"compile error rc={rc} on "
                               f"{os.path.basename(src)}: {first[:240]}")
                case.first_error = first
                return case
            if case.klass == "known-fail":
                case.first_error = first
                return case
        objs.append(obj)

    # Per-case DSO helpers (LLVM-117t): upstream's .mk builds these as shared
    # objects for the dynamic round.  They are compiled with the same user
    # include set and -fPIC, and linked with the same lld.  A helper that fails
    # to build blocks the case (never a silent exclusion).
    helper_paths = []
    if cfg["mode"] == "dynamic" and case.cid in HELPER_DSOS:
        for rel_src, soname in HELPER_DSOS[case.cid]:
            src = os.path.join(cfg["src_root"], rel_src)
            hobj = os.path.join(outdir, os.path.basename(rel_src)[:-2] + ".o")
            hcmd = ([cfg["clang"], "-target", "dadao-unknown-elf"] + incs
                    + list(BASE_CFLAGS) + ["-fPIC", "-c", src, "-o", hobj])
            rc, _o, err, timed = run(hcmd)
            if timed or rc != 0:
                case.klass = "blocked"
                case.reason = (f"helper compile error rc={rc} on {rel_src}: "
                               f"{first_tool_error(err)[:240]}")
                case.first_error = first_tool_error(err)
                return case
            hso = os.path.join(outdir, soname)
            lcmd = [cfg["ldlld"], "-shared", "-soname", soname,
                    "-o", hso, hobj]
            rc, _o, err, timed = run(lcmd)
            if timed or rc != 0:
                case.klass = "blocked"
                case.reason = (f"helper link error rc={rc} on {soname}: "
                               f"{first_tool_error(err)[:240]}")
                case.first_error = first_tool_error(err)
                return case
            helper_paths.append(hso)
            # The case may name its helper relative to the source tree
            # (`dlopen("src/functional/..._dso.so")`); the run uses the output
            # directory as CWD, so mirror that path there.
            if rel_src.startswith("functional/"):
                src_rel_dir = os.path.join(outdir, DSO_SOURCE_RELATIVE_DIR)
                os.makedirs(src_rel_dir, exist_ok=True)
                shutil.copyfile(hso, os.path.join(src_rel_dir, soname))

    elf = os.path.join(outdir, case.cid.replace("/", "_") + ".elf")
    common = [cfg["crt1"]] + objs + [cfg["libtest"]]
    if cfg["mode"] == "static":
        # libc.a and the compiler-rt builtins reference each other (libc's
        # long-double helpers call builtins, and tgmath's complex arithmetic
        # emits __muldc3/__divdc3), so they are one lld --start-group.
        # TESTCASES-050t item 3.
        link = ([cfg["ldlld"], "-o", elf] + common
                + ["--start-group", cfg["libc"], cfg["builtins"],
                   "--end-group"])
    else:
        # The dynamic line needs the builtins archive too: `long double` is
        # binary128, so user TUs and the libtest harness
        # (src/common/mtest.c) emit TF libcalls, and libc.so hides its own
        # compiler-rt members (--exclude-libs=ALL, upstream musl policy) --
        # they cannot resolve user references.  In a normal build the driver
        # links builtins itself (INFRA-088t); this driver calls ld.lld
        # directly, so it appends the archive explicitly (same archive as the
        # static line, TESTCASES-050t item 3).
        linked_dso = (os.path.join(outdir, DYNAMIC_LINK_DSOS[case.cid])
                      if case.cid in DYNAMIC_LINK_DSOS else None)
        link = ([cfg["ldlld"], "-o", elf] + common
                + list(DYNAMIC_CASE_LDFLAGS.get(case.cid, ()))
                + ([linked_dso] if linked_dso else [])
                + [cfg["libc"], cfg["builtins"],
                   "-dynamic-linker", DYNAMIC_LINKER])
    case.link_cmd = link
    rc, _o, err, timed = run(link)
    if timed or rc != 0:
        case.klass = "blocked"
        first = first_tool_error(err)
        case.first_error = first
        case.reason = ("link timeout" if timed
                       else f"link error rc={rc}: {first[:240]}")
        return case
    case.elf = elf

    # Link-shape checks (base, static/dynamic modality) straight from
    # the file.
    try:
        case.min_pt_load = min_pt_load(elf)
        case.interp = pt_interp(elf).decode("utf-8", errors="replace").rstrip("\0")
    except ValueError as exc:
        case.klass = "blocked"
        case.reason = f"ELF parse failed: {exc}"
        return case
    if case.min_pt_load == SCRIPTED_BASE:
        case.klass = "blocked"
        case.reason = (f"ELF min PT_LOAD is the scripted tests_freestanding_tiny.lds base "
                       f"0x{SCRIPTED_BASE:x}")
        return case
    if cfg["mode"] == "static" and case.interp:
        case.klass = "blocked"
        case.reason = f"static image carries PT_INTERP {case.interp!r}"
        return case
    if cfg["mode"] == "dynamic" and case.interp != DYNAMIC_LINKER:
        case.klass = "blocked"
        case.reason = (f"dynamic image PT_INTERP {case.interp!r} != "
                       f"{DYNAMIC_LINKER!r}")
        return case

    # Cases with DSO helpers run from their output directory (the helpers --
    # and, for the source-relative dlopen paths, the mirrored
    # `src/functional/` tree -- live there).  Every other case keeps its
    # previous working directory, so this cannot change another case's verdict.
    # The SE path uses the same cwd; its loader redirect rewrites only the
    # guest `/lib` (qemu's -L contract), so relative paths stay on the host
    # cwd exactly as on the qemu/static paths.
    run_cwd = outdir if (cfg["mode"] == "dynamic" and helper_paths) else None

    # GEM5-021t: the engine is a driver-level choice; the corpus, the build
    # line and the expected exit value are unchanged.  gem5 SE runs the same
    # image through `configs/dadao/se.py --binary`.
    if cfg["engine"] == "gem5-se":
        return run_gem5_se_case(case, cfg, outdir, run_cwd=run_cwd)

    case.engine = "qemu"
    cmd = [cfg["qemu"]]
    if cfg["mode"] == "dynamic":
        cmd += ["-L", cfg["guest_root"]]
    if cfg["reserved_va"]:
        cmd += ["-R", cfg["reserved_va"]]
    cmd += [elf]
    case.run_cmd = cmd
    started = time.monotonic()
    rc, stdout, stderr, timed = run(cmd, timeout=cfg["timeout"], cwd=run_cwd)
    # m20-infra-060: the per-case artifact must carry the same wall clock the
    # gem5 path reports; without this every qemu-user libc row was wall_s=0.0.
    case.seconds = round(time.monotonic() - started, 3)
    case.stdout = stdout
    if timed:
        case.klass = "blocked"
        gap = gap_signature(stdout, stderr)
        case.reason = (f"timeout after {cfg['timeout']}s"
                       + (f"; first reported gap: {gap[1]}" if gap else ""))
        case.first_error = first_error_line(stdout, stderr)
        return case
    if rc is None:
        case.klass = "blocked"
        case.reason = "qemu did not return an exit code"
        return case
    if rc < 0:
        case.klass = "blocked"
        case.reason = f"qemu killed by host signal {-rc}"
        # Persist the observation: a registered basis  must be able to
        # re-check it, exactly as re-checks the case's own diagnostic.
        case.first_error = f"qemu killed by host signal {-rc}"
        return case
    return attribute_guest_exit(case, rc, stdout, stderr)


def guest_signal_death(case, rc):
    """Signal number when ``rc`` is the SE ``128+signo`` guest-death status.

    The gem5 SE log proves which signal took the guest down; the same
    numeric status is a legal "other cfx"/monitor machine-fault exit code,
    so only a matching log line may reclassify it.  ``None`` means no such
    evidence (the caller then keeps the machine-fault name, if any).

    ``case.sim_log`` is a *path* on the gem5 path (``gem5_se_engine``
    returns the file name) and raw text in classification probes; accept
    both.  A missing/unreadable log is "no evidence", never an error.
    """
    if not case.sim_log or not 128 < rc <= 128 + 64:
        return None
    if os.path.isfile(case.sim_log):
        try:
            with open(case.sim_log, "r", encoding="utf-8",
                      errors="replace") as fh:
                text = fh.read()
        except OSError:
            return None
    else:
        text = case.sim_log
    sig = rc - 128
    last_sig = None
    for m in GUEST_SIGNAL_RE.finditer(text):
        last_sig = int(m.group(1))
    # Only the *last* signal-termination line can explain the final status:
    # an earlier same-number child death followed by another termination (or
    # by the real CFX status) must not be promoted to this exit's cause.
    return sig if last_sig == sig else None


def attribute_guest_exit(case, rc, stdout, stderr):
    """libc-test verdict from a real guest exit status (same for both engines).

    The oracle is the constant ``EXPECTED_GUEST_EXIT``: every case's ``main``
    returns its own ``t_status``.
    """
    case.exit = rc
    if rc == EXPECTED_GUEST_EXIT:
        case.klass = "pass"
        case.reason = "exit 0 (case's own t_status == 0)"
        return case
    case.first_error = first_error_line(stdout, stderr)
    gap = gap_signature(stdout, stderr)
    if gap:
        case.klass = "blocked"
        case.reason = f"library capability gap: {gap[0]} [{gap[1]}]"
        return case
    case.klass = "fail"
    signal = guest_signal_death(case, rc)
    if signal is not None:
        case.reason = (f"guest died from signal {signal}; first error: "
                       f"{case.first_error[:200]}")
    elif rc in FAULT_NAMES:
        case.reason = (f"guest exit 0x{rc:02X} (machine fault "
                       f"{FAULT_NAMES[rc]}); first error: "
                       f"{case.first_error[:200]}")
    elif rc > 128:
        sig = rc - 128
        if sig <= 64:
            case.reason = (f"guest died from signal {sig}; first error: "
                           f"{case.first_error[:200]}")
        else:
            case.reason = (f"guest exit 0x{rc:02X} (unrecognised machine-"
                           f"fault code); first error: "
                           f"{case.first_error[:200]}")
    else:
        case.reason = f"guest exit {rc}, expected {EXPECTED_GUEST_EXIT}: " \
                      f"{case.first_error[:240]}"
    return case


#: Per-case simulator configuration for the gem5 SE engine.  Not a corpus
#: expectation and not a platform default: raise-race keeps ~100 short-lived
#: fork children alive at once while it waits for the last RT signal, and the
#: SE atomic default of 64 thread contexts turns the 65th fork(2) into EAGAIN
#: (ISS-m20-380).  ``pthread_cond-smasher`` starts its worker threads at phase
#: 0 and blocks forever when timing has only one ThreadContext (m20-testcases-
#: 065: default timing --num-threads=1, 64 makes it pass); declaring it here
#: keeps the blast radius to this case instead of widening every timing run.
GEM5_SE_SIM_ARGS = {
    "regression/raise-race": ("--num-threads", "128"),
    "regression/pthread_cond-smasher": ("--num-threads", "64"),
}


def run_gem5_se_case(case, cfg, outdir, run_cwd=None):
    """Run one libc-test ELF on gem5 SE and classify it (GEM5-021t).

    A platform gap (loader/ELF gate, unimplemented syscall, timeout, non-guest
    simulation end) is ``blocked`` with its evidence -- never a ``pass`` and
    never a ``fail`` of the case's own verdict.  A real guest exit is judged by
    the same ``t_status`` oracle as the QEMU round.  A dynamic round hands the
    loader the guest root (``--interp-dir`` + ``--redirect``; GEM5-027t).
    """
    case.engine = "gem5-se"
    # m20-testcases-069: static runs need the /bin redirect too (the corpus
    # execve()s /bin/sh|/bin/echo); dynamic adds the interpreter and /lib.
    loader = (gem5_se_engine.loader_args(cfg["guest_root"])
              if cfg["mode"] == "dynamic"
              else gem5_se_engine.static_loader_args(cfg["guest_root"]))
    res = gem5_se_engine.evaluate(
        case.elf, os.path.join(outdir, "gem5-se"),
        gem5=cfg["gem5"], config=cfg["gem5_config"],
        timeout=cfg["gem5_timeout"], musl_root=cfg["musl_root"],
        cwd=run_cwd, sim_args=GEM5_SE_SIM_ARGS.get(case.cid, ()),
        **loader)
    case.run_cmd = res["cmd"]
    case.gap = res["gap"]
    case.seconds = res["seconds"]
    case.sim_log = res["sim_log"] or ""
    stdout = res["stdout"].decode("utf-8", "replace")
    stderr = res["stderr"].decode("utf-8", "replace")
    case.stdout = stdout
    if res["status"] == "BLOCKED":
        case.klass = "blocked"
        case.reason = res["reason"]
        # m20-testcases-072: keep the platform's own reason when the process
        # produced no diagnostic text, so a registered basis can re-check it
        # (ISS255 now also covers gem5's `non-guest simulation end`, which has
        # no stdout/stderr line of its own; the same for the SE syscall fatal,
        # which only the simulator log carries).
        first = first_error_line(stdout, stderr)
        case.first_error = (first if first != "(no output)"
                            else res["reason"])
        return case
    return attribute_guest_exit(case, res["exit"], stdout, stderr)


def attribute_port_gaps(case, mode):
    """Attach the declared root-cause notes *after* the case has run.

    Documentation only: the note tables below, plus the precise
    ``GAP_SIGNATURES`` rule that ``classify_case`` already applied.  A `pass`
    and an attributed `known-fail` are never touched, and a `fail` is never
    demoted -- the pre-INFRA-095t ``uses_thread -> blocked`` fallback was
    removed by TESTCASES-052t-rerun: threads exist since the musl
    ``__clone`` landed, so a failing thread case is a real failure, not a case
    that "cannot reach its verdict".  Demoting it would hide the root cause
    behind a stale "no __clone" sentence.

    A ``pass`` carries no note at all: these tables document why a case did
    *not* pass.  Appending unconditionally was how's stale
    ``functional/setjmp`` sentence ("sigsetjmp is not implemented") kept
    printing after INFRA-089t made that case pass.
    """
    if case.klass == "pass":
        return
    if case.cid in CASE_NOTES:
        case.notes.append(CASE_NOTES[case.cid])
    if (mode, case.cid) in MODE_CASE_NOTES:
        case.notes.append(MODE_CASE_NOTES[(mode, case.cid)])


def main() -> int:
    ap = argparse.ArgumentParser(
        description="libc-test user-mode suite (TESTCASES-047t)")
    ap.add_argument("--link-mode", choices=("static", "dynamic"),
                    required=False,
                    help="exactly one link mode per invocation (no default)")
    ap.add_argument("--clang", default=DEFAULT_CLANG)
    ap.add_argument("--ldlld", default=DEFAULT_LDLD)
    ap.add_argument("--qemu", default=DEFAULT_QEMU)
    ap.add_argument("--src", default=DEFAULT_SRC)
    ap.add_argument("--musl", default=DEFAULT_MUSL)
    ap.add_argument("--work-dir", default=DEFAULT_WORK_DIR)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--reserved-va", default=DEFAULT_RESERVED_VA,
                    metavar="SIZE|none",
                    help="qemu -R value: bytes of guest virtual address space "
                         "reserved (default %(default)s = 4 GiB; 'none' "
                         "disables it).  The guest VA space is capped at this "
                         "size, so a guest that fills its own address space "
                         "(setenv-oom / pthread_create-oom) cannot exhaust the "
                         "host and abort qemu itself")
    ap.add_argument("--filter", default=None,
                    help="only cases whose id matches this regex (pilots)")
    ap.add_argument("--list-cases", dest="list_cases", action="store_true",
                    help="print the discovered runnable case ids (one per "
                         "line) and exit: discovery only, nothing is built or "
                         "run (longrace scheduling)")
    ap.add_argument("--engine", choices=gem5_se_engine.ENGINES, default="qemu",
                    help="run engine: qemu-user (default) or gem5 syscall "
                         "emulation (GEM5-021t; static ET_EXEC, or a dynamic "
                         "ET_EXEC+PT_INTERP run through the guest root).  The "
                         "corpus, build line and expected value do not change")
    ap.add_argument("--gem5", default=None,
                    help="gem5.opt binary (default: $GEM5_SE_BIN or the "
                         "component build tree)")
    ap.add_argument("--gem5-config", default=None,
                    help="SE configuration script (default: $GEM5_SE_CONFIG or "
                         "the component's configs/dadao/se.py)")
    ap.add_argument("--gem5-timeout", type=int, default=DEFAULT_GEM5_TIMEOUT,
                    help="per-case SE timeout in seconds (a timeout is "
                         "BLOCKED, never a verdict)")
    ap.add_argument("--jobs", type=int, default=None,
                    help="parallel cases (default: $JOBS or 1).  Only the "
                         "per-case build/run is parallel; results are emitted "
                         "in enumeration order, so --jobs cannot change them")
    ap.add_argument("--json-out", required=False,
                    help="per-case JSON result file (required for a run; "
                         "relative paths "
                         "resolve against the caller's CWD).  The driver also "
                         "creates <work-dir>/<UTC>-libc-test-user-<mode>/ with "
                         "run.json/run.log/meta.json (INFRA-093t)")
    ap.add_argument("--report-out", default=None,
                    help="human-readable report (default: same path as "
                         "--json-out with a .log extension)")
    writer_guard.add_arguments(ap)
    args = ap.parse_args()
    if args.list_cases:
        # Discovery only (no toolchain, no work dir, nothing built/run): the
        # scheduler consumes this list as the member's case catalog.
        src_root = os.path.join(abspath(args.src), "src")
        if not os.path.isdir(src_root):
            sys.stderr.write(f"ERROR: libc-test corpus root not found: "
                             f"{src_root} (run 'make fetch' first)\n")
            return 2
        cases, _excluded, census = discover(
            src_root, dynamic=(args.link_mode == "dynamic"))
        if not census.get("census_ok", False):
            sys.stderr.write("ERROR: discover() census is inconsistent\n")
            return 2
        selected = cases
        if args.filter:
            rx = re.compile(args.filter)
            selected = [c for c in cases if rx.search(c.cid)]
            if not selected:
                sys.stderr.write(f"ERROR: no case matches --filter "
                                 f"{args.filter!r}\n")
                return 2
        for case in selected:
            print(case.cid)
        return 0
    if not args.link_mode:
        sys.stderr.write("ERROR: --link-mode is required (static|dynamic)\n")
        return 2
    if not args.json_out:
        sys.stderr.write("ERROR: --json-out is required for a run\n")
        return 2
    # TESTCASES-085t: reap children when an external signal kills the runner
    # (must precede any spawn).
    proc_reap.install()
    jobs = args.jobs
    if jobs is None:
        env_jobs = os.environ.get("JOBS")
        if env_jobs:
            try:
                jobs = int(env_jobs)
            except ValueError:
                sys.stderr.write(f"ERROR: invalid JOBS value {env_jobs!r}\n")
                return 2
        else:
            jobs = 1
    if jobs < 1:
        sys.stderr.write(f"ERROR: --jobs must be >= 1 (got {jobs})\n")
        return 2
    if args.reserved_va.lower() == RESERVED_VA_NONE:
        reserved_va = None
    elif RESERVED_VA_RE.match(args.reserved_va):
        reserved_va = args.reserved_va.upper()
    else:
        sys.stderr.write(
            f"ERROR: --reserved-va must be a positive size (e.g. 4G) or "
            f"'{RESERVED_VA_NONE}', got {args.reserved_va!r}\n")
        return 2
    # docs/Process-08: a subset run (--filter) must never land in
    # authoritative/.  Reject before any directory is created.
    subset = f"--filter {args.filter!r}" if args.filter else None
    guard = _run_artifacts.subset_authoritative_error(subset, args.work_dir)
    if guard:
        sys.stderr.write(f"ERROR: {guard}\n")
        return 2
    started_utc = _run_artifacts.iso_utc()
    json_out = abspath(args.json_out)
    report_out = (abspath(args.report_out) if args.report_out else
                  os.path.splitext(json_out)[0] + ".log")

    mode = args.link_mode
    cfg = {
        "mode": mode,
        "engine": args.engine,
        "clang": abspath(args.clang),
        "ldlld": abspath(args.ldlld),
        "qemu": abspath(args.qemu),
        "gem5": abspath(args.gem5 or gem5_se_engine.default_gem5()),
        "gem5_config": abspath(args.gem5_config
                               or gem5_se_engine.default_se_config()),
        "gem5_timeout": args.gem5_timeout,
        "src": abspath(args.src),
        "timeout": args.timeout,
        "reserved_va": reserved_va,
    }
    musl = abspath(args.musl)
    cfg["musl_root"] = musl
    cfg["musl_incs"] = ["-nostdinc"]
    for d in MUSL_USER_INCLUDE_DIRS:
        cfg["musl_incs"] += ["-I", os.path.join(musl, d)]
    cfg["src_root"] = os.path.join(abspath(args.src), "src")
    cfg["crt1"] = os.path.join(musl, "lib", "crt1.o")
    cfg["libc"] = os.path.join(musl, "lib",
                               "libc.a" if mode == "static" else "libc.so")
    work_dir = abspath(args.work_dir)

    try:
        require_exec(cfg["clang"], "clang")
        require_exec(cfg["ldlld"], "ld.lld")
        if cfg["engine"] == "qemu":
            require_exec(cfg["qemu"], "qemu-dadao")
        else:
            require_exec(cfg["gem5"], "gem5.opt")
            require_file(cfg["gem5_config"], "gem5 SE configuration")
        require_file(cfg["crt1"], "musl crt1.o")
        require_file(cfg["libc"], f"musl {os.path.basename(cfg['libc'])}")
        for d in MUSL_USER_INCLUDE_DIRS:
            if not os.path.isdir(os.path.join(musl, d)):
                raise SetupError(f"musl include dir not found: {musl}/{d}")
        if not os.path.isdir(cfg["src"]):
            raise SetupError(f"libc-test source not found: {cfg['src']} "
                             "(run 'make fetch' first)")
        src_root = os.path.join(cfg["src"], "src")
        if not os.path.isdir(src_root):
            raise SetupError(f"corpus root not found: {src_root}")
        if not os.path.isfile(os.path.join(musl, "lib", "libc.a")):
            raise SetupError("static musl libc.a missing (build-musl)")

        # compiler-rt builtins for BOTH link lines (TESTCASES-050t item 3,
        # binary128): the archive clang's own driver would use,
        # queried rather than guessed (INFRA-088t installs it).  The static
        # round groups it with libc.a so tgmath's __muldc3/__divdc3 resolve;
        # with `long double` = binary128 the harness (src/common/mtest.c) and
        # user TUs emit TF libcalls, and libc.so hides its own compiler-rt
        # members (--exclude-libs=ALL), so the dynamic round needs it too.
        b_rc, b_out, b_err, b_timed = run(
            [cfg["clang"], "-target", "dadao-unknown-elf",
             "-print-libgcc-file-name"], timeout=60)
        builtins = (b_out or "").strip()
        if b_timed or b_rc != 0 or not builtins:
            raise SetupError(
                "clang -target dadao-unknown-elf -print-libgcc-file-name "
                f"failed: rc={b_rc} {(b_err or '').strip()[:300]}")
        require_file(builtins, "compiler-rt builtins archive")
        cfg["builtins"] = builtins

        #refuse on an active writer, then hash what we read at both ends.
        guard = writer_guard.start_guard(
            args, [cfg["clang"], cfg["ldlld"],
                   cfg["qemu"] if cfg["engine"] == "qemu" else cfg["gem5"],
                   cfg["libc"]], label="run_libc_test_user_suite")

        os.makedirs(work_dir, exist_ok=True)
        # m20-infra-050: the harness (libtest.a + generated options.h) is built
        # once per (source manifest, compiler, options) on the node and reused
        # read-only by every per-case item; concurrent misses serialise on a
        # flock inside suite_build_cache.  The generated api include dir rides
        # along, so `api/main` compiles against the same options.h.
        src_common = os.path.join(cfg["src"], "src", "common")
        harness_inputs = [os.path.join(src_common, "options.h.in")]
        harness_inputs += [p for p in sorted(
            glob.glob(os.path.join(src_common, "*.c")))
            if os.path.basename(p) != "runtest.c"]
        # The harness TUs include mtest.h / test.h from the same directory;
        # a header-only change must miss the cache too (reviewer finding).
        harness_inputs += sorted(glob.glob(os.path.join(src_common, "*.h")))
        harness_key, _manifest = suite_build_cache.fingerprint(
            sources=harness_inputs,
            source_roots=[os.path.join(musl, d)
                          for d in MUSL_USER_INCLUDE_DIRS],
            compilers=[cfg["clang"], shutil.which("ar")],
            options=["-target", "dadao-unknown-elf"]
                    + list(BASE_CFLAGS) + list(cfg["musl_incs"])
                    + ["archive src/common/*.c minus runtest.c",
                       "generate src/common/options.h.in"],
            extra={"suite": "libc-test", "kind": "harness"})
        harness = suite_build_cache.get_or_build(
            "libc-test", harness_key,
            lambda out: (build_common_lib(cfg, str(out)),
                         gen_api_options_h(cfg, str(out))),
            log=lambda msg: sys.stderr.write(msg + "\n"))
        cfg["libtest"] = os.path.join(harness.path, "libtest.a")
        common_objs = sorted(os.path.basename(p) for p in
                             glob.glob(os.path.join(harness.path, "common",
                                                    "*.o")))
        api_inc = os.path.join(harness.path, "include")
        options_defines = sum(
            1 for line in read_text(os.path.join(api_inc, "options.h")).splitlines()
            if line.startswith("#define"))

        cases, excluded, census = discover(src_root, dynamic=(mode == "dynamic"))
        if mode == "dynamic":
            # The static wording ("no dynamic loader in a static image") would
            # not describe the remaining dynamic-round entries; replace it per
            # entry (the table is empty today -- every former entry is a case).
            excluded = [(eid, DYNAMIC_EXCLUSION_REASONS.get(eid, reason))
                        for eid, reason in excluded]
        if not cases:
            raise SetupError(f"no cases discovered under {src_root}")

        # m20-testcases-069: the SE guest root carries DADAO /bin tools in
        # both link modes -- the corpus execve()s /bin/sh and /bin/echo, and
        # gem5 SE cannot load the host's x86 binaries those names resolve to.
        guest_root = os.path.join(work_dir, mode, "root")
        os.makedirs(guest_root, exist_ok=True)
        try:
            gem5_se_engine.provision_guest_bin(
                guest_root, clang=cfg["clang"], ldlld=cfg["ldlld"],
                musl_root=cfg["musl_root"], builtins=cfg.get("builtins"))
        except RuntimeError as exc:
            raise SetupError(str(exc))
        if mode == "dynamic":
            os.makedirs(os.path.join(guest_root, "lib"), exist_ok=True)
            shutil.copyfile(cfg["libc"],
                            os.path.join(guest_root, "lib",
                                         "ld-musl-dadao.so.1"))
        cfg["guest_root"] = guest_root
    except SetupError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 2

    # INFRA-093t: one directory per invocation; never a shared fixed path.
    run_dir = _run_artifacts.create_run_dir(work_dir, "libc-test-user", mode)

    lines = []

    def emit(text=""):
        sys.stdout.write(text + "\n")
        sys.stdout.flush()
        lines.append(text)

    discovered = len(cases) + len(excluded)
    emit(f"run_libc_test_user_suite: mode={mode} engine={cfg['engine']} "
         f"discovered={discovered} excluded={len(excluded)} "
         f"cases={len(cases)} (现场统计, 非写死)")
    if cfg["engine"] == "gem5-se":
        emit(f"  engine: gem5 syscall emulation ({cfg['gem5_config']} "
             f"--binary <elf>; "
             + ("dynamic ET_EXEC+PT_INTERP via --interp-dir/--redirect"
                if mode == "dynamic" else "static ET_EXEC"))
        emit(f"  SE timeout: {cfg['gem5_timeout']}s per case "
             f"(timeout/syscall-gap => blocked, never a verdict)")
    emit(f"  corpus: {cfg['src']} (patchless, manifest-locked)")
    emit(f"  harness: {len(common_objs)} TU archived into libtest.a "
         f"(src/common/*.c minus runtest.c)")
    emit(f"  api: src/api/*.c compiled as one conformance executable "
         f"(upstream api/main.exe shape; options.h defines={options_defines})")
    emit(f"  oracle: expected guest exit {EXPECTED_GUEST_EXIT} "
         f"(each case returns its own t_status)")
    emit(f"  link base: lld default (no -T / no linker script)")
    if cfg["reserved_va"]:
        emit(f"  qemu guest VA: -R {cfg['reserved_va']} (guest address space "
             f"capped at {cfg['reserved_va']}; a guest that fills its VA "
             f"cannot exhaust the host)")
    else:
        emit("  qemu guest VA: none (no -R; guest VA maps onto the host, so a "
             "guest that fills its VA can exhaust it and abort qemu -- "
             "capped guest VA)")
    if mode == "static":
        emit(f"  static link: --start-group {cfg['libc']} {cfg['builtins']} "
             f"--end-group (compiler-rt builtins from "
             f"clang -print-libgcc-file-name)")
    emit(f"  work dir: {work_dir}")

    # Recomputed here (not inside discover) so a case dropped *after* the
    # enumeration is caught: every main-carrying file must be a case or a
    # declared exclusion.
    census_ok = (len(cases) + len(excluded)
                 == census["discovered_with_main"])
    census["census_checked"] = census_ok
    if not census_ok:
        emit(f"[FAIL] census: cases({len(cases)}) + excluded({len(excluded)}) "
             f"!= discovered_with_main({census['discovered_with_main']})")
    selected = cases
    if args.filter:
        rx = re.compile(args.filter)
        selected = [c for c in cases if rx.search(c.cid)]
        if not selected:
            raise SetupError(f"no case matches --filter {args.filter!r}")

    results = []
    # known-fail table basis: live scan (rule 1 of the task), printed before the
    # run so the report can be checked line by line against it.
    tls_cases = []
    for case in selected:
        hits = [os.path.relpath(p, cfg["src_root"]).replace(os.sep, "/")
                for p in case.sources if TLS_RE.search(read_text(p))]
        if hits:
            tls_cases.append((case.cid, hits))
    emit(f"  known-fail admission: live TLS scan of {len(selected)} case(s) "
         f"-> {len(tls_cases)} hit(s); admitted causes = "
         f"{', '.join(sorted(KNOWN_FAIL_BASES))}")
    for cid, hits in tls_cases:
        emit(f"    TLS-HIT {cid}: {', '.join(hits)}")
    tls_ids = {cid for cid, _ in tls_cases}

    progress = {"n": 0}

    def run_case(case):
        build_and_run(case, cfg, work_dir, api_inc)
        attribute_port_gaps(case, mode)
        attribute_known_fail_bases(case, musl)
        # stderr progress only (the report stays the deterministic stdout);
        # an SE round can take tens of minutes, so silence would hide a stall.
        progress["n"] += 1
        sys.stderr.write(f"[{progress['n']}/{len(selected)}] "
                         f"{case.klass.upper():10s} {case.cid}\n")
        sys.stderr.flush()
        return case

    # Per-case work (own output directory) is independent, so the SE round can
    # be parallel; results are emitted in enumeration order either way, which
    # keeps the counts and the closure check independent of --jobs.
    if jobs <= 1:
        results = [run_case(c) for c in selected]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(run_case, selected))

    for case in results:
        act = "?" if case.exit is None else str(case.exit)
        base = "?" if case.min_pt_load is None else hex(case.min_pt_load)
        emit(f"  {case.klass.upper():10s} {case.cid} exit={act} base={base} "
             f"thread={int(case.uses_thread)} wall={case.seconds}s  "
             f"({case.reason})")
        if case.klass == "known-fail":
            emit(f"             known-fail basis: {case.known_fail_basis} "
                 f"-- {case.known_fail_evidence}")
        for note in case.notes:
            emit(f"             note: {note}")

    # Structural closure: every selected case was executed exactly once, and
    # the selection itself is the discovered set minus the declared exclusions.
    executed = [r.cid for r in results]
    expect_ids = [c.cid for c in selected]
    closure_ok = executed == expect_ids and len(set(executed)) == len(executed)
    if not args.filter:
        closure_ok = closure_ok and len(expect_ids) == len(cases)
    if not closure_ok:
        emit(f"[FAIL] closure: executed {len(executed)} case(s) != "
             f"discovered-minus-excluded {len(expect_ids)}")

    counts = {k: sum(1 for r in results if r.klass == k)
              for k in ("pass", "fail", "known-fail", "blocked")}
    total = len(results)
    # A `known-fail` row is admissible only if its registered basis holds *live*
    # for this very case:= TLS scan hit + the TLS diagnostic;=
    # musl's parse-only `%s` comment + the corpus call site + the case's own `%s`
    # diagnostic;= the exact case + termination on the alignment fault
    # (qemu host SIGBUS / gem5 guest SIGBUS) + the corpus'
    # byte-granular interpose malloc.  Nothing else may be relabelled into the
    # table.
    bad_known = []
    for r in results:
        if r.klass != "known-fail":
            continue
        if r.known_fail_basis == ISS246_ID:
            basis_ok = (r.cid in tls_ids
                        and any(p in r.first_error for p in ISS246_PATTERNS))
        elif r.known_fail_basis == ISS251_ID:
            basis_ok, _ev = iss251_evidence(r, musl)
        elif r.known_fail_basis == ISS255_ID:
            basis_ok, _ev = iss255_evidence(r, musl)
        elif r.known_fail_basis == GEM5_SE_SYSCALL_ID:
            basis_ok, _ev = gem5_se_syscall_evidence(r, musl)
        elif r.known_fail_basis == ABI_UCONTEXT_ID:
            basis_ok, _ev = abi_ucontext_evidence(r, musl)
        else:
            basis_ok = False
        if not basis_ok:
            bad_known.append(f"{r.cid} (basis={r.known_fail_basis or 'none'})")
    # Reverse direction: a live failure may not silently stay a `fail`
    # (removing an admission would otherwise hide the basis), and no
    # unclassified `fail` may remain.
    missed_basis = [r.cid for r in results
                    if r.klass != "known-fail" and iss251_evidence(r, musl)[0]]
    missed_iss255 = [r.cid for r in results
                     if r.klass != "known-fail" and iss255_evidence(r, musl)[0]]
    unexplained_fail = [r.cid for r in results if r.klass == "fail"]
    tls_that_pass = [r.cid for r in results
                     if r.klass == "pass" and r.cid in tls_ids]
    classification_ok = not (bad_known or missed_basis
                             or missed_iss255 or unexplained_fail)
    if cfg["engine"] == "gem5-se":
        # A gem5 SE FAIL row is a *finding* of the baseline investigation, not
        # an attribution defect: the corpus verdict really is non-zero.  What
        # still must hold is that every known-fail row's basis is live.
        classification_ok = not (bad_known or missed_basis or missed_iss255)
    emit("  known-fail basis per case (recomputed live):")
    rows = [r for r in results if r.klass == "known-fail"]
    if rows:
        for r in rows:
            emit(f"    {r.cid}: {r.known_fail_basis or 'none'} -- "
                 f"{r.known_fail_evidence or '(no evidence)'}")
    else:
        emit("    (none)")
    if bad_known:
        emit(f"[FAIL] known-fail without live basis evidence: {bad_known}")
    if missed_basis:
        emit(f"[FAIL] live musl parse-only failure(s) not admitted as known-fail: "
             f"{missed_basis}")
    if missed_iss255:
        emit(f"[FAIL] live MALIGN-SIGBUS case(s) not admitted as "
             f"known-fail: {missed_iss255}")
    if unexplained_fail:
        if cfg["engine"] == "gem5-se":
            emit(f"  NOTE gem5 SE FAIL row(s) (baseline findings, judged by "
                 f"the corpus oracle): {unexplained_fail}")
        else:
            emit(f"[FAIL] unclassified failure(s) remain: {unexplained_fail}")
    if tls_that_pass:
        emit(f"  note: TLS-hit case(s) that pass (legitimately not in the "
             f"table): {tls_that_pass}")
    emit(f"\nlibc-test-user: mode={mode} engine={cfg['engine']} "
         f"discovered={discovered} "
         f"excluded={len(excluded)} total={total} pass={counts['pass']} "
         f"fail={counts['fail']} known-fail={counts['known-fail']} "
         f"blocked={counts['blocked']}")
    for eid, reason in excluded:
        emit(f"  EXCLUDED {eid}: {reason}")
    for r in results:
        if r.klass in ("known-fail", "fail", "blocked"):
            emit(f"  {r.klass.upper()} {r.cid}: {r.reason}")
    if args.filter:
        emit("  note: --filter run (pilot); counts are a subset")

    record = dict(mode=mode, engine=cfg["engine"],
                  gem5=(cfg["gem5"] if cfg["engine"] == "gem5-se" else None),
                  gem5_timeout=(cfg["gem5_timeout"]
                                if cfg["engine"] == "gem5-se" else None),
                  jobs=jobs,
                  expected_exit=EXPECTED_GUEST_EXIT,
                  reserved_va=cfg["reserved_va"],
                  discovered=discovered, total=total, counts=counts,
                  excluded=[dict(id=n, reason=r) for n, r in excluded],
                  builtins=cfg["builtins"],
                  census=census, closure_ok=closure_ok,
                  classification_ok=classification_ok,
                  known_fail_bases=KNOWN_FAIL_BASES,
                  tls_scan=dict(
                      scanned=len(selected),
                      hits=[dict(case=cid, files=hits)
                            for cid, hits in tls_cases],
                      pass_hits=tls_that_pass),
                  filtered=bool(args.filter),
                  cases=[r.as_dict() for r in results])
    report_text = "\n".join(lines) + "\n"
    extra = []
    for r in results:
        extra.append(f"{r.cid} {r.klass} exit={r.exit} "
                     f"base={r.min_pt_load} reason={r.reason}")
        extra.append("  first_error: " + (r.first_error or "-"))
        if r.known_fail_basis:
            extra.append("  known_fail_basis: " + r.known_fail_basis)
            extra.append("  known_fail_evidence: " + r.known_fail_evidence)
        if r.tls_hits:
            extra.append("  tls_hits: " + ", ".join(r.tls_hits))
        for note in r.notes:
            extra.append("  note: " + note)
        for cc in r.compile_cmds:
            extra.append("  compile: " + " ".join(cc))
        extra.append("  link: " + " ".join(r.link_cmd))
    report_text += "\n".join(extra) + "\n"
    meta = _run_artifacts.build_meta(
        sys.argv, "libc-test-user", mode, run_dir, started_utc,
        _run_artifacts.toolchain_summary(
            cfg["clang"], cfg["ldlld"], cfg["qemu"], cfg["libc"], musl))
    written = _run_artifacts.write_run_dir(
        run_dir, record, report_text, meta, json_out, report_out)
    emit(f"  artifacts: {json_out} , {report_out}")
    emit(f"  run dir: {written['run_dir']} (run.json/run.log/meta.json)")

    ok = (counts["fail"] == 0 and counts["blocked"] == 0 and closure_ok
          and census_ok and classification_ok)
    guard_ok = writer_guard.finish_guard(guard)
    ok = ok and guard_ok
    emit("run_libc_test_user_suite: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
