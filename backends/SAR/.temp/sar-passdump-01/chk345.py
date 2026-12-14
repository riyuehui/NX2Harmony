import hashlib, io
from PIL import Image
names=[]
for f in (298,299):
    for s in ('a','b','c'):
        names.append('r345_flicker_000%d_%s.png'%(f,s))
for n in names:
    b=open(n,'rb').read()
    im=Image.open(io.BytesIO(b)).convert('RGB')
    px=list(im.getdata())
    mean=tuple(round(sum(c[i] for c in px)/len(px),2) for i in range(3))
    print('%s size=%s sha=%s mean=%s'%(n, im.size, hashlib.sha256(b).hexdigest()[:16], mean))
# pairwise byte diffs
import itertools
data={n:open(n,'rb').read() for n in names}
print()
for a,b in itertools.combinations(names,2):
    x,y=data[a],data[b]
    if len(x)!=len(y):
        print(a,b,'len differ'); continue
    z=(int.from_bytes(x,'big')^int.from_bytes(y,'big')).to_bytes(len(x),'big')
    print('%s vs %s : %d bytes differ'%(a[-7:],b[-7:],len(z)-z.count(b'\x00')))