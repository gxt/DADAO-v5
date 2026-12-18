/*
 * /dev/console termios and job-control probe (static musl /init program).
 *
 * Host driver: console_termios_probe.py, which feeds the console over a pty
 * and checks the "P<n> ... ok=1" markers plus the echoed bytes.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

static int fails;

static void out(const char *s, size_t n)
{
	while (n) {
		ssize_t w = write(1, s, n);

		if (w <= 0)
			break;
		s += w;
		n -= (size_t)w;
	}
}

static void say(const char *s)
{
	out(s, strlen(s));
}

static void sayf(const char *fmt, ...)
{
	char buf[256];
	va_list ap;
	int n;

	va_start(ap, fmt);
	n = vsnprintf(buf, sizeof(buf), fmt, ap);
	va_end(ap);
	if (n > 0)
		out(buf, (size_t)(n < (int)sizeof(buf) ? n : (int)sizeof(buf) - 1));
}

static void report(const char *name, int ok, const char *detail)
{
	if (!ok)
		fails++;
	sayf("%s ok=%d%s%s\n", name, ok, detail && *detail ? " " : "",
	     detail ? detail : "");
}

static int set_fg(pid_t pgrp)
{
	sigset_t set, old;
	int r;

	sigemptyset(&set);
	sigaddset(&set, SIGTTOU);
	sigprocmask(SIG_BLOCK, &set, &old);
	r = tcsetpgrp(0, pgrp);
	sigprocmask(SIG_SETMASK, &old, NULL);
	return r;
}

static void phase_canonical(void)
{
	char buf[128];
	ssize_t n;

	say("PROBE canon-line1-ready\n");
	n = read(0, buf, sizeof(buf));
	report("P1 line1", n == 6 && memcmp(buf, "hello\n", 6) == 0, "");
	sayf("P1 line1-len len=%d\n", (int)n);

	say("PROBE canon-bs-ready\n");
	n = read(0, buf, sizeof(buf));
	report("P1 bs", n == 3 && memcmp(buf, "ac\n", 3) == 0, "");

	say("PROBE canon-bs2-ready\n");
	n = read(0, buf, sizeof(buf));
	report("P1 bs2", n == 3 && memcmp(buf, "xz\n", 3) == 0, "");

}

static void phase_canon_eof(void)
{
	char buf[8];
	char b2[8];
	char b3[8];
	char b4[8];
	ssize_t n1, n2, n3, n4;

	say("PROBE canon-eof-ready\n");
	n1 = read(0, buf, sizeof(buf));
	report("P1 eof", n1 == 2 && memcmp(buf, "ab", 2) == 0, "");
	sayf("P1 eof-len n1=%d\n", (int)n1);

	say("PROBE canon-eof-reread-ready\n");
	n2 = read(0, b2, sizeof(b2));
	report("P1 eof-reread", n2 == 3 && memcmp(b2, "cd\n", 3) == 0, "");
	sayf("P1 eof-reread-len n2=%d\n", (int)n2);

	say("PROBE canon-eof-empty-ready\n");
	n3 = read(0, b3, sizeof(b3));
	report("P1 eof-empty", n3 == 0, "");
	sayf("P1 eof-empty-len n3=%d\n", (int)n3);

	say("PROBE canon-eof-after-empty-ready\n");
	n4 = read(0, b4, sizeof(b4));
	report("P1 eof-after-empty",
	       n4 == 3 && memcmp(b4, "ef\n", 3) == 0, "");
	sayf("P1 eof-after-empty-len n4=%d\n", (int)n4);
}

static void phase_canon_int(struct termios *initial)
{
	char buf[128];
	ssize_t n;
	/* Foreground child killed by ^C. */
	{
		int gate[2];
		pid_t pid, w;
		int st = 0, r;
		char ch;

		if (pipe(gate) < 0) {
			report("P2 sigint", 0, "");
		} else {
			pid = fork();
			if (pid == 0) {
				close(gate[1]);
				setpgid(0, getpid());
				if (read(gate[0], &ch, 1) != 1)
					_exit(30);
				close(gate[0]);
				n = read(0, buf, sizeof(buf));
				_exit(n < 0 ? 20 : 21);
			}
			if (pid < 0) {
				report("P2 sigint", 0, "");
			} else {
				close(gate[0]);
				setpgid(pid, pid);
				r = set_fg(pid);
				say("PROBE canon-int-ready\n");
				write(gate[1], "x", 1);
				close(gate[1]);
				w = waitpid(pid, &st, WUNTRACED);
				{
					int sig = WIFSIGNALED(st) ?
						  WTERMSIG(st) : -1;
					int stop = WIFSTOPPED(st) ?
						   WSTOPSIG(st) : -1;

					if (w == pid && WIFSTOPPED(st)) {
						kill(pid, SIGKILL);
						waitpid(pid, &st, 0);
					}
					set_fg(getpid());
					report("P2 sigint",
					       r == 0 && w == pid &&
					       sig == SIGINT, "");
					sayf("P2 sigint-detail sig=%d stop=%d\n",
					     sig, stop);
				}
			}
		}
	}
	(void)initial;
}

