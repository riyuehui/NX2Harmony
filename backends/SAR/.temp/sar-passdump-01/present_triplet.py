#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Run J three-way present probe comparison (read-only, local).
#   A = CPU record bytes logged at pd_draw time (guest pool read by CPU)
#   B = GPU copy of the ACTUALLY BOUND buffer range, taken at pass end
#   C = live guest-pool window snapshot, taken at pass end
# Verdict per frame: upload missing / record-then-overwrite race / stale snapshot / clean.
import os, re, sys, struct

SUB = sys.argv[1] if len(sys.argv) > 1 else 'rJ_probe'
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), SUB, 'passdump')
IDX = os.path.join(D, 'index.txt')
BUF_BASE = 0x2164c80000
BUF_SIZE = 0x20000


def nz(b):
    return sum(1 for x in b if x)


def diffcount(x, y):
    n = min(len(x), len(y))
    z = (int.from_bytes(x[:n], 'big') ^ int.from_bytes(y[:n], 'big')).to_bytes(n, 'big')
    return n - z.count(b'\x00')


def hexbytes(s):
    toks = s.split()
    out = bytearray()
    for t in toks:
        if re.fullmatch(r'[0-9a-fA-F]{2}', t):
            out.append(int(t, 16))
    return bytes(out)


def quad_ok(b):
    # full-screen quad: 4 verts, stride 24, pos vec3 / rgba8 / uv vec2
    if len(b) != 96:
        return False, 'len!=96'
    exp = []
    for (px, py, ux, uy) in ((0, 0, 0, 0), (1280, 0, 1280, 0), (1280, 720, 1280, 720), (0, 720, 0, 720)):
        v = struct.pack('<3f', float(px), float(py), 0.0)
        v += b'\xff\xff\xff\xff'
        v += struct.pack('<2f', float(ux), float(uy))
        exp.append(v)
    want = b''.join(exp)
    d = diffcount(b, want)
    return d == 0, 'diff %d/96 vs ideal quad' % d


def ubo_ok(b):
    # r-1 is an RB_SUPPORT generated buffer (guest@0), not the guest NDC uniform.
    if len(b) < 44:
        return None, 'len=%d < 44, ndc check n/a' % len(b)
    m = struct.unpack('<11f', b[0:44])
    ok = (abs(m[0] - 2.0 / 1280) < 1e-9 and abs(m[1]) < 1e-12
          and abs(m[5] + 2.0 / 720) < 1e-9 and abs(m[10] + 0.0005) < 1e-9)
    sig = 'm0=%.7f m5=%.7f m10=%.7f' % (m[0], m[5], m[10])
    return ok, sig


