"""Are the alternating frames byte-identical pairs (two static images)?"""
from pathlib import Path
from PIL import Image

DIR = Path(__file__).resolve().parent / "rF_flicker"


def raw(f, t):
    return Image.open(DIR / ("flicker_%06d_%s.png" % (f, t))).convert("RGB").tobytes()


def cmp(n1, b1, n2, b2):
    if len(b1) != len(b2):
        print("   %s vs %s: size differs" % (n1, n2))
        return
    z = (int.from_bytes(b1, "big") ^ int.from_bytes(b2, "big")).to_bytes(len(b1), "big")
    diff = len(z) - z.count(b"\x00")
    print("   %-14s vs %-14s : differing bytes %d / %d  (%.4f%%)"
          % (n1, n2, diff, len(b1), 100.0 * diff / len(b1)))


# 273 triplet = (272,273,274) ; 274 triplet = (273,274,275)
a273, b273, c273 = raw(273, "a"), raw(273, "b"), raw(273, "c")
a274, b274, c274 = raw(274, "a"), raw(274, "b"), raw(274, "c")

print("cross-checks (same frame via two triplets):")
cmp("273via273.b", b273, "273via274.a", a274)
cmp("274via273.c", c273, "274via274.b", b274)
print("alternation hypothesis:")
cmp("272", a273, "274", b274)
cmp("273", b273, "275", c274)
print("adjacent (should differ):")
cmp("272", a273, "273", b273)
cmp("273", b273, "274", c273)