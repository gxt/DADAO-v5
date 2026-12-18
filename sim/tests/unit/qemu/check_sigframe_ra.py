#!/usr/bin/env python3
"""QEMU probe: the signal frame saves/restores the RA group in logical order.

DADAO-21 / musl mcontext_t: `ucontext_t.uc_mcontext.regs.ra[0..63]` is the
logical RA register file.  The RAS ring buffer maps logical ra[n] through the
hidden ras_base, so the frame index must not be the physical array index.

The guest arms a SIGUSR1 handler, enters two nested calls (ras_base != 0),
writes distinct values into logical ra1/ra2/ra30 with `rd2ra`, and traps into
`kill(getpid(), SIGUSR1)` without another call.  The handler reads the frame's
logical ra1/ra2/ra30 and rewrites frame ra30; after sigreturn the guest reads
logical ra1/ra30 back with `ra2rd`.  All expectations are written in the C
probe from the frame ABI, never from QEMU.

Usage:
  check_sigframe_ra.py [--qemu PATH] [--work-dir DIR]
Exit code: 0 iff the guest program exited 0 and printed PASS.
"""

import argparse
import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
sys.path.insert(0, str(_REPO / "sim" / "tools" / "qemu"))
import user_mode_smoke as U  # noqa: E402

PROBE_C = r"""
#define _GNU_SOURCE
#include <signal.h>
#include <ucontext.h>
#include <unistd.h>
#include <stdio.h>

#define MAGIC1   0x1111222233334444UL
#define MAGIC2   0x2222333344445566UL
#define MAGIC30  0x3030303030303030UL
#define NEWVAL30 0x777788889999AAAAUL

static volatile unsigned long obs_frame1, obs_frame2, obs_frame30;
static volatile unsigned long obs_after1, obs_after30;
static volatile long obs_racnt;
static volatile int handler_ran;

static void handler(int sig, siginfo_t *si, void *vctx)
{
    ucontext_t *uc = (ucontext_t *)vctx;
    obs_frame1 = uc->uc_mcontext.regs.ra[1];
    obs_frame2 = uc->uc_mcontext.regs.ra[2];
    obs_frame30 = uc->uc_mcontext.regs.ra[30];
    obs_racnt = (uc->uc_mcontext.regs.ra[0] >> 48) & 0x3f;
    uc->uc_mcontext.regs.ra[30] = NEWVAL30;
    handler_ran = 1;
}

__attribute__((noinline)) static long trigger(long pid)
{
    register unsigned long k1 __asm__("rd20") = MAGIC1;
    register unsigned long k2 __asm__("rd21") = MAGIC2;
    register unsigned long k30 __asm__("rd22") = MAGIC30;
    register long pid_r __asm__("rd16") = pid;
    register long sig_r __asm__("rd17") = SIGUSR1;
    register long nr_r __asm__("rd15") = 129; /* SYS_kill */
    register long ret_r __asm__("rd8");
    __asm__ __volatile__(
        "rd2ra {ra1}, {rd20}\n\t"
        "rd2ra {ra2}, {rd21}\n\t"
        "rd2ra {ra30}, {rd22}\n\t"
        "trap cfx0, 0\n\t"
        : "=r"(ret_r)
        : "r"(k1), "r"(k2), "r"(k30), "r"(pid_r), "r"(sig_r), "r"(nr_r)
        : "rd20", "rd21", "rd22", "rd16", "rd17", "rd15", "memory");
    (void)ret_r;
    {
        register unsigned long out1 __asm__("rd4");
        register unsigned long out30 __asm__("rd5");
        __asm__ __volatile__(
            "ra2rd {rd4}, {ra1}\n\t"
            "ra2rd {rd5}, {ra30}"
            : "=r"(out1), "=r"(out30) :: "memory");
        obs_after1 = out1;
        obs_after30 = out30;
    }
    return 0;
}

__attribute__((noinline)) static long outer(long pid)
{
    long (*fn)(long) = trigger;
    long r = fn(pid);
    __asm__ __volatile__("" : : "r"(r) : "memory");
    return r;
}

int main(void)
{
    struct sigaction sa;
    long pid = getpid();
    sigemptyset(&sa.sa_mask);
    sa.sa_sigaction = handler;
    sa.sa_flags = SA_SIGINFO;
    if (sigaction(SIGUSR1, &sa, 0) != 0) { printf("sigaction fail\n"); return 10; }
    outer(pid);
    printf("ran=%d racnt=%ld frame1=%lx frame2=%lx frame30=%lx after1=%lx after30=%lx\n",
           handler_ran, obs_racnt, obs_frame1, obs_frame2, obs_frame30,
           obs_after1, obs_after30);
    if (!handler_ran) return 2;
    if (obs_frame1 != MAGIC1) return 3;
    if (obs_frame2 != MAGIC2) return 4;
    if (obs_frame30 != MAGIC30) return 5;
    if (obs_after1 != MAGIC1) return 6;
    if (obs_after30 != NEWVAL30) return 7;
    printf("PASS\n");
    return 0;
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qemu", default=str(
        U.ROOT / ".dadao" / "cross-toolchain" / "bin" / "qemu-dadao"))
    ap.add_argument("--work-dir", default=str(
        U.ROOT / ".work" / "test-artifacts" / "qemu-sigframe-ra"))
    args = ap.parse_args()

    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    env = U.toolchain_env()
    obj = U.compile_program("sigframe_ra", PROBE_C, work, env)
    elf = U.link_static("sigframe_ra", obj, work)
    r = U.run([args.qemu, elf], env=env, timeout=20)
    out = (r.stdout + r.stderr).decode(errors="replace")
    print(out.rstrip())
    ok = r.returncode == 0 and "PASS" in out.splitlines()
    print("[%s] sigframe_ra: rc=%d" % ("PASS" if ok else "FAIL", r.returncode))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
