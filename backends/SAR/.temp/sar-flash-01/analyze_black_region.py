"""Isolate the one-frame defect region in a flicker triplet.

a = frame F-1, b = frame F (the spike), c = frame F+1.
The log shows cells going e.g. 140 -> 0 -> 138, i.e. content vanishing to black
for exactly one frame. Legitimate animation does not do that.

Two masks:
  BLACK: b near-black while BOTH a and c carry content  -> lost content
  WHITE: b near-white while BOTH a and c are dark       -> spurious white
Then describe each mask's shape: a coherent rectangle/band means a specific
render target or scissor went wrong; scattered specks mean something else.
"""
import sys
from PIL import Image

BLOCK = 4          # 4 shot px == 16 device px (shots are quarter resolution)
DARK = 3           # lum <= this counts as black
CONTENT = 12       # lum > this counts as carrying content
WHITE = 235


def lum(p):
    return (p[0] * 299 + p[1] * 587 + p[2] * 114) // 1000


def load(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    px = list(im.getdata())
    return w, h, px, [lum(p) for p in px]


def describe(name, w, h, idx):
    n = w * h
    print(f"\n=== {name}: {len(idx)}/{n} px = {len(idx)/n*100:.3f}% ===")
    if not idx:
        return
    xs = [i % w for i in idx]
    ys = [i // w for i in idx]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    print(f"bbox shot x=[{x0},{x1}] y=[{y0},{y1}]  -> device "
          f"x=[{x0*4},{x1*4+3}] y=[{y0*4},{y1*4+3}]  "
          f"({(x1-x0+1)*4}x{(y1-y0+1)*4} device px)")
    bw, bh = w // BLOCK, h // BLOCK
    mask = bytearray(bw * bh)
    for i in idx:
        mask[(i // w // BLOCK) * bw + (i % w // BLOCK)] = 1
    rows = {}
    longest = 0
    for by in range(bh):
        base = by * bw
        run = cnt = 0
        for bx in range(bw):
            if mask[base + bx]:
                cnt += 1; run += 1
                longest = max(longest, run)
            else:
                run = 0
        if cnt:
            rows[by] = cnt
    print(f"{BLOCK}px blocks: {sum(mask)}/{bw*bh}; block-rows={len(rows)}; "
          f"longest run={longest} ({longest*BLOCK*4} device px)")
    if rows:
        ks = sorted(rows)
        # contiguity of the affected block-rows
        runs = []
        start = prev = ks[0]
        for k in ks[1:]:
            if k == prev + 1:
                prev = k
            else:
                runs.append((start, prev)); start = prev = k
        runs.append((start, prev))
        print(f"block-row runs (shot y): {[(a*BLOCK, b*BLOCK+BLOCK-1) for a, b in runs][:12]}"
              f"{' ...' if len(runs) > 12 else ''}")
        big = [(k, v) for k, v in sorted(rows.items()) if v >= bw * 0.8]
        print(f"block-rows >=80% width: {len(big)}"
              + (f" e.g. {big[:6]}" if big else ""))
        print(f"max blocks in one row: {max(rows.values())}/{bw}")


def main():
    base = sys.argv[1]
    w, h, pa, A = load(base + "_a.png")
    _, _, pb, B = load(base + "_b.png")
    _, _, pc, C = load(base + "_c.png")
    print(f"{base.split(chr(92))[-1]}  {w}x{h}")
    for nm, L in (("a", A), ("b", B), ("c", C)):
        print(f"  {nm}: mean={sum(L)/len(L):.3f} "
              f"black={sum(1 for v in L if v <= DARK)} "
              f"white={sum(1 for v in L if v >= WHITE)}")
    black = [i for i in range(w * h)
             if B[i] <= DARK and A[i] > CONTENT and C[i] > CONTENT]
    white = [i for i in range(w * h)
             if min(pb[i]) >= WHITE and A[i] <= CONTENT and C[i] <= CONTENT]
    describe("BLACK for one frame (lost content)", w, h, black)
    describe("WHITE for one frame (spurious white)", w, h, white)
    if black:
        print("\nsample black-region pixels (shot x,y : a -> b -> c RGB):")
        for i in black[::max(1, len(black) // 8)][:8]:
            x, y = i % w, i // w
            print(f"  ({x},{y}): {pa[i]} -> {pb[i]} -> {pc[i]}")


if __name__ == "__main__":
    main()