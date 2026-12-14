"""Tone-curve signature of the present attachment, ring frames.

Run F's flicker lifted dark pixels and darkened bright ones (a tone/contrast
curve change), not a uniform gain. Check whether the ring's spiking pair shows
the same signature, and compare against a control pair whose commands are also
identical.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, "rG_ring", "passdump")
FR = {252: 1145, 253: 1155, 254: 1165, 255: 1175}


def raw(frame, pos):
    p = FR[frame] + pos
    for f in os.listdir(PD):
        if f.startswith("p%d_c0_" % p) and f.endswith(".raw"):
            return open(os.path.join(PD, f), "rb").read(), f
    return None, None


def curve(a, b, label):
    n = len(a) // 4
    buckets = [(0, 0), (1, 3), (4, 7), (8, 15), (16, 31), (32, 63),
               (64, 127), (128, 255)]
    cnt = [0] * len(buckets)
    sa = [0] * len(buckets)
    sb = [0] * len(buckets)
    for i in range(n):
        o = i * 4
        la = (a[o] * 299 + a[o + 1] * 587 + a[o + 2] * 114) // 1000
        lb = (b[o] * 299 + b[o + 1] * 587 + b[o + 2] * 114) // 1000
        for k, (lo, hi) in enumerate(buckets):
            if lo <= la <= hi:
                cnt[k] += 1
                sa[k] += la
                sb[k] += lb
                break
    print("\n%s   (%d px)" % (label, n))
    print("  %-10s %9s %9s %9s %9s %8s" %
          ("A luma", "pixels", "meanA", "meanB", "B-A", "B/A"))
    for k, (lo, hi) in enumerate(buckets):
        if not cnt[k]:
            continue
        ma = sa[k] / cnt[k]
        mb = sb[k] / cnt[k]
        r = (mb / ma) if ma > 0.01 else float('nan')
        print("  %-10s %9d %9.2f %9.2f %+9.2f %8.3f" %
              ("%d-%d" % (lo, hi), cnt[k], ma, mb, mb - ma, r))


def spatial(a, b, w, h, label):
    """Row-band profile of mean absolute difference."""
    print("\n%s row bands (mean |B-A| over RGB):" % label)
    bands = 8
    for k in range(bands):
        y0 = h * k // bands
        y1 = h * (k + 1) // bands
        tot = 0
        cnt = 0
        for y in range(y0, y1):
            base = y * w * 4
            for x in range(0, w, 4):
                o = base + x * 4
                tot += abs(a[o] - b[o]) + abs(a[o + 1] - b[o + 1]) + abs(a[o + 2] - b[o + 2])
                cnt += 3
        print("  rows %4d-%4d : %7.3f" % (y0, y1 - 1, tot / max(cnt, 1)))


def main():
    pos = int(sys.argv[1]) if len(sys.argv) > 1 else 9
    pairs = [(254, 255), (252, 253)]
    for fa, fb in pairs:
        a, na = raw(fa, pos)
        b, nb = raw(fb, pos)
        if a is None or b is None:
            print("missing attachment for %d/%d pos %d" % (fa, fb, pos))
            continue
        w, h = (1920, 1080) if pos == 9 else (1280, 720)
        curve(a, b, "pos %d frame %d -> %d" % (pos, fa, fb))


if __name__ == "__main__":
    main()