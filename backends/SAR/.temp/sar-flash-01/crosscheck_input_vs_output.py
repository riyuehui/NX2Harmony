"""Cross-check the new input-content samples against the producing pass's OUTPUT sample.

Why: the input blit hardcodes mipLevel 0 / arrayLayer 0, while the output blit uses the
pass's real R.c0_level / R.c0_layer (vk_draw.c:2242 can set a non-zero layer for cube /
array views). If a texture is read from a non-zero subresource, sampling layer 0 could
return a false zero. The output probe is the authority: it samples the subresource the
pass actually wrote.

For a read whose origin is "from pass N", compare, WITHIN THE SAME FRAME:
  consuming pass's input-content mean  vs  producing pass N's output mean
Both are 8x8 nearest downsamples. They agree only if the same subresource + region was
sampled, so agreement corroborates a real content difference; disagreement flags the
sampling-caliber risk instead.

Region caveat: output uses TOTK_VK_PASSPROBE_CROP (1280x720 top-left); input uses the
full extent. Identical only when the producing attachment is <= the crop in both axes.
"""
import re
import sys
from collections import Counter
from pathlib import Path

path = Path(sys.argv[1])
lines = path.read_text(encoding="utf-8", errors="replace").splitlines()

header_re = re.compile(
    r"pass probe, flash frame (\d+) \((\d+) passes probed\) vs the good frame (\d+) \((\d+)\)")
pass_re = re.compile(
    r"pass\s+(\d+) \(good\s+(\d+)\): (\d+)x(\d+) fmt (0x[0-9a-f]+), "
    r"(\d+) draws \(good (\d+)\): mean ([0-9.eE+-]+) bad (\d+), good ([0-9.eE+-]+) bad (\d+)")
reads_re = re.compile(r";\s*reads(.*)$")
read_item_re = re.compile(
    r"\[(0x[0-9a-f]+)(?: s(\d+))? (\d+)x(\d+) (0x[0-9a-f]+) ([^\]]*)\]")
sampled_re = re.compile(
    r"input content sampled: (\d+) of (\d+) texture\(s\), 8x8 each:(.*)$")
sample_item_re = re.compile(r"\[(0x[0-9a-f]+) mean ([0-9.eE+-]+) bad (\d+)\]")
diff_re = re.compile(
    r"input (\d+) \((0x[0-9a-f]+) s(\d+)\) CONTENT DIFFERS: "
    r"flash mean ([0-9.eE+-]+) bad (\d+), good ([0-9.eE+-]+) bad (\d+)")
same_re = re.compile(
    r"input (\d+) \((0x[0-9a-f]+) s(\d+)\) content same: mean ([0-9.eE+-]+) / ([0-9.eE+-]+)")
nosamp_re = re.compile(
    r"input (\d+) \((0x[0-9a-f]+) s(\d+)\) content: flash mean ([0-9.eE+-]+) bad (\d+), NOT sampled")
from_re = re.compile(r"from pass (\d+)")
paired_re = re.compile(r"(\d+) passes paired, (\d+) differ")

CROP_W, CROP_H = 1280, 720


def parse_reads(text):
    out = []
    for m in read_item_re.finditer(text or ""):
        fm = from_re.search(m.group(6))
        out.append({"addr": m.group(1),
                    "serial": int(m.group(2)) if m.group(2) else None,
                    "w": int(m.group(3)), "h": int(m.group(4)),
                    "fmt": m.group(5), "origin": m.group(6).strip(),
                    "from": int(fm.group(1)) if fm else None})
    return out


reports = []
for i, line in enumerate(lines):
    hm = header_re.search(line)
    if not hm:
        continue
    r = {"line": i + 1, "frame": int(hm.group(1)), "n": int(hm.group(2)),
         "good": int(hm.group(3)), "good_n": int(hm.group(4)), "passes": []}
    j = i + 1
    cur = None
    side = None
    while j < len(lines):
        t = lines[j]
        if header_re.search(t):
            break
        pm = pass_re.search(t)
        if pm:
            cur = {"pass": int(pm.group(1)), "good_pass": int(pm.group(2)),
                   "w": int(pm.group(3)), "h": int(pm.group(4)),
                   "draws": int(pm.group(6)), "good_draws": int(pm.group(7)),
                   "mean": float(pm.group(8)), "good_mean": float(pm.group(10)),
                   "reads": [], "good_reads": [],
                   "samp": {}, "good_samp": {}, "cmp": []}
            r["passes"].append(cur)
            side = None
        elif cur is not None:
            if "flash: fs " in t:
                side = "flash"
                rm = reads_re.search(t)
                if rm:
                    cur["reads"] = parse_reads(rm.group(1))
            elif "good : fs " in t:
                side = "good"
                rm = reads_re.search(t)
                if rm:
                    cur["good_reads"] = parse_reads(rm.group(1))
            elif side:
                sm = sampled_re.search(t)
                if sm:
                    key = "samp" if side == "flash" else "good_samp"
                    for im in sample_item_re.finditer(sm.group(3)):
                        cur[key][im.group(1)] = (float(im.group(2)), int(im.group(3)))
                dm = diff_re.search(t)
                if dm:
                    cur["cmp"].append({"k": int(dm.group(1)), "addr": dm.group(2),
                                       "serial": int(dm.group(3)), "verdict": "DIFFERS",
                                       "a": float(dm.group(4)), "b": float(dm.group(6))})
                sm2 = same_re.search(t)
                if sm2:
                    cur["cmp"].append({"k": int(sm2.group(1)), "addr": sm2.group(2),
                                       "serial": int(sm2.group(3)), "verdict": "same",
                                       "a": float(sm2.group(4)), "b": float(sm2.group(5))})
                nm = nosamp_re.search(t)
                if nm:
                    cur["cmp"].append({"k": int(nm.group(1)), "addr": nm.group(2),
                                       "serial": int(nm.group(3)), "verdict": "NOT-SAMPLED-GOOD",
                                       "a": float(nm.group(4)), "b": None})
        pm2 = paired_re.search(t)
        if pm2:
            r["paired"] = int(pm2.group(1))
            r["differ"] = int(pm2.group(2))
            break
        j += 1
    reports.append(r)

