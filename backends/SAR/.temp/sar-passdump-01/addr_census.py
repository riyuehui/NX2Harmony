# Per-frame address census: present target, ping-pong colour targets, shadow
# target, additive-quad vertex buffers, and the 2048^2 sampled textures.
# Looks for alternation / anomalies correlated with flicker frames.
import re
import sys
import io
from collections import Counter, defaultdict

PATH = sys.argv[1] if len(sys.argv) > 1 else 'f345_index.txt'
FLICKER = {298, 299}

pass_re = re.compile(
    r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) '
    r'cleared (0x[0-9a-f]+|\d+) c0@(0x[0-9a-f]+)(?: d@(0x[0-9a-f]+))?')
draw_re = re.compile(r'^\s+draw prim (\d+) count (\d+)')
frame_re = re.compile(r'^== frame (\d+)')
addr_re = re.compile(r'@0x([0-9a-f]+)')
ft_re = re.compile(r'ft\d+=0x[0-9a-f]+\(fmt (0x[0-9a-f]+) (\d+)x(\d+)x\d+ target \d+ @0x([0-9a-f]+)\)')
vs_re = re.compile(r'\bvs ([0-9a-f]{16})')
blend_re = re.compile(r'\bblend (0x[0-9a-f]+|\d+)')

frames, cur = [], None
for ln in io.open(PATH, 'r', encoding='utf-8', errors='replace'):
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

rows = []
for fno, lines in frames:
    passes, pending = [], []
    for ln in lines:
        m = pass_re.match(ln)
        if m:
            passes.append((m, pending))
            pending = []
            continue
        if draw_re.match(ln):
            pending.append(ln)
    present = None
    shadow = None
    targets = Counter()
    quads = []
    tex2048 = []
    for m, dl in passes:
        w, h, dr = int(m.group(2)), int(m.group(3)), int(m.group(6))
        c0 = m.group(8)
        targets[(w, h, c0)] += 1
        if w == 1920 and h == 1080:
            present = c0
        if w == 4096:
            shadow = c0
        for d in dl:
            vm = vs_re.search(d)
            bm = blend_re.search(d)
            if (vm and vm.group(1).startswith('e80556c390d8') and dr <= 3
                    and bm and bm.group(1) == '0x1' and w == 1280):
                am = addr_re.search(d)
                quads.append(am.group(1) if am else '?')
            for fm in ft_re.finditer(d):
                if fm.group(2) == '2048':
                    tex2048.append(fm.group(4))
    rows.append((fno, len(passes), present, shadow, quads, sorted(set(tex2048)), targets))

print('=== per-frame address census ===')
print('%-5s %-3s %-6s %-14s %-14s %-26s %s' % (
    'frame', 'np', 'flk', 'present c0', 'shadow c0', 'add-quad vertex addrs', '2048 tex'))
for (fno, np_, pres, shad, quads, tex, tg) in rows:
    print('%-5d %-3d %-6s %-14s %-14s %-26s %s' % (
        fno, np_, 'FLK' if fno in FLICKER else '', pres or '-', shad or '-',
        ','.join(quads) or '-', ','.join(t[2:] for t in tex) or '-'))

print()
print('=== distinct values ===')
for label, idx in (('present', 2), ('shadow', 3)):
    c = Counter(r[idx] for r in rows)
    print('%s targets: %s' % (label, dict(c)))
qc = Counter(tuple(r[4]) for r in rows)
print('quad vertex addr tuples: %s' % dict(qc))
tc = Counter(tuple(r[5]) for r in rows)
print('2048 tex tuples: %s' % dict(tc))

# alternation check on present target
print()
print('=== present target alternation ===')
seq = [(r[0], r[2]) for r in rows if r[2]]
runs = []
prev = None
for fno, a in seq:
    if a != prev:
        runs.append([fno, fno, a])
        prev = a
    else:
        runs[-1][1] = fno
print('switches: %d over %d frames' % (len(runs), len(seq)))
for (s, e, a) in runs:
    print('  frames %d..%d (%d) -> %s%s' % (
        s, e, e - s + 1, a, '   << contains FLICKER' if any(f in FLICKER for f in range(s, e + 1)) else ''))