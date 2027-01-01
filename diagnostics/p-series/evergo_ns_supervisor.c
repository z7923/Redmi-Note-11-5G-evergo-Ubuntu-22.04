typedef unsigned long u64;

struct timespec {
    long tv_sec;
    long tv_nsec;
};

#define BUFFER_SIZE 49152
#define CLONE_NEWPID 0x20000000
#define SIGCHLD 17

static char capture_buffer[BUFFER_SIZE];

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

static long sys_openat(const char *path, long flags, long mode)
{
    return syscall4(56, -100, (long)path, flags, mode);
}

static long sys_read(long fd, void *buf, u64 count)
{
    return syscall4(63, fd, (long)buf, count, 0);
}

static long sys_write(long fd, const void *buf, u64 count)
{
    return syscall4(64, fd, (long)buf, count, 0);
}

static long sys_close(long fd)
{
    return syscall4(57, fd, 0, 0, 0);
}

static long sys_lseek(long fd, long offset, long whence)
{
    return syscall4(62, fd, offset, whence, 0);
}

static void copy_text(char *destination, u64 *position, const char *source, u64 length)
{
    u64 i;
    for (i = 0; i < length && *position < BUFFER_SIZE; i++)
        destination[(*position)++] = source[i];
}

static void write_all(long fd, const char *buffer, u64 length)
{
    u64 done = 0;
    while (done < length) {
        long rc = sys_write(fd, buffer + done, length - done);
        if (rc <= 0)
            break;
        done += (u64)rc;
    }
}

static void flush_capture(const char *path, const char *buffer)
{
    long block_fd = sys_openat(path, 1, 0);
    if (block_fd < 0)
        return;
    if (sys_lseek(block_fd, 0x1F4000, 0) >= 0)
        write_all(block_fd, buffer, BUFFER_SIZE);
    sys_close(block_fd);
}

static void serial_write(long fd, const char *buffer, u64 length)
{
    if (fd >= 0 && length > 0)
        (void)sys_write(fd, buffer, length);
}

__attribute__((noreturn)) void _start(void)
{
    static const char supervisor_header[] = "[evergo-ns] supervisor started\n";
    static const char unshare_fail[] = "[evergo-ns] unshare(CLONE_NEWPID) failed\n";
    static const char child_start[] = "[evergo-ns] launched /system/bin/init as nested PID 1\n";
    static const char child_exec_fail[] = "[evergo-ns] child execve /system/bin/init failed\n";
    static const char child_exit_marker[] = "[evergo-ns] child init exited; flushing capture\n";
    static const char timeout_marker[] = "[evergo-ns] supervisor timeout; rebooting to bootloader\n";
    static const char kmsg_path[] = "/dev/kmsg";
    static const char tty_path[] = "/dev/ttyGS0";
    static char init_path[] = "/system/bin/init";
    static char init_argv0[] = "init";
    static char init_argv1[] = "";
    static char path_env[] = "PATH=/system/bin:/vendor/bin:/sbin:/bin";
    static char *init_argv[] = { init_argv0, 0 };
    static char *init_envp[] = { path_env, 0 };
    static char bootloader[] = "bootloader";

    (void)init_argv1;
    u64 used = 0;
    long tty_fd = sys_openat(tty_path, 0x801, 0);
    copy_text(capture_buffer, &used, supervisor_header, sizeof(supervisor_header) - 1);
    serial_write(tty_fd, capture_buffer, used);

    long kmsg_fd = sys_openat(kmsg_path, 0x800, 0);
    if (kmsg_fd >= 0)
        sys_lseek(kmsg_fd, 0, 2);

    if (syscall4(97, CLONE_NEWPID, 0, 0, 0) < 0) {
        u64 before = used;
        copy_text(capture_buffer, &used, unshare_fail, sizeof(unshare_fail) - 1);
        serial_write(tty_fd, capture_buffer + before, used - before);
    }

    long child = syscall5(220, SIGCHLD, 0, 0, 0, 0);
    if (child == 0) {
        if (kmsg_fd >= 0)
            sys_close(kmsg_fd);
        if (tty_fd >= 0)
            sys_close(tty_fd);
        syscall4(221, (long)init_path, (long)init_argv, (long)init_envp, 0);
        long fail_fd = sys_openat("/dev/kmsg", 1, 0);
        if (fail_fd >= 0) {
            sys_write(fail_fd, child_exec_fail, sizeof(child_exec_fail) - 1);
            sys_close(fail_fd);
        }
        syscall4(93, 127, 0, 0, 0);
    }

    u64 child_marker_start = used;
    copy_text(capture_buffer, &used, child_start, sizeof(child_start) - 1);
    serial_write(tty_fd, capture_buffer + child_marker_start, used - child_marker_start);

    struct timespec start, now;
    syscall4(113, 1, (long)&start, 0, 0);
    int child_status = 0;
    int child_exited = 0;
    for (;;) {
        if (kmsg_fd >= 0 && used < BUFFER_SIZE) {
            u64 read_start = used;
            long rc = sys_read(kmsg_fd, capture_buffer + used, BUFFER_SIZE - used);
            if (rc > 0) {
                used += (u64)rc;
                serial_write(tty_fd, capture_buffer + read_start, (u64)rc);
            }
        }

        long waited = syscall4(260, child, (long)&child_status, 1, 0);
        if (waited == child) {
            child_exited = 1;
            break;
        }
        syscall4(113, 1, (long)&now, 0, 0);
        if (now.tv_sec - start.tv_sec >= 12)
            break;
        syscall4(124, 0, 0, 0, 0);
    }

    u64 marker_start = used;
    if (child_exited)
        copy_text(capture_buffer, &used, child_exit_marker, sizeof(child_exit_marker) - 1);
    else
        copy_text(capture_buffer, &used, timeout_marker, sizeof(timeout_marker) - 1);
    serial_write(tty_fd, capture_buffer + marker_start, used - marker_start);
    if (tty_fd >= 0)
        sys_close(tty_fd);
    if (kmsg_fd >= 0)
        sys_close(kmsg_fd);
    syscall4(142, 0xfee1dead, 672274793, 0xA1B2C3D4, (long)bootloader);
    for (;;)
        syscall4(124, 0, 0, 0, 0);
}
