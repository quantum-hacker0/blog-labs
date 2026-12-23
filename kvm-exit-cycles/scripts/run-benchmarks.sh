#!/usr/bin/env bash
# Rebuild the harness and guests, then capture the demo, loop stats, irqchip
# control, and (if available) perf cycle/instruction counts.
set -euo pipefail
cd "$(dirname "$0")/.."
make >/dev/null
mkdir -p results

./kvmlab guest.bin > results/demo.txt

for m in io mmio cpuid; do
  QUIET=1 taskset -c 2 ./kvmlab "loop_${m}_1m.bin" > "results/loop-${m}.txt"
done

set +e
IRQCHIP=1 PIT=1 timeout 2 stdbuf -oL ./kvmlab irqchip.bin > results/irqchip.txt 2>&1
echo "exit_code=$?" >> results/irqchip.txt
set -e

if command -v perf >/dev/null 2>&1; then
  for m in io mmio cpuid; do
    echo "=== $m ==="
    QUIET=1 taskset -c 2 perf stat -e cycles,instructions -x, -- "./kvmlab" "loop_${m}_1m.bin" 2>&1 \
      | grep -E 'cpu_core/(cycles|instructions)' || true
  done > results/perf-stat.txt
fi
