"""Is "unexplained brightness jump" just "the probe cannot see enough of the pass"?

F1526 pass 7 is the one jump we fully explained: 1 draw, 1 buffer probed, FS variant plus
fp_c3[9] gain. Every other big jump (F1131 p2 268 draws, F1141 p2 252, F7388/7444/7468 p10
130 draws) shows NO consumed uniform difference, NO FS difference, the same VS, the same
texture set and the same vertex attributes -- yet the output mean differs by ~2x.

Those passes probe only 12 distinct buffers and print only 4 draws, so draws 5..N are
invisible. This cross-tabulates "do we have any explanation?" against "how much of the pass
could the probe actually see?", to test whether the remaining jumps are a coverage problem
rather than a separate mechanism.

Everything here is read-only over the local log and the locally extracted shaders.

Usage: python coverage_vs_explained.py LOG
"""
import re
import sys
from collections import Counter
from pathlib import Path

from filter_consumed import parse, load_shaders, merge, intersects, same, HERE

probed_re = re.compile(r"buffers probed: (\d+) \(draws (\d+)\)")
sampled_re = re.compile(r"input content sampled: (\d+) of (\d+) texture")
content_re = re.compile(r"input \d+ \(0x[0-9a-f]+ s\d+\) CONTENT DIFFERS")
notwritten_re = re.compile(r"not written this frame")
frompass_re = re.compile(r"from pass (\d+)")


def consumed_diffs(p, shaders):
    """Ordinal-paired vs-uniform differences that land in bytes the named VS programs read."""
    vset = p['vs'] | p['good_vs']
    known = [v for v in vset if v in shaders]
    unknown = [v for v in vset if v not in shaders]

    def keyed(bl):
        seen, out = Counter(), []
        for b in bl:
            k = (b['stage'], b['kind'], b['reg'])
            out.append((k, seen[k]))
            seen[k] += 1
        return out

    ma = {k: b for k, b in zip(keyed(p['bufs']), p['bufs'])}
    mb = {k: b for k, b in zip(keyed(p['good_bufs']), p['good_bufs'])}
    hits, dead = 0, 0
    for k in sorted(set(ma) & set(mb)):
        a, b = ma[k], mb[k]
        if a['kind'] != 'uniform' or a['stage'] != 'vs':
            continue
        n = min(len(a['f']), len(b['f']))
        diffs = [q for q in range(n) if not same(a['f'][q], b['f'][q])]
        if not diffs:
            continue
        ranges = []
        for v in known:
            ranges.extend(shaders[v]['regs'].get(a['reg'], []))
        ranges = merge(ranges)
        if unknown:
            continue
        if ranges and intersects([(q * 4, q * 4 + 4) for q in diffs], ranges):
            hits += 1
        else:
            dead += 1
    return hits, dead, unknown


def main(argv):
    log = Path(argv[0])
    lines = log.read_text(encoding='utf-8', errors='replace').splitlines()
    shaders = load_shaders(str(HERE / 'final-pass'))
    reports = parse(log)

    # attach the raw-text facts parse() does not keep, by walking each report's line span
    spans = []
    for idx, r in enumerate(reports):
        start = r['line'] - 1
        end = reports[idx + 1]['line'] - 1 if idx + 1 < len(reports) else len(lines)
        spans.append((start, end))

    rows = []
    for r, (start, end) in zip(reports, spans):
        cur = None
        for t in lines[start:end]:
            pm = re.search(r"pass\s+(\d+) \(good\s+(\d+)\): (\d+)x(\d+) fmt", t)
            if pm:
                cur = {'pass': int(pm.group(1))}
                for p in r['passes']:
                    if p['pass'] == cur['pass']:
                        cur['p'] = p
                        break
                cur.setdefault('p', None)
                cur['probed'] = None
                cur['sampled'] = None
                cur['content'] = 0
                cur['notwritten'] = 0
                cur['frompass'] = 0
                cur['fs'] = None
                cur['gfs'] = None
                rows.append(cur)
                continue
            if cur is None:
                continue
            fm = re.search(r"(flash|good)\s*:\s*fs ([0-9a-f]{16})", t)
            if fm:
                cur['fs' if fm.group(1) == 'flash' else 'gfs'] = fm.group(2)
            m = probed_re.search(t)
            if m and cur['probed'] is None:
                cur['probed'] = int(m.group(1))
            m = sampled_re.search(t)
            if m and cur['sampled'] is None:
                cur['sampled'] = (int(m.group(1)), int(m.group(2)))
            if content_re.search(t):
                cur['content'] += 1
            cur['notwritten'] += len(notwritten_re.findall(t))
            cur['frompass'] += len(frompass_re.findall(t))

    print('differing passes: %d' % len(rows))
    print('\nframe(good)   pass  draws f/g    bufs  draws printed  sampled  content  '
          'consumed  dead  FSdiff  texdelta  drawdelta  ratio   verdict')
    tab = Counter()
    pairing = []
    for r in reports:
        for p in r['passes']:
            hit = [x for x in rows if x.get('p') is p]
            pairing.append((r, p, hit[0] if hit else None))

    for r, p, row in pairing:
        if row is None:
            continue
        hits, dead, unknown = consumed_diffs(p, shaders)
        fsdiff = bool(row['fs'] and row['gfs'] and row['fs'] != row['gfs'])
        ratio = p['mean'] / p['good_mean'] if p['good_mean'] else float('inf')
        dd = p['draws'] - p['good_draws']
        extra = p['reads'] - p['good_reads']
        gone = p['good_reads'] - p['reads']
        td = len(extra) + len(gone)
        reasons = []
        if hits:
            reasons.append('uniform')
        if row['content']:
            reasons.append('input-content')
        if dd:
            reasons.append('draw-count')
        if td:
            reasons.append('tex-set')
        if unknown:
            reasons.append('UNKNOWN-VS')
        if fsdiff:
            reasons.append('FS-variant')
        verdict = '+'.join(reasons) if reasons else 'UNEXPLAINED'
        bucket = '1-draw' if p['draws'] <= 1 else ('2-4 draws' if p['draws'] <= 4 else '>4 draws')
        tab[(bucket, 'UNEXPLAINED' if not reasons else 'has-lead')] += 1
        print('F%-5d(%-5d) %3d  %4d/%-4d  %4s  %4d/%-4d      %s   %d       %d      %d    '
              '%s      %d        %+d       %6s  %s'
              % (r['frame'], r['good'], p['pass'], p['draws'], p['good_draws'],
                 row['probed'], min(p['draws'], 4), p['draws'],
                 ('%d/%d' % row['sampled']) if row['sampled'] else '-',
                 row['content'], hits, dead, 'Y' if fsdiff else '-', td, dd,
                 ('%.2f' % ratio) if ratio != float('inf') else 'inf', verdict))

    print('\n== coverage vs explanation ==')
    for k in sorted(tab):
        print('  %-12s %-12s %d' % (k[0], k[1], tab[k]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))