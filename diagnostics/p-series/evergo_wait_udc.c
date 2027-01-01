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

__attribute__((noreturn)) void _start(void)
{
    static const char udc_path[] = "/sys/class/udc/musb-hdrc";
    struct timespec start, now;
    syscall4(113, 1, (long)&start, 0, 0);
    for (;;) {
        if (syscall4(48, -100, (long)udc_path, 0, 0) == 0)
            syscall4(93, 0, 0, 0, 0);
        syscall4(113, 1, (long)&now, 0, 0);
        if (now.tv_sec - start.tv_sec >= 6)
            syscall4(93, 1, 0, 0, 0);
        syscall4(124, 0, 0, 0, 0);
    }
}
