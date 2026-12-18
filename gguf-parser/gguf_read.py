#!/usr/bin/env python3
"""Read a GGUF header, metadata table, and tensor directory."""
import struct
import sys

SCALAR = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i",
          6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}
TYPES = {0: ("F32", 1, 4), 1: ("F16", 1, 2), 2: ("Q4_0", 32, 18),
         6: ("Q5_0", 32, 22), 8: ("Q8_0", 32, 34), 12: ("Q4_K", 256, 144),
         13: ("Q5_K", 256, 176), 14: ("Q6_K", 256, 210), 15: ("Q8_K", 256, 292),
         30: ("BF16", 1, 2), 39: ("MXFP4", 32, 17)}


def value(f, t):
    if t in SCALAR:
        return struct.unpack(SCALAR[t], f.read(struct.calcsize(SCALAR[t])))[0]
    if t == 8:
        return f.read(struct.unpack("<Q", f.read(8))[0]).decode("utf-8", "replace")
    if t == 9:
        et, n = struct.unpack("<IQ", f.read(12))
        return [value(f, et) for _ in range(n)]
    raise ValueError(f"unknown metadata type {t}")


def parse(path):
    with open(path, "rb") as f:
        if f.read(4) != b"GGUF":
            raise ValueError("not a GGUF file")
        version, n_tensors, n_kv = struct.unpack("<IQQ", f.read(20))
        kv = {}
        for _ in range(n_kv):
            key = f.read(struct.unpack("<Q", f.read(8))[0]).decode()
            kv[key] = value(f, struct.unpack("<I", f.read(4))[0])
        tensors = []
        for _ in range(n_tensors):
            name = f.read(struct.unpack("<Q", f.read(8))[0]).decode()
            nd = struct.unpack("<I", f.read(4))[0]
            dims = struct.unpack(f"<{nd}Q", f.read(8 * nd))
            ttype, off = struct.unpack("<IQ", f.read(12))
            tensors.append((name, dims, ttype, off))
        align = kv.get("general.alignment", 32)
        data = (f.tell() + align - 1) // align * align
    return version, kv, tensors, data


def main(path, show_tensors):
    version, kv, tensors, data = parse(path)
    print(f"version={version} tensors={len(tensors)} kv={len(kv)} data_offset={data}")
    for k, v in kv.items():
        print(f"{k} = {v!r}" if not isinstance(v, list) or len(v) <= 8
              else f"{k} = [{len(v)} items] {v[:3]!r} ...")
    if show_tensors:
        for name, dims, ttype, off in tensors:
            tname, block, bsize = TYPES.get(ttype, (f"type{ttype}", 0, 0))
            count = 1
            for d in dims:
                count *= d
            size = count // block * bsize if block else 0
            print(f"{name:28s} {tname:5s} {dims} abs={data + off} bytes={size}")


if __name__ == "__main__":
    main(sys.argv[1], "--tensors" in sys.argv[2:])
