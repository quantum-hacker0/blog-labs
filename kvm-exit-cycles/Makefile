CC ?= gcc
AS ?= as
LD ?= ld
CFLAGS ?= -O2 -Wall

GUESTS := guest loop_io loop_mmio loop_cpuid \
          loop_io_1m loop_mmio_1m loop_cpuid_1m \
          loop_io_2m loop_mmio_2m irqchip hlt_only hlt_sti
BINS := $(addsuffix .bin,$(GUESTS))

all: kvmlab $(BINS)

kvmlab: kvmlab.c
	$(CC) $(CFLAGS) -o $@ $<

%.o: guests/%.S
	$(AS) --32 $< -o $@

%.bin: %.o
	$(LD) -m elf_i386 -Ttext 0x1000 --oformat binary $< -o $@

clean:
	rm -f kvmlab *.o *.bin

.PHONY: all clean
