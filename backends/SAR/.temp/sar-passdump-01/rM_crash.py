#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Compare the long run's ending vs the early relaunch crash (read-only, local).
import os, re

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rM_vtxwalk')


def load(n):
    return open(os.path.join(D, n), 'r', encoding='utf-8', errors='replace').read().split('\n')


def report(name, lines):
    print('=' * 78)
    print('%s  (%d lines)' % (name, len(lines)))
    txt = '\n'.join(lines)

    wins = re.findall(r'frame (\d+), flicker over (\d+) shown frames: ([\d.]+) isolated cell spikes per 100 frames in (\d+) frames, (\d+) global changes', txt)
    if wins:
        print('  flicker windows: %d, last frame %s' % (len(wins), wins[-1][0]))
        bad = [w for w in wins if float(w[2]) != 0.0 or int(w[4]) != 0]
        print('  non-clean windows: %s' % [(w[0], w[2], w[4]) for w in bad])
    prot = re.findall(r'\[protect\] frames (\d+-\d+)', txt)
    if prot:
        print('  protect windows: %d, last %s' % (len(prot), prot[-1]))

    for pat in ['guest Break reason', 'FAIL: original SDK Break', 'host abort', 'SIGSEGV', 'SIGBUS', 'device fault', 'DEVICE_LOST', 'out of memory', 'OOM']:
        hits = [(i + 1, l.strip()[:160]) for i, l in enumerate(lines) if pat in l]
        if hits:
            print('  [%s] x%d' % (pat, len(hits)))
            for h in hits[:4]:
                print('      line %d: %s' % h)

    # crash call stack offsets
    offs = re.findall(r'libtotk_ohos\.so file offset=0x([0-9a-f]+)', txt)
    if offs:
        print('  libtotk_ohos.so offsets: %s' % ['0x' + o for o in offs])

    # last meaningful lines before abort
    ai = None
    for i, l in enumerate(lines):
        if 'host abort' in l:
            ai = i
            break
    if ai is not None:
        print('  --- 12 lines before host abort (line %d) ---' % (ai + 1))
        for l in lines[max(0, ai - 12):ai]:
            print('      %s' % l.strip()[:190])
        print('  --- 22 lines from host abort ---')
        for l in lines[ai:ai + 22]:
            print('      %s' % l.strip()[:190])
    else:
        print('  --- tail 14 lines (no host abort) ---')
        for l in lines[-14:]:
            print('      %s' % l.strip()[:190])
    print('')


report('LONG RUN (prev.log)', load('longrun-final.log'))
report('EARLY RELAUNCH (current log)', load('crash-early.log'))