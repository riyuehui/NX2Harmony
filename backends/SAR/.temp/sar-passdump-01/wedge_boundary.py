# Extract the exact left boundary of the changed region per scanline and fit a
# line, to test whether the artifact is one triangle of a fullscreen quad strip.
import os
from PIL import Image

LOC = r"D:\server\NX2Harmony\NX2Harmony\backends\SAR\.temp\sar-passdump-01"
THR = 24


def load(fr, s):
    im = Image.open(os.path.join(LOC, 'r3fr_flicker_%06d_%s.png' % (fr, s))).convert('RGB')
    return im.size, list(im.getdata())


for fr in (335, 448, 408):
    (w, h), A = load(fr, 'a')
    _, B = load(fr, 'b')
    pts = []
    for y in range(h):
        base = y * w
        first = None
        last = None
        cnt = 0
        for x in range(w):
            a = A[base + x]
            b = B[base + x]
            if max(abs(b[0] - a[0]), abs(b[1] - a[1]), abs(b[2] - a[2])) > THR:
                if first is None:
                    first = x
                last = x
                cnt += 1
        if first is not None and cnt > 20:
            pts.append((y, first, last, cnt))
    print('=== frame %d : %d scanlines with a changed run ===' % (fr, len(pts)))
    if not pts:
        continue
    print('  y    first_x  last_x  count   first_x/w   y/h')
    for (y, f, l, c) in pts[::max(1, len(pts) // 18)]:
        print('  %3d  %5d  %5d  %5d    %.4f    %.4f' % (y, f, l, c, f / w, y / h))
    # least squares fit first_x = m*y + c
    n = len(pts)
    sy = sum(p[0] for p in pts)
    sx = sum(p[1] for p in pts)
    syy = sum(p[0] * p[0] for p in pts)
    sxy = sum(p[0] * p[1] for p in pts)
    den = n * syy - sy * sy
    if den:
        m = (n * sxy - sy * sx) / den
        c = (sx - m * sy) / n
        resid = max(abs(p[1] - (m * p[0] + c)) for p in pts)
        print('  FIT first_x = %.4f * y + %.2f   (max residual %.1f px)' % (m, c, resid))
        print('  slope in normalized coords: dx_norm/dy_norm = %.4f  (image w/h = %.4f)' % (
            m * h / w, w / h))
        print('  boundary at y=0: x=%.1f ; at y=%d: x=%.1f' % (c, h - 1, m * (h - 1) + c))
    # is the changed run contiguous to the right edge?
    toedge = sum(1 for p in pts if p[2] >= w - 3)
    print('  scanlines whose changed run reaches the right edge: %d / %d' % (toedge, n))
    print()