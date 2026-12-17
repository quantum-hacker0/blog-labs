.code32
.globl _start
_start:
    mov $1000000, %esi
    xor %eax, %eax
1:  cpuid
    dec %esi
    jnz 1b
    hlt
