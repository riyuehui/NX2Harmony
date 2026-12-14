"""Corrected index parser + present-pass uniform comparison.

A pass header is written when the pass ENDS, so the draw lines that precede a
header belong to that header's pass, not to the previous one. Attributing draws
to the preceding header shifts every pass by one and invents uniform bindings
that are not there.

The present pass (1920x1080, viewport 1280x720) blits the 1280x720 RGBA8 target.
Frames 269 and 271 produced an identical, darker picture than their input
warrants, so compare what that pass bound and read.
"""
import os
import re
import struct
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, os.environ.get("RINGDIR", "rI_buf"), "passdump")
BUF_ADDR = 0x2164C80000
BUF_SIZE = 0x20000

frame_re = re.compile(r'^== (?:flicker )?frame (\d+)')
pass_re = re.compile(r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) ')
u_re = re.compile(r'u(\d)\.(\d+)@(0x[0-9a-f]+)\+(0x[0-9a-f]+)')
ft_re = re.compile(r'ft0=(0x[0-9a-f]+)\(fmt (0x[0-9a-f]+) (\d+)x(\d+)x(\d+) target (\d+) @(0x[0-9a-f]+)\)')


def parse():
    """draws accumulate until the header that ends their pass"""
    frames = OrderedDict()
    cur = None
    pend = []
    for ln in open(os.path.join(PD, "index.txt"), encoding="utf-8", errors="replace"):
        ln = ln.rstrip("\n")
        m = frame_re.match(ln)
        if m:
            cur = int(m.group(1))
            frames.setdefault(cur, [])
            continue
        if ln.strip().startswith("draw "):
            pend.append(ln)
            continue
        m = pass_re.match(ln)
        if m and cur is not None:
            frames[cur].append(dict(p=int(m.group(1)), w=int(m.group(2)), h=int(m.group(3)),
                                    draws=int(m.group(6)), lines=pend))
            pend = []
    return frames


def buf(p):
    f = os.path.join(PD, "buf_%d_p%d.bin" % (p, p))
    return open(f, "rb").read() if os.path.isfile(f) else None


def main():
    fr = parse()
    print("frames: %s" % sorted(fr))
    for f in sorted(fr):
        ps = fr[f]
        tot = sum(len(p['lines']) for p in ps)
        print("  frame %d: %d passes, %d draw lines attributed" % (f, len(ps), tot))
        for p in ps:
            if len(p['lines']) != p['draws']:
                print("    MISMATCH p%d: header draws %d, attributed %d"
                      % (p['p'], p['draws'], len(p['lines'])))

    print("\n=== present pass (1920x1080) per frame ===")
    info = {}
    for f in sorted(fr):
        pres = [p for p in fr[f] if p['w'] == 1920 and p['h'] == 1080]
        if not pres:
            print(" frame %d: no 1920x1080 pass" % f)
            continue
        p = pres[-1]
        print(" frame %d p%d: header draws %d, attributed %d" %
              (f, p['p'], p['draws'], len(p['lines'])))
        for ln in p['lines']:
            us = [(int(g.group(1)), int(g.group(2)), int(g.group(3), 16), int(g.group(4), 16))
                  for g in u_re.finditer(ln)]
            ft = ft_re.search(ln)
            vs = re.search(r'vs ([0-9a-f]{16})', ln)
            vp = re.search(r'vp ([\d.,]+ [\d.x]+)', ln)
            print("    vs %s  vp %s" % (vs.group(1) if vs else '?', vp.group(1) if vp else '?'))
            if ft:
                print("    ft0=%s fmt=%s %sx%s target=%s @%s" %
                      (ft.group(1), ft.group(2), ft.group(3), ft.group(4), ft.group(6), ft.group(7)))
            for st, reg, a, s in us:
                print("    u%d.%d @0x%x +%d" % (st, reg, a, s))
            info[f] = (p['p'], us, ft.group(7) if ft else None)

    print("\n=== present uniform bytes (each frame's own address) ===")
    for f in sorted(info):
        p, us, ptr = info[f]
        b = buf(p)
        if b is None:
            print(" frame %d: no buf snapshot" % f)
            continue
        for st, reg, a, s in us:
            if not (BUF_ADDR <= a and a + s <= BUF_ADDR + BUF_SIZE):
                print(" frame %d u%d.%d @0x%x outside window" % (f, st, reg, a))
                continue
            o = a - BUF_ADDR
            raw = b[o:o + s]
            w = struct.unpack("<%dI" % (s // 4), raw)
            fl = struct.unpack("<%df" % (s // 4), raw)
            print(" frame %d p%d u%d.%d @0x%x:" % (f, p, st, reg, a))
            print("    f32 " + " ".join("%.5g" % v for v in fl[:16]))
            if len(fl) > 16:
                print("    ... " + " ".join("%.5g" % v for v in fl[16:32]))


if __name__ == "__main__":
    main()