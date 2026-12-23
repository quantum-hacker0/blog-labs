# cgroup-memory-high

Allocation latency and reclaim counters for a process that crosses cgroup v2
`memory.high`. Companion to
[the cgroup memory.high post](https://ahmedmemon.io/posts/cgroup-memory-high-reclaim-latency/).

`memhigh_lab.py` starts a transient systemd user scope for each run, sets
`MemoryHigh` to the limit under test, and runs a Python allocator inside it.
The allocator creates 128 MiB of anonymous memory in 4 MiB `bytearray` chunks,
touching every 4 KiB page, and records:

- per-chunk allocation latency from `perf_counter_ns()`,
- `memory.peak`, `memory.current`, `memory.swap.peak`, `memory.high`,
- `memory.events` (`high`, `max`, `oom_kill`),
- `memory.stat` (`anon`, `pgscan`, `pgsteal`, direct reclaim counters),
- `memory.pressure` (`some` and `full` totals).

The `max` limit is the control: no `MemoryHigh` property is set on the scope.

## Run

```bash
python3 memhigh_lab.py
```

Writes `results/results.json` and prints the table captured in
`results/summary.txt`. Options:

```bash
python3 memhigh_lab.py --chunk-mb 4 --total-mb 128 --reps 5
python3 memhigh_lab.py --limits 32M,64M,96M,128M,max --run-timeout 15
```

Requirements: Linux with cgroup v2, a systemd user session (`systemd-run
--user` works), and Python 3.10 or newer. No root is needed.

## Why one transient scope per run

A plain `mkdir` cgroup is not a systemd unit. If `memory.high` reclaim stalls
long enough to push the user slice's memory pressure above systemd-oomd's 50%
threshold for 20 seconds, oomd picks a leaf systemd unit under
`user@1000.service` as the kill target. The raw probe cgroup is not a
candidate, so oomd kills a terminal scope instead.

Each probe therefore runs as its own transient scope, with a 15 second per-run
timeout (below oomd's 20 second window) and a 1 second pause between runs. If a
run does stall, the probe scope is the unit with the reclaim activity and is
the candidate oomd can kill without touching the terminal.

## Environment used for `results/`

- 12th Gen Intel Core i5-1235U, 12 logical CPUs, 12 MiB L3
- 7.5 GiB RAM (7,848,792 kB), 2 GiB swap on `/swapfile`
  (485,676 kB free before and after the sweep)
- Linux 6.8.0-149-generic, glibc 2.35, systemd 249, cgroup v2
- Python 3.10.19
- 4 MiB chunks, 128 MiB total, 5 runs per limit, browser and other desktop
  applications running

## Results

Medians of 5 runs per limit (except `max_ms`, which is the maximum chunk
latency across all 5 runs):

| limit | total_ms | chunk med_ms | p95_ms | max_ms | chunks >5ms | events high | pgscan | pgsteal | psi_some_us | peak MiB | swap_peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32M | 140.4 | 4.51 | 8.64 | 13.68 | 10 | 235 | 48,158 | 27,218 | 65,623 | 32.25 | 105.91 |
| 64M | 111.3 | 4.25 | 5.67 | 9.31 | 6 | 181 | 22,951 | 19,001 | 41,091 | 64.25 | 73.82 |
| 96M | 79.8 | 1.43 | 5.05 | 8.52 | 3 | 126 | 16,640 | 10,854 | 17,808 | 96.25 | 42.14 |
| 128M | 55.9 | 1.39 | 4.43 | 7.75 | 1 | 31 | 4,672 | 2,600 | 19,105 | 128.25 | 10.04 |
| max | 44.7 | 1.37 | 1.77 | 2.24 | 0 | 0 | 0 | 0 | 0 | 136.64 | 0.00 |

`pgscan` equals `pgscan_direct` and `pgsteal` equals `pgsteal_direct` in every
run, so the reclaim here is direct reclaim in the allocating task. `some` and
`full` pressure totals are identical because the probe cgroup has one task.
`memory.peak` overshoots `memory.high` by about 256 KiB at each limit;
`memory.high` is a throttle threshold, not a hard cap. The `max` row peaks at
136.64 MiB because the 128 MiB allocation is charged alongside the Python
interpreter's own pages.

Per-run numbers, including `latencies_ms` for every 4 MiB chunk, are in
`results/results.json`.

## Files

- `memhigh_lab.py` - harness (parent orchestrator and `--child` allocator)
- `results/results.json` - all 25 runs with latencies and counters
- `results/summary.txt` - environment line, summary table, and command output
