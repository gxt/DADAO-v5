/* picolibc_clock_probe.c — picolibc clock()/times() 与 sysconf(_SC_CLK_TCK) 口径探针
 * （m16-testcases-011 从 `ansibench_clock_probe.c` 改名归位：它只验证
 * picolibc 的 times()/clock() 口径，与 ansibench 四件无依赖）。
 *
 * 判据：
 *   ① 同一段忙等里，clock/CLOCKS_PER_SEC 与 gettimeofday() 的秒数在 5%
 *      内一致。semihosting 的 clock() 走 SYS_ELAPSED（tick 频率
 *      SYS_TICKFREQ），times() 自 m15-infra-010 起按 tickfreq/CLOCKS_PER_SEC
 *      缩放，gettimeofday() 也按同一 tick 频率缩放，所以二者应一致。
 *   ② sysconf(_SC_CLK_TCK) 必须等于 CLOCKS_PER_SEC（1e6，即 times() 的
 *      单位），且 times()/sysconf(_SC_CLK_TCK) 与墙钟秒数一致（ISS-506：
 *      修前 sysconf 返回 SYS_TICKFREQ=1e9，与 times() 差 1000×）。
 *
 * 历史对照（只记录、不作断言）：修之前 picolibc 的 times 不按
 * SYS_TICKFREQ 缩放，clock()/CLOCKS_PER_SEC 报出的秒数比真实值大 1000×
 * （基线日志里 raw≈94.7 s vs wall≈0.095 s）。m15-infra-010 已更正 times()，
 * 本探针只按修后口径判定。
 *
 * 探针只打印观测值（clock 秒数、wall 秒数、相对差、tck、times 增量）；
 * 5% 断言在驱动 `run_picolibc_clock_probe.py` 里做。忙等是固定的，不做
 * 时间校准。
 */
#include <stdio.h>
#include <sys/time.h>
#include <sys/times.h>
#include <time.h>
#include <unistd.h>

static double
seconds_since(const struct timeval *a, const struct timeval *b)
{
    return (double)(b->tv_sec - a->tv_sec) +
           (double)(b->tv_usec - a->tv_usec) / 1e6;
}

int
main(void)
{
    struct timeval w0, w1;
    struct tms tm0, tm1;
    clock_t c0, c1, t0, t1;
    volatile unsigned long acc = 0;
    unsigned long i;
    long tck;
    double wall, clk;
    unsigned long long times_delta, clock_delta;
    int times_ok, clock_ok;

    tck = sysconf(_SC_CLK_TCK);
    gettimeofday(&w0, NULL);
    t0 = times(&tm0);
    c0 = clock();
    for (i = 0; i < 10000000UL; i++)
        acc += i;
    c1 = clock();
    t1 = times(&tm1);
    gettimeofday(&w1, NULL);

    wall = seconds_since(&w0, &w1);
    times_ok = (t0 != (clock_t)-1 && t1 != (clock_t)-1);
    clock_ok = (c0 != (clock_t)-1 && c1 != (clock_t)-1);
    clk = clock_ok ? (double)(c1 - c0) / (double)CLOCKS_PER_SEC : 0.0;
    times_delta = times_ok ? (unsigned long long)(t1 - t0) : 0;
    clock_delta = clock_ok ? (unsigned long long)(c1 - c0) : 0;
    printf("probe clock=%.6f wall=%.6f rel=%+.4f tck=%ld "
           "times=%llu times_ok=%d clockticks=%llu clock_ok=%d acc=%lu\n",
           clk, wall, wall > 0.0 ? (clk - wall) / wall : 0.0, tck,
           times_delta, times_ok, clock_delta, clock_ok, acc);
    return 0;
}
