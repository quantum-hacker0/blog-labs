import os, re, collections, subprocess
container = os.environ.get('SNORT_CONTAINER', 'snortlab')
results = os.environ.get('RESULTS_DIR', 'results')
out = subprocess.run(['docker','exec',container,'tcpdump','-nn','-A','-r','/work/cve-2021-41773.pcap'], capture_output=True, text=True).stdout
cur=None; reqs=[]; seen=set()
for l in out.split('\n'):
    m=re.match(r'.*127\.0\.0\.1\.(\d+) > 127\.0\.0\.1\.(\d+):', l)
    if m: cur=m.group(1)
    m2=re.search(r'(GET|POST) (\S+) HTTP/1\.1', l)
    if m2 and cur and cur not in seen:
        seen.add(cur); reqs.append((cur, m2.group(1)+' '+m2.group(2)))
log=[]
for line in open(os.path.join(results, 'request_log.txt')):
    parts=line.split()
    if len(parts)==3: log.append(parts)  # code, label, path
assert len(reqs)==len(log), (len(reqs), len(log))
txt=open(os.path.join(results, 'snort_probe.out')).read()
alerts=collections.defaultdict(set)
for m in re.finditer(r'\[1:(\d+):\d+\]\s+(.*?)\s+\[\*\*\].*?\{TCP\}\s+127\.0\.0\.1:(\d+) ->', txt):
    alerts[m.group(3)].add(m.group(1))
print('| label | code | naive | v1 | trav | rce | path |')
print('|---|---|---|---|---|---|---|')
for (port, req), (code, label, path) in zip(reqs, log):
    a=alerts.get(port,set())
    print(f"| {label} | {code} | {'Y' if '1000001' in a else '.'} | {'Y' if '1000002' in a else '.'} | {'Y' if '1000003' in a else '.'} | {'Y' if '1000004' in a else '.'} | `{path}` |")
