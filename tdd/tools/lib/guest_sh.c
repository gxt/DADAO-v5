#define _GNU_SOURCE
/*
 * Minimal POSIX-ish shell + echo for the DADAO gem5 SE guest root.
 *
 * WHY THIS EXISTS
 *   gem5 SE cannot execute the host /bin/sh (x86) that qemu-user falls
 *   through to, and the DADAO busybox build refuses every applet on this
 *   platform because CONFIG_FEATURE_SUID=y makes it call setgid/setuid,
 *   which the SE syscall set does not implement.  The corpus cases only
 *   need a *small* set of shell semantics (see the task):
 *   `-c` command strings with `;`, `&&`, `||`, `{ }`, single/double quotes,
 *   `$VAR`/`$?`/`$$`, and the builtins read/test/[/echo/exit/kill, plus
 *   running a missing external command as exit 127.
 *
 *   argv[0] selects the applet: "echo" -> echo, anything else -> shell.
 *   This binary is installed once as <guest-root>/bin/sh and <guest-root>/bin/echo.
 */
#include <ctype.h>
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

/* ------------------------------------------------------------------ misc */
static void *
xmalloc(size_t n)
{
    void *p = malloc(n ? n : 1);
    if (!p) {
        fputs("sh: out of memory\n", stderr);
        _exit(2);
    }
    return p;
}

static void *
xrealloc(void *p, size_t n)
{
    void *q = realloc(p, n ? n : 1);
    if (!q) {
        fputs("sh: out of memory\n", stderr);
        _exit(2);
    }
    return q;
}

/* ------------------------------------------------------------------ echo */
static int
echo_main(int argc, char **argv)
{
    int newline = 1;
    int i = 1;
    if (i < argc && strcmp(argv[i], "-n") == 0) {
        newline = 0;
        i++;
    }
    for (int k = i; k < argc; k++) {
        if (k > i)
            putchar(' ');
        fputs(argv[k], stdout);
    }
    if (newline)
        putchar('\n');
    return 0;
}

/* ----------------------------------------------------------------- words */
typedef struct {
    char *text;
    int expand;
} Seg;

typedef struct {
    Seg *seg;
    int n;
    int cap;
} Word;

static void
word_append(Word *w, const char *text, size_t len, int expand)
{
    if (w->n > 0 && w->seg[w->n - 1].expand == expand) {
        Seg *s = &w->seg[w->n - 1];
        size_t old = strlen(s->text);
        s->text = xrealloc(s->text, old + len + 1);
        memcpy(s->text + old, text, len);
        s->text[old + len] = 0;
        return;
    }
    if (w->n == w->cap) {
        w->cap = w->cap ? w->cap * 2 : 4;
        w->seg = xrealloc(w->seg, (size_t)w->cap * sizeof(*w->seg));
    }
    Seg *s = &w->seg[w->n++];
    s->text = xmalloc(len + 1);
    memcpy(s->text, text, len);
    s->text[len] = 0;
    s->expand = expand;
}

/* ------------------------------------------------------------------ toks */
typedef enum { T_WORD, T_SEMI, T_AND, T_OR } TokKind;

typedef struct {
    TokKind kind;
    Word w;                     /* T_WORD only */
} Tok;

typedef struct {
    Tok *tok;
    int n;
    int cap;
} Toks;

static void
toks_push(Toks *ts, TokKind kind, Word *w)
{
    if (ts->n == ts->cap) {
        ts->cap = ts->cap ? ts->cap * 2 : 16;
        ts->tok = xrealloc(ts->tok, (size_t)ts->cap * sizeof(*ts->tok));
    }
    ts->tok[ts->n].kind = kind;
    if (w)
        ts->tok[ts->n].w = *w;
    else
        memset(&ts->tok[ts->n].w, 0, sizeof(Word));
    ts->n++;
}

static int
word_is_literal(const Word *w, const char *lit)
{
    return w->n == 1 && !w->seg[0].expand && strcmp(w->seg[0].text, lit) == 0;
}

