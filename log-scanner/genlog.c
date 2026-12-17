#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LINE 128

static const char *lines[] = {
    "Jan 12 03:04:05 web01 sshd[1234]: Failed password for root from 10.0.0.1 port 22 ssh2",
    "Jan 12 03:04:06 web01 sshd[1235]: Accepted password for alice from 10.0.0.2 port 22 ssh2",
    "Jan 12 03:04:07 web01 sudo: alice : TTY=pts/0 ; PWD=/home/alice ; USER=root ; COMMAND=/bin/cat /etc/shadow",
    "Jan 12 03:04:08 web01 systemd[1]: session opened for user root by (uid=0)",
    "10.0.0.1 - - [12/Jan/2026:03:04:09 +0000] \"GET /admin/login HTTP/1.1\" 200 1234 \"-\" \"curl/8.0\"",
    "Jan 12 03:04:10 web01 kernel: [12345.678] Connection reset by peer",
    "Jan 12 03:04:11 web01 sshd[1236]: Invalid user oracle from 10.0.0.3 port 40022",
    "Jan 12 03:04:12 web01 login[999]: root: login on tty1",
    "Jan 12 03:04:13 web01 cron[777]: (root) CMD (run-parts /etc/cron.hourly)",
    "Jan 12 03:04:14 web01 sshd[1237]: Connection closed by authenticating user alice 10.0.0.2 port 22",
    "Jan 12 03:04:15 web01 nginx: 10.0.0.4 \"GET /index.html HTTP/1.1\" 200 512",
    "Jan 12 03:04:16 web01 sshd[1238]: Failed password for invalid user admin from 10.0.0.5 port 22",
    "Jan 12 03:04:17 web01 systemd[1]: Started Session 42 of user alice.",
    "Jan 12 03:04:18 web01 kernel: [12346.001] TCP: request_sock_TCP: Possible SYN flooding on port 80",
    "Jan 12 03:04:19 web01 sudo: bob : TTY=pts/1 ; PWD=/tmp ; USER=root ; COMMAND=/bin/bash",
    "Jan 12 03:04:20 web01 sshd[1239]: Accepted publickey for bob from 10.0.0.6 port 22 ssh2",
};
#define NLINES (sizeof(lines) / sizeof(lines[0]))

int main(int argc, char **argv)
{
    const char *path = argc > 1 ? argv[1] : "access.log";
    size_t total = argc > 2 ? strtoull(argv[2], NULL, 10) : (1ULL << 30);
    unsigned char *block = malloc(1 << 20);
    if (!block) { perror("malloc"); return 1; }

    for (size_t i = 0; i < (1 << 20); i += LINE) {
        const char *src = lines[(i / LINE) % NLINES];
        size_t len = strlen(src);
        if (len > LINE - 2) len = LINE - 2;
        memset(block + i, ' ', LINE);
        memcpy(block + i, src, len);
        block[i + LINE - 1] = '\n';
    }

    FILE *f = fopen(path, "wb");
    if (!f) { perror("fopen"); return 1; }
    size_t written = 0;
    while (written < total) {
        size_t n = total - written;
        if (n > (1 << 20)) n = 1 << 20;
        if (fwrite(block, 1, n, f) != n) { perror("fwrite"); return 1; }
        written += n;
    }
    fclose(f);
    fprintf(stderr, "wrote %zu bytes to %s (%zu lines)\n", written, path, written / LINE);
    return 0;
}
