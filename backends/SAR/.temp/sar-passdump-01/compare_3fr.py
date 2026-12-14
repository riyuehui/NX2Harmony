# Cross-frame per-pass comparison of the 3-frame pass dump (frames 300/301/302).
# All colour attachments are VK_FORMAT_R8G8B8A8_UNORM (0x25 = 37), tightly packed.
# Byte-diff counting uses C-level big-int XOR + bytes.count for speed (no numpy).
import os

LOC = r"D:\server\NX2Harmony\NX2Harmony\backends\SAR\.temp\sar-passdump-01"

FRAMES = {
    300: [1, 2, 3, 4, 5, 6, 7],
    301: [9, 10, 11, 12, 13],
    302: [15, 16, 17, 18, 19],
}
ROLE = {
    1: 'clear', 2: 'scene653', 3: 'scene652', 4: 'add1', 5: 'extra3',
    6: 'sceneN', 7: 'present',
    9: 'clear', 10: 'scene653', 11: 'scene652', 12: 'sceneN', 13: 'present',
    15: 'clear', 16: 'scene653', 17: 'scene652', 18: 'sceneN', 19: 'present',
}
PRESENT = (7, 13, 19)


def path(i):
    fmt = '1920x1080' if i in PRESENT else '1280x720'
    return os.path.join(LOC, 'f3fr_p%04d_c0_37_%s.raw' % (i, fmt))


def load(i):
    b = open(path(i), 'rb').read()
    w, h = (1920, 1080) if i in PRESENT else (1280, 720)
    assert len(b) == w * h * 4, (i, len(b))
    return b, w, h


def ndiff(x, y):
    """number of differing bytes, C-level"""
    assert len(x) == len(y)
    z = (int.from_bytes(x, 'big') ^ int.from_bytes(y, 'big')).to_bytes(len(x), 'big')
    return len(z) - z.count(b'\x00')


def mean(b, w, vw, vh):
    n = vw * vh
    sr = sg = sb = sa = 0
    for y in range(vh):
        row = b[y * w * 4: y * w * 4 + vw * 4]
        sr += sum(row[0::4])
        sg += sum(row[1::4])
        sb += sum(row[2::4])
        sa += sum(row[3::4])
    return (sr / n, sg / n, sb / n, sa / n)


def viewport(b, w):
    return b''.join(b[y * w * 4: y * w * 4 + 1280 * 4] for y in range(720))


data = {}
print('=== per-pass means (0..255) ===')
print('frame pass  role       size        full R     G      B      A   |  vp R      G      B      A')
for f, ids in sorted(FRAMES.items()):
    for i in ids:
        b, w, h = load(i)
        data[(f, i)] = (b, w, h)
        m = mean(b, w, w, h)
        v = mean(b, w, 1280, 720)
        print('%5d p%04d  %-10s %4dx%-4d  %7.3f %6.3f %6.3f %6.3f | %7.3f %6.3f %6.3f %6.3f' % (
            f, i, ROLE[i], w, h, m[0], m[1], m[2], m[3], v[0], v[1], v[2], v[3]))
    print()

print('=== cross-frame byte identity (aligned by role, full attachment) ===')
byrole = {}
for (f, i), (b, w, h) in data.items():
    byrole.setdefault(ROLE[i], {})[f] = b
for role in ['clear', 'scene653', 'scene652', 'sceneN', 'present', 'add1', 'extra3']:
    d = byrole.get(role, {})
    fs = sorted(d)
    for a in range(len(fs)):
        for b2 in range(a + 1, len(fs)):
            f1, f2 = fs[a], fs[b2]
            n = ndiff(d[f1], d[f2])
            print('%-10s %d vs %d : differing bytes %d / %d (%.4f%%)%s' % (
                role, f1, f2, n, len(d[f1]), 100.0 * n / len(d[f1]),
                '  <-- IDENTICAL' if n == 0 else ''))
print()

print('=== present transfer check (viewport 1280x720, texel exact) ===')
for (f, src, dst) in [(300, 6, 7), (301, 12, 13), (302, 18, 19)]:
    bi, wi, hi = data[(f, src)]
    bo, wo, ho = data[(f, dst)]
    vi = viewport(bi, wi)
    vo = viewport(bo, wo)
    n = ndiff(vi, vo)
    print('frame %d  p%04d -> p%04d : differing bytes %d / %d (%.4f%%)%s' % (
        f, src, dst, n, len(vi), 100.0 * n / len(vi),
        '  <-- EXACT COPY' if n == 0 else ''))
print()

print('=== outside-viewport region of present targets (x>=1280 or y>=720) ===')
for (f, dst) in [(300, 7), (301, 13), (302, 19)]:
    b, w, h = data[(f, dst)]
    tot = 0
    nz = 0
    for y in range(h):
        row = b[y * w * 4: (y + 1) * w * 4]
        if y < 720:
            seg = row[1280 * 4:]
        else:
            seg = row
        tot += len(seg)
        nz += len(seg) - seg.count(b'\x00')
    print('frame %d p%04d : outside bytes %d, non-zero %d' % (f, dst, tot, nz))