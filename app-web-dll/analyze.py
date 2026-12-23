#!/usr/bin/env python3
"""Analyze the collected App_Web_* samples.

Reads results/samples/, results/requests.json and results/inspect.json
(regenerating inspect.json with the C# inspector), decompiles every App_Web
assembly with ilspycmd, and writes results/results.json plus
results/summary.txt.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT / "results" / "samples"
REQUESTS = ROOT / "results" / "requests.json"
INSPECT_JSON = ROOT / "results" / "inspect.json"
DECOMPILED = ROOT / "results" / "decompiled"
VARIANTS = ["batch", "nobatch", "debug", "pre"]


def run_inspector(dlls: list[Path]) -> list[dict]:
    proc = subprocess.run(
        ["dotnet", "run", "-c", "Release", "--project", "inspect", "--",
         *[str(p) for p in dlls]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    return json.loads(proc.stdout)


def find_ilspy() -> str | None:
    for candidate in (shutil.which("ilspycmd"),
                      str(Path.home() / ".dotnet" / "tools" / "ilspycmd")):
        if candidate and Path(candidate).exists():
            return candidate
    return None


def decompile(ilspy: str, dll: Path) -> dict:
    env = dict(os.environ, DOTNET_ROLL_FORWARD="Major")
    proc = subprocess.run([ilspy, str(dll)], capture_output=True, text=True,
                          env=env)
    if proc.returncode != 0:
        return {"file": dll.name, "error": proc.stderr.strip()[-400:]}
    text = proc.stdout
    out_dir = DECOMPILED / dll.parent.name
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / (dll.stem + ".cs")).write_text(text, encoding="utf-8")
    markers = sorted(set(re.findall(r"APPWEB_[A-Z0-9_]+", text)))
    secrets = [m for m in markers if m.startswith("APPWEB_SECRET_")]
    paths = sorted(set(re.findall(r'AppRelativeVirtualPath = "~/([^"]+)"', text)))
    return {
        "file": dll.name,
        "lines": len(text.splitlines()),
        "bytes": len(text.encode("utf-8")),
        "classes": len(re.findall(r"\bclass \w+", text)),
        "markers": markers,
        "secrets": secrets,
        "virtual_paths": paths,
    }


def parse_compiled(path: Path) -> dict:
    root = ET.parse(path).getroot()
    attrs = root.attrib
    deps = [el.attrib.get("name") for el in root.iter("filedep")]
    return {
        "file": path.name,
        "virtual_path": attrs.get("virtualPath"),
        "assembly": attrs.get("assembly"),
        "type": attrs.get("type"),
        "flags": attrs.get("flags"),
        "filedeps": deps,
    }


def main() -> int:
    requests = json.loads(REQUESTS.read_text())
    dlls = sorted(SAMPLES.glob("*/*.dll"))
    inspected = run_inspector(dlls)
    INSPECT_JSON.write_text(json.dumps(inspected, indent=1) + "\n")
    by_key = {(r["directory"], r["file"]): r for r in inspected}

    ilspy = find_ilspy()
    decomp = {}
    if ilspy:
        for dll in dlls:
            if dll.name.startswith("App_Web_"):
                decomp[dll.parent.name + "/" + dll.name] = decompile(ilspy, dll)

    results = {"variants": {}, "decompilation": decomp}
    for variant in VARIANTS:
        vdir = SAMPLES / variant
        mappings = [parse_compiled(p) for p in sorted(vdir.glob("*.compiled"))]
        assemblies = [by_key[(variant, p.name)]
                      for p in sorted(vdir.glob("*.dll"))]
        web_dlls = [p for p in vdir.glob("App_Web_*.dll")]
        code_dlls = [p for p in vdir.glob("App_Code*.dll")]
        pdbs = list(vdir.glob("*.pdb"))
        gen_cs = list(vdir.glob("*.cs"))
        per_assembly = {}
        for m in mappings:
            if m["assembly"] and m["assembly"].startswith("App_Web_"):
                per_assembly.setdefault(m["assembly"], []).append(
                    m["virtual_path"])
        multi = {a: sorted(v) for a, v in per_assembly.items() if len(v) > 1}
        req = requests["variants"][variant]
        cold = req["cold_ms"]
        warm = req["warm_default_ms"]
        other = [v for k, v in cold.items() if k != "Default.aspx"]
        results["variants"][variant] = {
            "config": req["config"],
            "app_web_dll_count": len(web_dlls),
            "app_web_total_bytes": sum(p.stat().st_size for p in web_dlls),
            "app_code_dll_count": len(code_dlls),
            "app_code_bytes": sum(p.stat().st_size for p in code_dlls),
            "pdb_count": len(pdbs),
            "pdb_total_bytes": sum(p.stat().st_size for p in pdbs),
            "generated_cs_count": len(gen_cs),
            "generated_cs_bytes": sum(p.stat().st_size for p in gen_cs),
            "mapping_count": len(mappings),
            "page_mapping_count": sum(1 for m in mappings if m["type"]),
            "multi_path_assemblies": multi,
            "compiled_mappings": mappings,
            "assemblies": assemblies,
            "requests": {
                "cold_ms": cold,
                "cold_other_pages_ms": round(sum(other), 2),
                "warm_default_ms": warm,
                "warm_median_ms": round(statistics.median(warm), 2),
            },
        }

    out = ROOT / "results" / "results.json"
    out.write_text(json.dumps(results, indent=2) + "\n")

    lines = []
    lines.append("variant  App_Web DLLs  App_Web bytes  App_Code DLLs  "
                 "PDBs  .cs  mapped  Default cold ms  other pages ms  warm median ms")
    for v in VARIANTS:
        r = results["variants"][v]
        q = r["requests"]
        lines.append(
            f"{v:7}  {r['app_web_dll_count']:12}  {r['app_web_total_bytes']:13}  "
            f"{r['app_code_dll_count']:13}  {r['pdb_count']:4}  "
            f"{r['generated_cs_count']:3}  {r['page_mapping_count']:6}  "
            f"{q['cold_ms']['Default.aspx']:14.2f}  "
            f"{q['cold_other_pages_ms']:14.2f}  {q['warm_median_ms']:14.2f}")
    lines.append("")
    for v in VARIANTS:
        r = results["variants"][v]
        lines.append(f"== {v}: {r['config']}")
        for a, paths in sorted(r["multi_path_assemblies"].items()):
            lines.append(f"  multi-page assembly {a}: {', '.join(paths)}")
        for m in r["compiled_mappings"]:
            if m["type"]:
                lines.append(f"  {m['virtual_path']} -> {m['assembly']} / {m['type']}")
        lines.append("")
    lines.append("== decompilation")
    for k, d in decomp.items():
        if "error" in d:
            lines.append(f"  {k}: ERROR {d['error']}")
        else:
            lines.append(f"  {k}: {d['lines']} lines, classes={d['classes']}, "
                         f"markers={','.join(d['markers'])}, paths={','.join(d['virtual_paths'])}")
    (ROOT / "results" / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:8]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
