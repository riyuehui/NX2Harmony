"""Measure exactly what changes inside the cells the detector flagged (70,71,72)."""
from pathlib import Path
from collections import Counter
from PIL import Image

DIR = Path(__file__).resolve().parent / "rF_flicker"
W, H = 462, 316
NC, NR = 16, 9  # verified against log: cell70=(col6,row4), cell43=(col11,row2), cell87=(col7,row5)
CW, CH = W / NC, H / NR


def cellbox(c):
    col, row = c % NC, c // NC
    return (int(col * CW), int(row * CH), int((col + 1) * CW), int((row + 1) * CH))


def load(f, t):
    return list(Image.open(DIR / ("flicker_%06d_%s.png" % (f, t))).convert("RGB").getdata())


for f in (273, 274):
    a, b, c = load(f, "a"), load(f, "b"), load(f, "c")
    print("== frame %d" % f)
    for cell in (70, 71, 72):
        x0, y0, x1, y1 = cellbox(cell)
        idx = [y * W + x for y in range(y0, y1) for x in range(x0, x1)]
        ma = sum(max(a[i]) for i in idx) / len(idx)
        mb = sum(max(b[i]) for i in idx) / len(idx)
        mc = sum(max(c[i]) for i in idx) / len(idx)
        print("  cell%d q(%d,%d)-(%d,%d) n=%d  mean a=%.2f b=%.2f c=%.2f"
              % (cell, x0, y0, x1, y1, len(idx), ma, mb, mc))
        ch = [(i, a[i], b[i], c[i]) for i in idx if abs(max(b[i]) - max(a[i])) > 10]
        print("    changed>10: %d" % len(ch))
        if ch:
            xs = [i % W for i, _, _, _ in ch]
            ys = [i // W for i, _, _, _ in ch]
            print("    bbox q(%d,%d)-(%d,%d)" % (min(xs), min(ys), max(xs), max(ys)))
            print("    top a:", Counter(p for _, p, _, _ in ch).most_common(4))
            print("    top b:", Counter(p for _, _, p, _ in ch).most_common(4))
            print("    top c:", Counter(p for _, _, _, p in ch).most_common(4))
            print("    samples:", [(p, q, r) for _, p, q, r in ch[:6]])
            d = [max(q) - max(p) for _, p, q, _ in ch]
            print("    b-a min%d max%d mean%.1f" % (min(d), max(d), sum(d) / len(d)))
            rat = [max(q) / max(p) for _, p, q, _ in ch if max(p) > 0]
            if rat:
                print("    b/a min%.2f max%.2f mean%.2f" % (min(rat), max(rat), sum(rat) / len(rat)))
            bk = [abs(max(r) - max(p)) for _, p, _, r in ch]
            print("    |c-a| mean%.2f max%d" % (sum(bk) / len(bk), max(bk)))
    print()