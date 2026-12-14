#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Attachment memory cost of a pass dump range, from index.txt pass lines.

pd_pass_end copies EVERY colour attachment + depth of each pass with R.w >= minw,
and holds all of them until the frame range ends. There is no max-width knob, so the
4096x4096 shadow pass dominates. Colour fmt 37 (R8G8B8A8_UNORM) = 4 B/texel,
depth fmt 126 (D32_SFLOAT_S8_UINT) depth aspect = 4 B/texel (pd_texel).
"""
import io
import re
import sys
from collections import defaultdict

IDX = sys.argv[1] if len(sys.argv) > 1 else 'pd345buf/passdump/index.txt'
BPT = 4

pass_re = re.compile(r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) ')
frame_re = re.compile(r'^== frame (\d+)')

per_frame = defaultdict(list)
frame = -1
for ln in io.open(IDX, 'r', encoding='utf-8', errors='replace'):
    m = frame_re.match(ln)
    if m:
        frame = int(m.group(1))
        continue
    m = pass_re.match(ln)
    if m:
        pid, w, h, nc, df = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
        n = w * h * BPT * (nc + (1 if df else 0))
        per_frame[frame].append((pid, w, h, nc, df, n))

frames = sorted(per_frame)
print('frames %d..%d (%d)' % (frames[0], frames[-1], len(frames)))

# size histogram of passes
hist = defaultdict(lambda: [0, 0])
for f in frames:
    for pid, w, h, nc, df, n in per_frame[f]:
        k = '%dx%d c%d d%d' % (w, h, nc, df)
        hist[k][0] += 1
        hist[k][1] += n
print('\n== pass shapes (count, total MiB) ==')
for k, (c, n) in sorted(hist.items(), key=lambda kv: -kv[1][1]):
    print('  %-24s %5d  %9.1f MiB' % (k, c, n / 1048576.0))


def total(lo, hi, minw, maxw=None):
    s = 0
    npass = 0
    for f in frames:
        if not (lo <= f <= hi):
            continue
        for pid, w, h, nc, df, n in per_frame[f]:
            if w < minw:
                continue
            if maxw is not None and w > maxw:
                continue
            s += n
            npass += 1
    return npass, s


print('\n== range cost (all attachments held until range end) ==')
print('%-14s %-10s %-10s %10s %12s' % ('range', 'minw', 'maxw', 'passes', 'MiB'))
for lo, hi in [(273, 275), (250, 345), (250, 450), (390, 410)]:
    for minw, maxw in [(640, None), (640, 1920), (1280, 1920), (99999, None)]:
        npass, s = total(lo, hi, minw, maxw)
        print('%-14s %-10d %-10s %10d %12.1f' % (
            '%d-%d' % (lo, hi), minw, str(maxw), npass, s / 1048576.0))

# per-frame worst case, to size a flicker-triggered K-frame dump
print('\n== per-frame attachment MiB (minw 640, no maxw) ==')
vals = []
for f in frames:
    s = sum(n for pid, w, h, nc, df, n in per_frame[f] if w >= 640)
    vals.append((s / 1048576.0, f))
vals.sort()
print('  min %.1f  median %.1f  max %.1f (frame %d)' % (
    vals[0][0], vals[len(vals) // 2][0], vals[-1][0], vals[-1][1]))
print('  top5: %s' % ', '.join('f%d=%.1f' % (f, v) for v, f in vals[-5:]))
print('\n== per-frame MiB excluding w>1920 ==')
vals2 = []
for f in frames:
    s = sum(n for pid, w, h, nc, df, n in per_frame[f] if 640 <= w <= 1920)
    vals2.append((s / 1048576.0, f))
vals2.sort()
print('  min %.1f  median %.1f  max %.1f (frame %d)' % (
    vals2[0][0], vals2[len(vals2) // 2][0], vals2[-1][0], vals2[-1][1]))