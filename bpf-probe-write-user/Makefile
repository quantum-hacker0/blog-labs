BPFTOOL ?= /usr/lib/linux-tools/6.8.0-31-generic/bpftool
CLANG ?= clang
CC ?= gcc
CFLAGS = -g -O2 -Wall -I. -I/usr/include/bpf

all: writeuser

vmlinux.h:
	$(BPFTOOL) btf dump file /sys/kernel/btf/vmlinux format c > $@

writeuser.bpf.o: writeuser.bpf.c writeuser.h vmlinux.h
	$(CLANG) -g -O2 -target bpf -D__TARGET_ARCH_x86 -I/usr/include/x86_64-linux-gnu -I. -c $< -o $@

writeuser.skel.h: writeuser.bpf.o
	$(BPFTOOL) gen skeleton $< > $@

writeuser_mit.bpf.o: writeuser_mit.bpf.c vmlinux.h
	$(CLANG) -g -O2 -target bpf -D__TARGET_ARCH_x86 -I/usr/include/x86_64-linux-gnu -I. -c $< -o $@

writeuser_mit.skel.h: writeuser_mit.bpf.o
	$(BPFTOOL) gen skeleton $< > $@

writeuser: writeuser.c writeuser.h writeuser.skel.h writeuser_mit.skel.h
	$(CC) $(CFLAGS) -o $@ writeuser.c -lbpf -lelf -lz

clean:
	rm -f writeuser *.bpf.o *.skel.h vmlinux.h

.PHONY: all clean
