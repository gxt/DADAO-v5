/* C++ ABI: a class that is non-trivial for calls (user-provided copy ctor and
 * destructor) is passed by invisible reference (a pointer to a caller-made
 * temporary), not by value in the aggregate registers (DADAO-21 / Itanium
 * C++ ABI).  The temporary is copied once and destroyed after the call; the
 * caller's object is unchanged. */
volatile long dtor_count = 0;
volatile long copy_count = 0;
volatile long sink = 0;

struct S {
  long v;
  __attribute__((noinline)) S(long x) : v(x) {}
  __attribute__((noinline)) S(const S &o) : v(o.v + 100) { ++copy_count; }
  __attribute__((noinline)) ~S() { ++dtor_count; }
};

__attribute__((noinline)) extern "C" long take(S s) {
  long r = s.v;
  s.v += 1000;
  sink = s.v;
  return r;
}

extern "C" int main(void) {
  S a(5);
  long r = take(a);
  if (r != 105)
    return 11;
  if (a.v != 5)
    return 12;
  if (copy_count != 1)
    return 13;
  if (dtor_count != 1)
    return 14;
  return 0;
}
