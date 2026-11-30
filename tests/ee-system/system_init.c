// SPDX-License-Identifier: GPL-2.0
/*
 * system_init.c — PID 1 of the DADAO Linux test image (m20-testcases-039).
 *
 * Why a supervisor instead of the K6 shell: the qemu-system rounds must run
 * every case in its **own** process with its **own** wall-clock timeout, and
 * the host must attribute each case's verdict and console output.  A shell
 * loop cannot arm a per-case alarm portably, cannot kill a wedged child's
 * process group, and would interleave its own diagnostics with the case
 * output.  This is the same model as the kselftest suite supervisor
 * (tools/linux/suite/suite_init.c), with the three differences this task
 * needs:
 *
 *   1. the plan format carries a per-case working directory (dynamic-runtime
 *      cases dlopen sibling DSOs by paths relative to their build directory);
 *   2. the child gets its own process group, and a timeout kills the whole
 *      group (a case that forked must not leave grandchildren behind);
 *   3. the case limit is sized for the libc-test corpus (hundreds of cases in
 *      one image), not for a 64-case representative suite.
 *
 * Protocol on the semihosting console (one line each, host-parsed):
 *
 *   SYS MOUNT /proc rc=0 ...
 *   SYS START
 *   SYS CASE BEGIN <id>
 *   SYS CASE END <id> rc=<n> status=<exit|timeout|signal>
 *   ...
 *   SYS DONE
 *
 * `/plan` is one `<id> <timeout-seconds> <cwd> <argv...>` line per case
 * (`cwd` is `-` for "stay at /").  A malformed line is `SYS FATAL: ...`; the
 * supervisor still reaches `SYS DONE` so the host collects a verdict instead
 * of hanging until its watchdog.
 *
 * Exit status: the supervisor exits 0 on a complete run; the host judges the
 * per-case statuses, not this value (a failing case does not abort the run).
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#define MAX_CASES 2048
#define MAX_ARGS 16
#define LINE_MAX_LEN 1024

struct case_spec {
	char id[96];
	unsigned int timeout;
	char cwd[128];
	char *argv[MAX_ARGS + 1];
	char line[LINE_MAX_LEN];
};

static volatile sig_atomic_t timed_out;

static void on_alarm(int sig)
{
	(void)sig;
	timed_out = 1;
}

static void say(const char *fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	vfprintf(stdout, fmt, ap);
	va_end(ap);
	fflush(stdout);
}

/* Split `line` in place on spaces; returns the token count or -1 on overflow.
 * Single/double quotes group a token (a plan needs `sh -c 'echo ok'`), and are
 * removed from the stored token.  No escapes: the plan is generated here. */
static int split(char *line, char *tok[], int max_tokens)
{
	int count = 0;
	char *p = line;

	while (*p) {
		char quote = 0;
		char delim;
		char *out;

		while (*p == ' ' || *p == '\t')
			p++;
		if (!*p || *p == '\n' || *p == '#')
			break;
		if (count == max_tokens)
			return -1;
		tok[count++] = out = p;
		while (*p) {
			if (quote) {
				if (*p == quote) {
					quote = 0;
					p++;
					continue;
				}
			} else if (*p == '\'' || *p == '"') {
				quote = *p;
				p++;
				continue;
			} else if (*p == ' ' || *p == '\t' || *p == '\n') {
				break;
			}
			*out++ = *p++;
		}
		delim = *p;          /* p still points at the delimiter */
		*out = '\0';
		if (delim)
			p++;
	}
	return count;
}

static void setup_mounts(void)
{
	if (mount("proc", "/proc", "proc", 0, ""))
		say("SYS MOUNT /proc rc=-1 errno=%d\n", errno);
	else
		say("SYS MOUNT /proc rc=0\n");

	if (mount("sysfs", "/sys", "sysfs", 0, ""))
		say("SYS MOUNT /sys rc=-1 errno=%d\n", errno);
	else
		say("SYS MOUNT /sys rc=0\n");

	if (mount("none", "/tmp", "ramfs", 0, "") &&
	    mount("none", "/tmp", "tmpfs", 0, ""))
		say("SYS MOUNT /tmp rc=-1 errno=%d\n", errno);
	else
		say("SYS MOUNT /tmp rc=0\n");

	/* POSIX sem_open()/shm_open() in musl use /dev/shm/<name>.  /dev is
	 * devtmpfs (mounted over the initramfs entries), so the directory must be
	 * created at run time; tmpfs keeps the shared files off the root ramfs. */
	mkdir("/dev/shm", 01777);
	if (mount("none", "/dev/shm", "tmpfs", 0, "") &&
	    mount("none", "/dev/shm", "ramfs", 0, ""))
		say("SYS MOUNT /dev/shm rc=-1 errno=%d\n", errno);
	else
		say("SYS MOUNT /dev/shm rc=0\n");
}

