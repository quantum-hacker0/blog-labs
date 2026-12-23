// SPDX-License-Identifier: GPL-2.0
#include "vmlinux.h"
#include <bpf/bpf_helpers.h>
#include "writeuser.h"

struct {
    __uint(type, BPF_MAP_TYPE_ARRAY);
    __uint(max_entries, 1);
    __type(key, __u32);
    __type(value, struct write_cfg);
} cfg SEC(".maps");

struct {
    __uint(type, BPF_MAP_TYPE_ARRAY);
    __uint(max_entries, 1);
    __type(key, __u32);
    __type(value, struct write_result);
} result SEC(".maps");

static const char payload[64] = "WUSER_PATCHED";
static const char big[4096] = { [0 ... 4095] = 'A' };

static __always_inline void do_write(struct write_cfg *c, __u32 kind)
{
    __u32 key = 0;
    struct write_result *r = bpf_map_lookup_elem(&result, &key);
    if (!r)
        return;

    void *dst = (void *)(unsigned long)c->dst;
    long ret;

    switch (c->mode) {
    case 1:
        ret = bpf_probe_write_user(dst, payload, 1);
        break;
    case 2:
        ret = bpf_probe_write_user(dst, payload, 16);
        break;
    case 3:
        ret = bpf_probe_write_user(dst, payload, 64);
        break;
    case 4:
        ret = bpf_probe_write_user(dst, big, 4096);
        break;
    default:
        ret = bpf_probe_write_user(dst, payload, 8);
        break;
    }

    r->ret = ret;
    r->pid_tgid = bpf_get_current_pid_tgid();
    bpf_get_current_comm(&r->comm, sizeof(r->comm));
    r->kind = kind;
}

/* Normal syscall context: the test process calls getpid() to trigger. */
SEC("kprobe/__x64_sys_getpid")
int handle_getpid(struct pt_regs *ctx)
{
    __u32 key = 0;
    struct write_cfg *c = bpf_map_lookup_elem(&cfg, &key);
    if (!c || c->mode > 4)
        return 0;
    if (c->pid && (__u32)bpf_get_current_pid_tgid() != c->pid)
        return 0;
    do_write(c, 0);
    return 0;
}

/* Same call from a tracepoint program (mode 5). */
SEC("tracepoint/syscalls/sys_enter_getpid")
int handle_tp(struct trace_event_raw_sys_enter *ctx)
{
    __u32 key = 0;
    struct write_cfg *c = bpf_map_lookup_elem(&cfg, &key);
    if (!c || c->mode != 5)
        return 0;
    if (c->pid && (__u32)bpf_get_current_pid_tgid() != c->pid)
        return 0;
    do_write(c, 4);
    return 0;
}

/* Hardirq context: timer tick interrupts the busy-looping test task. */
SEC("kprobe/tick_sched_handle")
int handle_tick(struct pt_regs *ctx)
{
    __u32 key = 0;
    struct write_cfg *c = bpf_map_lookup_elem(&cfg, &key);
    if (!c || c->mode != 10)
        return 0;
    if (c->pid && (__u32)bpf_get_current_pid_tgid() != c->pid)
        return 0;
    do_write(c, 1);
    return 0;
}

/* kworker context: current is a PF_KTHREAD task with no user mm. */
SEC("kprobe/process_one_work")
int handle_work(struct pt_regs *ctx)
{
    __u32 key = 0;
    struct write_cfg *c = bpf_map_lookup_elem(&cfg, &key);
    if (!c || c->mode != 11)
        return 0;
    do_write(c, 2);
    return 0;
}

/* Exit path: PF_EXITING is set before do_task_dead() runs. */
SEC("kprobe/do_task_dead")
int handle_exit(struct pt_regs *ctx)
{
    __u32 key = 0;
    struct write_cfg *c = bpf_map_lookup_elem(&cfg, &key);
    if (!c || c->mode != 12)
        return 0;
    if (c->pid && (__u32)bpf_get_current_pid_tgid() != c->pid)
        return 0;
    do_write(c, 3);
    return 0;
}

char LICENSE[] SEC("license") = "GPL";