def main():
    lines = open(IDX, 'r', encoding='utf-8', errors='replace').read().split('\n')
    frames = []          # (frame_no, start_line)
    pres = []            # (line_idx, frame_no)
    cur = None
    for i, ln in enumerate(lines):
        mf = re.match(r'^== frame (\d+)', ln)
        if mf:
            cur = int(mf.group(1))
            frames.append((cur, i))
        if 'PRESENT lag_capture=' in ln:
            pres.append((i, cur))
    print('frames in index: %s' % [f[0] for f in frames])
    print('PRESENT probes : %d' % len(pres))
    print('')

    for pi, (i, fr) in enumerate(pres):
        head = lines[i]
        lag = int(re.search(r'lag_capture=(\d+)', head).group(1))
        nvtx = int(re.search(r'nvtx=(\d+)', head).group(1))
        nubo = int(re.search(r'nubo=(\d+)', head).group(1))
        # the pass header that OWNS this probe is the NEXT pNNNN line
        passno = None
        for j in range(i + 1, min(i + 8, len(lines))):
            mp = re.match(r'^p(\d+) ', lines[j])
            if mp:
                passno = int(mp.group(1))
                break
        print('=' * 78)
        print('frame %d  probe line %d  -> pass p%s  lag_capture=%d nvtx=%d nubo=%d'
              % (fr, i + 1, passno, lag, nvtx, nubo))
        items = []
        j = i + 1
        while j < len(lines) and (lines[j].startswith('    vtx ') or lines[j].startswith('    ubo ')):
            items.append(lines[j])
            j += 1

        for ln in items:
            kind = ln.strip().split()[0]
            m = re.search(r'guest@(0x[0-9a-f]+)\+?(\d*)', ln)
            gaddr = int(m.group(1), 16) if m else 0
            m2 = re.search(r'bound\(0x([0-9a-f]+)\+0x([0-9a-f]+) (?:sz|range)(\d+)', ln)
            bb, bo, bsz = (int(m2.group(1), 16), int(m2.group(2), 16), int(m2.group(3))) if m2 else (0, 0, 0)
            mnz = re.search(r'cpu_nz(\d+)/(\d+):\s*(.*)$', ln)
            cpu_nz, cpu_len, cpu_hex = (int(mnz.group(1)), int(mnz.group(2)), mnz.group(3)) if mnz else (0, 0, '')
            cpu = hexbytes(cpu_hex)
            frozen = 'frozen=1' in ln
            pool = re.search(r'pool=(\d+)', ln)
            print('')
            print('  %s  guest=0x%x  bound=0x%x+0x%x sz=%d  frozen=%s  pool=%s'
                  % (ln.strip().split()[0] + ' ' + ln.strip().split()[1], gaddr, bb, bo, bsz,
                     frozen, pool.group(1) if pool else '-'))
            print('    A cpu-record : len=%d nz=%d/%d (logged nz=%d)'
                  % (len(cpu), nz(cpu), cpu_len, cpu_nz))
            if kind == 'vtx':
                ok, why = quad_ok(cpu)
                print('      quad signature: %s  (%s)' % ('OK' if ok else 'BAD', why))

            # B: GPU copy of bound range
            if kind == 'vtx':
                tag = 'pres_vtx_p%d_s%s' % (passno, ln.strip().split()[1][1:])
            else:
                tag = 'pres_ubo_p%d_%s' % (passno, ln.strip().split()[1])
            bp = os.path.join(D, tag)
            if os.path.exists(bp):
                b = open(bp, 'rb').read()
                d = diffcount(cpu, b) if len(cpu) == len(b) else -1
                print('    B gpu-bound  : file=%s len=%d nz=%d  diff-vs-A=%s'
                      % (tag, len(b), nz(b), d if d >= 0 else 'len mismatch'))
                if kind == 'vtx':
                    ok2, why2 = quad_ok(b)
                    print('      quad signature: %s  (%s)' % ('OK' if ok2 else 'BAD', why2))
                else:
                    if gaddr:
                        ok2, why2 = ubo_ok(b)
                        v = 'n/a' if ok2 is None else ('OK' if ok2 else 'BAD')
                        print('      ndc matrix: %s  (%s)' % (v, why2))
                    else:
                        print('      ndc matrix: n/a (RB_SUPPORT generated buffer, guest@0)')
            else:
                print('    B gpu-bound  : MISSING %s' % tag)

            # C: live guest window at pass end
            cp = os.path.join(D, 'buf_%d_p%d.bin' % (passno, passno))
            off = gaddr - BUF_BASE
            if os.path.exists(cp) and 0 <= off and off + bsz <= BUF_SIZE and gaddr:
                cb = open(cp, 'rb').read()[off:off + bsz]
                d2 = diffcount(cpu, cb) if len(cpu) == len(cb) else -1
                d3 = None
                if os.path.exists(bp):
                    bb2 = open(bp, 'rb').read()
                    if len(bb2) == len(cb):
                        d3 = diffcount(bb2, cb)
                print('    C live-window: off=0x%x len=%d nz=%d  diff-vs-A=%s diff-vs-B=%s'
                      % (off, len(cb), nz(cb), d2 if d2 >= 0 else 'len mismatch',
                         d3 if d3 is not None else 'n/a'))
            else:
                print('    C live-window: unavailable (guest=%s, in-window=%s, sz=%d)'
                      % ('none' if not gaddr else '0x%x' % gaddr,
                         'yes' if (gaddr and 0 <= off and off + bsz <= BUF_SIZE) else 'no', bsz))
    print('')
    print('done')


main()