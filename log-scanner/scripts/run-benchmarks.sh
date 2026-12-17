#!/usr/bin/env bash
# Build the scanner and log generator, then run the benchmark ladder from the post.
# Set LOG=/path/to/access.log to reuse an existing 1 GiB log instead of generating one.
set -euo pipefail
cd "$(dirname "$0")/.."
make >/dev/null
mkdir -p results

LOG=${LOG:-access.log}
if [ ! -f "$LOG" ]; then
  ./genlog "$LOG" 1073741824
fi

{
  echo "# kernel: $(uname -r)"
  echo "# log: $LOG ($(stat -c %s "$LOG") bytes)"
  echo "# patterns: $(wc -l < patterns.txt)"
  echo
  echo "== read + naive"
  taskset -c 2 ./scan "$LOG" patterns.txt --mode read --algo naive
  echo "== mmap + naive"
  taskset -c 2 ./scan "$LOG" patterns.txt --mode mmap --algo naive
  echo "== mmap + dispatch"
  taskset -c 2 ./scan "$LOG" patterns.txt --mode mmap --algo dispatch
  echo "== read + dispatch"
  taskset -c 2 ./scan "$LOG" patterns.txt --mode read --algo dispatch
  echo "== mmap + avx2"
  taskset -c 2 ./scan "$LOG" patterns.txt --mode mmap --algo avx2
  echo "== read + avx2"
  taskset -c 2 ./scan "$LOG" patterns.txt --mode read --algo avx2
  echo "== mmap + avx2b"
  taskset -c 2 ./scan "$LOG" patterns.txt --mode mmap --algo avx2b
  echo "== read + avx2b"
  taskset -c 2 ./scan "$LOG" patterns.txt --mode read --algo avx2b
  echo "== mmap + avx2b + MAP_POPULATE"
  taskset -c 2 ./scan "$LOG" patterns.txt --mode mmap --algo avx2b --populate
  echo "== mmap + avx2b + threads 2/4/8/12"
  for t in 2 4 8 12; do
    ./scan "$LOG" patterns.txt --mode mmap --algo avx2b --threads "$t"
  done
  echo "== mmap + avx2b + drop (cold cache)"
  taskset -c 2 ./scan "$LOG" patterns.txt --mode mmap --algo avx2b --drop
  echo "== mmap + avx2 + 1 pattern"
  taskset -c 2 ./scan "$LOG" pat1.txt --mode mmap --algo avx2
  echo "== GNU grep, 8 patterns"
  grep -F -c -f patterns.txt "$LOG"
} > results/benchmarks.txt
