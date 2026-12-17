.code32
.globl _start
_start:
    mov $1000000, %ecx
1:  mov 0x1000000, %eax
    loop 1b
    hlt
