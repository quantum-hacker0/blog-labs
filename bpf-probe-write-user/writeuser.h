/* Shared layout between the BPF programs and the userspace harness. */
#ifndef WRITEUSER_H
#define WRITEUSER_H

struct write_cfg {
    unsigned int pid;      /* target pid, 0 means any task */
    unsigned int mode;     /* 0:8 1:1 2:16 3:64 4:4096 5:tp 10:irq 11:kworker 12:exit */
    unsigned long long dst;
    unsigned int len;
    unsigned int pad;
};

struct write_result {
    long long ret;
    unsigned long long pid_tgid;
    char comm[16];
    unsigned int kind;     /* 0 kprobe, 1 tick, 2 workqueue, 3 do_task_dead, 4 tracepoint */
    unsigned int pad;
};

#endif
