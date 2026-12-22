#!/usr/bin/env python3
"""Token-embedding check: row cosine and 200-row neighbor overlap against f16."""
import os
import numpy as np
from ggufdump import parse
from quant_check import dequant, read_bytes

M = os.environ.get('MODELS_DIR', 'models') + os.sep
FORMATS = ['Q4_0', 'Q4_1', 'Q5_0', 'Q5_K_M', 'Q8_0']


def load(fmt):
    path = M + f'SmolLM2-135M-Instruct-{fmt}.gguf'
    g = parse(path)
    t = next(x for x in g['tensors'] if x['name'] == 'token_embd.weight')
    raw = np.frombuffer(read_bytes(path, t), dtype=np.uint8)
    if t['type_name'] == 'F16':
        vals = np.frombuffer(raw, dtype='<f2').astype(np.float32)
    else:
        vals = dequant(raw, t['type_name'])
    return g, vals.reshape(49152, 576), t['type_name']


def topk(emb, norms, i, k=10):
    v = emb[i]
    sims = (emb @ v) / (norms * (np.linalg.norm(v) + 1e-12))
    sims[i] = -np.inf  # exclude the query row itself
    idx = np.argpartition(-sims, k)[:k]
    return idx[np.argsort(-sims[idx])]


g0, ref, _ = load('f16')
tokens = next(v for k, _, v in g0['kv'] if k == 'tokenizer.ggml.tokens')
ref_norms = np.linalg.norm(ref, axis=1)
rng = np.random.default_rng(0)
rows = rng.choice(ref.shape[0], 200, replace=False)
ref_top = {i: topk(ref, ref_norms, i) for i in rows}

target = tokens.index('Ġking')
print('target', target, repr(tokens[target]))
print(f"{'format':7s} {'type':5s} {'row_cos_mean':>12s} {'p1':>10s} {'min':>10s} {'top1%':>6s} {'top10%':>7s}")
for fmt in FORMATS:
    _, emb, tn = load(fmt)
    norms = np.linalg.norm(emb, axis=1)
    row_cos = (emb * ref).sum(1) / (norms * ref_norms + 1e-12)
    t1 = t10 = 0
    for i in rows:
        idx = topk(emb, norms, i)
        r = ref_top[i]
        t1 += int(idx[0] == r[0])
        t10 += len(set(idx.tolist()) & set(r.tolist()))
    print(f"{fmt:7s} {tn:5s} {row_cos.mean():12.6f} {np.percentile(row_cos, 1):10.6f} "
          f"{row_cos.min():10.6f} {t1 / len(rows) * 100:6.1f} {t10 / (len(rows) * 10) * 100:7.2f}")

    v = emb[target]
    sims = (emb @ v) / (norms * (np.linalg.norm(v) + 1e-12))
    top = np.argsort(-sims)[:12]
    print(f"  {fmt} top for {tokens[target]!r}:", [tokens[i] for i in top])
