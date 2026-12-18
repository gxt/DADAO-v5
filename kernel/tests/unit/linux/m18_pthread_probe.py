#!/usr/bin/env python3
"""m18_pthread_probe.py — K6 pthread create/join closure.

The K6 image runs a static musl program as PID 1 from the initramfs (the same
``/init`` chain ``check-linux-k6`` uses, ``CONFIG_DADAO_K6_SHELL=y``).  This
probe's ``/init`` is a static musl test program built from ``PTHREAD_C`` below;
the image is this probe's own cpio, so no busybox/shell is involved and the
judged bytes are only the program's own.

What the program proves, and where each expectation comes from:

  * ``pthread_create`` x 4 + ``pthread_join`` (``void *`` return for even
    indices, ``pthread_exit`` value for odd ones): the return values are the
    worker's own ``0x100 + idx``; musl's ``pthread_create``/``join`` are the
    upstream implementation (toolchain/musl), the syscall side is
    ``contract-syscall §10``/``§11`` (clone child starts at the return with
    ``rd8 = 0``; the kernel only guarantees the frame, the dual return is
    musl's wrapper).
  * ``pthread_self``: every worker sees the same handle twice and a handle
    different from main's (the thread pointer in ``rb3``, ``§10``).
  * per-thread ``__thread``: each worker writes ``idx*10+1``, waits at a
    barrier, then re-reads.  A shared/global TLS slot would let the last writer
    overwrite the others, so at least two of the re-reads differ from their own
    value -- the check is reachable, not "print a constant".
  * ``pthread_detach``: a joinable thread is detached and runs to completion;
    its line is emitted before the second barrier, so the harness sees it.
  * negative: ``pthread_create`` under ``RLIMIT_AS = 4096`` (no room for a
    thread stack) must return ``EAGAIN``.  musl turns *every* ``__clone``
    failure into ``EAGAIN`` (``src/thread/pthread_create.c``), and ``EAGAIN``'s
    value is read from the image's ``bits/errno.h``, not written here
    (``contract-syscall §4/§9``: errors are ``-errno`` in ``rd8``; the musl
    layer exposes them as the positive errno value).

Judged facts are exact lines (``PTHREAD ...``), each expected exactly once,
plus the QEMU exit status (PID 1 exit is the host process status: the kernel's
``kernel/exit.c`` DADAO patch hands it to semihosting -- the same mechanism K6
uses) and the absence of failure/panic text.

The static ELF itself is asserted first: ET_EXEC, EM_DADAO, no ``PT_INTERP``/
``PT_DYNAMIC``, and exactly one ``PT_TLS`` (the mechanism the ``__thread``
checks exercise).

Exit status: 0 = built and every boot judged PASS; 1 = a check/boot FAILED;
2 = a setup/derivation input is missing (toolchain, musl archive, kernel tree).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "toolchain" / "tools" / "infra"))

import build_musl as musl_elf                                         # noqa: E402
from kernel.tools.linux import config_pins as pins                    # noqa: E402
from kernel.tools.linux import make_defconfig as defconfig            # noqa: E402
from userland.images.minifs import make_initramfs as newc                 # noqa: E402
from kernel.tools.linux import paths as linux_paths                   # noqa: E402
from sim.tools.qemu import k0_boot_probe as k0                     # noqa: E402

TARGET = "dadao-unknown-elf"
JOBS = os.environ.get("JOBS", "32")
TIMEOUT_BUILD = int(os.environ.get("M18P_BUILD_TIMEOUT", "2400"))
TIMEOUT_QEMU = int(os.environ.get("M18P_QEMU_TIMEOUT", "180"))

NTHREADS = 4

#: Every ``CONFIG_DADAO_*`` symbol of ``Kconfig.debug`` (``check-config-pins``
#: C3 requires the key set to equal the Kconfig set).  This is the production
#: boot the K6 gate uses: every probe off, the K6 continuation on.
CONFIG_PINS = {
    "CONFIG_DADAO_MEMRAS_SELFTEST": "n",
    "CONFIG_DADAO_K1_EARLY_STOP": "n",
    "CONFIG_DADAO_K2_EARLY_STOP": "n",
    "CONFIG_DADAO_K2_TIME_STOP": "n",
    "CONFIG_DADAO_K2_TIME_CASE": "n",
    "CONFIG_DADAO_K2_IRQ_TEST": "n",
    "CONFIG_DADAO_K2_TRAP_SELFTEST": "n",
    "CONFIG_DADAO_K2_SELFTEST_REENTRY": "n",
    "CONFIG_DADAO_K2_SELFTEST_CFXTRAP": "n",
    "CONFIG_DADAO_K2_SELFTEST_CFXESC": "n",
    "CONFIG_DADAO_K2_SELFTEST_UNKNOWN": "n",
    "CONFIG_DADAO_K4_STACK_SELFTEST": "0",
    "CONFIG_DADAO_K4_COW_SELFTEST": "0",
    "CONFIG_DADAO_K4_SELFTEST": "n",
    "CONFIG_DADAO_K4_SWITCH_SELFTEST": "n",
    "CONFIG_DADAO_K4_KTHREAD_SELFTEST": "n",
    "CONFIG_DADAO_K5_SYSCALL_SELFTEST": "n",
    "CONFIG_DADAO_K5_CLONE_SELFTEST": "n",
    "CONFIG_DADAO_K5_FUTEX_SELFTEST": "n",
    "CONFIG_DADAO_M45_ENTRY_SELFTEST": "n",
    "CONFIG_DADAO_K5_SIGNAL_SELFTEST": "n",
    "CONFIG_DADAO_K5_CLOCK_SELFTEST": "n",
    "CONFIG_DADAO_K5_PAGESZ_SELFTEST": "n",
}

#: The K6 continuation symbol lives in ``Kconfig`` (not ``Kconfig.debug``), so
#: it is not part of the pin set; kept as a name so C4 stays true.
K6_SHELL_LINE = "CONFIG_DADAO_K6_SHELL=y"

PTHREAD_C = r"""
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/wait.h>

