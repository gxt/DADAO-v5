#!/usr/bin/env python3
"""QEMU probe: PI futex ops keep the guest futex word in target byte order.

Linux futex(2) PI operations (FUTEX_LOCK_PI / LOCK_PI2 / TRYLOCK_PI /
UNLOCK_PI) keep the owner TID and the FUTEX_WAITERS/FUTEX_OWNER_DIED flags in
the 32-bit futex word.  The word is guest ABI memory: a big-endian guest must
always see the target-order image, including while a waiter is blocked in a
contended LOCK_PI.  The probe exercises uncontended lock/relock/unlock,
non-owner unlock, trylock, contention with the waiter parked on the word,
timeout, and checks the word's numeric owner/flags from the guest while
blocked.  Expectations come from the Linux futex(2) contract, not from QEMU.

Usage:
  check_pi_futex.py [--qemu PATH] [--work-dir DIR] [--mode private|shared]
Exit code: 0 iff the guest program exited 0 and SUMMARY reports fails=0.
"""

import argparse
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
sys.path.insert(0, str(_REPO / "sim" / "tools" / "qemu"))
import user_mode_smoke as U  # noqa: E402

PROBE_C = r'''
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

#define SYS_FUTEX_NR SYS_futex
#define FUTEX_WAIT 0
#define FUTEX_WAKE 1
#define FUTEX_LOCK_PI 6
#define FUTEX_UNLOCK_PI 7
#define FUTEX_TRYLOCK_PI 8
#define FUTEX_WAIT_BITSET 9
#define FUTEX_PRIVATE_FLAG 128
#define FUTEX_WAITERS 0x80000000u
#define FUTEX_TID_MASK 0x3fffffffu

static long f_futex(uint32_t *uaddr, long op, long val, void *slot4,
                    uint32_t *uaddr2, long val3)
{
    return syscall(SYS_FUTEX_NR, (void *)uaddr, op, val, slot4,
                   (void *)uaddr2, val3);
}

static long now_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000L + ts.tv_nsec / 1000000L;
}

static long wait_flag(volatile int *flag, long timeout_ms)
{
    long end = now_ms() + timeout_ms;
    while (now_ms() < end) {
        if (__atomic_load_n(flag, __ATOMIC_SEQ_CST))
            return 1;
        struct timespec ts = {0, 1000000L};
        nanosleep(&ts, 0);
    }
    return __atomic_load_n(flag, __ATOMIC_SEQ_CST) != 0;
}

static int fails, checks;
static void check(const char *name, int ok, long want, long got)
{
    checks++;
    printf("%s %s want=%ld got=%ld\n", ok ? "PASS" : "FAIL", name, want, got);
    if (!ok) fails++;
}

static volatile int waiter_ready, waiter_returned, waiter_locked, waiter_done;
static volatile long waiter_tid, waiter_ret, waiter_unlock_ret;
static volatile int waiter_owner_ok;
static uint32_t pi_word __attribute__((aligned(4)));

static void *waiter(void *arg)
{
    long priv = (long)arg;
    long op = FUTEX_LOCK_PI | priv;
    waiter_tid = syscall(SYS_gettid);
    __atomic_store_n(&waiter_ready, 1, __ATOMIC_SEQ_CST);
    long r = f_futex(&pi_word, op, 0, 0, 0, 0);
    waiter_ret = r;
    if (r == 0) {
        uint32_t w = __atomic_load_n(&pi_word, __ATOMIC_SEQ_CST);
        waiter_owner_ok = ((w & FUTEX_TID_MASK) == (uint32_t)waiter_tid);
        __atomic_store_n(&waiter_locked, 1, __ATOMIC_SEQ_CST);
        struct timespec ts = {0, 200000000L};
        nanosleep(&ts, 0);
        long ur = f_futex(&pi_word, FUTEX_UNLOCK_PI | priv, 0, 0, 0, 0);
        waiter_unlock_ret = ur;
    }
    __atomic_store_n(&waiter_returned, 1, __ATOMIC_SEQ_CST);
    __atomic_store_n(&waiter_done, 1, __ATOMIC_SEQ_CST);
    return 0;
}

static void *timeout_waiter(void *arg)
{
    long priv = (long)arg;
    struct timespec at;
    long tid;
    clock_gettime(CLOCK_REALTIME, &at);
    at.tv_nsec += 100000000L;
    if (at.tv_nsec >= 1000000000L) { at.tv_sec++; at.tv_nsec -= 1000000000L; }
    tid = syscall(SYS_gettid);
    waiter_tid = tid;
    waiter_ret = 9999;
    waiter_ready = 1;
    long r = f_futex(&pi_word, FUTEX_LOCK_PI | priv, 0, (void *)&at, 0, 0);
    waiter_ret = (r == -1) ? -errno : r;
    waiter_returned = 1;
    return 0;
}

static void reset_waiter(void)
{
    waiter_ready = waiter_returned = waiter_locked = waiter_done = 0;
    waiter_tid = waiter_ret = waiter_unlock_ret = 0;
    waiter_owner_ok = 0;
}

int main(int argc, char **argv)
{
    long priv = (argc > 1 && strcmp(argv[1], "shared") == 0)
                    ? 0 : FUTEX_PRIVATE_FLAG;
    long mtid = syscall(SYS_gettid);
    uint32_t raw;

    /* uncontended lock / EDEADLK / unlock */
    pi_word = 0;
    long r = f_futex(&pi_word, FUTEX_LOCK_PI | priv, 0, 0, 0, 0);
    check("uncontended.lock", r == 0, 0, r);
    raw = __atomic_load_n(&pi_word, __ATOMIC_SEQ_CST);
    check("uncontended.owner-visible", (raw & FUTEX_TID_MASK) == (uint32_t)mtid,
          (uint32_t)mtid, raw);
    errno = 0;
    r = f_futex(&pi_word, FUTEX_LOCK_PI | priv, 0, 0, 0, 0);
    check("relock.edeadlk", r == -1 && errno == EDEADLK, -EDEADLK,
          r == -1 ? -errno : r);
    r = f_futex(&pi_word, FUTEX_UNLOCK_PI | priv, 0, 0, 0, 0);
    check("uncontended.unlock", r == 0, 0, r);
    raw = __atomic_load_n(&pi_word, __ATOMIC_SEQ_CST);
    check("uncontended.cleared", raw == 0, 0, raw);

    /* non-owner unlock -> EPERM, word unchanged */
    pi_word = (uint32_t)0x3ffffff0u;
    errno = 0;
    r = f_futex(&pi_word, FUTEX_UNLOCK_PI | priv, 0, 0, 0, 0);
    check("unlock.nonowner-eperm", r == -1 && errno == EPERM, -EPERM,
          r == -1 ? -errno : r);
    check("unlock.nonowner-word", pi_word == (uint32_t)0x3ffffff0u,
          (uint32_t)0x3ffffff0u, pi_word);

    /* trylock on a word owned by self -> EDEADLK, word unchanged */
    pi_word = (uint32_t)mtid;
    errno = 0;
    r = f_futex(&pi_word, FUTEX_TRYLOCK_PI | priv, 0, 0, 0, 0);
    check("trylock.self-edeadlk", r == -1 && errno == EDEADLK, -EDEADLK,
          r == -1 ? -errno : r);
    check("trylock.held-word", pi_word == (uint32_t)mtid, (uint32_t)mtid,
          pi_word);

    /* contended lock: word must stay guest order while the waiter blocks */
    pi_word = 0;
    r = f_futex(&pi_word, FUTEX_LOCK_PI | priv, 0, 0, 0, 0);
    check("contend.owner-lock", r == 0, 0, r);
    reset_waiter();
    pthread_t th;
    if (pthread_create(&th, 0, waiter, (void *)priv) != 0) {
        printf("FAIL pthread_create\n");
        return 2;
    }
    pthread_detach(th);
    int ready_ok = wait_flag(&waiter_ready, 2000);
    check("contend.waiter-ready", ready_ok, 1,
          __atomic_load_n(&waiter_ready, __ATOMIC_SEQ_CST));
    /* let the waiter enter the futex syscall and block */
    struct timespec settle = {0, 20000000L};
    nanosleep(&settle, 0);
    int saw_waiters = 0, bad_order = 0;
    uint32_t bad_word = 0;
    for (int i = 0; i < 40; i++) {
        uint32_t w = __atomic_load_n(&pi_word, __ATOMIC_SEQ_CST);
        if ((w & FUTEX_TID_MASK) != (uint32_t)mtid) {
            bad_order = 1;
            bad_word = w;
        }
        if (w & FUTEX_WAITERS) saw_waiters = 1;
        if (saw_waiters) break;
        struct timespec sl = {0, 5000000L};
        nanosleep(&sl, 0);
    }
    check("contend.word-guest-order", bad_order == 0, 0, bad_order);
    if (bad_order)
        check("contend.bad-word", 0, (uint32_t)(mtid | FUTEX_WAITERS), bad_word);
    check("contend.waiters-bit", saw_waiters, 1, saw_waiters);
    r = f_futex(&pi_word, FUTEX_UNLOCK_PI | priv, 0, 0, 0, 0);
    check("contend.unlock", r == 0, 0, r);
    int got_locked = wait_flag(&waiter_locked, 2000);
    check("contend.waiter-acquired", got_locked, 1, got_locked);
    errno = 0;
    r = f_futex(&pi_word, FUTEX_TRYLOCK_PI | priv, 0, 0, 0, 0);
    check("contend.trylock-other-eagain", r == -1 && errno == EAGAIN, -EAGAIN,
          r == -1 ? -errno : r);
    raw = __atomic_load_n(&pi_word, __ATOMIC_SEQ_CST);
    check("contend.trylock-other-word", (raw & FUTEX_TID_MASK) ==
          (uint32_t)waiter_tid, (uint32_t)waiter_tid, raw);
    int done_ok = wait_flag(&waiter_done, 3000);
    check("contend.waiter-finished", done_ok, 1,
          __atomic_load_n(&waiter_done, __ATOMIC_SEQ_CST));
    check("contend.waiter-lock-rc", waiter_ret == 0, 0, waiter_ret);
    check("contend.waiter-owner-visible", waiter_owner_ok == 1, 1,
          waiter_owner_ok);
    check("contend.waiter-unlock-rc", waiter_unlock_ret == 0, 0,
          waiter_unlock_ret);
    struct timespec settle2 = {0, 20000000L};
    nanosleep(&settle2, 0);
    raw = __atomic_load_n(&pi_word, __ATOMIC_SEQ_CST);
    check("contend.word-clear", raw == 0, 0, raw);

    /* timeout path: absolute CLOCK_REALTIME deadline, no lost guest order */
    pi_word = 0;
    r = f_futex(&pi_word, FUTEX_LOCK_PI | priv, 0, 0, 0, 0);
    check("timeout.owner-lock", r == 0, 0, r);
    reset_waiter();
    if (pthread_create(&th, 0, timeout_waiter, (void *)priv) != 0) {
        printf("FAIL pthread_create\n");
        return 2;
    }
    pthread_detach(th);
    int tdone_ok = wait_flag(&waiter_returned, 2000);
    check("timeout.waiter-finished", tdone_ok, 1,
          __atomic_load_n(&waiter_returned, __ATOMIC_SEQ_CST));
    check("timeout.rc", waiter_ret == -ETIMEDOUT, -ETIMEDOUT, waiter_ret);
    raw = __atomic_load_n(&pi_word, __ATOMIC_SEQ_CST);
    check("timeout.owner-visible", (raw & FUTEX_TID_MASK) == (uint32_t)mtid,
          (uint32_t)mtid, raw);
    r = f_futex(&pi_word, FUTEX_UNLOCK_PI | priv, 0, 0, 0, 0);
    check("timeout.unlock", r == 0, 0, r);

    printf("SUMMARY checks=%d fails=%d\n", checks, fails);
    return fails ? 1 : 0;
}
'''