static void phase_raw(struct termios *initial)
{
	struct termios raw = *initial;
	struct termios got;
	unsigned char b, esc[3];
	ssize_t n;
	int i, r, g;
	size_t total;

	raw.c_lflag &= ~(ICANON | ECHO | ISIG);
	raw.c_cc[VMIN] = 1;
	raw.c_cc[VTIME] = 0;
	r = tcsetattr(0, TCSANOW, &raw);
	memset(&got, 0, sizeof(got));
	g = tcgetattr(0, &got);
	report("P3 raw-set",
	       r == 0 && g == 0 && !(got.c_lflag & (ICANON | ECHO | ISIG)) &&
	       (got.c_iflag & ICRNL) != 0 &&
	       (got.c_oflag & (OPOST | ONLCR)) == (OPOST | ONLCR) &&
	       got.c_cc[VMIN] == 1 && got.c_cc[VTIME] == 0, "");

	say("PROBE raw-byte-ready\n");
	n = read(0, &b, 1);
	report("P3 byte", n == 1 && b == 'x', "");
	sayf("P3 byte-val len=%d val=%02x\n", (int)n,
	     n == 1 ? (unsigned)b : 0);

	say("PROBE raw-esc-ready\n");
	memset(esc, 0, sizeof(esc));
	total = 0;
	for (i = 0; i < 3; i++) {
		n = read(0, &esc[i], 1);
		if (n != 1)
			break;
		total++;
	}
	report("P3 esc",
	       total == 3 && esc[0] == 0x1b && esc[1] == 0x5b &&
	       esc[2] == 0x41, "");
	sayf("P3 esc-hex len=%d hex=%02x%02x%02x\n", (int)total,
	     esc[0], esc[1], esc[2]);

	r = tcsetattr(0, TCSANOW, initial);
	memset(&got, 0, sizeof(got));
	g = tcgetattr(0, &got);
	report("P4 restore",
	       r == 0 && g == 0 &&
	       (got.c_lflag & (ICANON | ECHO | ISIG)) ==
	       (ICANON | ECHO | ISIG), "");

}

static void phase_canon_restored(struct termios *initial)
{
	char buf[128];
	ssize_t n;

	say("PROBE canon2-line-ready\n");
	n = read(0, buf, sizeof(buf));
	report("P4 line", n == 5 && memcmp(buf, "back\n", 5) == 0, "");
	sayf("P4 line-len len=%d\n", (int)n);
	(void)initial;
}

