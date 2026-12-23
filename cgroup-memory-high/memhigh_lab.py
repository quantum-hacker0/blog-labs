#!/usr/bin/env python3
"""Measure what a process sees when it crosses cgroup v2 memory.high.

Each run starts a transient systemd user scope with MemoryHigh set to the
limit under test, runs a small allocator inside it, and records:

  * per-chunk allocation latency for 4 MiB anonymous chunks,
  * memory.events, memory.stat, memory.peak, and memory.pressure counters,
  * the same run with memory.high=max as a control.

The probe runs in its own scope unit rather than a raw cgroup directory so
systemd-oomd can select the probe (not the caller's terminal scope) if the
user slice crosses its memory-pressure threshold. Each run also has a
timeout below oomd's default 20s pressure window.

Requires cgroup v2 and a systemd user session (`systemd-run --user`).

Usage:
    python3 memhigh_lab.py
    python3 memhigh_lab.py --chunk-mb 4 --total-mb 128 --reps 5
    python3 memhigh_lab.py --run-timeout 15
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import re
import signal
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

CGROUP_ROOT = Path("/sys/fs/cgroup")
PAGE_BYTES = 4096
STALL_MS = 5.0


def parse_size(text: str) -> int | None:
    text = text.strip()
    if text == "max":
        return None
    m = re.fullmatch(r"(\d+)([KMG]?)", text, re.I)
    if not m:
        raise ValueError(f"bad size: {text!r}")
    n = int(m.group(1))
    suffix = m.group(2).upper()
    mult = {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3}[suffix]
    return n * mult


def format_size(value: int | None) -> str:
    if value is None:
        return "max"
    for unit, div in (("G", 1024**3), ("M", 1024**2), ("K", 1024)):
        if value >= div and value % div == 0:
            return f"{value // div}{unit}"
    return str(value)


def current_cgroup() -> str:
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            return line[3:]
    raise RuntimeError("cgroup v2 entry not found in /proc/self/cgroup")


def cgroup_dir() -> Path:
    return CGROUP_ROOT / current_cgroup().lstrip("/")


def read_kv(path: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].isdigit():
            out[parts[0]] = int(parts[1])
    return out


def read_pressure(path: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    for line in path.read_text().splitlines():
        m = re.match(r"(some|full)\b.*\btotal=(\d+)", line)
        if m:
            out[f"pressure_{m.group(1)}_us"] = int(m.group(2))
    return out


def snapshot(cg: Path) -> dict:
    stat = read_kv(cg / "memory.stat")
    events = read_kv(cg / "memory.events")
    pressure = read_pressure(cg / "memory.pressure")
    keep_stat = {
        k: stat.get(k, 0)
        for k in (
            "anon",
            "file",
            "pgscan",
            "pgsteal",
            "pgscan_direct",
            "pgsteal_direct",
            "workingset_refault_anon",
            "workingset_refault_file",
        )
    }
    swap_peak = cg / "memory.swap.peak"
    swap_current = cg / "memory.swap.current"
    return {
        "memory_peak_bytes": int((cg / "memory.peak").read_text().strip()),
        "memory_current_bytes": int((cg / "memory.current").read_text().strip()),
        "memory_swap_peak_bytes": int(swap_peak.read_text().strip()) if swap_peak.exists() else 0,
        "memory_swap_current_bytes": int(swap_current.read_text().strip()) if swap_current.exists() else 0,
        "memory_high": (cg / "memory.high").read_text().strip(),
        "events": events,
        "stat": keep_stat,
        "pressure": pressure,
    }


def run_child(chunk_bytes: int, total_chunks: int) -> None:
    # Wait until systemd has placed this process in the probe scope.
    sys.stdin.readline()
    blocks = []
    latencies: list[float] = []
    t_all = time.perf_counter_ns()
    for _ in range(total_chunks):
        t0 = time.perf_counter_ns()
        buf = bytearray(chunk_bytes)
        for offset in range(0, chunk_bytes, PAGE_BYTES):
            buf[offset] = 1
        latencies.append((time.perf_counter_ns() - t0) / 1e6)
        blocks.append(buf)
    total_ms = (time.perf_counter_ns() - t_all) / 1e6
    snap = snapshot(cgroup_dir())
    print(
        json.dumps(
            {
                "chunks": total_chunks,
                "latencies_ms": latencies,
                "total_ms": total_ms,
                "snapshot": snap,
            }
        ),
        flush=True,
    )
    # Hold the pages until the parent has read the snapshot.
    sys.stdin.readline()
    _ = blocks


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def run_once(
    limit_text: str, chunk_mb: int, total_mb: int, label: str, timeout_s: float
) -> dict:
    limit_bytes = parse_size(limit_text)
    unit = f"memhigh-lab-{os.getpid()}-{label}"
    cmd = [
        "systemd-run",
        "--user",
        "--scope",
        "--quiet",
        "--unit",
        unit,
        "-p",
        "MemoryAccounting=yes",
    ]
    if limit_bytes is not None:
        cmd += ["-p", f"MemoryHigh={limit_bytes}"]
    cmd += [
        "--",
        sys.executable,
        str(Path(__file__).resolve()),
        "--child",
        "--chunk-mb",
        str(chunk_mb),
        "--total-mb",
        str(total_mb),
    ]
    child = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        start_new_session=True,
    )
    timed_out = False

    def kill_scope() -> None:
        nonlocal timed_out
        timed_out = True
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    timer: threading.Timer | None = None
    try:
        assert child.stdin and child.stdout
        child.stdin.write("go\n")
        child.stdin.flush()
        timer = threading.Timer(timeout_s, kill_scope)
        timer.start()
        line = child.stdout.readline()
        timer.cancel()
        if not line:
            err = child.stderr.read() if child.stderr else ""
            rc = child.wait(timeout=5)
            if timed_out:
                raise RuntimeError(
                    f"allocator timed out after {timeout_s:.1f}s (scope {unit})"
                )
            raise RuntimeError(f"allocator produced no output (rc={rc}): {err}")
        result = json.loads(line)
        snap = result.pop("snapshot")
        child.stdin.write("done\n")
        child.stdin.flush()
        child.wait(timeout=10)
        if child.returncode != 0:
            err = child.stderr.read() if child.stderr else ""
            raise RuntimeError(f"allocator failed rc={child.returncode}: {err}")
    finally:
        if timer is not None:
            timer.cancel()
        if child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait(timeout=5)
        subprocess.run(
            ["systemctl", "--user", "stop", f"{unit}.scope"],
            capture_output=True,
            text=True,
        )

    lat = result["latencies_ms"]
    out = {
        "limit": limit_text,
        "limit_bytes": limit_bytes,
        "chunks": result["chunks"],
        "chunk_mb": chunk_mb,
        "total_mb": total_mb,
        "total_ms": round(result["total_ms"], 3),
        "chunk_median_ms": round(statistics.median(lat), 3),
        "chunk_p95_ms": round(p95(lat), 3),
        "chunk_max_ms": round(max(lat), 3),
        "stalls_over_5ms": sum(1 for v in lat if v > STALL_MS),
        "latencies_ms": [round(v, 3) for v in lat],
        **snap,
    }
    return out


def median_field(runs: list[dict], key: str) -> float | int:
    values = [r[key] for r in runs]
    if all(isinstance(v, int) for v in values):
        return int(statistics.median(values))
    return round(statistics.median(values), 3)


def summarize(limit: str, runs: list[dict]) -> dict:
    out = {
        "limit": limit,
        "runs": len(runs),
        "total_ms": median_field(runs, "total_ms"),
        "chunk_median_ms": median_field(runs, "chunk_median_ms"),
        "chunk_p95_ms": median_field(runs, "chunk_p95_ms"),
        "chunk_max_ms": max(r["chunk_max_ms"] for r in runs),
        "stalls_over_5ms": median_field(runs, "stalls_over_5ms"),
        "memory_peak_bytes": median_field(runs, "memory_peak_bytes"),
        "memory_current_bytes": median_field(runs, "memory_current_bytes"),
        "memory_swap_peak_bytes": median_field(runs, "memory_swap_peak_bytes"),
        "events_high": median_field(
            [{"v": r["events"].get("high", 0)} for r in runs], "v"
        ),
        "events_max": median_field(
            [{"v": r["events"].get("max", 0)} for r in runs], "v"
        ),
        "events_oom_kill": median_field(
            [{"v": r["events"].get("oom_kill", 0)} for r in runs], "v"
        ),
        "pressure_some_us": median_field(
            [{"v": r["pressure"].get("pressure_some_us", 0)} for r in runs], "v"
        ),
        "pressure_full_us": median_field(
            [{"v": r["pressure"].get("pressure_full_us", 0)} for r in runs], "v"
        ),
    }
    for key in (
        "anon",
        "pgscan",
        "pgsteal",
        "pgscan_direct",
        "pgsteal_direct",
        "workingset_refault_anon",
        "workingset_refault_file",
    ):
        out[key] = median_field(
            [{"v": r["stat"].get(key, 0)} for r in runs], "v"
        )
    return out


def environment(args: argparse.Namespace) -> dict:
    meminfo = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meminfo[k] = v.strip()
    cpu = ""
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name"):
            cpu = line.split(":", 1)[1].strip()
            break
    return {
        "python": platform.python_version(),
        "kernel": platform.release(),
        "platform": platform.platform(),
        "cpu": cpu,
        "mem_total_kb": int(meminfo.get("MemTotal", "0").split()[0]),
        "swap_total_kb": int(meminfo.get("SwapTotal", "0").split()[0]),
        "swap_free_kb_before": int(meminfo.get("SwapFree", "0").split()[0]),
        "cgroup_mount": str(CGROUP_ROOT),
        "cgroup_self": current_cgroup(),
        "cgroup_backend": "systemd-run --user --scope",
        "chunk_mb": args.chunk_mb,
        "total_mb": args.total_mb,
        "reps": args.reps,
        "run_timeout_s": args.run_timeout,
        "stall_threshold_ms": STALL_MS,
        "page_bytes": PAGE_BYTES,
    }


def print_summary(data: dict) -> None:
    print("environment: " + json.dumps(data["environment"]))
    print()
    print(
        f"== memory.high sweep ({data['environment']['chunk_mb']} MiB chunks, "
        f"{data['environment']['total_mb']} MiB total, "
        f"{data['environment']['reps']} runs each) =="
    )
    print(
        "limit  total_ms  med_ms  p95_ms  max_ms  >5ms  high  pgscan  pgsteal  "
        "psi_some_us  peak_mb  swap_peak_mb"
    )
    for row in data["summary"]:
        print(
            f"{row['limit']:<5}  {row['total_ms']:>8.1f}  {row['chunk_median_ms']:>6.2f}  "
            f"{row['chunk_p95_ms']:>6.2f}  {row['chunk_max_ms']:>6.2f}  "
            f"{row['stalls_over_5ms']:>4}  {row['events_high']:>4}  "
            f"{row['pgscan']:>6}  {row['pgsteal']:>7}  "
            f"{row['pressure_some_us']:>11}  "
            f"{row['memory_peak_bytes'] / 1024 / 1024:>7.2f}  "
            f"{row['memory_swap_peak_bytes'] / 1024 / 1024:>12.2f}"
        )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--chunk-mb", type=int, default=4)
    ap.add_argument("--total-mb", type=int, default=128)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--limits", default="32M,64M,96M,128M,max")
    ap.add_argument("--run-timeout", type=float, default=15.0)
    ap.add_argument("--out", default="results/results.json")
    ap.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    if args.child:
        chunk_bytes = args.chunk_mb * 1024 * 1024
        run_child(chunk_bytes, args.total_mb // args.chunk_mb)
        return 0

    if args.total_mb % args.chunk_mb:
        raise SystemExit("--total-mb must be a multiple of --chunk-mb")
    if not args.run_timeout > 0:
        raise SystemExit("--run-timeout must be positive")

    limits = [x.strip() for x in args.limits.split(",") if x.strip()]
    per_limit: dict[str, list[dict]] = {limit: [] for limit in limits}
    run_no = 0
    for rep in range(args.reps):
        for limit in limits:
            run_no += 1
            label = f"{run_no}"
            try:
                result = run_once(
                    limit, args.chunk_mb, args.total_mb, label, args.run_timeout
                )
            except RuntimeError as exc:
                raise SystemExit(f"run {run_no} ({limit}) failed: {exc}")
            per_limit[limit].append(result)
            # Let user-slice pressure decay between runs so oomd's 20s window
            # does not accumulate across back-to-back probes.
            time.sleep(1.0)

    env = environment(args)
    meminfo_after = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meminfo_after[k] = v.strip()
    env["swap_free_kb_after"] = int(meminfo_after.get("SwapFree", "0").split()[0])

    data = {
        "environment": env,
        "limits": per_limit,
        "summary": [summarize(limit, per_limit[limit]) for limit in limits],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2) + "\n")
    print_summary(data)
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
