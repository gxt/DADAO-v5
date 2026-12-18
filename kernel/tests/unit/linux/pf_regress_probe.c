#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <signal.h>
#include <setjmp.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <sys/syscall.h>
#define PG 65536
static sigjmp_buf jb;
static volatile int sg;
static void h(int s) { sg = s; siglongjmp(jb, 1); }

static int do_futex_wake_op(int *w, int *u2, int val3)
{
	errno = 0;
	return syscall(SYS_futex, w, 5 | 128, 1, (void *)0, u2, val3);
}

int main(int c, char **v)
{
	const char *t = c > 1 ? v[1] : "";
	setvbuf(stdout, 0, _IONBF, 0);

	if (!strcmp(t, "refault")) {
		volatile char *p = mmap(0, PG, 3, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
		signal(SIGSEGV, h);
		volatile int i = 0;
		if (sigsetjmp(jb, 1)) {
			printf("refault: 第 %d 次合法写入收到信号 %d BUG\n", i + 1, sg);
			return 1;
		}
		for (i = 0; i < 20; i++) {
			p[8] = i;
			madvise((void *)p, PG, MADV_DONTNEED);
		}
		printf("refault: 20 次 OK\n");
		return 0;
	}
	if (!strcmp(t, "reread")) {
		volatile char *p = mmap(0, PG, 3, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
		signal(SIGSEGV, h);
		static volatile int i;
		if (sigsetjmp(jb, 1)) {
			printf("reread: 第 %d 次合法读取收到信号 %d BUG\n", i + 1, sg);
			return 1;
		}
		for (i = 0; i < 20; i++) {
			(void)p[8];
			madvise((void *)p, PG, MADV_DONTNEED);
		}
		printf("reread: 20 次 OK\n");
		return 0;
	}
	if (!strcmp(t, "sigbus")) {
		int f = open("/tmp/x", O_RDWR | O_CREAT | O_TRUNC, 0600);
		if (ftruncate(f, PG))
			perror("ftruncate");
		volatile char *p = mmap(0, 2 * PG, PROT_READ, MAP_SHARED, f, 0);
		if (p == MAP_FAILED) {
			perror("mmap");
			return 2;
		}
		sg = 0;
		signal(SIGSEGV, h);
		signal(SIGBUS, h);
		if (!sigsetjmp(jb, 1)) {
			(void)p[0];
			(void)p[PG + 8];
		}
		printf("sigbus: 收到信号 %d (期望 SIGBUS=%d) %s\n", sg, SIGBUS,
		       sg == SIGBUS ? "OK" : "BUG");
		return 0;
	}
	if (!strcmp(t, "fork2")) {
		volatile char *p = mmap(0, PG, 3, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
		p[0] = 1;
		int q[2], r[2];
		if (pipe(q) || pipe(r))
			return 2;
		mprotect((void *)p, PG, PROT_READ);
		pid_t a = fork();
		if (!a) {
			char b;
			(void)p[0];
			write(r[1], "r", 1);
			read(q[0], &b, 1);
			printf("fork2: 子进程1 读到 %d (期望 1) %s\n", p[0],
			       p[0] == 1 ? "OK" : "BUG");
			_exit(0);
		}
		char b;
		read(r[0], &b, 1);
		mprotect((void *)p, PG, 3);
		pid_t d = fork();
		if (!d)
			_exit(0);
		waitpid(d, 0, 0);
		p[0] = 77;
		write(q[1], "g", 1);
		waitpid(a, 0, 0);

		/*
		 * An exclusive page across a fork: parent_cow_page() must hand
		 * the parent PTE back its write permission, so the parent store
		 * takes no page fault.  Under the shared-page scenario above the
		 * same predicate must keep it read-only (the store copies).
		 */
		volatile char *x = mmap(0, PG, 3, MAP_PRIVATE | MAP_ANONYMOUS,
					-1, 0);
		if (x == MAP_FAILED)
			return 2;
		x[0] = 3;
		pid_t e = fork();
		if (!e)
			_exit(0);
		waitpid(e, 0, 0);
		struct rusage u0, u1;
		long dflt = -1;
		if (!getrusage(RUSAGE_SELF, &u0)) {
			x[0] = 9;
			if (!getrusage(RUSAGE_SELF, &u1))
				dflt = (long)(u1.ru_minflt - u0.ru_minflt);
		}
		printf("fork2: 父独占页回写缺页 %ld (期望 0) %s\n",
		       dflt, (dflt == 0 && x[0] == 9) ? "OK" : "BUG");
		return 0;
	}
	if (!strcmp(t, "futexrw")) {
		int *u = mmap(0, PG, 3, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
		u[0] = 0;
		static int w;
		long r = do_futex_wake_op(&w, u, (1 << 12));
		printf("futexrw: 返回 %ld errno=%d 页值=%d\n", r, errno, u[0]);
		return 0;
	}
	if (!strcmp(t, "futexro")) {
		int *u = mmap(0, PG, 3, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
		u[0] = 0;
		mprotect(u, PG, PROT_READ);
		static int w;
		long r = do_futex_wake_op(&w, u, (1 << 12));
		printf("futexro: 返回 %ld errno=%d 页值=%d\n", r, errno, u[0]);
		return 0;
	}
	if (!strcmp(t, "futexcx")) {
		int *u = mmap(0, PG, 3, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
		u[0] = 0;
		mprotect(u, PG, PROT_READ);
		errno = 0;
		long r = syscall(SYS_futex, u, 6 | 128, 0, (void *)0,
				 (void *)0, 0);
		printf("futexcx: 返回 %ld errno=%d 页值=%d\n", r, errno, u[0]);
		return 0;
	}
	if (!strcmp(t, "futexcow")) {
		int *u = mmap(0, PG, 3, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
		int pfd[2];
		u[0] = 5;
		if (pipe(pfd))
			return 2;
		mprotect(u, PG, PROT_READ);
		pid_t ch = fork();
		if (!ch) {
			static int w;
			long r;
			int e;
			mprotect(u, PG, PROT_READ | PROT_WRITE);
			r = do_futex_wake_op(&w, u, (1 << 12));
			e = errno;
			{
				int out[3] = { (int)r, e, u[0] };
				write(pfd[1], out, sizeof(out));
			}
			_exit(0);
		}
		int out[3] = { 0, 0, 0 };
		read(pfd[0], out, sizeof(out));
		waitpid(ch, 0, 0);
		printf("futexcow: 子返回 %d errno=%d 子页值=%d 父页值=%d (期望 0 0 1 5) %s\n",
		       out[0], out[1], out[2], u[0],
		       (out[0] == 0 && out[1] == 0 && out[2] == 1 && u[0] == 5)
			       ? "OK" : "BUG");
		return 0;
	}
	if (!strcmp(t, "pfdisabled")) {
		/*
		 * A private FUTEX_WAKE_OP on a read-only anonymous page that has
		 * no PTE yet: get_user() runs with pagefaults disabled.  The
		 * fault must be rejected before any fault handling (fixup ->
		 * -EFAULT) and must not populate the page.
		 */
		int *u = mmap(0, PG, PROT_READ, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
		unsigned char vec0 = 0xff, vec1 = 0xff;
		static int w;
		long r;
		int e;
		if (u == MAP_FAILED)
			return 2;
		if (mincore(u, PG, &vec0))
			vec0 = 0xee;
		r = do_futex_wake_op(&w, u, (1 << 12));
		e = errno;
		if (mincore(u, PG, &vec1))
			vec1 = 0xee;
		printf("pfdisabled: 返回 %ld errno=%d mincore=%u/%u (期望 0 0/0) %s\n",
		       r, e, vec0 & 1, vec1 & 1,
		       (vec0 & 1) == 0 && (vec1 & 1) == 0 ? "OK" : "BUG");
		return 0;
	}
	if (!strcmp(t, "nopage")) {
		/*
		 * Warm tmpfs page + fault-around (debugfs fault_around_bytes =
		 * 2 pages): filemap_map_pages returns VM_FAULT_NOPAGE for the
		 * faulting page after installing its PTE.  The access must
		 * succeed, not become SIGSEGV.
		 */
		char *buf = malloc(3 * PG);
		char *path = "/tmp/fa";
		int f, fd, vec = -1;
		volatile char *p;
		if (!buf)
			return 2;
		memset(buf, 0x5a, 3 * PG);
		mkdir("/d", 0755);
		if (mount("none", "/d", "debugfs", 0, NULL)) {
			printf("nopage: debugfs mount errno=%d BUG\n", errno);
			return 1;
		}
		fd = open("/d/fault_around_bytes", O_WRONLY);
		if (fd < 0 || write(fd, "131072\n", 7) != 7) {
			printf("nopage: fault_around_bytes write errno=%d BUG\n",
			       errno);
			return 1;
		}
		close(fd);
		f = open(path, O_RDWR | O_CREAT | O_TRUNC, 0600);
		if (f < 0 || write(f, buf, 3 * PG) != 3 * PG)
			return 2;
		close(f);
		f = open(path, O_RDONLY);
		p = mmap(0, 2 * PG, PROT_READ, MAP_PRIVATE, f, 0);
		if (p == MAP_FAILED)
			return 2;
		sg = 0;
		signal(SIGSEGV, h);
		signal(SIGBUS, h);
		if (!sigsetjmp(jb, 1))
			vec = (unsigned char)p[8];
		printf("nopage: 信号 %d 值=%d (期望 0 90) %s\n", sg, vec,
		       (sg == 0 && vec == 0x5a) ? "OK" : "BUG");
		return 0;
	}
	return 9;
}