static void phase_pgrp(void)
{
	pid_t mypid = getpid();
	pid_t fg;
	int r1, r2, e1, e2;

	if (getpgrp() != mypid) {
		setpgid(0, mypid);
		set_fg(mypid);
	}
	fg = tcgetpgrp(0);
	report("P5 pgrp0", fg == mypid && getpgrp() == mypid, "");

	errno = 0;
	r1 = tcsetpgrp(0, -1);
	e1 = errno;
	errno = 0;
	r2 = tcsetpgrp(0, 2147483000);
	e2 = errno;
	report("P5 reject",
	       r1 == -1 && e1 == EINVAL && r2 == -1 && e2 == ESRCH, "");
	sayf("P5 reject-detail e1=%d e2=%d\n", e1, e2);

	/* A process in a different session may not claim the foreground. */
	{
		int pfd[2], res = 1, st = 0;
		pid_t pid;

		if (pipe(pfd) == 0) {
			pid = fork();
			if (pid == 0) {
				sigset_t set, old;
				int rc, err;

				close(pfd[0]);
				setsid();
				sigemptyset(&set);
				sigaddset(&set, SIGTTOU);
				sigprocmask(SIG_BLOCK, &set, &old);
				errno = 0;
				rc = tcsetpgrp(0, getpid());
				err = errno;
				sigprocmask(SIG_SETMASK, &old, NULL);
				res = (rc == -1 && err == ENOTTY) ? 0 : 1;
				write(pfd[1], &res, sizeof(res));
				_exit(0);
			}
			if (pid > 0) {
				close(pfd[1]);
				res = 1;
				read(pfd[0], &res, sizeof(res));
				waitpid(pid, &st, 0);
				report("P5 session",
				       res == 0 && WIFEXITED(st) &&
				       WEXITSTATUS(st) == 0, "");
				close(pfd[0]);
			} else {
				close(pfd[0]);
				close(pfd[1]);
				report("P5 session", 0, "");
			}
		} else {
			report("P5 session", 0, "");
		}
	}

	/* setpgid a child group and make it foreground: tcgetpgrp follows. */
	{
		int pfd[2], st = 0, fg_after = -1, ok = 0;
		pid_t pid, w;

		if (pipe(pfd) == 0) {
			pid = fork();
			if (pid == 0) {
				char ch;

				close(pfd[1]);
				setpgid(0, getpid());
				if (read(pfd[0], &ch, 1) != 1)
					_exit(31);
				close(pfd[0]);
				_exit(tcgetpgrp(0) == getpid() ? 0 : 3);
			}
			if (pid > 0) {
				close(pfd[0]);
				setpgid(pid, pid);
				set_fg(pid);
				fg_after = tcgetpgrp(0);
				write(pfd[1], "x", 1);
				close(pfd[1]);
				w = waitpid(pid, &st, 0);
				ok = fg_after == pid && w == pid &&
				     WIFEXITED(st) && WEXITSTATUS(st) == 0;
				set_fg(mypid);
			} else {
				close(pfd[0]);
				close(pfd[1]);
			}
		}
		report("P6 setget", ok, "");
		sayf("P6 setget-detail fg=%d child=%d\n", fg_after, (int)pid);
	}
}

static void phase_fg_int(struct termios *initial)
{
	int gate[2], st = 0, r = -1, ok = 0, sig = -1, stop = -1;
	pid_t pid, w;
	char buf[64], ch;

	if (pipe(gate) < 0) {
		report("P7 sigint", 0, "");
		return;
	}
	pid = fork();
	if (pid == 0) {
		ssize_t n;

		close(gate[1]);
		setpgid(0, getpid());
		if (read(gate[0], &ch, 1) != 1)
			_exit(32);
		close(gate[0]);
		n = read(0, buf, sizeof(buf));
		_exit(n < 0 ? 20 : 21);
	}
	close(gate[0]);
	setpgid(pid, pid);
	r = set_fg(pid);
	say("PROBE fg-int-ready\n");
	write(gate[1], "x", 1);
	close(gate[1]);
	w = waitpid(pid, &st, WUNTRACED);
	if (w == pid && WIFSIGNALED(st)) {
		sig = WTERMSIG(st);
		ok = (r == 0 && sig == SIGINT);
	} else if (w == pid && WIFSTOPPED(st)) {
		stop = WSTOPSIG(st);
		kill(pid, SIGKILL);
		waitpid(pid, &st, 0);
	}
	set_fg(getpid());
	report("P7 sigint", ok, "");
	sayf("P7 sigint-detail r=%d sig=%d stop=%d\n", r, sig, stop);
	(void)initial;
}

