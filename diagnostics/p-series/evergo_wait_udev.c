typedef unsigned long u64;

struct timespec {
    long tv_sec;
    long tv_nsec;
};

static long syscall4(long n, long a, long b, long c, long d)
{
    register long x0 asm("x0") = a;
    register long x1 asm("x1") = b;
    register long x2 asm("x2") = c;
    register long x3 asm("x3") = d;
    register long x8 asm("x8") = n;
    asm volatile("svc #0" : "+r"(x0) : "r"(x1), "r"(x2), "r"(x3), "r"(x8) : "memory", "cc");
    return x0;
}

static long sys_openat(const char *p, long flags, long mode)
{
    return syscall4(56, -100, (long)p, flags, mode);
}

static long sys_write(long fd, const char *b, u64 n)
{
    return syscall4(64, fd, (long)b, n, 0);
}

static long sys_clock_gettime(long clk, struct timespec *ts)
{
    return syscall4(113, clk, (long)ts, 0, 0);
}

static void klog(const char *s, u64 n)
{
    long fd = sys_openat("/dev/kmsg", 1, 0);
    if (fd >= 0) sys_write(fd, s, n);
}

__attribute__((noreturn)) void _start(void)
{
    static const char m_wait[] = "<6>[evergo-wait] waiting for /sys/class/block/sdc58\n";
    static const char m_ok[] = "<6>[evergo-wait] userdata sysfs ready\n";
    static const char m_timeout[] = "<6>[evergo-wait] timeout waiting for userdata sysfs\n";
    struct timespec start, now;

    klog(m_wait, sizeof(m_wait) - 1);
    sys_clock_gettime(1, &start);

    for (;;) {
        long fd = sys_openat("/sys/class/block/sdc58/dev", 0, 0);
        if (fd >= 0) {
            klog(m_ok, sizeof(m_ok) - 1);
            syscall4(93, 0, 0, 0, 0);
        }

        sys_clock_gettime(1, &now);
        if (now.tv_sec - start.tv_sec >= 8) {
            klog(m_timeout, sizeof(m_timeout) - 1);
            syscall4(93, 1, 0, 0, 0);
        }

        /* Yield without blocking on a timer. */
        syscall4(124, 0, 0, 0, 0);
    }
}
