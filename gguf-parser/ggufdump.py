#!/usr/bin/env python3
"""Minimal GGUF v2/v3 reader: header, metadata, tensor table, data offsets."""
import argparse
import struct
import sys

MAGIC = b"GGUF"
SCALAR = {
    0: ("<B", 1, "uint8"), 1: ("<b", 1, "int8"),
    2: ("<H", 2, "uint16"), 3: ("<h", 2, "int16"),
    4: ("<I", 4, "uint32"), 5: ("<i", 4, "int32"),
    6: ("<f", 4, "float32"), 7: ("<?", 1, "bool"),
    10: ("<Q", 8, "uint64"), 11: ("<q", 8, "int64"),
    12: ("<d", 8, "float64"),
}
TYPE_STRING, TYPE_ARRAY = 8, 9

# ggml tensor type -> (name, elements per block, bytes per block)
GGML_TYPES = {
    0: ("F32", 1, 4), 1: ("F16", 1, 2), 2: ("Q4_0", 32, 18),
    3: ("Q4_1", 32, 20), 6: ("Q5_0", 32, 22), 7: ("Q5_1", 32, 24),
    8: ("Q8_0", 32, 34), 9: ("Q8_1", 32, 36), 10: ("Q2_K", 256, 84),
    11: ("Q3_K", 256, 110), 12: ("Q4_K", 256, 144), 13: ("Q5_K", 256, 176),
    14: ("Q6_K", 256, 210), 15: ("Q8_K", 256, 292), 16: ("IQ2_XXS", 256, 66),
    17: ("IQ2_XS", 256, 74), 18: ("IQ3_XXS", 256, 98), 19: ("IQ1_S", 256, 50),
    20: ("IQ4_NL", 32, 18), 21: ("IQ3_S", 256, 110), 22: ("IQ2_S", 256, 82),
    23: ("IQ4_XS", 256, 136), 24: ("I8", 1, 1), 25: ("I16", 1, 2),
    26: ("I32", 1, 4), 27: ("I64", 1, 8), 28: ("F64", 1, 8),
    29: ("IQ1_M", 256, 56), 30: ("BF16", 1, 2), 34: ("TQ1_0", 256, 54),
    35: ("TQ2_0", 256, 66), 39: ("MXFP4", 32, 17), 40: ("NVFP4", 64, 36),
    41: ("Q1_0", 128, 18), 42: ("Q2_0", 64, 18), 43: ("F8_E4M3", 1, 1),
}


class Reader:
    def __init__(self, f):
        self.f = f

    def read(self, n):
        b = self.f.read(n)
        if len(b) != n:
            raise EOFError(f"wanted {n} bytes, got {len(b)} at {self.f.tell()}")
        return b

    def unpack(self, fmt):
        size = struct.calcsize(fmt)
        return struct.unpack(fmt, self.read(size))[0]

    def string(self):
        return self.read(self.unpack("<Q")).decode("utf-8", "replace")

    def value(self, vtype, depth=0):
        if vtype in SCALAR:
            fmt, _, _ = SCALAR[vtype]
            return self.unpack(fmt)
        if vtype == TYPE_STRING:
            return self.string()
        if vtype == TYPE_ARRAY:
            etype, count = self.unpack("<I"), self.unpack("<Q")
            items = [self.value(etype, depth + 1) for _ in range(count)]
            return items
        raise ValueError(f"unknown GGUF value type {vtype}")


def align_up(n, a):
    return (n + a - 1) // a * a


def parse(path):
    with open(path, "rb") as f:
        r = Reader(f)
        magic = r.read(4)
        if magic != MAGIC:
            raise ValueError(f"bad magic {magic!r}")
        version = r.unpack("<I")
        n_tensors = r.unpack("<Q")
        n_kv = r.unpack("<Q")
        kv = []
        for _ in range(n_kv):
            key = r.string()
            vtype = r.unpack("<I")
            kv.append((key, vtype, r.value(vtype)))
        tensors = []
        for _ in range(n_tensors):
            name = r.string()
            n_dims = r.unpack("<I")
            dims = [r.unpack("<Q") for _ in range(n_dims)]
            ttype = r.unpack("<I")
            offset = r.unpack("<Q")
            tensors.append({"name": name, "dims": dims, "type": ttype, "offset": offset})
        alignment = 32
        for key, _, val in kv:
            if key == "general.alignment":
                alignment = int(val)
        data_offset = align_up(f.tell(), alignment) if n_tensors else f.tell()
        for t in tensors:
            tname, block, bsize = GGML_TYPES.get(t["type"], (f"type{t['type']}", 0, 0))
            t["type_name"] = tname
            n_elem = 1
            for d in t["dims"]:
                n_elem *= d
            t["n_elem"] = n_elem
            t["nbytes"] = (n_elem // block) * bsize if block else 0
            t["abs_offset"] = data_offset + t["offset"]
        return {
            "version": version, "n_tensors": n_tensors, "n_kv": n_kv, "kv": kv,
            "tensors": tensors, "alignment": alignment,
            "header_end": r.f.tell(), "data_offset": data_offset,
        }


def fmt_val(v, limit=72):
    if isinstance(v, list):
        if len(v) > 8 and all(isinstance(x, str) for x in v):
            return f"[{len(v)} strings: {v[:4]!r} ...]"
        if len(v) > 12:
            return f"[{len(v)} items: {v[:8]!r} ...]"
        return repr(v)
    if isinstance(v, str) and len(v) > limit:
        return repr(v[:limit] + "...")
    return repr(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--tensors", action="store_true")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--match", default="")
    args = ap.parse_args()
    g = parse(args.file)
    print(f"file: {args.file}")
    print(f"version={g['version']} tensors={g['n_tensors']} kv={g['n_kv']}")
    print(f"header_end={g['header_end']} alignment={g['alignment']} data_offset={g['data_offset']}")
    print("--- metadata ---")
    for key, vtype, val in g["kv"]:
        print(f"{key} = {fmt_val(val)}")
    if args.tensors:
        print("--- tensors ---")
        for i, t in enumerate(g["tensors"]):
            if args.match and args.match not in t["name"]:
                continue
            if i >= args.limit and not args.match:
                break
            print(f"{i:3d} {t['name']:28s} {t['type_name']:6s} ne={t['dims']} "
                  f"offset={t['offset']} abs={t['abs_offset']} bytes={t['nbytes']}")


if __name__ == "__main__":
    main()
