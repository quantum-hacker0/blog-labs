#!/bin/bash
# Run inside the privileged Ubuntu 24.04 container (see README.md).
set -u
cd "$(dirname "$0")"
mkdir -p results
./writeuser > results/results.json 2> results/harness.err
rc=$?
{
    echo "uname: $(uname -a)"
    echo "kernel: $(uname -r)"
    echo "clang: $(clang --version | head -1)"
    echo "libbpf: $(pkg-config --modversion libbpf 2>/dev/null || echo unknown)"
    echo "bpftool: $(${BPFTOOL:-/usr/lib/linux-tools/6.8.0-31-generic/bpftool} version 2>/dev/null | head -1)"
    echo "tracefs: $(test -e /sys/kernel/tracing/events/syscalls/sys_enter_getpid && echo mounted || echo missing)"
} > results/environment.txt
dmesg | grep 'installing a program with bpf_probe_write_user' | tail -3 > results/dmesg.txt || true
python3 summarize.py >/dev/null
exit $rc
