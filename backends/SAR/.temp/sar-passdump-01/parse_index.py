# Parse a TOTK_VK_PASS_DUMP index.txt into a pass chain.
# Rule (verified earlier): a pass line is emitted at pass END, so the draw
# lines that FOLLOW pass line N belong to pass N+1.
import re
import sys
import io

PATH = sys.argv[1] if len(sys.argv) > 1 else 'index-f300.txt'

pass_re = re.compile(
    r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) '
    r'cleared (0x[0-9a-f]+|\d+) c0@(0x[0-9a-f]+)(?: d@(0x[0-9a-f]+))?')
draw_re = re.compile(r'^\s+draw prim (\d+) count (\d+)')
vs_re = re.compile(r'\bvs ([0-9a-f]{16})')
fs_re = re.compile(r'\bfs ([0-9a-f]{16})')
blend_re = re.compile(r'\bblend (0x[0-9a-f]+|\d+)')
ft_re = re.compile(r'\bft(\d+)=0x[0-9a-f]+\(fmt (0x[0-9a-f]+) (\d+)x(\d+)x\d+ target \d+ @(0x[0-9a-f]+)\)')
clear_re = re.compile(r'^\s+clear colour (\d+) mask (0x[0-9a-f]+) value ([0-9a-f,]+)')

lines = io.open(PATH, 'r', encoding='utf-8', errors='replace').read().splitlines()

passes = []   # dicts
pending = []  # draw lines waiting to be attached to the NEXT pass
cur_clears = []

for ln in lines:
    m = pass_re.match(ln)
    if m:
        p = {
            'idx': int(m.group(1)), 'w': int(m.group(2)), 'h': int(m.group(3)),
            'ncol': int(m.group(4)), 'dfmt': int(m.group(5)),
            'draws': int(m.group(6)), 'cleared': m.group(7),
            'c0': m.group(8), 'd': m.group(9),
            'drawlines': pending, 'clears': cur_clears,
        }
        passes.append(p)
        pending = []
        cur_clears = []
        continue
    if draw_re.match(ln):
        pending.append(ln)
        continue
    mc = clear_re.match(ln)
    if mc:
        cur_clears.append((mc.group(1), mc.group(2), mc.group(3)))

# validate draw attribution
print('=== pass table (draws attributed to the FOLLOWING pass line) ===')
print('pass   size        decl  attrib  match  cleared   c0@            depth@         blend(s)      vs(first16)   fs(first16)')
bad = 0
for p in passes:
    dl = p['drawlines']
    ok = 'OK' if len(dl) == p['draws'] else 'MISMATCH'
    if ok != 'OK':
        bad += 1
    blends = sorted(set(blend_re.search(d).group(1) for d in dl if blend_re.search(d)))
    vss = sorted(set(vs_re.search(d).group(1) for d in dl if vs_re.search(d)))
    fss = sorted(set(fs_re.search(d).group(1) for d in dl if fs_re.search(d)))
    print('p%04d  %4dx%-4d  %4d  %5d   %-8s %-9s %-14s %-14s %-13s %-13s %s' % (
        p['idx'], p['w'], p['h'], p['draws'], len(dl), ok, p['cleared'],
        p['c0'], p['d'] or '-', ','.join(blends) or '-',
        ','.join(vss)[:12] or '-', ','.join(fss)[:12] or '-'))
print('attribution mismatches: %d / %d passes' % (bad, len(passes)))
print('leftover draw lines after last pass: %d' % len(pending))

# build producer map: guest addr -> list of pass idx that wrote it as c0
print()
print('=== attachment chain (who wrote each pass input) ===')
prod = {}
for p in passes:
    prod.setdefault(p['c0'], []).append(p['idx'])

for p in passes:
    srcs = set()
    for d in p['drawlines']:
        for m in ft_re.finditer(d):
            srcs.add((int(m.group(1)), m.group(5), m.group(2), m.group(3), m.group(4)))
    parts = []
    for (slot, addr, fmt, w, h) in sorted(srcs):
        who = prod.get(addr)
        tag = ('p%04d' % who[-1]) if who else 'EXTERNAL'
        parts.append('ft%d@%s(%sx%s fmt%s)<-%s' % (slot, addr, w, h, fmt, tag))
    print('p%04d out c0@%s (%dx%d) inputs: %s' % (
        p['idx'], p['c0'], p['w'], p['h'], '; '.join(parts) or '(none)'))

# self-feedback check: does any pass read the address it writes?
print()
print('=== self-read / feedback check ===')
found = False
for p in passes:
    for d in p['drawlines']:
        for m in ft_re.finditer(d):
            if m.group(5) == p['c0']:
                print('p%04d READS ITS OWN TARGET c0@%s (ft%s)' % (p['idx'], p['c0'], m.group(1)))
                found = True
if not found:
    print('no pass reads its own colour target')

# distinct vs/fs programs used in this frame
print()
allvs = {}
allfs = {}
for p in passes:
    for d in p['drawlines']:
        mv = vs_re.search(d)
        mf = fs_re.search(d)
        if mv:
            allvs[mv.group(1)] = allvs.get(mv.group(1), 0) + 1
        if mf:
            allfs[mf.group(1)] = allfs.get(mf.group(1), 0) + 1
print('=== programs in frame (hash16 -> draw count) ===')
for k, v in sorted(allvs.items(), key=lambda x: -x[1]):
    print('VS %s  %d' % (k, v))
for k, v in sorted(allfs.items(), key=lambda x: -x[1]):
    print('FS %s  %d' % (k, v))