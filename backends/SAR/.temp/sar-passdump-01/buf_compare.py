# Compare the captured 64 KiB pool snapshot (vertex / uniform / counter region)
# after every pass, between flicker-bright and flicker-dark frames.
# buf_<seq>_p<idx>.bin with seq == pass index (verified).
import io
import os
import re
import sys

IDX = sys.argv[1] if len(sys.argv) > 1 else 'pd345buf/passdump/index.txt'
DIR = sys.argv[2] if len(sys.argv) > 2 else 'pd345buf/passdump'
FRAMES = [int(x) for x in sys.argv[3].split(',')] if len(sys.argv) > 3 else [272, 273, 274, 275]

pass_re = re.compile(
    r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) '
    r'cleared (0x[0-9a-f]+|\d+) c0@(0x[0-9a-f]+)')
draw_re = re.compile(r'^\s+draw prim (\d+) count (\d+)')
frame_re = re.compile(r'^== frame (\d+)')
vs_re = re.compile(r'\bvs ([0-9a-f]{16})')
blend_re = re.compile(r'\bblend (0x[0-9a-f]+|\d+)')
addr_re = re.compile(r'@0x([0-9a-f]+)')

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

BASE = 0x2164c80000
info = {}
for fno, lines in frames:
    passes, pending = [], []
    for ln in lines:
        m = pass_re.match(ln)
        if m:
            passes.append({'idx': int(m.group(1)), 'w': int(m.group(2)),
                           'h': int(m.group(3)), 'draws': int(m.group(6)),
                           'c0': m.group(8), 'dl': pending})
            pending = []
            continue
        if draw_re.match(ln):
            pending.append(ln)
    quads = []
    for p in passes:
        for d in p['dl']:
            vm = vs_re.search(d)
            bm = blend_re.search(d)
            if (vm and vm.group(1).startswith('e80556c390d8') and bm
                    and bm.group(1) == '0x1' and p['w'] == 1280 and p['draws'] <= 3):
                am = addr_re.search(d)
                if am:
                    quads.append((p['idx'], int(am.group(1), 16)))
    info[fno] = (passes, quads)

print('=== structure of selected frames ===')
for f in FRAMES:
    if f not in info:
        print('frame %d NOT in dump' % f)
        continue
    ps, q = info[f]
    print('frame %d: %d passes  %s' % (
        f, len(ps), ' '.join('%dx%d/d%d' % (p['w'], p['h'], p['draws']) for p in ps)))
    print('   additive quads (pass, vertex addr): %s' % [
        ('p%04d' % i, hex(a)) for i, a in q])


def load(idx):
    p = os.path.join(DIR, 'buf_%04d_p%04d.bin' % (idx, idx))
    if not os.path.exists(p):
        return None
    return open(p, 'rb').read()


def diffregions(x, y):
    """maximal runs of differing bytes, merged when gap <= 16"""
    n = min(len(x), len(y))
    runs = []
    i = 0
    while i < n:
        if x[i] != y[i]:
            j = i
            while j < n and (x[j] != y[j] or any(
                    x[k] != y[k] for k in range(j + 1, min(n, j + 17)))):
                j += 1
            runs.append((i, j))
            i = j
        else:
            i += 1
    return runs


# position-wise comparison between consecutive frames
print()
print('=== position-wise pool snapshot comparison ===')
pairs = [(FRAMES[i], FRAMES[i + 1]) for i in range(len(FRAMES) - 1)]
for fa, fb in pairs:
    if fa not in info or fb not in info:
        continue
    pa, qa = info[fa]
    pb, qb = info[fb]
    print('--- frame %d vs %d (passes %d / %d) ---' % (fa, fb, len(pa), len(pb)))
    if len(pa) != len(pb):
        print('    pass count differs, aligning by position up to min')
    for k in range(min(len(pa), len(pb))):
        A, B = pa[k], pb[k]
        xa, xb = load(A['idx']), load(B['idx'])
        if xa is None or xb is None:
            print('    pos%d p%04d/p%04d : MISSING FILE' % (k, A['idx'], B['idx']))
            continue
        z = (int.from_bytes(xa, 'big') ^ int.from_bytes(xb, 'big')).to_bytes(len(xa), 'big')
        nd = len(z) - z.count(b'\x00')
        role = '%dx%d/d%d' % (A['w'], A['h'], A['draws'])
        roleb = '%dx%d/d%d' % (B['w'], B['h'], B['draws'])
        tag = '' if role == roleb else '  ROLE-MISMATCH(%s)' % roleb
        print('    pos%-2d p%04d/p%04d %-16s diff=%6d / %d%s' % (
            k, A['idx'], B['idx'], role, nd, len(xa), tag))
        if nd and nd < 20000:
            rr = diffregions(xa, xb)
            for (s, e) in rr[:14]:
                print('        off 0x%05x..0x%05x (guest 0x%x) n=%d' % (
                    s, e, BASE + s, e - s))
            if len(rr) > 14:
                print('        ... %d more regions' % (len(rr) - 14))
    print()

# quad vertex record detail: 4 vertices x 24 bytes at addr+0x60
print('=== additive quad vertex records (4 x 24 bytes at addr+0x60) ===')
import struct
for f in FRAMES:
    if f not in info:
        continue
    ps, q = info[f]
    for (pidx, a) in q:
        off = a - BASE + 0x60
        x = load(pidx)
        if x is None or off < 0 or off + 96 > len(x):
            print('frame %d p%04d addr 0x%x : out of captured range' % (f, pidx, a))
            continue
        rec = x[off:off + 96]
        floats = struct.unpack('<24f', rec)
        print('frame %d p%04d @0x%x off=0x%05x' % (f, pidx, a, off))
        for v in range(4):
            print('    v%d: %s' % (v, ' '.join('%10.4f' % floats[v * 6 + c] for c in range(6))))
        print('    raw: %s' % rec[:48].hex())