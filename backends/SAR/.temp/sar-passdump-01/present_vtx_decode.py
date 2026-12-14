#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Decode the corrupted present vertex bytes captured on the GPU side (run J).
import os, struct

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rJ_probe', 'passdump')


def decode(b, label):
    print('  %s  nz=%d/%d' % (label, sum(1 for x in b if x), len(b)))
    print('    hex: ' + ' '.join('%02x' % x for x in b))
    for v in range(len(b) // 24):
        o = v * 24
        pos = struct.unpack('<3f', b[o:o + 12])
        rgba = tuple(b[o + 12:o + 16])
        uv = struct.unpack('<2f', b[o + 16:o + 24])
        print('    v%d pos(%g,%g,%g) rgba%s uv(%g,%g)' % (v, pos[0], pos[1], pos[2], rgba, uv[0], uv[1]))


for p in (1172, 1182, 1192, 1202, 1212):
    f = os.path.join(D, 'pres_vtx_p%d_s0' % p)
    if not os.path.exists(f):
        continue
    b = open(f, 'rb').read()
    print('=' * 70)
    print('pass p%d  GPU-bound vertex copy' % p)
    decode(b, 'B')
    # live window slice for the same guest offset
    off = 0xac00 if p in (1172, 1182) else 0xa800
    cf = os.path.join(D, 'buf_%d_p%d.bin' % (p, p))
    if os.path.exists(cf):
        c = open(cf, 'rb').read()[off:off + 96]
        decode(c, 'C live-window @0x%x' % off)
    # byte-level diff map B vs ideal quad
    exp = b''
    for (px, py, ux, uy) in ((0, 0, 0, 0), (1280, 0, 1280, 0), (1280, 720, 1280, 720), (0, 720, 0, 720)):
        exp += struct.pack('<3f', float(px), float(py), 0.0) + b'\xff\xff\xff\xff' + struct.pack('<2f', float(ux), float(uy))
    bad = [i for i in range(96) if b[i] != exp[i]]
    print('    differing byte offsets vs ideal quad (%d): %s' % (len(bad), bad))
    print('')