"""Read present-pass vertex attribute bytes (96B, stride 24, 4 verts) from each
frame's buf snapshot. Layout guess: a0 vec3 pos @0, a1 rgba8 @12, a2 vec2 uv @16.
Also dump the additive-blend draws' attrs for comparison.
"""
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, os.environ.get("RINGDIR", "rI_buf"), "passdump")
BUF_ADDR = 0x2164C80000

# frame -> (present pass, attr addr, ubo addr)
PRESENT = {269: (1126, 0x2164C8CE00, 0x2164C8CF00),
           270: (1132, 0x2164C8CE00, 0x2164C8CF00),
           271: (1140, 0x2164C8D400, 0x2164C8D500),
           272: (1148, 0x2164C8D600, 0x2164C8D700),
           273: (1156, 0x2164C8D600, 0x2164C8D700)}


def load(p):
    with open(os.path.join(PD, "buf_%d_p%d.bin" % (p, p)), "rb") as f:
        return f.read()


def dump_attrs(b, addr, label):
    o = addr - BUF_ADDR
    raw = b[o:o + 96]
    nz = sum(1 for v in raw if v != 0)
    print("  %s @0x%x: nonzero %d/96" % (label, addr, nz))
    for v in range(4):
        chunk = raw[v * 24:(v + 1) * 24]
        pos = struct.unpack("<3f", chunk[0:12])
        col = struct.unpack("<4B", chunk[12:16])
        uv = struct.unpack("<2f", chunk[16:24])
        print("    v%d pos(%9.4f,%9.4f,%9.4f) rgba%s uv(%8.5f,%8.5f)"
              % (v, pos[0], pos[1], pos[2], col, uv[0], uv[1]))
    print("    hex " + raw[:48].hex(" "))


def main():
    for f in sorted(PRESENT):
        p, aa, ua = PRESENT[f]
        b = load(p)
        print("frame %d p%d:" % (f, p))
        dump_attrs(b, aa, "present attrs")
        # uniform first 16 floats for reference
        uo = ua - BUF_ADDR
        fl = struct.unpack("<16f", b[uo:uo + 64])
        print("    ubo f32[0:16] " + " ".join("%.5g" % v for v in fl))


if __name__ == "__main__":
    main()