static void phase_fg_tstp(void)
{
	pid_t mypid = getpid();
	int gate[2], hold[2];
	int st = 0, stop_ok = 0, cont_ok = 0, ex_ok = 0;
	int stop_sig = -1;
	pid_t pid, w;
	char ch;

	if (pipe(gate) < 0 || pipe(hold) < 0) {
		report("P8 stop", 0, "");
		report("P8 cont", 0, "");
		report("P8 resumed", 0, "");
		return;
	}
	pid = fork();
	if (pid == 0) {
		ssize_t n;

		close(gate[1]);
		close(hold[1]);
		setpgid(0, getpid());
		if (read(gate[0], &ch, 1) != 1)
			_exit(33);
		close(gate[0]);
		n = read(0, (char[64]){0}, 64);
		read(hold[0], &ch, 1);
		close(hold[0]);
		_exit(n < 0 ? 0 : 21);
	}
	close(gate[0]);
	close(hold[0]);
	setpgid(pid, pid);
	set_fg(pid);
	say("PROBE fg-tstp-ready\n");
	write(gate[1], "x", 1);
	close(gate[1]);
	w = waitpid(pid, &st, WUNTRACED);
	if (w == pid && WIFSTOPPED(st)) {
		stop_sig = WSTOPSIG(st);
		stop_ok = stop_sig == SIGTSTP;
		sayf("P8 stop-pre w=%d stop=%d sig=%d st=%d\n", (int)w,
		     stop_sig, SIGTSTP, st);
		report("P8 stop", stop_ok, "");
		sayf("P8 stop-detail sig=%d\n", stop_sig);
		kill(-pid, SIGCONT);
		st = 0;
		w = waitpid(pid, &st, WCONTINUED);
		cont_ok = w == pid && WIFCONTINUED(st);
		write(hold[1], "x", 1);
		close(hold[1]);
		st = 0;
		w = waitpid(pid, &st, 0);
		ex_ok = w == pid && WIFEXITED(st) && WEXITSTATUS(st) == 0;
	} else {
		sayf("P8 stop-pre w=%d stop=%d sig=%d st=%d\n", (int)w,
		     WIFSTOPPED(st) ? WSTOPSIG(st) : -1,
		     WIFSIGNALED(st) ? WTERMSIG(st) : -1, st);
		report("P8 stop", 0, "");
		sayf("P8 stop-detail w=%d stop=%d sig=%d\n", (int)w,
		     WIFSTOPPED(st) ? WSTOPSIG(st) : -1,
		     WIFSIGNALED(st) ? WTERMSIG(st) : -1);
		if (w == pid) {
			kill(pid, SIGKILL);
			waitpid(pid, &st, 0);
		}
		close(hold[1]);
	}
	set_fg(mypid);
	report("P8 cont", cont_ok, "");
	report("P8 resumed", ex_ok, "");
}

static void phase_bg_read(void)
{
	int gate[2], st = 0, stop_ok = 0, ex_ok = 0;
	int stop_sig = -1;
	pid_t pid, w;
	char ch;

	if (pipe(gate) < 0) {
		report("P9 bgread", 0, "");
		return;
	}
	pid = fork();
	if (pid == 0) {
		ssize_t n;

		close(gate[1]);
		setpgid(0, getpid());
		if (read(gate[0], &ch, 1) != 1)
			_exit(34);
		close(gate[0]);
		n = read(0, (char[32]){0}, 32);
		_exit(n < 0 ? 0 : 21);
	}
	close(gate[0]);
	setpgid(pid, pid);
	write(gate[1], "x", 1);
	close(gate[1]);
	w = waitpid(pid, &st, WUNTRACED);
	if (w == pid && WIFSTOPPED(st)) {
		stop_sig = WSTOPSIG(st);
		stop_ok = stop_sig == SIGTTIN;
		kill(pid, SIGCONT);
		st = 0;
		w = waitpid(pid, &st, 0);
		ex_ok = w == pid && WIFEXITED(st) && WEXITSTATUS(st) == 0;
	} else if (w == pid) {
		ex_ok = WIFEXITED(st) && WEXITSTATUS(st) == 0;
	}
	report("P9 bgread", stop_ok && ex_ok, "");
	sayf("P9 bgread-detail stop=%d sig=%d exit=%d\n",
	     stop_ok, stop_sig, ex_ok);
}

