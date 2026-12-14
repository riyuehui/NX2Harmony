# Robust (Theil-Sen) fit of the artifact boundary, expressed in the letterboxed
# 1280x720 game-content rectangle rather than the 646x457 presented-buffer image.
import os
from PIL import Image

LOC = r"D:\server\NX2Harmony\NX2Harmony\backends\SAR\.temp\sar-passdump-01"
THR = 24
Y0, Y1 = 46, 409          # content band found from the bbox of the change
CW, CH = 646, Y1 - Y0 + 1  # 646 x 364 -> aspect 1.7747 ~ 1280/720 = 1.7778


def load(fr, s):
    im = Image.open(os.path.join(LOC, 'r3fr_flicker_%06d_%s.png' % (fr, s))).convert('RGB')
    return im.size, list(im.getdata())


def median(v):
    v = sorted(v)
    n = len(v)
    return v[n // 2] if n % 2 else 0.5 * (v[n // 2 - 1] + v[n // 2])


for fr in (335, 448):
    (w, h), A = load(fr, 'a')
    _, B = load(fr, 'b')
    pts = []
    for y in range(Y0, Y1 + 1):
        base = y * w
        first = None
        cnt = 0
        for x in range(w):
            a = A[base + x]
            b = B[base + x]
            if max(abs(b[0] - a[0]), abs(b[1] - a[1]), abs(b[2] - a[2])) > THR:
                if first is None:
                    first = x
                cnt += 1
        if first is not None and cnt > 40:
            pts.append((y - Y0, first))
    # Theil-Sen: median of pairwise slopes over well-separated pairs
    slopes = []
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            dy = pts[j][0] - pts[i][0]
            if dy >= 40:
                slopes.append((pts[j][1] - pts[i][1]) / dy)
    m = median(slopes)
    c = median([x - m * y for (y, x) in pts])
    inl = sum(1 for (y, x) in pts if abs(x - (m * y + c)) <= 6)
    print('=== frame %d ===' % fr)
    print('  content rect %dx%d (aspect %.4f, 1280/720 = %.4f)' % (CW, CH, CW / CH, 1280 / 720))
    print('  scanlines used: %d' % len(pts))
    print('  Theil-Sen boundary: first_x = %.4f * y_content + %.2f' % (m, c))
    print('  inliers within 6 px: %d / %d (%.1f%%)' % (inl, len(pts), 100.0 * inl / len(pts)))
    print('  normalized slope (dx/cw)/(dy/ch) = %.4f   [1.0 = exact main diagonal]' % (m * CH / CW))
    print('  boundary x at content top (y=0): %.1f px ; at bottom (y=%d): %.1f px [expect 0 and %d]' % (
        c, CH - 1, m * (CH - 1) + c, CW))
    print()