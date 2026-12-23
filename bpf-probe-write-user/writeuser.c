#define _GNU_SOURCE
// SPDX-License-Identifier: (LGPL-2.1 OR BSD-2-Clause)
#include <errno.h>
#include <sched.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <bpf/bpf.h>
#include <bpf/libbpf.h>
#include "writeuser.h"
#include "writeuser.skel.h"
#include "writeuser_mit.skel.h"

#define PAGE 4096

static struct writeuser_bpf *skel;
static unsigned int self_pid;
static unsigned char big[4096];

static char logbuf[16384];
static size_t loglen;

static int print_cb(enum libbpf_print_level level, const char *fmt, va_list args)
{
    (void)level;
    va_list ap;
    va_copy(ap, args);
    int n = vsnprintf(logbuf + loglen, sizeof(logbuf) - loglen, fmt, ap);
    va_end(ap);
    if (n > 0) {
        loglen += (size_t)n;
        if (loglen >= sizeof(logbuf))
            loglen = sizeof(logbuf) - 1;
    }
    va_list ap2;
    va_copy(ap2, args);
    vfprintf(stderr, fmt, ap2);
    va_end(ap2);
    return 0;
}

static void json_str(const char *s)
{
    putchar('"');
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') {
            putchar('\\');
            putchar(c);
        } else if (c == '\n') {
            fputs("\\n", stdout);
        } else if (c == '\t') {
            fputs("\\t", stdout);
        } else if (c < 0x20) {
            printf("\\u%04x", c);
        } else {
            putchar(c);
        }
    }
    putchar('"');
}

static int map_fd_cfg(void) { return bpf_map__fd(skel->maps.cfg); }
static int map_fd_result(void) { return bpf_map__fd(skel->maps.result); }

static int set_cfg(unsigned int pid, unsigned int mode, unsigned long long dst)
{
    __u32 key = 0;
    struct write_cfg c;
    memset(&c, 0, sizeof(c));
    c.pid = pid;
    c.mode = mode;
    c.dst = dst;
    return bpf_map_update_elem(map_fd_cfg(), &key, &c, BPF_ANY);
}

static void reset_result(void)
{
    __u32 key = 0;
    struct write_result z;
    memset(&z, 0, sizeof(z));
    bpf_map_update_elem(map_fd_result(), &key, &z, BPF_ANY);
}

static int get_result(struct write_result *r)
{
    __u32 key = 0;
    return bpf_map_lookup_elem(map_fd_result(), &key, r);
}

static int trigger(void) { return (int)syscall(SYS_getpid); }

static int count_changed(const unsigned char *before, const unsigned char *after, size_t n)
{
    int c = 0;
    for (size_t i = 0; i < n; i++)
        if (before[i] != after[i])
            c++;
    return c;
}

static void print_case(const char *name, const char *context, unsigned int mode,
                       const struct write_result *r, int changed, long long expect_ret,
                       int expect_changed, const char *note)
{
    char comm[17];
    memcpy(comm, r->comm, 16);
    comm[16] = '\0';
    int ok = (r->ret == expect_ret && changed == expect_changed);
    printf("    {\"name\": ");
    json_str(name);
    printf(", \"context\": ");
    json_str(context);
    printf(", \"mode\": %u, \"ret\": %lld, \"kind\": %u, \"comm\": ", mode, r->ret, r->kind);
    json_str(comm);
    printf(", \"changed\": %d, \"expect_ret\": %lld, \"expect_changed\": %d, \"ok\": %s, \"note\": ",
           changed, expect_ret, expect_changed, ok ? "true" : "false");
    json_str(note);
    printf("}");
}

