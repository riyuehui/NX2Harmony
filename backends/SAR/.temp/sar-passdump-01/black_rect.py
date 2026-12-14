"""Full extent of the region that is pure black in one frame and rendered in the next."""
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
    # black in a AND c, non-black in b  -> the intermittent region
    sel = [i for i in range(w * h)
           if max(a[i]) == 0 and max(c[i]) == 0 and max(b[i]) > 0]
    print("== frame %d: black-in-a&c but lit-in-b : %d px" % (f, len(sel)))
    if not sel:
        continue
    xs = [i % w for i in sel]
    ys = [i // w for i in sel]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    print("   quarter bbox (%d,%d)-(%d,%d)  size %dx%d" % (x0, y0, x1, y1, x1 - x0 + 1, y1 - y0 + 1))
    print("   FULL    bbox (%d,%d)-(%d,%d)  size %dx%d"
          % (x0 * 4, y0 * 4, (x1 + 1) * 4 - 1, (y1 + 1) * 4 - 1,
             (x1 - x0 + 1) * 4, (y1 - y0 + 1) * 4))
    # fill ratio inside bbox
    area = (x1 - x0 + 1) * (y1 - y0 + 1)
    print("   fill %d/%d = %.1f%%" % (len(sel), area, 100.0 * len(sel) / area))
    # per-row extent to see if it is a clean rectangle
    rows = {}
    for i in sel:
        y = i // w
        x = i % w
        if y not in rows:
            rows[y] = [x, x, 0]
        rows[y][0] = min(rows[y][0], x)
        rows[y][1] = max(rows[y][1], x)
        rows[y][2] += 1
    ys_s = sorted(rows)
    print("   rows %d..%d ; first/last 6 rows (y: xmin-xmax n):" % (ys_s[0], ys_s[-1]))
    for y in ys_s[:6] + ys_s[-6:]:
        print("      %3d: %3d-%3d n=%d" % (y, rows[y][0], rows[y][1], rows[y][2]))
    # alignment hints
    print("   full-res x0=%d (mod64=%d mod128=%d)  y0=%d (mod64=%d mod128=%d)"
          % (x0 * 4, (x0 * 4) % 64, (x0 * 4) % 128, y0 * 4, (y0 * 4) % 64, (y0 * 4) % 128))
    print("   full-res w=%d h=%d" % ((x1 - x0 + 1) * 4, (y1 - y0 + 1) * 4))
    print()