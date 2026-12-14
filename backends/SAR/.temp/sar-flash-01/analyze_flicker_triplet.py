"""Spatial characterisation of a flicker triplet (local only, no uploads).

Question: is the flash a coherent graphic / global brightness scale (legitimate
content) or scattered pixel noise (render corruption)?

The flicker/blob shots are exactly quarter resolution, so a 4px block here is a
16px block on the device - the granularity that actually resolved the blobs.
"""
import sys
from PIL import Image

THRESH = 8          # luminance delta that counts as "changed"
BLOCK = 4           # 4 shot px == 16 device px


def lum(p):
    return (p[0] * 299 + p[1] * 587 + p[2] * 114) // 1000


def load(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    px = list(im.getdata())
    return w, h, px, [lum(p) for p in px]


def stats(name, w, h, px, L):
    n = len(L)
    mean = sum(L) / n
    r = sum(p[0] for p in px) / n
    g = sum(p[1] for p in px) / n
    b = sum(p[2] for p in px) / n
    print(f"{name}: {w}x{h} mean_lum={mean:.3f} rgb=({r:.1f},{g:.1f},{b:.1f})")
    return mean


def regress(x, y):
    """Fit y = k*x + c, return k, c, R^2."""
    n = len(x)
    sx = sum(x); sy = sum(y)
    sxx = sum(v * v for v in x)
    sxy = sum(a * b for a, b in zip(x, y))
    syy = sum(v * v for v in y)
    den = n * sxx - sx * sx
    if den == 0:
        return 0.0, 0.0, 0.0
    k = (n * sxy - sx * sy) / den
    c = (sy - k * sx) / n
    ss_tot = syy - sy * sy / n
    if ss_tot <= 0:
        return k, c, 1.0
    ss_res = sum((b - (k * a + c)) ** 2 for a, b in zip(x, y))
    return k, c, max(0.0, 1.0 - ss_res / ss_tot)


def diff(name, w, h, A, B):
    n = len(A)
    changed = [i for i in range(n) if abs(A[i] - B[i]) > THRESH]
    frac = len(changed) / n
    print(f"\n--- {name} ---")
    print(f"changed(|dlum|>{THRESH}): {len(changed)}/{n} = {frac*100:.2f}%")
    if changed:
        xs = [i % w for i in changed]
        ys = [i // w for i in changed]
        print(f"bbox x=[{min(xs)},{max(xs)}] y=[{min(ys)},{max(ys)}] "
              f"({max(xs)-min(xs)+1}x{max(ys)-min(ys)+1})")
        d = [B[i] - A[i] for i in changed]
        print(f"delta mean={sum(d)/len(d):+.2f} min={min(d)} max={max(d)}")
        up = sum(1 for v in d if v > 0)
        print(f"brighter={up} darker={len(d)-up}")
    k, c, r2 = regress(A, B)
    print(f"linear fit B = {k:.4f}*A + {c:.2f}   R^2={r2:.4f}")

    # block structure of the changed mask
    bw, bh = w // BLOCK, h // BLOCK
    mask = bytearray(bw * bh)
    for i in changed:
        mask[(i // w // BLOCK) * bw + (i % w // BLOCK)] = 1
    nb = sum(mask)
    rows = {}
    longest = 0
    for by in range(bh):
        base = by * bw
        run = 0
        cnt = 0
        for bx in range(bw):
            if mask[base + bx]:
                cnt += 1
                run += 1
                if run > longest:
                    longest = run
            else:
                run = 0
        if cnt:
            rows[by] = cnt
    print(f"changed {BLOCK}px blocks: {nb}/{bw*bh}; rows={len(rows)}; "
          f"max row count={max(rows.values()) if rows else 0}; "
          f"longest horizontal run={longest} blocks ({longest*BLOCK*4} device px)")
    full_rows = sum(1 for v in rows.values() if v == bw)
    print(f"fully-changed rows: {full_rows}")
    return frac, r2, k


def main():
    base = sys.argv[1]
    imgs = {}
    for tag in ("a", "b", "c"):
        p = f"{base}_{tag}.png"
        w, h, px, L = load(p)
        stats(tag, w, h, px, L)
        imgs[tag] = (w, h, L)
    w, h, _ = imgs["a"]
    for x, y in (("a", "b"), ("b", "c"), ("a", "c")):
        diff(f"{x}->{y}", w, h, imgs[x][2], imgs[y][2])


if __name__ == "__main__":
    main()