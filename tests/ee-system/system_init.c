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
 * (kernel/tools/linux/suite/suite_init.c), with the three differences this task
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
 *   SYS CASE END <id> rc=<n> status=<exit|timeout|signal> out=<n> err=<n>
 *       osha=<sha256> esha=<sha256> md5=<hex|->
 *   SYS HEAD <id> O <base64>        (first 1 KiB of stdout, capture only)
 *   SYS HEAD <id> E <base64>
 *   SYS DUMP <id> O <seq> <base64>  (only for cases marked dump in /caps)
 *   ...
 *   SYS DONE
 *
 * `/plan` is one `<id> <timeout-seconds> <cwd> <argv...>` line per case
 * (`cwd` is `-` for "stay at /").  A malformed line is `SYS FATAL: ...`; the
 * supervisor still reaches `SYS DONE` so the host collects a verdict instead
 * of hanging until its watchdog.
 *
 * `/caps` (optional) enables per-case output capture for suites whose oracle
 * is the program's stdout/stderr (llvm-test-suite, m20-testcases-040):
 *
 *   <id> <stdin-path|-|> <dump-0|1>
 *
 * A listed case gets its own `/tmp/<id>.out` and `/tmp/<id>.err`, stdin from
 * the named file (or /dev/null), and the END line carries sizes, SHA-256 of
 * both channels and MD5 of the non-empty channel plus RunSafely's `exit N\n`
 * tail (the same document upstream's HASH_PROGRAM_OUTPUT pins).  Without
 * `/caps` the supervisor keeps the m20-testcases-039 behaviour exactly: the
 * child inherits the console and no extra fields are printed.
 *
 * Exit status: the supervisor exits 0 on a complete run; the host judges the
 * per-case statuses, not this value (a failing case does not abort the run).
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define MAX_CASES 2048
#define MAX_ARGS 64
#define LINE_MAX_LEN 4096

static void say(const char *fmt, ...);
static int split(char *line, char *tok[], int max_tokens);
static double monotonic_now(void);

/* ------------------------------------------------------------------ */
/* SHA-256 / MD5 (FIPS 180-4 / RFC 1321)                              */
/*                                                                    */
/* The llvm-test-suite oracle is the program's own output, so the      */
/* guest must hand the host a comparable digest instead of streaming   */
/* up to 50 MiB of stdout through the semihosting console.  SHA-256    */
/* pins each captured channel; MD5 reproduces upstream's               */
/* HASH_PROGRAM_OUTPUT (md5(channel + "exit N\n")).                    */
/* ------------------------------------------------------------------ */
struct sha256_ctx {
	uint32_t h[8];
	uint64_t bits;
	unsigned char buf[64];
	size_t buflen;
};

static uint32_t ror32(uint32_t x, int n)
{
	return (x >> n) | (x << (32 - n));
}

static void sha256_block(struct sha256_ctx *c, const unsigned char *p)
{
	static const uint32_t k[64] = {
		0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5,
		0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
		0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
		0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
		0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
		0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
		0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
		0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
		0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
		0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
		0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3,
		0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
		0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5,
		0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
		0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
		0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
	};
	uint32_t w[64], a, b, c_, d, e, f, g, h;
	int i;

	for (i = 0; i < 16; i++)
		w[i] = ((uint32_t)p[4 * i] << 24) |
		       ((uint32_t)p[4 * i + 1] << 16) |
		       ((uint32_t)p[4 * i + 2] << 8) | p[4 * i + 3];
	for (i = 16; i < 64; i++) {
		uint32_t s0 = ror32(w[i - 15], 7) ^ ror32(w[i - 15], 18) ^
			      (w[i - 15] >> 3);
		uint32_t s1 = ror32(w[i - 2], 17) ^ ror32(w[i - 2], 19) ^
			      (w[i - 2] >> 10);
		w[i] = w[i - 16] + s0 + w[i - 7] + s1;
	}
	a = c->h[0]; b = c->h[1]; c_ = c->h[2]; d = c->h[3];
	e = c->h[4]; f = c->h[5]; g = c->h[6]; h = c->h[7];
	for (i = 0; i < 64; i++) {
		uint32_t s1 = ror32(e, 6) ^ ror32(e, 11) ^ ror32(e, 25);
		uint32_t ch = (e & f) ^ (~e & g);
		uint32_t t1 = h + s1 + ch + k[i] + w[i];
		uint32_t s0 = ror32(a, 2) ^ ror32(a, 13) ^ ror32(a, 22);
		uint32_t maj = (a & b) ^ (a & c_) ^ (b & c_);
		uint32_t t2 = s0 + maj;
		h = g; g = f; f = e; e = d + t1;
		d = c_; c_ = b; b = a; a = t1 + t2;
	}
	c->h[0] += a; c->h[1] += b; c->h[2] += c_; c->h[3] += d;
	c->h[4] += e; c->h[5] += f; c->h[6] += g; c->h[7] += h;
}

static void sha256_init(struct sha256_ctx *c)
{
	c->h[0] = 0x6a09e667; c->h[1] = 0xbb67ae85;
	c->h[2] = 0x3c6ef372; c->h[3] = 0xa54ff53a;
	c->h[4] = 0x510e527f; c->h[5] = 0x9b05688c;
	c->h[6] = 0x1f83d9ab; c->h[7] = 0x5be0cd19;
	c->bits = 0;
	c->buflen = 0;
}

static void sha256_update(struct sha256_ctx *c, const void *data, size_t len)
{
	const unsigned char *p = data;
	size_t take;

	c->bits += (uint64_t)len * 8;
	while (len) {
		take = 64 - c->buflen;
		if (take > len)
			take = len;
		memcpy(c->buf + c->buflen, p, take);
		c->buflen += take;
		p += take;
		len -= take;
		if (c->buflen == 64) {
			sha256_block(c, c->buf);
			c->buflen = 0;
		}
	}
}

static void sha256_final(struct sha256_ctx *c, char out[65])
{
	unsigned char pad[72];
	uint64_t bits = c->bits;
	size_t padlen;
	int i;
	static const char hex[] = "0123456789abcdef";

	memset(pad, 0, sizeof(pad));
	pad[0] = 0x80;
	padlen = (c->buflen < 56) ? (56 - c->buflen) : (120 - c->buflen);
	sha256_update(c, pad, padlen);
	for (i = 0; i < 8; i++)
		pad[i] = (unsigned char)(bits >> (56 - 8 * i));
	sha256_update(c, pad, 8);
	for (i = 0; i < 8; i++) {
		int j;

		for (j = 0; j < 4; j++) {
			unsigned char byte = (unsigned char)(c->h[i] >>
							    (24 - 8 * j));

			out[i * 8 + j * 2] = hex[byte >> 4];
			out[i * 8 + j * 2 + 1] = hex[byte & 0xf];
		}
	}
	out[64] = '\0';
}

struct md5_ctx {
	uint32_t a, b, c, d;
	uint64_t bytes;
	unsigned char buf[64];
	size_t buflen;
};

static uint32_t rol32(uint32_t x, int n)
{
	return (x << n) | (x >> (32 - n));
}

static void md5_block(struct md5_ctx *c, const unsigned char *p)
{
	static const uint32_t k[64] = {
		0xd76aa478, 0xe8c7b756, 0x242070db, 0xc1bdceee,
		0xf57c0faf, 0x4787c62a, 0xa8304613, 0xfd469501,
		0x698098d8, 0x8b44f7af, 0xffff5bb1, 0x895cd7be,
		0x6b901122, 0xfd987193, 0xa679438e, 0x49b40821,
		0xf61e2562, 0xc040b340, 0x265e5a51, 0xe9b6c7aa,
		0xd62f105d, 0x02441453, 0xd8a1e681, 0xe7d3fbc8,
		0x21e1cde6, 0xc33707d6, 0xf4d50d87, 0x455a14ed,
		0xa9e3e905, 0xfcefa3f8, 0x676f02d9, 0x8d2a4c8a,
		0xfffa3942, 0x8771f681, 0x6d9d6122, 0xfde5380c,
		0xa4beea44, 0x4bdecfa9, 0xf6bb4b60, 0xbebfbc70,
		0x289b7ec6, 0xeaa127fa, 0xd4ef3085, 0x04881d05,
		0xd9d4d039, 0xe6db99e5, 0x1fa27cf8, 0xc4ac5665,
		0xf4292244, 0x432aff97, 0xab9423a7, 0xfc93a039,
		0x655b59c3, 0x8f0ccc92, 0xffeff47d, 0x85845dd1,
		0x6fa87e4f, 0xfe2ce6e0, 0xa3014314, 0x4e0811a1,
		0xf7537e82, 0xbd3af235, 0x2ad7d2bb, 0xeb86d391,
	};
	static const int s[64] = {
		7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22,
		5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
		4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23,
		6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21,
	};
	uint32_t m[16], a = c->a, b = c->b, cc = c->c, d = c->d;
	int i;

	for (i = 0; i < 16; i++)
		m[i] = (uint32_t)p[4 * i] | ((uint32_t)p[4 * i + 1] << 8) |
		       ((uint32_t)p[4 * i + 2] << 16) |
		       ((uint32_t)p[4 * i + 3] << 24);
	for (i = 0; i < 64; i++) {
		uint32_t f, g, tmp;

		if (i < 16) {
			f = (b & cc) | (~b & d);
			g = i;
		} else if (i < 32) {
			f = (d & b) | (~d & cc);
			g = (5 * i + 1) & 15;
		} else if (i < 48) {
			f = b ^ cc ^ d;
			g = (3 * i + 5) & 15;
		} else {
			f = cc ^ (b | ~d);
			g = (7 * i) & 15;
		}
		tmp = d;
		d = cc;
		cc = b;
		b = b + rol32(a + f + k[i] + m[g], s[i]);
		a = tmp;
	}
	c->a += a; c->b += b; c->c += cc; c->d += d;
}

static void md5_init(struct md5_ctx *c)
{
	c->a = 0x67452301; c->b = 0xefcdab89;
	c->c = 0x98badcfe; c->d = 0x10325476;
	c->bytes = 0;
	c->buflen = 0;
}

static void md5_update(struct md5_ctx *c, const void *data, size_t len)
{
	const unsigned char *p = data;
	size_t take;

	c->bytes += len;
	while (len) {
		take = 64 - c->buflen;
		if (take > len)
			take = len;
		memcpy(c->buf + c->buflen, p, take);
		c->buflen += take;
		p += take;
		len -= take;
		if (c->buflen == 64) {
			md5_block(c, c->buf);
			c->buflen = 0;
		}
	}
}

static void md5_final(struct md5_ctx *c, char out[33])
{
	static const char hex[] = "0123456789abcdef";
	unsigned char pad[72];
	uint64_t bits = c->bytes * 8;
	size_t padlen;
	int i;

	memset(pad, 0, sizeof(pad));
	pad[0] = 0x80;
	padlen = (c->buflen < 56) ? (56 - c->buflen) : (120 - c->buflen);
	md5_update(c, pad, padlen);
	for (i = 0; i < 8; i++)
		pad[i] = (unsigned char)(bits >> (8 * i));
	md5_update(c, pad, 8);
	for (i = 0; i < 16; i++) {
		unsigned char byte;

		switch (i / 4) {
		case 0: byte = (unsigned char)(c->a >> (8 * (i % 4))); break;
		case 1: byte = (unsigned char)(c->b >> (8 * (i % 4))); break;
		case 2: byte = (unsigned char)(c->c >> (8 * (i % 4))); break;
		default: byte = (unsigned char)(c->d >> (8 * (i % 4))); break;
		}
		out[i * 2] = hex[byte >> 4];
		out[i * 2 + 1] = hex[byte & 0xf];
	}
	out[32] = '\0';
}

/* Return -1 when the file cannot be opened.  Both digests are computed in
 * one read pass; the MD5 context is left un-finalized so the caller can add
 * RunSafely's exit tail before finalizing. */
static long hash_file(const char *path, char sha[65], struct md5_ctx *md5)
{
	unsigned char buf[8192];
	struct sha256_ctx sc;
	long total = 0;
	ssize_t n;
	int fd;

	fd = open(path, O_RDONLY);
	if (fd < 0)
		return -1;
	sha256_init(&sc);
	if (md5)
		md5_init(md5);
	while ((n = read(fd, buf, sizeof(buf))) > 0) {
		sha256_update(&sc, buf, (size_t)n);
		if (md5)
			md5_update(md5, buf, (size_t)n);
		total += n;
	}
	close(fd);
	sha256_final(&sc, sha);
	return total;
}

static size_t b64_encode(const unsigned char *in, size_t len, char *out)
{
	static const char tbl[] =
		"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
		"0123456789+/";
	size_t i, o = 0;

	for (i = 0; i + 2 < len; i += 3) {
		out[o++] = tbl[in[i] >> 2];
		out[o++] = tbl[((in[i] & 3) << 4) | (in[i + 1] >> 4)];
		out[o++] = tbl[((in[i + 1] & 0xf) << 2) | (in[i + 2] >> 6)];
		out[o++] = tbl[in[i + 2] & 0x3f];
	}
	if (i < len) {
		out[o++] = tbl[in[i] >> 2];
		if (i + 1 < len) {
			out[o++] = tbl[((in[i] & 3) << 4) | (in[i + 1] >> 4)];
			out[o++] = tbl[(in[i + 1] & 0xf) << 2];
		} else {
			out[o++] = tbl[(in[i] & 3) << 4];
			out[o++] = '=';
		}
		out[o++] = '=';
	}
	out[o] = '\0';
	return o;
}

/* ------------------------------------------------------------------ */
/* per-case output capture (/caps)                                    */
/* ------------------------------------------------------------------ */
struct cap_spec {
	char id[96];
	char stdin_path[256];
	int dump;
};

static struct cap_spec caps[MAX_CASES];
static int n_caps;

static struct cap_spec *cap_for(const char *id)
{
	int i;

	for (i = 0; i < n_caps; i++)
		if (!strcmp(caps[i].id, id))
			return &caps[i];
	return NULL;
}

static void load_caps(void)
{
	char line[LINE_MAX_LEN];
	FILE *fp;

	fp = fopen("/caps", "r");
	if (!fp)
		return;
	while (fgets(line, sizeof(line), fp)) {
		char *tok[MAX_ARGS + 2];
		int ntok;

		if (!*line || *line == '\n' || *line == '#')
			continue;
		if (n_caps == MAX_CASES) {
			say("SYS FATAL: more than %d /caps lines\n", MAX_CASES);
			break;
		}
		ntok = split(line, tok, 3);
		if (ntok < 3) {
			say("SYS FATAL: bad /caps line (%d tokens): %s\n",
			    ntok, line);
			break;
		}
		snprintf(caps[n_caps].id, sizeof(caps[n_caps].id), "%s", tok[0]);
		if (strcmp(tok[1], "-"))
			snprintf(caps[n_caps].stdin_path,
				 sizeof(caps[n_caps].stdin_path), "%s", tok[1]);
		else
			caps[n_caps].stdin_path[0] = '\0';
		caps[n_caps].dump = atoi(tok[2]);
		n_caps++;
	}
	fclose(fp);
}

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

static void dump_stream(const char *id, const char *tag, const char *path,
			int full)
{
	unsigned char head_buf[1024];
	unsigned char buf[576];
	char enc[1500];
	ssize_t n;
	int fd, seq = 0;

	fd = open(path, O_RDONLY);
	if (fd < 0)
		return;
	n = read(fd, head_buf, sizeof(head_buf));
	if (n > 0) {
		b64_encode(head_buf, (size_t)n, enc);
		say("SYS HEAD %s %s %s\n", id, tag, enc);
	}
	if (full) {
		/* Re-read from the start so HEAD + DUMP chunks together carry
		 * every byte exactly once. */
		lseek(fd, 0, SEEK_SET);
		while ((n = read(fd, buf, sizeof(buf))) > 0) {
			b64_encode(buf, (size_t)n, enc);
			say("SYS DUMP %s %s %d %s\n", id, tag, seq, enc);
			seq++;
		}
	}
	close(fd);
}

static void emit_capture(const struct cap_spec *cap, int rc, const char *status,
			 double seconds)
{
	char out_path[160], err_path[160];
	char osha[65], esha[65], md5_hex[33] = "-";
	struct md5_ctx omd5, emd5, use;
	long out_size, err_size;
	int have_out_md5 = 0, have_err_md5 = 0;

	snprintf(out_path, sizeof(out_path), "/tmp/%s.out", cap->id);
	snprintf(err_path, sizeof(err_path), "/tmp/%s.err", cap->id);
	osha[0] = esha[0] = '\0';
	out_size = hash_file(out_path, osha, &omd5);
	err_size = hash_file(err_path, esha, &emd5);
	if (out_size >= 0)
		have_out_md5 = 1;
	if (err_size >= 0)
		have_err_md5 = 1;
	if (out_size < 0)
		out_size = 0;
	if (err_size < 0)
		err_size = 0;

	/* Upstream's HASH_PROGRAM_OUTPUT is md5(channel + "exit N\n") with
	 * exactly one non-empty channel; both channels non-empty cannot be
	 * attributed, so the host marks it blocked (md5='-'). */
	if (!strcmp(status, "exit") && have_out_md5 && have_err_md5 &&
	    ((out_size > 0) != (err_size > 0))) {
		char tail[32];
		int taillen;

		use = (out_size > 0) ? omd5 : emd5;
		taillen = snprintf(tail, sizeof(tail), "exit %d\n", rc);
		md5_update(&use, tail, (size_t)taillen);
		md5_final(&use, md5_hex);
	} else if (!strcmp(status, "exit") && have_out_md5 && have_err_md5 &&
		   out_size == 0 && err_size == 0) {
		char tail[32];
		int taillen;

		md5_init(&use);
		taillen = snprintf(tail, sizeof(tail), "exit %d\n", rc);
		md5_update(&use, tail, (size_t)taillen);
		md5_final(&use, md5_hex);
	}

	dump_stream(cap->id, "O", out_path, cap->dump);
	dump_stream(cap->id, "E", err_path, cap->dump);
	say("SYS CASE END %s rc=%d status=%s out=%ld err=%ld osha=%s "
	    "esha=%s md5=%s secs=%.2f\n", cap->id, rc, status, out_size,
	    err_size, osha[0] ? osha : "-", esha[0] ? esha : "-", md5_hex,
	    seconds);
	/* Keep the tmpfs footprint at one case's output, not the whole
	 * shard's: the digest and (for dump cases) the bytes are already on
	 * the console. */
	unlink(out_path);
	unlink(err_path);
}

static double case_started_at;

static void finish_case(struct case_spec *spec, int rc, const char *status)
{
	struct cap_spec *cap = cap_for(spec->id);

	if (cap)
		emit_capture(cap, rc, status,
			     monotonic_now() - case_started_at);
	else
		say("\nSYS CASE END %s rc=%d status=%s\n", spec->id, rc, status);
}

static int setup_child_stdio(const struct cap_spec *cap)
{
	char path[160];
	int fd;

	if (!cap)
		return 0;
	snprintf(path, sizeof(path), "/tmp/%s.out", cap->id);
	fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0600);
	if (fd < 0)
		return -1;
	if (dup2(fd, 1) < 0) {
		close(fd);
		return -1;
	}
	close(fd);
	snprintf(path, sizeof(path), "/tmp/%s.err", cap->id);
	fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0600);
	if (fd < 0)
		return -1;
	if (dup2(fd, 2) < 0) {
		close(fd);
		return -1;
	}
	close(fd);
	if (cap->stdin_path[0]) {
		fd = open(cap->stdin_path, O_RDONLY);
		if (fd < 0)
			return -1;   /* named input missing: not a silent EOF */
	} else {
		fd = open("/dev/null", O_RDONLY);
		if (fd < 0)
			return -1;
	}
	if (dup2(fd, 0) < 0) {
		close(fd);
		return -1;
	}
	close(fd);
	return 0;
}

