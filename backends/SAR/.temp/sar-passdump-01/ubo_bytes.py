"""Do the uniform bytes explain the spike?

The BUF probe now copies 0x2164c80000+0x20000 after every pass, which covers the
whole uniform span seen in the previous run. For each pass, take the uniform
ranges its draws bind, read them out of that pass's BUF snapshot, and compare
the spike frame against its neighbours.
"""
import os
import re
import struct
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, sys.argv[1] if len(sys.argv) > 1 else "rI_buf", "passdump")
BUF_ADDR = 0x2164C80000
BUF_SIZE = 0x20000

frame_re = re.compile(r'^== (?:flicker )?frame (\d+)')
pass_re = re.compile(r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) ')
u_re = re.compile(r'u(\d)\.(\d+)@(0x[0-9a-f]+)\+(0x[0-9a-f]+)')


def parse():
    frames = OrderedDict()
    cur = None
    pend = None
    for ln in open(os.path.join(PD, "index.txt"), encoding="utf-8", errors="replace"):
        ln = ln.rstrip("\n")
        m = frame_re.match(ln)
        if m:
            cur = int(m.group(1))
            frames[cur] = []
            pend = None
            continue
        m = pass_re.match(ln)
        if m and cur is not None:
            pend = dict(p=int(m.group(1)), w=int(m.group(2)), h=int(m.group(3)),
                        draws=int(m.group(6)), u=[])
            frames[cur].append(pend)
            continue
        if pend is not None and ln.strip().startswith("draw "):
            for g in u_re.finditer(ln):
                t = (int(g.group(1)), int(g.group(2)), int(g.group(3), 16), int(g.group(4), 16))
                if t not in pend['u']:
                    pend['u'].append(t)
    return frames


def buf(p):
    f = os.path.join(PD, "buf_%d_p%d.bin" % (p, p))
    return open(f, "rb").read() if os.path.isfile(f) else None


def main():
    fr = parse()
    order = sorted(fr)
    print("PD = %s" % PD)
    print("frames: %s" % order)
    for f in order:
        print("  frame %d: %s" % (f, " ".join("%d(%dx%d,%dd,%du)" %
              (p['p'], p['w'], p['h'], p['draws'], len(p['u'])) for p in fr[f])))

    allu = set()
    for f in order:
        for p in fr[f]:
            for st, reg, a, s in p['u']:
                allu.add((a, s))
    inside = [(a, s) for a, s in allu if BUF_ADDR <= a and a + s <= BUF_ADDR + BUF_SIZE]
    print("\ndistinct uniform ranges: %d, inside BUF window: %d" % (len(allu), len(inside)))
    if allu:
        lo = min(a for a, s in allu)
        hi = max(a + s for a, s in allu)
        print("uniform span 0x%x .. 0x%x ; window 0x%x .. 0x%x" %
              (lo, hi, BUF_ADDR, BUF_ADDR + BUF_SIZE))

    # compare the spike against its neighbours, per pass, on the bound uniform bytes
    if len(order) < 3:
        return
    spike = None
    for ln in open(os.path.join(PD, "index.txt"), encoding="utf-8", errors="replace"):
        m = re.match(r'^== flicker frame (\d+)', ln)
        if m:
            spike = int(m.group(1))
            break
    print("spike frame = %s" % spike)
    if spike is None or spike not in fr:
        return
    i = order.index(spike)
    neighbours = [order[i - 1]] if i > 0 else []
    if i + 1 < len(order):
        neighbours.append(order[i + 1])
    for nb in neighbours:
        print("\n== uniform bytes: frame %d (spike) vs %d ==" % (spike, nb))
        print(" pos  passA passB  drawsA/B  paired  diffBindings  differingBytes")
        for pos, (pa, pb) in enumerate(zip(fr[spike], fr[nb])):
            ba, bb = buf(pa['p']), buf(pb['p'])
            if ba is None or bb is None:
                print(" %3d  p%d p%d  (no buf snapshot)" % (pos, pa['p'], pb['p']))
                continue
            # Pair by (stage, reg): the pool streams, so the same binding sits at a
            # different address each frame. Comparing one frame's address in the
            # other's snapshot reads unrelated bytes (the old first-match artifact).
            ka = {}
            kb = {}
            for st, reg, a, s in pa['u']:
                ka.setdefault((st, reg), (a, s))
            for st, reg, a, s in pb['u']:
                kb.setdefault((st, reg), (a, s))
            keys = sorted(set(ka) & set(kb))
            nd = 0
            nbytes = 0
            detail = []
            for k in keys:
                aa, sa = ka[k]
                ab, sb = kb[k]
                if sa != sb:
                    continue
                if not (BUF_ADDR <= aa and aa + sa <= BUF_ADDR + BUF_SIZE):
                    continue
                if not (BUF_ADDR <= ab and ab + sb <= BUF_ADDR + BUF_SIZE):
                    continue
                xa = ba[aa - BUF_ADDR: aa - BUF_ADDR + sa]
                xb = bb[ab - BUF_ADDR: ab - BUF_ADDR + sb]
                if xa != xb:
                    nd += 1
                    nbytes += sum(1 for j in range(sa) if xa[j] != xb[j])
                    detail.append((k, aa, ab, sa, xa, xb))
            print(" %3d  p%d p%d  %d/%d  %6d  %12d  %14d" %
                  (pos, pa['p'], pb['p'], pa['draws'], pb['draws'], len(keys), nd, nbytes))
            for k, aa, ab, s, xa, xb in detail[:4]:
                wa = struct.unpack("<%dI" % (s // 4), xa[:s // 4 * 4])
                wb = struct.unpack("<%dI" % (s // 4), xb[:s // 4 * 4])
                print("      u%d.%d  @0x%x vs @0x%x  +%d:" % (k[0], k[1], aa, ab, s))
                shown = 0
                for j in range(len(wa)):
                    if wa[j] != wb[j]:
                        fa = struct.unpack("<f", struct.pack("<I", wa[j]))[0]
                        fb = struct.unpack("<f", struct.pack("<I", wb[j]))[0]
                        print("        +%03x  %08x -> %08x   f32 %12.5f -> %12.5f"
                              % (j * 4, wa[j], wb[j], fa, fb))
                        shown += 1
                        if shown >= 8:
                            print("        ... more")
                            break


if __name__ == "__main__":
    main()