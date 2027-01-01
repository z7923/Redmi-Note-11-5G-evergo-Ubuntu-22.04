typedef unsigned long u64;
typedef unsigned int u32;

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

static long syscall5(long n, long a, long b, long c, long d, long e)
{
    register long x0 asm("x0") = a;
    register long x1 asm("x1") = b;
    register long x2 asm("x2") = c;
    register long x3 asm("x3") = d;
    register long x4 asm("x4") = e;
    register long x8 asm("x8") = n;
    asm volatile("svc #0" : "+r"(x0) : "r"(x1), "r"(x2), "r"(x3), "r"(x4), "r"(x8) : "memory", "cc");
    return x0;
}

static long sys_mkdirat(const char *p, u32 mode) { return syscall4(34, -100, (long)p, mode, 0); }
static long sys_mknodat(const char *p, u32 mode, u32 dev) { return syscall4(33, -100, (long)p, mode, dev); }
static long sys_openat(const char *p, long flags, long mode) { return syscall4(56, -100, (long)p, flags, mode); }
static long sys_write(long fd, const char *b, u64 n) { return syscall4(64, fd, (long)b, n, 0); }
static long sys_mount(const char *src, const char *tgt, const char *fst, long flags, const char *data) { return syscall5(40, (long)src, (long)tgt, (long)fst, flags, (long)data); }
static long sys_execve(const char *p, char *const argv[], char *const envp[]) { return syscall4(221, (long)p, (long)argv, (long)envp, 0); }

static void klog(const char *s, u64 n)
{
    long fd = sys_openat("/dev/kmsg", 1, 0);
    if (fd >= 0) sys_write(fd, s, n);
}

__attribute__((noreturn)) void _start(void)
{
    static const char m_start[] = "<6>[evergo-wrap] creating dev and mounting pseudo filesystems\n";
    static const char m_exec[] = "<6>[evergo-wrap] exec busybox sh /init.sh\n";
    static const char m_fail[] = "<6>[evergo-wrap] busybox execve returned\n";
    static char busybox[] = "/evergo-tools/bin/busybox";
    static char a0[] = "busybox";
    static char a1[] = "sh";
    static char a2[] = "/init.sh";
    static char env_path[] = "PATH=/evergo-tools/bin:/system/bin:/sbin:/bin";
    static char *argv[] = { a0, a1, a2, 0 };
    static char *envp[] = { env_path, 0 };

    const char *dirs[] = { "/dev", "/dev/pts", "/dev/shm", "/dev/block", "/proc", "/sys", "/tmp", "/newroot", "/run", 0 };
    int i;
    for (i = 0; dirs[i]; i++) sys_mkdirat(dirs[i], 0755);

    sys_mknodat("/dev/null", 0020666, 0x103);
    sys_mknodat("/dev/zero", 0020666, 0x105);
    sys_mknodat("/dev/full", 0020666, 0x107);
    sys_mknodat("/dev/random", 0020666, 0x108);
    sys_mknodat("/dev/urandom", 0020666, 0x109);
    sys_mknodat("/dev/kmsg", 0020600, 0x10b);
    sys_mknodat("/dev/tty", 0020666, 0x500);
    sys_mknodat("/dev/console", 0020600, 0x501);
    sys_mknodat("/dev/ptmx", 0020666, 0x502);

    sys_mount("proc", "/proc", "proc", 0, 0);
    sys_mount("sysfs", "/sys", "sysfs", 0, 0);
    sys_mount("devpts", "/dev/pts", "devpts", 0, 0);

    klog(m_start, sizeof(m_start) - 1);
    klog(m_exec, sizeof(m_exec) - 1);
    sys_execve(busybox, argv, envp);
    klog(m_fail, sizeof(m_fail) - 1);
    for (;;) asm volatile("wfi");
}
