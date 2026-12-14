"""Does the FS-variant / fp_c3[9] gain mechanism explain the other brightness jumps?

F1526 pass 7 is a full-screen composite: the flash frame uses FS 793af3323431348c, which
reads fp_c3[9] (bytes 144..159) and multiplies RGB by (1 + c3[9].x + c3[9].{x,y,z}); the good
frame uses FS b6f9a30612be37f9, which does not read c3[9] at all. c3[9] was (1,1,1,0) vs
(0,0,0,0), i.e. RGB x3 before UNORM clamping, measured as x2.29 on the stored target.

This scans every report for (a) passes whose FS program differs between the two frames and
(b) uniform differences landing in bytes 144..159, to see how far that mechanism generalises.

Usage: python fs_variant_scan.py LOG
"""
import re
import sys
from collections import Counter
from pathlib import Path

header_re = re.compile(
    r"pass probe, flash frame (\d+) \((\d+) passes probed\) vs the good frame (\d+) \((\d+)\)")
pass_re = re.compile(
    r"pass\s+(\d+) \(good\s+(\d+)\): (\d+)x(\d+) fmt (0x[0-9a-f]+), "
    r"(\d+) draws \(good (\d+)\): mean ([0-9.eE+-]+) bad (\d+), good ([0-9.eE+-]+) bad (\d+)")
fs_re = re.compile(r"(flash|good)\s*:\s*fs ([0-9a-f]{16})")
diff_re = re.compile(r"(vs|fs) (uniform|storage) (\d+) \((0x[0-9a-f]+), (\d+) bytes probed\) "
                     r"differs from byte (\d+); flash/good floats at \d+: (.*)$")


def main(argv):
    lines = Path(argv[0]).read_text(encoding='utf-8', errors='replace').splitlines()
    rows = []
    cur = None
    frame = good = None
    side = None
    for ln in lines:
        hm = header_re.search(ln)
        if hm:
            frame, good = int(hm.group(1)), int(hm.group(3))
            cur = None
            continue
        pm = pass_re.search(ln)
        if pm:
            cur = {'frame': frame, 'good': good, 'pass': int(pm.group(1)),
                   'gp': int(pm.group(2)), 'w': int(pm.group(3)), 'h': int(pm.group(4)),
                   'draws': int(pm.group(6)), 'gdraws': int(pm.group(7)),
                   'mean': float(pm.group(8)), 'gmean': float(pm.group(10)),
                   'fs': None, 'gfs': None, 'diffs': []}
            rows.append(cur)
            side = None
            continue
        if cur is None:
            continue
        fm = fs_re.search(ln)
        if fm:
            side = fm.group(1)
            cur['fs' if side == 'flash' else 'gfs'] = fm.group(2)
            continue
        dm = diff_re.search(ln)
        if dm and side:
            vals = dm.group(7).split()
            pairs = []
            for v in vals:
                if '/' in v:
                    a, b = v.split('/', 1)
                    pairs.append((a, b))
            cur['diffs'].append({'side': side, 'stage': dm.group(1), 'kind': dm.group(2),
                                 'reg': int(dm.group(3)), 'addr': dm.group(4),
                                 'byte': int(dm.group(6)), 'pairs': pairs})

    print('passes in reports: %d' % len(rows))
    fs_diff = [r for r in rows if r['fs'] and r['gfs'] and r['fs'] != r['gfs']]
    print('passes whose FS program differs between frames: %d' % len(fs_diff))
    cnt = Counter((r['fs'], r['gfs']) for r in fs_diff)
    print('\n== FS variant pairs (flash -> good) ==')
    for (a, b), n in cnt.most_common():
        print('  %s -> %s   x%d' % (a, b, n))

    print('\n== passes with a differing FS ==')
    print('frame(good)    pass  size       draws f/g    mean f/g       ratio  fs flash/good')
    for r in fs_diff:
        ratio = r['mean'] / r['gmean'] if r['gmean'] else float('inf')
        print('F%-5d(%-5d)  %2d   %4dx%-4d  %4d/%-4d   %.4f/%.4f  %6s  %s/%s'
              % (r['frame'], r['good'], r['pass'], r['w'], r['h'], r['draws'], r['gdraws'],
                 r['mean'], r['gmean'], ('%.2f' % ratio) if ratio != float('inf') else 'inf',
                 r['fs'], r['gfs']))

    print('\n== uniform differences touching bytes 144..159 (fp_c3[9]) ==')
    hit = 0
    for r in rows:
        for d in r['diffs']:
            start = d['byte']
            end = start + 4 * len(d['pairs'])
            if start < 160 and end > 144:
                hit += 1
                ratio = r['mean'] / r['gmean'] if r['gmean'] else float('inf')
                print('F%-5d(%-5d) pass %2d x%-5s %s %s %d @%s byte %d: %s'
                      % (r['frame'], r['good'], r['pass'],
                         ('%.2f' % ratio) if ratio != float('inf') else 'inf',
                         d['stage'], d['kind'], d['reg'], d['addr'], start,
                         ' '.join('%s/%s' % p for p in d['pairs'])))
    print('total: %d' % hit)

    print('\n== first divergent pass per report (where the jump is introduced) ==')
    byrep = {}
    for r in rows:
        byrep.setdefault((r['frame'], r['good']), []).append(r)
    for (f, g), ps in byrep.items():
        first = ps[0]
        ratio = first['mean'] / first['gmean'] if first['gmean'] else float('inf')
        print('F%-5d(%-5d) first pass %2d  draws %d/%d  x%s  fs %s/%s%s'
              % (f, g, first['pass'], first['draws'], first['gdraws'],
                 ('%.2f' % ratio) if ratio != float('inf') else 'inf',
                 first['fs'], first['gfs'],
                 '   <-- FS DIFFERS' if first['fs'] != first['gfs'] else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))