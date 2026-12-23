#!/usr/bin/env python3
"""Render results/results.json and results/dmesg.txt into results/summary.txt."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
data = json.loads((RES / "results.json").read_text())
lines = [
    f"kernel: {data['environment']['uname']}",
    f"cases: {len(data['cases'])}  fails: {data['fails']}",
    "",
    f"{'name':26} {'context':38} {'ret':>4} {'kind':>4} {'changed':>7} {'ok':>5}  note",
]
for c in data["cases"]:
    lines.append(
        f"{c['name']:26} {c['context'][:38]:38} {c['ret']:4} {c['kind']:4} "
        f"{c['changed']:7} {str(c['ok']):>5}  {c['note']}"
    )
ng = data["nongpl"]
lines += [
    "",
    f"non-GPL load: ret={ng['load_ret']} errno={ng['errno']} ({ng['errno_name']})",
    "non-GPL verifier tail:",
]
for ln in ng["log_tail"].splitlines()[-6:]:
    lines.append("  " + ln)
dmesg = RES / "dmesg.txt"
if dmesg.exists():
    lines += ["", "dmesg warning:"]
    lines += ["  " + ln for ln in dmesg.read_text().splitlines()[-3:]]
(RES / "summary.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines[:6]))
