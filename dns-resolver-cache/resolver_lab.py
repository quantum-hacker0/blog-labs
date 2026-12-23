#!/usr/bin/env python3
"""Measure a local caching resolver: cache hits, misses, TTL expiry, and upstream queries.

The harness starts a tiny authoritative DNS server in a thread and runs
dnsmasq as a local caching resolver in front of it:

    client -> dnsmasq (127.0.0.1:5300) -> upstream (127.0.0.1:5301)

The upstream server assigns TTLs from the query name (`ttl5.lab.test` has a
5 second TTL, `nx.lab.test` is NXDOMAIN with an SOA minimum of 2 seconds) and
counts every query it receives. The client measures latency in microseconds
with perf_counter_ns() and records the returned TTL and upstream query count
over time.

Usage:
    python3 resolver_lab.py
    python3 resolver_lab.py --hits 2000 --misses 200 --out results/results.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import re
import shutil
import socketserver
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import dns.flags
import dns.message
import dns.query
import dns.rcode
import dns.rdatatype
import dns.rrset

UPSTREAM_IP = "192.0.2.1"
TTL_POLL_SECONDS = 0.2
TTL_GRACE_SECONDS = 2.0


def normalize_name(name: Any) -> str:
    return str(name).lower().rstrip(".")


class UpstreamState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.counts: dict[str, int] = {}
        self.total = 0
        self.events: list[dict[str, Any]] = []

    def record(self, name: str) -> None:
        with self.lock:
            self.counts[name] = self.counts.get(name, 0) + 1
            self.total += 1
            self.events.append({"t": time.monotonic(), "name": name})

    def count(self, name: str) -> int:
        with self.lock:
            return self.counts.get(normalize_name(name), 0)

    def reset(self) -> None:
        with self.lock:
            self.counts.clear()
            self.total = 0
            self.events.clear()


class UpstreamHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        data, sock = self.request
        try:
            query = dns.message.from_wire(data)
        except Exception:
            return
        if not query.question:
            return
        question = query.question[0]
        name = normalize_name(question.name)
        self.server.state.record(name)  # type: ignore[attr-defined]
        response = dns.message.make_response(query)
        response.flags |= dns.flags.AA

        if question.rdtype == dns.rdatatype.A:
            if name.startswith("nx"):
                response.set_rcode(dns.rcode.NXDOMAIN)
                soa = dns.rrset.from_text(
                    "lab.test.",
                    60,
                    "IN",
                    "SOA",
                    "ns.lab.test. hostmaster.lab.test. 1 60 60 60 2",
                )
                response.authority.append(soa)
            else:
                m = re.match(r"^ttl(\d+)\.", name)
                ttl = int(m.group(1)) if m else 60
                response.answer.append(
                    dns.rrset.from_text(question.name, ttl, "IN", "A", UPSTREAM_IP)
                )
        sock.sendto(response.to_wire(), self.client_address)


class UpstreamServer(socketserver.ThreadingUDPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address: tuple[str, int]) -> None:
        super().__init__(address, UpstreamHandler)
        self.state = UpstreamState()


def query(name: str, port: int, timeout: float = 2.0) -> dict[str, Any]:
    message = dns.message.make_query(name, "A")
    t0 = time.perf_counter_ns()
    response = dns.query.udp(message, "127.0.0.1", port=port, timeout=timeout)
    elapsed_us = (time.perf_counter_ns() - t0) / 1000.0
    ttl = None
    addresses: list[str] = []
    for rrset in response.answer:
        if rrset.rdtype == dns.rdatatype.A:
            ttl = rrset.ttl
            addresses.extend(rr.address for rr in rrset)
    return {
        "latency_us": elapsed_us,
        "rcode": dns.rcode.to_text(response.rcode()),
        "ttl": ttl,
        "addresses": addresses,
    }


def summarize(values: list[float]) -> dict[str, Any]:
    ordered = sorted(values)
    n = len(ordered)

    def percentile(p: float) -> float:
        return ordered[max(0, min(n - 1, math.ceil(p * n) - 1))]

    return {
        "n": n,
        "min_us": round(ordered[0], 2),
        "median_us": round(statistics.median(ordered), 2),
        "mean_us": round(statistics.mean(ordered), 2),
        "p95_us": round(percentile(0.95), 2),
        "p99_us": round(percentile(0.99), 2),
        "max_us": round(ordered[-1], 2),
    }


def run_hit_miss(
    resolver_port: int, upstream_port: int, upstream: UpstreamState, hits: int, misses: int
) -> dict[str, Any]:
    upstream.reset()
    hit_name = "hit.lab.test"
    warm = query(hit_name, resolver_port)
    if warm["rcode"] != "NOERROR" or not warm["addresses"]:
        raise RuntimeError(f"warmup query failed: {warm}")

    hit_latencies: list[float] = []
    for _ in range(hits):
        result = query(hit_name, resolver_port)
        if result["rcode"] != "NOERROR" or not result["addresses"]:
            raise RuntimeError(f"hit query failed: {result}")
        hit_latencies.append(result["latency_us"])
    hit_upstream = upstream.count(hit_name)

    miss_latencies: list[float] = []
    direct_latencies: list[float] = []
    for i in range(misses):
        miss_name = f"miss{i}.lab.test"
        result = query(miss_name, resolver_port)
        if result["rcode"] != "NOERROR" or not result["addresses"]:
            raise RuntimeError(f"miss query failed: {result}")
        miss_latencies.append(result["latency_us"])

        direct_name = f"direct{i}.lab.test"
        result = query(direct_name, upstream_port)
        if result["rcode"] != "NOERROR" or not result["addresses"]:
            raise RuntimeError(f"direct query failed: {result}")
        direct_latencies.append(result["latency_us"])
    miss_upstream = sum(upstream.count(f"miss{i}.lab.test") for i in range(misses))
    direct_upstream = sum(upstream.count(f"direct{i}.lab.test") for i in range(misses))

    return {
        "hit_name": hit_name,
        "hits": summarize(hit_latencies),
        "hits_steady_after_10": summarize(hit_latencies[10:]),
        "first_10_mean_us": round(statistics.mean(hit_latencies[:10]), 2),
        "warmup_miss": {
            "latency_us": round(warm["latency_us"], 2),
            "ttl": warm["ttl"],
            "rcode": warm["rcode"],
        },
        "hit_upstream_queries": hit_upstream,
        "misses": summarize(miss_latencies),
        "miss_upstream_queries": miss_upstream,
        "direct_upstream": summarize(direct_latencies),
        "direct_upstream_queries": direct_upstream,
        "raw": {
            "hit_latencies_us": [round(v, 3) for v in hit_latencies],
            "miss_latencies_us": [round(v, 3) for v in miss_latencies],
            "direct_latencies_us": [round(v, 3) for v in direct_latencies],
        },
    }


def run_spaced_hits(
    resolver_port: int, upstream: UpstreamState, count: int, interval_s: float
) -> dict[str, Any]:
    upstream.reset()
    name = "spaced.lab.test"
    warm = query(name, resolver_port)
    if warm["rcode"] != "NOERROR" or not warm["addresses"]:
        raise RuntimeError(f"spaced warmup query failed: {warm}")
    latencies: list[float] = []
    for _ in range(count):
        time.sleep(interval_s)
        result = query(name, resolver_port)
        if result["rcode"] != "NOERROR" or not result["addresses"]:
            raise RuntimeError(f"spaced hit query failed: {result}")
        latencies.append(result["latency_us"])
    return {
        "name": name,
        "interval_s": interval_s,
        "hits": summarize(latencies),
        "upstream_queries": upstream.count(name),
        "raw": {"latencies_us": [round(v, 3) for v in latencies]},
    }


def run_ttl(
    resolver_port: int, upstream: UpstreamState, ttl: int
) -> dict[str, Any]:
    upstream.reset()
    name = f"ttl{ttl}.lab.test"
    t0 = time.monotonic()
    timeline: list[dict[str, Any]] = []
    while True:
        elapsed = time.monotonic() - t0
        result = query(name, resolver_port)
        timeline.append(
            {
                "t_ms": round(elapsed * 1000, 1),
                "latency_us": round(result["latency_us"], 2),
                "ttl": result["ttl"],
                "rcode": result["rcode"],
                "upstream_count": upstream.count(name),
            }
        )
        if elapsed >= ttl + TTL_GRACE_SECONDS:
            break
        time.sleep(TTL_POLL_SECONDS)

    first_requery = next((e["t_ms"] for e in timeline if e["upstream_count"] > 1), None)
    cached_hits = [
        e["latency_us"]
        for i, e in enumerate(timeline)
        if i > 0 and e["upstream_count"] == timeline[i - 1]["upstream_count"]
    ]
    upstream_queries = [
        e["latency_us"]
        for i, e in enumerate(timeline)
        if i == 0 or e["upstream_count"] > timeline[i - 1]["upstream_count"]
    ]
    return {
        "name": name,
        "configured_ttl_s": ttl,
        "observed_first_requery_ms": first_requery,
        "early_expiry_ms": (
            round(ttl * 1000 - first_requery, 1) if first_requery is not None else None
        ),
        "upstream_queries": upstream.count(name),
        "client_queries": len(timeline),
        "cached_hits": summarize(cached_hits) if cached_hits else None,
        "miss_or_requery_latencies": summarize(upstream_queries),
        "ttl_values_seen": sorted({e["ttl"] for e in timeline if e["ttl"] is not None}),
        "timeline": timeline,
    }


def run_ttl_alignment(
    resolver_port: int, upstream: UpstreamState, ttl: int, trials: int
) -> dict[str, Any]:
    """Measure the first upstream re-query after a cached TTL entry expires."""
    upstream.reset()
    results = []
    for i in range(trials):
        name = f"ttl{ttl}.align{i}.lab.test"
        t0 = time.monotonic()
        result = query(name, resolver_port)
        if result["rcode"] != "NOERROR" or not result["addresses"]:
            raise RuntimeError(f"alignment query failed: {result}")
        first_requery_ms = None
        while time.monotonic() - t0 < ttl + TTL_GRACE_SECONDS:
            time.sleep(0.05)
            result = query(name, resolver_port)
            if upstream.count(name) > 1:
                first_requery_ms = round((time.monotonic() - t0) * 1000, 1)
                break
        results.append(
            {
                "name": name,
                "first_requery_ms": first_requery_ms,
                "early_ms": (
                    round(ttl * 1000 - first_requery_ms, 1)
                    if first_requery_ms is not None
                    else None
                ),
                "upstream_queries": upstream.count(name),
            }
        )
    return {"configured_ttl_s": ttl, "trials": results}


def run_negative(
    resolver_port: int, upstream: UpstreamState, soa_minimum: int = 2
) -> dict[str, Any]:
    upstream.reset()
    name = "nx.lab.test"
    t0 = time.monotonic()
    timeline: list[dict[str, Any]] = []
    while True:
        elapsed = time.monotonic() - t0
        result = query(name, resolver_port)
        timeline.append(
            {
                "t_ms": round(elapsed * 1000, 1),
                "latency_us": round(result["latency_us"], 2),
                "rcode": result["rcode"],
                "upstream_count": upstream.count(name),
            }
        )
        if elapsed >= soa_minimum + TTL_GRACE_SECONDS:
            break
        time.sleep(TTL_POLL_SECONDS)

    first_requery = next((e["t_ms"] for e in timeline if e["upstream_count"] > 1), None)
    cached_hits = [
        e["latency_us"]
        for i, e in enumerate(timeline)
        if i > 0 and e["upstream_count"] == timeline[i - 1]["upstream_count"]
    ]
    upstream_queries = [
        e["latency_us"]
        for i, e in enumerate(timeline)
        if i == 0 or e["upstream_count"] > timeline[i - 1]["upstream_count"]
    ]
    return {
        "name": name,
        "soa_minimum_s": soa_minimum,
        "observed_first_requery_ms": first_requery,
        "early_expiry_ms": (
            round(soa_minimum * 1000 - first_requery, 1)
            if first_requery is not None
            else None
        ),
        "upstream_queries": upstream.count(name),
        "client_queries": len(timeline),
        "nxdomain_responses": sum(1 for e in timeline if e["rcode"] == "NXDOMAIN"),
        "cached_hits": summarize(cached_hits) if cached_hits else None,
        "miss_or_requery_latencies": summarize(upstream_queries),
        "timeline": timeline,
    }


def environment(args: argparse.Namespace) -> dict[str, Any]:
    meminfo = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meminfo[key] = value.strip()
    cpu = ""
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name"):
            cpu = line.split(":", 1)[1].strip()
            break
    version = subprocess.run(
        ["dnsmasq", "--version"], capture_output=True, text=True, check=False
    ).stdout.splitlines()
    return {
        "python": platform.python_version(),
        "dnspython": dns.__version__,
        "kernel": platform.release(),
        "platform": platform.platform(),
        "cpu": cpu,
        "mem_total_kb": int(meminfo.get("MemTotal", "0").split()[0]),
        "dnsmasq_version": version[0].strip() if version else "",
        "dnsmasq_compile_options": version[1].strip() if len(version) > 1 else "",
        "resolver": "dnsmasq",
        "resolver_port": args.resolver_port,
        "upstream_port": args.upstream_port,
        "cache_size": args.cache_size,
        "hits": args.hits,
        "misses": args.misses,
        "ttl_poll_seconds": TTL_POLL_SECONDS,
    }


def print_summary(data: dict[str, Any]) -> None:
    env = data["environment"]
    hm = data["scenarios"]["hit_miss"]
    print("environment: " + json.dumps(env))
    print()
    print("== cache hit vs miss vs direct upstream (microseconds) ==")
    print("path                 n     min    median    mean     p95     p99     max")
    for label, key in (("dnsmasq cache hit", "hits"), ("dnsmasq miss", "misses"), ("direct upstream", "direct_upstream")):
        s = hm[key]
        print(
            f"{label:<20} {s['n']:>5}  {s['min_us']:>6.1f}  {s['median_us']:>8.1f}  "
            f"{s['mean_us']:>6.1f}  {s['p95_us']:>6.1f}  {s['p99_us']:>6.1f}  {s['max_us']:>7.1f}"
        )
    print(
        f"upstream queries: hit name {hm['hit_upstream_queries']} for {hm['hits']['n']} client hits; "
        f"miss names {hm['miss_upstream_queries']} for {hm['misses']['n']} misses"
    )
    print()
    spaced = data["scenarios"]["spaced_hits"]
    print()
    print(
        f"== spaced cache hits ({spaced['interval_s']}s between queries) ==\n"
        f"n={spaced['hits']['n']} median_us={spaced['hits']['median_us']} "
        f"p95_us={spaced['hits']['p95_us']} upstream_queries={spaced['upstream_queries']}"
    )
    print()
    print("== TTL expiry ==")
    print("ttl_s  client_q  upstream_q  first_requery_ms  early_ms  cached_hit_median_us")
    for row in data["scenarios"]["ttl_expiry"]:
        cached = row["cached_hits"]["median_us"] if row["cached_hits"] else None
        print(
            f"{row['configured_ttl_s']:>5}  {row['client_queries']:>8}  {row['upstream_queries']:>10}  "
            f"{str(row['observed_first_requery_ms']):>16}  {str(row['early_expiry_ms']):>8}  {str(cached):>20}"
        )
    align = data["scenarios"]["ttl_alignment"]
    print()
    print(f"== TTL=1 expiry alignment ({len(align['trials'])} trials, 50ms poll) ==")
    for trial in align["trials"]:
        print(
            f"first_requery_ms={trial['first_requery_ms']} early_ms={trial['early_ms']} "
            f"upstream_queries={trial['upstream_queries']}"
        )
    neg = data["scenarios"]["negative"]
    print()
    print("== negative caching (NXDOMAIN, SOA minimum 2s) ==")
    cached = neg["cached_hits"]["median_us"] if neg["cached_hits"] else None
    print(
        f"client_queries={neg['client_queries']} upstream_queries={neg['upstream_queries']} "
        f"first_requery_ms={neg['observed_first_requery_ms']} early_ms={neg['early_expiry_ms']} "
        f"nxdomain_responses={neg['nxdomain_responses']} cached_hit_median_us={cached}"
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--resolver-port", type=int, default=5300)
    ap.add_argument("--upstream-port", type=int, default=5301)
    ap.add_argument("--cache-size", type=int, default=1000)
    ap.add_argument("--hits", type=int, default=2000)
    ap.add_argument("--misses", type=int, default=200)
    ap.add_argument("--spaced-hits", type=int, default=50)
    ap.add_argument("--out", default="results/results.json")
    args = ap.parse_args(argv)

    upstream_server = UpstreamServer(("127.0.0.1", args.upstream_port))
    upstream_thread = threading.Thread(target=upstream_server.serve_forever, daemon=True)
    upstream_thread.start()

    pid_file = f"/tmp/dns-resolver-lab-{os.getpid()}.pid"
    dnsmasq_cmd = [
        "dnsmasq",
        "--no-daemon",
        "--conf-file=/dev/null",
        f"--port={args.resolver_port}",
        "--listen-address=127.0.0.1",
        "--bind-interfaces",
        "--no-resolv",
        "--no-hosts",
        f"--server=127.0.0.1#{args.upstream_port}",
        f"--cache-size={args.cache_size}",
        f"--pid-file={pid_file}",
        f"--user={os.environ.get('USER', 'nobody')}",
    ]
    dnsmasq = subprocess.Popen(
        dnsmasq_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    try:
        deadline = time.monotonic() + 5.0
        while True:
            if dnsmasq.poll() is not None:
                err = dnsmasq.stderr.read() if dnsmasq.stderr else ""
                raise RuntimeError(f"dnsmasq exited rc={dnsmasq.returncode}: {err}")
            try:
                query("ready.lab.test", args.resolver_port, timeout=0.2)
                break
            except Exception:
                if time.monotonic() > deadline:
                    raise RuntimeError("dnsmasq did not start listening in 5s")
                time.sleep(0.05)

        upstream_server.state.reset()
        hit_miss = run_hit_miss(
            args.resolver_port,
            args.upstream_port,
            upstream_server.state,
            args.hits,
            args.misses,
        )
        ttl_rows = [
            run_ttl(args.resolver_port, upstream_server.state, ttl) for ttl in (1, 2, 5)
        ]
        negative = run_negative(args.resolver_port, upstream_server.state, soa_minimum=2)
        spaced = run_spaced_hits(
            args.resolver_port, upstream_server.state, count=args.spaced_hits, interval_s=0.2
        )
        ttl_alignment = run_ttl_alignment(
            args.resolver_port, upstream_server.state, ttl=1, trials=5
        )
        data = {
            "environment": environment(args),
            "scenarios": {
                "hit_miss": hit_miss,
                "spaced_hits": spaced,
                "ttl_expiry": ttl_rows,
                "ttl_alignment": ttl_alignment,
                "negative": negative,
            },
        }
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print_summary(data)
        print(f"\nwrote {out}")
        return 0
    finally:
        dnsmasq.terminate()
        try:
            dnsmasq.wait(timeout=5)
        except subprocess.TimeoutExpired:
            dnsmasq.kill()
            dnsmasq.wait(timeout=5)
        upstream_server.shutdown()
        upstream_server.server_close()
        try:
            os.unlink(pid_file)
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
