"""Is (240,70,60) an anomalous colour that only exists in the spiking frame?"""
from pathlib import Path
from collections import Counter
from PIL import Image

DIR = Path(__file__).resolve().parent / "rF_flicker"
TARGET = (240, 70, 60)


def near(p, t, tol=6):
    return all(abs(p[k] - t[k]) <= tol for k in range(3))


for f in (273, 274):
    print("== frame %d (a=%d b=%d c=%d)" % (f, f - 1, f, f + 1))
    for tag in ("a", "b", "c"):
        im = Image.open(DIR / ("flicker_%06d_%s.png" % (f, tag))).convert("RGB")
        px = list(im.getdata())
        exact = sum(1 for p in px if p == TARGET)
        loose = sum(1 for p in px if near(p, TARGET))
        # where are they
        w, h = im.size
        loc = [(i % w, i // w) for i, p in enumerate(px) if near(p, TARGET)]
        print("  %s: exact=%d near=%d" % (tag, exact, loose), end="")
        if loc:
            xs = [x for x, y in loc]
            ys = [y for x, y in loc]
            print("  bbox q(%d,%d)-(%d,%d)" % (min(xs), min(ys), max(xs), max(ys)), end="")
        print()
    print()

# overlap of hot sets between the two spikes
def hotset(f):
    a = Image.open(DIR / ("flicker_%06d_a.png" % f)).convert("RGB")
    b = Image.open(DIR / ("flicker_%06d_b.png" % f)).convert("RGB")
    pa, pb = list(a.getdata()), list(b.getdata())
    return {i for i in range(len(pa)) if max(pb[i]) - max(pa[i]) > 150}


h273, h274 = hotset(273), hotset(274)
print("hot 273=%d 274=%d overlap=%d" % (len(h273), len(h274), len(h273 & h274)))