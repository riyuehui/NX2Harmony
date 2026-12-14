"""Texel-exact comparison straight from the raw bytes (no PIL semantics, no numpy).

The previous version used ImageChops.difference(...).getbbox() on RGBA and reported
"identical" for images whose means clearly differ, so its verdict was not trustworthy.
This works on the bytes directly: per-channel sums over the whole image, per-channel
counts of differing texels, and the bounding box of the difference computed by hand.

Usage: python compare_raw.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

FILES = {
    'f600_scene': ('p0001_c0_37_1280x720.raw', 1280, 720),
    'f600_selfblit': ('p0002_c0_37_1280x720.raw', 1280, 720),
    'f600_present': ('p0003_c0_37_1920x1080.raw', 1920, 1080),
    'f601_scene': ('p0005_c0_37_1280x720.raw', 1280, 720),
    'f601_selfblit': ('p0006_c0_37_1280x720.raw', 1280, 720),
    'f601_present': ('p0007_c0_37_1920x1080.raw', 1920, 1080),
}

PAIRS = [
    ('f600_scene', 'f600_selfblit', 'frame600: scene -> self-blit'),
    ('f601_scene', 'f601_selfblit', 'frame601: scene -> self-blit'),
    ('f600_scene', 'f601_scene', 'cross-frame: scene pass'),
    ('f600_selfblit', 'f601_selfblit', 'cross-frame: self-blit pass'),
    ('f600_present', 'f601_present', 'cross-frame: present pass'),
]


def chan(data, k):
    return data[k::4]


def stats(data, w, h):
    n = w * h
    means = [sum(chan(data, k)) / (255.0 * n) for k in range(4)]
    return means


def diff_stats(a, b, w, h):
    n = w * h
    out = []
    for k in range(4):
        ca, cb = chan(a, k), chan(b, k)
        nz = sum(1 for x, y in zip(ca, cb) if x != y)
        big = sum(1 for x, y in zip(ca, cb) if abs(x - y) >= 16)
        mx = max((abs(x - y) for x, y in zip(ca, cb)), default=0)
        out.append((nz, big, mx))
    # bounding box over RGB differences, computed by hand
    minx, miny, maxx, maxy = w, h, -1, -1
    for i in range(n):
        j = i * 4
        if a[j] != b[j] or a[j + 1] != b[j + 1] or a[j + 2] != b[j + 2]:
            x, y = i % w, i // w
            if x < minx: minx = x
            if x > maxx: maxx = x
            if y < miny: miny = y
            if y > maxy: maxy = y
    bbox = None if maxx < 0 else (minx, miny, maxx + 1, maxy + 1)
    return out, bbox


def main():
    raw = {}
    for k, (name, w, h) in FILES.items():
        d = (HERE / name).read_bytes()
        assert len(d) == w * h * 4, (name, len(d))
        raw[k] = (d, w, h)

    print('== whole-image per-channel means (R G B A), all %d texels ==' % (1280 * 720))
    for k, (d, w, h) in raw.items():
        m = stats(d, w, h)
        print('  %-14s %4dx%-4d  R %.4f  G %.4f  B %.4f  A %.4f' % (k, w, h, *m))

    for a, b, label in PAIRS:
        da, wa, ha = raw[a]
        db, wb, hb = raw[b]
        print('\n== %s ==' % label)
        if (wa, ha) != (wb, hb):
            print('  size mismatch, skipped')
            continue
        if da == db:
            print('  BYTE-IDENTICAL')
            continue
        per, bbox = diff_stats(da, db, wa, ha)
        n = wa * ha
        for k, name in enumerate('RGBA'):
            nz, big, mx = per[k]
            print('  %s: differing texels %d/%d (%.2f%%), |diff|>=16 %d, max |diff| %d'
                  % (name, nz, n, 100.0 * nz / n, big, mx))
        print('  RGB difference bbox: %s' % (bbox,))
        print('  sample texels (x,y): A rgba -> B rgba')
        for (x, y) in [(0, 0), (640, 360), (100, 100), (1200, 700), (320, 240), (960, 540)]:
            if x < wa and y < ha:
                j = (y * wa + x) * 4
                print('    (%4d,%4d): %s -> %s' % (x, y, tuple(da[j:j + 4]), tuple(db[j:j + 4])))
    return 0


if __name__ == '__main__':
    sys.exit(main())