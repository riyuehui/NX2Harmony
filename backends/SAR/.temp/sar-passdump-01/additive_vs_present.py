"""Compare the additive-blend draws (same VS/FS, earlier in frame) against the
present draw, per frame. If scene/additive uploads are intact while present is
truncated, the failure is specific to the last draw of the frame.
Additive draw addresses taken from index.txt grep of vs e80556c3 with blend 0x1.
"""
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
PD = os.path.join(HERE, os.environ.get("RINGDIR", "rI_buf"), "passdump")
BUF_ADDR = 0x2164C80000

# frame -> list of (pass_for_buf, attr_addr, ubo_addr, tag)
DRAWS = {
    269: [(1126, 0x2164C88400, 0x2164C88500, "additive"),
          (1126, 0x2164C8CE00, 0x2164C8CF00, "present")],
    270: [(1132, 0x2164C88400, 0x2164C88500, "additive"),
          (1132, 0x2164C8CE00, 0x2164C8CF00, "present")],
    271: [(1140, 0x2164C88400, 0x2164C88500, "additive1"),
          (1140, 0x2164C88A00, 0x2164C88B00, "additive2"),
          (1140, 0x2164C8D400, 0x2164C8D500, "present")],
    272: [(1148, 0x2164C88600, 0x2164C88700, "additive1"),
          (1148, 0x2164C88C00, 0x2164C88D00, "additive2"),
          (1148, 0x2164C8D600, 0x2164C8D700, "present")],
    273: [(1156, 0x2164C88600, 0x2164C88700, "additive1"),
          (1156, 0x2164C88C00, 0x2164C88D00, "additive2"),
          (1156, 0x2164C8D600, 0x2164C8D700, "present")],
}


def load(p):
    with open(os.path.join(PD, "buf_%d_p%d.bin" % (p, p)), "rb") as f:
        return f.read()


def quad_ok(raw):
    """full-screen quad signature: v1.x=1280, v2.y=720, v3.y=720, all rgba=255"""
    if len(raw) < 96:
        return False
    v1x = struct.unpack("<f", raw[24:28])[0]
    v2y = struct.unpack("<f", raw[52:56])[0]
    v3y = struct.unpack("<f", raw[76:80])[0]
    rgba = [raw[12:16], raw[36:40], raw[60:64], raw[84:88]]
    return (abs(v1x - 1280) < 1 and abs(v2y - 720) < 1 and abs(v3y - 720) < 1
            and all(c == b"\xff\xff\xff\xff" for c in rgba))


def main():
    for f in sorted(DRAWS):
        print("frame %d:" % f)
        for p, aa, ua, tag in DRAWS[f]:
            b = load(p)
            ao, uo = aa - BUF_ADDR, ua - BUF_ADDR
            araw = b[ao:ao + 96]
            uraw = b[uo:uo + 192]
            anz = sum(1 for v in araw if v != 0)
            unz = sum(1 for v in uraw if v != 0)
            print("  %-10s attrs@0x%x nz=%2d/96 quad_ok=%-5s  ubo@0x%x nz=%2d/192"
                  % (tag, aa, anz, quad_ok(araw), ua, unz))


if __name__ == "__main__":
    main()