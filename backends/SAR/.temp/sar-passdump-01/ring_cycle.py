"""Downsample the ring's present attachments and test the two-state model.

Run F's quarter-resolution flicker screenshots showed 272~=274 and 273~=275
(315 and 333 differing bytes out of 437976), i.e. two near-static images
alternating. Test the same model on the ring's full-resolution attachments.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, "rG_ring", "passdump")
FR = {252: 1145, 253: 1155, 254: 1165, 255: 1175}
W, H = 1920, 1080
F = 4


def raw(frame):
    p = FR[frame] + 9
    for f in os.listdir(PD):
        if f.startswith("p%d_c0_" % p) and f.endswith(".raw"):
            return open(os.path.join(PD, f), "rb").read()
    return None


def down(b):
    w, h = W // F, H // F
    out = bytearray(w * h * 3)
    for y in range(h):
        for x in range(w):
            r = g = bl = 0
            for dy in range(F):
                base = ((y * F + dy) * W + x * F) * 4
                for dx in range(F):
                    o = base + dx * 4
                    r += b[o]
                    g += b[o + 1]
                    bl += b[o + 2]
            n = F * F
            o = (y * w + x) * 3
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = bl // n
    return bytes(out)


def main():
    d = {f: down(raw(f)) for f in FR}
    n = len(d[252])
    print("downsampled present: %dx%d = %d bytes" % (W // F, H // F, n))
    print("%-14s %12s %8s" % ("pair", "diffBytes", "pct"))
    for a, b in [(252, 253), (253, 254), (254, 255),
                 (252, 254), (253, 255), (252, 255)]:
        x, y = d[a], d[b]
        z = (int.from_bytes(x, 'big') ^ int.from_bytes(y, 'big')).to_bytes(n, 'big')
        k = n - z.count(b'\x00')
        print("%-14s %12d %7.3f%%" % ("%d vs %d" % (a, b), k, 100.0 * k / n))


if __name__ == "__main__":
    main()