static void phase_tostop(struct termios *initial)
{
	struct termios tt = *initial;
	int gate[2], st = 0, stop_ok = 0, ex_ok = 0;
	int stop_sig = -1;
	pid_t pid, w;
	char ch;

	tt.c_lflag |= TOSTOP;
	tcsetattr(0, TCSANOW, &tt);
	if (pipe(gate) < 0) {
		report("P10 tostop", 0, "");
		tcsetattr(0, TCSANOW, initial);
		return;
	}
	pid = fork();
	if (pid == 0) {
		ssize_t n;

		close(gate[1]);
		setpgid(0, getpid());
		if (read(gate[0], &ch, 1) != 1)
			_exit(35);
		close(gate[0]);
		n = write(1, "bgw\n", 4);
		_exit(n < 0 ? 0 : 21);
	}
	close(gate[0]);
	setpgid(pid, pid);
	write(gate[1], "x", 1);
	close(gate[1]);
	w = waitpid(pid, &st, WUNTRACED);
	if (w == pid && WIFSTOPPED(st)) {
		stop_sig = WSTOPSIG(st);
		stop_ok = stop_sig == SIGTTOU;
		tcsetattr(0, TCSANOW, initial);
		kill(pid, SIGCONT);
		st = 0;
		w = waitpid(pid, &st, 0);
		ex_ok = w == pid && WIFEXITED(st) && WEXITSTATUS(st) == 0;
	} else {
		tcsetattr(0, TCSANOW, initial);
		ex_ok = w == pid && WIFEXITED(st) && WEXITSTATUS(st) == 0;
	}
	report("P10 tostop", stop_ok && ex_ok, "");
	sayf("P10 tostop-detail stop=%d sig=%d exit=%d\n",
	     stop_ok, stop_sig, ex_ok);
}

int main(void)
{
	struct termios initial;

	memset(&initial, 0, sizeof(initial));
	if (tcgetattr(0, &initial) < 0) {
		report("P0 default", 0, "");
		return 1;
	}
	{
		int ok =
			(initial.c_iflag & (ICRNL | IXON)) == (ICRNL | IXON) &&
			(initial.c_oflag & (OPOST | ONLCR)) ==
				(OPOST | ONLCR) &&
			(initial.c_cflag & CSIZE) == CS8 &&
			(initial.c_cflag & CREAD) != 0 &&
			(initial.c_lflag &
			 (ISIG | ICANON | ECHO | ECHOE | ECHOK | ECHOCTL |
			  ECHOKE | IEXTEN)) ==
				(ISIG | ICANON | ECHO | ECHOE | ECHOK |
				 ECHOCTL | ECHOKE | IEXTEN) &&
			initial.c_cc[VMIN] == 1 &&
			initial.c_cc[VTIME] == 0 &&
			initial.c_cc[VINTR] == 0x03 &&
			initial.c_cc[VEOF] == 0x04 &&
			initial.c_cc[VSUSP] == 0x1a &&
			initial.c_cc[VERASE] == 0x7f &&
			cfgetospeed(&initial) == B9600;

		report("P0 default", ok, "");
	}

	phase_canonical();
	phase_pgrp();
	phase_canon_int(&initial);
	phase_raw(&initial);
	phase_canon_restored(&initial);
	phase_fg_int(&initial);
	phase_fg_tstp();
	phase_bg_read();
	phase_tostop(&initial);
	phase_canon_eof();

	tcsetattr(0, TCSANOW, &initial);
	sayf("PROBE end fails=%d\n", fails);
	return fails ? 1 : 0;
}
