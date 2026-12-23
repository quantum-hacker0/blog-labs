// SPDX-License-Identifier: GPL-2.0
/* Same helper with a non-GPL license, to capture the verifier rejection. */
#include "vmlinux.h"
#include <bpf/bpf_helpers.h>

SEC("kprobe/__x64_sys_getpid")
int handle_getpid(struct pt_regs *ctx)
{
    char src[8] = "PATCHED";
    bpf_probe_write_user((void *)0x10000, src, 8);
    return 0;
}

char LICENSE[] SEC("license") = "MIT";
