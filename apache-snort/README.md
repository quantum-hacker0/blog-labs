# apache-snort

Lab files for [From CVE-2021-41773 to a Snort signature](https://ahmedmemon.io/posts/from-cve-2021-41773-to-snort-signature/), [Snort vs Suricata 2026: one CVE-2021-41773 rule catches 17 of 17 in both](https://ahmedmemon.io/posts/snort-vs-suricata-cve-2021-41773/), and [A Snort rule checklist](https://ahmedmemon.io/posts/snort-rule-checklist/).

The three-container httpd lab, the 25-request pcap, the Snort and Suricata configs and rules, the scripts that build the alert matrices, and the replay benchmark.

## Environment

Ubuntu 22.04 `snort` package 2.9.15.1 in a container named `snortlab`; the three httpd containers are `httpd49`, `httpd50`, `httpd51` on loopback ports 8081–8083; Suricata 8.0.9 from the `jasonish/suricata:latest` image.

## Reproduce

```bash
# 1. Start and configure the three httpd containers
./scripts/setup-containers.sh

# 2. Send the labeled request suite while capturing loopback traffic
#    (capture command from the post; run in another terminal or background it)
tcpdump -i lo -s 0 -w cve-2021-41773.pcap \
  'tcp port 8081 or tcp port 8082 or tcp port 8083'

./requests.sh 2> results/request_log.txt

# 3. Run Snort over the pcap. snort.conf includes /work/rules.rules.
#    Both Snort 2.9 and Suricata 8 require one rule per line.
docker cp rules-singleline.rules snortlab:/work/rules.rules
docker exec snortlab snort -A console -c /work/snort.conf \
  -r /work/cve-2021-41773.pcap -k none > results/snort_final.out 2> results/snort_final.err

# 4. Run Suricata 8 over the same pcap
docker run --rm -v "$PWD:/data" jasonish/suricata:latest \
  -r /data/cve-2021-41773.pcap -S /data/suricata.rules \
  -l /data/results/suricata -k none

# 5. Build the combined 25-row matrix from the pcap, request log, and both outputs
python3 compare_engines.py > results/engine_matrix.md

# Original Snort-only matrix from the first post
python3 analyze.py > results/matrix.md
```

## Benchmark

`bench.py` repeats the 25-request pcap (new client ports per copy, wrapping after 2560 copies, timestamps shifted by one capture span) and times six configurations over the result: Snort 2.9.15.1 with `-A fast` alert file and with `-N -A console` (no output), Suricata 8.0.9 default autofp (12 workers) and `--runmode single`, each with default logging (eve.json + fast.log) and with both outputs disabled. Each configuration runs 3 times; wall and CPU time come from bash `time`, alert counts from the alert files, peak RSS from polling `/proc/<pid>/status` VmHWM, and output size from `du -sb` of the log directory. The generated pcap lives in a temporary directory and is copied to the containers as `/work/bench.pcap` and `/bench/bench.pcap`.

```bash
python3 bench.py --repeat 4000 --runs 3
```

The 4000× run is 1,048,000 packets and 100,000 HTTP requests. Median results are in `results/bench.md`; per-run wall/CPU and alert counts are in `results/bench.json`. Snort has a fixed delay of about 1.0 s in pcap mode (a single copy of the 25-request capture takes about 1.04 s wall), so its 2.0 s wall time over 4000× is mostly startup and drain, not matching. Suricata's default autofp mode emitted 164,307 alerts at 4000× against 172,000 in single mode; the engine's stats reported about 96,000 HTTP flows parsed out of 100,000 and about 4,600 `flow.wrk.flows_evicted_needs_work` events, and the exact counters vary between runs.

`requests.sh`, `analyze.py`, `compare_engines.py`, and `bench.py` assume the working directory is this lab directory. `analyze.py` reads `results/request_log.txt` and `results/snort_probe.out` (override the directory with `RESULTS_DIR`; override the container name with `SNORT_CONTAINER`). `compare_engines.py` defaults to `results/request_log.txt`, `results/snort_final.out`, and `results/suricata/eve.json` (override with `--log`, `--snort`, `--suricata`).

## Rules and probe files

- `rules-singleline.rules` — the four rules shown in both posts, one per line, for Snort 2.9: `sid:1000001` (naive `http_uri`), `sid:1000002` (v1 `http_raw_uri`), `sid:1000003` (final pcre traversal), and `sid:1000004` (pcre + `/cgi-bin/` RCE). `rules.rules` is the same set under the filename `snort.conf` includes.
- `rules-final.rules` — the same four rules wrapped across lines for readability. Both Snort 2.9 and Suricata 8 reject the wrapped form; the single-line files are the runnable ones.
- `suricata.rules` — Suricata 8.0.9 equivalents of the four rules, with sids `2000001`–`2000004`.
- `rules-probes.rules` — the Q1–Q6 probe rules (sids `9000401`–`9000406`) that were in the lab's original `rules.rules`.
- `rules-compare.rules`, `probes-buffer.rules`, `probes-buffer2.rules`, `probes-ff.rules`, `probes-k10.rules` — the buffer probe sets used to compare `http_uri` / `http.uri` normalization between engines, including the `%2e`, `/files/`, `/etc/passwd`, `/bin/sh`, `..`, and `0xFF` probes.
- `snort.conf` includes `config event_queue: log 10` (the probe harness setting); `snort_noeq.conf` is the same config without that line.

## Files

| File | What it is |
| --- | --- |
| `cve-2021-41773.pcap` | 25-request capture (8 benign, 17 attack variants) |
| `requests.sh` | Sends the labeled request suite and prints status codes to stderr |
| `analyze.py` | Maps client ports to request labels and emits the Snort alert matrix |
| `compare_engines.py` | Maps client ports to request labels and emits the combined Snort + Suricata matrix |
| `snort.conf`, `snort_noeq.conf` | Snort 2.9 configs for the lab ports |
| `rules-singleline.rules`, `suricata.rules` | Runnable four-rule sets for Snort 2.9 and Suricata 8 |
| `rules-final.rules`, `rules-probes.rules` | Wrapped rule formatting and probe rules from the first post |
| `scripts/setup-containers.sh` | Creates and configures the three httpd containers |
| `bench.py` | Repeats the pcap and benchmarks Snort 2.9 and Suricata 8 (wall, CPU, alerts, peak RSS, output size) |
| `results/` | `matrix.md`, `engine_matrix.md`, `bench.md`, `bench.json`, `request_log.txt`, `snort_final.out`, `snort_probe.out`, `suricata/eve.json` |
| `patches/` | `diff -u` of `server/request.c` and `server/util.c` between httpd 2.4.48, 2.4.49, 2.4.50, and 2.4.51 |

The full extracted httpd source trees and tarballs (~228 MB) are not checked in; download the official tarballs for 2.4.48–2.4.51 if you want to redo the source diff from scratch.
