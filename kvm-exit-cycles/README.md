# kvm-exit-cycles

Lab files for the post [A userspace KVM exit costs 3,800 cycles](https://ahmedmemon.io/posts/a-userspace-kvm-exit-costs-3800-cycles/).

A minimal `/dev/kvm` harness (`kvmlab.c`, about 200 lines) and flat 32-bit guest images. The harness logs VM exits, reads KVM's binary stats fd, and can create an in-kernel irqchip/PIT for the HLT/irqchip control.

## Build and run

Requirements: Linux with `/dev/kvm`, `gcc`, GNU `as`/`ld` (binutils), `perf` optional.

```bash
make
./kvmlab guest.bin
```

`make` builds `kvmlab` and the guest `.bin` files in this directory from the assembly in `guests/`, so the commands in the post work from here:

```bash
QUIET=1 taskset -c 2 perf stat -e cycles,instructions -- ./kvmlab loop_io_1m.bin
QUIET=1 taskset -c 2 perf record -q -g -F 999 -o perf_io.data -- ./kvmlab loop_io_1m.bin
perf report -i perf_io.data --stdio --no-children --sort=symbol

IRQCHIP=1 timeout 2 stdbuf -oL ./kvmlab irqchip.bin
```

The irqchip guest is expected to hang after HLT (`timeout` exits 124): with an in-kernel LAPIC, `kvm_emulate_halt()` puts the vCPU to sleep in the kernel until an interrupt arrives.

`scripts/run-benchmarks.sh` rebuilds everything and writes the demo, loop stats, irqchip control, and perf stat counts into `results/`. Adjust the CPU in `taskset -c 2` to a P-core on your machine.

## Files

| File | What it is |
| --- | --- |
| `kvmlab.c` | The KVM harness: creates the VM/vCPU, sets flat 32-bit sregs/regs, runs the exit loop, reads `KVM_GET_STATS_FD` |
| `guests/guest.S` | Five-exit demo guest (I/O, MMIO, CPUID, RDMSR, WRMSR, HLT) |
| `guests/loop_io.S`, `loop_io_1m.S`, `loop_io_2m.S` | Loop on `out 0xe9` |
| `guests/loop_mmio.S`, `loop_mmio_1m.S`, `loop_mmio_2m.S` | Loop on an unmapped MMIO read |
| `guests/loop_cpuid.S`, `loop_cpuid_1m.S` | Loop on `cpuid` |
| `guests/irqchip.S` | PIC/PIT port writes followed by HLT, for the in-kernel irqchip control |
| `guests/hlt_only.S`, `guests/hlt_sti.S` | Extra HLT controls used to isolate the in-kernel LAPIC behavior |
| `results/` | Captured terminal outputs from the run described in the post |
| `scripts/run-benchmarks.sh` | Rebuild and capture script |

## Environment used in the post

Intel Core i5-1235U (12 logical CPUs, pinned to CPU 2), Linux 6.8.0-149-generic, KVM API 12, gcc 12.3, perf 6.8.12, `kvm_intel` with nested virtualization enabled. The perf captures in `results/` are summaries; regenerate the `.data` files with the `perf record` command above on your kernel. The post also notes a reproducibility run on `6.8.0-nyx+` that matched the stock 6.8 numbers within 1%.
