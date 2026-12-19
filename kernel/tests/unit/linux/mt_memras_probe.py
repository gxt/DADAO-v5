#!/usr/bin/env python3
"""mt_memras_probe.py — kernel-state multithread MemRAS probe (QEMU Vast).

The K6 image runs a static musl program as PID 1 (``CONFIG_DADAO_K6_SHELL=y``,
probe pins off, the same slice the other Linux end-to-end probes use).  The
program exercises the thread-state MemRAS rules of ``sdd/spec/DADAO-21 §3.5``
(and the derived ``contract-abi`` thread section), independently of the
implementation:

  * every pthread worker — minimum usable stack (64 KiB), 128 KiB usable,
    default stack, and a custom ``pthread_attr_setstack`` block — reports its
    stack range from ``pthread_getattr_np``; the probe derives
    ``sp_top = stackaddr + stacksize + 0x10000`` and asserts the 64 KiB MemRAS
    ``[sp_top - 0x10000, sp_top)`` starts all-zero, is readable and writable
    over all 8192 slots, and does not overlap TLS or the usable stack;
  * a 96-deep alternating call chain (two distinct call sites, no recursive
    folding) inside each worker pushes the RegRAS into the MemRAS; at the leaf
    ``ra0`` must have ``RACNT == 63`` and ``MRPTR == sp_top - 8 - 8 * spills``
    with ``spills == base_racnt + REC_DEPTH - 63``; every spilled entry lives
    in ``[MRPTR, sp_top - 8)`` and carries a non-zero recursion count/return
    address; after unwind ``ra0`` returns to its pre-recursion RACNT/MRPTR,
    the top slot reads zero, and usable-stack sentinels are intact;
  * thread independence: each thread writes a private marker at the bottom of
    its own MemRAS, barriers switch between threads, and each thread verifies
    every peer marker, its own ``ra0.MRPTR`` and the parent thread's ``ra0``;
  * raw ``clone(CLONE_THREAD)`` with two different ``sp_top`` values captures
    the child's RA bank at its first instruction: ``RACNT == 0``,
    ``MRPTR == sp_top - 8``, ``ra0[63:54] == 0``, ``ra1..ra63 == 0``, the top
    slot zeroed, and the parent RA bank unchanged.

Expectations come from the spec contracts, not from the simulator: the stack
formula, 64 KiB MemRAS, ``sp_top = newsp + 0x10010``, C3b spill arithmetic and
D4b unwind restore, and the initial ``ra0`` values are stated in
``DADAO-21 §3.5`` / ``SimRISC-00 §2.4``.  The static ELF is asserted before
booting (ET_EXEC, EM_DADAO, no interpreter/dynamic section, one PT_TLS).

Exit status: 0 = built and every boot judged PASS; 1 = a check/boot FAILED;
2 = a setup/derivation input is missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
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
from userland.images.minifs import make_initramfs as newc             # noqa: E402
from kernel.tools.linux import paths as linux_paths                   # noqa: E402
from sim.tools.qemu import k0_boot_probe as k0                         # noqa: E402

TARGET = "dadao-unknown-elf"
JOBS = os.environ.get("JOBS", "32")
TIMEOUT_QEMU = int(os.environ.get("MTMP_QEMU_TIMEOUT", "180"))

NTHREADS = 4
REC_DEPTH = 96
PAGE = 0x10000
MEMRAS_SIZE = 0x10000
MEMRAS_GAP = 0x10010
CUSTOM_TOTAL = 3 * PAGE
CUSTOM_USABLE = CUSTOM_TOTAL - MEMRAS_SIZE

#: Every ``CONFIG_DADAO_*`` symbol of ``Kconfig.debug`` (``check-config-pins``
#: requires the key set to equal the Kconfig set); every probe off, K6 on.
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

#: The K6 continuation symbol lives in ``Kconfig`` (not ``Kconfig.debug``).
K6_SHELL_LINE = "CONFIG_DADAO_K6_SHELL=y"

PROBE_C = r"""
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/mman.h>

#define NTHREADS 4
#define PG 65536UL
#define MEMRAS_SIZE 0x10000UL
#define MEMRAS_GAP 0x10010UL
#define RA0_MASK ((1UL << 48) - 1)
#define REC_DEPTH 96
#define PREFILL 0xdeadbeefcafebabeUL
#define MARKER_BASE 0x4d54000000000000UL

static __thread int tls_v;
static pthread_barrier_t barrier1, barrier2, barrier3;
static unsigned long g_top[NTHREADS];
static unsigned long g_magic[NTHREADS];

