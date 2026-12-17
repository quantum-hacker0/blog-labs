.code32
.globl _start
_start:
    mov $2000000, %ecx
1:  mov 0x2000000, %eax
    loop 1b
    hlt
