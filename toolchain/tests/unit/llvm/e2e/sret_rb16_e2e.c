struct Big {
  long v[10];
};

volatile long sink;

__attribute__((noinline)) void clobber(void *p) { *(volatile long *)p = 42; }

__attribute__((noinline)) struct Big make_big(long x) {
  struct Big r;
  for (int i = 0; i < 10; ++i)
    r.v[i] = x + i;
  clobber((void *)&sink);
  for (int i = 0; i < 10; ++i)
    r.v[i] += i;
  return r;
}

extern long check_sret_rb16(void);

int main(void) { return check_sret_rb16() == 0 ? 0 : 1; }
