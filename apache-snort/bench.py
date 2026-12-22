#!/usr/bin/env python3
"""Replay a repeated CVE-2021-41773 pcap through Snort 2.9 and Suricata 8 and time it.

Usage: python3 bench.py [--repeat 4000] [--runs 3]
Requires the snortlab container (Ubuntu 22.04 snort 2.9.15.1) and the
jasonish/suricata:latest image (Suricata 8.0.9).
"""
import argparse
import json
import os
import re
import struct
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PCAP = os.path.join(HERE, "cve-2021-41773.pcap")
SNORT_CONTAINER = "snortlab"
SURICATA_IMAGE = "jasonish/suricata:latest"
PORTS = (8081, 8082, 8083)

TIME_RE = re.compile(r"wall=([\d.]+) user=([\d.]+) sys=([\d.]+)")
TIMED = 'TIMEFORMAT="wall=%R user=%U sys=%S"; { time "$@" >/dev/null 2>&1; } 2>&1'
TIMED_ARGS = '"$@"'
RSS_WRAPPER = (
    'start=$1; shift; "$@" >/dev/null 2>&1 & pid=$!; max=0; '
    'while kill -0 $pid 2>/dev/null; do '
    'while IFS= read -r line; do case "$line" in VmHWM:*) set -- $line; v=$2; [ "$v" -gt "$max" ] && max=$v;; esac; done < /proc/$pid/status 2>/dev/null; '
    'sleep 0.02; done; wait $pid; echo "maxrss_kb=$max"'
)
NO_OUTPUTS = "--set outputs.1.eve-log.enabled=no --set outputs.0.fast.enabled=no"


def build_repeated_pcap(repeat, out_path):
    raw = open(PCAP, "rb").read()
    pos, packets = 24, []
    while pos < len(raw):
        ts, tu, inc, orig = struct.unpack("<IIII", raw[pos:pos + 16])
        pos += 16
        packets.append((ts, tu, raw[pos:pos + inc]))
        pos += inc
    client_ports = sorted({
        int.from_bytes(d[34:36], "big") for _, _, d in packets
        if int.from_bytes(d[12:14], "big") == 0x0800 and d[23] == 6
        and int.from_bytes(d[34:36], "big") > 1024
        and int.from_bytes(d[36:38], "big") in PORTS
    })
    span = packets[-1][0] - packets[0][0] + 1
    out = bytearray(raw[:24])
    for r in range(repeat):
        mapping = {
            op: 1024 + ((r * len(client_ports) + i) % 64000)
            for i, op in enumerate(client_ports)
        }
        for ts, tu, data in packets:
            d = bytearray(data)
            tcp = 14 + ((d[14] & 0x0F) * 4)
            sp = int.from_bytes(d[tcp:tcp + 2], "big")
            dp = int.from_bytes(d[tcp + 2:tcp + 4], "big")
            if sp in mapping:
                d[tcp:tcp + 2] = mapping[sp].to_bytes(2, "big")
            if dp in mapping:
                d[tcp + 2:tcp + 4] = mapping[dp].to_bytes(2, "big")
            out += struct.pack("<IIII", ts + r * span, tu, len(d), len(d)) + d
    open(out_path, "wb").write(out)
    return len(packets) * repeat, 25 * repeat


def run(cmd, timeout=600):
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if res.returncode != 0:
        raise RuntimeError(f"command failed ({res.returncode}): {' '.join(cmd)}\n{res.stderr[-500:]}")
    return res.stdout + res.stderr


def parse_run(out):
    m = TIME_RE.search(out)
    if not m:
        raise RuntimeError(f"no timing in output: {out[-300:]!r}")
    wall, user, sys_ = map(float, m.groups())
    alerts = re.search(r"alerts=(\d+)", out)
    logbytes = re.search(r"logbytes=(\d+)", out)
    return {
        "wall": wall,
        "user": user,
        "sys": sys_,
        "cpu": round(user + sys_, 3),
        "alerts": int(alerts.group(1)) if alerts else None,
        "log_bytes": int(logbytes.group(1)) if logbytes else 0,
    }


def snort_configs():
    base = "snort -c /work/snort.conf -r /work/bench.pcap -k none"
    return [
        ("snort_logged", "Snort 2.9.15.1, alert file (-A fast)",
         f"snort -A fast -l $d {base[5:]}"),
        ("snort_nooutput", "Snort 2.9.15.1, no alert output (-N -A console)",
         f"snort -N -A console {base[5:]}"),
    ]


