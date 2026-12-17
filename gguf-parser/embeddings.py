import numpy as np, struct
from ggufdump import parse
import os
M = os.environ.get('MODELS_DIR', 'models') + os.sep
files={'f16':'SmolLM2-135M-Instruct-f16.gguf','q8':'SmolLM2-135M-Instruct-Q8_0.gguf','q4':'SmolLM2-135M-Instruct-Q4_0.gguf'}
def get(g,name): return next(t for t in g['tensors'] if t['name']==name)
def read(path,t):
    with open(path,'rb') as f:
        f.seek(t['abs_offset']); return f.read(t['nbytes'])
def deq_q4_0(raw):
    b=raw.reshape(-1,18); d=b[:,:2].copy().view('<f2').astype(np.float32).reshape(-1)
    qs=b[:,2:]; lo=(qs&0xF).astype(np.int8)-8; hi=(qs>>4).astype(np.int8)-8
    q=np.concatenate([lo,hi],axis=1).astype(np.float32)
    return (q*d[:,None]).reshape(-1)
def deq_q8_0(raw):
    b=raw.reshape(-1,34); d=b[:,:2].copy().view('<f2').astype(np.float32).reshape(-1)
    q=b[:,2:].copy().view(np.int8).astype(np.float32)
    return (q*d[:,None]).reshape(-1)
gs={k:parse(M+v) for k,v in files.items()}
tokens=next(v for k,_,v in gs['f16']['kv'] if k=='tokenizer.ggml.tokens')
print('tokens',len(tokens))
# find token id for a few words
for w in ['Ġking','Ġqueen','Ġcat','Ġdog','ĠParis','ĠFrance','the']:
    if w in tokens: print(repr(w), tokens.index(w))
target_id=tokens.index('Ġking')
print('target', target_id, repr(tokens[target_id]))
res={}
for k in ['f16','q8','q4']:
    t=get(gs[k],'token_embd.weight'); raw=np.frombuffer(read(M+files[k],t),dtype=np.uint8)
    if k=='f16': emb=np.frombuffer(raw,dtype='<f2').astype(np.float32)
    elif k=='q8': emb=deq_q8_0(raw)
    else: emb=deq_q4_0(raw)
    emb=emb.reshape(49152,576)
    v=emb[target_id]; nv=np.linalg.norm(v); en=np.linalg.norm(emb,axis=1)
    sims=(emb@v)/(en*nv+1e-12)
    top=np.argsort(-sims)[:12]
    res[k]=[tokens[i] for i in top]
    print(k,'top:',[tokens[i] for i in top])
print('overlap f16/q8:',len(set(res['f16'])&set(res['q8'])),'f16/q4:',len(set(res['f16'])&set(res['q4'])))