static double monotonic_now(void)
{
	struct timespec ts;

	if (clock_gettime(CLOCK_MONOTONIC, &ts))
		return 0;
	return (double)ts.tv_sec + (double)ts.tv_nsec / 1e9;
}

/* Returns 0 when the child was reaped into *status_out, 1 when the timeout
 * path already emitted the case verdict. */
static int wait_captured(struct case_spec *spec, pid_t pid, int *status_out)
{
	double started = monotonic_now();
	double deadline = started + (double)spec->timeout;
	double last_alive = started;
	int status = 0;

	for (;;) {
		pid_t got = waitpid(pid, &status, WNOHANG);
		double now;

		if (got == pid)
			break;
		if (got < 0 && errno != EINTR)
			break;
		now = monotonic_now();
		if (now >= deadline) {
			int tries;

			kill(-pid, SIGKILL);
			kill(pid, SIGKILL);
			for (tries = 0; tries < 100; tries++) {
				pid_t w = waitpid(pid, &status, WNOHANG);

				if (w == pid)
					break;
				usleep(20000);
			}
			finish_case(spec, 124, "timeout");
			reap_orphans();
			return 1;
		}
		/* Capture mode keeps case output off the console, so a long
		 * case would otherwise look like a kernel wedge to the host
		 * watchdog.  One heartbeat per 30 s proves the guest is alive
		 * without attributing any output to the case. */
		if (now - last_alive >= 5.0) {
			say("SYS ALIVE %s\n", spec->id);
			last_alive = now;
		}
		usleep(100000);
	}
	*status_out = status;
	return 0;
}