#define N 4
#define NBAR (N + 2)            /* workers + detached + main */
#define PG 65536UL
#define MEMRAS_SIZE 0x10000UL
#define MEMRAS_GAP 0x10010UL
#define RA0_MASK ((1UL << 48) - 1)
#define PREFILL 0xdeadbeefcafebabeUL

static __thread int tls_v;
static pthread_t main_tid;
static pthread_barrier_t barrier1, barrier2;

struct arg {
    int idx;
    int detached;
    pthread_t self;
    unsigned long sp_top;
    int mrptr_ok;
    int slot_ok;
    int hi_ok;
};

static inline unsigned long read_ra0(void)
{
    register unsigned long v __asm__("rd8");
    __asm__ __volatile__("ra2rd {rd8}, {ra0}" : "=r"(v) : : "memory");
    return v;
}

struct raw_res {
    unsigned long child[64];         /* offset 0 */
    unsigned long parent_before[64]; /* offset 512 */
    unsigned long parent_after[64];  /* offset 1024 */
    unsigned long done;              /* offset 1536 */
    unsigned int ctid;               /* offset 1544 (int TID word) */
};
_Static_assert(offsetof(struct raw_res, parent_before) == 512, "raw_res layout");
_Static_assert(offsetof(struct raw_res, parent_after) == 1024, "raw_res layout");
_Static_assert(offsetof(struct raw_res, done) == 1536, "raw_res layout");

extern long raw_clone_probe(struct raw_res *out, void *newsp, void *ctid,
                            unsigned long flags);
/* Dump the current RA bank to out->{child,parent_before,parent_after} around
 * the clone syscall; the child sets done and exits through syscall 93. */
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".globl raw_clone_probe\n"
    ".type raw_clone_probe, %function\n"
    "raw_clone_probe:\n"
    "  rb2rb {rb4}, {rb16}\n"
    "  rb2rb {rb5}, {rb17}\n"
    "  rd2rd rd6, rd16, 1\n"
    "  set.rd rd14, 512\n"
    "  stm.o {ra0:ra62}, [rb4, rd14]\n"
    "  set.rd rd14, 1016\n"
    "  stm.o {ra63:ra63}, [rb4, rd14]\n"
    "  set.rd rd14, 0\n"
    "  rd2rb rb16, rd14, 1\n"
    "  rb2rb {rb17}, {rb18}\n"
    "  set.rd rd18, 0\n"
    "  rd2rd rd16, rd6, 1\n"
    "  rb2rd {rd17}, {rb5}\n"
    "  set.rd rd15, 220\n"
    "  trap cfx_umon, 0\n"
    "  br.nz {rd8}?, [rb0, .Lraw_clone_parent]\n"
    "  set.rd rd14, 0\n"
    "  stm.o {ra0:ra62}, [rb4, rd14]\n"
    "  set.rd rd14, 504\n"
    "  stm.o {ra63:ra63}, [rb4, rd14]\n"
    "  set.rd rd14, 1\n"
    "  st.o rd14, [rb4, 1536]\n"
    "  set.rd rd16, 0\n"
    "  set.rd rd15, 93\n"
    "  trap cfx_umon, 0\n"
    ".Lraw_clone_park:\n"
    "  jump [rb0, .Lraw_clone_park]\n"
    ".Lraw_clone_parent:\n"
    "  set.rd rd14, 1024\n"
    "  stm.o {ra0:ra62}, [rb4, rd14]\n"
    "  set.rd rd14, 1528\n"
    "  stm.o {ra63:ra63}, [rb4, rd14]\n"
    "  ret rd0, 0\n"
    ".size raw_clone_probe, .-raw_clone_probe\n"
);

static void raw_res_init(struct raw_res *res)
{
    int i;
    memset(res, 0, sizeof(*res));
    for (i = 0; i < 64; i++) {
        res->child[i] = 0xa5;
        res->parent_before[i] = 0xa5;
        res->parent_after[i] = 0xa5;
    }
    res->done = 0;
    res->ctid = 1;
}

