.code32
.globl _start
_start:
    mov $100000, %ecx
1:  mov 0x100000, %eax
    loop 1b
    hlt
