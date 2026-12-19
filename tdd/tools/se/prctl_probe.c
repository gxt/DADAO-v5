/* SE prctl semantics probe (gem5 SE / qemu-user / host Linux).
 *
 * The same source runs on the host (the reference: this really is Linux), on
 * gem5 SE and under qemu-user, so every assertion below is a fact about the
 * guest's prctl(2) surface with the host's own answer as the oracle.
 *
 * Covered:
 *   D*  PR_SET_DUMPABLE accepts only 0 and 1; 2, 3 and a 64-bit all-ones
 *       argument return -EINVAL and leave PR_GET_DUMPABLE unchanged; fork
 *       inherits the mode and CLONE_THREAD shares it (Linux task exec_state /
 *       mm dumpability);
 *   P*  PR_SET_PDEATHSIG accepts signals <= _NSIG, forks and threads start
 *       with pdeathsig 0, the parent keeps its setting, and execve(2)
 *       preserves it (copy_process() clears the child, exec keeps it unless
 *       secureexec);
 *   S*  PR_SET_CHILD_SUBREAPER is process-wide (a thread shares it), a fork
 *       child starts false, and execve(2) preserves it;
 *   X*  `exec <self>` sets pdeathsig and child-subreaper and execve(2)s the
 *       same image with `after-exec`, which reads both values back.
 *
 * Every mode prints "PASS/FAIL <id> expected=<e> actual=<a>" and ends with
 * "SUMMARY fails=N".  The check mode never calls execve(2); the driver runs
 * the exec mode separately because qemu-user cannot re-exec a target ELF.
 */
#include <errno.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <unistd.h>

#ifndef PR_SET_CHILD_SUBREAPER
#define PR_SET_CHILD_SUBREAPER 36
#define PR_GET_CHILD_SUBREAPER 37
#endif
#ifndef PR_SET_PDEATHSIG
#define PR_SET_PDEATHSIG 1
#define PR_GET_PDEATHSIG 2
#endif

static int fails;

static void
report(const char *id, const char *expected, const char *fmt, ...)
{
    char actual[128];
    va_list ap;

    va_start(ap, fmt);
    vsnprintf(actual, sizeof(actual), fmt, ap);
    va_end(ap);
    if (strcmp(expected, actual) == 0) {
        printf("PASS %s expected=%s actual=%s\n", id, expected, actual);
    } else {
        printf("FAIL %s expected=%s actual=%s\n", id, expected, actual);
        ++fails;
    }
}

/* "errno N" for a failed call, "0" for success. */
static void
report_rc(const char *id, const char *expected, long rc, int err)
{
    if (rc >= 0)
        report(id, expected, "0");
    else
        report(id, expected, "errno %d", err);
}

static void
report_int(const char *id, long expected, long actual)
{
    char want[32];

    snprintf(want, sizeof(want), "%ld", expected);
    report(id, want, "%ld", actual);
}

static void
flush_and_exit(int status)
{
    fflush(stdout);
    _exit(status);
}

struct thread_result
{
    int pdeath;
    int dumpable;
    int subreaper;
    int set_dump_rc;
    int set_sub_rc;
    int set_pdeath_rc;
};

static void *
thread_probe(void *arg)
{
    struct thread_result *r = (struct thread_result *)arg;
    int sig = -1;
    int sub = -1;

    r->pdeath = -1;
    r->dumpable = -1;
    r->subreaper = -1;
    if (prctl(PR_GET_PDEATHSIG, &sig, 0, 0, 0) == 0)
        r->pdeath = sig;
    r->dumpable = prctl(PR_GET_DUMPABLE, 0, 0, 0, 0);
    if (prctl(PR_GET_CHILD_SUBREAPER, &sub, 0, 0, 0) == 0)
        r->subreaper = sub;
    r->set_dump_rc = prctl(PR_SET_DUMPABLE, (unsigned long)1, 0, 0, 0);
    r->set_sub_rc =
        prctl(PR_SET_CHILD_SUBREAPER, (unsigned long)0, 0, 0, 0);
    r->set_pdeath_rc =
        prctl(PR_SET_PDEATHSIG, (unsigned long)SIGUSR2, 0, 0, 0);
    return NULL;
}

