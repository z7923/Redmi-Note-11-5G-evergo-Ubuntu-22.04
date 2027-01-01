typedef unsigned long u64;

struct timespec {
    long tv_sec;
    long tv_nsec;
};

#define BUFFER_SIZE 49152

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

static void flush_capture(const char *path, const char *buffer, u64 length)
{
    long block_fd = sys_openat(path, 1, 0);
    if (block_fd < 0)
        return;
    if (sys_lseek(block_fd, 0x1F4000, 0) >= 0)
        write_all(block_fd, buffer, length);
    sys_close(block_fd);
}

__attribute__((noreturn)) void _start(void)
{
    static const char header[] = "[evergo-kmsg] capture started after exec\n";
    static const char survived_marker[] = "[evergo-kmsg] survived fixed busy loop after exec\n";
    static const char kmsg_path[] = "/dev/kmsg";
    static const char block_path[] = "/evergo-cc";
    struct timespec start, now;
    u64 used = 0;
    long kmsg_fd;

    copy_text(capture_buffer, &used, header, sizeof(header) - 1);
    kmsg_fd = sys_openat(kmsg_path, 0x800, 0);
    if (kmsg_fd >= 0)
        sys_lseek(kmsg_fd, 0, 2);
    flush_capture(block_path, capture_buffer, used);

    volatile u64 spinner = 0;
    u64 spin_i;
    for (spin_i = 0; spin_i < 200000000UL; spin_i++)
        spinner += spin_i;
    copy_text(capture_buffer, &used, survived_marker, sizeof(survived_marker) - 1);
    flush_capture(block_path, capture_buffer, used);

    syscall4(113, 1, (long)&start, 0, 0);

    long next_flush = 1;
    for (;;) {
        if (kmsg_fd >= 0 && used < BUFFER_SIZE) {
            long rc = sys_read(kmsg_fd, capture_buffer + used, BUFFER_SIZE - used);
            if (rc > 0)
                used += (u64)rc;
        }

        syscall4(113, 1, (long)&now, 0, 0);
        long elapsed = now.tv_sec - start.tv_sec;
        if (elapsed >= next_flush) {
            flush_capture(block_path, capture_buffer, used);
            if (next_flush == 1)
                next_flush = 3;
            else if (next_flush == 3)
                next_flush = 6;
            else if (next_flush == 6)
                next_flush = 9;
            else
                next_flush = 12;
        }
        if (elapsed >= 12)
            break;
        syscall4(124, 0, 0, 0, 0);
    }

    if (kmsg_fd >= 0)
        sys_close(kmsg_fd);

    static char bootloader[] = "bootloader";
    syscall4(142, 0xfee1dead, 672274793, 0xA1B2C3D4, (long)bootloader);

    for (;;)
        syscall4(124, 0, 0, 0, 0);
}
