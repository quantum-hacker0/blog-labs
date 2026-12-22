#!/usr/bin/env python3
"""Dequantize Q4_0/Q4_1/Q5_0/Q5_1/Q8_0/Q5_K/Q6_K tensors in a GGUF file and compare with an f16 reference."""
import argparse
import math
import numpy as np
from ggufdump import parse


def read_bytes(path, tensor):
    with open(path, "rb") as f:
        f.seek(tensor["abs_offset"])
        return f.read(tensor["nbytes"])


def dequant_q4_0(raw):
    b = raw.reshape(-1, 18)
    d = b[:, :2].copy().view("<f2").astype(np.float32).reshape(-1)
    qs = b[:, 2:]
    lo = (qs & 0x0F).astype(np.int8) - 8
    hi = (qs >> 4).astype(np.int8) - 8
    q = np.concatenate([lo, hi], axis=1).astype(np.float32)
    return (q * d[:, None]).reshape(-1)


def dequant_q4_1(raw):
    b = raw.reshape(-1, 20)
    d = b[:, 0:2].copy().view("<f2").astype(np.float32).reshape(-1)
    m = b[:, 2:4].copy().view("<f2").astype(np.float32).reshape(-1)
    qs = b[:, 4:20]
    lo = (qs & 0x0F).astype(np.float32)
    hi = (qs >> 4).astype(np.float32)
    q = np.concatenate([lo, hi], axis=1)
    return (q * d[:, None] + m[:, None]).reshape(-1)


def dequant_q5_0(raw):
    b = raw.reshape(-1, 22)
    d = b[:, 0:2].copy().view("<f2").astype(np.float32).reshape(-1)
    qh = b[:, 2:6].copy().view("<u4").reshape(-1)
    qs = b[:, 6:22]
    j = np.arange(16, dtype=np.uint32)
    hb_lo = (((qh[:, None] >> j) & 1).astype(np.uint8) << 4)
    hb_hi = (((qh[:, None] >> (j + 16)) & 1).astype(np.uint8) << 4)
    lo = ((qs & 0x0F) | hb_lo).astype(np.int16) - 16
    hi = ((qs >> 4) | hb_hi).astype(np.int16) - 16
    q = np.concatenate([lo, hi], axis=1).astype(np.float32)
    return (q * d[:, None]).reshape(-1)


def dequant_q5_1(raw):
    b = raw.reshape(-1, 24)
    d = b[:, 0:2].copy().view("<f2").astype(np.float32).reshape(-1)
    m = b[:, 2:4].copy().view("<f2").astype(np.float32).reshape(-1)
    qh = b[:, 4:8].copy().view("<u4").reshape(-1)
    qs = b[:, 8:24]
    j = np.arange(16, dtype=np.uint32)
    hb_lo = (((qh[:, None] >> j) & 1).astype(np.uint8) << 4)
    hb_hi = (((qh[:, None] >> (j + 16)) & 1).astype(np.uint8) << 4)
    lo = ((qs & 0x0F) | hb_lo).astype(np.float32)
    hi = ((qs >> 4) | hb_hi).astype(np.float32)
    q = np.concatenate([lo, hi], axis=1)
    return (q * d[:, None] + m[:, None]).reshape(-1)


def dequant_q8_0(raw):
    b = raw.reshape(-1, 34)
    d = b[:, :2].copy().view("<f2").astype(np.float32).reshape(-1)
    q = b[:, 2:].copy().view(np.int8).astype(np.float32)
    return (q * d[:, None]).reshape(-1)


def _scale_min_k4(scales, j):
    if j < 4:
        sc = scales[:, j] & 63
        mn = scales[:, j + 4] & 63
    else:
        sc = (scales[:, j + 4] & 0x0F) | ((scales[:, j - 4] >> 6) << 4)
        mn = (scales[:, j + 4] >> 4) | ((scales[:, j] >> 6) << 4)
    return sc.astype(np.float32), mn.astype(np.float32)


