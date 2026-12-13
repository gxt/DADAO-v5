/* semi_close_elapsed_probe.c — SYS_CLOSE 标准句柄 no-op + SYS_ELAPSED 自检
 *
 * 判据来源（真源）：
 *   - `sdd/spec/Kaiwu-测试机运行环境.md §5.3`：关闭未打开的标准句柄 1/2 为 no-op
 *     （返回 0、句柄仍可写）；`SYS_ELAPSED`/`SYS_TICKFREQ` 的 tick 由实现定义
 *     （QEMU 宿主时钟 / gem5+chipyard 仿真 tick），不得作性能或超时判据。
 *   - `sdd/contracts/contract-semihosting.md §3`：同一口径。
 *
 * 探针只做**功能断言**，不做任何「秒」比较：
 *   1. CLOSE(1) 返回 0（未打开的标准句柄 no-op）；
 *   2. OPEN 一个宿主文件 → 写 1 字节 → CLOSE 该句柄，三者都成功
 *      （已打开句柄仍正常关闭，且 CLOSE(1) 没有破坏文件表）；
 *   3. 再次 CLOSE(1) 返回 0（此时 1 是「未打开的标准句柄」，仍须 no-op）；
 *   4. 关闭后 WRITE(1) 仍成功（未写字节数 = 0，句柄仍可写）；
 *   5. ELAPSED：固定指令数忙等前后各取一次 tick，要求 TICKFREQ > 0 且
 *      tick 单调不减；**不把 tick 换算成秒**，也不与固定时长比较。
 *      观测值经 SYS_WRITE0 打印一行 `SEMI_CLOSE_ELAPSED ...`（不经
 *      `SYS_WRITE(1)`，避免把观测通道和「关闭后仍可写」的断言耦合），
 *      由驱动按平台分类记录。
 *
 * 退出码 = 失败点序号（1–127；见 `sdd/spec/Kaiwu` 的 guest 退出码分段）：
 *   0x31 CLOSE(1) 非 0；0x32 OPEN 失败；0x33 写打开文件失败；
 *   0x34 CLOSE(打开的句柄) 非 0；0x35 再次 CLOSE(1) 非 0；
 *   0x36 关闭后 WRITE(1) 未完整写出；0x37 TICKFREQ == 0；0x38 tick 倒退。
 *   全部通过 ⇒ SYS_EXIT(0)。
 *
 * 固定忙等只用整数运算、不链接 stdio：RTL 仿真（chipyard）按周期推进，
 * 计数过大只会在 `+max-cycles` 上被截断；4096 次足够让两个平台的 tick 前进。
 */
#include <semihost.h>
#include <stdint.h>

#define FAIL(code) sys_semihost_exit(ADP_Stopped_ApplicationExit, (code))

static char *
append_str(char *p, const char *s)
{
    while (*s)
        *p++ = *s++;
    return p;
}

static char *
append_u64(char *p, uint64_t v)
{
    char tmp[20];
    int n = 0;

    if (v == 0) {
        *p++ = '0';
        return p;
    }
    while (v) {
        tmp[n++] = (char)('0' + (v % 10));
        v /= 10;
    }
    while (n)
        *p++ = tmp[--n];
    return p;
}

int
main(void)
{
    /* 1. Unopened standard handle 1: close is a no-op returning 0. */
    if (sys_semihost_close(1) != 0)
        FAIL(0x31);

    /* 2. An actually opened handle still closes normally; the earlier
     *    no-op must not have disturbed the file table. */
    int fd = sys_semihost_open("semi_close_probe.txt", 4);
    if (fd < 0)
        FAIL(0x32);
    if (sys_semihost_write(fd, "Z", 1) != 0)
        FAIL(0x33);
    if (sys_semihost_close(fd) != 0)
        FAIL(0x34);

    /* 3. Once again an unopened standard handle: still a no-op. */
    if (sys_semihost_close(1) != 0)
        FAIL(0x35);

    /* 4. The closed standard handle is still writable. */
    if (sys_semihost_write(1, "K", 1) != 0)
        FAIL(0x36);

    /* 5. ELAPSED self-check over a fixed instruction-count loop.  No seconds
     *    conversion and no wall-clock threshold: only monotonicity and a
     *    non-zero tick frequency are asserted. */
    uint64_t t0 = sys_semihost_elapsed();
    uint64_t freq = sys_semihost_tickfreq();
    volatile uint64_t acc = 0;
    for (uint64_t i = 0; i < 4096; i++)
        acc += i;
    uint64_t t1 = sys_semihost_elapsed();

    if (freq == 0)
        FAIL(0x37);
    if (t1 < t0)
        FAIL(0x38);

    char line[160];
    char *p = line;
    p = append_str(p, "SEMI_CLOSE_ELAPSED t0=");
    p = append_u64(p, t0);
    p = append_str(p, " t1=");
    p = append_u64(p, t1);
    p = append_str(p, " freq=");
    p = append_u64(p, freq);
    p = append_str(p, " delta=");
    p = append_u64(p, t1 - t0);
    p = append_str(p, " acc=");
    p = append_u64(p, acc);
    p = append_str(p, "\n");
    sys_semihost_write0(line);

    sys_semihost_exit(ADP_Stopped_ApplicationExit, 0);
}
