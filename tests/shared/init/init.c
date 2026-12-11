/*
 * init.c — DADAO Linux M14 K0 MVP init (static musl user program).
 *
 * Purpose: the first user program the K1 kernel must be able to run from the
 * built-in initramfs.  It exercises exactly the four syscalls the K0 MVP is
 * scoped to (`.tao/contracts/contract-syscall.md`//; syscall numbers
 * come from the locked kernel `scripts/syscall.tbl`, never from a literal
 * here — the C code uses the musl headers' `SYS_*` macros):
 *
 *   getpid      (172)  pid must be > 0
 *   write       (64)  banner to fd 1 (partial writes are retried), errors
 *                      and diagnostics to fd 2 (best effort)
 *   brk         (214)  read the break, grow it by one DADAO page (64 KiB),
 *                      read it back to confirm
 *   exit_group  (94)  normal exit 0
 *
 * Exit codes (deliberately distinguishable so the kernel-side smoke can tell
 * which step failed):
 *
 *   0  success
 *   2  write(2) failed on fd 1
 *   3  getpid(2) returned <= 0
 *   4  brk(2) failed (read, grow or re-check)
 *
 * Two builds come out of this one source:
 *
 *   * target build (default): linked with musl `crt1.o` + `libc.a` by
 *     `userland/images/minifs/make_initramfs.py`; runs under the Linux kernel.
 *   * host build (`-DHOST_TEST`, driven by `tests/shared/init/host_test.c`):
 *     the three kernel calls are replaced by injectable shims so the error
 *     logic is unit-testable on the host build machine (the target ELF cannot
 *     run before the kernel exists).  This branch never reaches the ELF.
 */

#ifdef HOST_TEST

/* Host-unit-test shims (tests/shared/init/host_test.c).  They return the same
 * raw shape as the kernel calls: byte count / -1, pid / <= 0, break address /
 * negative errno. */
long host_test_write(int fd, const void *buf, unsigned long len);
long host_test_getpid(void);
long host_test_brk(unsigned long addr);
int host_test_errno(void);

#define INIT_WRITE(fd, buf, len) host_test_write((fd), (buf), (len))
#define INIT_GETPID() host_test_getpid()
#define INIT_BRK(addr) host_test_brk(addr)
#define INIT_ERRNO() host_test_errno()
#define INIT_EINTR 4 /* arbitrary non-zero: the host shim never sets it */

#else /* target build: the real musl / kernel surface */

#include <errno.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/syscall.h>

#define INIT_WRITE(fd, buf, len) ((long)write((fd), (buf), (len)))
#define INIT_GETPID() ((long)getpid())
#define INIT_BRK(addr) ((long)syscall(SYS_brk, (void *)(addr)))
#define INIT_ERRNO() (errno)
#define INIT_EINTR EINTR

#endif

#define INIT_PAGE_SIZE 65536UL /* DADAO ordinary page: 64 KiB */
#define INIT_BRK_GROW INIT_PAGE_SIZE

#define INIT_EXIT_OK 0
#define INIT_EXIT_WRITE 2
#define INIT_EXIT_PID 3
#define INIT_EXIT_BRK 4

static unsigned long init_strlen(const char *s)
{
	unsigned long n = 0;
	while (s[n] != '\0')
		n++;
	return n;
}

/* Append `s` to buf at off; the banner buffer is sized for the widest pid. */
static unsigned long init_put_str(char *buf, unsigned long off, const char *s)
{
	while (*s != '\0')
		buf[off++] = *s++;
	return off;
}

static unsigned long init_put_dec(char *buf, unsigned long off, unsigned long v)
{
	char digits[20];
	unsigned long n = 0;

	do {
		digits[n++] = (char)('0' + (int)(v % 10UL));
		v /= 10UL;
	} while (v != 0UL);
	while (n != 0UL)
		buf[off++] = digits[--n];
	return off;
}

/* Write the whole buffer to `fd`, retrying partial writes and EINTR. */
static int init_write_all(int fd, const char *buf, unsigned long len)
{
	while (len != 0UL) {
		long n = INIT_WRITE(fd, buf, len);

		if (n < 0) {
			if (INIT_ERRNO() == INIT_EINTR)
				continue;
			return -1;
		}
		if (n == 0)
			return -1;
		buf += n;
		len -= (unsigned long)n;
	}
	return 0;
}

/* Best-effort diagnostic on fd 2, then return the step's exit code. */
static int init_fail(int code, const char *msg)
{
	(void)init_write_all(2, msg, init_strlen(msg));
	return code;
}

/* Banner: "init: pid=<n>\n" — built by hand (no stdio in the MVP). */
static unsigned long init_format_banner(char *buf, unsigned long pid)
{
	unsigned long off = 0;

	off = init_put_str(buf, off, "init: pid=");
	off = init_put_dec(buf, off, pid);
	off = init_put_str(buf, off, "\n");
	return off;
}