print("file=%s" % path)
print("reports=%d" % len(reports))
gaps = Counter(abs(r["good"] - r["frame"]) for r in reports)
print("frame gaps (|good-flash|) = %s" % dict(sorted(gaps.items())))
print("adjacent-frame reports (gap==1) = %d" % gaps.get(1, 0))

stats = Counter()
rows = []
for r in reports:
    gap = abs(r["good"] - r["frame"])
    # index the printed (i.e. output-differing) passes by their index in each frame
    by_flash = {p["pass"]: p for p in r["passes"]}
    by_good = {p["good_pass"]: p for p in r["passes"]}
    for p in r["passes"]:
        for c in p["cmp"]:
            if c["verdict"] != "DIFFERS":
                stats["input " + c["verdict"]] += 1
                continue
            stats["input DIFFERS"] += 1
            k = c["k"]
            fa = p["reads"][k] if k < len(p["reads"]) else None
            fb = p["good_reads"][k] if k < len(p["good_reads"]) else None
            note = []
            verdict = "NO-PRODUCER-DATA"
            # flash side
            for tag, rd, idx, mean_in in (("flash", fa, by_flash, c["a"]),
                                          ("good", fb, by_good, c["b"])):
                if rd is None:
                    note.append("%s: read index %d out of range" % (tag, k))
                    continue
                if rd["addr"] != c["addr"]:
                    note.append("%s: imap/read mismatch %s vs %s" % (tag, rd["addr"], c["addr"]))
                if rd["from"] is None:
                    note.append("%s: origin '%s' (not a colour pass this frame)" % (tag, rd["origin"]))
                    continue
                prod = idx.get(rd["from"])
                if prod is None:
                    note.append("%s: producer pass %d output IDENTICAL (not printed)" % (tag, rd["from"]))
                    continue
                same_region = prod["w"] <= CROP_W and prod["h"] <= CROP_H
                d = abs(mean_in - prod["mean" if tag == "flash" else "good_mean"])
                note.append("%s: producer pass %d output %.4f vs input %.4f (delta %.4f, region %s)"
                            % (tag, rd["from"], prod["mean" if tag == "flash" else "good_mean"],
                               mean_in, d, "same" if same_region else "CROP-MISMATCH"))
                if not same_region:
                    verdict = "REGION-CONFOUND"
                elif d <= 0.02 * (abs(mean_in) + abs(prod["mean" if tag == "flash" else "good_mean"])) + 0.005:
                    if verdict != "REGION-CONFOUND":
                        verdict = "CORROBORATED"
                else:
                    verdict = "SUBRESOURCE-SUSPECT"
            # a zero on one side and non-zero on the other, with the producer agreeing,
            # is the strongest form: the producing pass really emitted black.
            zero = (c["a"] == 0.0) != (c["b"] == 0.0)
            stats[verdict] += 1
            if zero:
                stats["exactly-one-side-zero"] += 1
            rows.append((r, p, c, gap, verdict, zero, note))

print("\nverdicts = %s" % dict(stats))
print("\n== EVERY CONTENT DIFFERS, WITH PRODUCER CROSS-CHECK ==")
for r, p, c, gap, verdict, zero, note in rows:
    print("F%d vs F%d (gap %d) line %d | pass %d(g%d) %dx%d draws %d/%d | out mean %.4f/%.4f"
          % (r["frame"], r["good"], gap, r["line"], p["pass"], p["good_pass"],
             p["w"], p["h"], p["draws"], p["good_draws"], p["mean"], p["good_mean"]))
    print("   input %d %s s%d: flash %.4f / good %.4f  -> %s%s"
          % (c["k"], c["addr"], c["serial"], c["a"], c["b"], verdict,
             "  [EXACTLY ONE SIDE ZERO]" if zero else ""))
    for n in note:
        print("      " + n)

print("\n== ADJACENT-FRAME REPORTS ONLY (gap==1: least animation confound) ==")
for r, p, c, gap, verdict, zero, note in rows:
    if gap != 1:
        continue
    print("F%d vs F%d pass %d(g%d) input %d %s: %.4f / %.4f -> %s%s"
          % (r["frame"], r["good"], p["pass"], p["good_pass"], c["k"], c["addr"],
             c["a"], c["b"], verdict, "  [ONE SIDE ZERO]" if zero else ""))
    for n in note:
        print("      " + n)