SUMMARY_RE = re.compile(r"^SUMMARY checks=(\d+) fails=(\d+)$", re.M)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qemu", default=str(
        U.ROOT / ".dadao" / "cross-toolchain" / "bin" / "qemu-dadao"))
    ap.add_argument("--work-dir", default=str(
        U.ROOT / ".work" / "test-artifacts" / "qemu-pi-futex"))
    ap.add_argument("--mode", choices=("private", "shared"), default="private")
    args = ap.parse_args()

    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    env = U.toolchain_env()
    obj = U.compile_program("pi_futex_probe", PROBE_C, work, env)
    elf = U.link_static("pi_futex_probe", obj, work)
    argv = [args.qemu, elf]
    if args.mode == "shared":
        argv.append("shared")
    r = U.run(argv, env=env, timeout=25)
    out = (r.stdout + r.stderr).decode(errors="replace")
    print(out.rstrip())
    m = SUMMARY_RE.search(out)
    order_ok = any(line.startswith("PASS contend.word-guest-order")
                   for line in out.splitlines())
    ok = (r.returncode == 0 and m is not None and int(m.group(2)) == 0
          and order_ok)
    print("[%s] pi_futex: rc=%d summary=%s order=%s" % (
        "PASS" if ok else "FAIL", r.returncode,
        m.group(0) if m else "missing", order_ok))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
