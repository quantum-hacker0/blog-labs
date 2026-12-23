#!/usr/bin/env python3
"""Summarize results/mmap-read.txt and fail if checksums differ for a file size."""
import statistics
import sys

path = sys.argv[1]
rows = {}
order = []
cur = None
checksums = {}
for line in open(path):
    line = line.strip()
    if line.startswith('== '):
        cur = line[3:]
        order.append(cur)
        rows.setdefault(cur, [])
    elif line.startswith('mode='):
        d = dict(kv.split('=', 1) for kv in line.split())
        rows.setdefault(cur, []).append(d)
        checksums.setdefault(d['bytes'], set()).add(d['checksum'])

bad = {size: sorted(vals) for size, vals in checksums.items() if len(vals) != 1}
if bad:
    print(f"checksum mismatch: {bad}", file=sys.stderr)
    sys.exit(1)

print("config | runs | median time s | median GiB/s | minflt")
print("--- | ---: | ---: | ---: | ---:")
for k in order:
    rs = rows.get(k, [])
    if not rs:
        continue
    print(f"{k} | {len(rs)} | {statistics.median(float(r['time'][:-1]) for r in rs):.4f} | "
          f"{statistics.median(float(r['throughput'][:-5]) for r in rs):.2f} | "
          f"{statistics.median(int(r['minflt']) for r in rs)}")
print()
print(f"checksums: match across modes for {len(checksums)} file sizes")
