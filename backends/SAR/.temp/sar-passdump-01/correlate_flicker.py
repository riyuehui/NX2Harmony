# Correlate per-frame pass structure with the flicker frames reported in the log.
# Index-only dump (huge minw) covers frames 250-345, so drift cannot matter.
import re
import sys
import io
from collections import Counter, defaultdict

PATH = sys.argv[1] if len(sys.argv) > 1 else 'f345_index.txt'
FLICKER = set(int(x) for x in sys.argv[2].split(',')) if len(sys.argv) > 2 else {298, 299}

pass_re = re.compile(
    r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) '
    r'cleared (0x[0-9a-f]+|\d+) c0@(0x[0-9a-f]+)(?: d@(0x[0-9a-f]+))?')
draw_re = re.compile(r'^\s+draw prim (\d+) count (\d+)')
vs_re = re.compile(r'\bvs ([0-9a-f]{16})')
fs_re = re.compile(r'\bfs ([0-9a-f]{16})')
blend_re = re.compile(r'\bblend (0x[0-9a-f]+|\d+)')
frame_re = re.compile(r'^== frame (\d+)')

frames = []
cur = None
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


def parse(lines):
    passes, pending = [], []
    for ln in lines:
        m = pass_re.match(ln)
        if m:
            passes.append({'idx': int(m.group(1)), 'w': int(m.group(2)),
                           'h': int(m.group(3)), 'draws': int(m.group(6)),
                           'cleared': m.group(7), 'c0': m.group(8),
                           'drawlines': pending})
            pending = []
            continue
        if draw_re.match(ln):
            pending.append(ln)
    return passes


def sig(p):
    dl = p['drawlines']
    b = ','.join(sorted(set(blend_re.search(d).group(1) for d in dl if blend_re.search(d)))) or '-'
    v = ','.join(sorted(set(vs_re.search(d).group(1)[:12] for d in dl if vs_re.search(d)))) or '-'
    f = ','.join(sorted(set(fs_re.search(d).group(1)[:12] for d in dl if fs_re.search(d)))) or '-'
    return '%dx%d/d%d/%s/v%s/f%s' % (p['w'], p['h'], p['draws'], b, v, f)


data = {}
mismatch = 0
for fno, lines in frames:
    ps = parse(lines)
    mismatch += sum(1 for p in ps if len(p['drawlines']) != p['draws'])
    data[fno] = ps

nos = sorted(data)
print('frames parsed: %d (%d..%d), attribution mismatches: %d' % (
    len(nos), nos[0], nos[-1], mismatch))
print('flicker frames requested: %s' % sorted(FLICKER))
print()

# 1. pass-count distribution, split by flicker membership
cnt_all = Counter(len(data[f]) for f in nos)
cnt_fl = Counter(len(data[f]) for f in nos if f in FLICKER)
cnt_ok = Counter(len(data[f]) for f in nos if f not in FLICKER)
print('=== pass count per frame ===')
print('%-6s %-10s %-10s %-10s' % ('passes', 'all', 'flicker', 'clean'))
for k in sorted(set(cnt_all) | set(cnt_fl) | set(cnt_ok)):
    print('%-6d %-10d %-10d %-10d' % (k, cnt_all.get(k, 0), cnt_fl.get(k, 0), cnt_ok.get(k, 0)))
print()

# 2. the additive fullscreen quad (suspect): present per frame?
print('=== additive 1280x720 1-draw pass (blend 0x1) presence ===')
hit = []
for f in nos:
    ids = [p['idx'] for p in data[f]
           if p['w'] == 1280 and p['h'] == 720 and p['draws'] == 1
           and any(blend_re.search(d) and blend_re.search(d).group(1) == '0x1'
                   for d in p['drawlines'])]
    if ids:
        hit.append(f)
    if f in FLICKER or (min(nos) <= f <= max(nos) and abs(f - 298) <= 6):
        print('frame %3d  passes=%2d  add1=%s  %s' % (
            f, len(data[f]), ids or 'NONE', '<< FLICKER' if f in FLICKER else ''))
print('frames with add1: %d / %d' % (len(hit), len(nos)))
fl_with = [f for f in hit if f in FLICKER]
cl_with = [f for f in hit if f not in FLICKER]
print('  flicker frames with add1: %s' % fl_with)
print('  clean   frames with add1: %d' % len(cl_with))
print()

# 3. structural signature grouping: which signatures occur only on flicker frames
print('=== frame structure signatures (pass signature sequence) ===')
groups = defaultdict(list)
for f in nos:
    key = tuple(sig(p) for p in data[f])
    groups[key].append(f)
print('distinct structures: %d' % len(groups))
for key, fs in sorted(groups.items(), key=lambda x: -len(x[1])):
    nfl = sum(1 for f in fs if f in FLICKER)
    tag = 'FLICKER-ONLY' if nfl == len(fs) and nfl else (
        'MIXED' if nfl else 'clean')
    print('--- %d frames (%s), flicker %d: %s' % (
        len(fs), tag, nfl, fs if len(fs) <= 20 else str(fs[:10]) + '...'))
    for s in key:
        print('      %s' % s)
print()

# 4. detail dump for flicker frames and immediate neighbours
print('=== detail: flicker frames and neighbours ===')
focus = sorted(set(list(FLICKER) + [f for f in FLICKER for f in (f - 1, f + 1)]))
for f in focus:
    if f not in data:
        continue
    print('--- frame %d %s : %d passes ---' % (
        f, '<< FLICKER' if f in FLICKER else '', len(data[f])))
    for p in data[f]:
        print('  p%04d %s cleared=%s c0@%s' % (p['idx'], sig(p), p['cleared'], p['c0']))