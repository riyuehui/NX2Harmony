#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Context before the guest Break in both runs (read-only, local).
import os, re

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rM_vtxwalk')


def load(n):
    return open(os.path.join(D, n), 'r', encoding='utf-8', errors='replace').read().split('\n')


def ctx(name, lines, before=45):
    print('=' * 78)
    print(name)
    bi = None
    for i, l in enumerate(lines):
        if 'guest Break reason' in l:
            bi = i
            break
    if bi is None:
        print('  no guest Break')
        return
    print('  guest Break at line %d' % (bi + 1))
    print('  --- %d lines before ---' % before)
    for l in lines[max(0, bi - before):bi + 1]:
        s = l.strip()
        if s.startswith('[ohos-pin]'):
            continue
        print('      %s' % s[:200])
    print('  --- caller stack (Break..FAIL) ---')
    for l in lines[bi:bi + 20]:
        print('      %s' % l.strip()[:200])
    print('')


ctx('LONG RUN', load('longrun-final.log'))
ctx('EARLY RELAUNCH', load('crash-early.log'))