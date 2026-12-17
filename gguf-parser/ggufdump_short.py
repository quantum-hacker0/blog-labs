#!/usr/bin/env python3
"""Dump the header, metadata, and tensor table of a GGUF file."""
import struct
import sys

SCALARS = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i",
           6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}
# ggml_type -> (name, elements per block, bytes per block)
TYPES = {0: ("F32", 1, 4), 1: ("F16", 1, 2), 2: ("Q4_0", 32, 18),
         6: ("Q5_0", 32, 22), 8: ("Q8_0", 32, 34), 12: ("Q4_K", 256, 144),
         13: ("Q5_K", 256, 176), 14: ("Q6_K", 256, 210), 15: ("Q8_K", 256, 292),
         30: ("BF16", 1, 2), 39: ("MXFP4", 32, 17)}


class Reader:
    def __init__(self, f):
        self.f = f

    def take(self, n):
        b = self.f.read(n)
        if len(b) != n:
            raise EOFError(f"short read at {self.f.tell()}")
        return b

    def u(self, fmt):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]

    def string(self):
        return self.take(self.u("<Q")).decode("utf-8", "replace")

    def value(self, vtype):
        if vtype in SCALARS:
            return self.u(SCALARS[vtype])
        if vtype == 8:  # string
            return self.string()
        if vtype == 9:  # array: element type, count, elements
            etype, count = self.u("<I"), self.u("<Q")
            return [self.value(etype) for _ in range(count)]
        raise ValueError(f"unknown value type {vtype}")


def align_up(n, a):
    return (n + a - 1) // a * a


def main(path, show_tensors=False):
    with open(path, "rb") as f:
        r = Reader(f)
        if r.take(4) != b"GGUF":
            sys.exit("not a GGUF file")
        version, n_tensors, n_kv = r.u("<I"), r.u("<Q"), r.u("<Q")
        print(f"version={version} tensors={n_tensors} kv={n_kv}")
        kv = []
        for _ in range(n_kv):
            key = r.string()
            vtype = r.u("<I")
            kv.append((key, r.value(vtype)))
        for key, v in kv:
            if isinstance(v, list) and len(v) > 8:
                print(f"{key} = [{len(v)} items] {v[:4]!r} ...")
            else:
                print(f"{key} = {v!r}")
        alignment = next((int(v) for k, v in kv if k == "general.alignment"), 32)
        tensors = []
        for _ in range(n_tensors):
            name = r.string()
            nd = r.u("<I")
            dims = [r.u("<Q") for _ in range(nd)]
            ttype, off = r.u("<I"), r.u("<Q")
            tensors.append((name, dims, ttype, off))
        data_offset = align_up(f.tell(), alignment) if n_tensors else f.tell()
        print(f"header_end={f.tell()} alignment={alignment} data_offset={data_offset}")
        if show_tensors:
            for name, dims, ttype, off in tensors:
                tname, block, bsize = TYPES.get(ttype, (f"type{ttype}", 0, 0))
                n = 1
                for d in dims:
                    n *= d
                nbytes = (n // block) * bsize if block else 0
                print(f"{name:28s} {tname:6s} ne={dims} abs={data_offset + off} bytes={nbytes}")


if __name__ == "__main__":
    main(sys.argv[1], "--tensors" in sys.argv[2:])
