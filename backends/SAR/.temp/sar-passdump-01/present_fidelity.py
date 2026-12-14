"""Is the present blit faithful? present_mean / last_1280_mean must equal the
area ratio 1280*720/(1920*1080) = 0.4444 when the blit copies its input exactly.

A frame whose ratio is lower darkened the picture between the last 1280x720 pass
and the present, with no uniform bound in the present pass itself.
"""
import os
import re
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, os.environ.get("RINGDIR", "rI_buf"), "passdump")
AREA = (1280.0 * 720.0) / (1920.0 * 1080.0)

frame_re = re.compile(r'^== (?:flicker )?frame (\d+)')
pass_re = re.compile(r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) ')


def parse():
    frames = OrderedDict()
    cur = None
    for ln in open(os.path.join(PD, "index.txt"), encoding="utf-8", errors="replace"):
        ln = ln.rstrip("\n")
        m = frame_re.match(ln)
        if m:
            cur = int(m.group(1))
            frames[cur] = []
            continue
        m = pass_re.match(ln)
        if m and cur is not None:
            frames[cur].append(dict(p=int(m.group(1)), w=int(m.group(2)),
                                    h=int(m.group(3)), draws=int(m.group(6))))
    return frames


def att(p):
    for f in os.listdir(PD):
        if f.startswith("p%d_c0_" % p) and f.endswith(".raw"):
            return open(os.path.join(PD, f), "rb").read()
    return None


def mean(b):
    n = len(b) // 4
    t = 0
    for i in range(n):
        o = i * 4
        t += b[o] + b[o + 1] + b[o + 2]
    return t / (3.0 * n)


def main():
    fr = parse()
    print("expected area ratio = %.6f" % AREA)
    print("%-7s %-9s %-9s %9s %9s %9s %8s" %
          ("frame", "src pass", "present", "srcMean", "presMean", "ratio", "vs area"))
    src = {}
    for f in sorted(fr):
        ps = fr[f]
        pres = ps[-1]
        cand = [p for p in ps[:-1] if p['w'] == 1280 and p['h'] == 720]
        s = cand[-1]
        a, b = att(s['p']), att(pres['p'])
        if a is None or b is None:
            print("frame %d: missing attachment" % f)
            continue
        ma, mb = mean(a), mean(b)
        r = mb / ma if ma else float('nan')
        src[f] = (s, a, ma)
        print("%-7d p%-8d p%-8d %9.3f %9.3f %9.5f %7.2f%%" %
              (f, s['p'], pres['p'], ma, mb, r, 100.0 * r / AREA))

    # spatial: compare the present's blitted region against the source, scaled
    print("\nrow-band ratio present/src inside the blitted region (x<1280,y<720 of 1920x1080):")
    for f in sorted(src):
        s, a, ma = src[f]
        pres = fr[f][-1]
        b = att(pres['p'])
        if b is None:
            continue
        print(" frame %d:" % f)
        for k in range(6):
            y0 = 720 * k // 6
            y1 = 720 * (k + 1) // 6
            ta = tb = 0
            n = 0
            for y in range(y0, y1):
                for x in range(0, 1280, 2):
                    oa = (y * 1280 + x) * 4
                    ob = (y * 1920 + x) * 4
                    ta += a[oa] + a[oa + 1] + a[oa + 2]
                    tb += b[ob] + b[ob + 1] + b[ob + 2]
                    n += 3
            print("   rows %3d-%3d  src %7.3f  present %7.3f  ratio %.5f" %
                  (y0, y1 - 1, ta / n, tb / n, (tb / ta) if ta else float('nan')))


if __name__ == "__main__":
    main()