struct warg {
    int idx;
    unsigned long want_addr;
    size_t want_total;
    size_t want_usable;
    pthread_t self;
    unsigned long sp_top, stackaddr, stacksize;
    unsigned long entry_ra0, base_ra0, post_ra0, after_barrier_ra0;
    unsigned long post_barrier2_ra0;
    unsigned long peak_ra0, peak_mrptr;
    unsigned long base_racnt, base_mrptr;
    unsigned long post_racnt, post_mrptr;
    unsigned long peak_racnt, spills, slots;
    unsigned long slot_lo, slot_hi;
    int layout_ok, mrptr_ok, hi_ok, memras_zero, memras_rw;
    int local_below, tls_outside, marker_ok, cross_ok, cross_ok2;
    int local_sentinel_ok, rec_slot_ok, rec_restore_ok;
    int top_slot_zero, top_slot_zero_after;
    int magic;
};

static inline unsigned long read_ra0(void)
{
    register unsigned long v __asm__("rd8");
    __asm__ __volatile__("ra2rd {rd8}, {ra0}" : "=r"(v) : : "memory");
    return v;
}

struct raw_res {
    unsigned long child[64];
    unsigned long parent_before[64];
    unsigned long parent_after[64];
    unsigned long done;
    unsigned int ctid;
};
_Static_assert(offsetof(struct raw_res, parent_before) == 512, "raw_res layout");
_Static_assert(offsetof(struct raw_res, parent_after) == 1024, "raw_res layout");
_Static_assert(offsetof(struct raw_res, done) == 1536, "raw_res layout");
_Static_assert(offsetof(struct raw_res, ctid) == 1544, "raw_res layout");

extern long raw_clone_probe(struct raw_res *out, void *newsp, void *ctid,
                            unsigned long flags);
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
    "  br.nz {rd8}?, [rb0, .Lmt_clone_parent]\n"
    "  set.rd rd14, 0\n"
    "  stm.o {ra0:ra62}, [rb4, rd14]\n"
    "  set.rd rd14, 504\n"
    "  stm.o {ra63:ra63}, [rb4, rd14]\n"
    "  set.rd rd14, 1\n"
    "  st.o rd14, [rb4, 1536]\n"
    "  set.rd rd16, 0\n"
    "  set.rd rd15, 93\n"
    "  trap cfx_umon, 0\n"
    ".Lmt_clone_park:\n"
    "  jump [rb0, .Lmt_clone_park]\n"
    ".Lmt_clone_parent:\n"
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

static int raw_wait(struct raw_res *res)
{
    int i;
    for (i = 0; i < 3000; i++) {
        if (*(volatile unsigned long *)&res->done == 1 &&
            *(volatile unsigned int *)&res->ctid == 0)
            return 1;
        usleep(1000);
    }
    return 0;
}

