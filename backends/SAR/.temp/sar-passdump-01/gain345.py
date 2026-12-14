# Decide whether the 297->298 change is a global multiplicative gain or a
# localised region edit. Uses per-pixel and per-cell ratios. Local only.
import sys
from collections import Counter
from PIL import Image

A = sys.argv[1] if len(sys.argv) > 1 else 'r345_flicker_000298_a.png'
B = sys.argv[2] if len(sys.argv) > 2 else 'r345_flicker_000298_b.png'
ia = Image.open(A).convert('RGB')
ib = Image.open(B).convert('RGB')
W, H = ia.size
pa = list(ia.getdata())
pb = list(ib.getdata())

# content box by row MEAN (robust to stray bright pixels)
def rowmean(p, y):
    s = 0
    for x in range(W):
        v = p[y * W + x]
        s += v[0] + v[1] + v[2]
    return s / float(3 * W)

ys = [y for y in range(H) if rowmean(pa, y) > 1.0 or rowmean(pb, y) > 1.0]
y0, y1 = min(ys), max(ys)
ch = y1 - y0 + 1
print('content rows %d..%d height=%d aspect=%.4f (1280/720=%.4f)' % (
    y0, y1, ch, W / float(ch), 1280 / 720.0))

# per-pixel ratio on luminance, only where a is bright enough to be meaningful
rat = []
for y in range(y0, y1 + 1):
    for x in range(W):
        i = y * W + x
        va = pa[i]
        vb = pb[i]
        la = 0.299 * va[0] + 0.587 * va[1] + 0.114 * va[2]
        lb = 0.299 * vb[0] + 0.587 * vb[1] + 0.114 * vb[2]
        if la >= 25:
            rat.append(lb / la)
rat.sort()
n = len(rat)
print('pixels with luminance(a)>=25 : %d' % n)
if n:
    def q(f):
        return rat[min(n - 1, int(f * n))]
    print('ratio b/a quantiles: p05=%.4f p25=%.4f p50=%.4f p75=%.4f p95=%.4f' % (
        q(.05), q(.25), q(.50), q(.75), q(.95)))
    print('mean=%.4f  min=%.4f  max=%.4f' % (sum(rat) / n, rat[0], rat[-1]))
    h = Counter(round(r, 1) for r in rat)
    print('ratio histogram (0.1 bins): %s' % sorted(h.items()))

# per-cell means and ratios, 12x12 over content box
print()
print('=== per-cell mean luminance a / b / ratio (12x12 over content) ===')
GX, GY = 12, 12
print('%-6s' % 'row', ' '.join('%7s' % ('c%d' % g) for g in range(GX)))
for gy in range(GY):
    cells = []
    for gx in range(GX):
        sa = sb = 0.0
        cnt = 0
        for y in range(y0 + gy * ch // GY, y0 + (gy + 1) * ch // GY):
            for x in range(gx * W // GX, (gx + 1) * W // GX):
                i = y * W + x
                va, vb = pa[i], pb[i]
                sa += 0.299 * va[0] + 0.587 * va[1] + 0.114 * va[2]
                sb += 0.299 * vb[0] + 0.587 * vb[1] + 0.114 * vb[2]
                cnt += 1
        ma, mb = sa / cnt, sb / cnt
        cells.append('%7s' % ('%.1f/%.1f' % (ma, mb) if ma < 1 else '%.3f' % (mb / ma)))
    print('%-6d' % gy, ' '.join(cells))

# channel-wise global ratio
print()
tot_a = [0, 0, 0]
tot_b = [0, 0, 0]
cnt = 0
for y in range(y0, y1 + 1):
    for x in range(W):
        i = y * W + x
        for c in range(3):
            tot_a[c] += pa[i][c]
            tot_b[c] += pb[i][c]
        cnt += 1
print('content mean a=%s b=%s ratio=%s' % (
    tuple(round(t / float(cnt), 3) for t in tot_a),
    tuple(round(t / float(cnt), 3) for t in tot_b),
    tuple(round(tot_b[c] / float(tot_a[c]), 4) if tot_a[c] else 0 for c in range(3))))