/* The image after execve(2): pdeathsig and child-subreaper must be intact. */
static int
after_exec(void)
{
    int sig = -1;
    int sub = -1;
    int rc;

    rc = prctl(PR_GET_PDEATHSIG, &sig, 0, 0, 0);
    report_rc("execve-pdeathsig-rc", "0", rc, errno);
    report_int("execve-pdeathsig-value", 10, sig);
    rc = prctl(PR_GET_CHILD_SUBREAPER, &sub, 0, 0, 0);
    report_rc("execve-subreaper-rc", "0", rc, errno);
    report_int("execve-subreaper-value", 1, sub);
    printf("SUMMARY fails=%d\n", fails);
    fflush(stdout);
    return fails ? 1 : 0;
}

/* Set both attributes and replace the image with itself (execve(2)). */
static int
exec_main(const char *self)
{
    int rc;
    char *eargv[3];

    rc = prctl(PR_SET_PDEATHSIG, (unsigned long)10, 0, 0, 0);
    report_rc("execve-set-pdeathsig-rc", "0", rc, errno);
    rc = prctl(PR_SET_CHILD_SUBREAPER, (unsigned long)1, 0, 0, 0);
    report_rc("execve-set-subreaper-rc", "0", rc, errno);
    fflush(stdout);
    eargv[0] = (char *)self;
    eargv[1] = (char *)"after-exec";
    eargv[2] = NULL;
    execv(self, eargv);
    report("execve-execv-failed", "0", "errno %d", errno);
    printf("SUMMARY fails=%d\n", fails);
    fflush(stdout);
    return fails ? 1 : 0;
}