static int
tokenize(const char *s, Toks *ts)
{
    while (*s) {
        if (*s == ' ' || *s == '\t' || *s == '\r' || *s == '\n') {
            s++;
            continue;
        }
        if (*s == ';') {
            toks_push(ts, T_SEMI, NULL);
            s++;
            continue;
        }
        if (s[0] == '&' && s[1] == '&') {
            toks_push(ts, T_AND, NULL);
            s += 2;
            continue;
        }
        if (s[0] == '|' && s[1] == '|') {
            toks_push(ts, T_OR, NULL);
            s += 2;
            continue;
        }

        if (*s == '{' || *s == '}') {
            char brace = *s;
            const char *nx = s + 1;
            if (*nx == 0 || *nx == ' ' || *nx == '\t' || *nx == '\r' ||
                *nx == '\n' || *nx == ';' ||
                (nx[0] == '&' && nx[1] == '&') ||
                (nx[0] == '|' && nx[1] == '|')) {
                Word bw;
                memset(&bw, 0, sizeof(bw));
                word_append(&bw, &brace, 1, 0);
                toks_push(ts, T_WORD, &bw);
                s++;
                continue;
            }
        }

        Word w;
        memset(&w, 0, sizeof(w));
        while (*s) {
            unsigned char c = (unsigned char)*s;
            if (c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == ';')
                break;
            if (s[0] == '&' && s[1] == '&')
                break;
            if (s[0] == '|' && s[1] == '|')
                break;
            if (c == '\'') {
                const char *start = ++s;
                while (*s && *s != '\'')
                    s++;
                word_append(&w, start, (size_t)(s - start), 0);
                if (*s == '\'')
                    s++;
                continue;
            }
            if (c == '"') {
                s++;
                while (*s && *s != '"') {
                    if (*s == '\\' && s[1] &&
                        (s[1] == '$' || s[1] == '"' || s[1] == '\\')) {
                        word_append(&w, s + 1, 1, 0);
                        s += 2;
                        continue;
                    }
                    const char *start = s;
                    while (*s && *s != '"' &&
                           !(*s == '\\' && s[1] &&
                             (s[1] == '$' || s[1] == '"' || s[1] == '\\')))
                        s++;
                    word_append(&w, start, (size_t)(s - start), 1);
                }
                if (*s == '"')
                    s++;
                continue;
            }
            if (c == '\\' && s[1]) {
                word_append(&w, s + 1, 1, 0);
                s += 2;
                continue;
            }
            const char *start = s;
            while (*s) {
                if (*s == ' ' || *s == '\t' || *s == '\r' || *s == '\n' ||
                    *s == ';' || *s == '\'' || *s == '"' || *s == '\\')
                    break;
                if (s[0] == '&' && s[1] == '&')
                    break;
                if (s[0] == '|' && s[1] == '|')
                    break;
                s++;
            }
            word_append(&w, start, (size_t)(s - start), 1);
        }
        toks_push(ts, T_WORD, &w);   /* token owns the segments now */
    }
    return 0;
}

/* --------------------------------------------------------------- expand */
typedef struct {
    char *s;
    size_t len;
    size_t cap;
} Buf;

static void
buf_add(Buf *b, const char *s, size_t n)
{
    if (b->len + n + 1 > b->cap) {
        b->cap = (b->len + n + 1) * 2;
        b->s = xrealloc(b->s, b->cap);
    }
    memcpy(b->s + b->len, s, n);
    b->len += n;
    b->s[b->len] = 0;
}

static int shell_pid;
static int last_status;

