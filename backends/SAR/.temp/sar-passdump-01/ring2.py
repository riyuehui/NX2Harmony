"""Parse the A-B-A ring dump and compare its frames.

The window holds the pre-spike frame, the spike and the revert. If pre-spike and
revert are near-identical while the spike differs, the event is a true two-state
alternation and the differing state can be isolated.
"""
import os
import re
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, os.environ.get("RINGDIR", "rH_aba"), "passdump")

frame_re = re.compile(r'^== (?:flicker )?frame (\d+)')
pass_re = re.compile(r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) ')


def parse():
    frames = OrderedDict()
    cur = None
    for ln in open(os.path.join(PD, "index.txt"), encoding="utf-8", errors="replace"):
        ln = ln.rstrip("\n")
        m = frame_re.match(ln)
        if m:
            cur = int(m.group(1))
            frames[cur] = []
            continue
        m = pass_re.match(ln)
        if m and cur is not None:
            frames[cur].append(dict(p=int(m.group(1)), w=int(m.group(2)),
                                    h=int(m.group(3)), draws=int(m.group(6)),
                                    hdr=ln))
    return frames


def att(p, kind):
    pre = "p%d_%s_" % (p, kind)
    for f in os.listdir(PD):
        if f.startswith(pre) and f.endswith(".raw"):
            return os.path.join(PD, f), f
    return None, None


def stats(b):
    n = len(b) // 4
    tot = 0
    black = 0
    for i in range(n):
        o = i * 4
        v = b[o] + b[o + 1] + b[o + 2]
        tot += v
        if v == 0:
            black += 1
    return tot / (3.0 * n), 100.0 * black / n


def main():
    fr = parse()
    print("frames: %s" % list(fr))
    for f, ps in fr.items():
        print("  frame %d: %d passes %s" %
              (f, len(ps), " ".join("%d(%dx%d,%dd)" % (p['p'], p['w'], p['h'], p['draws']) for p in ps)))

    pairs = [(331, 333), (331, 332), (332, 333)]
    if len(sys.argv) > 2:
        pairs = [(int(sys.argv[1]), int(sys.argv[2]))]
    for a, b in pairs:
        if a not in fr or b not in fr:
            print("missing frame %d/%d" % (a, b))
            continue
        print("\n== frame %d vs %d ==" % (a, b))
        print(" pos  passA passB   WxH       drawsA/B   diffBytes    meanA   meanB  blackA% blackB%")
        for i, (pa, pb) in enumerate(zip(fr[a], fr[b])):
            fa, na = att(pa['p'], 'c0')
            fb, nb = att(pb['p'], 'c0')
            if fa is None or fb is None:
                print(" %3d  p%d p%d  %dx%d  %d/%d   (no colour attachment)" %
                      (i, pa['p'], pb['p'], pa['w'], pa['h'], pa['draws'], pb['draws']))
                continue
            x = open(fa, 'rb').read()
            y = open(fb, 'rb').read()
            n = min(len(x), len(y))
            z = (int.from_bytes(x[:n], 'big') ^ int.from_bytes(y[:n], 'big')).to_bytes(n, 'big')
            k = n - z.count(b'\x00')
            ma, ba = stats(x)
            mb, bb = stats(y)
            print(" %3d  p%d p%d  %dx%d  %d/%d  %9d  %7.2f %7.2f  %6.2f %6.2f" %
                  (i, pa['p'], pb['p'], pa['w'], pa['h'], pa['draws'], pb['draws'],
                   k, ma, mb, ba, bb))


if __name__ == "__main__":
    main()