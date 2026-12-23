// Minimal /dev/kvm VMM: run a flat 32-bit guest and print its userspace exits.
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
#include <sys/stat.h>
#include <unistd.h>

#define MEM_SIZE (1 << 20)
#define CODE_GPA 0x1000

static void die(const char *what)
{
    perror(what);
    exit(1);
}

static long xioctl(int fd, unsigned long req, void *arg)
{
    long r = ioctl(fd, req, arg);
    if (r < 0)
        die("ioctl");
    return r;
}

int main(int argc, char **argv)
{
    const char *path = argc > 1 ? argv[1] : "guest.bin";
    int kvm = open("/dev/kvm", O_RDWR);
    if (kvm < 0)
        die("open /dev/kvm");
    printf("KVM API version: %ld\n", xioctl(kvm, KVM_GET_API_VERSION, 0));
    int vm = (int)xioctl(kvm, KVM_CREATE_VM, 0);

    uint8_t *mem = mmap(NULL, MEM_SIZE, PROT_READ | PROT_WRITE,
                        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (mem == MAP_FAILED)
        die("mmap guest memory");
    int gfd = open(path, O_RDONLY);
    if (gfd < 0)
        die("open guest");
    struct stat st;
    if (fstat(gfd, &st) != 0)
        die("fstat guest");
    if (read(gfd, mem + CODE_GPA, (size_t)st.st_size) != st.st_size)
        die("read guest");
    close(gfd);

    struct kvm_userspace_memory_region region = {
        .slot = 0,
        .guest_phys_addr = 0,
        .memory_size = MEM_SIZE,
        .userspace_addr = (uint64_t)mem,
    };
    xioctl(vm, KVM_SET_USER_MEMORY_REGION, &region);

    int vcpu = (int)xioctl(vm, KVM_CREATE_VCPU, 0);
    int run_size = (int)xioctl(kvm, KVM_GET_VCPU_MMAP_SIZE, 0);
    struct kvm_run *run = mmap(NULL, (size_t)run_size, PROT_READ | PROT_WRITE,
                               MAP_SHARED, vcpu, 0);
    if (run == MAP_FAILED)
        die("mmap kvm_run");

    struct kvm_sregs s;
    xioctl(vcpu, KVM_GET_SREGS, &s);
    struct kvm_segment code = {
        .base = 0, .limit = 0xffffffff, .selector = 0x08,
        .type = 0xb, .present = 1, .db = 1, .s = 1, .g = 1,
    };
    struct kvm_segment data = {
        .base = 0, .limit = 0xffffffff, .selector = 0x10,
        .type = 0x3, .present = 1, .db = 1, .s = 1, .g = 1,
    };
    s.cs = code;
    s.ds = s.es = s.fs = s.gs = s.ss = data;
    s.cr0 = 0x11;
    xioctl(vcpu, KVM_SET_SREGS, &s);

    struct kvm_regs regs = { .rip = CODE_GPA, .rsp = 0x8000, .rflags = 0x2 };
    xioctl(vcpu, KVM_SET_REGS, &regs);

    for (;;) {
        if (ioctl(vcpu, KVM_RUN, 0) < 0) {
            if (errno == EINTR)
                continue;
            die("KVM_RUN");
        }
        switch (run->exit_reason) {
        case KVM_EXIT_IO: {
            uint8_t *p = (uint8_t *)run + run->io.data_offset;
            printf("IO    port=0x%x data=0x%llx\n", run->io.port,
                   (unsigned long long)*(uint64_t *)p);
            break;
        }
        case KVM_EXIT_MMIO:
            printf("MMIO  gpa=0x%llx len=%u\n",
                   (unsigned long long)run->mmio.phys_addr, run->mmio.len);
            if (!run->mmio.is_write) {
                uint32_t v = 0x11223344;
                memcpy(run->mmio.data, &v, run->mmio.len < 4 ? run->mmio.len : 4);
            }
            break;
        case KVM_EXIT_HLT:
            printf("HLT\n");
            return 0;
        default:
            printf("exit reason=%u\n", run->exit_reason);
            return 0;
        }
    }
}
