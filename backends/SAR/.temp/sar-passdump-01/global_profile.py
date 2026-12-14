"""Global black fraction and row profile for the a/b/c triplet."""
from pathlib import Path
from PIL import Image

DIR = Path(__file__).resolve().parent / "rF_flicker"


def load(f, t):
    im = Image.open(DIR / ("flicker_%06d_%s.png" % (f, t))).convert("RGB")
    return im.size, list(im.getdata())


for f in (273, 274):
    (w, h), a = load(f, "a")
    _, b = load(f, "b")
    _, c = load(f, "c")
    print("== frame %d  (a=%d b=%d c=%d)" % (f, f - 1, f, f + 1))
    for tag, p in (("a", a), ("b", b), ("c", c)):
        n = len(p)
        black = sum(1 for q in p if max(q) == 0)
        mean = sum(max(q) for q in p) / n
        print("   %s: pure-black %6d/%d = %5.1f%%   mean(maxch) %6.2f"
              % (tag, black, n, 100.0 * black / n, mean))
    # row profile: black fraction per row band of 20 quarter-rows
    print("   rowband  black%%a  black%%b  black%%c   mean_a mean_b mean_c")
    for y0 in range(0, h, 20):
        y1 = min(y0 + 20, h)
        idx = range(y0 * w, y1 * w)
        row = []
        for p in (a, b, c):
            blk = sum(1 for i in idx if max(p[i]) == 0)
            mn = sum(max(p[i]) for i in idx) / len(idx)
            row.append((100.0 * blk / len(idx), mn))
        print("   %3d-%3d  %6.1f %6.1f %6.1f   %6.1f %6.1f %6.1f"
              % (y0, y1 - 1, row[0][0], row[1][0], row[2][0], row[0][1], row[1][1], row[2][1]))
    print()