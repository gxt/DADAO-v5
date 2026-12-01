/* futex_probe.c -- gem5 SE futex details probe (ISS-345 / m20-gem5-002).
 *
 * The same C source runs on three engines and must print the same assertion
 * lines: the host kernel (the oracle: this really is Linux), gem5 SE, and
 * qemu-user.  The assertions pin the three details fixed by m20-gem5-002:
 *
 *   - FUTEX_UNLOCK_PI from a non-owner is -EPERM and leaves the word alone
 *     (kernel/futex/pi.c: __futex_unlock_pi);
 *   - FUTEX_REQUEUE / FUTEX_CMP_REQUEUE return the number of waiters woken
 *     plus the number requeued, and reject a negative nr_wake/nr_requeue with
 *     -EINVAL without touching any waiter (kernel/futex/requeue.c);
 *   - the timeout / invalid-timespec wait paths still return -ETIMEDOUT and
 *     -EINVAL (the branches where the simulator used to leak a waiter);
 *   - FUTEX_WAKE and both FUTEX_REQUEUE words take the futex key first, so an
 *     unmapped address is -EFAULT (ISS-m20-004);
 *   - waiters are proven parked with a FUTEX_REQUEUE(nr_wake=0) round-trip
 *     (no sleep window), and a per-test release flag lets a waiter that
 *     misses a wake leave on its next 50 ms poll, so no count depends on a
 *     single syscall delivery (ISS-m20-004).
 *
 * The waiter leak itself is a host-side allocation and cannot be observed from
 * the guest; the driver measures the simulator's peak RSS over `leak` loops to
 * cover it (see check_se_futex.py).
 *
 * Modes (argv[1]):
 *   (none) | check   run every assertion, print PASS/FAIL per line + SUMMARY
 *   leak N           N invalid/expired waits (no thread parks)
 *   wake N           N FUTEX_WAKE calls (same syscall volume, no waiter)
 */
/* The driver passes -D_GNU_SOURCE for the host/guest compilers. */
#include <errno.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

/* asm-generic linux/futex.h values; musl does not ship linux/ headers. */
#define FUTEX_WAIT 0
#define FUTEX_WAKE 1
#define FUTEX_REQUEUE 3
#define FUTEX_CMP_REQUEUE 4
#define FUTEX_UNLOCK_PI 7
#define FUTEX_WAIT_BITSET 9
#define FUTEX_PRIVATE_FLAG 128
#define FUTEX_BITSET_MATCH_ANY 0xffffffffu

/* A waiter that is never woken must not hang the probe: it times out, reports
 * a failure through the woken counter, and the process still exits. */
#define WAIT_TIMEOUT_MS 5000
/* Poll interval for a parked waiter: a lost WAKE (qemu-user can silently
 * restart a woken host futex after an internal signal) is recovered by
 * re-checking the release flag on this timeout.  It is not a parking grace
 * window: parking is proven by the REQUEUE handshake. */
#define WAIT_POLL_MS 50

static int failures;
static int checks;

static void
check(const char *name, int ok, long want, long got)
{
    checks++;
    if (ok) {
        printf("PASS %s want=%ld got=%ld\n", name, want, got);
    } else {
        printf("FAIL %s want=%ld got=%ld\n", name, want, got);
        failures++;
    }
}

/* futex(2) has one prototype: (uaddr, op, val, val2/timeout, uaddr2, val3).
 *
 * The 4th slot is a timespec pointer for WAIT and a plain count for REQUEUE,
 * but either way the DADAO argument mask marks that position as an *address*
 * (futex = 0x19): musl's public syscall() reads each variadic argument with
 * the type the mask dictates, and the DADAO ABI passes pointers and integers
 * in different register banks.  Passing the count slot as a `long` would make
 * the two sides disagree, so it is always handed over as a pointer-sized
 * value; only the callee decides whether it is a pointer or a number. */
static long
f_futex(int *uaddr, long op, long val, void *slot4, int *uaddr2, long val3)
{
    return syscall(SYS_futex, (void *)uaddr, op, val, slot4, (void *)uaddr2,
                   val3);
}

static long
f_wait(int *uaddr, int op, int val, const struct timespec *ts, int val3)
{
    return f_futex(uaddr, op, val, (void *)ts, NULL, val3);
}