static void run_case(struct case_spec *spec)
{
	struct cap_spec *cap = cap_for(spec->id);
	pid_t pid;
	int status = 0, rc;

	case_started_at = monotonic_now();
	say("SYS CASE BEGIN %s\n", spec->id);

	pid = fork();
	if (pid < 0) {
		say("SYS FATAL: fork errno=%d\n", errno);
		finish_case(spec, 125, "exit");
		return;
	}
	if (pid == 0) {
		/* Own process group: a timeout kill must reach the case's
		 * children, not the supervisor. */
		setpgid(0, 0);
		if (setup_child_stdio(cap)) {
			fprintf(stdout, "SYS FATAL: stdio setup errno=%d\n",
				errno);
			fflush(stdout);
			_exit(125);
		}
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

	if (cap) {
		if (wait_captured(spec, pid, &status))
			return;      /* timeout verdict already emitted */
	} else {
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
					/* A guest stuck in an uninterruptible
					 * kernel path cannot be reaped; do not
					 * wedge PID 1 with it.  The host's
					 * no-progress watchdog owns that case
					 * (status=host-timeout). */
					for (tries = 0; tries < 100; tries++) {
						pid_t w = waitpid(pid, &status,
								  WNOHANG);

						if (w == pid)
							break;
						usleep(20000);
					}
					finish_case(spec, 124, "timeout");
					reap_orphans();
					return;
				}
				continue;
			}
			timed_out = 0;
			break;
		}
		alarm(0);
	}

	if (WIFEXITED(status)) {
		rc = WEXITSTATUS(status);
		finish_case(spec, rc, "exit");
	} else if (WIFSIGNALED(status)) {
		rc = 128 + WTERMSIG(status);
		finish_case(spec, rc, "signal");
	} else {
		finish_case(spec, 125, "exit");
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
	load_caps();
	setenv("PATH", "/bin:/sbin:.", 1);
	say("SYS START\n");

	count = load_cases(cases);
	for (i = 0; i < count; i++)
		run_case(&cases[i]);

	say("SYS DONE cases=%d\n", count);
	sync();
	_exit(0);
}
