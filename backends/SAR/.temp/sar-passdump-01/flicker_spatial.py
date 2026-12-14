# Local-only spatial analysis of flicker triplets (no external services).
# 646x457 PNGs are a 1/4 downscale of the 2584x1828 presented buffer.
import os
from PIL import Image

LOC = r"D:\server\NX2Harmony\NX2Harmony\backends\SAR\.temp\sar-passdump-01"


def load(fr, s):
    p = os.path.join(LOC, 'r3fr_flicker_%06d_%s.png' % (fr, s))
    im = Image.open(p).convert('RGB')
    return im, list(im.getdata())


def stats(px):
    n = len(px)
    r = sum(p[0] for p in px) / n
    g = sum(p[1] for p in px) / n
    b = sum(p[2] for p in px) / n
    return r, g, b


def diffmap(A, B, w, h, thr=8):
    """bounding box + count of pixels whose max channel delta exceeds thr"""
    cnt = 0
    minx, miny, maxx, maxy = w, h, -1, -1
    sr = sg = sb = 0
    for y in range(h):
        base = y * w
        for x in range(w):
            a = A[base + x]
            b = B[base + x]
            dr = b[0] - a[0]
            dg = b[1] - a[1]
            db = b[2] - a[2]
            if max(abs(dr), abs(dg), abs(db)) > thr:
                cnt += 1
                sr += dr
                sg += dg
                sb += db
                if x < minx: minx = x
                if x > maxx: maxx = x
                if y < miny: miny = y
                if y > maxy: maxy = y
    if cnt == 0:
        return 0, None, (0, 0, 0)
    return cnt, (minx, miny, maxx, maxy), (sr / cnt, sg / cnt, sb / cnt)


for fr in (335, 408, 448):
    ia, A = load(fr, 'a')
    ib, B = load(fr, 'b')
    ic, C = load(fr, 'c')
    w, h = ia.size
    print('=== frame %d  (%dx%d) ===' % (fr, w, h))
    for nm, px in (('a', A), ('b', B), ('c', C)):
        r, g, b = stats(px)
        print('  %s mean R=%7.3f G=%7.3f B=%7.3f' % (nm, r, g, b))
    for nm, X, Y in (('b-a', A, B), ('c-b', B, C), ('c-a', A, C)):
        cnt, box, avg = diffmap(X, Y, w, h)
        if box:
            print('  %s : %d px (%.2f%%) bbox x[%d..%d] y[%d..%d]  avg delta R=%+.2f G=%+.2f B=%+.2f' % (
                nm, cnt, 100.0 * cnt / (w * h), box[0], box[2], box[1], box[3],
                avg[0], avg[1], avg[2]))
        else:
            print('  %s : no pixel exceeds threshold' % nm)
    # 12x12 cell grid means (the detector uses 144 cells)
    print('  -- 12x12 cell mean luminance, b minus a --')
    cw, ch = w // 12, h // 12
    rows = []
    for cy in range(12):
        row = []
        for cx in range(12):
            sa = sb = 0
            n = 0
            for y in range(cy * ch, min((cy + 1) * ch, h)):
                for x in range(cx * cw, min((cx + 1) * cw, w)):
                    i = y * w + x
                    sa += sum(A[i]) / 3.0
                    sb += sum(B[i]) / 3.0
                    n += 1
            row.append((sb - sa) / n)
        rows.append(row)
    for cy, row in enumerate(rows):
        print('   row%2d ' % cy + ' '.join('%+6.1f' % v for v in row))
    print()