CFLAGS ?= -O2 -Wall

all: kvmrun guest.bin

kvmrun: kvmrun.c
	$(CC) $(CFLAGS) -o $@ $<

guest.o: guest.S
	as --32 $< -o $@

guest.bin: guest.o
	ld -m elf_i386 -Ttext 0x1000 --oformat binary $< -o $@

clean:
	rm -f kvmrun guest.o guest.bin
