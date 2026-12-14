#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Test whether CPU(record) vs GPU(pass-end) differences fall on 64-byte cache-line boundaries.
import os, re, sys

SUB = sys.argv[1] if len(sys.argv) > 1 else 'rJ_probe'
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), SUB, 'passdump')
BASE = 0x2164c80000
lines = open(os.path.join(D, 'index.txt'), 'r', encoding='utf-8', errors='replace').read().split('\n')


def hexbytes(s):
    return bytes(int(t, 16) for t in s.split() if re.fullmatch(r'[0-9a-fA-F]{2}', t))


pres = [(i, ln) for i, ln in enumerate(lines) if 'PRESENT lag_capture=' in ln]
for i, head in pres:
    passno = None
    for j in range(i + 1, i + 8):
        m = re.match(r'^p(\d+) ', lines[j])
        if m:
            passno = int(m.group(1))
            break
    print('=' * 84)
    print('pass p%d' % passno)
    j = i + 1
    while j < len(lines) and (lines[j].startswith('    vtx ') or lines[j].startswith('    ubo ')):
        ln = lines[j]
        j += 1
        parts = ln.strip().split()
        kind, ident = parts[0], parts[1]
        mg = re.search(r'guest@(0x[0-9a-f]+)', ln)
        gaddr = int(mg.group(1), 16) if mg else 0
        mn = re.search(r'cpu_nz(\d+)/(\d+):\s*(.*)$', ln)
        cpu = hexbytes(mn.group(3)) if mn else b''
        tag = ('pres_vtx_p%d_s%s' % (passno, ident[1:])) if kind == 'vtx' else ('pres_ubo_p%d_%s' % (passno, ident))
        bp = os.path.join(D, tag)
        if not os.path.exists(bp) or not cpu:
            continue
        gpu = open(bp, 'rb').read()
        n = min(len(cpu), len(gpu))
        bad = [k for k in range(n) if cpu[k] != gpu[k]]
        if not bad:
            print('  %-8s len=%3d  IDENTICAL' % (kind + ' ' + ident, n))
            continue
        # group by 64-byte line, relative to the GUEST address (natural alignment)
        rel = gaddr - BASE if gaddr else 0
        print('  %-8s len=%3d  diff=%d bytes' % (kind + ' ' + ident, n, len(bad)))
        byline = {}
        for k in bad:
            byline.setdefault((rel + k) // 64, []).append(k)
        for L in sorted(byline):
            ks = byline[L]
            print('      guest-line %d (guest 0x%x..0x%x): %2d differing bytes, local offsets %s'
                  % (L, BASE + L * 64, BASE + L * 64 + 63, len(ks), ks))
        clean = [L for L in range(rel // 64, (rel + n + 63) // 64) if L not in byline]
        print('      fully-clean lines: %s' % clean)
        print('      aligned-to-64: %s   differing lines: %s   clean lines: %s'
              % ('yes' if rel % 64 == 0 else 'NO (rel=%d)' % rel, sorted(byline), clean))
print('')