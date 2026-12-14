# Enumerate every float32 == 1.0 in the captured pool snapshot, and diff the
# sets between a dark and a bright frame, to reveal the data layout.
import os
import re
import io
import struct

DIR = 'pd345buf/passdump'
IDX = os.path.join(DIR, 'index.txt')
frame_re = re.compile(r'^== frame (\d+)')
pass_re = re.compile(r'^p(\d+) ')

first = {}
cur = None
for ln in io.open(IDX, 'r', encoding='utf-8', errors='replace'):
    m = frame_re.match(ln.rstrip('\n'))
    if m:
        cur = int(m.group(1))
        continue
    pm = pass_re.match(ln)
    if pm and cur is not None and cur not in first:
        first[cur] = int(pm.group(1))


def load(i):
    p = os.path.join(DIR, 'buf_%04d_p%04d.bin' % (i, i))
    return open(p, 'rb').read() if os.path.exists(p) else None


def ones(x, lo=0, hi=None):
    hi = len(x) if hi is None else hi
    return [o for o in range(lo, hi - 3)
            if x[o] == 0 and x[o + 1] == 0 and x[o + 2] == 0x80 and x[o + 3] == 0x3f]


for f in (270, 272, 273, 274, 275):
    x = load(first[f])
    o = ones(x)
    print('frame %d (pass p%04d): %d float32==1.0 in 64 KiB' % (f, first[f], len(o)))
    print('   offsets: %s' % ' '.join('0x%05x' % v for v in o))
    print()

xd = load(first[272])
xb = load(first[273])
sd, sb = set(ones(xd)), set(ones(xb))
print('=== 1.0f offsets only in BRIGHT 273: %s' % sorted('0x%05x' % v for v in (sb - sd)))
print('=== 1.0f offsets only in DARK   272: %s' % sorted('0x%05x' % v for v in (sd - sb)))
print()

# print the 0x200..0x340 window as float32 rows of 4 (16 bytes)
print('=== window 0x200..0x340 as float32 (4 per row) ===')
for f in (272, 273):
    x = load(first[f])
    print('--- frame %d ---' % f)
    for o in range(0x200, 0x340, 16):
        v = struct.unpack_from('<4f', x, o)
        print('  0x%04x  %s' % (o, ' '.join('%12.5g' % t for t in v)))