def dequant_q5_k(raw):
    b = raw.reshape(-1, 176)
    d = b[:, 0:2].copy().view("<f2").astype(np.float32).reshape(-1)
    dmin = b[:, 2:4].copy().view("<f2").astype(np.float32).reshape(-1)
    scales = b[:, 4:16]
    qh = b[:, 16:48]
    ql = b[:, 48:176]
    out = np.empty((b.shape[0], 256), dtype=np.float32)
    for g in range(4):
        sc1, m1 = _scale_min_k4(scales, 2 * g)
        sc2, m2 = _scale_min_k4(scales, 2 * g + 1)
        d1, min1 = d * sc1, dmin * m1
        d2, min2 = d * sc2, dmin * m2
        ql_g = ql[:, 32 * g:32 * (g + 1)]
        hi1 = (((qh >> (2 * g)) & 1).astype(np.float32) * 16)
        hi2 = (((qh >> (2 * g + 1)) & 1).astype(np.float32) * 16)
        lo = (ql_g & 0x0F).astype(np.float32) + hi1
        hi = (ql_g >> 4).astype(np.float32) + hi2
        out[:, 64 * g:64 * g + 32] = lo * d1[:, None] - min1[:, None]
        out[:, 64 * g + 32:64 * g + 64] = hi * d2[:, None] - min2[:, None]
    return out.reshape(-1)


def dequant_q6_k(raw):
    b = raw.reshape(-1, 210)
    ql = b[:, 0:128]
    qh = b[:, 128:192]
    sc = b[:, 192:208].copy().view(np.int8).astype(np.float32)
    d = b[:, 208:210].copy().view("<f2").astype(np.float32).reshape(-1)
    out = np.empty((b.shape[0], 256), dtype=np.float32)
    for half in range(2):
        ql_h = ql[:, 64 * half:64 * (half + 1)]
        qh_h = qh[:, 32 * half:32 * (half + 1)]
        sc_h = sc[:, 8 * half:8 * (half + 1)]
        base = 128 * half
        for l in range(32):
            is_ = l // 16
            q1 = ((ql_h[:, l] & 0x0F) | (((qh_h[:, l] >> 0) & 3) << 4)).astype(np.int16) - 32
            q2 = ((ql_h[:, l + 32] & 0x0F) | (((qh_h[:, l] >> 2) & 3) << 4)).astype(np.int16) - 32
            q3 = ((ql_h[:, l] >> 4) | (((qh_h[:, l] >> 4) & 3) << 4)).astype(np.int16) - 32
            q4 = ((ql_h[:, l + 32] >> 4) | (((qh_h[:, l] >> 6) & 3) << 4)).astype(np.int16) - 32
            out[:, base + l] = d * sc_h[:, is_ + 0] * q1
            out[:, base + l + 32] = d * sc_h[:, is_ + 2] * q2
            out[:, base + l + 64] = d * sc_h[:, is_ + 4] * q3
            out[:, base + l + 96] = d * sc_h[:, is_ + 6] * q4
    return out.reshape(-1)


DECODERS = {
    "Q4_0": dequant_q4_0,
    "Q4_1": dequant_q4_1,
    "Q5_0": dequant_q5_0,
    "Q5_1": dequant_q5_1,
    "Q5_K": dequant_q5_k,
    "Q6_K": dequant_q6_k,
    "Q8_0": dequant_q8_0,
}


def dequant(raw, type_name):
    if type_name not in DECODERS:
        raise ValueError(f"unsupported type {type_name}")
    return DECODERS[type_name](raw)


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
        if t["type_name"] == "F32":
            continue
        if t["type_name"] not in DECODERS:
            raise ValueError(f"unsupported quant type {t['type_name']} for {t['name']}")
        ref_t = refs[t["name"]]
        if ref_t["type_name"] != "F16":
            raise ValueError(f"reference tensor {t['name']} is {ref_t['type_name']}, expected F16")
        ref = np.frombuffer(read_bytes(ref_path, ref_t), dtype="<f2").astype(np.float32)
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
