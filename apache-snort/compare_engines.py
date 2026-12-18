#!/usr/bin/env python3
"""Build a Snort-vs-Suricata alert matrix for the CVE-2021-41773 lab pcap."""
import argparse
import collections
import json
import re
import subprocess

SNORT_SIDS = {"naive": 1000001, "v1": 1000002, "pcre": 1000003, "rce": 1000004}
SURICATA_SIDS = {"naive": 2000001, "v1": 2000002, "pcre": 2000003, "rce": 2000004}


def request_ports(pcap):
    out = subprocess.run(
        ["tshark", "-r", pcap, "-Y", "http.request", "-T", "fields", "-e", "tcp.srcport"],
        capture_output=True, text=True, check=True,
    ).stdout
    ports, seen = [], set()
    for token in out.split():
        port = int(token)
        if port not in seen:
            seen.add(port)
            ports.append(port)
    return ports


def snort_alerts(path):
    alerts = collections.defaultdict(set)
    text = open(path).read()
    pattern = r"\[1:(\d+):\d+\]\s+(.*?)\s+\[\*\*\].*?\{TCP\}\s+127\.0\.0\.1:(\d+) ->"
    for match in re.finditer(pattern, text):
        alerts[int(match.group(3))].add(int(match.group(1)))
    return alerts


def suricata_alerts(path):
    alerts = collections.defaultdict(set)
    for line in open(path):
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("event_type") == "alert":
            alerts[int(event["src_port"])].add(int(event["alert"]["signature_id"]))
    return alerts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pcap", default="cve-2021-41773.pcap")
    ap.add_argument("--log", default="results/request_log.txt")
    ap.add_argument("--snort", default="results/snort_final.out")
    ap.add_argument("--suricata", default="results/suricata/eve.json")
    args = ap.parse_args()

    ports = request_ports(args.pcap)
    log = [line.split() for line in open(args.log) if len(line.split()) == 3]
    if len(ports) != len(log):
        raise SystemExit(f"pcap has {len(ports)} requests, log has {len(log)}")
    labels = {port: (log[i][0], log[i][1], log[i][2]) for i, port in enumerate(ports)}
    snort = snort_alerts(args.snort)
    suricata = suricata_alerts(args.suricata)

    print("| Request | HTTP | Snort naive | Snort v1 | Snort pcre | Snort rce | Suricata naive | Suricata v1 | Suricata pcre | Suricata rce | Path |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for port in ports:
        code, label, path = labels[port]
        s, u = snort.get(port, set()), suricata.get(port, set())
        mark = lambda alerts, sid: "Y" if sid in alerts else "."
        cols = [mark(s, SNORT_SIDS[k]) for k in ("naive", "v1", "pcre", "rce")]
        cols += [mark(u, SURICATA_SIDS[k]) for k in ("naive", "v1", "pcre", "rce")]
        print(f"| `{label}` | {code} | {' | '.join(cols)} | `{path}` |")

    print("\nSummary (benign / attack):")
    for name, alerts, sids in (("Snort", snort, SNORT_SIDS), ("Suricata", suricata, SURICATA_SIDS)):
        for key, sid in sids.items():
            benign = sum(1 for p in ports if sid in alerts.get(p, set()) and labels[p][1].startswith("benign"))
            attack = sum(1 for p in ports if sid in alerts.get(p, set()) and not labels[p][1].startswith("benign"))
            print(f"- {name} {key}: {benign} benign / {attack} attack")


if __name__ == "__main__":
    main()
