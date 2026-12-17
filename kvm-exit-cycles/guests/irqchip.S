.code32
.globl _start
_start:
    mov $0x20, %dx
    mov $0x11, %al
    out %al, %dx
    mov $0x40, %dx
    mov $0x00, %al
    out %al, %dx
    mov $0x80, %dx
    mov $0x00, %al
    out %al, %dx
    mov $0xe9, %dx
    mov $0x42, %al
    out %al, %dx
    hlt