static void raw_tests(void)
{
    struct raw_res *res = mmap(0, PG, PROT_READ | PROT_WRITE,
                               MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    const unsigned long flags = CLONE_VM | CLONE_FS | CLONE_FILES |
        CLONE_SIGHAND | CLONE_THREAD | CLONE_SYSVSEM | CLONE_CHILD_CLEARTID;
    int k;

    if (res == MAP_FAILED) {
        printf("MT raw-fail mmap\n");
        return;
    }
    for (k = 0; k < 2; k++) {
        size_t msz = 2 * PG;
        void *stk = mmap(0, msz, PROT_READ | PROT_WRITE,
                         MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        unsigned long base, top, news, p0, p1, slot;
        unsigned long ra0, mrptr, racnt, hi;
        int ra_z = 1, i, wait_ok, parent_same, psame;
        long tid;

        if (stk == MAP_FAILED) {
            printf("MT raw-fail stack\n");
            return;
        }
        base = (unsigned long)stk;
        /* Two different sp_top values (page and page-4KiB tops). */
        top = base + msz - (k ? 0x1000UL : 0UL);
        news = top - MEMRAS_GAP;
        *(volatile unsigned long *)(top - 8) = PREFILL;
        raw_res_init(res);
        p0 = read_ra0();
        tid = raw_clone_probe(res, (void *)news, &res->ctid, flags);
        p1 = read_ra0();
        wait_ok = raw_wait(res);
        slot = *(volatile unsigned long *)(top - 8);
        ra0 = res->child[0];
        mrptr = ra0 & RA0_MASK;
        racnt = (ra0 >> 48) & 0x3fUL;
        hi = ra0 >> 54;
        for (i = 1; i < 64; i++)
            if (res->child[i])
                ra_z = 0;
        parent_same = memcmp(res->parent_before, res->parent_after,
                             sizeof(res->parent_before)) == 0;
        psame = p0 == p1;
        printf("MT raw idx=%d sp_top=0x%lx ra0=0x%lx mrptr=0x%lx racnt=%lu "
               "hi=0x%lx ra_zero=%d top_slot=0x%lx parent_same=%d "
               "p_same=%d tid_ok=%d wait=%d done=%lu\n",
               k, top, ra0, mrptr, racnt, hi, ra_z, slot, parent_same,
               psame, tid > 0 ? 1 : 0, wait_ok,
               *(volatile unsigned long *)&res->done);
        munmap(stk, msz);
    }
    munmap(res, PG);
}

static volatile unsigned long rec_sink;

#define MT_CAPTURE_PEAK(a)                                                    \
    do {                                                                      \
        unsigned long ra0_ = read_ra0();                                      \
        volatile unsigned long *slots_ =                                      \
            (volatile unsigned long *)((a)->sp_top - MEMRAS_SIZE);            \
        unsigned long count_ = 0, ok_ = 1, lo_ = ~0UL, hi_ = 0;               \
        int j_;                                                               \
        (a)->peak_ra0 = ra0_;                                                 \
        (a)->peak_racnt = (ra0_ >> 48) & 0x3fUL;                              \
        (a)->peak_mrptr = ra0_ & RA0_MASK;                                    \
        for (j_ = 1; j_ < (int)(MEMRAS_SIZE / 8); j_++) {                     \
            unsigned long v_ = slots_[j_];                                    \
            if (v_ != 0) {                                                    \
                unsigned long addr_ = (a)->sp_top - MEMRAS_SIZE +             \
                    8UL * (unsigned long)j_;                                  \
                count_++;                                                     \
                if ((v_ >> 48) == 0 || (v_ & RA0_MASK) == 0)                  \
                    ok_ = 0;                                                  \
                if (addr_ < lo_)                                              \
                    lo_ = addr_;                                              \
                if (addr_ > hi_)                                              \
                    hi_ = addr_;                                              \
            }                                                                 \
        }                                                                     \
        (a)->slots = count_;                                                  \
        (a)->slot_lo = lo_;                                                   \
        (a)->slot_hi = hi_;                                                   \
        (a)->rec_slot_ok = ok_;                                               \
    } while (0)

__attribute__((noinline)) static unsigned long rec_b(struct warg *a, int depth,
                                                     unsigned long tag);

__attribute__((noinline)) static unsigned long rec_a(struct warg *a, int depth,
                                                     unsigned long tag)
{
    volatile unsigned char local[64];
    int i;
    unsigned long r;

    for (i = 0; i < 64; i++)
        local[i] = (unsigned char)(tag + (unsigned long)i);
    if (depth == 0) {
        MT_CAPTURE_PEAK(a);
        r = tag;
    } else {
        r = rec_b(a, depth - 1, tag + 1);
    }
    for (i = 0; i < 64; i++)
        if (local[i] != (unsigned char)(tag + (unsigned long)i))
            a->local_sentinel_ok = 0;
    rec_sink = local[3];
    return r;
}

__attribute__((noinline)) static unsigned long rec_b(struct warg *a, int depth,
                                                     unsigned long tag)
{
    volatile unsigned char local[64];
    int i;
    unsigned long r;

    for (i = 0; i < 64; i++)
        local[i] = (unsigned char)(tag + (unsigned long)i + 7);
    if (depth == 0) {
        MT_CAPTURE_PEAK(a);
        r = tag;
    } else {
        r = rec_a(a, depth - 1, tag + 1);
    }
    for (i = 0; i < 64; i++)
        if (local[i] != (unsigned char)(tag + (unsigned long)i + 7))
            a->local_sentinel_ok = 0;
    rec_sink = local[4];
    return r;
}

static void *worker(void *p)
{
    struct warg *a = p;
    pthread_attr_t attr;
    void *stkaddr = 0;
    size_t stksize = 0;
    volatile unsigned long *slots;
    volatile unsigned long slot_probe;
    unsigned long local_addr;
    unsigned long tls_addr;
    volatile unsigned char guardbuf[256];
    unsigned long ra0, base;
    int i, j, z, rw, ok;

    a->entry_ra0 = read_ra0();
    (void)pthread_getattr_np(pthread_self(), &attr);
    (void)pthread_attr_getstack(&attr, &stkaddr, &stksize);
    a->stackaddr = (unsigned long)stkaddr;
    a->stacksize = stksize;
    a->sp_top = a->stackaddr + a->stacksize + MEMRAS_SIZE;
    a->self = pthread_self();
    a->magic = (int)(0x5a00 + a->idx);

    base = a->sp_top - MEMRAS_SIZE;
    a->layout_ok = 1;
    if (a->sp_top & 15)
        a->layout_ok = 0;
    if (a->stacksize < 65536UL || (a->stacksize & 15))
        a->layout_ok = 0;
    if (a->want_addr && a->stackaddr != a->want_addr)
        a->layout_ok = 0;
    if (a->want_total && a->sp_top != a->want_addr + a->want_total)
        a->layout_ok = 0;
    if (a->want_usable && a->stacksize != a->want_usable)
        a->layout_ok = 0;

    ra0 = a->entry_ra0;
    a->mrptr_ok = (ra0 & RA0_MASK) == (a->sp_top - 8);
    a->hi_ok = (ra0 >> 54) == 0;
    a->top_slot_zero = *(volatile unsigned long *)(a->sp_top - 8) == 0;

    slots = (volatile unsigned long *)base;
    z = 1;
    for (i = 0; i < (int)(MEMRAS_SIZE / 8); i++)
        if (slots[i] != 0)
            z = 0;
    a->memras_zero = z;

    rw = 1;
    for (i = 0; i < (int)(MEMRAS_SIZE / 8); i++)
        slots[i] = 0x5a5a000000000000UL ^
                   ((unsigned long)i * 0x9e3779b97f4a7c15UL);
    for (i = 0; i < (int)(MEMRAS_SIZE / 8); i++)
        if (slots[i] != (0x5a5a000000000000UL ^
                         ((unsigned long)i * 0x9e3779b97f4a7c15UL)))
            rw = 0;
    for (i = 0; i < (int)(MEMRAS_SIZE / 8); i++)
        slots[i] = 0;
    a->memras_rw = rw;

    slots[0] = MARKER_BASE | (unsigned long)a->idx;
    g_top[a->idx] = a->sp_top;
    g_magic[a->idx] = slots[0];

    for (i = 0; i < 256; i++)
        guardbuf[i] = (unsigned char)(0xa0 + i);
    a->local_sentinel_ok = 1;

    slot_probe = 0;
    local_addr = (unsigned long)&slot_probe;
    tls_addr = (unsigned long)&tls_v;
    tls_v = a->idx * 3 + 1;
    a->local_below = (local_addr >= a->stackaddr &&
                      local_addr < base) ? 1 : 0;
    a->tls_outside = !(tls_addr >= base && tls_addr < a->sp_top);

    pthread_barrier_wait(&barrier1);

    a->after_barrier_ra0 = read_ra0();
    ok = 1;
    for (j = 0; j < NTHREADS; j++) {
        if (*(volatile unsigned long *)(g_top[j] - MEMRAS_SIZE) !=
            g_magic[j])
            ok = 0;
    }
    a->cross_ok = ok;
    a->marker_ok = slots[0] == (MARKER_BASE | (unsigned long)a->idx);

    a->base_ra0 = read_ra0();
    a->base_racnt = (a->base_ra0 >> 48) & 0x3fUL;
    a->base_mrptr = a->base_ra0 & RA0_MASK;
    (void)rec_a(a, REC_DEPTH - 1, 1);
    a->post_ra0 = read_ra0();
    a->post_racnt = (a->post_ra0 >> 48) & 0x3fUL;
    a->post_mrptr = a->post_ra0 & RA0_MASK;
    a->spills = (a->peak_mrptr <= a->sp_top - 8) ?
        ((a->sp_top - 8) - a->peak_mrptr) / 8 : 0;
    /* C3b spills the oldest entries (including the pre-recursion ones) to
     * MemRAS; after unwinding REC_DEPTH entries the base_racnt remaining
     * entries are in MemRAS (D4b), RACNT == 0 and MRPTR points at the oldest
     * spilled entry: sp_top - 8 - 8 * base_racnt. */
    a->rec_restore_ok = (a->post_racnt == 0 &&
                         a->post_mrptr == a->sp_top - 8 - 8 * a->base_racnt)
                        ? 1 : 0;
    a->top_slot_zero_after =
        *(volatile unsigned long *)(a->sp_top - 8) == 0;
    for (i = 0; i < 256; i++)
        if (guardbuf[i] != (unsigned char)(0xa0 + i))
            a->local_sentinel_ok = 0;
    if (slots[0] != (MARKER_BASE | (unsigned long)a->idx))
        a->marker_ok = 0;

    pthread_barrier_wait(&barrier2);
    a->post_barrier2_ra0 = read_ra0();
    ok = 1;
    for (j = 0; j < NTHREADS; j++) {
        if (*(volatile unsigned long *)(g_top[j] - MEMRAS_SIZE) !=
            g_magic[j])
            ok = 0;
    }
    a->cross_ok2 = ok;
    /* Keep every peer's stack mapped until all cross-marker reads finish. */
    pthread_barrier_wait(&barrier3);

    printf("MT worker idx=%d sp_top=0x%lx stackaddr=0x%lx stacksize=0x%lx "
           "entry_ra0=0x%lx entry_mrptr=0x%lx entry_hi=0x%lx "
           "layout=%d mrptr_ok=%d hi_ok=%d top_slot_zero=%d "
           "memras_zero=%d memras_rw=%d local_below=%d tls_outside=%d "
           "marker_ok=%d cross_ok=%d cross_ok2=%d "
           "base_racnt=%lu base_mrptr=0x%lx peak_racnt=%lu "
           "peak_mrptr=0x%lx spills=%lu slots=%lu slot_lo=0x%lx "
           "slot_hi=0x%lx rec_slot_ok=%d rec_restore_ok=%d "
           "post_racnt=%lu post_mrptr=0x%lx after_barrier_mrptr=0x%lx "
           "post_barrier2_mrptr=0x%lx top_slot_zero_after=%d "
           "local_sentinel_ok=%d magic=%d\n",
           a->idx, a->sp_top, a->stackaddr, a->stacksize,
           a->entry_ra0, a->entry_ra0 & RA0_MASK, a->entry_ra0 >> 54,
           a->layout_ok, a->mrptr_ok, a->hi_ok, a->top_slot_zero,
           a->memras_zero, a->memras_rw, a->local_below, a->tls_outside,
           a->marker_ok, a->cross_ok, a->cross_ok2,
           a->base_racnt, a->base_mrptr, a->peak_racnt, a->peak_mrptr,
           a->spills, a->slots, a->slot_lo, a->slot_hi,
           a->rec_slot_ok, a->rec_restore_ok, a->post_racnt,
           a->post_mrptr, a->after_barrier_ra0 & RA0_MASK,
           a->post_barrier2_ra0 & RA0_MASK, a->top_slot_zero_after,
           a->local_sentinel_ok, a->magic);
    return 0;
}

int main(void)
{
    struct warg args[NTHREADS];
    pthread_t tids[NTHREADS];
    pthread_attr_t attr;
    void *custom;
    unsigned long main_before, main_after;
    int i, j, distinct = 0, fails = 0;

    setvbuf(stdout, 0, _IONBF, 0);
    main_before = read_ra0();
    printf("MT begin n=%d depth=%d pg=0x%lx memras=0x%lx gap=0x%lx\n",
           NTHREADS, REC_DEPTH, (unsigned long)PG,
           (unsigned long)MEMRAS_SIZE, (unsigned long)MEMRAS_GAP);

    if (pthread_barrier_init(&barrier1, 0, NTHREADS + 1) ||
        pthread_barrier_init(&barrier2, 0, NTHREADS + 1) ||
        pthread_barrier_init(&barrier3, 0, NTHREADS + 1)) {
        printf("MT barrier-init fail\n");
        return 2;
    }
    memset(args, 0, sizeof(args));
    for (i = 0; i < NTHREADS; i++)
        args[i].idx = i;

    /* idx 0: explicit minimum usable stack (64 KiB). */
    if (pthread_attr_init(&attr) ||
        pthread_attr_setstacksize(&attr, 65536UL)) {
        printf("MT attr-fail idx=0\n");
        return 2;
    }
    args[0].want_usable = 65536UL;
    if (pthread_create(&tids[0], &attr, worker, &args[0])) {
        printf("MT create-fail idx=0\n");
        return 2;
    }
    pthread_attr_destroy(&attr);

    /* idx 1: 128 KiB usable stack (setstacksize). */
    if (pthread_attr_init(&attr) ||
        pthread_attr_setstacksize(&attr, 131072UL)) {
        printf("MT attr-fail idx=1\n");
        return 2;
    }
    args[1].want_usable = 131072UL;
    if (pthread_create(&tids[1], &attr, worker, &args[1])) {
        printf("MT create-fail idx=1\n");
        return 2;
    }
    pthread_attr_destroy(&attr);

    /* idx 2: default stack. */
    if (pthread_create(&tids[2], 0, worker, &args[2])) {
        printf("MT create-fail idx=2\n");
        return 2;
    }

    /* idx 3: custom block [base, base + 3 pages), usable 128 KiB. */
    custom = mmap(0, 3 * PG, PROT_READ | PROT_WRITE,
                  MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (custom == MAP_FAILED) {
        printf("MT custom-mmap fail\n");
        return 2;
    }
    printf("MT custom base=0x%lx total=0x%lx usable=0x%lx\n",
           (unsigned long)custom, (unsigned long)(3 * PG),
           (unsigned long)(3 * PG - MEMRAS_SIZE));
    if (pthread_attr_init(&attr) ||
        pthread_attr_setstack(&attr, custom, 3 * PG)) {
        printf("MT attr-fail idx=3\n");
        return 2;
    }
    args[3].want_addr = (unsigned long)custom;
    args[3].want_total = 3 * PG;
    args[3].want_usable = 3 * PG - MEMRAS_SIZE;
    if (pthread_create(&tids[3], &attr, worker, &args[3])) {
        printf("MT create-fail idx=3\n");
        return 2;
    }
    pthread_attr_destroy(&attr);

    pthread_barrier_wait(&barrier1);
    pthread_barrier_wait(&barrier2);
    pthread_barrier_wait(&barrier3);

    for (i = 0; i < NTHREADS; i++)
        pthread_join(tids[i], 0);

    main_after = read_ra0();
    for (i = 0; i < NTHREADS; i++) {
        int seen = 0;
        for (j = 0; j < i; j++)
            if (args[j].sp_top == args[i].sp_top)
                seen = 1;
        if (!seen && args[i].sp_top)
            distinct++;
    }
    printf("MT main parent_same=%d main_mrptr_ok=%d\n",
           main_before == main_after ? 1 : 0,
           (main_before & RA0_MASK) == (main_after & RA0_MASK) ? 1 : 0);
    printf("MT summary workers=%d distinct=%d\n", NTHREADS, distinct);

    raw_tests();
    (void)rec_sink;
    for (i = 0; i < NTHREADS; i++)
        if (args[i].magic != 0x5a00 + i)
            fails++;
    printf("MT end fails=%d\n", fails);
    return fails ? 1 : 0;
}
"""


class SetupError(RuntimeError):
    """Missing prerequisite (exit 2)."""


def image_root() -> Path:
    return linux_paths.linux_build_dir().parent / "mt-memras-image"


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
    src = build_root() / "mt_init.c"
    obj = build_root() / "mt_init.o"
    elf = build_root() / "mt_init"
    src.write_text(PROBE_C)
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
    m = re.search(r'^CONFIG_INITRAMFS_SOURCE="([^"]*)"',
                  config.read_text(encoding="utf-8"), re.M)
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
    }
    (image_dir() / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"[INFO] image: /init sha256={manifest['program']['sha256'][:12]} "
          f"cpio sha256={manifest['cpio']['sha256'][:12]}")
    return manifest


def firmware() -> str:
    k0.load_contract()
    if not k0.ABI:
        raise SetupError("the boot contract is empty — cannot build the bootrom")
    scratch = image_root() / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    return k0.build_firmware(str(scratch / "bootrom"), name="bootrom_mtmp.bin")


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


KW_RE = re.compile(r"(\w+)=([0-9a-fA-Fx]+)")
WORKER_RE = re.compile(r"^MT worker (.*)$", re.MULTILINE)
RAW_RE = re.compile(r"^MT raw (.*)$", re.MULTILINE)
CUSTOM_RE = re.compile(r"^MT custom base=0x([0-9a-f]+) total=0x([0-9a-f]+) ",
                       re.MULTILINE)
MAIN_RE = re.compile(r"^MT main parent_same=(\d+) main_mrptr_ok=(\d+)$", re.MULTILINE)
SUMMARY_RE = re.compile(r"^MT summary workers=(\d+) distinct=(\d+)$", re.MULTILINE)
END_RE = re.compile(r"^MT end fails=(\d+)$", re.MULTILINE)


def parse_kw(line: str) -> dict[str, int]:
    return {k: int(v, 0) for k, v in KW_RE.findall(line)}


def judge(tag: str, rc: int, text: str) -> list[tuple[str, str, str, bool]]:
    checks: list[tuple[str, str, str, bool]] = []
    checks.append((f"{tag}: kernel ran /init as init", "present",
                   "present" if "Run /init as init process" in text else "absent",
                   "Run /init as init process" in text))
    checks.append((f"{tag}: PID 1 exit status is the program status", "0",
                   str(rc), rc == 0))
    checks.append((f"{tag}: MT begin line", 1,
                   len(re.findall(r"^MT begin ", text, re.M)),
                   len(re.findall(r"^MT begin ", text, re.M)) == 1))

    cm = CUSTOM_RE.search(text)
    checks.append((f"{tag}: custom stack base/total line", 1,
                   len(re.findall(r"^MT custom base=", text, re.M)),
                   cm is not None))
    custom_base = int(cm.group(1), 16) if cm else 0

    workers = [parse_kw(m.group(1)) for m in WORKER_RE.finditer(text)]
    checks.append((f"{tag}: worker line count", NTHREADS, len(workers),
                   len(workers) == NTHREADS))
    by_idx = {w.get("idx"): w for w in workers if "idx" in w}
    for idx in range(NTHREADS):
        w = by_idx.get(idx)
        if w is None:
            checks.append((f"{tag}: worker idx {idx} present", True, False, False))
            continue
        sp_top = w.get("sp_top", 0)
        stackaddr = w.get("stackaddr", 0)
        stacksize = w.get("stacksize", 0)
        base_mrptr = w.get("base_mrptr", 0)
        peak_mrptr = w.get("peak_mrptr", 0)
        base_racnt = w.get("base_racnt", 0)
        expected_spills = base_racnt + REC_DEPTH - 63 if base_racnt + REC_DEPTH >= 63 else 0
        checks += [
            (f"{tag}: w{idx} sp_top 16-byte aligned", 0, sp_top & 15,
             (sp_top & 15) == 0),
            (f"{tag}: w{idx} sp_top == stackaddr+stacksize+0x10000",
             hex(stackaddr + stacksize + MEMRAS_SIZE), hex(sp_top),
             sp_top == stackaddr + stacksize + MEMRAS_SIZE),
            (f"{tag}: w{idx} usable stack >= 64 KiB", 65536,
             stacksize, stacksize >= 65536),
            (f"{tag}: w{idx} layout", 1, w.get("layout", 0),
             w.get("layout") == 1),
            (f"{tag}: w{idx} entry MRPTR == sp_top - 8",
             hex(sp_top - 8), hex(w.get("entry_mrptr", 0)),
             w.get("entry_mrptr") == sp_top - 8),
            (f"{tag}: w{idx} entry ra0[63:54] == 0", 0,
             w.get("entry_hi", -1), w.get("entry_hi") == 0),
            (f"{tag}: w{idx} mrptr_ok/hi_ok", "1/1",
             f"{w.get('mrptr_ok')}/{w.get('hi_ok')}",
             w.get("mrptr_ok") == 1 and w.get("hi_ok") == 1),
            (f"{tag}: w{idx} top slot zero at entry", 1,
             w.get("top_slot_zero", 0), w.get("top_slot_zero") == 1),
            (f"{tag}: w{idx} MemRAS initially all zero", 1,
             w.get("memras_zero", 0), w.get("memras_zero") == 1),
            (f"{tag}: w{idx} MemRAS all 8192 slots readable/writable", 1,
             w.get("memras_rw", 0), w.get("memras_rw") == 1),
            (f"{tag}: w{idx} local below MemRAS in usable stack", 1,
             w.get("local_below", 0), w.get("local_below") == 1),
            (f"{tag}: w{idx} TLS outside MemRAS", 1,
             w.get("tls_outside", 0), w.get("tls_outside") == 1),
            (f"{tag}: w{idx} marker unchanged own/cross", "1/1/1",
             f"{w.get('marker_ok')}/{w.get('cross_ok')}/{w.get('cross_ok2')}",
             w.get("marker_ok") == 1 and w.get("cross_ok") == 1
             and w.get("cross_ok2") == 1),
            (f"{tag}: w{idx} base MRPTR == sp_top - 8", hex(sp_top - 8),
             hex(base_mrptr), base_mrptr == sp_top - 8),
            (f"{tag}: w{idx} base RACNT + depth needs MemRAS", True,
             base_racnt + REC_DEPTH > 63, base_racnt + REC_DEPTH > 63),
            (f"{tag}: w{idx} peak RACNT == 63", 63, w.get("peak_racnt", -1),
             w.get("peak_racnt") == 63),
            (f"{tag}: w{idx} spill count == base_racnt+96-63",
             expected_spills, w.get("spills", -1),
             w.get("spills") == expected_spills),
            (f"{tag}: w{idx} peak MRPTR == sp_top-8-8*spills",
             hex(sp_top - 8 - 8 * expected_spills), hex(peak_mrptr),
             peak_mrptr == sp_top - 8 - 8 * expected_spills),
            (f"{tag}: w{idx} spilled slots count", expected_spills,
             w.get("slots", -1), w.get("slots") == expected_spills),
            (f"{tag}: w{idx} spilled slots in [MRPTR, sp_top-8)",
             f"{hex(peak_mrptr)}..{hex(sp_top - 16)}",
             f"{hex(w.get('slot_lo', 0))}..{hex(w.get('slot_hi', 0))}",
             w.get("slot_lo") == peak_mrptr and
             w.get("slot_hi") == (sp_top - 16 if expected_spills else 0)),
            (f"{tag}: w{idx} spilled entries valid", 1,
             w.get("rec_slot_ok", 0), w.get("rec_slot_ok") == 1),
            (f"{tag}: w{idx} ra0 post-unwind (base entries in MemRAS)",
             f"0/{hex(sp_top - 8 - 8 * base_racnt)}",
             f"{w.get('post_racnt')}/{hex(w.get('post_mrptr', 0))}",
             w.get("rec_restore_ok") == 1 and
             w.get("post_racnt") == 0 and
             w.get("post_mrptr") == sp_top - 8 - 8 * base_racnt),
            (f"{tag}: w{idx} top slot zero after unwind", 1,
             w.get("top_slot_zero_after", 0),
             w.get("top_slot_zero_after") == 1),
            (f"{tag}: w{idx} usable-stack sentinels intact", 1,
             w.get("local_sentinel_ok", 0),
             w.get("local_sentinel_ok") == 1),
            (f"{tag}: w{idx} MRPTR across barriers (pre-rec / post-unwind)",
             f"{hex(sp_top - 8)}/{hex(sp_top - 8 - 8 * base_racnt)}",
             f"{hex(w.get('after_barrier_mrptr', 0))}/"
             f"{hex(w.get('post_barrier2_mrptr', 0))}",
             w.get("after_barrier_mrptr") == sp_top - 8 and
             w.get("post_barrier2_mrptr") == sp_top - 8 - 8 * base_racnt),
        ]
        if idx == 0:
            checks.append((f"{tag}: w0 setstacksize 64 KiB usable",
                           65536, stacksize, stacksize == 65536))
        elif idx == 1:
            checks.append((f"{tag}: w1 setstacksize 128 KiB usable",
                           131072, stacksize, stacksize == 131072))
        elif idx == 3:
            checks.append((f"{tag}: w3 custom base", hex(custom_base),
                           hex(stackaddr), stackaddr == custom_base))
            checks.append((f"{tag}: w3 custom sp_top == base+0x30000",
                           hex(custom_base + CUSTOM_TOTAL), hex(sp_top),
                           sp_top == custom_base + CUSTOM_TOTAL))
            checks.append((f"{tag}: w3 custom usable == 0x20000",
                           CUSTOM_USABLE, stacksize,
                           stacksize == CUSTOM_USABLE))

    sp_tops = [w.get("sp_top") for w in workers if w.get("sp_top")]
    checks.append((f"{tag}: worker sp_top pairwise distinct", len(sp_tops),
                   len(set(sp_tops)), len(set(sp_tops)) == len(sp_tops) and
                   len(sp_tops) == NTHREADS))

    mm = MAIN_RE.search(text)
    checks.append((f"{tag}: main ra0 unchanged", "1/1",
                   f"{mm.group(1)}/{mm.group(2)}" if mm else "missing",
                   bool(mm) and mm.group(1) == "1" and mm.group(2) == "1"))
    sm = SUMMARY_RE.search(text)
    checks.append((f"{tag}: summary workers/distinct", f"{NTHREADS}/{NTHREADS}",
                   f"{sm.group(1)}/{sm.group(2)}" if sm else "missing",
                   bool(sm) and int(sm.group(1)) == NTHREADS and
                   int(sm.group(2)) == NTHREADS))

    raws = [parse_kw(m.group(1)) for m in RAW_RE.finditer(text)]
    checks.append((f"{tag}: raw clone line count", 2, len(raws), len(raws) == 2))
    for idx, r in enumerate(raws):
        sp_top = r.get("sp_top", 0)
        ra0 = r.get("ra0", 0)
        checks += [
            (f"{tag}: raw{idx} mrptr == sp_top - 8", hex(sp_top - 8),
             hex(r.get("mrptr", 0)), r.get("mrptr") == sp_top - 8),
            (f"{tag}: raw{idx} ra0 == sp_top - 8 (RACNT=0, MRPTR)",
             hex(sp_top - 8), hex(ra0), ra0 == sp_top - 8),
            (f"{tag}: raw{idx} RACNT == 0", 0, r.get("racnt", -1),
             r.get("racnt") == 0),
            (f"{tag}: raw{idx} ra0[63:54] == 0", 0, r.get("hi", -1),
             r.get("hi") == 0),
            (f"{tag}: raw{idx} ra1..ra63 all zero", 1, r.get("ra_zero", 0),
             r.get("ra_zero") == 1),
            (f"{tag}: raw{idx} top slot zeroed", 0, r.get("top_slot", -1),
             r.get("top_slot") == 0),
            (f"{tag}: raw{idx} parent RA unchanged", 1, r.get("parent_same", 0),
             r.get("parent_same") == 1),
            (f"{tag}: raw{idx} parent C ra0 unchanged", 1, r.get("p_same", 0),
             r.get("p_same") == 1),
            (f"{tag}: raw{idx} child completed", "1/1/1",
             f"{r.get('tid_ok')}/{r.get('wait')}/{r.get('done')}",
             r.get("tid_ok") == 1 and r.get("wait") == 1
             and r.get("done") == 1),
        ]
    if len(raws) == 2:
        checks.append((f"{tag}: raw sp_top values distinct", True,
                       raws[0].get("sp_top") != raws[1].get("sp_top"),
                       raws[0].get("sp_top") != raws[1].get("sp_top")))
        checks.append((f"{tag}: raw0 sp_top is page-aligned top",
                       True, (raws[0].get("sp_top", 0) & 0xffff) == 0,
                       (raws[0].get("sp_top", 0) & 0xffff) == 0))
        checks.append((f"{tag}: raw1 sp_top is page-4 KiB top",
                       True, (raws[1].get("sp_top", 0) & 0xffff) == 0xf000,
                       (raws[1].get("sp_top", 0) & 0xffff) == 0xf000))

    em = END_RE.search(text)
    checks.append((f"{tag}: MT end fails=0", 0,
                   em.group(1) if em else "missing",
                   bool(em) and em.group(1) == "0"))
    bad = [line.strip() for line in text.splitlines()
           if re.search(r"(panic|Kernel panic|Attempted to kill init|"
                        r"BUG:|Oops|Segmentation fault|Illegal instruction|"
                        r"MT create-fail|MT attr-fail|MT raw-fail|"
                        r"MT end fails=[1-9])", line)]
    checks.append((f"{tag}: no failure text", [], bad, not bad))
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
        build_image()
        if args.no_boot:
            print("mt_memras_probe: PASS (image built; boots skipped)")
            return 0
        fails = 0
        for index in range(args.boots):
            tag = f"{args.tag}-{index + 1}"
            rc, text = boot(tag)
            checks = judge(tag, rc, text)
            bad = report(checks)
            print(f"[INFO] {tag}: qemu rc={rc}; "
                  f"{len(checks) - bad}/{len(checks)} checks passed; "
                  f"log {image_root() / 'log' / (tag + '.log')}")
            fails += bad
        if fails:
            print(f"mt_memras_probe: FAIL ({fails} check(s) across "
                  f"{args.boots} boot(s))")
            return 1
        print(f"mt_memras_probe: PASS ({args.boots}/{args.boots} boots)")
        return 0
    except SetupError as exc:
        print(f"mt_memras_probe: SETUP ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
