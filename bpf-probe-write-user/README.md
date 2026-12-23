# bpf-probe-write-user

Measured behaviour of the `bpf_probe_write_user` BPF helper on Linux 6.8.0-149-generic. Companion to
[the bpf_probe_write_user post](https://ahmedmemon.io/posts/bpf-probe-write-user-linux-6-8/).

The lab builds one libbpf program with six attach points and a userspace harness that runs 16 cases:

- normal writes to stack, heap, `PROT_READ|PROT_WRITE` mmap, and a two-page mapping
- the same helper called from a tracepoint program instead of a kprobe
- read-only mapping, unmapped page, NULL, and kernel address destinations
- a 16-byte write that crosses from a mapped page into an unmapped page
- a copy-on-write page inherited across `fork()`, before and after the child writes it
- the same virtual address mapped separately in parent and child
- hardirq context (`kprobe/tick_sched_handle`), kworker context
  (`kprobe/process_one_work`), and an exiting task (`kprobe/do_task_dead`)
- a non-GPL licensed program, to capture the verifier rejection

## Environment

- Linux 6.8.0-149-generic, x86_64, Ubuntu 24.04 container, privileged, `--pid=host`
- clang 18.1.3, libbpf 1.3.0, bpftool 7.4.0, tracefs mounted at `/sys/kernel/tracing`
- The container needs `--pid=host` because `bpf_get_current_pid_tgid()` returns the
  initial PID namespace PID (`task->pid`/`task->tgid`), while the harness's
  `getpid()` sees the container namespace PID. Without `--pid=host` the PID
  filter in the kprobe programs does not match.

## Build and run

```bash
docker run -d --name bpfwrite --privileged --pid=host \
  -v "$PWD:/work" ubuntu:24.04 sleep infinity

docker exec bpfwrite bash -c '
  apt-get update &&
  DEBIAN_FRONTEND=noninteractive apt-get install -y \
    clang gcc make libbpf-dev linux-tools-common \
    linux-tools-6.8.0-31-generic libelf-dev zlib1g-dev pkg-config
  mount -t tracefs nodev /sys/kernel/tracing
'
docker exec -w /work bpfwrite make
docker exec -w /work bpfwrite ./run.sh
```

`make` generates `vmlinux.h` from the running kernel's BTF, compiles the BPF
objects, generates the skeletons with `bpftool gen skeleton`, and builds
`writeuser`. `run.sh` writes `results/results.json`, `results/harness.err`,
`results/environment.txt`, `results/dmesg.txt`, and `results/summary.txt`.
The harness exits non-zero if any case differs from its expected result.

## Results

All 16 cases pass (`fails: 0`). `ret` is the helper return value; `-14` is
`-EFAULT` and `-1` is `-EPERM`.

| Case | Context | `ret` | Changed bytes | What it shows |
| --- | --- | ---: | ---: | --- |
| `stack_8` | kprobe | 0 | 8 | stack buffer written |
| `heap_8` | kprobe | 0 | 8 | heap buffer written |
| `mmap_rw_16` | kprobe | 0 | 16 | writable page written |
| `tracepoint_8` | tracepoint | 0 | 8 | helper also allowed from tracepoint programs |
| `cross_page_4096` | kprobe | 0 | 4096 | 4096-byte write across two mapped pages works |
| `mmap_ro_8` | kprobe | -14 | 0 | `PROT_READ` page faults |
| `unmapped_8` | kprobe | -14 | 0 | unmapped page faults |
| `partial_page_16` | kprobe | -14 | 8 | first 8 bytes written before the fault; returns `-EFAULT` |
| `null_8` | kprobe | -14 | 0 | NULL fails `access_ok` |
| `kernel_addr_8` | kprobe | -14 | 0 | `0xffffffff81000000` fails `access_ok` |
| `cow_child_8` | kprobe, child | -14 | 0 | inherited COW page fails with `-EFAULT` |
| `cow_child_prewritten_8` | kprobe, child | 0 | 8 | after child writes the page, the helper succeeds |
| `fixed_va_child_8` | kprobe, child | 0 | 8 | same VA in child changes child's mapping only |
| `interrupt_8` | kprobe `tick_sched_handle` | -1 | 0 | hardirq context returns `-EPERM` |
| `kworker_8` | kprobe `process_one_work` | -1 | 0 | PF_KTHREAD context returns `-EPERM` |
| `exiting_8` | kprobe `do_task_dead` | -1 | 0 | PF_EXITING context returns `-EPERM` |

The non-GPL program fails to load with `-22` (`EINVAL`) and the verifier says
`cannot call GPL-restricted function from non-GPL compatible program`. Loading
the GPL program logs
`writeuser[...] is installing a program with bpf_probe_write_user helper that may corrupt user memory!`
in `dmesg`.

## Kernel source notes

From Linux v6.8 `kernel/trace/bpf_trace.c`:

- `bpf_probe_write_user()` checks `in_interrupt()`, `PF_KTHREAD`, `PF_EXITING`,
  and `nmi_uaccess_okay()` before calling `copy_to_user_nofault()`. Any of
  those checks returns `-EPERM`.
- `bpf_probe_write_user_proto` has `.gpl_only = true` and
  `.arg3_type = ARG_CONST_SIZE`.
- `bpf_get_probe_write_proto()` checks `capable(CAP_SYS_ADMIN)` and emits the
  `pr_warn_ratelimited` warning when the program is installed.
- The helper is returned by `bpf_tracing_func_proto()` for `BPF_FUNC_probe_write_user`,
  gated on `security_locked_down(LOCKDOWN_BPF_WRITE_USER)`.
- `copy_to_user_nofault()` in `mm/maccess.c` calls `access_ok()` then
  `pagefault_disable()` and `__copy_to_user_inatomic()`. That explains the
  COW result: the child's inherited private page is read-only in the PTE, and
  a write fault cannot be resolved with page faults disabled, so the copy
  returns `-EFAULT`.

## Files

- `writeuser.bpf.c`, `writeuser.h` — kprobe and tracepoint programs, cfg/result maps
- `writeuser_mit.bpf.c` — non-GPL probe
- `writeuser.c` — userspace harness and JSON output
- `summarize.py`, `run.sh` — runner and summary renderer
- `results/results.json`, `results/summary.txt` — captured results
- `results/harness.err` — libbpf log including the non-GPL verifier error
- `results/dmesg.txt`, `results/environment.txt` — warning line and toolchain versions