static int do_inproc(const char *name, const char *context, unsigned int mode,
                     void *dst, unsigned char *buf, size_t len,
                     long long expect_ret, int expect_changed, const char *note)
{
    unsigned char *before = malloc(len ? len : 1);
    if (len)
        memcpy(before, buf, len);
    reset_result();
    set_cfg(self_pid, mode, (unsigned long long)(uintptr_t)dst);
    trigger();
    struct write_result r;
    memset(&r, 0, sizeof(r));
    get_result(&r);
    int changed = len ? count_changed(before, buf, len) : 0;
    free(before);
    print_case(name, context, mode, &r, changed, expect_ret, expect_changed, note);
    return r.ret == expect_ret && changed == expect_changed ? 0 : 1;
}

static void *map_pages(size_t n)
{
    void *p = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    return p == MAP_FAILED ? NULL : p;
}

int main(void)
{
    libbpf_set_print(print_cb);
    memset(big, 'A', sizeof(big));

    struct utsname u;
    uname(&u);

    skel = writeuser_bpf__open();
    if (!skel) {
        fprintf(stderr, "open failed\n");
        return 1;
    }
    if (writeuser_bpf__load(skel)) {
        fprintf(stderr, "load failed\n");
        return 1;
    }
    if (writeuser_bpf__attach(skel)) {
        fprintf(stderr, "attach failed\n");
        return 1;
    }
    self_pid = (unsigned int)getpid();

    int fails = 0;
    printf("{\n");
    printf("  \"environment\": {\"uname\": ");
    json_str(u.release);
    printf(", \"payload\": \"WUSER_PATCHED\", \"big_byte\": \"A\"},\n");
    printf("  \"cases\": [\n");

    int first = 1;
#define SEP() do { if (!first) printf(",\n"); first = 0; } while (0)

    /* 1. stack buffer, 8 bytes */
    {
        unsigned char buf[64];
        memset(buf, 0, sizeof(buf));
        SEP();
        fails += do_inproc("stack_8", "kprobe __x64_sys_getpid", 0, buf, buf, sizeof(buf),
                           0, 8, "8-byte write to stack buffer");
    }

    /* 2. heap buffer, 8 bytes */
    {
        unsigned char *buf = calloc(1, 64);
        SEP();
        fails += do_inproc("heap_8", "kprobe __x64_sys_getpid", 0, buf, buf, 64,
                           0, 8, "8-byte write to heap buffer");
        free(buf);
    }

    /* 3. writable mmap, 16 bytes */
    {
        unsigned char *p = map_pages(PAGE);
        if (p) {
            memset(p, 0xAA, PAGE);
            SEP();
            fails += do_inproc("mmap_rw_16", "kprobe __x64_sys_getpid", 2, p, p, 16,
                               0, 16, "16-byte write to PROT_READ|PROT_WRITE page");
            munmap(p, PAGE);
        }
    }

    /* 4. tracepoint attach, 8 bytes */
    {
        unsigned char buf[64];
        memset(buf, 0, sizeof(buf));
        SEP();
        fails += do_inproc("tracepoint_8", "tracepoint sys_enter_getpid", 5, buf, buf, sizeof(buf),
                           0, 8, "8-byte write from a tracepoint program");
    }

    /* 5. 4096 bytes spanning two mapped pages */
    {
        unsigned char *p = map_pages(2 * PAGE);
        if (p) {
            memset(p, 0, 2 * PAGE);
            SEP();
            fails += do_inproc("cross_page_4096", "kprobe __x64_sys_getpid", 4, p + 2048, p + 2048, 4096,
                               0, 4096, "4096-byte write starting 2048 bytes into a two-page mapping");
            munmap(p, 2 * PAGE);
        }
    }

    /* 6. read-only mapping */
    {
        unsigned char *p = map_pages(PAGE);
        if (p) {
            memset(p, 'O', PAGE);
            mprotect(p, PAGE, PROT_READ);
            SEP();
            fails += do_inproc("mmap_ro_8", "kprobe __x64_sys_getpid", 0, p, p, 16,
                               -EFAULT, 0, "8-byte write to a PROT_READ page");
            munmap(p, PAGE);
        }
    }

    /* 7. unmapped page */
    {
        unsigned char *p = map_pages(PAGE);
        if (p) {
            munmap(p, PAGE);
            SEP();
            struct write_result r;
            memset(&r, 0, sizeof(r));
            reset_result();
            set_cfg(self_pid, 0, (unsigned long long)(uintptr_t)p);
            trigger();
            get_result(&r);
            print_case("unmapped_8", "kprobe __x64_sys_getpid", 0, &r, 0, -EFAULT, 0,
                       "8-byte write to a page after munmap");
            fails += (r.ret == -EFAULT) ? 0 : 1;
        }
    }

    /* 8. partial page: first 8 bytes mapped, next 8 bytes unmapped */
    {
        unsigned char *p = map_pages(2 * PAGE);
        if (p) {
            memset(p, 0x42, 2 * PAGE);
            munmap(p + PAGE, PAGE);
            unsigned char *dst = p + PAGE - 8;
            SEP();
            fails += do_inproc("partial_page_16", "kprobe __x64_sys_getpid", 2, dst, dst, 8,
                               -EFAULT, 8, "16-byte write at page_end-8; only first 8 bytes mapped");
            munmap(p, PAGE);
        }
    }

    /* 9. NULL destination */
    {
        SEP();
        struct write_result r;
        memset(&r, 0, sizeof(r));
        reset_result();
        set_cfg(self_pid, 0, 0);
        trigger();
        get_result(&r);
        print_case("null_8", "kprobe __x64_sys_getpid", 0, &r, 0, -EFAULT, 0,
                   "8-byte write to NULL");
        fails += (r.ret == -EFAULT) ? 0 : 1;
    }

    /* 10. kernel address */
    {
        SEP();
        struct write_result r;
        memset(&r, 0, sizeof(r));
        reset_result();
        set_cfg(self_pid, 0, 0xffffffff81000000ULL);
        trigger();
        get_result(&r);
        print_case("kernel_addr_8", "kprobe __x64_sys_getpid", 0, &r, 0, -EFAULT, 0,
                   "8-byte write to 0xffffffff81000000");
        fails += (r.ret == -EFAULT) ? 0 : 1;
    }

    /* 11. COW page inherited across fork: child writes, parent must not change */
    {
        unsigned char *p = map_pages(PAGE);
        if (p) {
            memset(p, 'P', PAGE);
            int fds[2];
            pipe(fds);
            pid_t pid = fork();
            if (pid == 0) {
                close(fds[0]);
                struct write_result r;
                memset(&r, 0, sizeof(r));
                unsigned int cpid = (unsigned int)getpid();
                reset_result();
                set_cfg(cpid, 0, (unsigned long long)(uintptr_t)p);
                trigger();
                get_result(&r);
                int changed = 0;
                for (int i = 0; i < 64; i++)
                    if (p[i] != 'P') changed++;
                write(fds[1], &r, sizeof(r));
                write(fds[1], &changed, sizeof(changed));
                _exit(0);
            }
            close(fds[1]);
            struct write_result r;
            int child_changed = 0;
            read(fds[0], &r, sizeof(r));
            read(fds[0], &child_changed, sizeof(child_changed));
            close(fds[0]);
            waitpid(pid, NULL, 0);
            int parent_changed = 0;
            for (int i = 0; i < 64; i++)
                if (p[i] != 'P') parent_changed++;
            char note[128];
            snprintf(note, sizeof(note), "child write to inherited COW page; parent_changed=%d", parent_changed);
            SEP();
            print_case("cow_child_8", "kprobe __x64_sys_getpid (child)", 0, &r, child_changed,
                       -EFAULT, 0, note);
            fails += (r.ret == -EFAULT && child_changed == 0 && parent_changed == 0) ? 0 : 1;
            munmap(p, PAGE);
        }
    }

    /* 11b. same COW page after child writes it once, making the page private */
    {
        unsigned char *p = map_pages(PAGE);
        if (p) {
            memset(p, 'P', PAGE);
            int fds[2];
            pipe(fds);
            pid_t pid = fork();
            if (pid == 0) {
                close(fds[0]);
                memset(p, 'C', PAGE);
                struct write_result r;
                memset(&r, 0, sizeof(r));
                unsigned int cpid = (unsigned int)getpid();
                reset_result();
                set_cfg(cpid, 0, (unsigned long long)(uintptr_t)p);
                trigger();
                get_result(&r);
                int changed = 0;
                for (int i = 0; i < 64; i++)
                    if (p[i] != 'C') changed++;
                write(fds[1], &r, sizeof(r));
                write(fds[1], &changed, sizeof(changed));
                _exit(0);
            }
            close(fds[1]);
            struct write_result r;
            int child_changed = 0;
            read(fds[0], &r, sizeof(r));
            read(fds[0], &child_changed, sizeof(child_changed));
            close(fds[0]);
            waitpid(pid, NULL, 0);
            int parent_changed = 0;
            for (int i = 0; i < 64; i++)
                if (p[i] != 'P') parent_changed++;
            char note[128];
            snprintf(note, sizeof(note), "child writes page once, then helper; parent_changed=%d", parent_changed);
            SEP();
            print_case("cow_child_prewritten_8", "kprobe __x64_sys_getpid (child)", 0, &r, child_changed,
                       0, 8, note);
            fails += (r.ret == 0 && child_changed == 8 && parent_changed == 0) ? 0 : 1;
            munmap(p, PAGE);
        }
    }

    /* 12. child maps a different page at the same VA with MAP_FIXED */
    {
        unsigned char *p = map_pages(PAGE);
        if (p) {
            memset(p, 'P', PAGE);
            int fds[2];
            pipe(fds);
            pid_t pid = fork();
            if (pid == 0) {
                close(fds[0]);
                unsigned char *q = mmap(p, PAGE, PROT_READ | PROT_WRITE,
                                        MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0);
                if (q == MAP_FAILED) _exit(2);
                memset(q, 'C', PAGE);
                struct write_result r;
                memset(&r, 0, sizeof(r));
                unsigned int cpid = (unsigned int)getpid();
                reset_result();
                set_cfg(cpid, 0, (unsigned long long)(uintptr_t)q);
                trigger();
                get_result(&r);
                int changed = 0;
                for (int i = 0; i < 64; i++)
                    if (q[i] != 'C') changed++;
                write(fds[1], &r, sizeof(r));
                write(fds[1], &changed, sizeof(changed));
                _exit(0);
            }
            close(fds[1]);
            struct write_result r;
            int child_changed = 0;
            read(fds[0], &r, sizeof(r));
            read(fds[0], &child_changed, sizeof(child_changed));
            close(fds[0]);
            waitpid(pid, NULL, 0);
            int parent_changed = 0;
            for (int i = 0; i < 64; i++)
                if (p[i] != 'P') parent_changed++;
            char note[128];
            snprintf(note, sizeof(note), "same VA mapped separately in child; parent_changed=%d", parent_changed);
            SEP();
            print_case("fixed_va_child_8", "kprobe __x64_sys_getpid (child)", 0, &r, child_changed,
                       0, 8, note);
            fails += (r.ret == 0 && child_changed == 8 && parent_changed == 0) ? 0 : 1;
            munmap(p, PAGE);
        }
    }

    /* 13. hardirq context: timer tick interrupts this busy loop */
    {
        unsigned char buf[64];
        memset(buf, 0, sizeof(buf));
        cpu_set_t set;
        CPU_ZERO(&set);
        if (sched_getaffinity(0, sizeof(set), &set) == 0) {
            int cpu = 0;
            while (cpu < CPU_SETSIZE && !CPU_ISSET(cpu, &set)) cpu++;
            if (cpu < CPU_SETSIZE) {
                CPU_ZERO(&set);
                CPU_SET(cpu, &set);
                sched_setaffinity(0, sizeof(set), &set);
            }
        }
        reset_result();
        set_cfg(self_pid, 10, (unsigned long long)(uintptr_t)buf);
        struct write_result r;
        memset(&r, 0, sizeof(r));
        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        int seen = 0;
        for (;;) {
            get_result(&r);
            if (r.kind == 1) { seen = 1; break; }
            clock_gettime(CLOCK_MONOTONIC, &t1);
            double el = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9;
            if (el > 1.0) break;
        }
        char note[128];
        snprintf(note, sizeof(note), "kprobe tick_sched_handle in hardirq; seen=%d", seen);
        SEP();
        print_case("interrupt_8", "kprobe tick_sched_handle (hardirq)", 10, &r, 0, -EPERM, 0, note);
        fails += (seen && r.ret == -EPERM) ? 0 : 1;
    }

    /* 14. kworker context: process_one_work runs in PF_KTHREAD */
    {
        reset_result();
        set_cfg(0, 11, 0x10000ULL);
        struct write_result r;
        memset(&r, 0, sizeof(r));
        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        int seen = 0;
        for (;;) {
            get_result(&r);
            if (r.kind == 2) { seen = 1; break; }
            sync();
            usleep(20000);
            clock_gettime(CLOCK_MONOTONIC, &t1);
            double el = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9;
            if (el > 3.0) break;
        }
        char note[128];
        snprintf(note, sizeof(note), "kprobe process_one_work in kworker; seen=%d", seen);
        SEP();
        print_case("kworker_8", "kprobe process_one_work (kworker)", 11, &r, 0, -EPERM, 0, note);
        fails += (seen && r.ret == -EPERM) ? 0 : 1;
    }

    /* 15. exiting task: PF_EXITING is set before do_task_dead */
    {
        int fds[2];
        pipe(fds);
        pid_t pid = fork();
        if (pid == 0) {
            close(fds[1]);
            char c;
            read(fds[0], &c, 1);
            _exit(0);
        }
        close(fds[0]);
        unsigned char buf[64];
        memset(buf, 0, sizeof(buf));
        reset_result();
        set_cfg((unsigned int)pid, 12, (unsigned long long)(uintptr_t)buf);
        write(fds[1], "x", 1);
        close(fds[1]);
        waitpid(pid, NULL, 0);
        struct write_result r;
        memset(&r, 0, sizeof(r));
        get_result(&r);
        char note[128];
        snprintf(note, sizeof(note), "kprobe do_task_dead for pid %d; kind=%u", pid, r.kind);
        SEP();
        print_case("exiting_8", "kprobe do_task_dead (PF_EXITING)", 12, &r, 0, -EPERM, 0, note);
        fails += (r.ret == -EPERM && r.kind == 3) ? 0 : 1;
    }

    printf("\n  ],\n");

    /* 16. non-GPL license load */
    {
        loglen = 0;
        logbuf[0] = '\0';
        struct writeuser_mit_bpf *mit = writeuser_mit_bpf__open();
        int ret = -999;
        int err = 0;
        if (mit) {
            ret = writeuser_mit_bpf__load(mit);
            err = errno;
            writeuser_mit_bpf__destroy(mit);
        }
        /* trim leading libbpf log timestamp noise; keep last 400 chars */
        const char *tail = logbuf;
        if (strlen(tail) > 400)
            tail = logbuf + strlen(logbuf) - 400;
        printf("  \"nongpl\": {\"load_ret\": %d, \"errno\": %d, \"errno_name\": ", ret, err);
        json_str(strerror(err));
        printf(", \"log_tail\": ");
        json_str(tail);
        printf("},\n");
    }

    printf("  \"fails\": %d\n}\n", fails);

    writeuser_bpf__destroy(skel);
    return fails ? 2 : 0;
}