struct wait_arg
{
    int *word;
    int *arrived;
    int *woke;
    int *release;
    int idx;
};

static void *
waiter(void *arg)
{
    struct wait_arg *a = (struct wait_arg *)arg;
    struct timespec rel;

    __atomic_fetch_add(a->arrived, 1, __ATOMIC_SEQ_CST);
    for (;;) {
        if (__atomic_load_n(a->release, __ATOMIC_SEQ_CST)) {
            __atomic_fetch_add(a->woke, 1, __ATOMIC_SEQ_CST);
            return NULL;
        }
        rel.tv_sec = WAIT_POLL_MS / 1000;
        rel.tv_nsec = (long)(WAIT_POLL_MS % 1000) * 1000000L;
        long r = f_wait(a->word, FUTEX_WAIT, 0, &rel, 0);
        if (r == 0) {
            __atomic_fetch_add(a->woke, 1, __ATOMIC_SEQ_CST);
            return NULL;
        }
        /* EAGAIN / EINTR / ETIMEDOUT all mean "look again": the release flag
         * is the authority, so a lost or interrupted wake cannot strand a
         * waiter (ISS-m20-004). */
    }
}

static void
start_waiters(pthread_t *t, struct wait_arg *a, int n, int *word,
              int *arrived, int *woke, int *release)
{
    for (int i = 0; i < n; i++) {
        a[i].word = word;
        a[i].arrived = arrived;
        a[i].idx = i;
        a[i].woke = woke;
        a[i].release = release;
        if (pthread_create(&t[i], NULL, waiter, &a[i]) != 0) {
            printf("FAIL waiter.create idx=%d\n", i);
            failures++;
        }
        /* Detached: qemu-user's pthread_join can hang even after the waiter
         * returned (observed under load), and a join failure is silent.  Each
         * test keeps its context in static storage, so a straggler cannot
         * scribble on the next test's counters. */
        pthread_detach(t[i]);
    }
}

static long
now_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000L + ts.tv_nsec / 1000000L;
}

/* Deterministic "all n waiters are asleep on `word`" handshake (ISS-m20-004;
 * reworked in m20-qemu-006 after the residual `sync.requeue-back` chase).
 *
 * FUTEX_REQUEUE with nr_wake = 0 moves sleepers without waking them and
 * returns exactly how many were parked at that instant; repeating the call
 * until all n have been counted proves the whole set is asleep.  Moving them
 * back leaves them parked on `word` for the test.
 *
 * The move and the move-back are not atomic with respect to a waiter entering
 * FUTEX_WAIT, and the kernel requeue itself can leave a just-moved waiter
 * unreachable for one poll interval, so one move-back can come up short.
 * Reproduced on the host kernel alone (no emulator): with a fixed address
 * pair, 2e5 back-to-back pairs produced 409 short move-backs, and an immediate
 * pair with no grace period came up short 134985 times in 2e5.  The pair is
 * therefore retried until the whole set has been moved back in one call; a
 * short move-back returns how many it did move (those are on `word` again) and
 * the next round moves them out first.  Only the deadline stops the loop, so a
 * genuinely stuck waiter still fails `sync.parked` / `sync.requeue-back`. */
static void
wait_parked(int *word, int *spare, int *arrived, int n)
{
    const long deadline = now_ms() + WAIT_TIMEOUT_MS;
    long back = -1;
    int saw_sleeper = 0;

    while (__atomic_load_n(arrived, __ATOMIC_SEQ_CST) < n &&
           now_ms() < deadline)
        usleep(1000);

    while (now_ms() < deadline && back != n) {
        long moved = 0;

        /* Drain everything parked on `word` into `spare`.  A waiter that has
         * not reached FUTEX_WAIT yet is simply not counted; the call repeats
         * until the source queue is empty. */
        while (now_ms() < deadline) {
            long r = f_futex(word, FUTEX_REQUEUE, 0,
                             (void *)(uintptr_t)n, spare, 0);
            if (r <= 0)
                break;
            moved += r;
        }
        if (moved > 0)
            saw_sleeper = 1;
        if (!saw_sleeper) {
            usleep(200);
            continue;
        }
        back = f_futex(spare, FUTEX_REQUEUE, 0, (void *)(uintptr_t)n, word,
                       0);
        if (back == n)
            break;
        /* The pair is not atomic against the waiters' own 50 ms poll, and the
         * kernel requeue itself can leave a just-moved waiter unreachable for
         * one poll interval (reproduced on the host kernel alone: 409 short
         * move-backs in 2e5 back-to-back pairs at fixed addresses).  The
         * waiters the short move-back moved are on `word` again, so retrying
         * the whole pair is safe; only the deadline stops it. */
        usleep(WAIT_POLL_MS * 1000 / 2);
    }
    if (!saw_sleeper) {
        check("sync.parked", saw_sleeper, n, 0);
        return;
    }
    check("sync.requeue-back", back == n, n, back);
}