def bench_snort(pcap_path, runs):
    run(["docker", "cp", pcap_path, f"{SNORT_CONTAINER}:/work/bench.pcap"])
    results = {}
    for key, label, cmd in snort_configs():
        times = []
        for _ in range(runs):
            if key == "snort_logged":
                body = (f"cd /work; d=$(mktemp -d); {TIMED.replace(TIMED_ARGS, cmd)}; "
                        "echo alerts=$(wc -l < $d/alert); echo logbytes=$(du -sb $d | cut -f1)")
            else:
                body = (f"cd /work; {TIMED.replace(TIMED_ARGS, cmd)}; echo alerts=na; echo logbytes=0")
            times.append(parse_run(run(["docker", "exec", SNORT_CONTAINER, "bash", "-c", body])))
        if key == "snort_logged":
            rss_cmd = f"cd /work; d=$(mktemp -d); bash -c '{RSS_WRAPPER}' _ x snort -A fast -l $d -c /work/snort.conf -r /work/bench.pcap -k none"
        else:
            rss_cmd = f"cd /work; bash -c '{RSS_WRAPPER}' _ x snort -N -A console -c /work/snort.conf -r /work/bench.pcap -k none"
        rss = int(re.search(r"maxrss_kb=(\d+)", run(["docker", "exec", SNORT_CONTAINER, "bash", "-c", rss_cmd])).group(1))
        results[key] = {"label": label, "times": times, "rss_kb": rss}
    return results


def suricata_configs():
    return [
        ("suricata_default_logged", "Suricata 8.0.9 default (autofp, 12 workers), eve.json + fast.log", ""),
        ("suricata_default_nooutput", "Suricata 8.0.9 default (autofp, 12 workers), no alert output", NO_OUTPUTS),
        ("suricata_single_logged", "Suricata 8.0.9 --runmode single, eve.json + fast.log", "--runmode single"),
        ("suricata_single_nooutput", "Suricata 8.0.9 --runmode single, no alert output", f"--runmode single {NO_OUTPUTS}"),
    ]


def bench_suricata(pcap_dir, runs):
    results = {}
    for key, label, extra in suricata_configs():
        times = []
        logged = key.endswith("_logged")
        for _ in range(runs):
            cmd = f"suricata {extra} -r /bench/bench.pcap -S /data/suricata.rules -l $d -k none"
            body = f"d=$(mktemp -d); {TIMED.replace(TIMED_ARGS, cmd)}; "
            if logged:
                body += "echo alerts=$(grep -c '\"event_type\":\"alert\"' $d/eve.json); echo logbytes=$(du -sb $d | cut -f1)"
            else:
                body += "echo alerts=na; echo logbytes=0"
            out = run(["docker", "run", "--rm", "--entrypoint", "bash",
                       "-v", f"{HERE}:/data:ro", "-v", f"{pcap_dir}:/bench:ro", SURICATA_IMAGE, "-c", body])
            times.append(parse_run(out))
        cmd = f"suricata {extra} -r /bench/bench.pcap -S /data/suricata.rules -l $d -k none"
        rss = int(re.search(r"maxrss_kb=(\d+)", run([
            "docker", "run", "--rm", "--entrypoint", "bash",
            "-v", f"{HERE}:/data:ro", "-v", f"{pcap_dir}:/bench:ro", SURICATA_IMAGE,
            "-c", f"d=$(mktemp -d); bash -c '{RSS_WRAPPER}' _ x {cmd}"])).group(1))
        results[key] = {"label": label, "times": times, "rss_kb": rss}
    return results


def median(vals):
    s = sorted(vals)
    return s[len(s) // 2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", type=int, default=4000)
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="snortbench-") as tmp:
        pcap = os.path.join(tmp, "bench.pcap")
        packets, requests = build_repeated_pcap(args.repeat, pcap)
        print(f"pcap: {os.path.getsize(pcap)} bytes, {packets} packets, {requests} requests")
        results = {"repeat": args.repeat, "packets": packets, "requests": requests, "runs": args.runs}
        results.update(bench_snort(pcap, args.runs))
        results.update(bench_suricata(tmp, args.runs))
    order = ["snort_logged", "snort_nooutput", "suricata_default_logged", "suricata_default_nooutput",
             "suricata_single_logged", "suricata_single_nooutput"]
    lines = ["# Snort 2.9.15.1 vs Suricata 8.0.9 replay benchmark", "",
             f"Pcap: {results['packets']} packets, {results['requests']} HTTP requests "
             f"({args.repeat} copies of the 25-request CVE-2021-41773 capture, new client ports per copy, wrapping after 2560 copies). "
             f"{args.runs} runs per configuration; median shown.", "",
             "| Configuration | Wall s | CPU s | Alerts | Peak RSS MiB | Alert output MB |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for key in order:
        r = results[key]
        times = r["times"]
        alerts = times[0]["alerts"]
        lines.append(f"| {r['label']} | {median([t['wall'] for t in times]):.2f} | "
                     f"{median([t['cpu'] for t in times]):.2f} | {alerts if alerts is not None else 'n/a'} | "
                     f"{r['rss_kb'] / 1024:.1f} | {median([t['log_bytes'] for t in times]) / 1e6:.1f} |")
    lines.append("")
    for key in order:
        r = results[key]
        detail = "; ".join(f"wall {t['wall']:.2f} cpu {t['cpu']:.2f}" for t in r["times"])
        lines.append(f"- {r['label']}: {detail}")
    out = "\n".join(lines) + "\n"
    open(os.path.join(HERE, "results", "bench.md"), "w").write(out)
    json.dump(results, open(os.path.join(HERE, "results", "bench.json"), "w"), indent=1)
    print(out)


if __name__ == "__main__":
    main()
