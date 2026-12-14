# Localize the bright flash inside ONE dumped frame (frame 300, brightness 37.3 -> 84.6).
# Chain (validated): p0001 clear -> p0002 (653 draws) -> p0003 (652 draws, other target)
#   -> p0004 (1 draw, blend 0x1, reads p0003) -> p0005 (3 draws) -> p0006 (298 draws, reads p0005)
#   -> p0007 (1 draw, blend 0, present 1920x1080, reads p0006)
# All colour targets are RGBA8 UNORM. Scene targets 1280x720, present 1920x1080 with vp 1280x720.
import sys

W, H = 1280, 720
OW, OH = 1920, 1080
PRE = 'f300b_'

def load(name, w, h):
    p = PRE + name
    b = open(p, 'rb').read()
    assert len(b) == w * h * 4, (p, len(b))
    return b

def mean_rgb(b, w, h, x0=0, y0=0, rw=None, rh=None):
    rw = w if rw is None else rw
    rh = h if rh is None else rh
    s = [0, 0, 0, 0]
    n = 0
    for y in range(y0, y0 + rh):
        base = (y * w + x0) * 4
        row = b[base:base + rw * 4]
        for x in range(rw):
            i = x * 4
            s[0] += row[i]; s[1] += row[i+1]; s[2] += row[i+2]; s[3] += row[i+3]
            n += 1
    return [v / float(n) for v in s], n

def sub(a, b, w, h):
    # per-texel signed difference a-b for RGB, return stats + bbox of |d|>2
    out = bytearray(w * h * 4)
    s = [0, 0, 0]
    mx = [0, 0, 0]
    bbox = [w, h, -1, -1]
    nbig = 0
    n = w * h
    for i in range(n):
        j = i * 4
        big = False
        for c in range(3):
            d = a[j+c] - b[j+c]
            s[c] += d
            if abs(d) > mx[c]: mx[c] = abs(d)
            out[j+c] = max(0, min(255, d + 128))
            if abs(d) > 2: big = True
        out[j+3] = 255
        if big:
            nbig += 1
            x = i % w; y = i // w
            if x < bbox[0]: bbox[0] = x
            if y < bbox[1]: bbox[1] = y
            if x > bbox[2]: bbox[2] = x
            if y > bbox[3]: bbox[3] = y
    return out, [v / float(n) for v in s], mx, bbox, nbig

names = ['p0001', 'p0002', 'p0003', 'p0004', 'p0005', 'p0006']
bufs = {}
print('=== per-pass output means over full 1280x720 (0..255 and normalized) ===')
for nm in names:
    b = load(nm + '_c0_37_1280x720.raw', W, H)
    bufs[nm] = b
    m, n = mean_rgb(b, W, H)
    print('%s  mean RGBA %s   norm %s' % (nm, ['%.3f' % v for v in m], ['%.4f' % (v/255.0) for v in m]))

pres = load('p0007_c0_37_1920x1080.raw', OW, OH)
m, n = mean_rgb(pres, OW, OH, 0, 0, W, H)
print('p0007  mean RGBA over written vp %s   norm %s' % (['%.3f' % v for v in m], ['%.4f' % (v/255.0) for v in m]))
mf, nf = mean_rgb(pres, OW, OH)
print('p0007  mean RGBA over FULL 1920x1080 %s  (area ratio %.4f)' % (
    ['%.3f' % v for v in mf], (W*H)/float(OW*OH)))

print()
print('=== present pass p0007 vs its input p0006 (1:1 over vp) ===')
a = bufs['p0006']
exact = 0; ndiff = 0
bbox = [W, H, -1, -1]
for y in range(H):
    ra = a[y*W*4:(y+1)*W*4]
    rb = pres[y*OW*4:y*OW*4 + W*4]
    for x in range(W):
        i = x*4
        same = True
        for c in range(4):
            if ra[i+c] != rb[i+c]:
                same = False
        if same: exact += 1
        else:
            ndiff += 1
            if x < bbox[0]: bbox[0] = x
            if y < bbox[1]: bbox[1] = y
            if x > bbox[2]: bbox[2] = x
            if y > bbox[3]: bbox[3] = y
tot = W*H
print('texels %d  exact-equal %d (%.4f%%)  differing %d' % (tot, exact, 100.0*exact/tot, ndiff))
if ndiff: print('differing bbox (%d,%d)-(%d,%d)' % tuple(bbox))

print()
print('=== delta p0004 - p0002 : what the 1-draw blend pass ADDED to the scene ===')
d, dm, dmx, dbbox, dn = sub(bufs['p0004'], bufs['p0002'], W, H)
print('mean delta RGB %s   max|delta| %s   texels |d|>2: %d (%.3f%%)' % (
    ['%.4f' % v for v in dm], dmx, dn, 100.0*dn/(W*H)))
if dn: print('bbox (%d,%d)-(%d,%d)' % tuple(dbbox))
open('delta_p0004_minus_p0002.raw', 'wb').write(bytes(d))

print()
print('=== delta p0006 - p0004 : what the 298-draw pass added ===')
d2, dm2, dmx2, dbbox2, dn2 = sub(bufs['p0006'], bufs['p0004'], W, H)
print('mean delta RGB %s   max|delta| %s   texels |d|>2: %d (%.3f%%)' % (
    ['%.4f' % v for v in dm2], dmx2, dn2, 100.0*dn2/(W*H)))
if dn2: print('bbox (%d,%d)-(%d,%d)' % tuple(dbbox2))
open('delta_p0006_minus_p0004.raw', 'wb').write(bytes(d2))

print()
print('=== p0004 input is p0003 output: means ===')
m3, _ = mean_rgb(bufs['p0003'], W, H)
print('p0003 mean norm %s' % ['%.4f' % (v/255.0) for v in m3])
print('wrote delta_p0004_minus_p0002.raw / delta_p0006_minus_p0004.raw (128 offset, RGBA8)')