static void *raw_stack(void)
{
    void *p = mmap(0, 2 * PG, PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    return p == MAP_FAILED ? 0 : p;
}

static int raw_wait(struct raw_res *res, long tid, int is_thread,
                    int wait_ctid, int *status)
{
    int i;
    for (i = 0; i < 3000; i++) {
        if (*(volatile unsigned long *)&res->done == 1 &&
            (!wait_ctid || *(volatile unsigned int *)&res->ctid == 0))
            break;
        usleep(1000);
    }
    if (!is_thread && tid > 0) {
        int st = -1;
        if (waitpid((pid_t)tid, &st, 0) != (pid_t)tid)
            return 0;
        *status = st;
    }
    return *(volatile unsigned long *)&res->done == 1 &&
           (!wait_ctid || *(volatile unsigned int *)&res->ctid == 0);
}

static void raw_tests(void)
{
    struct raw_res *res = mmap(0, PG, PROT_READ | PROT_WRITE,
                               MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    if (res == MAP_FAILED) {
        printf("RA0 raw mmap-fail\n");
        return;
    }
    const unsigned long flags_thread = CLONE_VM | CLONE_FS | CLONE_FILES |
        CLONE_SIGHAND | CLONE_THREAD | CLONE_SYSVSEM | CLONE_CHILD_CLEARTID;
    {
        void *stk = raw_stack();
        unsigned long top, news, p0, p1;
        unsigned long ra0, mrptr, racnt, hi, slot;
        int ra_z = 1, i, wait_ok, status = 0, psame, parent_same;
        long tid;

        p0 = read_ra0();
        top = (unsigned long)stk + 2 * PG;
        news = top - MEMRAS_GAP;
        *(volatile unsigned long *)(top - 8) = PREFILL;
        raw_res_init(res);
        tid = raw_clone_probe(res, (void *)news, &res->ctid, flags_thread);
        p1 = read_ra0();
        wait_ok = raw_wait(res, tid, 1, 1, &status);
        slot = *(volatile unsigned long *)(top - 8);
        ra0 = res->child[0];
        mrptr = ra0 & RA0_MASK;
        racnt = (ra0 >> 48) & 0x3fUL;
        hi = ra0 >> 54;
        for (i = 1; i < 64; i++)
            if (res->child[i])
                ra_z = 0;
        psame = p0 == p1;
        parent_same = memcmp(res->parent_before, res->parent_after,
                             sizeof(res->parent_before)) == 0;
        printf("RA0 raw-thread tid=%ld wait=%d sp_top=0x%lx news=0x%lx "
               "ra0=0x%lx mrptr=0x%lx racnt=%lu hi=0x%lx ra_zero=%d "
               "parent_same=%d top_slot=0x%lx p_same=%d\n",
               tid, wait_ok, top, news, ra0, mrptr, racnt, hi, ra_z,
               parent_same, slot, psame);
        munmap(stk, 2 * PG);
    }
    /* fork(): no CLONE_THREAD, no new stack */
    {
        unsigned long p0 = read_ra0(), p1;
        int wait_ok, status = 0, eq, parent_same, psame;
        long tid;

        raw_res_init(res);
        tid = raw_clone_probe(res, 0, &res->ctid,
                              SIGCHLD | CLONE_CHILD_CLEARTID);
        p1 = read_ra0();
        wait_ok = raw_wait(res, tid, 0, 0, &status);
        eq = memcmp(res->child, res->parent_before,
                    sizeof(res->child)) == 0;
        parent_same = memcmp(res->parent_before, res->parent_after,
                             sizeof(res->parent_before)) == 0;
        psame = p0 == p1;
        printf("RA0 raw-fork tid=%ld wait=%d status=%d child_eq_parent=%d "
               "parent_same=%d p_same=%d child_ra0=0x%lx parent_ra0=0x%lx\n",
               tid, wait_ok, status, eq, parent_same, psame,
               res->child[0], res->parent_before[0]);
    }
    /* clone(CLONE_VM) without CLONE_THREAD but with a new stack */
    {
        void *stk = raw_stack();
        unsigned long top = (unsigned long)stk + 2 * PG;
        unsigned long news = top - MEMRAS_GAP;
        unsigned long p0 = read_ra0(), p1, slot;
        int wait_ok, status = 0, eq, parent_same, kept, psame;
        long tid;

        *(volatile unsigned long *)(top - 8) = PREFILL;
        raw_res_init(res);
        tid = raw_clone_probe(res, (void *)news, &res->ctid,
                              CLONE_VM | SIGCHLD | CLONE_CHILD_CLEARTID);
        p1 = read_ra0();
        wait_ok = raw_wait(res, tid, 0, 1, &status);
        slot = *(volatile unsigned long *)(top - 8);
        eq = memcmp(res->child, res->parent_before,
                    sizeof(res->child)) == 0;
        parent_same = memcmp(res->parent_before, res->parent_after,
                             sizeof(res->parent_before)) == 0;
        kept = slot == PREFILL;
        psame = p0 == p1;
        printf("RA0 raw-nonthread tid=%ld wait=%d status=%d "
               "child_eq_parent=%d parent_same=%d slot_kept=%d p_same=%d\n",
               tid, wait_ok, status, eq, parent_same, kept, psame);
        munmap(stk, 2 * PG);
    }
    /* CLONE_THREAD with a 16-byte-misaligned newsp: not this ABI */
    {
        void *stk = raw_stack();
        unsigned long top = (unsigned long)stk + 2 * PG;
        unsigned long bad = top - MEMRAS_GAP + 8;
        unsigned long slot;
        int kept;
        long tid;

        *(volatile unsigned long *)(top - 8) = PREFILL;
        raw_res_init(res);
        tid = raw_clone_probe(res, (void *)bad, &res->ctid, flags_thread);
        slot = *(volatile unsigned long *)(top - 8);
        kept = slot == PREFILL;
        printf("RA0 raw-unaligned rc=%ld slot_kept=%d\n", tid, kept);
        munmap(stk, 2 * PG);
    }
    munmap(res, PG);
}

static void *worker(void *p)
{
    struct arg *a = p;
    unsigned long ra0 = read_ra0();
    pthread_attr_t attr;
    void *stkaddr = 0;
    size_t stksize = 0;
    pthread_t s1 = pthread_self();
    pthread_t s2 = pthread_self();

    if (pthread_getattr_np(pthread_self(), &attr) == 0 &&
        pthread_attr_getstack(&attr, &stkaddr, &stksize) == 0) {
        unsigned long expect_mrptr;
        a->sp_top = (unsigned long)stkaddr + stksize + MEMRAS_SIZE;
        expect_mrptr = a->sp_top - 8;
        a->mrptr_ok = (ra0 & RA0_MASK) == expect_mrptr;
        a->hi_ok = (ra0 >> 54) == 0;
        if (a->mrptr_ok)
            a->slot_ok = *(volatile unsigned long *)expect_mrptr == 0;
    }
    a->self = s1;
    tls_v = a->idx * 10 + 1;
    pthread_barrier_wait(&barrier1);

    int tls2 = tls_v;
    int self_eq = pthread_equal(s1, s2) && pthread_equal(s1, a->self);
    int main_diff = !pthread_equal(s1, main_tid);
    printf("RA0 pthread idx=%d mrptr_ok=%d slot_ok=%d hi_ok=%d\n",
           a->idx, a->mrptr_ok, a->slot_ok, a->hi_ok);
    printf("PTHREAD worker idx=%d detach=%d self-eq=%d main-diff=%d "
           "tls=%d tls2=%d\n", a->idx, a->detached, self_eq, main_diff,
           tls_v, tls2);

    pthread_barrier_wait(&barrier2);
    if (a->detached)
        return 0;
    if (a->idx & 1)
        pthread_exit((void *)(uintptr_t)(0x100 + a->idx));
    return (void *)(uintptr_t)(0x100 + a->idx);
}

int main(void)
{
    struct arg args[N + 1];
    pthread_t tids[N];
    pthread_t detached;
    int fails = 0;
    int i, rc;

    setvbuf(stdout, 0, _IONBF, 0);
    main_tid = pthread_self();
    unsigned long main_ra0_before = read_ra0();
    printf("PTHREAD begin n=%d\n", N);

    if (pthread_barrier_init(&barrier1, 0, NBAR) ||
        pthread_barrier_init(&barrier2, 0, NBAR)) {
        printf("PTHREAD barrier-init fail\n");
        return 2;
    }

    memset(args, 0, sizeof(args));
    for (i = 0; i < N; i++) {
        args[i].idx = i;
        args[i].detached = 0;
        rc = pthread_create(&tids[i], 0, worker, &args[i]);
        if (rc) {
            printf("PTHREAD create-fail idx=%d rc=%d\n", i, rc);
            return 2;
        }
    }
    args[N].idx = N;
    args[N].detached = 1;
    rc = pthread_create(&detached, 0, worker, &args[N]);
    if (rc) {
        printf("PTHREAD create-fail idx=%d rc=%d\n", N, rc);
        return 2;
    }
    rc = pthread_detach(detached);
    printf("PTHREAD detach rc=%d\n", rc);
    if (rc)
        fails++;

    pthread_barrier_wait(&barrier1);
    printf("PTHREAD main-tls=%d\n", tls_v);
    if (tls_v != 0)
        fails++;
    pthread_barrier_wait(&barrier2);

    for (i = 0; i < N; i++) {
        void *ret = 0;
        rc = pthread_join(tids[i], &ret);
        printf("PTHREAD join idx=%d self-same=%d rc=%d ret=0x%lx\n",
               i, pthread_equal(tids[i], args[i].self), rc,
               (unsigned long)ret);
        if (rc || ret != (void *)(uintptr_t)(0x100 + i))
            fails++;
    }

    /*
     * Negative case: no address space left for a thread stack.  musl maps the
     * stack before clone and returns EAGAIN when the mapping fails; every
     * __clone failure is translated to EAGAIN as well.
     */
    {
        struct rlimit old, lim;
        int neg = -1;
        if (getrlimit(RLIMIT_AS, &old) == 0) {
            lim = old;
            lim.rlim_cur = 4096;
            if (lim.rlim_max != RLIM_INFINITY && lim.rlim_cur > lim.rlim_max)
                lim.rlim_cur = lim.rlim_max;
            if (setrlimit(RLIMIT_AS, &lim) == 0) {
                pthread_t bad;
                neg = pthread_create(&bad, 0, worker, &args[0]);
                setrlimit(RLIMIT_AS, &old);
            }
        }
        printf("PTHREAD neg-eagain rc=%d\n", neg);
        if (neg != EAGAIN)
            fails++;
    }

    {
        unsigned long main_ra0_after = read_ra0();
        int ok = 0, distinct = 0;
        for (i = 0; i < N; i++) {
            int j, seen = 0;
            if (args[i].mrptr_ok && args[i].slot_ok && args[i].hi_ok)
                ok++;
            for (j = 0; j < i; j++)
                if (args[j].sp_top == args[i].sp_top)
                    seen = 1;
            if (!seen && args[i].sp_top)
                distinct++;
        }
        printf("RA0 pthread summary ok=%d distinct=%d\n", ok, distinct);
        printf("RA0 pthread parent_same=%d mrptr_same=%d\n",
               main_ra0_before == main_ra0_after,
               (main_ra0_before & RA0_MASK) == (main_ra0_after & RA0_MASK));
        if (ok != N || distinct != N)
            fails++;
    }
    raw_tests();

    printf("PTHREAD end fails=%d\n", fails);
    return fails ? 1 : 0;
}
"""


class SetupError(RuntimeError):
    """Missing prerequisite (exit 2)."""


def image_root() -> Path:
    """Disposable runtime root (sibling of the kernel build tree)."""
    return linux_paths.linux_build_dir().parent / "pthread-image"


def build_root() -> Path:
    return image_root() / "build"


def image_dir() -> Path:
    return image_root() / "image"


def image_cpio() -> Path:
    return image_dir() / "initramfs.cpio"


def tool(name: str) -> Path:
    path = linux_paths.toolchain_bin() / name
    if not path.is_file():
        raise SetupError(f"{path} not found — run 'make install-host' first")
    return path


def musl_dir() -> Path:
    musl = linux_paths.linux_source_dir().parent / "musl"
    for rel in ("lib/crt1.o", "lib/libc.a"):
        if not (musl / rel).is_file():
            raise SetupError(f"{musl / rel} not found — run 'make build-musl' first")
    return musl


def include_flags(musl: Path) -> list[str]:
    return [f"-I{musl / 'arch' / 'dadao'}", f"-I{musl / 'arch' / 'generic'}",
            f"-I{musl / 'obj' / 'include'}", f"-I{musl / 'include'}"]


def run(cmd: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run([str(c) for c in cmd], cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True)
    if proc.returncode != 0:
        raise SetupError(f"command failed (rc={proc.returncode}): "
                         f"{' '.join(str(c) for c in cmd)}\n{proc.stdout}")
    return proc


def builtins_archive() -> Path:
    proc = subprocess.run([str(tool("clang")), f"--target={TARGET}",
                           "-rtlib=compiler-rt", "-print-libgcc-file-name"],
                          capture_output=True, text=True)
    path = Path(proc.stdout.strip())
    if proc.returncode != 0 or not path.is_file():
        raise SetupError("target builtins archive not found — run 'make install-host'")
    return path


def build_program(musl: Path) -> Path:
    build_root().mkdir(parents=True, exist_ok=True)
    src = build_root() / "pthread_init.c"
    obj = build_root() / "pthread_init.o"
    elf = build_root() / "pthread_init"
    src.write_text(PTHREAD_C)
    run([tool("clang"), f"--target={TARGET}", "-O1", "-nostdinc",
         "-ffile-prefix-map=" + str(_REPO) + "=.",
         *include_flags(musl), "-c", str(src), "-o", str(obj)], cwd=_REPO)
    run([tool("ld.lld"), musl / "lib" / "crt1.o", obj,
         "--start-group", musl / "lib" / "libc.a", builtins_archive(),
         "--end-group", "-o", str(elf)], cwd=_REPO)
    elf.chmod(0o755)
    return elf


def check_static_elf(elf: Path, musl: Path) -> list[tuple[str, str, str, bool]]:
    info = musl_elf.parse_elf(elf)
    pt_tls = [p for p in info["phdrs"] if p["type"] == 7]
    return [
        ("ELF class", "2", str(info["ei_class"]), info["ei_class"] == 2),
        ("ELF data (big endian)", "2", str(info["ei_data"]), info["ei_data"] == 2),
        ("ELF type (static ET_EXEC)", "2", str(info["e_type"]), info["e_type"] == 2),
        ("e_machine EM_DADAO", "0x0da0", f"0x{info['e_machine']:04x}",
         info["e_machine"] == musl_elf.EM_DADAO),
        ("no PT_INTERP", "absent",
         "present" if any(p["type"] == 3 for p in info["phdrs"]) else "absent",
         not any(p["type"] == 3 for p in info["phdrs"])),
        ("no PT_DYNAMIC", "absent",
         "present" if any(p["type"] == 2 for p in info["phdrs"]) else "absent",
         not any(p["type"] == 2 for p in info["phdrs"])),
        ("exactly one PT_TLS (static __thread)", 1, len(pt_tls), len(pt_tls) == 1),
        ("libc.a present", "lib/libc.a", str(musl / "lib" / "libc.a"),
         (musl / "lib" / "libc.a").is_file()),
    ]


def errno_value(musl: Path, name: str) -> int:
    """An errno value from the generated target header (never written here)."""
    for rel in ("obj/include/bits/errno.h", "arch/dadao/bits/errno.h",
                "arch/generic/bits/errno.h"):
        path = musl / rel
        if not path.is_file():
            continue
        m = re.search(rf"^#define\s+{name}\s+(\d+)",
                      path.read_text(encoding="utf-8"), re.M)
        if m:
            return int(m.group(1))
    raise SetupError(f"cannot derive {name} from the musl headers")


def build_cpio(elf_bytes: bytes) -> bytes:
    entries = [
        newc.Entry(".", newc.MODE_DIR, "dir", b""),
        newc.Entry("dev", newc.MODE_DIR, "dir", b""),
        newc.Entry("dev/console", newc.MODE_CHARDEV, "chardev", b"", 240, 0),
        newc.Entry("init", newc.MODE_FILE, "file", elf_bytes),
    ]
    entries.sort(key=lambda entry: entry.name)
    encoded = [
        newc._newc_entry(entry.name, index + 1, entry.mode, entry.data,
                         nlink=(2 if entry.kind == "dir" else 1), mtime=0,
                         rdevmajor=entry.rdevmajor, rdevminor=entry.rdevminor)
        for index, entry in enumerate(entries)
    ]
    encoded.append(newc._newc_entry(newc.CPIO_TRAILER, 0, 0, b"", nlink=1, mtime=0))
    return b"".join(encoded)


def current_initramfs_source() -> str | None:
    config = linux_paths.linux_build_dir() / ".config"
    if not config.is_file():
        return None
    m = re.search(r'^CONFIG_INITRAMFS_SOURCE="([^"]*)"', config.read_text(encoding="utf-8"),
                  re.M)
    return m.group(1) if m else None


def build_image() -> dict:
    musl = musl_dir()
    elf = build_program(musl)
    checks = check_static_elf(elf, musl)
    failed = 0
    for name, expected, actual, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] static ELF: {name} | "
              f"期望={expected} 实际={actual}")
        failed += 0 if ok else 1
    if failed:
        raise SetupError(f"{failed}/{len(checks)} static ELF checks failed")

    elf_bytes = elf.read_bytes()
    cpio = build_cpio(elf_bytes)
    image_dir().mkdir(parents=True, exist_ok=True)
    image_cpio().write_bytes(cpio)
    if not (linux_paths.linux_build_dir() / ".config").is_file():
        rc = subprocess.call([sys.executable,
                              str(_REPO / "kernel" / "tools" / "linux" / "make_defconfig.py"),
                              "--jobs", JOBS], cwd=str(_REPO))
        if rc != 0:
            raise SetupError(f"make_defconfig failed (rc={rc})")
    previous = current_initramfs_source()

    lines = list(pins.config_lines(CONFIG_PINS))
    lines += [K6_SHELL_LINE, f'CONFIG_INITRAMFS_SOURCE="{image_cpio()}"']
    rc = defconfig.apply_config_lines(lines)
    if rc != 0:
        raise SetupError(f"applying the image config slice failed (rc={rc})")
    try:
        build = subprocess.call(
            [sys.executable, str(_REPO / "kernel" / "tools" / "linux" / "make_vmlinux.py"),
             "--jobs", JOBS, "--skip-code-range"], cwd=str(_REPO))
    finally:
        restore = previous if previous else str(
            linux_paths.linux_initramfs_dir() / "initramfs.cpio")
        defconfig.apply_config_lines([f'CONFIG_INITRAMFS_SOURCE="{restore}"'])
    if build != 0:
        raise SetupError(f"kernel build failed (rc={build})")

    manifest = {
        "program": {
            "md5": hashlib.md5(elf_bytes).hexdigest(),
            "sha256": hashlib.sha256(elf_bytes).hexdigest(),
            "size": len(elf_bytes),
        },
        "cpio": {
            "name": image_cpio().name,
            "size": len(cpio),
            "sha256": hashlib.sha256(cpio).hexdigest(),
        },
        "vmlinux": str(linux_paths.linux_build_dir() / "vmlinux"),
        "eagain": errno_value(musl, "EAGAIN"),
        "einval": errno_value(musl, "EINVAL"),
    }
    import json
    (image_dir() / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"[INFO] image: /init sha256={manifest['program']['sha256'][:12]} "
          f"cpio sha256={manifest['cpio']['sha256'][:12]} "
          f"EAGAIN={manifest['eagain']}")
    return manifest


def firmware() -> str:
    k0.load_contract()
    if not k0.ABI:
        raise SetupError("the boot contract is empty — cannot build the bootrom")
    scratch = image_root() / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    return k0.build_firmware(str(scratch / "bootrom"), name="bootrom_m18p.bin")


def boot(tag: str) -> tuple[int, str]:
    vmlinux = linux_paths.linux_build_dir() / "vmlinux"
    if not vmlinux.is_file():
        raise SetupError(f"{vmlinux} missing — the kernel build did not produce it")
    qemu = linux_paths.toolchain_bin() / "qemu-system-dadao"
    if not os.access(qemu, os.X_OK):
        raise SetupError(f"{qemu} missing — run 'make install-host'")
    cmd = [str(qemu), "-machine", f"kaiwu-vast,bootrom-image={firmware()}",
           "-display", "none", "-serial", "none",
           "-chardev", "stdio,id=semi",
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-kernel", str(vmlinux)]
    try:
        proc = subprocess.run(cmd, cwd=str(_REPO), stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=TIMEOUT_QEMU)
        rc = proc.returncode & 0xFF
        text = (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired as exc:
        rc = 124
        out = exc.stdout or ""
        if isinstance(out, bytes):
            out = out.decode(errors="replace")
        text = out
    log = image_root() / "log"
    log.mkdir(parents=True, exist_ok=True)
    (log / f"{tag}.log").write_text(text, encoding="utf-8")
    return rc, text


def expected_lines(eagain: int) -> list[str]:
    lines = ["PTHREAD begin n=4", "PTHREAD main-tls=0"]
    for idx in range(NTHREADS):
        lines.append(f"PTHREAD worker idx={idx} detach=0 self-eq=1 "
                     f"main-diff=1 tls={idx * 10 + 1} tls2={idx * 10 + 1}")
    lines.append(f"PTHREAD worker idx={NTHREADS} detach=1 self-eq=1 "
                 f"main-diff=1 tls={NTHREADS * 10 + 1} "
                 f"tls2={NTHREADS * 10 + 1}")
    for idx in range(NTHREADS + 1):
        lines.append(f"RA0 pthread idx={idx} mrptr_ok=1 slot_ok=1 hi_ok=1")
    lines += [f"RA0 pthread summary ok={NTHREADS} distinct={NTHREADS}",
              "RA0 pthread parent_same=1 mrptr_same=1"]
    for idx in range(NTHREADS):
        lines.append(f"PTHREAD join idx={idx} self-same=1 rc=0 "
                     f"ret=0x{0x100 + idx:x}")
    lines += ["PTHREAD detach rc=0",
              f"PTHREAD neg-eagain rc={eagain}",
              "PTHREAD end fails=0"]
    return lines


RAW_THREAD_RE = re.compile(
    r"^RA0 raw-thread tid=(-?\d+) wait=(\d+) sp_top=0x([0-9a-f]+) "
    r"news=0x([0-9a-f]+) ra0=0x([0-9a-f]+) mrptr=0x([0-9a-f]+) "
    r"racnt=(\d+) hi=0x([0-9a-f]+) ra_zero=(\d+) parent_same=(\d+) "
    r"top_slot=0x([0-9a-f]+) p_same=(\d+)$", re.MULTILINE)
RAW_FORK_RE = re.compile(
    r"^RA0 raw-fork tid=(-?\d+) wait=(\d+) status=(-?\d+) "
    r"child_eq_parent=(\d+) parent_same=(\d+) p_same=(\d+) "
    r"child_ra0=0x([0-9a-f]+) parent_ra0=0x([0-9a-f]+)$", re.MULTILINE)
RAW_NONTHREAD_RE = re.compile(
    r"^RA0 raw-nonthread tid=(-?\d+) wait=(\d+) status=(-?\d+) "
    r"child_eq_parent=(\d+) parent_same=(\d+) slot_kept=(\d+) "
    r"p_same=(\d+)$", re.MULTILINE)
RAW_UNALIGNED_RE = re.compile(
    r"^RA0 raw-unaligned rc=(-?\d+) slot_kept=(\d+)$", re.MULTILINE)
MEMRAS_SIZE = 0x10000
MEMRAS_GAP = 0x10010
RA0_MASK = (1 << 48) - 1


def judge_raw(tag: str, text: str, einval: int) -> list[tuple[str, str, str, bool]]:
    checks: list[tuple[str, str, str, bool]] = []
    rows = RAW_THREAD_RE.findall(text)
    checks.append((f"{tag}: raw-thread line count", 1, len(rows), len(rows) == 1))
    if rows:
        (tid, wait, top_s, news_s, ra0_s, mrptr_s, racnt_s, hi_s, ra_z,
         parent_same, slot_s, p_same) = rows[0]
        top, news = int(top_s, 16), int(news_s, 16)
        ra0, mrptr = int(ra0_s, 16), int(mrptr_s, 16)
        hi, slot = int(hi_s, 16), int(slot_s, 16)
        checks += [
            (f"{tag}: raw-thread tid > 0", True, int(tid) > 0, int(tid) > 0),
            (f"{tag}: raw-thread wait", "1", wait, wait == "1"),
            (f"{tag}: raw-thread news == sp_top - 0x10010",
             hex(top - MEMRAS_GAP), news_s,
             news == top - MEMRAS_GAP),
            (f"{tag}: raw-thread mrptr == sp_top - 8",
             hex(top - 8), mrptr_s, mrptr == top - 8),
            (f"{tag}: raw-thread ra0 == sp_top - 8", hex(top - 8), ra0_s,
             ra0 == top - 8),
            (f"{tag}: raw-thread ra0 RACNT == 0", "0", racnt_s, racnt_s == "0"),
            (f"{tag}: raw-thread ra0[63:54] == 0", "0x0", hi_s, hi == 0),
            (f"{tag}: raw-thread ra1..ra63 == 0", "1", ra_z, ra_z == "1"),
            (f"{tag}: raw-thread top slot == 0", "0x0", slot_s, slot == 0),
            (f"{tag}: raw-thread parent ra unchanged", "1", parent_same,
             parent_same == "1"),
            (f"{tag}: raw-thread parent C ra0 unchanged", "1", p_same,
             p_same == "1"),
        ]
    rows = RAW_FORK_RE.findall(text)
    checks.append((f"{tag}: raw-fork line count", 1, len(rows), len(rows) == 1))
    if rows:
        (tid, wait, status, eq, parent_same, p_same, cra0, pra0) = rows[0]
        cav, pav = int(cra0, 16), int(pra0, 16)
        checks += [
            (f"{tag}: raw-fork tid > 0", True, int(tid) > 0, int(tid) > 0),
            (f"{tag}: raw-fork wait", "1", wait, wait == "1"),
            (f"{tag}: raw-fork child exit status 0", "0", status, status == "0"),
            (f"{tag}: raw-fork child ra == parent ra", "1", eq, eq == "1"),
            (f"{tag}: raw-fork child ra0 == parent ra0", hex(pav), cra0,
             cav == pav),
            (f"{tag}: raw-fork parent ra0 has MRPTR", True, pav & RA0_MASK != 0,
             pav & RA0_MASK != 0),
            (f"{tag}: raw-fork parent ra unchanged", "1", parent_same,
             parent_same == "1"),
            (f"{tag}: raw-fork parent C ra0 unchanged", "1", p_same,
             p_same == "1"),
        ]
    rows = RAW_NONTHREAD_RE.findall(text)
    checks.append((f"{tag}: raw-nonthread line count", 1, len(rows),
                   len(rows) == 1))
    if rows:
        (tid, wait, status, eq, parent_same, kept, p_same) = rows[0]
        checks += [
            (f"{tag}: raw-nonthread tid > 0", True, int(tid) > 0,
             int(tid) > 0),
            (f"{tag}: raw-nonthread wait", "1", wait, wait == "1"),
            (f"{tag}: raw-nonthread child exit status 0", "0", status,
             status == "0"),
            (f"{tag}: raw-nonthread child ra == parent ra", "1", eq,
             eq == "1"),
            (f"{tag}: raw-nonthread top slot untouched", "1", kept,
             kept == "1"),
            (f"{tag}: raw-nonthread parent ra unchanged", "1", parent_same,
             parent_same == "1"),
            (f"{tag}: raw-nonthread parent C ra0 unchanged", "1", p_same,
             p_same == "1"),
        ]
    rows = RAW_UNALIGNED_RE.findall(text)
    checks.append((f"{tag}: raw-unaligned line count", 1, len(rows),
                   len(rows) == 1))
    if rows:
        rc_s, kept = rows[0]
        checks += [
            (f"{tag}: raw-unaligned rc == -EINVAL", str(-einval), rc_s,
             int(rc_s) == -einval),
            (f"{tag}: raw-unaligned top slot untouched", "1", kept,
             kept == "1"),
        ]
    return checks


def judge(tag: str, rc: int, text: str, eagain: int,
          einval: int) -> list[tuple[str, str, str, bool]]:
    checks: list[tuple[str, str, str, bool]] = []
    checks.append((f"{tag}: kernel ran /init as init", "present",
                   "present" if "Run /init as init process" in text else "absent",
                   "Run /init as init process" in text))
    checks.append((f"{tag}: PID 1 exit status is the program status", "0", str(rc),
                   rc == 0))
    for line in expected_lines(eagain):
        count = sum(1 for row in text.splitlines() if row.strip() == line)
        checks.append((f"{tag}: exact line {line!r}", 1, count, count == 1))
    bad = [line.strip() for line in text.splitlines()
           if re.search(r"(panic|Kernel panic|Attempted to kill init|"
                        r"BUG:|Oops|Segmentation fault|Illegal instruction|"
                        r"PTHREAD create-fail|PTHREAD barrier-init fail|"
                        r"PTHREAD end fails=[1-9])", line)]
    checks.append((f"{tag}: no failure text", [], bad, not bad))
    counts = len(re.findall(r"^PTHREAD worker idx=[0-3] ", text, re.M))
    checks.append((f"{tag}: {NTHREADS} worker lines present", NTHREADS, counts,
                   counts == NTHREADS))
    checks += judge_raw(tag, text, einval)
    return checks


def report(checks: list[tuple[str, str, str, bool]]) -> int:
    failed = 0
    for name, expected, actual, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} | 期望={expected} 实际={actual}")
        failed += 0 if ok else 1
    return failed


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--boots", type=int, default=1,
                        help="consecutive boots of the same image (default 1)")
    parser.add_argument("--no-boot", action="store_true",
                        help="build the image and assert the ELF, do not boot")
    parser.add_argument("--tag", default="run",
                        help="log-name prefix (one log per boot: <tag>-<n>.log)")
    args = parser.parse_args()

    try:
        manifest = build_image()
        if args.no_boot:
            print("m18_pthread_probe: PASS (image built; boots skipped)")
            return 0
        fails = 0
        for index in range(args.boots):
            tag = f"{args.tag}-{index + 1}"
            rc, text = boot(tag)
            checks = judge(tag, rc, text, manifest["eagain"],
                           manifest["einval"])
            bad = report(checks)
            print(f"[INFO] {tag}: qemu rc={rc}; "
                  f"{len(checks) - bad}/{len(checks)} checks passed; "
                  f"log {image_root() / 'log' / (tag + '.log')}")
            fails += bad
        if fails:
            print(f"m18_pthread_probe: FAIL ({fails} check(s) across "
                  f"{args.boots} boot(s))")
            return 1
        print(f"m18_pthread_probe: PASS ({args.boots}/{args.boots} boots)")
        return 0
    except SetupError as exc:
        print(f"m18_pthread_probe: SETUP ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
