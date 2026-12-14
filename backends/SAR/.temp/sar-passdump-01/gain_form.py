"""Bucket pixels by base brightness; is the gain additive, multiplicative, or dark-only?"""
from pathlib import Path
from PIL import Image

DIR = Path(__file__).resolve().parent / "rF_flicker"
im_a = Image.open(DIR / "flicker_000273_a.png").convert("RGB")
im_b = Image.open(DIR / "flicker_000273_b.png").convert("RGB")
w, h = im_a.size
a, b = list(im_a.getdata()), list(im_b.getdata())

# restrict to the affected scene band (quarter rows 40..279)
buckets = [(0, 0), (1, 3), (4, 7), (8, 15), (16, 31), (32, 63), (64, 127), (128, 255)]
print("band q-rows 40..279 (full y 160..1119)")
print(" base bucket      n     mean_a  mean_b   mean(b-a)  mean(b/a)  b==a%%")
for lo, hi in buckets:
    sel = [i for i in range(40 * w, 280 * w) if lo <= max(a[i]) <= hi]
    if not sel:
        continue
    ma = sum(max(a[i]) for i in sel) / len(sel)
    mb = sum(max(b[i]) for i in sel) / len(sel)
    d = sum(max(b[i]) - max(a[i]) for i in sel) / len(sel)
    rat = [max(b[i]) / max(a[i]) for i in sel if max(a[i]) > 0]
    mr = sum(rat) / len(rat) if rat else float("nan")
    same = sum(1 for i in sel if a[i] == b[i])
    print(" %3d-%3d      %6d   %6.2f  %6.2f   %+8.2f   %8.3f  %5.1f%%"
          % (lo, hi, len(sel), ma, mb, d, mr, 100.0 * same / len(sel)))

# per-channel behaviour on pixels that were exactly black
blk = [i for i in range(40 * w, 280 * w) if a[i] == (0, 0, 0)]
print("\npixels exactly (0,0,0) in a within band: %d" % len(blk))
if blk:
    nz = [i for i in blk if b[i] != (0, 0, 0)]
    print("  of those, non-black in b: %d (%.1f%%)" % (len(nz), 100.0 * len(nz) / len(blk)))
    if nz:
        mr = sum(b[i][0] for i in nz) / len(nz)
        mg = sum(b[i][1] for i in nz) / len(nz)
        mb_ = sum(b[i][2] for i in nz) / len(nz)
        print("  mean b RGB = (%.2f, %.2f, %.2f)" % (mr, mg, mb_))
        grey = sum(1 for i in nz if b[i][0] == b[i][1] == b[i][2])
        print("  grey(r=g=b): %d / %d" % (grey, len(nz)))