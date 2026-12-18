| Request | HTTP | Snort naive | Snort v1 | Snort pcre | Snort rce | Suricata naive | Suricata v1 | Suricata pcre | Suricata rce | Path |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `benign-root` | 200 | . | . | . | . | . | . | . | . | `/` |
| `benign-index` | 200 | . | . | . | . | . | . | . | . | `/index.html` |
| `benign-pct-dot` | 404 | . | Y | . | . | . | Y | . | . | `/files/readme%2etxt` |
| `benign-query` | 200 | . | Y | . | . | . | Y | . | . | `/?next=/.%2e/.%2e/etc/passwd` |
| `benign-query2` | 404 | . | Y | . | . | . | Y | . | . | `/search?q=/.%2e/.%2e/etc/passwd` |
| `benign-body` | 200 | . | . | . | . | . | . | . | . | `/files/` |
| `benign-dotdot` | 404 | . | . | . | . | . | . | . | . | `/files/foo/../bar` |
| `benign-slashdot` | 404 | . | . | . | . | . | . | . | . | `/files/./bar` |
| `49-read-mix` | 200 | . | Y | Y | . | . | Y | Y | . | `/files/.%2e/.%2e/.%2e/.%2e/etc/passwd` |
| `49-read-both` | 200 | . | Y | Y | . | . | Y | Y | . | `/files/%2e%2e/%2e%2e/%2e%2e/%2e%2e/etc/passwd` |
| `49-read-upper` | 200 | . | Y | Y | . | . | Y | Y | . | `/files/.%2E/.%2E/.%2E/.%2E/etc/passwd` |
| `49-read-mixed` | 200 | . | Y | Y | . | . | Y | Y | . | `/files/%2e%2e/.%2e/%2e%2e/%2e%2e/etc/passwd` |
| `49-rce` | 200 | . | Y | Y | Y | . | Y | Y | Y | `/cgi-bin/.%2e/.%2e/.%2e/.%2e/bin/sh` |
| `50-read-double` | 200 | . | . | Y | . | Y | . | Y | . | `/files/.%%32%65/.%%32%65/.%%32%65/.%%32%65/etc/passwd` |
| `50-rce-double` | 200 | . | . | Y | Y | Y | . | Y | Y | `/cgi-bin/.%%32%65/.%%32%65/.%%32%65/.%%32%65/bin/sh` |
| `50-read-single` | 400 | . | Y | Y | . | . | Y | Y | . | `/files/.%2e/.%2e/.%2e/.%2e/etc/passwd` |
| `49-read-dbl` | 200 | . | . | Y | . | Y | . | Y | . | `/files/.%%32%65/.%%32%65/.%%32%65/.%%32%65/etc/passwd` |
| `49-read-pct2` | 200 | . | . | Y | . | Y | . | Y | . | `/files/.%2%65/.%2%65/.%2%65/.%2%65/etc/passwd` |
| `49-read-upper2` | 200 | . | . | Y | . | Y | . | Y | . | `/files/.%%32%45/.%%32%45/.%%32%45/.%%32%45/etc/passwd` |
| `49-read-mixed2` | 200 | . | Y | Y | . | Y | Y | Y | . | `/files/%2e%%32%65/%2e%%32%65/%2e%%32%65/%2e%%32%65/etc/passwd` |
| `49-read-literal2` | 200 | . | . | Y | . | Y | . | Y | . | `/files/.%%32e/.%%32e/.%%32e/.%%32e/etc/passwd` |
| `50-read-upper2` | 200 | . | . | Y | . | Y | . | Y | . | `/files/.%%32%45/.%%32%45/.%%32%45/.%%32%45/etc/passwd` |
| `50-read-mixed2` | 200 | . | Y | Y | . | Y | Y | Y | . | `/files/%2e%%32%65/%2e%%32%65/%2e%%32%65/%2e%%32%65/etc/passwd` |
| `50-read-pct2` | 200 | . | . | Y | . | Y | . | Y | . | `/files/.%2%65/.%2%65/.%2%65/.%2%65/etc/passwd` |
| `50-rce-mixed2` | 200 | . | Y | Y | Y | Y | Y | Y | Y | `/cgi-bin/%2e%%32%65/%2e%%32%65/%2e%%32%65/%2e%%32%65/bin/sh` |

Summary (benign / attack):
- Snort naive: 0 benign / 0 attack
- Snort v1: 3 benign / 9 attack
- Snort pcre: 0 benign / 17 attack
- Snort rce: 0 benign / 3 attack
- Suricata naive: 0 benign / 11 attack
- Suricata v1: 3 benign / 9 attack
- Suricata pcre: 0 benign / 17 attack
- Suricata rce: 0 benign / 3 attack
