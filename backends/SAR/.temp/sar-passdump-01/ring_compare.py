"""Compare attachments pass-by-pass between frames of the flicker ring dump.

The first pass whose output differs is where the two alternating images diverge.
"""
import re
import sys
from pathlib import Path

D = Path(__file__).resolve().parent / "rG_ring" / "passdump"


def frames():
    fr = {}
    cur = None
    for line in (D / "index.txt").open("r", encoding="utf-8", errors="replace"):
        m = re.match(r"== frame (\d+)", line)
        if m:
            cur = int(m.group(1))
            fr[cur] = []
            continue
        m = re.match(r"p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+)", line)
        if m and cur is not None:
            fr[cur].append(dict(p=int(m.group(1)), w=int(m.group(2)), h=int(m.group(3)),
                                draws=int(m.group(6))))
    return fr


def files_for(p):
    out = {}
    for f in D.glob("p%04d_*.raw" % p):
        m = re.match(r"p\d+_(c\d+|d)_(\d+)_(\d+)x(\d+)\.raw", f.name)
        if m:
            out[m.group(1)] = (f, int(m.group(2)), int(m.group(3)), int(m.group(4)))
    return out


def stats(path, fmt, w, h):
    b = path.read_bytes()
    n = len(b)
    if fmt == 37 and n >= w * h * 4:   # RGBA8
        px = n // 4
        r = sum(b[0::4]) / px
        g = sum(b[1::4]) / px
        bl = sum(b[2::4]) / px
        black = sum(1 for i in range(0, n - 3, 4) if b[i] == 0 and b[i+1] == 0 and b[i+2] == 0)
        return dict(mean=(r + g + bl) / 3, black=100.0 * black / px, n=n)
    return dict(mean=sum(b) / n if n else 0, black=100.0 * b.count(0) / n if n else 0, n=n)


def diff(p1, p2):
    a, b = p1.read_bytes(), p2.read_bytes()
    if len(a) != len(b):
        return None
    z = (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(len(a), "big")
    return len(z) - z.count(b"\x00")


def main(fa, fb):
    fr = frames()
    A, B = fr[fa], fr[fb]
    print("== frame %d vs %d  (%d / %d passes)" % (fa, fb, len(A), len(B)))
    print(" pos  passA passB   WxH      drawsA/B   colourDiffBytes   meanA   meanB  blackA% blackB%")
    for i in range(min(len(A), len(B))):
        pa, pb = A[i], B[i]
        fa_, fb_ = files_for(pa["p"]), files_for(pb["p"])
        ca, cb = fa_.get("c0"), fb_.get("c0")
        if not ca or not cb:
            print(" %3d  p%04d p%04d  %dx%d  %d/%d   (no colour attachment)"
                  % (i, pa["p"], pb["p"], pa["w"], pa["h"], pa["draws"], pb["draws"]))
            continue
        d = diff(ca[0], cb[0])
        sa, sb = stats(*ca), stats(*cb)
        print(" %3d  p%04d p%04d  %dx%d  %d/%d  %10s  %7.2f %7.2f  %6.2f %6.2f"
              % (i, pa["p"], pb["p"], pa["w"], pa["h"], pa["draws"], pb["draws"],
                 d if d is not None else "size!", sa["mean"], sb["mean"], sa["black"], sb["black"]))
    print()


if __name__ == "__main__":
    a = int(sys.argv[1]) if len(sys.argv) > 1 else 254
    b = int(sys.argv[2]) if len(sys.argv) > 2 else 255
    main(a, b)