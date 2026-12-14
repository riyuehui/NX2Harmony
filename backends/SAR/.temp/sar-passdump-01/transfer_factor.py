# Measure the transfer function of the 1-draw present/upscale pass at FULL
# resolution: output(1920x1080) vs its own input(1280x720), over the written
# viewport region (vp 0,0 1280x720 -> 1:1 texel correspondence, no resampling).
# Pure stdlib (no numpy). RGBA8 UNORM (VkFormat 37).
import sys
import io

def load(path, w, h):
    b = open(path, 'rb').read()
    need = w * h * 4
    if len(b) != need:
        raise SystemExit('size mismatch %s: %d != %d' % (path, len(b), need))
    return b

def region(b, w, h, x0, y0, rw, rh, stride_w):
    # return list of rows, each a bytes slice of the sub-rectangle
    rows = []
    for y in range(y0, y0 + rh):
        s = (y * stride_w + x0) * 4
        rows.append(b[s:s + rw * 4])
    return rows

def analyse(inp_path, out_path, tag):
    IW, IH = 1280, 720
    OW, OH = 1920, 1080
    a = load(inp_path, IW, IH)
    b = load(out_path, OW, OH)
    ar = region(a, IW, IH, 0, 0, IW, IH, IW)
    br = region(b, OW, OH, 0, 0, IW, IH, OW)

    print('=== %s ===' % tag)
    print('input  %s (%dx%d)' % (inp_path, IW, IH))
    print('output %s (%dx%d), compared over written vp %dx%d' % (out_path, OW, OH, IW, IH))

    exact = [0, 0, 0, 0]
    sum_in = [0, 0, 0, 0]
    sum_out = [0, 0, 0, 0]
    ratios = []          # out/in for in>=32, all channels
    n = 0
    # per-channel mapping histogram for a few representative input values
    probe_vals = (16, 32, 64, 96, 128, 160, 192, 224, 255)
    mapping = {v: {} for v in probe_vals}
    diff_bbox = [IW, IH, -1, -1]
    ndiff = 0

    for y in range(IH):
        ra = ar[y]
        rb = br[y]
        for x in range(IW):
            i = x * 4
            changed = False
            for c in range(4):
                va = ra[i + c]
                vb = rb[i + c]
                sum_in[c] += va
                sum_out[c] += vb
                if va == vb:
                    exact[c] += 1
                else:
                    changed = True
                if va >= 32:
                    ratios.append(vb / float(va))
                if va in mapping:
                    d = mapping[va]
                    d[vb] = d.get(vb, 0) + 1
            if changed:
                ndiff += 1
                if x < diff_bbox[0]: diff_bbox[0] = x
                if y < diff_bbox[1]: diff_bbox[1] = y
                if x > diff_bbox[2]: diff_bbox[2] = x
                if y > diff_bbox[3]: diff_bbox[3] = y
            n += 1

    print('texels compared: %d' % n)
    print('texels with ANY channel changed: %d (%.3f%%)' % (ndiff, 100.0 * ndiff / n))
    if ndiff:
        print('changed bbox: (%d,%d)-(%d,%d)' % tuple(diff_bbox))
    print('per-channel exact-equal count: %s' % exact)
    print('per-channel exact-equal pct:   %s' % ['%.2f%%' % (100.0 * e / n) for e in exact])
    mean_in = [s / float(n) for s in sum_in]
    mean_out = [s / float(n) for s in sum_out]
    print('mean input  (0..255): %s' % ['%.3f' % v for v in mean_in])
    print('mean output (0..255): %s' % ['%.3f' % v for v in mean_out])
    print('mean output/input:    %s' % ['%.4f' % (mean_out[c] / mean_in[c] if mean_in[c] else 0) for c in range(4)])
    if ratios:
        ratios.sort()
        def pct(p):
            return ratios[min(len(ratios) - 1, int(p * len(ratios)))]
        print('out/in ratio samples (in>=32): %d' % len(ratios))
        print('  min %.4f  p1 %.4f  p25 %.4f  MEDIAN %.4f  p75 %.4f  p99 %.4f  max %.4f' % (
            ratios[0], pct(0.01), pct(0.25), pct(0.50), pct(0.75), pct(0.99), ratios[-1]))
    print('mapping input_value -> {output_value: count} (top 4 outputs):')
    for v in probe_vals:
        d = mapping[v]
        if not d:
            continue
        top = sorted(d.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(d.values())
        print('  in=%3d  n=%6d  %s' % (v, tot, ', '.join('out=%d:%.1f%%' % (k, 100.0 * c / tot) for k, c in top)))

    # what lives outside the written viewport?
    print('outside-vp region (x>=1280 or y>=720) sample means:')
    tot = [0, 0, 0, 0]
    cnt = 0
    for y in range(0, OH, 7):
        base = y * OW * 4
        for x in range(0, OW, 7):
            if x < IW and y < IH:
                continue
            i = base + x * 4
            for c in range(4):
                tot[c] += b[i + c]
            cnt += 1
    print('  sampled %d texels, mean %s' % (cnt, ['%.3f' % (t / float(cnt)) for t in tot]))
    print()

if __name__ == '__main__':
    pairs = [
        ('p0002_c0_37_1280x720.raw', 'p0003_c0_37_1920x1080.raw', 'frame600 present pass p0003 (input p0002)'),
        ('p0006_c0_37_1280x720.raw', 'p0007_c0_37_1920x1080.raw', 'frame601 present pass p0007 (input p0006)'),
    ]
    for a, b, t in pairs:
        analyse(a, b, t)