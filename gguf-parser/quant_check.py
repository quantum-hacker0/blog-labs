#!/usr/bin/env python3
"""Dequantize Q4_0/Q8_0 tensors in a GGUF file and compare them with an f16 reference."""
import argparse
import math
import numpy as np
from ggufdump import parse


def read_bytes(path, tensor):
    with open(path, "rb") as f:
        f.seek(tensor["abs_offset"])
        return f.read(tensor["nbytes"])


def dequant(raw, type_name):
    if type_name == "Q8_0":
        b = raw.reshape(-1, 34)
        d = b[:, :2].copy().view("<f2").astype(np.float32).reshape(-1)
        q = b[:, 2:].copy().view(np.int8).astype(np.float32)
        return (q * d[:, None]).reshape(-1)
    if type_name == "Q4_0":
        b = raw.reshape(-1, 18)
        d = b[:, :2].copy().view("<f2").astype(np.float32).reshape(-1)
        qs = b[:, 2:]
        lo = (qs & 0x0F).astype(np.int8) - 8
        hi = (qs >> 4).astype(np.int8) - 8
        q = np.concatenate([lo, hi], axis=1).astype(np.float32)
        return (q * d[:, None]).reshape(-1)
    raise ValueError(f"unsupported type {type_name}")


def tensor_role(name):
    if name.startswith("blk."):
        return name.split(".", 2)[2]
    return name


def compare(quant_path, ref_path):
    qg, rg = parse(quant_path), parse(ref_path)
    refs = {t["name"]: t for t in rg["tensors"]}
    totals = {}
    roles = {}
    for t in qg["tensors"]:
        if t["type_name"] not in ("Q4_0", "Q8_0"):
            continue
        ref = np.frombuffer(read_bytes(ref_path, refs[t["name"]]), dtype="<f2").astype(np.float32)
        val = dequant(np.frombuffer(read_bytes(quant_path, t), dtype=np.uint8), t["type_name"])
        diff = ref - val
        n = ref.size
        role = tensor_role(t["name"])
        for bucket in (totals.setdefault(t["type_name"], [0, 0.0, 0.0, 0.0, 0.0, 0.0]),
                       roles.setdefault((t["type_name"], role), [0, 0.0, 0.0, 0.0, 0.0, 0.0])):
            bucket[0] += n
            bucket[1] += float(np.abs(diff).sum())
            bucket[2] += float((diff * diff).sum())
            bucket[3] += float((ref * ref).sum())
            bucket[4] += float((val * val).sum())
            bucket[5] += float((ref * val).sum())
    return totals, roles


def summarize(bucket):
    n, sae, ssq, sref2, sval2, sdot = bucket
    return {
        "n": n,
        "mae": sae / n,
        "rmse": math.sqrt(ssq / n),
        "rel_l2": math.sqrt(ssq / sref2),
        "cos": sdot / math.sqrt(sref2 * sval2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("quant")
    ap.add_argument("--ref", required=True, help="f16 reference GGUF with the same tensor names")
    ap.add_argument("--roles", action="store_true")
    args = ap.parse_args()
    totals, roles = compare(args.quant, args.ref)
    print(f"reference: {args.ref}")
    for name, bucket in sorted(totals.items()):
        s = summarize(bucket)
        print(f"{name:5s} n={s['n']} mae={s['mae']:.5f} rmse={s['rmse']:.5f} "
              f"rel_l2={s['rel_l2']:.5f} cos={s['cos']:.6f}")
    if args.roles:
        print("\nby tensor role:")
        for (tname, role), bucket in sorted(roles.items()):
            s = summarize(bucket)
            print(f"  {tname:5s} {role:20s} rel_l2={s['rel_l2']:.5f} cos={s['cos']:.6f}")


if __name__ == "__main__":
    main()
