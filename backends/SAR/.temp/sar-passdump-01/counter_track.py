# Track the two flicker-correlated 2-byte fields inside the counter-report
# region across every dumped frame, plus a hex view of the neighbourhood.
import io
import os
import re
import struct

IDX = 'pd345buf/passdump/index.txt'
DIR = 'pd345buf/passdump'
BASE = 0x2164c80000

frame_re = re.compile(r'^== frame (\d+)')
pass_re = re.compile(r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) ')

frames, cur = [], None
for ln in io.open(IDX, 'r', encoding='utf-8', errors='replace'):
    ln = ln.rstrip('\n')
    m = frame_re.match(ln)
    if m:
        cur = (int(m.group(1)), [])
        frames.append(cur)
        continue
    if cur is None:
        cur = (-1, [])
        frames.append(cur)
    cur[1].append(ln)

first = {}
allp = {}
for fno, lines in frames:
    ids = [int(pass_re.match(l).group(1)) for l in lines if pass_re.match(l)]
    allp[fno] = ids
    if ids:
        first[fno] = ids[0]


def load(i):
    p = os.path.join(DIR, 'buf_%04d_p%04d.bin' % (i, i))
    return open(p, 'rb').read() if os.path.exists(p) else None


OFFS = [0x286, 0x2ae]
print('=== 2-byte fields at guest 0x2164c80286 / 0x2164c802ae, after first pass of each frame ===')
print('%-6s %-8s %-12s %-12s %-10s %-10s' % ('frame', 'pass', 'f286(u16)', 'f2ae(u16)', 'hex286', 'hex2ae'))
seq = {}
for f in sorted(first):
    x = load(first[f])
    if x is None:
        continue
    vals = []
    for o in OFFS:
        vals.append(struct.unpack_from('<H', x, o)[0])
    seq[f] = vals
    mark = '  << FLICKER' if f in (273, 274) else ''
    print('%-6d p%04d    %-12d %-12d %-10s %-10s%s' % (
        f, first[f], vals[0], vals[1],
        x[0x286:0x288].hex(), x[0x2ae:0x2b0].hex(), mark))

print()
print('=== hex neighbourhood 0x240..0x2c0 after first pass, frames 270..278 ===')
for f in range(270, 279):
    if f not in first:
        continue
    x = load(first[f])
    if x is None:
        continue
    print('frame %d%s' % (f, '  << FLICKER' if f in (273, 274) else ''))
    for o in range(0x240, 0x2c0, 16):
        print('  0x%04x  %s' % (o, ' '.join('%02x' % b for b in x[o:o + 16])))

print()
print('=== same fields after the LAST pass of each frame (frames 270..278) ===')
for f in range(270, 279):
    if f not in allp or not allp[f]:
        continue
    x = load(allp[f][-1])
    if x is None:
        continue
    print('frame %d p%04d  f286=%d f2ae=%d  hex=%s / %s' % (
        f, allp[f][-1],
        struct.unpack_from('<H', x, 0x286)[0], struct.unpack_from('<H', x, 0x2ae)[0],
        x[0x286:0x288].hex(), x[0x2ae:0x2b0].hex()))

# how many distinct value pairs, and do they alternate?
print()
pairs = [(f, tuple(seq[f])) for f in sorted(seq)]
from collections import Counter
print('distinct value pairs: %s' % dict(Counter(v for _, v in pairs)))
print('sequence (frame:pair) 260..290:')
print(' '.join('%d:%s' % (f, v) for f, v in pairs if 260 <= f <= 290))