#ifndef HOST_TEST
/*
 * m20-linux-015: the user half of the MemRAS probe.
 *
 * Invoked as `/init.musl memras-test` from a shell so the kernel's real
 * `execve` -> `setup_arg_pages()` -> `start_thread()` path built this stack.
 * It verifies (from the user side) what that path must have produced:
 *
 *   - `ra0.MRPTR == sp_top - 8` and the slot at `sp_top - 8` is zero;
 *   - every byte of argc/argv/envp/auxv/strings is below `sp_top - 64 KiB - 16`;
 *   - a call chain deeper than 63 entries does not raise RASOF, spills into
 *     `[sp_top - 64 KiB, sp_top)`, and leaves argv/env untouched;
 *   - after it returns, RACNT/MRPTR are back where they started.
 *
 * The line it prints is judged by `kernel/tests/unit/linux/memras_probe.py`.  Running
 * init normally (`/init`, or `init.musl` without the argument) is unchanged.
 */
#define MEMRAS_SIZE	0x10000UL
#define MEMRAS_TOP_MASK	0x0000ffffffffffffUL
#define MEMRAS_DEPTH	96UL
#define AT_RANDOM	25UL

static int memras_argc;
static char **memras_argv;
static char **memras_envp;

int init_main(void);
static __attribute__((noinline)) unsigned long memras_deep_a(unsigned long n);
static __attribute__((noinline)) unsigned long memras_deep_b(unsigned long n);

static inline unsigned long memras_read_ra0(void)
{
	unsigned long value;

	__asm__ __volatile__("ra2rd {%0}, {ra0}" : "=r"(value));
	return value;
}

static __attribute__((noinline)) unsigned long memras_strlen_u(const char *s)
{
	const volatile char *p = s;
	unsigned long n = 0;

	while (p[n] != '\0')
		n++;
	return n;
}

static int memras_streq(const char *a, const char *b)
{
	while (*a != '\0' && *a == *b) {
		a++;
		b++;
	}
	return *a == *b;
}

/* Highest address (inclusive) of an [addr, addr+len) region. */
static void memras_see(unsigned long *max, unsigned long addr, unsigned long len)
{
	if (len != 0UL && addr + len - 1UL > *max)
		*max = addr + len - 1UL;
}

static unsigned long memras_hash_strings(void)
{
	unsigned long h = 1469598103934665603UL;	/* FNV-1a offset */
	int i;

	for (i = 0; i < memras_argc; i++) {
		const char *s = memras_argv[i];

		while (*s != '\0') {
			h ^= (unsigned char)*s++;
			h *= 1099511628211UL;
		}
		h ^= 0xffUL;
		h *= 1099511628211UL;
	}
	for (i = 0; memras_envp[i] != 0; i++) {
		const char *s = memras_envp[i];

		while (*s != '\0') {
			h ^= (unsigned char)*s++;
			h *= 1099511628211UL;
		}
		h ^= 0xfeUL;
		h *= 1099511628211UL;
	}
	return h;
}

static unsigned long memras_data_max(void)
{
	unsigned long max = 0;
	char **e;
	unsigned long *aux;
	int i;

	memras_see(&max, (unsigned long)(memras_argv - 1), sizeof(unsigned long));
	memras_see(&max, (unsigned long)memras_argv,
		   (unsigned long)(memras_argc + 1) * sizeof(char *));
	for (i = 0; i < memras_argc; i++)
		memras_see(&max, (unsigned long)memras_argv[i],
			   memras_strlen_u(memras_argv[i]) + 1UL);

	for (e = memras_envp; *e != 0; e++)
		memras_see(&max, (unsigned long)*e, memras_strlen_u(*e) + 1UL);
	memras_see(&max, (unsigned long)memras_envp,
		   (unsigned long)(e - memras_envp + 1) * sizeof(char *));

	aux = (unsigned long *)(e + 1);
	while (!(aux[0] == 0UL && aux[1] == 0UL)) {
		memras_see(&max, (unsigned long)aux, 2UL * sizeof(unsigned long));
		if (aux[0] == AT_RANDOM)
			memras_see(&max, aux[1], 16UL);
		aux += 2;
	}
	memras_see(&max, (unsigned long)aux, 2UL * sizeof(unsigned long));
	return max;
}

/*
 * A two-site mutual recursion: C2 folding would collapse a self-recursion of
 * one call site, so the chain has to alternate A -> B -> A.
 */
static __attribute__((noinline)) unsigned long memras_deep_a(unsigned long n)
{
	volatile unsigned long pad[8];

	pad[0] = n;
	if (n == 0UL)
		return 1UL;
	return memras_deep_b(n - 1UL) + 1UL;
}

