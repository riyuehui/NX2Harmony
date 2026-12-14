"""Locate the exact screen region that spikes, and classify additive vs multiplicative.

Read-only local PIL analysis of the 1/4-scale flicker triplets.
a = F-1, b = F (the spiking frame), c = F+1.
"""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
DIR = HERE / "rF_flicker"
SCALE = 4  # shots are quarter size


def load(frame, tag):
    p = DIR / ("flicker_%06d_%s.png" % (frame, tag))
    im = Image.open(p).convert("RGB")
    return im, list(im.getdata())


def bbox_of(diff, w, h, thr):
    xs, ys = [], []
    for i, d in enumerate(diff):
        if d > thr:
            xs.append(i % w)
            ys.append(i // w)
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys), len(xs)


def report(frame):
    ia, a = load(frame, "a")
    ib, b = load(frame, "b")
    ic, c = load(frame, "c")
    w, h = ia.size
    print("== frame %d  size %dx%d (full %dx%d)" % (frame, w, h, w * SCALE, h * SCALE))

    # luminance-ish: use max channel to catch any brightening
    la = [max(p) for p in a]
    lb = [max(p) for p in b]
    lc = [max(p) for p in c]
    d_ba = [lb[i] - la[i] for i in range(w * h)]
    d_cb = [lc[i] - lb[i] for i in range(w * h)]

    for thr in (8, 20, 40):
        bb = bbox_of(d_ba, w, h, thr)
        if bb:
            x0, y0, x1, y1, n = bb
            print("  b-a thr%3d: bbox q(%d,%d)-(%d,%d) full(%d,%d)-(%d,%d) px=%d"
                  % (thr, x0, y0, x1, y1,
                     x0 * SCALE, y0 * SCALE, (x1 + 1) * SCALE - 1, (y1 + 1) * SCALE - 1, n))
        else:
            print("  b-a thr%3d: none" % thr)

    # row / column profile of the brightening at thr 20
    rows = {}
    cols = {}
    for i, d in enumerate(d_ba):
        if d > 20:
            y, x = i // w, i % w
            rows[y] = rows.get(y, 0) + 1
            cols[x] = cols.get(x, 0) + 1
    if rows:
        ys = sorted(rows)
        xs = sorted(cols)
        print("  rows q%d..%d (full %d..%d), cols q%d..%d (full %d..%d)"
              % (ys[0], ys[-1], ys[0] * SCALE, (ys[-1] + 1) * SCALE - 1,
                 xs[0], xs[-1], xs[0] * SCALE, (xs[-1] + 1) * SCALE - 1))
        print("  per-row counts:", [(y, rows[y]) for y in ys])

    # additive vs multiplicative inside the strongest region
    bb = bbox_of(d_ba, w, h, 40)
    if bb:
        x0, y0, x1, y1, _ = bb
        samples = []
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                i = y * w + x
                if d_ba[i] > 40:
                    samples.append((la[i], lb[i], lc[i]))
        print("  region samples (a,b,c) first 12:", samples[:12])
        # additive: b-a constant; multiplicative: b/a constant
        deltas = [s[1] - s[0] for s in samples]
        ratios = [round(s[1] / s[0], 3) for s in samples if s[0] > 0]
        if deltas:
            print("  b-a: min%d max%d mean%.2f" % (min(deltas), max(deltas), sum(deltas) / len(deltas)))
        if ratios:
            print("  b/a: min%.3f max%.3f mean%.3f (n=%d)"
                  % (min(ratios), max(ratios), sum(ratios) / len(ratios), len(ratios)))
        # does c return to a?
        back = [abs(s[2] - s[0]) for s in samples]
        if back:
            print("  |c-a|: min%d max%d mean%.2f" % (min(back), max(back), sum(back) / len(back)))
    print()


if __name__ == "__main__":
    for f in ([int(x) for x in sys.argv[1:]] or [273, 274]):
        report(f)