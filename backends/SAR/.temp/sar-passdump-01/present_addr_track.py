#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Track the two present guest vertex addresses across EVERY pass window in run J,
# to identify who overwrites them and with what.
import os, re, struct

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rJ_probe', 'passdump')
BASE = 0x2164c80000
OFFS = [(0xa800, 'vtx 260-262'), (0xac00, 'vtx 258-259'), (0xa900, 'ubo 260-262'), (0xad00, 'ubo 258-259')]

# map pass -> frame from index
lines = open(os.path.join(D, 'index.txt'), 'r', encoding='utf-8', errors='replace').read().split('\n')
cur = None
p2f = {}
for ln in lines:
    m = re.match(r'^== frame (\d+)', ln)
    if m:
        cur = int(m.group(1))
    m = re.match(r'^p(\d+) (\d+)x(\d+)', ln)
    if m:
        p2f[int(m.group(1))] = (cur, int(m.group(2)), int(m.group(3)))

files = sorted([f for f in os.listdir(D) if re.fullmatch(r'buf_\d+_p\d+\.bin', f)],
               key=lambda f: int(re.search(r'_p(\d+)\.', f).group(1)))
print('pass windows: %d  (%s .. %s)' % (len(files), files[0], files[-1]))
print('')

for off, label in OFFS:
    print('=' * 96)
    print('guest 0x%x  (window offset 0x%x)  -- %s' % (BASE + off, off, label))
    prev = None
    for f in files:
        p = int(re.search(r'_p(\d+)\.', f).group(1))
        b = open(os.path.join(D, f), 'rb').read()[off:off + 96]
        nz = sum(1 for x in b if x)
        fr, w, h = p2f.get(p, (None, 0, 0))
        changed = '' if prev is None else ('SAME' if b == prev else 'CHANGED')
        # decode first 64 bytes as a 4x4 float matrix when it looks like one
        m = struct.unpack('<16f', b[0:64])
        mat = ''
        if abs(m[5]) > 1e-6 and abs(m[5]) < 1 and abs(m[15] - 1.0) < 1e-6:
            mat = '  MATRIX m0=%.7f m5=%.7f m10=%.7f m15=%.3f' % (m[0], m[5], m[10], m[15])
        print('  p%-5d f%-4s %4dx%-4d nz=%2d %-7s%s' % (p, fr, w, h, nz, changed, mat))
        if changed == 'CHANGED':
            print('        hex: ' + ' '.join('%02x' % x for x in b[:64]))
        prev = b
    print('')