static void
expand_into(const char *s, Buf *out)
{
    while (*s) {
        if (*s != '$') {
            buf_add(out, s, 1);
            s++;
            continue;
        }
        s++;
        if (*s == '$') {
            char num[32];
            int n = snprintf(num, sizeof(num), "%d", shell_pid);
            buf_add(out, num, (size_t)n);
            s++;
        } else if (*s == '?') {
            char num[32];
            int n = snprintf(num, sizeof(num), "%d", last_status);
            buf_add(out, num, (size_t)n);
            s++;
        } else if (*s == '{') {
            const char *start = ++s;
            while (*s && *s != '}')
                s++;
            char *name = xmalloc((size_t)(s - start) + 1);
            memcpy(name, start, (size_t)(s - start));
            name[s - start] = 0;
            const char *val = getenv(name);
            if (val)
                buf_add(out, val, strlen(val));
            free(name);
            if (*s == '}')
                s++;
        } else if (isalnum((unsigned char)*s) || *s == '_') {
            const char *start = s;
            while (isalnum((unsigned char)*s) || *s == '_')
                s++;
            char *name = xmalloc((size_t)(s - start) + 1);
            memcpy(name, start, (size_t)(s - start));
            name[s - start] = 0;
            const char *val = getenv(name);
            if (val)
                buf_add(out, val, strlen(val));
            free(name);
        } else {
            buf_add(out, "$", 1);
        }
    }
}

static char *
expand_word(const Word *w)
{
    Buf b;
    memset(&b, 0, sizeof(b));
    buf_add(&b, "", 0);
    for (int i = 0; i < w->n; i++) {
        if (w->seg[i].expand)
            expand_into(w->seg[i].text, &b);
        else
            buf_add(&b, w->seg[i].text, strlen(w->seg[i].text));
    }
    return b.s;
}

/* -------------------------------------------------------------- builtins */
static int
sig_number(const char *name)
{
    static const struct {
        const char *name;
        int num;
    } tab[] = {
        { "HUP", 1 },  { "INT", 2 },   { "QUIT", 3 },  { "ILL", 4 },
        { "TRAP", 5 }, { "ABRT", 6 },  { "BUS", 7 },   { "FPE", 8 },
        { "KILL", 9 }, { "USR1", 10 }, { "SEGV", 11 }, { "USR2", 12 },
        { "PIPE", 13 }, { "ALRM", 14 }, { "TERM", 15 },
    };
    if (!name || !*name)
        return -1;
    if (name[0] == '-')
        name++;
    char *end = NULL;
    long v = strtol(name, &end, 10);
    if (end && *end == 0 && v > 0 && v < 65)
        return (int)v;
    const char *n = name;
    if (strncasecmp(n, "SIG", 3) == 0)
        n += 3;
    for (size_t i = 0; i < sizeof(tab) / sizeof(tab[0]); i++)
        if (strcasecmp(n, tab[i].name) == 0)
            return tab[i].num;
    return -1;
}

static int
builtin_test(int argc, char **argv, int bracket)
{
    if (bracket) {
        if (argc < 2 || strcmp(argv[argc - 1], "]") != 0) {
            fprintf(stderr, "sh: [: missing ']'\n");
            return 2;
        }
        argv[--argc] = NULL;
    }
    int n = argc - 1;
    if (n <= 0)
        return 1;
    if (n == 1)
        return argv[1][0] ? 0 : 1;
    if (n == 2) {
        if (strcmp(argv[1], "-n") == 0)
            return argv[2][0] ? 0 : 1;
        if (strcmp(argv[1], "-z") == 0)
            return argv[2][0] ? 1 : 0;
        if (strcmp(argv[1], "!") == 0)
            return argv[2][0] ? 1 : 0;
        return 2;
    }
    if (n == 3) {
        if (strcmp(argv[2], "=") == 0)
            return strcmp(argv[1], argv[3]) == 0 ? 0 : 1;
        if (strcmp(argv[2], "==") == 0)
            return strcmp(argv[1], argv[3]) == 0 ? 0 : 1;
        if (strcmp(argv[2], "!=") == 0)
            return strcmp(argv[1], argv[3]) != 0 ? 0 : 1;
    }
    fprintf(stderr, "sh: test: unsupported expression\n");
    return 2;
}

