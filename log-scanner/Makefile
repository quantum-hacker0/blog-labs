CC ?= gcc
CFLAGS ?= -O2 -Wall -mavx2

all: scan genlog mmap_read

scan: scan.c
	$(CC) $(CFLAGS) -o $@ $<

genlog: genlog.c
	$(CC) $(CFLAGS) -o $@ $<

mmap_read: mmap_read.c
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f scan genlog mmap_read access.log

.PHONY: all clean