static int
woke_count(int *woke)
{
    return __atomic_load_n(woke, __ATOMIC_SEQ_CST);
}

/* Wait until `target` waiters have left (ISS-m20-004).  The release flag is
 * the authority: a real WAKE or the waiter's 50 ms poll both end in the same
 * atomic counter, so one lost syscall cannot leave the count short.  The
 * deadline is only a hang guard. */
static void
wait_woke(int *woke, int target)
{
    const long deadline = now_ms() + WAIT_TIMEOUT_MS;

    while (woke_count(woke) < target && now_ms() < deadline)
        usleep(1000);
}

static void
join_waiters(pthread_t *t, int n)
{
    /* The waiters are detached (see start_waiters); the caller has already
     * waited for the expected `woke` count.  Give the last returns a moment
     * without depending on pthread_join. */
    (void)t;
    (void)n;
    usleep(1000);
}

static void
test_unlock_pi_nonowner(void)
{
    int word = 0x3ffffff0; /* FUTEX_TID_MASK value that cannot be our tid */

    long r = f_futex(&word, FUTEX_UNLOCK_PI, 0, 0, NULL, 0);
    check("unlock_pi.nonowner-rc", r == -1 && errno == EPERM, -EPERM,
          r == -1 ? -errno : r);
    check("unlock_pi.nonowner-word", word == 0x3ffffff0, 0x3ffffff0, word);

    /* The owner path keeps working: the word carries our own tid. */
    long tid = syscall(SYS_gettid);
    int owned = (int)tid;
    r = f_futex(&owned, FUTEX_UNLOCK_PI, 0, 0, NULL, 0);
    check("unlock_pi.owner-rc", r == 0, 0, r);
    check("unlock_pi.owner-word", owned == 0, 0, owned);
}

static void
test_requeue_sum(void)
{
    static int a, b, arrived, woke, release;
    static pthread_t t[3];
    static struct wait_arg w[3];

    a = b = arrived = woke = release = 0;
    start_waiters(t, w, 3, &a, &arrived, &woke, &release);
    wait_parked(&a, &b, &arrived, 3);

    long r = f_futex(&a, FUTEX_REQUEUE, 1, (void *)(uintptr_t)1, &b, 0);
    check("requeue.sum-rc", r == 2, 2, r);

    /* Split the count: one waiter stayed on `a`, one was requeued to `b`.
     * Both must answer exactly one WAKE (the third was woken by REQUEUE). */
    long wa = f_futex(&a, FUTEX_WAKE, 1, 0, NULL, 0);
    long wb = f_futex(&b, FUTEX_WAKE, 1, 0, NULL, 0);
    check("requeue.sum-wake-a", wa == 1, 1, wa);
    check("requeue.sum-wake-b", wb == 1, 1, wb);

    __atomic_store_n(&release, 1, __ATOMIC_SEQ_CST);
    wait_woke(&woke, 3);
    check("requeue.sum-woken", woke == 3, 3, woke);
    join_waiters(t, 3);
}

static void
test_requeue_negative(void)
{
    static int a, b, arrived, woke, release;
    static pthread_t t[2];
    static struct wait_arg w[2];

    a = b = arrived = woke = release = 0;
    start_waiters(t, w, 2, &a, &arrived, &woke, &release);
    wait_parked(&a, &b, &arrived, 2);

    /* nr_wake = -1: EINVAL, and the rejected call must not wake anybody. */
    long r = f_futex(&a, FUTEX_REQUEUE, -1, (void *)(uintptr_t)1, &b, 0);
    check("requeue.neg-wake-rc", r == -1 && errno == EINVAL, -EINVAL,
          r == -1 ? -errno : r);
    check("requeue.neg-wake-still-a", woke_count(&woke) == 0, 0,
          woke_count(&woke));
    long wb = f_futex(&b, FUTEX_WAKE, 2, 0, NULL, 0);
    check("requeue.neg-wake-none-b", wb == 0, 0, wb);

    __atomic_store_n(&release, 1, __ATOMIC_SEQ_CST);
    wait_woke(&woke, 2);
    check("requeue.neg-wake-woken", woke == 2, 2, woke);
    join_waiters(t, 2);
}

