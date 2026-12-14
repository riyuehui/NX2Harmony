# Systematize ALL pass-probe reports in the run:
#  - identify the present pass (1920x1080, 1 draw)
#  - its flash/good target serial + address, input mean, output mean
#  - group flash frames by identical present output mean (frozen-image signature)
#  - how often the colour target is "NOT in the other frame"
import io
import re
from collections import defaultdict

L = io.open('log-f300b.txt', encoding='utf-8', errors='replace').read().splitlines()
hdr = re.compile(r'pass probe, flash frame (\d+) \((\d+) passes probed\) vs the good frame (\d+) \((\d+)\)')
passline = re.compile(r'^\[nvn-vk\]\s+pass\s+(\d+) \(good\s+(\d+)\): (\d+)x(\d+) fmt (0x[0-9a-f]+), (\d+) draws \(good (\d+)\): mean ([\d.eE+-]+) bad (\d+), good ([\d.eE+-]+)')
serial = re.compile(r'target serial flash (\d+), good (\d+)')
ctarget = re.compile(r'colour target (0x[0-9a-f]+): (.*)$')
inmean = re.compile(r'input content sampled:.*?\[(0x[0-9a-f]+) mean ([\d.eE+-]+)')

reports = []
cur = None; cp = None; side = None
for i, ln in enumerate(L):
    m = hdr.search(ln)
    if m:
        cur = {'line': i+1, 'flash': int(m.group(1)), 'good': int(m.group(3)), 'passes': []}
        reports.append(cur); cp = None; side = None
        continue
    if cur is None: continue
    mp = passline.match(ln)
    if mp:
        cp = {'pass': int(mp.group(1)), 'w': int(mp.group(3)), 'h': int(mp.group(4)),
              'draws': int(mp.group(6)), 'mean': float(mp.group(8)), 'goodmean': float(mp.group(10)),
              'serial': None, 'ct': {}, 'inmean': {}}
        cur['passes'].append(cp); side = 'flash'
        continue
    if cp is None: continue
    if 'flash: fs' in ln or 'flash: vs' in ln: side = 'flash'
    elif 'good : fs' in ln or 'good : vs' in ln: side = 'good'
    ms = serial.search(ln)
    if ms: cp['serial'] = (int(ms.group(1)), int(ms.group(2)))
    mc = ctarget.search(ln)
    if mc and side: cp['ct'][side] = (mc.group(1), mc.group(2))
    mi = inmean.search(ln)
    if mi and side: cp['inmean'][side] = float(mi.group(2))

print('total reports: %d' % len(reports))
print()
print('=== present pass (1920x1080, 1 draw) per report ===')
print('flash  good  | out_flash out_good ratio | serial(f/g) | in_flash in_good | target flash / good')
pres = []
for r in reports:
    for p in r['passes']:
        if p['w'] == 1920 and p['h'] == 1080 and p['draws'] == 1:
            sf = p['serial']
            tf = p['ct'].get('flash', ('-', ''))[0]
            tg = p['ct'].get('good', ('-', ''))[0]
            inf = p['inmean'].get('flash')
            ing = p['inmean'].get('good')
            print('%5d %5d |  %.4f   %.4f  %5.3f | %s | %s %s | %s / %s' % (
                r['flash'], r['good'], p['mean'], p['goodmean'],
                p['mean']/p['goodmean'] if p['goodmean'] else 0,
                ('%d/%d' % sf) if sf else '-',
                ('%.4f' % inf) if inf is not None else '  -   ',
                ('%.4f' % ing) if ing is not None else '  -   ',
                tf, tg))
            pres.append((r['flash'], r['good'], p['mean'], p['goodmean'], sf, tf, tg, inf, ing, p))

print()
print('=== group flash frames by IDENTICAL present output mean ===')
g = defaultdict(list)
for f, gd, m, gm, sf, tf, tg, inf, ing, p in pres:
    g[round(m, 4)].append(f)
for m, fs in sorted(g.items()):
    if len(fs) > 1:
        print('present output mean %.4f  at flash frames %s' % (m, fs))

print()
print('=== target serial pattern on the present pass ===')
cnt = defaultdict(int)
for f, gd, m, gm, sf, tf, tg, inf, ing, p in pres:
    cnt[sf] += 1
for k, v in sorted(cnt.items(), key=lambda x: -x[1]):
    print('serial(flash/good)=%s : %d reports' % (k, v))

print()
print('=== "NOT in the other frame" colour target occurrences ===')
n_not = 0; n_tot = 0; examples = []
for f, gd, m, gm, sf, tf, tg, inf, ing, p in pres:
    for side in ('flash', 'good'):
        if side in p['ct']:
            n_tot += 1
            if 'NOT in the other frame' in p['ct'][side][1]:
                n_not += 1
                if len(examples) < 4:
                    examples.append((f, side, p['ct'][side]))
print('%d of %d present-pass colour targets are NOT in the other frame' % (n_not, n_tot))
for f, side, ct in examples:
    print('  frame %d %s: %s -> %s' % (f, side, ct[0], ct[1]))

print()
print('=== identity check: present input mean == output mean ? ===')
nf = [0, 0]; ng = [0, 0]
for f, gd, m, gm, sf, tf, tg, inf, ing, p in pres:
    if inf is None or ing is None: continue
    idf = abs(inf - m) < 1e-4
    idg = abs(ing - gm) < 1e-4
    nf[0 if idf else 1] += 1
    ng[0 if idg else 1] += 1
    print('flash %5d: flash-side %s (in %.4f out %.4f)   good-side %s (in %.4f out %.4f)' % (
        f, 'IDENTITY' if idf else 'differs ', inf, m, 'IDENTITY' if idg else 'differs ', ing, gm))
print()
print('flash side: %d identity / %d differs' % (nf[0], nf[1]))
print('good  side: %d identity / %d differs' % (ng[0], ng[1]))