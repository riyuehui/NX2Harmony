# Is the artifact wedge flat-coloured or textured? Flat => constant shader output
# (bad interpolant / constant texture sample). Textured => wrong UV or wrong image.
import os
from PIL import Image

LOC = r"D:\server\NX2Harmony\NX2Harmony\backends\SAR\.temp\sar-passdump-01"
Y0, Y1 = 46, 409
CW, CH = 646, 364


def load(fr, s):
    im = Image.open(os.path.join(LOC, 'r3fr_flicker_%06d_%s.png' % (fr, s))).convert('RGB')
    return im.size, list(im.getdata())


for fr in (335, 448):
    (w, h), A = load(fr, 'a')
    _, B = load(fr, 'b')
    # wedge = upper-right triangle of the content rect: x/cw > y/ch
    vals = []
    hist = {}
    for y in range(Y0, Y1 + 1):
        yc = y - Y0
        xmin = int(yc * CW / CH) + 1
        base = y * w
        for x in range(max(0, xmin), w):
            p = B[base + x]
            vals.append(p)
            hist[p] = hist.get(p, 0) + 1
    n = len(vals)
    mr = sum(p[0] for p in vals) / n
    mg = sum(p[1] for p in vals) / n
    mb = sum(p[2] for p in vals) / n
    vr = sum((p[0] - mr) ** 2 for p in vals) / n
    vg = sum((p[1] - mg) ** 2 for p in vals) / n
    vb = sum((p[2] - mb) ** 2 for p in vals) / n
    top = sorted(hist.items(), key=lambda kv: -kv[1])[:8]
    print('=== frame %d wedge (upper-right triangle), %d px ===' % (fr, n))
    print('  mean R=%.2f G=%.2f B=%.2f' % (mr, mg, mb))
    print('  stddev R=%.2f G=%.2f B=%.2f' % (vr ** .5, vg ** .5, vb ** .5))
    print('  distinct colours: %d' % len(hist))
    print('  top colours (RGB -> count, share):')
    for (c, k) in top:
        print('    %-16s %7d  %5.2f%%' % (str(c), k, 100.0 * k / n))
    # same triangle in the neighbour frame a, for reference
    valsA = []
    for y in range(Y0, Y1 + 1):
        yc = y - Y0
        xmin = int(yc * CW / CH) + 1
        base = y * w
        for x in range(max(0, xmin), w):
            valsA.append(A[base + x])
    na = len(valsA)
    print('  neighbour a same triangle: mean R=%.2f G=%.2f B=%.2f' % (
        sum(p[0] for p in valsA) / na, sum(p[1] for p in valsA) / na,
        sum(p[2] for p in valsA) / na))
    print()