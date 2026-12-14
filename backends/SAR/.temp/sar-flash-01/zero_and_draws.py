"""Passes where one frame drew substantially less, or produced (near-)black output.

Independent of uniform state: after filter_consumed.py showed the two cleanest 2x-brightness
passes (F1131, F1141) have byte-identical consumed uniforms, the remaining candidates are
draw-list divergence and dropped content. This lists them straight from the pass headers.

Usage: python zero_and_draws.py LOG
"""
import re
import sys
from collections import Counter
from pathlib import Path

from filter_consumed import parse

NEAR_BLACK = 0.004


def main(argv):
    reports = parse(argv[0])
    print('reports=%d' % len(reports))
    kinds = Counter()
    rows = []
    for r in reports:
        for p in r['passes']:
            a, b = p['mean'], p['good_mean']
            dd = p['draws'] - p['good_draws']
            tags = []
            if a <= NEAR_BLACK and b > NEAR_BLACK:
                tags.append('FLASH-BLACK')
            if b <= NEAR_BLACK and a > NEAR_BLACK:
                tags.append('GOOD-BLACK')
            if a <= NEAR_BLACK and b <= NEAR_BLACK:
                tags.append('both-black')
            if dd <= -20:
                tags.append('flash-draws-%d' % -dd)
            elif dd >= 20:
                tags.append('flash-draws+%d' % dd)
            ratio = a / b if b else float('inf')
            if ratio >= 1.8 or (ratio and ratio <= 0.55):
                tags.append('x%.2f' % ratio)
            for t in tags:
                kinds[t.split('-')[0] if t.startswith('flash-draws') else t] += 1
            if tags:
                rows.append((r, p, dd, ratio, tags))

    print('\n== flagged passes ==')
    print('frame(good)    pass(good)  size       draws f/g    mean f/g        ratio  tags')
    for r, p, dd, ratio, tags in rows:
        print('F%-5d(%-5d)  %2d(%2d)     %4dx%-4d  %4d/%-4d   %.4f/%.4f  %6s  %s'
              % (r['frame'], r['good'], p['pass'], p['good_pass'], p['w'], p['h'],
                 p['draws'], p['good_draws'], p['mean'], p['good_mean'],
                 ('%.2f' % ratio) if ratio != float('inf') else 'inf', ','.join(tags)))
    print('\n== tag counts ==')
    for k, v in sorted(kinds.items()):
        print('  %-18s %d' % (k, v))

    # how many reports have NO flagged pass at all: the detector fired but every pass looks alike
    flagged = {(r['frame'], r['good']) for r, p, dd, ratio, tags in rows}
    quiet = [(r['frame'], r['good']) for r in reports if (r['frame'], r['good']) not in flagged]
    print('\nreports with no flagged pass: %d / %d' % (len(quiet), len(reports)))
    print('  %s' % quiet)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))