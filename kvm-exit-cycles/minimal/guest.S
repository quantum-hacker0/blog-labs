.code32
.globl _start
_start:
    mov $0x42, %al
    out %al, $0xe9            # KVM_EXIT_IO, port 0xe9
    mov 0x100000, %eax        # KVM_EXIT_MMIO, unmapped GPA
    xor %eax, %eax
    cpuid                      # handled in-kernel; no userspace exit
    hlt                        # KVM_EXIT_HLT
1:  jmp 1b
