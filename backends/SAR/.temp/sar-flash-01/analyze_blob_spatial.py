"""Local-only spatial analysis of the white-blob captures. No upload, no external service."""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
NEAR_WHITE = 240
# The blob/flicker captures are a 4x downscale of the 2584x1828 screen, so a 4px block
# here is 16 native pixels: the granularity a corruption block would show up at.
BLOCK = 4


def analyse(path):
    im = Image.open(path)
    rgb = im.convert("RGB")
    w, h = rgb.size
    grey = rgb.convert("L")
    hist = grey.histogram()
    total = w * h
    nw = sum(hist[NEAR_WHITE:])
    mask = grey.point(lambda v: 255 if v >= NEAR_WHITE else 0)
    bbox = mask.getbbox()
    print("== %s  %dx%d mode=%s" % (path.name, w, h, im.mode))
    print("   near-white(>=%d): %d / %d = %.2f%%" % (NEAR_WHITE, nw, total, 100.0 * nw / total))
    print("   bbox of near-white: %s" % (bbox,))
    if not bbox or nw == 0:
        return
    # Block occupancy: a fully white 16x16 block reads 255 after a box average.
    bw, bh = max(1, w // BLOCK), max(1, h // BLOCK)
    small = mask.resize((bw, bh), Image.BOX)
    sh = small.histogram()
    full = sh[255]
    partial = sum(sh[1:255])
    print("   %dx%d blocks of %dpx: fully white %d, partial %d, empty %d"
          % (bw, bh, BLOCK, full, partial, sh[0]))
    # Where the fully white blocks sit: row / column runs tell rectangle from scatter.
    px = small.load()
    rows, cols = [], []
    for y in range(bh):
        c = sum(1 for x in range(bw) if px[x, y] == 255)
        if c:
            rows.append((y, c))
    for x in range(bw):
        c = sum(1 for y in range(bh) if px[x, y] == 255)
        if c:
            cols.append((x, c))
    if rows:
        print("   full-block rows: %d rows, y %d..%d, max per row %d"
              % (len(rows), rows[0][0], rows[-1][0], max(c for _, c in rows)))
        print("   full-block cols: %d cols, x %d..%d, max per col %d"
              % (len(cols), cols[0][0], cols[-1][0], max(c for _, c in cols)))
        solid = sum(1 for _, c in rows if c == bw)
        print("   rows entirely white across the width: %d" % solid)
    # Colour of the near-white area: pure white (255,255,255) reads as a clear/corruption,
    # a tinted near-white reads as lit content.
    crop = rgb.crop(bbox)
    ch = crop.histogram()
    n = crop.size[0] * crop.size[1]
    means = [sum(i * ch[i] for i in range(256)) / float(n),
             sum(i * ch[256 + i] for i in range(256)) / float(n),
             sum(i * ch[512 + i] for i in range(256)) / float(n)]
    print("   bbox mean RGB: %.1f %.1f %.1f" % tuple(means))
    pure = sum(1 for p in crop.getdata() if p == (255, 255, 255))
    print("   pure 255,255,255 inside bbox: %d / %d = %.2f%%" % (pure, n, 100.0 * pure / n))


for name in sys.argv[1:]:
    analyse(HERE / name)
    print()