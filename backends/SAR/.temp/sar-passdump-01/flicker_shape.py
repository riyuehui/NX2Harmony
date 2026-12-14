"""Classify the spiking pixels: colour, contiguity, row parity."""
from pathlib import Path
from PIL import Image

DIR = Path(__file__).resolve().parent / "rF_flicker"


def run(frame):
    a = Image.open(DIR / ("flicker_%06d_a.png" % frame)).convert("RGB")
    b = Image.open(DIR / ("flicker_%06d_b.png" % frame)).convert("RGB")
    w, h = a.size
    pa, pb = list(a.getdata()), list(b.getdata())

    hot = [i for i in range(w * h) if max(pb[i]) - max(pa[i]) > 150]
    print("== frame %d  hot(>150) px = %d of %d" % (frame, len(hot), w * h))
    if not hot:
        return

    # colour of the hot pixels in b
    from collections import Counter
    cb = Counter(pb[i] for i in hot)
    print("  top b colours:", cb.most_common(8))
    ca = Counter(pa[i] for i in hot)
    print("  top a colours:", ca.most_common(5))

    # grey vs coloured
    grey = sum(1 for i in hot if pb[i][0] == pb[i][1] == pb[i][2])
    print("  grey(r=g=b) in b: %d / %d" % (grey, len(hot)))

    xs = [i % w for i in hot]
    ys = [i // w for i in hot]
    print("  bbox q(%d,%d)-(%d,%d)" % (min(xs), min(ys), max(xs), max(ys)))

    # row parity
    even = sum(1 for y in ys if y % 2 == 0)
    print("  rows even %d / odd %d" % (even, len(ys) - even))
    rc = Counter(ys)
    print("  busiest rows:", rc.most_common(10))

    # horizontal run lengths on the busiest row
    ytop = rc.most_common(1)[0][0]
    row = sorted(x for x, y in zip(xs, ys) if y == ytop)
    runs, start, prev = [], row[0], row[0]
    for x in row[1:]:
        if x != prev + 1:
            runs.append((start, prev - start + 1))
            start = x
        prev = x
    runs.append((start, prev - start + 1))
    print("  row %d runs (start,len) first 20:" % ytop, runs[:20])
    print("  run length histogram:", Counter(l for _, l in runs).most_common(8))

    # vertical runs in the busiest column
    xc = Counter(xs).most_common(1)[0][0]
    col = sorted(y for x, y in zip(xs, ys) if x == xc)
    vruns, start, prev = [], col[0], col[0]
    for y in col[1:]:
        if y != prev + 1:
            vruns.append((start, prev - start + 1))
            start = y
        prev = y
    vruns.append((start, prev - start + 1))
    print("  col %d vruns first 20:" % xc, vruns[:20])
    print()


if __name__ == "__main__":
    for f in (273, 274):
        run(f)