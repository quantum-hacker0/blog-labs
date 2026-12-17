import struct, numpy as np
from ggufdump import parse
import os
M = os.environ.get('MODELS_DIR', 'models') + os.sep
files={'f16':'SmolLM2-135M-Instruct-f16.gguf','q8':'SmolLM2-135M-Instruct-Q8_0.gguf','q4':'SmolLM2-135M-Instruct-Q4_0.gguf'}
gs={k:parse(M+v) for k,v in files.items()}
paths={k:M+v for k,v in files.items()}
def get(g,name): return next(t for t in g['tensors'] if t['name']==name)
def read(path,t):
    with open(path,'rb') as f:
        f.seek(t['abs_offset']); return f.read(t['nbytes'])
def deq_q4_0_np(raw):
    blocks=raw.reshape(-1,18)
    d=blocks[:,:2].copy().view('<f2').astype(np.float32).reshape(-1)
    qs=blocks[:,2:]
    lo=(qs & 0x0F).astype(np.int8)-8
    hi=(qs >> 4).astype(np.int8)-8
    q=np.concatenate([lo,hi],axis=1).astype(np.float32)
    return (q*d[:,None]).reshape(-1)
def deq_q8_0_np(raw):
    blocks=raw.reshape(-1,34)
    d=blocks[:,:2].copy().view('<f2').astype(np.float32).reshape(-1)
    qs=blocks[:,2:].copy().view(np.int8).astype(np.float32)
    return (qs*d[:,None]).reshape(-1)
for tn in ['blk.0.attn_q.weight','blk.29.ffn_down.weight']:
    tf=get(gs['f16'],tn); bf=read(paths['f16'],tf)
    ref=np.frombuffer(bf,dtype='<f2').astype(np.float32)
    print('==',tn,'shape',tf['dims'],'n',tf['n_elem'],'f16 bytes',tf['nbytes'])
    for k in ['q8','q4']:
        tq=get(gs[k],tn); raw=np.frombuffer(read(paths[k],tq),dtype=np.uint8)
        vals=deq_q8_0_np(raw) if k=='q8' else deq_q4_0_np(raw)
        diff=np.abs(ref-vals)
        cos=float(np.dot(ref,vals)/(np.linalg.norm(ref)*np.linalg.norm(vals)))
        print(f'  {k}: bytes={tq["nbytes"]} max_abs_err={diff.max():.5f} mean_abs_err={diff.mean():.5f} cos={cos:.6f}')
# first block detail
tn='blk.0.attn_q.weight'
tf=get(gs['f16'],tn); bf=read(paths['f16'],tf)
t8=get(gs['q8'],tn); b8=read(paths['q8'],t8)
t4=get(gs['q4'],tn); b4=read(paths['q4'],t4)
print('\n== first 32 weights of',tn)
print('f16 bytes :', bf[:64].hex())
print('q8  bytes :', b8[:34].hex())
d8=struct.unpack('<e',b8[:2])[0]; q8=struct.unpack('<32b',b8[2:34])
print('q8  scale d =',d8,'quants',q8[:8],'... -> values',[round(q*d8,4) for q in q8[:8]])
print('q4  bytes :', b4[:18].hex())
d4=struct.unpack('<e',b4[:2])[0]; qs=b4[2:]
q4=[(qs[j]&0xF)-8 for j in range(16)]+[(qs[j]>>4)-8 for j in range(16)]
print('q4  scale d =',d4,'nibbles',[hex(x) for x in qs[:8]])
print('q4  quants',q4[:16],'... -> values',[round(q*d4,4) for q in q4[:8]])
ref=struct.unpack('<32e',bf[:64])
print('f16 values:',[round(x,4) for x in ref[:8]])
print('f16 all32 :',[round(x,4) for x in ref])
print('q4  all32 :',[round(q*d4,4) for q in q4])
