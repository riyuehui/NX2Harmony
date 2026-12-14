#!/usr/bin/env python
# -*- coding: utf-8 -*-
# List the dump files present_triplet.py needs for run M (read-only, local).
import os, re, sys

SUB = sys.argv[1] if len(sys.argv) > 1 else 'rM_vtxwalk'
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), SUB, 'passdump')
lines = open(os.path.join(D, 'index.txt'), 'r', encoding='utf-8', errors='replace').read().split('\n')

frames = []
pres = []
cur = None
for i, ln in enumerate(lines):
    mf = re.match(r'^== frame (\d+)', ln)
    if mf:
        cur = int(mf.group(1))
        frames.append(cur)
    if 'PRESENT lag_capture=' in ln:
        pres.append((i, cur))

print('frames: %s' % frames)
print('PRESENT probes: %d' % len(pres))
need = []
for i, fr in pres:
    passno = None
    for j in range(i + 1, min(i + 8, len(lines))):
        mp = re.match(r'^p(\d+) ', lines[j])
        if mp:
            passno = int(mp.group(1))
            break
    print('')
    print('frame %d -> p%s  line %d' % (fr, passno, i + 1))
    print('  %s' % lines[i].strip())
    j = i + 1
    while j < len(lines) and (lines[j].startswith('    vtx ') or lines[j].startswith('    ubo ')):
        ln = lines[j]
        tok = ln.strip().split()
        kind, slot = tok[0], tok[1]
        frz = 'frozen=1' in ln
        ga = re.search(r'guest@(0x[0-9a-f]+)', ln)
        print('    %s %s frozen=%s guest=%s' % (kind, slot, frz, ga.group(1) if ga else '-'))
        if kind == 'vtx':
            need.append('pres_vtx_p%d_s%s' % (passno, slot[1:]))
        else:
            need.append('pres_ubo_p%d_%s' % (passno, slot))
        j += 1
    need.append('buf_%d_p%d.bin' % (passno, passno))

print('')
print('NEEDED FILES (%d):' % len(need))
for n in need:
    print(n)