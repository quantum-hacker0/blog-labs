// Minimal x86 KVM harness: run a flat 32-bit guest and log every VM exit.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/kvm.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

#define MEM_SIZE (1 << 20)   // 1 MiB guest physical memory
#define CODE_GPA 0x1000

#define P(...) do { if (!quiet) printf(__VA_ARGS__); } while (0)

static void die(const char *what) {
    fprintf(stderr, "%s: %s\n", what, strerror(errno));
    exit(1);
}

static long xioctl(int fd, unsigned long req, void *arg) {
    long r = ioctl(fd, req, arg);
    if (r < 0) {
        fprintf(stderr, "ioctl 0x%lx failed: %s\n", req, strerror(errno));
        exit(1);
    }
    return r;
}

static void setup_sregs(int vcpu_fd) {
    struct kvm_sregs s;
    xioctl(vcpu_fd, KVM_GET_SREGS, &s);

    struct kvm_segment code = {
        .base = 0, .limit = 0xffffffff, .selector = 0x08,
        .type = 0xb, .present = 1, .dpl = 0, .db = 1, .s = 1, .l = 0, .g = 1,
    };
    struct kvm_segment data = {
        .base = 0, .limit = 0xffffffff, .selector = 0x10,
        .type = 0x3, .present = 1, .dpl = 0, .db = 1, .s = 1, .l = 0, .g = 1,
    };
    s.cs = code;
    s.ds = s.es = s.fs = s.gs = s.ss = data;
    s.tr = (struct kvm_segment){
        .base = 0, .limit = 0xffff, .selector = 0x18,
        .type = 0xb, .present = 1, .s = 0,
    };
    s.cr0 = 0x11;  // PE | ET
    s.cr3 = 0;
    s.cr4 = 0;
    s.efer = 0;
    xioctl(vcpu_fd, KVM_SET_SREGS, &s);
}

static void print_stats(const char *label, int fd) {
    uint8_t buf[65536];
    ssize_t n = pread(fd, buf, sizeof(buf), 0);
    if (n < (ssize_t)sizeof(struct kvm_stats_header)) {
        printf("  %s stats: read failed (%zd)\n", label, n);
        return;
    }
    struct kvm_stats_header *h = (struct kvm_stats_header *)buf;
    printf("  %s stats: num_desc=%u name_size=%u id=%s\n", label,
           h->num_desc, h->name_size, (char *)buf + h->id_offset);
    size_t stride = sizeof(struct kvm_stats_desc) + h->name_size;
    for (uint32_t i = 0; i < h->num_desc; i++) {
        struct kvm_stats_desc *d = (struct kvm_stats_desc *)(buf + h->desc_offset + i * stride);
        const char *name = (const char *)d + sizeof(struct kvm_stats_desc);
        if (d->size != 1) continue;
        uint64_t *val = (uint64_t *)(buf + h->data_offset + d->offset);
        if (*val) printf("    %-28s %llu\n", name, (unsigned long long)*val);
    }
}

