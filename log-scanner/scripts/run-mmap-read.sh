#!/usr/bin/env bash
# Benchmark read() vs mmap() for a sequential pass over a synthetic log.
# Set LOG=/path/to/access.log to reuse an existing 1 GiB log instead of generating one.
set -euo pipefail
cd "$(dirname "$0")/.."
make mmap_read genlog >/dev/null
mkdir -p results

LOG=${LOG:-access.log}
if [ ! -f "$LOG" ]; then
  ./genlog "$LOG" 1073741824
fi

OUT=results/mmap-read.txt
PERF=results/mmap-read-perf.txt
RUNS=${RUNS:-5}

warm() { cat "$LOG" > /dev/null; }

run_cfg() {
  local label=$1
  shift
  echo "== $label"
  taskset -c 2 ./mmap_read "$LOG" "$@" >/dev/null
  for _ in $(seq "$RUNS"); do
    taskset -c 2 ./mmap_read "$LOG" "$@"
  done
}

{
  echo "# mmap vs read sequential pass benchmark"
  echo "# kernel: $(uname -r)"
  echo "# host: $(lscpu | sed -n 's/^Model name:[[:space:]]*//p' | head -1), $(nproc) logical CPUs"
  echo "# log: $(basename "$LOG") ($(stat -c %s "$LOG") bytes)"
  echo "# runs: $RUNS timed runs after one warmup, pinned with taskset -c 2, page cache warm unless --drop"
  echo

  warm
  run_cfg "read buf=65536" --mode read --buf 65536
  run_cfg "read buf=1048576" --mode read --buf 1048576
  run_cfg "mmap lazy" --mode mmap
  run_cfg "mmap MAP_POPULATE" --mode mmap --populate
  run_cfg "mmap MADV_SEQUENTIAL" --mode mmap --madvise sequential
  run_cfg "mmap MADV_WILLNEED" --mode mmap --madvise willneed
  run_cfg "mmap MADV_POPULATE_READ" --mode mmap --madvise populate
  run_cfg "mmap MADV_HUGEPAGE" --mode mmap --madvise huge
  echo

  echo "## size sweep"
  for b in 67108864 268435456 1073741824; do
    run_cfg "size $b read buf=65536" --mode read --buf 65536 --bytes "$b"
    run_cfg "size $b mmap lazy" --mode mmap --bytes "$b"
  done
  echo

  echo "## cold page cache (POSIX_FADV_DONTNEED before each timed run)"
  for spec in "read buf=65536|--mode read --buf 65536" \
              "read buf=1048576|--mode read --buf 1048576" \
              "mmap lazy|--mode mmap" \
              "mmap MAP_POPULATE|--mode mmap --populate"; do
    label=${spec%%|*}
    args=${spec#*|}
    echo "== cold $label"
    for _ in $(seq "$RUNS"); do
      taskset -c 2 ./mmap_read "$LOG" $args --drop
    done
  done
  echo

  echo "## tmpfs (if /dev/shm has room for a 1 GiB copy)"
  if cp "$LOG" /dev/shm/mmap-read-access.log 2>/dev/null; then
    echo "== tmpfs mmap MADV_HUGEPAGE"
    taskset -c 2 ./mmap_read /dev/shm/mmap-read-access.log --mode mmap --madvise huge
    echo "== tmpfs mmap lazy"
    taskset -c 2 ./mmap_read /dev/shm/mmap-read-access.log --mode mmap
    rm -f /dev/shm/mmap-read-access.log
  else
    echo "tmpfs copy skipped"
  fi
} > "$OUT"

{
  echo "# perf stat totals include process startup; the minflt= field on the mode= line is the getrusage delta around the timed region"
  for cfg in "--mode read --buf 65536" "--mode mmap" "--mode mmap --populate"; do
    echo "== mmap_read $cfg"
    perf stat -r 3 -e page-faults,minor-faults,major-faults,cpu_core/cache-misses/,cpu_core/instructions/,cpu_core/cycles/ -- \
      taskset -c 2 ./mmap_read "$LOG" $cfg 2>&1
  done
} > "$PERF"

python3 - "$OUT" > results/mmap-read-summary.txt <<'PY'
import re, statistics, sys
rows = {}
order = []
cur = None
for line in open(sys.argv[1]):
    line = line.strip()
    if line.startswith('== '):
        cur = line[3:]
        order.append(cur)
        rows.setdefault(cur, [])
    elif line.startswith('mode='):
        d = dict(kv.split('=', 1) for kv in line.split())
        rows.setdefault(cur, []).append(d)
print("config | runs | median time s | median GiB/s | minflt")
print("--- | ---: | ---: | ---: | ---:")
for k in order:
    rs = rows.get(k, [])
    if not rs:
        continue
    print(f"{k} | {len(rs)} | {statistics.median(float(r['time'][:-1]) for r in rs):.4f} | "
          f"{statistics.median(float(r['throughput'][:-5]) for r in rs):.2f} | "
          f"{statistics.median(int(r['minflt']) for r in rs)}")
PY
