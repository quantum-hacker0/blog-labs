#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <immintrin.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define MAX_PAT 16
#define MAX_PAT_LEN 64
#define LINE_SIZE 128

struct pattern_set {
    int n;
    char pat[MAX_PAT][MAX_PAT_LEN];
    size_t len[MAX_PAT];
    uint16_t first_mask[256];
    __m256i first_vec[MAX_PAT];
    __m256i second_vec[MAX_PAT];
};

static void load_patterns(const char *path, struct pattern_set *ps)
{
    FILE *f = fopen(path, "r");
    if (!f) { perror("patterns"); exit(1); }
    char line[256];
    memset(ps, 0, sizeof(*ps));
    while (fgets(line, sizeof(line), f) && ps->n < MAX_PAT) {
        size_t l = strlen(line);
        while (l && (line[l - 1] == '\n' || line[l - 1] == '\r')) line[--l] = 0;
        if (!l) continue;
        int i = ps->n++;
        snprintf(ps->pat[i], MAX_PAT_LEN, "%s", line);
        ps->len[i] = strlen(ps->pat[i]);
        ps->first_mask[(unsigned char)ps->pat[i][0]] |= (uint16_t)(1u << i);
        ps->first_vec[i] = _mm256_set1_epi8(ps->pat[i][0]);
        ps->second_vec[i] = _mm256_set1_epi8(ps->len[i] > 1 ? ps->pat[i][1] : 0);
    }
    fclose(f);
}

static inline size_t check_at(const char *buf, size_t len, size_t pos, const struct pattern_set *ps)
{
    uint16_t pm = ps->first_mask[(unsigned char)buf[pos]];
    size_t hits = 0;
    while (pm) {
        int p = __builtin_ctz(pm);
        pm &= (uint16_t)(pm - 1);
        size_t plen = ps->len[p];
        if (pos + plen > len) continue;
        if (plen > 1 && buf[pos + 1] != ps->pat[p][1]) continue;
        if (memcmp(buf + pos, ps->pat[p], plen) == 0) hits++;
    }
    return hits;
}

static size_t scan_naive(const char *buf, size_t len, const struct pattern_set *ps)
{
    size_t hits = 0;
    for (int p = 0; p < ps->n; p++) {
        const char *cur = buf, *end = buf + len;
        while (cur < end) {
            const char *m = memmem(cur, (size_t)(end - cur), ps->pat[p], ps->len[p]);
            if (!m) break;
            hits++;
            cur = m + 1;
        }
    }
    return hits;
}

static size_t scan_dispatch(const char *buf, size_t len, const struct pattern_set *ps)
{
    size_t hits = 0;
    for (size_t i = 0; i < len; i++) {
        if (ps->first_mask[(unsigned char)buf[i]])
            hits += check_at(buf, len, i, ps);
    }
    return hits;
}

static size_t scan_avx2(const char *buf, size_t len, const struct pattern_set *ps)
{
    size_t hits = 0, i = 0;
    for (; i + 32 <= len; i += 32) {
        __m256i v = _mm256_loadu_si256((const __m256i *)(buf + i));
        __m256i eq = _mm256_setzero_si256();
        for (int p = 0; p < ps->n; p++)
            eq = _mm256_or_si256(eq, _mm256_cmpeq_epi8(v, ps->first_vec[p]));
        unsigned mask = (unsigned)_mm256_movemask_epi8(eq);
        while (mask) {
            int bit = __builtin_ctz(mask);
            mask &= mask - 1;
            hits += check_at(buf, len, i + (size_t)bit, ps);
        }
    }
    for (; i < len; i++) {
        if (ps->first_mask[(unsigned char)buf[i]])
            hits += check_at(buf, len, i, ps);
    }
    return hits;
}


static size_t scan_avx2_2byte(const char *buf, size_t len, const struct pattern_set *ps)
{
    size_t hits = 0, i = 0;
    for (; i + 33 <= len; i += 32) {
        __m256i v = _mm256_loadu_si256((const __m256i *)(buf + i));
        __m256i v2 = _mm256_loadu_si256((const __m256i *)(buf + i + 1));
        __m256i eq = _mm256_setzero_si256();
        for (int p = 0; p < ps->n; p++) {
            __m256i both = _mm256_and_si256(_mm256_cmpeq_epi8(v, ps->first_vec[p]),
                                            _mm256_cmpeq_epi8(v2, ps->second_vec[p]));
            eq = _mm256_or_si256(eq, both);
        }
        unsigned mask = (unsigned)_mm256_movemask_epi8(eq);
        while (mask) {
            int bit = __builtin_ctz(mask);
            mask &= mask - 1;
            hits += check_at(buf, len, i + (size_t)bit, ps);
        }
    }
    for (; i < len; i++) {
        if (ps->first_mask[(unsigned char)buf[i]])
            hits += check_at(buf, len, i, ps);
    }
    return hits;
}

typedef size_t (*scan_fn)(const char *, size_t, const struct pattern_set *);

