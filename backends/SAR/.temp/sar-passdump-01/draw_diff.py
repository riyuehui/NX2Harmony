#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Exhaustive normalized draw-state diff between frames.

Two normalizations:
  (a) every 0x hex token -> '@'  (removes ALL addresses, including texture handles)
  (b) only the '@0x..+0x..' binding/stream ranges and '(pool .., avail ..)' -> placeholders,
      keeping texture handles, formats, sizes and every fixed state word.
If (b) matches, the draws differ only in where their data lives, not in what they read.
"""
import io
import re
import sys
from collections import defaultdict

IDX = sys.argv[1] if len(sys.argv) > 1 else 'pd345buf/passdump/index.txt'
FRAMES = [int(x) for x in (sys.argv[2].split(',') if len(sys.argv) > 2 else ['270', '272', '273', '274', '275', '276'])]

frame_re = re.compile(r'^== frame (\d+)')
pass_re = re.compile(r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) ')
re_allhex = re.compile(r'0x[0-9a-fA-F]+')
re_range = re.compile(r'@0x[0-9a-fA-F]+\+0x[0-9a-fA-F]+')
re_pool = re.compile(r'\(pool \d+, avail 0x[0-9a-fA-F]+\)')
re_ptr = re.compile(r'@0x[0-9a-fA-F]+')

draws = defaultdict(list)
passes = defaultdict(list)
frame = -1
for ln in io.open(IDX, 'r', encoding='utf-8', errors='replace'):
    ln = ln.rstrip('\n')
    m = frame_re.match(ln)
    if m:
        frame = int(m.group(1))
        continue
    if frame not in FRAMES:
        continue
    m = pass_re.match(ln)
    if m:
        passes[frame].append(re_allhex.sub('@', ln))
        continue
    if ln.strip().startswith('draw '):
        draws[frame].append(ln)


def norm_a(s):
    return re_allhex.sub('@', s)


def norm_b(s):
    s = re_range.sub('@RANGE', s)
    s = re_pool.sub('(pool P, avail A)', s)
    s = re_ptr.sub('@PTR', s)
    return s


out = []
out.append('frames: %s' % FRAMES)
for f in FRAMES:
    out.append('  frame %d: %d draws, %d passes' % (f, len(draws[f]), len(passes[f])))

base = FRAMES[0]
for f in FRAMES[1:]:
    out.append('\n=== frame %d vs base %d ===' % (f, base))
    for tag, fn in (('a:all-hex', norm_a), ('b:ranges-only', norm_b)):
        A = [fn(x) for x in draws[base]]
        B = [fn(x) for x in draws[f]]
        out.append('  [%s] draws %d vs %d' % (tag, len(A), len(B)))
        if len(A) != len(B):
            out.append('    COUNT DIFFERS')
        n = min(len(A), len(B))
        diffs = [i for i in range(n) if A[i] != B[i]]
        out.append('    differing draw lines: %d / %d' % (len(diffs), n))
        for i in diffs[:3]:
            out.append('    --- draw #%d ---' % i)
            out.append('    base: %s' % draws[base][i][:600])
            out.append('    this: %s' % draws[f][i][:600])
            out.append('    normA: %s' % A[i][:400])
            out.append('    normB: %s' % B[i][:400])
    # pass structure
    pa = passes[base]
    pb = passes[f]
    out.append('  pass lines identical (all-hex normalized): %s (%d vs %d)' % (pa == pb, len(pa), len(pb)))
    if pa != pb:
        for i in range(min(len(pa), len(pb))):
            if pa[i] != pb[i]:
                out.append('    first pass diff #%d' % i)
                out.append('      base: %s' % pa[i][:300])
                out.append('      this: %s' % pb[i][:300])
                break

txt = '\n'.join(out) + '\n'
sys.stdout.write(txt)
with open('draw-diff.txt', 'w', encoding='utf-8', newline='\n') as fh:
    fh.write(txt)