/*
 * mmap_read.c -- compare read() and mmap() for a sequential pass over a file.
 *
 * Both modes run the same checksum over every byte. The timed region covers
 * the page-fault cost each mode pays: read() faults its user buffer during
 * the read loop, mmap() faults the mapping lazily during the scan or up front
 * with MAP_POPULATE / madvise(). Minor and major fault counts come from
 * getrusage(RUSAGE_SELF) around the timed region.
 *
 * Build: make mmap_read
 * Usage: ./mmap_read FILE --mode read|mmap [--bytes N] [--buf N]
 *          [--populate] [--madvise sequential|willneed|huge|populate] [--drop]
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#ifndef MADV_POPULATE_READ
#define MADV_POPULATE_READ 22
#endif

struct opts {
    const char *path;
    int use_mmap;
    size_t bytes;
    size_t bufsz;
    int populate;
    int madvise;
    const char *madvise_name;
    int drop;
};

static double now_sec(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec / 1e9;
}

static uint64_t checksum(const unsigned char *p, size_t n)
{
    uint64_t sum = 0;
    size_t i = 0;
    for (; i + 8 <= n; i += 8) {
        uint64_t v;
        memcpy(&v, p + i, 8);
        sum += v;
    }
    for (; i < n; i++)
        sum += p[i];
    return sum;
}

static void usage(const char *prog)
{
    fprintf(stderr,
            "usage: %s FILE --mode read|mmap [--bytes N] [--buf N]\n"
            "       [--populate] [--madvise sequential|willneed|huge|populate] [--drop]\n",
            prog);
    exit(2);
}

static void parse_args(int argc, char **argv, struct opts *o)
{
    memset(o, 0, sizeof(*o));
    o->bufsz = 65536;
    o->madvise_name = "none";
    if (argc < 2)
        usage(argv[0]);
    o->path = argv[1];
    for (int i = 2; i < argc; i++) {
        if (strcmp(argv[i], "--mode") == 0 && i + 1 < argc) {
            const char *m = argv[++i];
            if (strcmp(m, "read") == 0)
                o->use_mmap = 0;
            else if (strcmp(m, "mmap") == 0)
                o->use_mmap = 1;
            else
                usage(argv[0]);
        } else if (strcmp(argv[i], "--bytes") == 0 && i + 1 < argc) {
            o->bytes = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--buf") == 0 && i + 1 < argc) {
            o->bufsz = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--populate") == 0) {
            o->populate = 1;
        } else if (strcmp(argv[i], "--madvise") == 0 && i + 1 < argc) {
            const char *m = argv[++i];
            if (strcmp(m, "sequential") == 0) {
                o->madvise = MADV_SEQUENTIAL;
                o->madvise_name = "sequential";
            } else if (strcmp(m, "willneed") == 0) {
                o->madvise = MADV_WILLNEED;
                o->madvise_name = "willneed";
            } else if (strcmp(m, "huge") == 0) {
                o->madvise = MADV_HUGEPAGE;
                o->madvise_name = "huge";
            } else if (strcmp(m, "populate") == 0) {
                o->madvise = MADV_POPULATE_READ;
                o->madvise_name = "populate";
            } else {
                usage(argv[0]);
            }
        } else if (strcmp(argv[i], "--drop") == 0) {
            o->drop = 1;
        } else {
            usage(argv[0]);
        }
    }
}

int main(int argc, char **argv)
{
    struct opts o;
    parse_args(argc, argv, &o);

    int fd = open(o.path, O_RDONLY);
    if (fd < 0) {
        fprintf(stderr, "open %s: %s\n", o.path, strerror(errno));
        return 1;
    }
    struct stat st;
    if (fstat(fd, &st) != 0) {
        fprintf(stderr, "fstat %s: %s\n", o.path, strerror(errno));
        return 1;
    }
    size_t file_bytes = (size_t)st.st_size;
    size_t bytes = o.bytes ? o.bytes : file_bytes;
    if (bytes > file_bytes)
        bytes = file_bytes;

    struct rusage ru0, ru1;
    uint64_t sum = 0;
    double t0, t1;

    if (!o.use_mmap) {
        unsigned char *buf = malloc(o.bufsz);
        if (!buf) {
            perror("malloc");
            return 1;
        }
        if (o.drop)
            posix_fadvise(fd, 0, (off_t)bytes, POSIX_FADV_DONTNEED);
        getrusage(RUSAGE_SELF, &ru0);
        t0 = now_sec();
        size_t left = bytes;
        while (left) {
            size_t want = left < o.bufsz ? left : o.bufsz;
            ssize_t r = read(fd, buf, want);
            if (r < 0) {
                if (errno == EINTR)
                    continue;
                fprintf(stderr, "read: %s\n", strerror(errno));
                return 1;
            }
            if (r == 0)
                break;
            sum += checksum(buf, (size_t)r);
            left -= (size_t)r;
        }
        t1 = now_sec();
        getrusage(RUSAGE_SELF, &ru1);
        free(buf);
    } else {
        int flags = MAP_PRIVATE | (o.populate ? MAP_POPULATE : 0);
        if (o.drop)
            posix_fadvise(fd, 0, (off_t)bytes, POSIX_FADV_DONTNEED);
        getrusage(RUSAGE_SELF, &ru0);
        t0 = now_sec();
        void *m = mmap(NULL, bytes, PROT_READ, flags, fd, 0);
        if (m == MAP_FAILED) {
            fprintf(stderr, "mmap: %s\n", strerror(errno));
            return 1;
        }
        if (o.madvise && madvise(m, bytes, o.madvise) != 0) {
            fprintf(stderr, "madvise %s: %s\n", o.madvise_name, strerror(errno));
            return 1;
        }
        sum += checksum(m, bytes);
        munmap(m, bytes);
        t1 = now_sec();
        getrusage(RUSAGE_SELF, &ru1);
    }
    close(fd);

    double elapsed = t1 - t0;
    double gib = (double)bytes / (1024.0 * 1024.0 * 1024.0);
    printf("mode=%s bytes=%zu buf=%zu madv=%s populate=%d time=%.4fs throughput=%.2fGiB/s minflt=%ld majflt=%ld checksum=%016llx\n",
           o.use_mmap ? "mmap" : "read", bytes, o.use_mmap ? 0 : o.bufsz,
           o.use_mmap ? o.madvise_name : "n/a", o.populate,
           elapsed, gib / elapsed,
           ru1.ru_minflt - ru0.ru_minflt, ru1.ru_majflt - ru0.ru_majflt,
           (unsigned long long)sum);
    return 0;
}
