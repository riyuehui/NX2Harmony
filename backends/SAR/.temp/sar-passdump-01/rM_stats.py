#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Run M summary: flicker windows + protect counters (read-only, local).
import os, re

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rM_vtxwalk')
txt = open(os.path.join(D, 'totk-native.log'), 'r', encoding='utf-8', errors='replace').read()
lines = txt.split('\n')

print('=== flicker windows ===')
print('%-8s %-10s %-9s %-8s %s' % ('frame', 'spikes/100', 'inFrames', 'global', 'top cells'))
tot_glob = 0
clean_run = []
for ln in lines:
    m = re.search(r'frame (\d+), flicker over (\d+) shown frames: ([\d.]+) isolated cell spikes per 100 frames in (\d+) frames, (\d+) global changes; (.*)$', ln)
    if m:
        fr, shown, sp, inf, gl, rest = m.group(1), m.group(2), m.group(3), m.group(4), int(m.group(5)), m.group(6)
        tot_glob += gl
        print('%-8s %-10s %-9s %-8d %s' % (fr, sp, inf, gl, rest[:60]))
        if float(sp) == 0.0 and gl == 0:
            clean_run.append(int(fr))
        else:
            clean_run = []

print('')
print('total global changes across all windows: %d' % tot_glob)
if clean_run:
    print('trailing zero-spike zero-global windows: %s' % clean_run)
    print('=> consecutive clean frames: %d (frame %d..%d)' % (len(clean_run) * 300, clean_run[0] - 299, clean_run[-1]))

print('')
print('=== isolated flicker events (cell spikes) ===')
ev = [ln for ln in lines if '[flicker] frame' in ln]
for ln in ev:
    m = re.search(r'frame (\d+): (\d+) cell\(s\) spiked \(first cell (\d+): ([\d]+) -> ([\d]+) -> ([\d]+)', ln)
    if m:
        print('  frame %-6s cells=%-3s first=%-3s %s->%s->%s' % m.groups())
print('event count: %d' % len(ev))

print('')
print('=== protect counters per window ===')
print('%-12s %-9s %-9s %-9s %-9s %-9s %-9s' % ('frames', 'frozenRd', 'unprot', 'promoted', 'demoted', 'vtxwalk', 'walkKiB'))
for ln in lines:
    m = re.search(r'\[protect\] frames (\d+-\d+), per frame: .*?([\d.]+) frozen reads, ([\d.]+) unprotected .*?candidates \d+ \(promoted (\d+), demoted (\d+), too big \d+\).*?first-use vertex/index read at the walk ([\d.]+) \(([\d.]+) KiB\), ([\d.]+) skipped', ln)
    if m:
        print('%-12s %-9s %-9s %-9s %-9s %-9s %-9s' % (m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), m.group(6), m.group(7)))

print('')
print('=== crash / abort check ===')
for pat in ['host abort', 'FAIL: original SDK Break', 'SIGSEGV']:
    n = txt.count(pat)
    print('  %-28s %d' % (pat, n))

print('')
print('=== last frame seen ===')
frs = re.findall(r'frame (\d+), flicker over', txt)
print('  last flicker window frame: %s' % (frs[-1] if frs else 'none'))