"""Uniform bindings per pass across the A-B-A ring frames.

The probe now logs u<stage>.<reg>@addr+size for every draw. Compare what the
present pass (and the first bright pass) bind in each frame: a stable address
across frames is a range the next BUF dump can target exactly.
"""
import os
import re
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, "rH_aba", "passdump")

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
            pend = dict(p=int(m.group(1)), w=int(m.group(2)), draws=int(m.group(6)), u=[])
            frames[cur].append(pend)
            continue
        if pend is not None and ln.strip().startswith("draw "):
            for g in u_re.finditer(ln):
                t = (int(g.group(1)), int(g.group(2)), int(g.group(3), 16), int(g.group(4), 16))
                if t not in pend['u']:
                    pend['u'].append(t)
    return frames


def main():
    fr = parse()
    order = sorted(fr)
    for pos in (9, 2, 3):
        print("\n===== pos %d =====" % pos)
        for f in order:
            p = fr[f][pos]
            print(" frame %d p%d (%dx%d, %d draws): %d distinct uniform bindings"
                  % (f, p['p'], p['w'], p['w'], p['draws'], len(p['u'])))
            for st, reg, addr, size in p['u'][:12]:
                print("    u%d.%d @0x%x +0x%x (%d B)" % (st, reg, addr, size, size))
            if len(p['u']) > 12:
                print("    ... %d more" % (len(p['u']) - 12))
        addrs = [set((st, reg, size) for st, reg, a, s in fr[f][pos]['u']) for f in order]
        base = addrs[0]
        print("  binding (stage,reg,size) sets identical across frames: %s"
              % all(a == base for a in addrs))
        for i, f in enumerate(order):
            aa = set(a for st, reg, a, s in fr[f][pos]['u'])
            print("    frame %d distinct addresses: %d" % (f, len(aa)))


if __name__ == "__main__":
    main()