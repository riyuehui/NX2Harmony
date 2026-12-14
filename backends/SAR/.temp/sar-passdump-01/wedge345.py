# Localise the flicker difference for run-345 frames 297(bright)/298(dark) and
# fit the boundary robustly in content coordinates. No external services.
import io
import sys
from PIL import Image

A = sys.argv[1] if len(sys.argv) > 1 else 'r345_flicker_000298_a.png'
B = sys.argv[2] if len(sys.argv) > 2 else 'r345_flicker_000298_b.png'

ia = Image.open(A).convert('RGB')
ib = Image.open(B).convert('RGB')
W, H = ia.size
pa = list(ia.getdata())
pb = list(ib.getdata())
print('image %dx%d  (surface/4)' % (W, H))

# letterbox: rows whose max channel is ~0 in BOTH images
def rowmax(p, y):
    return max(max(p[y * W + x]) for x in range(W))

ys = [y for y in range(H) if rowmax(pa, y) > 8 or rowmax(pb, y) > 8]
y0, y1 = min(ys), max(ys)
print('content rows %d..%d  height=%d  aspect=%.4f (1280/720=%.4f)' % (
    y0, y1, y1 - y0 + 1, W / float(y1 - y0 + 1), 1280 / 720.0))

# per-pixel difference
diff = [0] * (W * H)
nd = 0
for i in range(W * H):
    d = max(abs(pa[i][c] - pb[i][c]) for c in range(3))
    diff[i] = d
    if d > 8:
        nd += 1
print('pixels with max-channel diff > 8 : %d / %d (%.2f%%)' % (nd, W * H, 100.0 * nd / (W * H)))

xs = [i % W for i in range(W * H) if diff[i] > 8]
yy = [i // W for i in range(W * H) if diff[i] > 8]
if xs:
    print('diff bbox x %d..%d  y %d..%d' % (min(xs), max(xs), min(yy), max(yy)))

# 12x12 grid of mean diff
print()
print('=== mean abs diff grid (12 cols x 12 rows) ===')
GX, GY = 12, 12
for gy in range(GY):
    row = []
    for gx in range(GX):
        s = n = 0
        for y in range(gy * H // GY, (gy + 1) * H // GY):
            for x in range(gx * W // GX, (gx + 1) * W // GX):
                s += diff[y * W + x]
                n += 1
        row.append('%5.1f' % (s / float(n)))
    print(' '.join(row))

# boundary per scanline inside content: last x where diff>8 (right edge of changed region)
print()
print('=== per-scanline boundary (content coords) ===')
pts = []
for y in range(y0, y1 + 1):
    run = [x for x in range(W) if diff[y * W + x] > 8]
    if not run:
        continue
    lo, hi = min(run), max(run)
    pts.append((y - y0, lo, hi, len(run)))
for (cy, lo, hi, n) in pts[::max(1, len(pts) // 24)]:
    print('  cy=%3d  x %3d..%3d  n=%3d' % (cy, lo, hi, n))

# Theil-Sen on the RIGHT edge (hi) vs cy, normalised to content box
def theil_sen(xs_, ys_):
    sl = []
    n = len(xs_)
    for i in range(n):
        for j in range(i + 1, n):
            if xs_[j] != xs_[i]:
                sl.append((ys_[j] - ys_[i]) / float(xs_[j] - xs_[i]))
    sl.sort()
    return sl[len(sl) // 2] if sl else float('nan')

if len(pts) > 4:
    cw = float(W)
    ch = float(y1 - y0 + 1)
    for label, idx in (('LEFT edge', 1), ('RIGHT edge', 2)):
        cx = [p[0] for p in pts]
        ex = [p[idx] for p in pts]
        m = theil_sen(cx, ex)
        # intercept via median
        ic = sorted(ex[i] - m * cx[i] for i in range(len(cx)))
        b = ic[len(ic) // 2]
        print('%s: slope=%.4f px/row  intercept=%.2f px  normalised slope=%.4f' % (
            label, m, b, m * ch / cw))
        print('   expected for main diagonal: slope=%.4f  normalised=1.0000' % (cw / ch))
        print('   x at content top=%.1f  bottom=%.1f (expect 0 and %.0f)' % (b, b + m * ch, cw))

# two-triangle means in content coords (above vs below main diagonal)
print()
print('=== two-triangle means (content box, main diagonal) ===')
cw, ch = W, y1 - y0 + 1
for name, p in (('a(bright)', pa), ('b(dark)', pb)):
    up = [0, 0, 0, 0]
    dn = [0, 0, 0, 0]
    for cy in range(ch):
        for x in range(cw):
            # main diagonal from (0,0) to (cw,ch): above = x/cw < cy/ch
            v = p[(y0 + cy) * W + x]
            t = up if (x * ch < cy * cw) else dn
            for c in range(3):
                t[c] += v[c]
            t[3] += 1
    print('%s upper-right tri mean=%s n=%d | lower-left tri mean=%s n=%d' % (
        name,
        tuple(round(up[c] / float(up[3]), 2) for c in range(3)), up[3],
        tuple(round(dn[c] / float(dn[3]), 2) for c in range(3)), dn[3]))