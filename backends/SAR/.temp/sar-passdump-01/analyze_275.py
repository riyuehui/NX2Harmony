# Analyse the frames 273-275 dump: per-pass means, cross-frame identity, present
# transfer, and a targeted test for the main-diagonal wedge signature.
import os

LOC = r"D:\server\NX2Harmony\NX2Harmony\backends\SAR\.temp\sar-passdump-01"
FRAMES = {273: [1, 2, 3, 4, 5], 274: [7, 8, 9, 10, 11], 275: [13, 14, 15, 16, 17]}
ROLE = ['clear', 'scene653', 'scene652', 'sceneN', 'present']
PRESENT = (5, 11, 17)
W, H = 1280, 720


def load(i):
    fmt = '1920x1080' if i in PRESENT else '1280x720'
    b = open(os.path.join(LOC, 'f275_p%04d_c0_37_%s.raw' % (i, fmt)), 'rb').read()
    w, h = (1920, 1080) if i in PRESENT else (W, H)
    assert len(b) == w * h * 4, (i, len(b))
    return b, w, h


def ndiff(x, y):
    z = (int.from_bytes(x, 'big') ^ int.from_bytes(y, 'big')).to_bytes(len(x), 'big')
    return len(z) - z.count(b'\x00')


def mean(b, w, vw, vh):
    n = vw * vh
    s = [0, 0, 0, 0]
    for y in range(vh):
        row = b[y * w * 4: y * w * 4 + vw * 4]
        for c in range(4):
            s[c] += sum(row[c::4])
    return tuple(v / n for v in s)


def viewport(b, w):
    return b''.join(b[y * w * 4: y * w * 4 + W * 4] for y in range(H))


data = {}
print('=== per-pass means (0..255), viewport 1280x720 ===')
for f, ids in sorted(FRAMES.items()):
    for role, i in zip(ROLE, ids):
        b, w, h = load(i)
        data[(f, role)] = (b, w, h)
        m = mean(b, w, W, H)
        print('  %d p%04d %-9s R=%7.3f G=%7.3f B=%7.3f A=%7.3f' % (f, i, role, m[0], m[1], m[2], m[3]))
print()

print('=== cross-frame identity (viewport bytes) ===')
for role in ROLE:
    fs = sorted(FRAMES)
    for a in range(len(fs)):
        for b2 in range(a + 1, len(fs)):
            f1, f2 = fs[a], fs[b2]
            x = viewport(data[(f1, role)][0], data[(f1, role)][1])
            y = viewport(data[(f2, role)][0], data[(f2, role)][1])
            n = ndiff(x, y)
            print('  %-9s %d vs %d : %d / %d differ (%.3f%%)%s' % (
                role, f1, f2, n, len(x), 100.0 * n / len(x), '  IDENTICAL' if n == 0 else ''))
print()

print('=== present transfer (exact copy?) ===')
for f, ids in sorted(FRAMES.items()):
    bi, wi, _ = data[(f, 'sceneN')]
    bo, wo, _ = data[(f, 'present')]
    n = ndiff(viewport(bi, wi), viewport(bo, wo))
    print('  frame %d : %d differing bytes%s' % (f, n, '  EXACT COPY' if n == 0 else '  <-- NOT A COPY'))
print()

# Diagonal wedge test: split the viewport into the two triangles of the main
# diagonal (upper-right: x/W > y/H ; lower-left: x/W < y/H) and compare the
# per-triangle mean change between frames. A fullscreen-quad strip artifact
# changes ONE triangle far more than the other.
print('=== main-diagonal triangle split test (mean luminance per triangle) ===')


def tri_means(b, w):
    up = [0, 0, 0]
    lo = [0, 0, 0]
    nu = nl = 0
    for y in range(H):
        row = b[y * w * 4: y * w * 4 + W * 4]
        xsplit = int(y * W / H)
        for x in range(W):
            o = x * 4
            lum = (row[o] + row[o + 1] + row[o + 2]) / 3.0
            if x > xsplit:
                up[0] += row[o]; up[1] += row[o + 1]; up[2] += row[o + 2]; nu += 1
            elif x < xsplit:
                lo[0] += row[o]; lo[1] += row[o + 1]; lo[2] += row[o + 2]; nl += 1
    return (tuple(v / nu for v in up), tuple(v / nl for v in lo), nu, nl)


for role in ('scene653', 'scene652', 'sceneN', 'present'):
    print('  -- %s --' % role)
    prev = None
    for f in sorted(FRAMES):
        b, w, _ = data[(f, role)]
        up, lo, nu, nl = tri_means(b, w)
        if prev:
            du = tuple(up[k] - prev[0][k] for k in range(3))
            dl = tuple(lo[k] - prev[1][k] for k in range(3))
            print('    %d upper-right mean (%.2f,%.2f,%.2f) lower-left (%.2f,%.2f,%.2f)' % (
                f, up[0], up[1], up[2], lo[0], lo[1], lo[2]))
            print('       delta vs prev: upper (%+.3f,%+.3f,%+.3f)  lower (%+.3f,%+.3f,%+.3f)' % (
                du[0], du[1], du[2], dl[0], dl[1], dl[2]))
        else:
            print('    %d upper-right mean (%.2f,%.2f,%.2f) lower-left (%.2f,%.2f,%.2f)' % (
                f, up[0], up[1], up[2], lo[0], lo[1], lo[2]))
        prev = (up, lo)