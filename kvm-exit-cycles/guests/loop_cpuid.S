.code32
.globl _start
_start:
    mov $100000, %esi
    xor %eax, %eax
1:  cpuid
    dec %esi
    jnz 1b
    hlt
