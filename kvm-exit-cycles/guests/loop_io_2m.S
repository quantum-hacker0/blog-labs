.code32
.globl _start
_start:
    mov $2000000, %ecx
    mov $0x41, %al
1:  out %al, $0xe9
    loop 1b
    hlt
