"""Characterise the bright-chain change in the A-B-A window.

pos 2 is the origin (pos 4/6/8 track it, pos 9 is a faithful 0.4444-area blit).
A pure multiplicative gain points at one exposure scalar; a luma-dependent curve
points at tone mapping. Also check the dark chain (pos 3/5/7) as a control.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, "rH_aba", "passdump")
FR = {329: 1683, 330: 1693, 331: 1703, 332: 1713, 333: 1723}


def att(frame, pos):
    p = FR[frame] + pos
    for f in os.listdir(PD):
        if f.startswith("p%d_c0_" % p) and f.endswith(".raw"):
            return open(os.path.join(PD, f), "rb").read()
    return None


def curve(a, b, label):
    n = len(a) // 4
    buckets = [(0, 0), (1, 7), (8, 31), (32, 63), (64, 95), (96, 127),
               (128, 159), (160, 191), (192, 223), (224, 255)]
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
    print("\n%s  (%d px)" % (label, n))
    print("  %-10s %9s %9s %9s %8s" % ("A luma", "pixels", "meanA", "meanB", "B/A"))
    for k, (lo, hi) in enumerate(buckets):
        if not cnt[k]:
            continue
        ma = sa[k] / cnt[k]
        mb = sb[k] / cnt[k]
        print("  %-10s %9d %9.2f %9.2f %8.4f" %
              ("%d-%d" % (lo, hi), cnt[k], ma, mb, (mb / ma) if ma > 0.01 else float('nan')))


def main():
    for pos in (2, 9, 3):
        for a, b in ((331, 332), (332, 333)):
            x, y = att(a, pos), att(b, pos)
            if x is None or y is None:
                print("missing pos %d %d/%d" % (pos, a, b))
                continue
            curve(x, y, "pos %d  frame %d -> %d" % (pos, a, b))


if __name__ == "__main__":
    main()