struct thread_arg {
    const char *buf;
    size_t len;
    const struct pattern_set *ps;
    scan_fn fn;
    size_t hits;
};

static void *thread_main(void *argp)
{
    struct thread_arg *a = argp;
    a->hits = a->fn(a->buf, a->len, a->ps);
    return NULL;
}

static double now_sec(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec / 1e9;
}

int main(int argc, char **argv)
{
    if (argc < 3) {
        fprintf(stderr, "usage: %s <file> <patterns> [--mode read|mmap] [--algo naive|dispatch|avx2|avx2b] [--threads N] [--populate] [--madvise sequential|willneed|huge] [--drop]\n", argv[0]);
        return 1;
    }
    const char *file = argv[1], *patfile = argv[2];
    const char *mode = "mmap", *algo = "naive", *madv = "";
    int threads = 1, populate = 0, drop = 0;
    for (int i = 3; i < argc; i++) {
        if (!strcmp(argv[i], "--mode") && i + 1 < argc) mode = argv[++i];
        else if (!strcmp(argv[i], "--algo") && i + 1 < argc) algo = argv[++i];
        else if (!strcmp(argv[i], "--threads") && i + 1 < argc) threads = atoi(argv[++i]);
        else if (!strcmp(argv[i], "--populate")) populate = 1;
        else if (!strcmp(argv[i], "--madvise") && i + 1 < argc) madv = argv[++i];
        else if (!strcmp(argv[i], "--drop")) drop = 1;
        else { fprintf(stderr, "unknown arg %s\n", argv[i]); return 1; }
    }
    scan_fn fn = !strcmp(algo, "naive") ? scan_naive : !strcmp(algo, "dispatch") ? scan_dispatch : !strcmp(algo, "avx2b") ? scan_avx2_2byte : scan_avx2;
    if (threads < 1) threads = 1;

    struct pattern_set ps;
    load_patterns(patfile, &ps);

    int fd = open(file, O_RDONLY);
    if (fd < 0) { perror("open"); return 1; }
    struct stat st;
    if (fstat(fd, &st)) { perror("fstat"); return 1; }
    size_t size = (size_t)st.st_size;

    if (drop) {
        if (posix_fadvise(fd, 0, 0, POSIX_FADV_DONTNEED))
            perror("posix_fadvise");
    }

    size_t hits = 0;
    double t0 = now_sec();

    if (!strcmp(mode, "read")) {
        size_t chunk = 64 * 1024;
        char *buf = malloc(chunk);
        if (!buf) { perror("malloc"); return 1; }
        size_t off = 0;
        while (off < size) {
            size_t want = size - off < chunk ? size - off : chunk;
            ssize_t r = read(fd, buf, want);
            if (r < 0) { if (errno == EINTR) continue; perror("read"); return 1; }
            if (r == 0) break;
            hits += fn(buf, (size_t)r, &ps);
            off += (size_t)r;
        }
        free(buf);
    } else if (!strcmp(mode, "mmap")) {
        int flags = MAP_PRIVATE | (populate ? MAP_POPULATE : 0);
        char *buf = mmap(NULL, size, PROT_READ, flags, fd, 0);
        if (buf == MAP_FAILED) { perror("mmap"); return 1; }
        if (madv[0]) {
            int adv = !strcmp(madv, "sequential") ? MADV_SEQUENTIAL
                    : !strcmp(madv, "willneed") ? MADV_WILLNEED
                    : !strcmp(madv, "huge") ? MADV_HUGEPAGE : -1;
            if (adv >= 0 && madvise(buf, size, adv)) perror("madvise");
        }
        if (threads == 1) {
            hits = fn(buf, size, &ps);
        } else {
            pthread_t tids[64];
            struct thread_arg args[64];
            if (threads > 64) threads = 64;
            size_t chunk = (size / (size_t)threads) & ~(size_t)(LINE_SIZE - 1);
            for (int t = 0; t < threads; t++) {
                size_t start = (size_t)t * chunk;
                size_t end = (t == threads - 1) ? size : start + chunk;
                args[t] = (struct thread_arg){ buf + start, end - start, &ps, fn, 0 };
                if (pthread_create(&tids[t], NULL, thread_main, &args[t])) { perror("pthread_create"); return 1; }
            }
            for (int t = 0; t < threads; t++) {
                pthread_join(tids[t], NULL);
                hits += args[t].hits;
            }
        }
        munmap(buf, size);
    } else {
        fprintf(stderr, "unknown mode %s\n", mode);
        return 1;
    }

    double t1 = now_sec();
    close(fd);
    double sec = t1 - t0;
    double gib = (double)size / (double)(1ULL << 30);
    printf("mode=%s algo=%s threads=%d populate=%d madvise=%s drop=%d bytes=%zu matches=%zu time=%.4fs throughput=%.2f GiB/s\n",
           mode, algo, threads, populate, madv[0] ? madv : "-", drop, size, hits, sec, gib / sec);
    return 0;
}