static int
builtin_read(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "sh: read: missing variable\n");
        return 2;
    }
    Buf b;
    memset(&b, 0, sizeof(b));
    buf_add(&b, "", 0);
    int got = 0;
    for (;;) {
        char c;
        ssize_t r = read(0, &c, 1);
        if (r <= 0)
            break;
        got = 1;
        if (c == '\n')
            break;
        buf_add(&b, &c, 1);
    }
    setenv(argv[1], b.s, 1);
    free(b.s);
    return got ? 0 : 1;
}

static int
builtin_kill(int argc, char **argv)
{
    int sig = SIGTERM;
    int i = 1;
    if (i < argc && argv[i][0] == '-') {
        if (strcmp(argv[i], "-s") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "sh: kill: -s needs a signal\n");
                return 2;
            }
            sig = sig_number(argv[i]);
            i++;
        } else if (strcmp(argv[i], "-l") == 0) {
            return 2;
        } else {
            int v = sig_number(argv[i]);
            if (v < 0) {
                fprintf(stderr, "sh: kill: bad signal %s\n", argv[i]);
                return 2;
            }
            sig = v;
            i++;
        }
    }
    if (i >= argc) {
        fprintf(stderr, "sh: kill: missing pid\n");
        return 2;
    }
    int rc = 0;
    for (; i < argc; i++) {
        char *end = NULL;
        long pid = strtol(argv[i], &end, 10);
        if (!end || *end || pid <= 0 || kill((pid_t)pid, sig) != 0)
            rc = 1;
    }
    return rc;
}

/* ------------------------------------------------------------- execution */
static int run_sequence(Tok *t, int n, int *pos, int stop);

static void
skip_group(Tok *t, int n, int *pos)
{
    if (*pos >= n)
        return;
    if (t[*pos].kind == T_WORD && word_is_literal(&t[*pos].w, "{")) {
        int depth = 1;
        (*pos)++;
        while (*pos < n) {
            if (t[*pos].kind == T_WORD &&
                word_is_literal(&t[*pos].w, "{"))
                depth++;
            else if (t[*pos].kind == T_WORD &&
                     word_is_literal(&t[*pos].w, "}")) {
                if (--depth == 0) {
                    (*pos)++;
                    return;
                }
            }
            (*pos)++;
        }
        return;
    }
    while (*pos < n && t[*pos].kind == T_WORD)
        (*pos)++;
}

static int
run_external(int argc, char **argv)
{
    (void)argc;
    fflush(NULL);
    pid_t pid = fork();
    if (pid < 0) {
        fprintf(stderr, "sh: fork: %s\n", strerror(errno));
        return 126;
    }
    if (pid == 0) {
        execvp(argv[0], argv);
        fprintf(stderr, "sh: %s: %s\n", argv[0], strerror(errno));
        _exit(errno == ENOENT ? 127 : 126);
    }
    int st = 0;
    while (waitpid(pid, &st, 0) < 0) {
        if (errno != EINTR)
            return 126;
    }
    if (WIFEXITED(st))
        return WEXITSTATUS(st);
    if (WIFSIGNALED(st))
        return 128 + WTERMSIG(st);
    return 126;
}

static int
exec_simple(int argc, char **argv)
{
    const char *cmd = argv[0];

    if (strcmp(cmd, "echo") == 0) {
        int newline = 1;
        int i = 1;
        if (i < argc && strcmp(argv[i], "-n") == 0) {
            newline = 0;
            i++;
        }
        for (int k = i; k < argc; k++) {
            if (k > i)
                putchar(' ');
            fputs(argv[k], stdout);
        }
        if (newline)
            putchar('\n');
        return 0;
    }
    if (strcmp(cmd, "exit") == 0) {
        int code = argc > 1 ? atoi(argv[1]) : last_status;
        exit(code);
    }
    if (strcmp(cmd, "read") == 0)
        return builtin_read(argc, argv);
    if (strcmp(cmd, "test") == 0)
        return builtin_test(argc, argv, 0);
    if (strcmp(cmd, "[") == 0)
        return builtin_test(argc, argv, 1);
    if (strcmp(cmd, "kill") == 0)
        return builtin_kill(argc, argv);
    if (strcmp(cmd, ":") == 0 || strcmp(cmd, "true") == 0)
        return 0;
    if (strcmp(cmd, "false") == 0)
        return 1;
    return run_external(argc, argv);
}

