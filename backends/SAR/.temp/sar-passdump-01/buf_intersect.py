# Two same-structure dark->bright transitions (272->273 and 274->275).
# Intersect their differing pool regions: a region that changes in BOTH
# transitions, while the structure is identical, is the flicker signal.
import io
import os
import re
import sys

IDX = 'pd345buf/passdump/index.txt'
DIR = 'pd345buf/passdump'
BASE = 0x2164c80000

pass_re = re.compile(
    r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) '
    r'cleared (0x[0-9a-f]+|\d+) c0@(0x[0-9a-f]+)')
draw_re = re.compile(r'^\s+draw prim (\d+) count (\d+)')
frame_re = re.compile(r'^== frame (\d+)')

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

info = {}
for fno, lines in frames:
    passes, pending = [], []
    for ln in lines:
        m = pass_re.match(ln)
        if m:
            passes.append({'idx': int(m.group(1)), 'w': int(m.group(2)),
                           'h': int(m.group(3)), 'draws': int(m.group(6)),
                           'dl': pending})
            pending = []
            continue
        if draw_re.match(ln):
            pending.append(ln)
    info[fno] = passes


def load(i):
    p = os.path.join(DIR, 'buf_%04d_p%04d.bin' % (i, i))
    return open(p, 'rb').read() if os.path.exists(p) else None


def mask(x, y):
    """bytewise difference mask as a bytearray of 0/1"""
    n = min(len(x), len(y))
    m = bytearray(n)
    for i in range(n):
        if x[i] != y[i]:
            m[i] = 1
    return m


def runs(m, gap=32):
    out = []
    i = 0
    n = len(m)
    while i < n:
        if m[i]:
            s = i
            j = i
            while j < n:
                if m[j]:
                    j += 1
                else:
                    k = j
                    while k < n and not m[k] and k - j < gap:
                        k += 1
                    if k < n and m[k]:
                        j = k
                    else:
                        break
            out.append((s, j))
            i = j
        else:
            i += 1
    return out


PAIRS = [(272, 273), (274, 275)]
CTRL = [(272, 274), (273, 275)]
masks = {}
for (fa, fb) in PAIRS + CTRL:
    pa, pb = info[fa], info[fb]
    for k in range(min(len(pa), len(pb))):
        xa, xb = load(pa[k]['idx']), load(pb[k]['idx'])
        if xa is None or xb is None:
            continue
        masks[(fa, fb, k)] = mask(xa, xb)

print('=== diff byte counts per pass position ===')
print('%-5s %-18s %10s %10s %10s %10s' % ('pos', 'role', '272->273', '274->275', '272->274', '273->275'))
for k in range(8):
    role = '%dx%d/d%d' % (info[272][k]['w'], info[272][k]['h'], info[272][k]['draws'])
    vals = []
    for pr in PAIRS + CTRL:
        m = masks.get((pr[0], pr[1], k))
        vals.append(sum(m) if m is not None else -1)
    print('%-5d %-18s %10d %10d %10d %10d' % (k, role, *vals))

print()
print('=== regions differing in BOTH same-structure dark->bright transitions ===')
for k in range(8):
    ma = masks.get((272, 273, k))
    mb = masks.get((274, 275, k))
    if ma is None or mb is None:
        continue
    both = bytearray(len(ma))
    for i in range(len(ma)):
        if ma[i] and mb[i]:
            both[i] = 1
    nb = sum(both)
    role = '%dx%d/d%d' % (info[272][k]['w'], info[272][k]['h'], info[272][k]['draws'])
    print('--- pos%d %s : intersect=%d bytes ---' % (k, role, nb))
    if nb == 0:
        continue
    for (s, e) in runs(both):
        # is this region also changing in the controls?
        ca = masks.get((272, 274, k))
        cb = masks.get((273, 275, k))
        na = sum(ca[s:e]) if ca else -1
        nbb = sum(cb[s:e]) if cb else -1
        print('    off 0x%05x..0x%05x guest 0x%x n=%-5d  ctrl(272->274)=%-5d ctrl(273->275)=%-5d' % (
            s, e, BASE + s, e - s, na, nbb))