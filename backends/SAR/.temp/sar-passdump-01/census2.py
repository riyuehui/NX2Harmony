import io,re
from collections import Counter
lines=io.open('f345_index.txt','r',encoding='utf-8',errors='replace').read().splitlines()
print('total lines',len(lines))
kinds=Counter()
for ln in lines:
    s=ln.strip()
    if s.startswith('draw prim'): kinds['draw']+=1
    elif s.startswith('p0') or re.match(r'^p\d+ ',s): kinds['pass']+=1
    elif s.startswith('== frame'): kinds['frame']+=1
    else:
        k=re.sub(r'0x[0-9a-f]+','ADDR',s)
        k=re.sub(r'\d+','N',k)
        kinds[k[:70]]+=1
print('=== non-draw line kinds ===')
for k,v in kinds.most_common(30): print('%6d  %s'%(v,k))
print()
print('=== counter report addresses per frame ===')
fr=re.compile(r'^== frame (\d+)');cur=None;rows=[]
for ln in lines:
    m=fr.match(ln)
    if m: cur=int(m.group(1));rows.append([cur,[]]);continue
    if 'report counter' in ln and rows: rows[-1][1].append(ln.strip())
for f,cs in rows:
    if 292<=f<=308 or f in (250,264,282,335):
        print('frame %d: %s'%(f,' | '.join(cs)))
addrs=Counter()
for f,cs in rows:
    for c in cs:
        m=re.search(r'type (\d+) at (0x[0-9a-f]+)',c)
        if m: addrs[(m.group(1),m.group(2))]+=1
print()
print('distinct counter (type,addr):',dict(addrs))