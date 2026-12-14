# Decisive test: across the 67xx "flash" frames whose output mean is frozen
# (~0.52-0.54) while the reference side varies, are the bound uniform bytes and
# the input texture serials IDENTICAL?  If yes, the same stale inputs were served
# on every one of those frames.
import io
import re

L = io.open('log-f300b.txt', encoding='utf-8', errors='replace').read().splitlines()
hdr = re.compile(r'pass probe, flash frame (\d+) \((\d+) passes probed\) vs the good frame (\d+)')
passline = re.compile(r'^\[nvn-vk\]\s+pass\s+(\d+) \(good\s+(\d+)\): (\d+)x(\d+) fmt (0x[0-9a-f]+), (\d+) draws \(good (\d+)\): mean ([\d.eE+-]+) bad (\d+), good ([\d.eE+-]+)')
uni = re.compile(r'(vs|fs) uniform (\d+) \((0x[0-9a-f]+), (\d+) bytes(?: probed)?\): (.*)$')
reads = re.compile(r'reads \[(.*)\]')

reports = {}
cur = None; curpass = None; side = None
for i, ln in enumerate(L):
    m = hdr.search(ln)
    if m:
        cur = {'line': i+1, 'flash': int(m.group(1)), 'good': int(m.group(3)), 'passes': {}}
        reports[cur['flash']] = cur
        curpass = None; side = None
        continue
    if cur is None: continue
    mp = passline.match(ln)
    if mp:
        curpass = {'pass': int(mp.group(1)), 'w': int(mp.group(3)), 'h': int(mp.group(4)),
                   'draws': int(mp.group(6)), 'mean': float(mp.group(8)), 'goodmean': float(mp.group(10)),
                   'flash': {}, 'good': {}, 'reads': {}}
        cur['passes'][curpass['pass']] = curpass
        side = 'flash'
        continue
    if curpass is None: continue
    if 'flash: fs' in ln or 'flash: vs' in ln: side = 'flash'
    elif 'good : fs' in ln or 'good : vs' in ln: side = 'good'
    mr = reads.search(ln)
    if mr and side: curpass['reads'][side] = mr.group(1)
    mu = uni.search(ln)
    if mu and side:
        key = (mu.group(1), int(mu.group(2)), mu.group(3), int(mu.group(4)))
        curpass[side].setdefault(key, []).append(mu.group(5).strip())

TARGET = [6719, 6726, 6728, 6733, 6744, 6748]
avail = [f for f in TARGET if f in reports]
print('frames with reports: %s' % avail)
print()
print('=== per-frame pass means (flash / good) ===')
for f in avail:
    r = reports[f]
    print('frame %d (vs %d), line %d' % (f, r['good'], r['line']))
    for k, p in sorted(r['passes'].items()):
        print('   p%-2d %4dx%-4d draws %-4d  flash %.4f  good %.4f  ratio %.3f' % (
            k, p['w'], p['h'], p['draws'], p['mean'], p['goodmean'],
            p['mean']/p['goodmean'] if p['goodmean'] else 0))

common = set(reports[avail[0]]['passes'])
for f in avail[1:]:
    common &= set(reports[f]['passes'])
print()
print('common differing passes across all: %s' % sorted(common))

for p in sorted(common):
    print()
    print('=== pass %d : flash-side uniform signature across frames ===' % p)
    base = None
    for f in avail:
        pp = reports[f]['passes'][p]
        sig = tuple((k, tuple(pp['flash'][k])) for k in sorted(pp['flash']))
        if base is None:
            base = sig
            print('frame %d: BASELINE (%d uniform buffers)' % (f, len(sig)))
        else:
            print('frame %d: %s' % (f, 'IDENTICAL to baseline' if sig == base else 'DIFFERS'))
            if sig != base:
                bk = dict(base)
                for k, v in sig:
                    if k not in bk:
                        print('    only here: %s' % (k,))
                    elif bk[k] != v:
                        print('    %s' % (k,))
                        print('      base: %s' % (bk[k],))
                        print('      this: %s' % (v,))
    print('  input textures (flash side):')
    for f in avail:
        print('    frame %d: %s' % (f, reports[f]['passes'][p]['reads'].get('flash', '(none)')))