CC ?= gcc
CFLAGS ?= -O2 -Wall -mavx2

all: scan genlog

scan: scan.c
	$(CC) $(CFLAGS) -o $@ $<

genlog: genlog.c
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f scan genlog access.log

.PHONY: all clean