static int load_cases(struct case_spec *cases)
{
	char *text;
	ssize_t len;
	int fd, count = 0;
	struct stat st;
	char *line, *save;

	fd = open("/plan", O_RDONLY);
	if (fd < 0) {
		say("SYS FATAL: open(/plan) errno=%d\n", errno);
		return 0;
	}
	if (fstat(fd, &st)) {
		close(fd);
		say("SYS FATAL: stat(/plan) errno=%d\n", errno);
		return 0;
	}
	text = malloc((size_t)st.st_size + 1);
	if (!text) {
		close(fd);
		say("SYS FATAL: out of memory for /plan\n");
		return 0;
	}
	len = read(fd, text, (size_t)st.st_size);
	close(fd);
	if (len < 0) {
		free(text);
		say("SYS FATAL: read(/plan) errno=%d\n", errno);
		return 0;
	}
	text[len] = '\0';

	for (line = strtok_r(text, "\n", &save); line;
	     line = strtok_r(NULL, "\n", &save)) {
		char *tok[MAX_ARGS + 2];
		int ntok, i;

		if (!*line || *line == '#')
			continue;
		if (count == MAX_CASES) {
			say("SYS FATAL: more than %d cases\n", MAX_CASES);
			break;
		}
		if (strlen(line) >= LINE_MAX_LEN) {
			say("SYS FATAL: /plan line too long\n");
			break;
		}
		strcpy(cases[count].line, line);
		ntok = split(cases[count].line, tok, MAX_ARGS + 2);
		if (ntok < 4) {
			say("SYS FATAL: bad /plan line (%d tokens): %s\n",
			    ntok, line);
			break;
		}
		snprintf(cases[count].id, sizeof(cases[count].id), "%s", tok[0]);
		cases[count].timeout = (unsigned int)strtoul(tok[1], NULL, 10);
		snprintf(cases[count].cwd, sizeof(cases[count].cwd), "%s", tok[2]);
		if (cases[count].timeout == 0) {
			say("SYS FATAL: case %s has timeout 0\n",
			    cases[count].id);
			break;
		}
		for (i = 3; i < ntok && i - 3 < MAX_ARGS; i++)
			cases[count].argv[i - 3] = tok[i];
		cases[count].argv[ntok - 3] = NULL;
		count++;
	}
	free(text);
	return count;
}

static void reap_orphans(void)
{
	while (waitpid(-1, NULL, WNOHANG) > 0)
		;
}

static void run_case(struct case_spec *spec)
{
	pid_t pid;
	int status = 0, rc;

	say("SYS CASE BEGIN %s\n", spec->id);

	pid = fork();
	if (pid < 0) {
		say("SYS FATAL: fork errno=%d\n", errno);
		say("SYS CASE END %s rc=125 status=exit\n", spec->id);
		return;
	}
	if (pid == 0) {
		/* Own process group: a timeout kill must reach the case's
		 * children, not the supervisor. */
		setpgid(0, 0);
		if (spec->cwd[0] != '-' && chdir(spec->cwd)) {
			fprintf(stdout, "SYS FATAL: chdir(%s) errno=%d\n",
				spec->cwd, errno);
			fflush(stdout);
			_exit(125);
		}
		execv(spec->argv[0], spec->argv);
		fprintf(stdout, "SYS FATAL: execv(%s) errno=%d\n",
			spec->argv[0], errno);
		fflush(stdout);
		_exit(127);
	}
	setpgid(pid, pid);

	timed_out = 0;
	alarm(spec->timeout);
	for (;;) {
		pid_t got = waitpid(pid, &status, 0);
		if (got == pid)
			break;
		if (got < 0 && errno == EINTR) {
			if (timed_out) {
				int tries;

				alarm(0);
				kill(-pid, SIGKILL);
				kill(pid, SIGKILL);
				/* A guest stuck in an uninterruptible kernel path
				 * cannot be reaped; do not wedge PID 1 with it.
				 * The host's no-progress watchdog owns that
				 * case (status=host-timeout). */
				for (tries = 0; tries < 100; tries++) {
					pid_t w = waitpid(pid, &status, WNOHANG);
					if (w == pid)
						break;
					usleep(20000);
				}
				say("\nSYS CASE END %s rc=124 status=timeout\n",
				    spec->id);
				reap_orphans();
				return;
			}
			continue;
		}
		timed_out = 0;
		break;
	}
	alarm(0);

	if (WIFEXITED(status)) {
		rc = WEXITSTATUS(status);
		say("\nSYS CASE END %s rc=%d status=exit\n", spec->id, rc);
	} else if (WIFSIGNALED(status)) {
		rc = 128 + WTERMSIG(status);
		say("\nSYS CASE END %s rc=%d status=signal\n",
		    spec->id, rc);
	} else {
		say("\nSYS CASE END %s rc=125 status=exit\n", spec->id);
	}
	reap_orphans();
}

int main(void)
{
	static struct case_spec cases[MAX_CASES];
	struct sigaction sa;
	int count, i;

	setvbuf(stdout, NULL, _IOLBF, 0);
	memset(&sa, 0, sizeof(sa));
	sa.sa_handler = on_alarm;
	sigemptyset(&sa.sa_mask);
	sa.sa_flags = 0;          /* no SA_RESTART: waitpid must return EINTR */
	sigaction(SIGALRM, &sa, NULL);

	setup_mounts();
	setenv("PATH", "/bin:/sbin:.", 1);
	say("SYS START\n");

	count = load_cases(cases);
	for (i = 0; i < count; i++)
		run_case(&cases[i]);

	say("SYS DONE cases=%d\n", count);
	sync();
	_exit(0);
}
