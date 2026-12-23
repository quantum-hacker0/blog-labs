# dns-resolver-cache

Local caching resolver benchmark and TTL test. Companion to
[the DNS resolver cache post](https://ahmedmemon.io/posts/dns-resolver-cache-ttl-latency/).

`resolver_lab.py` starts a tiny authoritative DNS server in a thread and runs
dnsmasq 2.90 as a local caching resolver in front of it:

```text
client (dnspython) -> dnsmasq 127.0.0.1:5300 -> upstream 127.0.0.1:5301
```

The upstream server assigns TTLs from the query name (`ttl5.lab.test` has a
5 second TTL; `nx.lab.test` returns NXDOMAIN with an SOA minimum of 2
seconds) and counts every query it receives. The client measures latency in
microseconds with `perf_counter_ns()` and records returned TTLs and upstream
query counts.

## Run

```bash
python3 resolver_lab.py
```

Writes `results/results.json` and prints the summary captured in
`results/summary.txt`. Options:

```bash
python3 resolver_lab.py --hits 2000 --misses 200 --spaced-hits 50
python3 resolver_lab.py --resolver-port 5300 --upstream-port 5301 --out results/results.json
```

Requirements: Python 3.10 or newer, `dnspython` (2.8.0 used here), and
`dnsmasq` on `PATH` (2.90 used here). No root is needed; both servers listen
on loopback high ports.

## What it measures

1. **Cache hit vs miss** (`hit_miss`): one warm name queried 2000 times
   back-to-back (hits), 200 unique names queried once each through dnsmasq
   (misses), and 200 unique names queried directly against the upstream
   server, interleaved with the misses. The upstream query count proves
   whether each path reached the server.
2. **Spaced hits** (`spaced_hits`): 50 queries to one cached name with 200 ms
   between queries, to separate resolver work from idle wakeup cost.
3. **TTL expiry** (`ttl_expiry`): names with TTL 1, 2, and 5 seconds polled
   every 200 ms until a re-query reaches upstream, then until the TTL plus 2
   seconds. Records the first re-query time, returned TTL values, upstream
   query count, and cached-hit latency.
4. **TTL alignment** (`ttl_alignment`): five TTL=1 trials polled every 50 ms
   to show the wall-clock phase dependence of dnsmasq's expiry.
5. **Negative caching** (`negative`): NXDOMAIN with an SOA minimum of 2
   seconds polled every 200 ms for 4 seconds.

## Environment used for `results/`

- 12th Gen Intel Core i5-1235U, 12 logical CPUs, 7.5 GiB RAM
- Linux 6.8.0-149-generic, glibc 2.35
- Python 3.10.19, dnspython 2.8.0
- dnsmasq 2.90 (`--no-resolv --no-hosts --cache-size=1000`), upstream
  127.0.0.1:5301, resolver 127.0.0.1:5300
- A browser and other desktop applications were running

## Results

### Cache hit, miss, and direct upstream (microseconds)

| Path | n | Min | Median | Mean | p95 | p99 | Max | Upstream queries |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| dnsmasq cache hit, back-to-back | 2000 | 134.7 | 143.9 | 197.5 | 361.9 | 531.9 | 979.1 | 1 |
| dnsmasq miss | 200 | 938.4 | 1408.8 | 1454.6 | 1903.8 | 2138.4 | 2204.8 | 200 |
| direct upstream | 200 | 839.9 | 1282.7 | 1315.4 | 1698.1 | 1989.8 | 2113.3 | 200 |
| dnsmasq cache hit, 200 ms apart | 50 | 738.3 | 1687.9 | 1730.7 | 2383.0 | 2831.2 | 2831.2 | 1 |

The hit name reached upstream once for 2000 client queries. The 200 miss
names reached upstream 200 times, one each. The first 10 burst hits averaged
636.4 us; the remaining 1990 had a 143.8 us median. Spaced hits cost about
the same as a miss because each query wakes an idle resolver.

### TTL expiry

| TTL | Client queries | Upstream queries | First re-query ms | Early ms | Cached-hit median us |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 s | 16 | 4 | 607.4 | 392.6 | 1929.7 |
| 2 s | 21 | 3 | 1624.3 | 375.7 | 1806.6 |
| 5 s | 36 | 2 | 4462.4 | 537.6 | 1889.8 |

Five TTL=1 alignment trials (50 ms poll) saw first re-queries at 113.1,
1001.2, 952.3, 1008.4, and 1008.8 ms. dnsmasq 2.90 counts TTLs on a
whole-second clock, so an entry can expire up to a second before the nominal
TTL. Returned TTLs decrement at the same second boundaries.

### Negative caching

NXDOMAIN with SOA minimum 2 seconds: 21 client queries over 4 seconds, 3
upstream queries, first re-query at 1419.7 ms (580.3 ms early), and 21
NXDOMAIN responses. Cached NXDOMAIN median latency was 2127.3 us.

## Files

- `resolver_lab.py` - authoritative upstream server, dnsmasq launcher, and
  client scenarios
- `results/results.json` - summary and per-query raw latencies and timelines
- `results/summary.txt` - environment line and summary tables