static int
exec_group(Tok *t, int n, int *pos, int stop)
{
    if (*pos < n && t[*pos].kind == T_WORD &&
        word_is_literal(&t[*pos].w, "{")) {
        (*pos)++;
        return run_sequence(t, n, pos, 1);
    }

    int argc = 0;
    int cap = 0;
    char **argv = NULL;
    while (*pos < n && t[*pos].kind == T_WORD) {
        if (stop && word_is_literal(&t[*pos].w, "}"))
            break;
        if (argc + 2 > cap) {
            cap = cap ? cap * 2 : 8;
            argv = xrealloc(argv, (size_t)cap * sizeof(*argv));
        }
        argv[argc++] = expand_word(&t[*pos].w);
        (*pos)++;
    }
    if (argc == 0) {
        free(argv);
        return last_status;
    }
    argv[argc] = NULL;
    int rc = exec_simple(argc, argv);
    for (int i = 0; i < argc; i++)
        free(argv[i]);
    free(argv);
    return rc;
}

static int
run_and_or(Tok *t, int n, int *pos, int stop)
{
    int status = exec_group(t, n, pos, stop);
    for (;;) {
        if (*pos >= n)
            return status;
        if (t[*pos].kind == T_AND) {
            (*pos)++;
            if (status == 0)
                status = exec_group(t, n, pos, stop);
            else
                skip_group(t, n, pos);
            continue;
        }
        if (t[*pos].kind == T_OR) {
            (*pos)++;
            if (status != 0)
                status = exec_group(t, n, pos, stop);
            else
                skip_group(t, n, pos);
            continue;
        }
        return status;
    }
}

static int
run_sequence(Tok *t, int n, int *pos, int stop)
{
    int status = 0;
    for (;;) {
        if (*pos >= n)
            return status;
        if (stop && t[*pos].kind == T_WORD &&
            word_is_literal(&t[*pos].w, "}")) {
            (*pos)++;
            return status;
        }
        if (t[*pos].kind == T_SEMI) {
            (*pos)++;
            continue;
        }
        status = run_and_or(t, n, pos, stop);
        last_status = status;
        if (*pos < n && t[*pos].kind == T_SEMI) {
            (*pos)++;
            continue;
        }
        if (*pos < n && t[*pos].kind == T_WORD &&
            word_is_literal(&t[*pos].w, "}") && stop)
            continue;
        if (*pos < n && (t[*pos].kind == T_AND || t[*pos].kind == T_OR))
            continue;
        if (*pos >= n)
            return status;
        /* Unconsumed token: avoid a spin, let the caller report/skip it. */
        (*pos)++;
    }
}

static int
sh_main(int argc, char **argv)
{
    const char *command = NULL;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-c") == 0 && i + 1 < argc) {
            command = argv[++i];
            break;
        }
    }
    if (!command) {
        fprintf(stderr, "sh: only -c is supported\n");
        return 2;
    }
    shell_pid = (int)getpid();
    Toks ts;
    memset(&ts, 0, sizeof(ts));
    tokenize(command, &ts);
    int pos = 0;
    int status = run_sequence(ts.tok, ts.n, &pos, 0);
    return status & 0xff;
}

int
main(int argc, char **argv)
{
    const char *base = strrchr(argv[0], '/');
    base = base ? base + 1 : argv[0];
    if (strcmp(base, "echo") == 0)
        return echo_main(argc, argv);
    return sh_main(argc, argv);
}