static __attribute__((noinline)) unsigned long memras_deep_b(unsigned long n)
{
	volatile unsigned long pad[8];

	pad[0] = n;
	if (n == 0UL)
		return 1UL;
	return memras_deep_a(n - 1UL) + 1UL;
}

static unsigned long memras_put_hex(char *buf, unsigned long off,
				    unsigned long value)
{
	int shift;

	buf[off++] = '0';
	buf[off++] = 'x';
	for (shift = 60; shift >= 0; shift -= 4)
		buf[off++] = "0123456789abcdef"[(value >> shift) & 0xfUL];
	return off;
}

static unsigned long memras_put_dec(char *buf, unsigned long off,
				    unsigned long value)
{
	char digits[24];
	unsigned long n = 0;

	do {
		digits[n++] = (char)('0' + (value % 10UL));
		value /= 10UL;
	} while (value != 0UL);
	while (n != 0UL)
		buf[off++] = digits[--n];
	return off;
}

static int memras_selftest(void)
{
	unsigned long ra0 = memras_read_ra0();
	unsigned long racnt = (ra0 >> 48) & 0x3fUL;
	unsigned long mrptr = ra0 & MEMRAS_TOP_MASK;
	unsigned long sp_top = mrptr + 8UL;
	unsigned long sentinel = 0;
	unsigned long data_max = 0;
	unsigned long limit = 0;
	unsigned long hash0 = 0;
	unsigned long hash1, sum, ra1, racnt1, mrptr1;
	unsigned long addr, lo = 0, hi = 0, bad = 0;
	unsigned long code_min, code_max, low;
	unsigned long spills = 0;
	unsigned long sp_argc = (unsigned long)(memras_argv - 1);
	char line[512];
	unsigned long off = 0;
	int ok = 1;

	/*
	 * The spill entries are return addresses inside this program's text.
	 * Bound them by the real function addresses (generous margin, still far
	 * from the user stack, which is what proves a spill is not a stack word).
	 */
	code_min = (unsigned long)&memras_deep_a;
	code_max = (unsigned long)&memras_deep_a;
	low = (unsigned long)&memras_deep_b;
	if (low < code_min)
		code_min = low;
	if (low > code_max)
		code_max = low;
	low = (unsigned long)&memras_selftest;
	if (low < code_min)
		code_min = low;
	if (low > code_max)
		code_max = low;
	low = (unsigned long)&init_main;
	if (low < code_min)
		code_min = low;
	if (low > code_max)
		code_max = low;
	code_min -= 0x20000UL;
	code_max += 0x20000UL;

	if (!memras_streq(memras_argv[1], "memras-test")) {
		/* Not our invocation: behave exactly like before. */
		return INIT_EXIT_OK;
	}

	/*
	 * MemRAS disabled (the RA0 injection, or a broken start_thread): do not
	 * dereference the (absent) MemRAS; run the same chain so the depth-96
	 * push reaches RACNT == 63 and raises RASOF.  If it somehow returns,
	 * report the failure.
	 */
	if (mrptr == 0UL) {
		sum = memras_deep_a(MEMRAS_DEPTH);
		(void)sum;
		return 1;
	}

	limit = sp_top - MEMRAS_SIZE - 0x10UL;
	sentinel = *(volatile unsigned long *)(sp_top - 8UL);
	data_max = memras_data_max();
	hash0 = memras_hash_strings();

	if ((mrptr & 7UL) != 0UL || racnt > 63UL)
		ok = 0;
	if ((ra0 >> 54) != 0UL)
		ok = 0;
	if (sentinel != 0UL)
		ok = 0;
	if (sp_argc > limit)
		ok = 0;
	if (data_max > limit)
		ok = 0;
	if (((unsigned long *)memras_argv)[-1] != (unsigned long)memras_argc)
		ok = 0;

	sum = memras_deep_a(MEMRAS_DEPTH);
	ra1 = memras_read_ra0();
	racnt1 = (ra1 >> 48) & 0x3fUL;
	mrptr1 = ra1 & MEMRAS_TOP_MASK;
	if (sum != MEMRAS_DEPTH + 1UL)
		ok = 0;
	/*
	 * The excursion spills the frames that were already live when it
	 * started, so they need not come back to RegRAS: the logical depth is
	 * RACNT plus the entries still parked in MemRAS.  It must equal the
	 * depth the test started at, and MRPTR must not move up past its start.
	 */
	if (mrptr1 > mrptr ||
	    racnt1 + ((mrptr - mrptr1) >> 3) != racnt)
		ok = 0;
	if (*(volatile unsigned long *)(sp_top - 8UL) != 0UL)
		ok = 0;

	for (addr = sp_top - MEMRAS_SIZE; addr < sp_top - 8UL; addr += 8UL) {
		unsigned long value = *(volatile unsigned long *)addr;

		if (value == 0UL)
			continue;
		spills++;
		if (lo == 0UL)
			lo = addr;
		hi = addr;
		low = value & MEMRAS_TOP_MASK;
		if ((value & 3UL) != 0UL || low < code_min || low > code_max)
			bad++;
	}
	if (spills == 0UL || hi != sp_top - 16UL || lo < sp_top - MEMRAS_SIZE)
		ok = 0;

	hash1 = memras_hash_strings();
	if (hash1 != hash0)
		ok = 0;

	off = init_put_str(line, off, "memras: sp_top=");
	off = memras_put_hex(line, off, sp_top);
	off = init_put_str(line, off, " ra0=");
	off = memras_put_hex(line, off, ra0);
	off = init_put_str(line, off, " racnt=");
	off = memras_put_dec(line, off, racnt);
	off = init_put_str(line, off, " mrptr=");
	off = memras_put_hex(line, off, mrptr);
	off = init_put_str(line, off, " racnt2=");
	off = memras_put_dec(line, off, racnt1);
	off = init_put_str(line, off, " mrptr2=");
	off = memras_put_hex(line, off, mrptr1);
	off = init_put_str(line, off, " argc=");
	off = memras_put_dec(line, off, (unsigned long)memras_argc);
	off = init_put_str(line, off, " argv_m1=");
	off = memras_put_dec(line, off, ((unsigned long *)memras_argv)[-1]);
	off = init_put_str(line, off, " sentinel=");
	off = memras_put_hex(line, off, sentinel);
	off = init_put_str(line, off, " sp=");
	off = memras_put_hex(line, off, sp_argc);
	off = init_put_str(line, off, " data_max=");
	off = memras_put_hex(line, off, data_max);
	off = init_put_str(line, off, " limit=");
	off = memras_put_hex(line, off, limit);
	off = init_put_str(line, off, " depth=");
	off = memras_put_dec(line, off, MEMRAS_DEPTH);
	off = init_put_str(line, off, " sum=");
	off = memras_put_dec(line, off, sum);
	off = init_put_str(line, off, " spills=");
	off = memras_put_dec(line, off, spills);
	off = init_put_str(line, off, " spill_lo=");
	off = memras_put_hex(line, off, lo);
	off = init_put_str(line, off, " spill_hi=");
	off = memras_put_hex(line, off, hi);
	off = init_put_str(line, off, " bad=");
	off = memras_put_dec(line, off, bad);
	off = init_put_str(line, off, " hash_ok=");
	off = memras_put_dec(line, off, hash0 == hash1);
	off = init_put_str(line, off, " rc=");
	off = memras_put_dec(line, off, ok ? 0UL : 1UL);
	line[off++] = '\n';
	if (init_write_all(1, line, off) != 0)
		return INIT_EXIT_WRITE;
	return ok ? INIT_EXIT_OK : 1;
}
#endif /* !HOST_TEST */