static void
test_requeue_negative_count(void)
{
    static int a, b, arrived, woke, release;
    static pthread_t t[1];
    static struct wait_arg w[1];

    a = b = arrived = woke = release = 0;
    start_waiters(t, w, 1, &a, &arrived, &woke, &release);
    wait_parked(&a, &b, &arrived, 1);

    /* nr_requeue (the 4th slot) = -1: EINVAL, nobody moved or woken. */
    long r = f_futex(&a, FUTEX_REQUEUE, 1, (void *)(intptr_t)-1, &b, 0);
    check("requeue.neg-count-rc", r == -1 && errno == EINVAL, -EINVAL,
          r == -1 ? -errno : r);
    check("requeue.neg-count-still-a", woke_count(&woke) == 0, 0,
          woke_count(&woke));
    long wb = f_futex(&b, FUTEX_WAKE, 1, 0, NULL, 0);
    check("requeue.neg-count-none-b", wb == 0, 0, wb);

    __atomic_store_n(&release, 1, __ATOMIC_SEQ_CST);
    wait_woke(&woke, 1);
    check("requeue.neg-count-woken", woke == 1, 1, woke);
    join_waiters(t, 1);
}

static void
test_cmp_requeue(void)
{
    static int a, b, arrived, woke, release;
    static pthread_t t[3];
    static struct wait_arg w[3];

    a = b = arrived = woke = release = 0;
    start_waiters(t, w, 2, &a, &arrived, &woke, &release);
    wait_parked(&a, &b, &arrived, 2);

    /* val3 mismatch: -EAGAIN and the waiters stay on the source futex. */
    long r = f_futex(&a, FUTEX_CMP_REQUEUE, 1, (void *)(uintptr_t)1, &b, 1);
    check("cmp_requeue.mismatch-rc", r == -1 && errno == EAGAIN, -EAGAIN,
          r == -1 ? -errno : r);
    check("cmp_requeue.mismatch-still-a", woke_count(&woke) == 0, 0,
          woke_count(&woke));

    __atomic_store_n(&release, 1, __ATOMIC_SEQ_CST);
    wait_woke(&woke, 2);
    check("cmp_requeue.mismatch-woken", woke == 2, 2, woke);
    join_waiters(t, 2);

    /* Matching val3 on a fresh group: 1 woken + 1 requeued = 2, one stays. */
    a = b = arrived = woke = release = 0;
    start_waiters(t, w, 3, &a, &arrived, &woke, &release);
    wait_parked(&a, &b, &arrived, 3);

    r = f_futex(&a, FUTEX_CMP_REQUEUE, 1, (void *)(uintptr_t)1, &b, 0);
    check("cmp_requeue.sum-rc", r == 2, 2, r);

    long wa = f_futex(&a, FUTEX_WAKE, 1, 0, NULL, 0);
    long wb = f_futex(&b, FUTEX_WAKE, 1, 0, NULL, 0);
    check("cmp_requeue.sum-wake-a", wa == 1, 1, wa);
    check("cmp_requeue.sum-wake-b", wb == 1, 1, wb);

    __atomic_store_n(&release, 1, __ATOMIC_SEQ_CST);
    wait_woke(&woke, 3);
    check("cmp_requeue.sum-woken", woke == 3, 3, woke);
    join_waiters(t, 3);
}

