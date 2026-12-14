# Compare pass-probe reports across frames: are the "flash" frames that share an
# identical brightness also identical in their bound uniform bytes / addresses?
# If yes -> the same render inputs were served twice (stale / repeated frame).
import io
import re
import sys

L = io.open('log-f300b.txt', encoding='utf-8', errors='replace').read().splitlines()

hdr = re.compile(r'pass probe, flash frame (\d+) \((\d+) passes probed\) vs the good frame (\d+)')
passline = re.compile(r'^\[nvn-vk\]\s+pass\s+(\d+) \(good\s+(\d+)\): (\d+)x(\d+) fmt (0x[0-9a-f]+), (\d+) draws \(good (\d+)\): mean ([\d.eE+-]+) bad (\d+), good ([\d.eE+-]+)')
uni = re.compile(r'(vs|fs) uniform (\d+) \((0x[0-9a-f]+), (\d+) bytes(?: probed)?\): (.*)$')
reads = re.compile(r'reads \[(.*)\]')

reports = []
cur = None
curpass = None
side = None
for i, ln in enumerate(L):
    m = hdr.search(ln)
    if m:
        cur = {'line': i + 1, 'flash': int(m.group(1)), 'good': int(m.group(3)), 'passes': {}}
        reports.append(cur)
        curpass = None
        side = None
        continue
    if cur is None:
        continue
    mp = passline.match(ln)
    if mp:
        curpass = {'pass': int(mp.group(1)), 'w': int(mp.group(3)), 'h': int(mp.group(4)),
                   'draws': int(mp.group(6)), 'mean': float(mp.group(8)), 'goodmean': float(mp.group(10)),
                   'flash': {}, 'good': {}, 'reads': {}}
        cur['passes'][curpass['pass']] = curpass
        side = 'flash'
        continue
    if curpass is None:
        continue
    if 'flash: fs' in ln or 'flash: vs' in ln:
        side = 'flash'
    elif 'good : fs' in ln or 'good : vs' in ln:
        side = 'good'
    mr = reads.search(ln)
    if mr and side:
        curpass['reads'][side] = mr.group(1)
    mu = uni.search(ln)
    if mu and side:
        key = (mu.group(1), int(mu.group(2)), mu.group(3), int(mu.group(4)))
        vals = mu.group(5).strip()
        curpass[side].setdefault(key, []).append(vals)

print('=== reports found ===')
for r in reports:
    ps = r['passes']
    print('line %5d  flash %5d vs good %5d   differing passes: %s' % (
        r['line'], r['flash'], r['good'],
        ', '.join('p%d(%.4f/%.4f=%.3fx)' % (k, v['mean'], v['goodmean'],
                  v['mean'] / v['goodmean'] if v['goodmean'] else 0) for k, v in sorted(ps.items()))))

# brightness values from the detector
br = {}
for ln in L:
    m = re.search(r'bright flash at frame (\d+) \(after frame (\d+); brightness ([\d.]+), before it ([\d.]+)\)', ln)
    if m:
        br[int(m.group(1))] = (float(m.group(3)), float(m.group(4)))

print()
print('=== group flash frames by identical brightness ===')
groups = {}
for f, (b, before) in br.items():
    groups.setdefault(b, []).append(f)
for b, fs in sorted(groups.items()):
    if len(fs) > 1:
        print('brightness %.1f repeated at frames %s' % (b, fs))

def sig(r, pnum):
    p = r['passes'].get(pnum)
    if not p:
        return None
    out = []
    for k in sorted(p['flash']):
        out.append((k, tuple(p['flash'][k])))
    return tuple(out)

print()
print('=== cross-report uniform signature equality (flash side) ===')
byframe = {r['flash']: r for r in reports}
for b, fs in sorted(groups.items()):
    if len(fs) < 2:
        continue
    avail = [f for f in fs if f in byframe]
    if len(avail) < 2:
        print('brightness %.1f frames %s: reports available for %s' % (b, fs, avail))
        continue
    print('brightness %.1f  comparing frames %s' % (b, avail))
    common = set(byframe[avail[0]]['passes'])
    for f in avail[1:]:
        common &= set(byframe[f]['passes'])
    for p in sorted(common):
        sigs = [sig(byframe[f], p) for f in avail]
        same = all(s == sigs[0] for s in sigs)
        print('  pass %d: uniform signatures %s' % (p, 'IDENTICAL' if same else 'DIFFER'))
        if not same:
            for f, s in zip(avail, sigs):
                print('    frame %d: %s' % (f, s))

print()
print('=== reads (input textures) per differing pass, flash vs good ===')
for r in reports[:6]:
    for k, p in sorted(r['passes'].items()):
        rf = p['reads'].get('flash', '')
        rg = p['reads'].get('good', '')
        print('frame %d pass %d: reads %s' % (r['flash'], k, 'SAME' if rf == rg else 'DIFFER'))
        if rf != rg:
            print('   flash: %s' % rf)
            print('   good : %s' % rg)