import struct
from ggufdump import Reader, SCALAR, TYPE_STRING, TYPE_ARRAY, align_up, MAGIC
import os
M = os.environ.get('MODELS_DIR', 'models') + os.sep
path=M+'SmolLM2-135M-Instruct-f16.gguf'
with open(path,'rb') as f:
    r=Reader(f); assert r.read(4)==MAGIC
    version=r.unpack('<I'); nt=r.unpack('<Q'); nk=r.unpack('<Q')
    print('header', f.tell(), 'version',version,'tensors',nt,'kv',nk)
    entries=[]
    for i in range(nk):
        start=f.tell(); key=r.string(); vt=r.unpack('<I'); val=r.value(vt); end=f.tell()
        entries.append((end-start, key, vt, end))
    print('metadata ends at', f.tell(), 'metadata bytes', f.tell()-24)
    for sz,key,vt,end in sorted(entries, reverse=True)[:8]:
        print(f'  {sz:9d}  {key}  (type {vt})')
    tstart=f.tell()
    for i in range(nt):
        name=r.string(); nd=r.unpack('<I'); dims=[r.unpack('<Q') for _ in range(nd)]; tt=r.unpack('<I'); off=r.unpack('<Q')
    tend=f.tell()
    print('tensor table', tstart, '->', tend, 'bytes', tend-tstart, 'avg', (tend-tstart)/nt)
    print('data starts', align_up(tend,32), 'padding', align_up(tend,32)-tend)
