.code32
.globl _start
_start:
    mov $0x42, %al
    out %al, $0xe9            # KVM_EXIT_IO, port 0xe9, 'B'
    mov 0x100000, %eax        # KVM_EXIT_MMIO, unmapped GPA 0x100000
    mov $0, %eax
    cpuid                      # CPUID leaf 0
    mov $0xdeadbeef, %ecx
    rdmsr                      # unhandled MSR -> KVM_EXIT_X86_RDMSR
    mov $0xdeadbeef, %ecx
    xor %eax, %eax
    xor %edx, %edx
    wrmsr                      # unhandled MSR -> KVM_EXIT_X86_WRMSR
    hlt                        # KVM_EXIT_HLT
1:  jmp 1b
