# Parse a multi-frame TOTK_VK_PASS_DUMP index.txt (range mode) into per-frame
# pass chains, then align passes across frames by (size, draws, vs) role.
# Rule (verified earlier): a pass line is emitted at pass END, so the draw
# lines that FOLLOW pass line N belong to pass N+1.
import re
import sys
import io

PATH = sys.argv[1] if len(sys.argv) > 1 else 'f3fr_index.txt'

pass_re = re.compile(
    r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) '
    r'cleared (0x[0-9a-f]+|\d+) c0@(0x[0-9a-f]+)(?: d@(0x[0-9a-f]+))?')
draw_re = re.compile(r'^\s+draw prim (\d+) count (\d+)')
vs_re = re.compile(r'\bvs ([0-9a-f]{16})')
fs_re = re.compile(r'\bfs ([0-9a-f]{16})')
blend_re = re.compile(r'\bblend (0x[0-9a-f]+|\d+)')
ft_re = re.compile(r'\bft(\d+)=0x[0-9a-f]+\(fmt (0x[0-9a-f]+) (\d+)x(\d+)x\d+ target \d+ @(0x[0-9a-f]+)\)')
frame_re = re.compile(r'^== frame (\d+)')

raw = io.open(PATH, 'r', encoding='utf-8', errors='replace').read().splitlines()

# split into frames
frames = []   # (frameno, [lines])
cur = None
for ln in raw:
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
    passes = []
    pending = []
    for ln in lines:
        m = pass_re.match(ln)
        if m:
            passes.append({
                'idx': int(m.group(1)), 'w': int(m.group(2)), 'h': int(m.group(3)),
                'draws': int(m.group(6)), 'cleared': m.group(7),
                'c0': m.group(8), 'd': m.group(9), 'drawlines': pending,
            })
            pending = []
            continue
        if draw_re.match(ln):
            pending.append(ln)
    return passes, pending


def summarise(p):
    dl = p['drawlines']
    blends = sorted(set(blend_re.search(d).group(1) for d in dl if blend_re.search(d)))
    vss = sorted(set(vs_re.search(d).group(1) for d in dl if vs_re.search(d)))
    fss = sorted(set(fs_re.search(d).group(1) for d in dl if fs_re.search(d)))
    return blends, vss, fss


allframes = []
for fno, lines in frames:
    passes, leftover = parse(lines)
    allframes.append((fno, passes))
    bad = sum(1 for p in passes if len(p['drawlines']) != p['draws'])
    print('=== frame %d : %d passes, attribution mismatches %d, leftover draws %d ===' % (
        fno, len(passes), bad, len(leftover)))
    print('pass   size        draws cleared   c0@            blend      vs(first12)  fs(first12)')
    for p in passes:
        blends, vss, fss = summarise(p)
        print('p%04d  %4dx%-4d  %5d %-9s %-14s %-10s %-12s %s' % (
            p['idx'], p['w'], p['h'], p['draws'], p['cleared'], p['c0'],
            ','.join(blends) or '-', (vss[0][:12] if vss else '-'),
            (fss[0][:12] if fss else '-')))
    # chain
    prod = {}
    for p in passes:
        prod.setdefault(p['c0'], []).append(p['idx'])
    print('  -- inputs --')
    for p in passes:
        srcs = set()
        for d in p['drawlines']:
            for m in ft_re.finditer(d):
                srcs.add((int(m.group(1)), m.group(5), m.group(3), m.group(4)))
        parts = []
        for (slot, addr, w, h) in sorted(srcs):
            who = prod.get(addr)
            tag = ('p%04d' % who[-1]) if who else 'EXTERNAL'
            parts.append('ft%d@%s(%sx%s)<-%s' % (slot, addr, w, h, tag))
        print('  p%04d <- %s' % (p['idx'], '; '.join(parts) or '(none)'))
    # self read
    for p in passes:
        for d in p['drawlines']:
            for m in ft_re.finditer(d):
                if m.group(5) == p['c0']:
                    print('  !! p%04d READS OWN TARGET %s' % (p['idx'], p['c0']))
    print()

# cross-frame alignment by role
print('=== cross-frame pass alignment (role = size + draws + vs) ===')
roles = {}
for fno, passes in allframes:
    for p in passes:
        blends, vss, fss = summarise(p)
        key = (p['w'], p['h'], p['draws'], vss[0] if vss else '-', fss[0] if fss else '-')
        roles.setdefault(key, []).append((fno, p['idx'], p['c0']))
for key, lst in sorted(roles.items(), key=lambda x: x[1][0][1]):
    w, h, dr, vs, fs = key
    if len(lst) == len(allframes):
        tag = 'ALL-FRAMES'
    else:
        tag = 'partial(%d/%d)' % (len(lst), len(allframes))
    print('%4dx%-4d draws=%-4d vs=%s fs=%s  %s' % (w, h, dr, vs[:12], fs[:12], tag))
    for (fno, idx, c0) in lst:
        print('    frame %d  p%04d  c0@%s' % (fno, idx, c0))