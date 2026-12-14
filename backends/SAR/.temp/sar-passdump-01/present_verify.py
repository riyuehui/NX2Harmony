"""Verify the stale-present hypothesis on run I (frames 269-273).

Tests:
 1. byte identity of present outputs (269 vs 271 share target 0x20fdf50000)
 2. which in-window attachment best matches each present blit region
 3. full 192B uniform hexdump + zero census
 4. search each buf snapshot for the valid present-matrix signature
    (0.0015625,0,0,0) to tell "uniform really zero" from "snapshot artifact"
"""
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, os.environ.get("RINGDIR", "rI_buf"), "passdump")
BUF_ADDR = 0x2164C80000
W, H = 1920, 1080
BW, BH = 1280, 720

PRESENT = {269: 1126, 270: 1132, 271: 1140, 272: 1148, 273: 1156}
UBO_ADDR = {269: 0x2164C8CF00, 270: 0x2164C8CF00, 271: 0x2164C8D500,
            272: 0x2164C8D700, 273: 0x2164C8D700}
SRC = {269: 1125, 270: 1131, 271: 1139, 272: 1147, 273: 1155}


def load(name):
    with open(os.path.join(PD, name), "rb") as f:
        return f.read()


def c0(p, w, h):
    return load("p%d_c0_37_%dx%d.raw" % (p, w, h))


def blit(b):
    out = bytearray()
    for y in range(BH):
        off = y * W * 4
        out += b[off:off + BW * 4]
    return bytes(out)


def ndiff(x, y):
    z = (int.from_bytes(x, "big") ^ int.from_bytes(y, "big")).to_bytes(len(x), "big")
    return len(z) - z.count(b"\x00")


def mad(x, y, step=4):
    xs, ys = x[::step], y[::step]
    return sum(abs(a - b) for a, b in zip(xs, ys)) / float(len(xs))


def main():
    pres = {f: c0(p, W, H) for f, p in PRESENT.items()}
    print("=== 1. present output identity (full 1920x1080 / blit region) ===")
    pairs = [(269, 271), (270, 272), (271, 273), (269, 273), (270, 273)]
    for a, b in pairs:
        dfull = ndiff(pres[a], pres[b])
        db = ndiff(blit(pres[a]), blit(pres[b]))
        print("  %d vs %d: full diff %d/%d bytes, blit diff %d/%d"
              % (a, b, dfull, len(pres[a]), db, BW * BH * 4))

    print("\n=== 2. best-matching in-window 1280x720 attachment per present blit ===")
    cands = []
    for fn in sorted(os.listdir(PD)):
        if fn.endswith("_c0_37_1280x720.raw"):
            cands.append((fn, load(fn)))
    for f in sorted(pres):
        pb = blit(pres[f])
        scores = sorted((mad(pb, b), fn) for fn, b in cands)
        own = "p%d_c0_37_1280x720.raw" % SRC[f]
        print("  frame %d (own src %s):" % (f, own))
        for s, fn in scores[:4]:
            print("    MAD %7.3f  %s%s" % (s, fn, "  <-- own src" if fn == own else ""))

    print("\n=== 3. present uniform 192B hexdump + zero census ===")
    sig = struct.pack("<f", 0.0015625) + b"\x00" * 12
    for f in sorted(PRESENT):
        p = PRESENT[f]
        b = load("buf_%d_p%d.bin" % (p, p))
        o = UBO_ADDR[f] - BUF_ADDR
        u = b[o:o + 192]
        nz = sum(1 for v in u if v != 0)
        print("  frame %d p%d @0x%x: nonzero bytes %d/192" % (f, p, UBO_ADDR[f], nz))
        for i in range(0, 192, 32):
            print("    +%03x %s" % (i, u[i:i + 32].hex(" ")))
        # signature search across the whole snapshot
        hits = []
        st = 0
        while True:
            k = b.find(sig, st)
            if k < 0:
                break
            hits.append(BUF_ADDR + k)
            st = k + 1
        print("    matrix-signature hits in buf: %s"
              % (["0x%x" % h for h in hits] if hits else "NONE"))
        # zero census around the uniform offset
        around = b[max(0, o - 256):o + 448]
        print("    surrounding 704B nonzero: %d" % sum(1 for v in around if v != 0))


if __name__ == "__main__":
    main()