"""Texel-exact comparison of the dumped colour attachments (no numpy; PIL only).

index.txt shows p0001 and p0002 render into the SAME guest colour target 0x20ff8a0000, and
p0002's single draw samples ft0 @0x20ff8a0000 -- i.e. it reads the image it is writing, with
blend 0. That is a feedback loop, which Vulkan leaves undefined, so the result can depend on
rasterisation order and differ between frames with identical inputs.

This measures, at full resolution:
  * within a frame: is the self-blit an identity copy, or does it change the image?
  * across frames: do the same passes produce the same pixels?
  * where any difference lives (16x9 block grid, matching the flicker detector's cells).

Usage: python compare_attachments.py
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops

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
    ('f600_scene', 'f600_selfblit', 'frame600: scene -> self-blit (is it identity?)'),
    ('f601_scene', 'f601_selfblit', 'frame601: scene -> self-blit (is it identity?)'),
    ('f600_scene', 'f601_scene', 'cross-frame: scene pass'),
    ('f600_selfblit', 'f601_selfblit', 'cross-frame: self-blit pass'),
    ('f600_present', 'f601_present', 'cross-frame: present pass'),
]


def load(key):
    name, w, h = FILES[key]
    data = (HERE / name).read_bytes()
    assert len(data) == w * h * 4, (name, len(data), w * h * 4)
    return Image.frombytes('RGBA', (w, h), data)


def mean_rgb(im):
    small = im.resize((64, 64), Image.BOX)
    px = list(small.getdata())
    n = len(px)
    return tuple(sum(p[k] for p in px) / (255.0 * n) for k in range(3))


def block_grid(diff, bw=16, bh=9):
    w, h = diff.size
    small = diff.resize((bw, bh), Image.BOX)
    return [[sum(small.getpixel((x, y))[:3]) / 3.0 for x in range(bw)] for y in range(bh)]


def main():
    ims = {k: load(k) for k in FILES}
    print('== per-image mean RGB (64x64 box downsample of the FULL image) ==')
    for k, im in ims.items():
        m = mean_rgb(im)
        print('  %-14s %dx%d  mean %.4f %.4f %.4f' % (k, im.size[0], im.size[1], *m))

    for a, b, label in PAIRS:
        ia, ib = ims[a], ims[b]
        print('\n== %s ==' % label)
        if ia.size != ib.size:
            print('  size mismatch %s vs %s -- skipped' % (ia.size, ib.size))
            continue
        diff = ImageChops.difference(ia, ib)
        bbox = diff.getbbox()
        ma, mb = mean_rgb(ia), mean_rgb(ib)
        print('  mean A %.4f %.4f %.4f | mean B %.4f %.4f %.4f | ratio %.4f'
              % (*ma, *mb, (sum(ma) / sum(mb)) if sum(mb) else float('inf')))
        if bbox is None:
            print('  IDENTICAL: every texel equal')
            continue
        print('  differing bbox %s' % (bbox,))
        hist = diff.histogram()
        # per-channel counts of nonzero difference
        nz = [sum(hist[c * 256 + 1:(c + 1) * 256]) for c in range(3)]
        total = ia.size[0] * ia.size[1]
        print('  texels with nonzero diff per channel R/G/B: %s of %d (%.2f%% / %.2f%% / %.2f%%)'
              % (nz, total, *[100.0 * x / total for x in nz]))
        big = [sum(hist[c * 256 + 16:(c + 1) * 256]) for c in range(3)]
        print('  texels with diff >= 16/255 per channel: %s' % big)
        grid = block_grid(diff)
        print('  16x9 block mean abs diff (0..255):')
        for row in grid:
            print('    ' + ' '.join('%5.1f' % v for v in row))
    return 0


if __name__ == '__main__':
    sys.exit(main())