# Compact extraction of every pass-probe report: which passes differ, by how much,
# and what each differing pass reads / which earlier pass wrote its target.
import io
import re
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'log-base.txt'
lines = io.open(PATH, 'r', encoding='utf-8', errors='replace').read().splitlines()

hdr = re.compile(r'pass probe, flash frame (\d+) \((\d+) passes probed\) vs the good frame (\d+) \((\d+)\)')
ps = re.compile(r'^\[nvn-vk\]\s+pass\s+(\d+) \(good\s+(\d+)\): (\d+)x(\d+) fmt (0x[0-9a-f]+), '
                r'(\d+) draws \(good (\d+)\): mean ([-\d.einfna]+) bad (\d+), good ([-\d.einfna]+) bad (\d+)')
reads = re.compile(r'(flash|good): fs ([0-9a-f]{16}).*?reads \[(.*?)\]')
tgt = re.compile(r'colour target (0x[0-9a-f]+): (.*?)(?:; depth|$)')
reg = re.compile(r'sample region (.*?) \(same in both\); target serial flash (\d+), good (\d+)')

reports = []
cur = None
side = None
for ln in lines:
    m = hdr.search(ln)
    if m:
        cur = {'flash': int(m.group(1)), 'good': int(m.group(3)),
               'np_f': int(m.group(2)), 'np_g': int(m.group(4)), 'passes': []}
        reports.append(cur)
        continue
    if cur is None:
        continue
    mp = ps.match(ln)
    if mp:
        cur['passes'].append({
            'pf': int(mp.group(1)), 'pg': int(mp.group(2)),
            'w': int(mp.group(3)), 'h': int(mp.group(4)), 'fmt': mp.group(5),
            'df': int(mp.group(6)), 'dg': int(mp.group(7)),
            'mf': mp.group(8), 'mg': mp.group(10), 'sides': {}})
        side = None
        continue
    if cur['passes']:
        p = cur['passes'][-1]
        mr = reads.search(ln)
        if mr:
            p['sides'][mr.group(1)] = {'fs': mr.group(2), 'reads': mr.group(3)}
        mt = tgt.search(ln)
        if mt and 'tgt' not in p:
            p['tgt'] = mt.group(2)
        mg = reg.search(ln)
        if mg and 'reg' not in p:
            p['reg'] = (mg.group(2), mg.group(3))


def fnum(s):
    try:
        return float(s)
    except ValueError:
        return float('nan')


print('total reports: %d' % len(reports))
print()
for r in reports:
    print('=== flash %d vs good %d  (%d/%d passes probed, %d differ) ===' % (
        r['flash'], r['good'], r['np_f'], r['np_g'], len(r['passes'])))
    for p in r['passes']:
        mf, mg = fnum(p['mf']), fnum(p['mg'])
        ratio = (mf / mg) if (mg == mg and mg != 0 and mf == mf) else float('nan')
        fs_f = p['sides'].get('flash', {}).get('fs', '-')[:12]
        fs_g = p['sides'].get('good', {}).get('fs', '-')[:12]
        same_fs = 'SAME' if fs_f == fs_g else 'DIFF'
        print('  pass %2d/%-2d %4dx%-4d draws %4d/%-4d mean %.4f vs %.4f  ratio %.3f  fs %s' % (
            p['pf'], p['pg'], p['w'], p['h'], p['df'], p['dg'], mf, mg, ratio, same_fs))
        if 'reg' in p:
            print('        target serial flash %s good %s' % p['reg'])
        if 'tgt' in p:
            print('        target: %s' % p['tgt'][:150])
        for sd in ('flash', 'good'):
            if sd in p['sides']:
                print('        %-5s reads: %s' % (sd, p['sides'][sd]['reads'][:220]))
    print()