int main(int argc, char **argv) {
    int quiet = getenv("QUIET") != NULL;
    const char *guest_path = argc > 1 ? argv[1] : "guest.bin";
    const char *loop_mode = argc > 2 ? argv[2] : "demo";

    FILE *gf = fopen(guest_path, "rb");
    if (!gf) die("fopen guest");
    static uint8_t guest[65536];
    size_t glen = fread(guest, 1, sizeof(guest), gf);
    fclose(gf);

    int kvm_fd = open("/dev/kvm", O_RDWR);
    if (kvm_fd < 0) die("open /dev/kvm");
    if (!quiet) printf("KVM API version: %ld\n", xioctl(kvm_fd, KVM_GET_API_VERSION, 0));
    if (!quiet) printf("KVM_GET_VCPU_MMAP_SIZE: %ld\n", xioctl(kvm_fd, KVM_GET_VCPU_MMAP_SIZE, 0));

    int vm_fd = xioctl(kvm_fd, KVM_CREATE_VM, 0);
    if (ioctl(vm_fd, KVM_SET_TSS_ADDR, 0xffffd000UL) < 0)
        perror("KVM_SET_TSS_ADDR (optional)");

    uint64_t idmap = 0xfffff000ULL;
    ioctl(vm_fd, KVM_SET_IDENTITY_MAP_ADDR, &idmap);

    // Ask KVM to send unhandled/invalid MSR accesses to userspace.
    struct kvm_enable_cap cap = {
        .cap = KVM_CAP_X86_USER_SPACE_MSR,
        .args = { KVM_MSR_EXIT_REASON_INVAL | KVM_MSR_EXIT_REASON_UNKNOWN |
                  KVM_MSR_EXIT_REASON_FILTER },
    };
    if (ioctl(vm_fd, KVM_ENABLE_CAP, &cap) < 0)
        perror("KVM_CAP_X86_USER_SPACE_MSR (optional)");

    uint8_t *mem = mmap(NULL, MEM_SIZE, PROT_READ | PROT_WRITE,
                        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (mem == MAP_FAILED) die("mmap guest memory");
    memcpy(mem + CODE_GPA, guest, glen);

    struct kvm_userspace_memory_region region = {
        .slot = 0,
        .guest_phys_addr = 0,
        .memory_size = MEM_SIZE,
        .userspace_addr = (uint64_t)mem,
    };
    xioctl(vm_fd, KVM_SET_USER_MEMORY_REGION, &region);

    if (getenv("IRQCHIP")) {
        if (ioctl(vm_fd, KVM_CREATE_IRQCHIP, 0) < 0) perror("KVM_CREATE_IRQCHIP");
    }
    if (getenv("PIT")) {
        struct kvm_pit_config pit = { .flags = 0 };
        if (ioctl(vm_fd, KVM_CREATE_PIT2, &pit) < 0) perror("KVM_CREATE_PIT2");
    }

    int vcpu_fd = xioctl(vm_fd, KVM_CREATE_VCPU, 0);
    int mmap_size = xioctl(kvm_fd, KVM_GET_VCPU_MMAP_SIZE, 0);
    struct kvm_run *run = mmap(NULL, mmap_size, PROT_READ | PROT_WRITE,
                               MAP_SHARED, vcpu_fd, 0);
    if (run == MAP_FAILED) die("mmap kvm_run");

    setup_sregs(vcpu_fd);
    struct kvm_regs regs = {
        .rip = CODE_GPA,
        .rsp = 0x8000,
        .rflags = 0x2,
    };
    xioctl(vcpu_fd, KVM_SET_REGS, &regs);

    if (!quiet) printf("guest: %zu bytes at GPA 0x%x, memory %d MiB, mode %s\n",
           glen, CODE_GPA, MEM_SIZE >> 20, loop_mode);

    int exits = 0;
    for (;;) {
        long r = ioctl(vcpu_fd, KVM_RUN, 0);
        if (r < 0) {
            if (errno == EINTR) continue;
            die("KVM_RUN");
        }
        exits++;
        struct kvm_regs gregs = {0};
        if (!quiet) xioctl(vcpu_fd, KVM_GET_REGS, &gregs);

        switch (run->exit_reason) {
        case KVM_EXIT_IO: {
            uint8_t *p = (uint8_t *)run + run->io.data_offset;
            P("exit %2d KVM_EXIT_IO       port=0x%x dir=%s size=%u count=%u data=0x%llx rip=0x%llx\n",
                   exits, run->io.port, run->io.direction == KVM_EXIT_IO_OUT ? "out" : "in",
                   run->io.size, run->io.count,
                   (unsigned long long)*(uint64_t *)p, (unsigned long long)gregs.rip);
            break;
        }
        case KVM_EXIT_MMIO: {
            P("exit %2d KVM_EXIT_MMIO     gpa=0x%llx len=%u %s data=",
                   exits, (unsigned long long)run->mmio.phys_addr, run->mmio.len,
                   run->mmio.is_write ? "write" : "read");
            for (int i = 0; i < run->mmio.len; i++) P("%02x", run->mmio.data[i]);
            P(" rip=0x%llx\n", (unsigned long long)gregs.rip);
            if (!run->mmio.is_write) {
                uint32_t v = 0x11223344;
                memcpy(run->mmio.data, &v, run->mmio.len < 4 ? run->mmio.len : 4);
            }
            break;
        }
        case KVM_EXIT_HLT:
            P("exit %2d KVM_EXIT_HLT      rip=0x%llx\n", exits, (unsigned long long)gregs.rip);
            goto done;
        case KVM_EXIT_X86_RDMSR:
        case KVM_EXIT_X86_WRMSR:
            P("exit %2d KVM_EXIT_%s index=0x%x data=0x%llx reason=0x%x rip=0x%llx\n",
                   exits, run->exit_reason == KVM_EXIT_X86_RDMSR ? "X86_RDMSR" : "X86_WRMSR",
                   run->msr.index, (unsigned long long)run->msr.data,
                   run->msr.reason, (unsigned long long)gregs.rip);
            if (run->exit_reason == KVM_EXIT_X86_RDMSR) {
                run->msr.data = 0x0123456789abcdefULL;
                run->msr.error = 0;
            }
            break;
        case KVM_EXIT_SHUTDOWN:
            P("exit %2d KVM_EXIT_SHUTDOWN rip=0x%llx\n", exits, (unsigned long long)gregs.rip);
            goto done;
        case KVM_EXIT_FAIL_ENTRY:
            P("exit %2d KVM_EXIT_FAIL_ENTRY reason=0x%llx\n",
                   exits, (unsigned long long)run->fail_entry.hardware_entry_failure_reason);
            goto done;
        default:
            P("exit %2d reason=%u rip=0x%llx\n", exits, run->exit_reason,
                   (unsigned long long)gregs.rip);
            goto done;
        }
        if (exits > 2000000) {
            printf("exit limit reached\n");
            break;
        }
    }
done:
    printf("total exits logged: %d\n", exits);
    int vstats = ioctl(vcpu_fd, KVM_GET_STATS_FD, 0);
    if (vstats >= 0) {
        print_stats("vcpu", vstats);
        close(vstats);
    } else perror("KVM_GET_STATS_FD(vcpu)");
    int vmstats = ioctl(vm_fd, KVM_GET_STATS_FD, 0);
    if (vmstats >= 0) {
        print_stats("vm", vmstats);
        close(vmstats);
    } else perror("KVM_GET_STATS_FD(vm)");
    return 0;
}