/*
 * Body of init.  Returns the process exit code before calling anything that
 * does not return; the target `main` wraps it with _Exit() (= exit_group).
 */
int init_main(void)
{
	static const char brk_ok[] = "init: brk +65536 ok\n";
	char banner[64];
	unsigned long len;
	long pid, cur, want, got, chk;

	pid = INIT_GETPID();
	if (pid <= 0)
		return init_fail(INIT_EXIT_PID, "init: getpid failed\n");

	len = init_format_banner(banner, (unsigned long)pid);
	if (init_write_all(1, banner, len) != 0)
		return init_fail(INIT_EXIT_WRITE, "init: write fd1 failed\n");

	cur = INIT_BRK(0UL);
	if (cur < 0)
		return init_fail(INIT_EXIT_BRK, "init: brk read failed\n");

	want = cur + (long)INIT_BRK_GROW;
	got = INIT_BRK((unsigned long)want);
	if (got < want)
		return init_fail(INIT_EXIT_BRK, "init: brk grow failed\n");

	chk = INIT_BRK(0UL);
	if (chk != got)
		return init_fail(INIT_EXIT_BRK, "init: brk recheck failed\n");

	if (init_write_all(1, brk_ok, sizeof(brk_ok) - 1) != 0)
		return init_fail(INIT_EXIT_WRITE, "init: write fd1 failed\n");

	return INIT_EXIT_OK;
}

#ifndef HOST_TEST
int main(int argc, char **argv, char **envp)
{
	memras_argc = argc;
	memras_argv = argv;
	memras_envp = envp;
	if (argc > 1 && memras_argv[1] != 0 &&
	    memras_streq(memras_argv[1], "memras-test"))
		_Exit(memras_selftest());
	_Exit(init_main());
}
#endif
