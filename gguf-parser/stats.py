import sys, collections
from ggufdump import parse
import os
M = os.environ.get('MODELS_DIR', 'models') + os.sep
for name in ['SmolLM2-135M-Instruct-f16.gguf','SmolLM2-135M-Instruct-Q8_0.gguf','SmolLM2-135M-Instruct-Q4_0.gguf']:
    g=parse(M+name)
    import os
    size=os.path.getsize(M+name)
    by_type=collections.Counter(); by_tbytes=collections.Counter(); nparams=0
    for t in g['tensors']:
        by_type[t['type_name']]+=1; by_tbytes[t['type_name']]+=t['nbytes']; nparams+=t['n_elem']
    total=sum(t['nbytes'] for t in g['tensors'])
    gaps=[]
    ts=sorted(g['tensors'], key=lambda t:t['offset'])
    pos=0
    for t in ts:
        if t['offset']>pos: gaps.append((t['name'], t['offset']-pos))
        pos=t['offset']+t['nbytes']
    print(name, 'file', size, 'data_off', g['data_offset'], 'sum_tensor_bytes', total, 'end', g['data_offset']+pos, 'trailing', size-(g['data_offset']+pos), 'gaps', len(gaps), gaps[:3])
    print('  params', nparams, 'types', dict(by_type), 'bytes', dict(by_tbytes))
