"""Compare the per-pass BUF snapshots between ring frames.

The BUF probe copies the same 64 KiB guest range after every pass, so a byte that
differs only between the spiking frame and its neighbour, and not between the
control pairs, is a candidate for the state that drives the flicker.

Frame 252 = p1145..p1154, 253 = p1155.., 254 = p1165.., 255 = p1175..
"""
import os
import struct
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, "rG_ring", "passdump")
BASE = 0x2164C80000
W = 0x10000

FR = {252: 1145, 253: 1155, 254: 1165, 255: 1175}


def load(frame, pos):
    p = FR[frame] + pos
    f = os.path.join(PD, "buf_%d_p%d.bin" % (p, p))
    return open(f, "rb").read() if os.path.isfile(f) else None


def words(b):
    return struct.unpack("<%dI" % (len(b) // 4), b[:len(b) // 4 * 4])


def diffwords(a, b):
    wa, wb = words(a), words(b)
    return [i for i in range(len(wa)) if wa[i] != wb[i]]


def f32(u):
    return struct.unpack("<f", struct.pack("<I", u))[0]


def main():
    pairs = [(254, 255), (252, 254), (253, 255)]
    sets = {}
    for a, b in pairs:
        per = []
        for pos in range(10):
            x, y = load(a, pos), load(b, pos)
            if x is None or y is None:
                per.append(set())
                continue
            per.append(set(diffwords(x, y)))
        sets[(a, b)] = per

    print("differing 32-bit words per pass position (of %d)" % (W // 4))
    print("%-6s %s" % ("pos", "  ".join("%d vs %d" % p for p in pairs)))
    for pos in range(10):
        print("%-6d %s" % (pos, "  ".join("%9d" % len(sets[p][pos])
                                          for p in pairs)))

    flick = set().union(*sets[(254, 255)])
    ctrl = set().union(*sets[(252, 254)]) | set().union(*sets[(253, 255)])
    only = flick - ctrl
    print("\nwords differing in the flicker pair: %d" % len(flick))
    print("words differing in either control pair: %d" % len(ctrl))
    print("UNIQUE to the flicker pair: %d" % len(only))

    for pos in range(10):
        u = sets[(254, 255)][pos] - ctrl
        if not u:
            continue
        x, y = load(254, pos), load(255, pos)
        wx, wy = words(x), words(y)
        print("\npos %d : %d words unique to the flicker pair" % (pos, len(u)))
        runs = []
        for i in sorted(u):
            if runs and i == runs[-1][1] + 1:
                runs[-1][1] = i
            else:
                runs.append([i, i])
        for lo, hi in runs[:14]:
            print("  guest 0x%x .. 0x%x  (%d words)"
                  % (BASE + lo * 4, BASE + hi * 4, hi - lo + 1))
            for i in range(lo, min(hi, lo + 5) + 1):
                print("    +%04x  %08x -> %08x   f32 %12.5f -> %12.5f"
                      % (i * 4, wx[i], wy[i], f32(wx[i]), f32(wy[i])))
        if len(runs) > 14:
            print("  ... %d more runs" % (len(runs) - 14))


if __name__ == "__main__":
    main()