int
main(int argc, char **argv)
{
    int rc;
    int err;
    int sig = -1;
    int sub = -1;
    pid_t pid;
    int st = -1;
    pthread_t th;
    struct thread_result tr;

    if (argc >= 2 && strcmp(argv[1], "after-exec") == 0)
        return after_exec();
    if (argc >= 3 && strcmp(argv[1], "exec") == 0)
        return exec_main(argv[2]);
    if (argc < 2 || strcmp(argv[1], "check") != 0) {
        fprintf(stderr, "usage: %s check | exec <self-path>\n", argv[0]);
        return 2;
    }
    fflush(stdout);

    /* --- D: PR_SET_DUMPABLE / PR_GET_DUMPABLE ---------------------------- */
    rc = prctl(PR_SET_DUMPABLE, (unsigned long)1, 0, 0, 0);
    report_rc("D1-set-1-rc", "0", rc, errno);
    report_int("D1-get-1", 1, prctl(PR_GET_DUMPABLE, 0, 0, 0, 0));
    rc = prctl(PR_SET_DUMPABLE, (unsigned long)0, 0, 0, 0);
    report_rc("D2-set-0-rc", "0", rc, errno);
    report_int("D2-get-0", 0, prctl(PR_GET_DUMPABLE, 0, 0, 0, 0));

    errno = 0;
    rc = prctl(PR_SET_DUMPABLE, (unsigned long)2, 0, 0, 0);
    err = errno;
    report_rc("D3-set-2-einval", "errno 22", rc, err);
    report_int("D3-get-unchanged", 0, prctl(PR_GET_DUMPABLE, 0, 0, 0, 0));

    errno = 0;
    rc = prctl(PR_SET_DUMPABLE, (unsigned long)3, 0, 0, 0);
    err = errno;
    report_rc("D4-set-3-einval", "errno 22", rc, err);
    errno = 0;
    rc = prctl(PR_SET_DUMPABLE, ~(unsigned long)0, 0, 0, 0);
    err = errno;
    report_rc("D5-set-max-einval", "errno 22", rc, err);
    report_int("D5-get-unchanged", 0, prctl(PR_GET_DUMPABLE, 0, 0, 0, 0));

    rc = prctl(PR_SET_DUMPABLE, (unsigned long)1, 0, 0, 0);
    report_rc("D6-set-1-rc", "0", rc, errno);
    report_int("D6-get-1", 1, prctl(PR_GET_DUMPABLE, 0, 0, 0, 0));

    /* --- P/S: parent settings before fork and thread --------------------- */
    errno = 0;
    rc = prctl(PR_SET_PDEATHSIG, (unsigned long)65, 0, 0, 0);
    err = errno;
    report_rc("P1-set-65-einval", "errno 22", rc, err);
    rc = prctl(PR_SET_PDEATHSIG, (unsigned long)10, 0, 0, 0);
    report_rc("P2-set-sigusr1-rc", "0", rc, errno);
    rc = prctl(PR_GET_PDEATHSIG, &sig, 0, 0, 0);
    report_rc("P2-get-rc", "0", rc, errno);
    report_int("P2-get-value", 10, sig);

    rc = prctl(PR_SET_CHILD_SUBREAPER, (unsigned long)2, 0, 0, 0);
    report_rc("S1-set-2-rc", "0", rc, errno);
    sub = -1;
    rc = prctl(PR_GET_CHILD_SUBREAPER, &sub, 0, 0, 0);
    report_rc("S1-get-rc", "0", rc, errno);
    report_int("S1-get-normalized", 1, sub);
    rc = prctl(PR_SET_CHILD_SUBREAPER, (unsigned long)0, 0, 0, 0);
    report_rc("S2-set-0-rc", "0", rc, errno);
    sub = -1;
    prctl(PR_GET_CHILD_SUBREAPER, &sub, 0, 0, 0);
    report_int("S2-get-0", 0, sub);
    rc = prctl(PR_SET_CHILD_SUBREAPER, (unsigned long)1, 0, 0, 0);
    report_rc("S3-set-1-rc", "0", rc, errno);
    sub = -1;
    prctl(PR_GET_CHILD_SUBREAPER, &sub, 0, 0, 0);
    report_int("S3-get-1", 1, sub);

    /* Parent dumpable=0 so fork inheritance and CLONE_THREAD sharing have a
     * non-default value to observe. */
    rc = prctl(PR_SET_DUMPABLE, (unsigned long)0, 0, 0, 0);
    report_rc("D7-parent-set-0-rc", "0", rc, errno);

    /* --- Fork child: dumpable inherited, pdeathsig/subreaper not --------- */
    fflush(stdout);
    pid = fork();
    if (pid == 0) {
        int csig = -1;
        int csub = -1;
        int cdump = prctl(PR_GET_DUMPABLE, 0, 0, 0, 0);
        int r1 = prctl(PR_GET_PDEATHSIG, &csig, 0, 0, 0);
        int r2 = prctl(PR_GET_CHILD_SUBREAPER, &csub, 0, 0, 0);
        report_int("F1-fork-dumpable-inherited", 0, cdump);
        report_rc("F2-fork-pdeathsig-get-rc", "0", r1, errno);
        report_int("F2-fork-pdeathsig-cleared", 0, csig);
        report_rc("F3-fork-subreaper-get-rc", "0", r2, errno);
        report_int("F3-fork-subreaper-cleared", 0, csub);
        flush_and_exit(fails ? 1 : 0);
    }
    rc = waitpid(pid, &st, 0);
    report_rc("F4-waitpid-rc", "0", rc, errno);
    report_int("F4-fork-child-status", 0,
               WIFEXITED(st) ? WEXITSTATUS(st) : -1);
    sig = -1;
    sub = -1;
    prctl(PR_GET_PDEATHSIG, &sig, 0, 0, 0);
    prctl(PR_GET_CHILD_SUBREAPER, &sub, 0, 0, 0);
    report_int("F5-parent-pdeathsig-kept", 10, sig);
    report_int("F5-parent-subreaper-kept", 1, sub);

    /* --- CLONE_THREAD: pdeathsig per task, dumpable/subreaper shared ----- */
    memset(&tr, 0, sizeof(tr));
    rc = pthread_create(&th, NULL, thread_probe, &tr);
    report_rc("T1-thread-create-rc", "0", rc, rc ? errno : 0);
    if (rc == 0)
        pthread_join(th, NULL);
    report_int("T2-thread-pdeathsig-cleared", 0, tr.pdeath);
    report_int("T3-thread-dumpable-shared-read", 0, tr.dumpable);
    report_int("T4-thread-subreaper-shared-read", 1, tr.subreaper);
    report_rc("T5-thread-set-dumpable-rc", "0", tr.set_dump_rc, errno);
    report_rc("T6-thread-set-subreaper-rc", "0", tr.set_sub_rc, errno);
    report_rc("T7-thread-set-pdeathsig-rc", "0", tr.set_pdeath_rc, errno);
    report_int("T8-thread-set-dumpable-shared",
               1, prctl(PR_GET_DUMPABLE, 0, 0, 0, 0));
    sub = -1;
    prctl(PR_GET_CHILD_SUBREAPER, &sub, 0, 0, 0);
    report_int("T9-thread-set-subreaper-shared", 0, sub);
    sig = -1;
    prctl(PR_GET_PDEATHSIG, &sig, 0, 0, 0);
    report_int("T10-parent-pdeathsig-isolated", 10, sig);

    printf("SUMMARY fails=%d\n", fails);
    fflush(stdout);
    return fails ? 1 : 0;
}
