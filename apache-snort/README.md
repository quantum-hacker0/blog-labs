# apache-snort

Lab files for [From CVE-2021-41773 to a Snort signature](https://ahmedmemon.io/posts/from-cve-2021-41773-to-snort-signature/).

The three-container httpd lab, the 25-request pcap, the Snort config and rules, and the scripts that build the alert matrix.

## Environment

Ubuntu 22.04 `snort` package 2.9.15.1 in a container named `snortlab`; the three httpd containers are `httpd49`, `httpd50`, `httpd51` on loopback ports 8081–8083.

## Reproduce

```bash
# 1. Start and configure the three httpd containers
./scripts/setup-containers.sh

# 2. Send the labeled request suite while capturing loopback traffic
#    (capture command from the post; run in another terminal or background it)
tcpdump -i lo -s 0 -w cve-2021-41773.pcap \
  'tcp port 8081 or tcp port 8082 or tcp port 8083'

./requests.sh 2> results/request_log.txt

# 3. Run Snort over the pcap. snort.conf includes /work/rules.rules,
#    so copy the rule set you want to test into the container's /work/.
docker cp rules-final.rules snortlab:/work/rules.rules
docker exec snortlab snort -A console -c /work/snort.conf \
  -r /work/cve-2021-41773.pcap -k none > results/snort_probe.out 2> results/snort_probe.err

# 4. Rebuild the matrix from the pcap, request log, and Snort output
python3 analyze.py > results/matrix.md
```

`requests.sh` and `analyze.py` assume the working directory is this lab directory. `analyze.py` reads `results/request_log.txt` and `results/snort_probe.out` (override the directory with `RESULTS_DIR`; override the container name with `SNORT_CONTAINER`).

## Rules and probe files

- `rules-final.rules` — the four rules shown in the post: `sid:1000001` (naive `http_uri`), `sid:1000002` (v1 `http_raw_uri`), `sid:1000003` (final pcre traversal), and `sid:1000004` (pcre + `/cgi-bin/` RCE).
- `rules-probes.rules` — the Q1–Q6 probe rules (sids `9000401`–`9000406`) that were in the lab's original `rules.rules`.
- `snort_probe.out` / `snort_probe.err` — the captured probe run in `results/` (sids `9000301`–`9000304`). The probe rule file that produced those sids was not preserved separately; the post's probe table summarizes what they tested.
- `snort.conf` includes `config event_queue: log 10` (the probe harness setting); `snort_noeq.conf` is the same config without that line.

## Files

| File | What it is |
| --- | --- |
| `cve-2021-41773.pcap` | 25-request capture (8 benign, 17 attack variants) |
| `requests.sh` | Sends the labeled request suite and prints status codes to stderr |
| `analyze.py` | Maps client ports to request labels and emits the alert matrix |
| `snort.conf`, `snort_noeq.conf` | Snort 2.9 configs for the lab ports |
| `rules-final.rules`, `rules-probes.rules` | Final rules and probe rules |
| `scripts/setup-containers.sh` | Creates and configures the three httpd containers |
| `results/` | `matrix.md`, `request_log.txt`, `snort_probe.out`, `snort_probe.err` |
| `patches/` | `diff -u` of `server/request.c` and `server/util.c` between httpd 2.4.48, 2.4.49, 2.4.50, and 2.4.51 |

The full extracted httpd source trees and tarballs (~228 MB) are not checked in; download the official tarballs for 2.4.48–2.4.51 if you want to redo the source diff from scratch.
