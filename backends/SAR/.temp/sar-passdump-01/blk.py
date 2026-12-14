import io,re
lines=io.open('f345_index.txt','r',encoding='utf-8',errors='replace').read().splitlines()
fr=re.compile(r'^== frame (\d+)')
blocks={};cur=None
for ln in lines:
    m=fr.match(ln)
    if m:
        cur=int(m.group(1));blocks[cur]=[];continue
    if cur is not None: blocks[cur].append(ln)
for f in (297,298):
    b=blocks[f]
    print('=== frame %d : %d lines ==='%(f,len(b)))
    # print every line that is NOT a plain draw line, plus counts
    nd=0
    for ln in b:
        if ln.strip().startswith('draw prim'):
            nd+=1;continue
        print('  '+ln)
    print('  (draw lines omitted: %d)'%nd)
    print()