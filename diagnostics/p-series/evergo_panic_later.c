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

static long sys_openat(const char *path, long flags, long mode)
{
    return syscall4(56, -100, (long)path, flags, mode);
}

static long sys_write(long fd, const void *buf, u64 count)
{
    return syscall4(64, fd, (long)buf, count, 0);
}

static long sys_close(long fd)
{
    return syscall4(57, fd, 0, 0, 0);
}

static void klog(const char *message, u64 length)
{
    long fd = sys_openat("/dev/kmsg", 1, 0);
    if (fd >= 0) {
        sys_write(fd, message, length);
        sys_close(fd);
    }
}

__attribute__((noreturn)) void _start(void)
{
    static const char m_start[] = "<6>[evergo-panic] helper started; delay=10s\n";
    static const char m_crash[] = "<3>[evergo-panic] triggering sysrq crash\n";
    static const char m_open_fail[] = "<3>[evergo-panic] cannot open /proc/sysrq-trigger\n";
    static const char m_write_fail[] = "<3>[evergo-panic] sysrq-trigger write failed\n";
    static const char trigger_path[] = "/proc/sysrq-trigger";
    static const char crash_command[] = "c";
    struct timespec start, now;

    klog(m_start, sizeof(m_start) - 1);
    syscall4(113, 1, (long)&start, 0, 0);

    for (;;) {
        syscall4(113, 1, (long)&now, 0, 0);
        if (now.tv_sec - start.tv_sec >= 10)
            break;
        syscall4(124, 0, 0, 0, 0);
    }

    klog(m_crash, sizeof(m_crash) - 1);
    long fd = sys_openat(trigger_path, 1, 0);
    if (fd < 0) {
        klog(m_open_fail, sizeof(m_open_fail) - 1);
    } else {
        long rc = sys_write(fd, crash_command, 1);
        sys_close(fd);
        if (rc < 0)
            klog(m_write_fail, sizeof(m_write_fail) - 1);
    }

    for (;;)
        syscall4(124, 0, 0, 0, 0);
}