static void
test_wait_timeouts(void)
{
    int a = 0;
    struct timespec rel = {0, 50 * 1000 * 1000}; /* 50 ms, relative */
    long r = f_wait(&a, FUTEX_WAIT, 0, &rel, 0);
    check("wait.relative-timeout-rc", r == -1 && errno == ETIMEDOUT,
          -ETIMEDOUT, r == -1 ? -errno : r);
    check("wait.relative-timeout-word", a == 0, 0, a);

    /* An absolute deadline in the past exercises the "already expired"
     * early-return branch (no waiter may be allocated there). */
    struct timespec past = {0, 1};
    a = 0;
    r = f_wait(&a, FUTEX_WAIT_BITSET, 0, &past, FUTEX_BITSET_MATCH_ANY);
    check("wait.expired-rc", r == -1 && errno == ETIMEDOUT, -ETIMEDOUT,
          r == -1 ? -errno : r);

    /* A malformed relative timeout is EINVAL (the other early return). */
    struct timespec bad = {0, 1000000000L};
    a = 0;
    r = f_wait(&a, FUTEX_WAIT, 0, &bad, 0);
    check("wait.bad-timespec-rc", r == -1 && errno == EINVAL, -EINVAL,
          r == -1 ? -errno : r);
}

static void
test_faults(void)
{
    int live = 0;
    int *bad = (int *)(uintptr_t)0x1000;

    /* Linux get_futex_key() faults before any waiter bookkeeping, so WAKE and
     * both REQUEUE words report EFAULT for an unmapped address. */
    long r = f_futex(bad, FUTEX_WAKE, 1, 0, NULL, 0);
    check("fault.wake-uaddr", r == -1 && errno == EFAULT, -EFAULT,
          r == -1 ? -errno : r);
    r = f_futex(bad, FUTEX_REQUEUE, 0, (void *)(uintptr_t)1, &live, 0);
    check("fault.requeue-uaddr", r == -1 && errno == EFAULT, -EFAULT,
          r == -1 ? -errno : r);
    r = f_futex(&live, FUTEX_REQUEUE, 0, (void *)(uintptr_t)1, bad, 0);
    check("fault.requeue-uaddr2", r == -1 && errno == EFAULT, -EFAULT,
          r == -1 ? -errno : r);
}

/* One invalid-or-expired wait that must return immediately.  Both branches are
 * the ones that used to allocate (and leak) a FutexWaiter. */
static int
leak_iteration(int *word, int i)
{
    struct timespec ts;
    long r;

    if (i & 1) {
        ts.tv_sec = 0;
        ts.tv_nsec = 1; /* absolute CLOCK_MONOTONIC deadline in the past */
        r = f_wait(word, FUTEX_WAIT_BITSET, 0, &ts, FUTEX_BITSET_MATCH_ANY);
        return r == -1 && errno == ETIMEDOUT;
    }
    ts.tv_sec = 0;
    ts.tv_nsec = 1000000000L; /* nsec >= 1e9: EINVAL */
    r = f_wait(word, FUTEX_WAIT, 0, &ts, 0);
    return r == -1 && errno == EINVAL;
}

static int
run_check(void)
{
    test_unlock_pi_nonowner();
    test_requeue_sum();
    test_requeue_negative();
    test_requeue_negative_count();
    test_cmp_requeue();
    test_wait_timeouts();
    test_faults();

    printf("SUMMARY checks=%d fails=%d\n", checks, failures);
    return failures == 0 ? 0 : 1;
}

static int
run_leak(long n)
{
    int word = 0;
    int bad = 0;

    for (long i = 0; i < n; i++) {
        if (!leak_iteration(&word, (int)i))
            bad++;
    }
    checks = (int)n;
    failures = bad;
    if (bad != 0)
        printf("FAIL leak.immediate-return bad=%d of %ld\n", bad, n);
    else
        printf("PASS leak.immediate-return n=%ld\n", n);
    printf("SUMMARY checks=%ld fails=%d\n", n, bad);
    return bad == 0 ? 0 : 1;
}

static int
run_wake(long n)
{
    int word = 0;
    long bad = 0;

    for (long i = 0; i < n; i++) {
        if (f_futex(&word, FUTEX_WAKE, 1, 0, NULL, 0) != 0)
            bad++;
    }
    checks = (int)n;
    failures = (int)bad;
    if (bad != 0)
        printf("FAIL wake.empty bad=%ld of %ld\n", bad, n);
    else
        printf("PASS wake.empty n=%ld\n", n);
    printf("SUMMARY checks=%ld fails=%ld\n", n, bad);
    return bad == 0 ? 0 : 1;
}

int
main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);

    if (argc >= 3 && strcmp(argv[1], "leak") == 0)
        return run_leak(strtol(argv[2], NULL, 0));
    if (argc >= 3 && strcmp(argv[1], "wake") == 0)
        return run_wake(strtol(argv[2], NULL, 0));
    return run_check();
}
