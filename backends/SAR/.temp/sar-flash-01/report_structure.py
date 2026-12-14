"""Structure of every pass-probe report: draw counts, accumulation state, brightness ratio.

The input-content cross-check proved the sampled zeros are real (the producing pass's
OUTPUT probe, which uses the correct c0_level/c0_layer, agrees to 0.0000). So the question
moves upstream: what makes a pass emit black, or emit ~2x the light, between ADJACENT frames?

Two things the report already carries and the earlier analyses never lined up:
  * draws flash vs good  -- a pass that runs extra draws into a target that is NOT cleared
    accumulates light (blend is enabled on these passes).
  * "loaded (not cleared)" + "last drawn earlier this frame at pass N" -- the same colour
    image is written by several passes per frame, so the frame's brightness is a sum.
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
target_re = re.compile(
    r"colour target (0x[0-9a-f]+): (cleared at the pass start|loaded \(not cleared\)), "
    r"(also in|NOT in) the other frame, last drawn earlier this frame at pass (-?\d+)")
clears_re = re.compile(
    r"since the pass before: (\d+) colour clears issued \((\d+) skipped: render disabled, "
    r"(\d+) inside a pass\), last clear colour ([^;]+); (\d+) SetRenderTargets")
blend_re = re.compile(r"colour mask (0x[0-9a-f]+), blend (0x[0-9a-f]+)")
reads_re = re.compile(r";\s*reads(.*)$")
read_item_re = re.compile(r"\[(0x[0-9a-f]+)(?: s(\d+))? (\d+)x(\d+)")
event_re = re.compile(r"(bright flash|dark flash|white blob|flicker)[^\n]*?frame (\d+)")
paired_re = re.compile(r"(\d+) passes paired, (\d+) differ")

reports = []
for i, line in enumerate(lines):
    hm = header_re.search(line)
    if not hm:
        continue
    r = {"line": i + 1, "frame": int(hm.group(1)), "n": int(hm.group(2)),
         "good": int(hm.group(3)), "good_n": int(hm.group(4)), "passes": [], "event": "?"}
    for j in range(i - 1, max(-1, i - 15), -1):
        em = event_re.search(lines[j])
        if em and int(em.group(2)) == r["frame"]:
            r["event"] = em.group(1)
            r["event_text"] = lines[j].split("] ", 1)[-1].strip()
            break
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
                   "tgt": {}, "good_tgt": {}, "clears": None, "good_clears": None,
                   "blend": None, "good_blend": None, "nreads": 0, "good_nreads": 0}
            r["passes"].append(cur)
            side = None
        elif cur is not None:
            if "flash: fs " in t:
                side = "flash"
                rm = reads_re.search(t)
                if rm:
                    cur["nreads"] = len(read_item_re.findall(rm.group(1)))
            elif "good : fs " in t:
                side = "good"
                rm = reads_re.search(t)
                if rm:
                    cur["good_nreads"] = len(read_item_re.findall(rm.group(1)))
            elif side:
                tm = target_re.search(t)
                if tm:
                    cur["tgt" if side == "flash" else "good_tgt"] = {
                        "addr": tm.group(1), "cleared": tm.group(2).startswith("cleared"),
                        "prev": int(tm.group(4))}
                cm = clears_re.search(t)
                if cm:
                    cur["clears" if side == "flash" else "good_clears"] = (
                        int(cm.group(1)), int(cm.group(2)), int(cm.group(3)), int(cm.group(5)))
                bm = blend_re.search(t)
                if bm:
                    cur["blend" if side == "flash" else "good_blend"] = (bm.group(1), bm.group(2))
        if paired_re.search(t):
            break
        j += 1
    reports.append(r)

print("file=%s  reports=%d" % (path, len(reports)))
print("events=%s" % dict(Counter(r["event"] for r in reports)))

draw_delta = Counter()
ratio_buckets = Counter()
accum = Counter()
print("\n== PER-PASS TABLE (every printed pass of every report) ==")
print("frame/good gap ev | pass(g) size drawsF/drawsG dDraw | meanF meanG ratio | clearedF/G prevF/G | readsF/G")
for r in reports:
    gap = r["good"] - r["frame"]
    for p in r["passes"]:
        dd = p["draws"] - p["good_draws"]
        draw_delta["same" if dd == 0 else ("flash+%d" % dd if dd > 0 else "good+%d" % -dd)] += 1
        ratio = p["mean"] / p["good_mean"] if p["good_mean"] else (float("inf") if p["mean"] else 1.0)
        if p["mean"] == 0 and p["good_mean"] == 0:
            b = "both-zero"
        elif p["mean"] == 0 or p["good_mean"] == 0:
            b = "ONE-ZERO"
        elif 1.8 <= ratio <= 2.3:
            b = "~2x"
        elif 0.43 <= ratio <= 0.56:
            b = "~0.5x"
        elif 0.9 <= ratio <= 1.1:
            b = "~same"
        else:
            b = "other(%.2f)" % ratio
        ratio_buckets[b] += 1
        tf, tg = p["tgt"], p["good_tgt"]
        if tf and tg:
            key = ("cleared" if tf["cleared"] else "loaded") + "/" + ("cleared" if tg["cleared"] else "loaded")
            accum[key] += 1
            if not tf["cleared"] and tf["prev"] >= 0:
                accum["flash target reused from pass %d" % tf["prev"]] += 1
        print("%5d/%-5d %+3d %-12s | %2d(%2d) %4dx%-4d %4d/%-4d %+5d | %.4f %.4f %6s | %s/%s %d/%d | %d/%d"
              % (r["frame"], r["good"], gap, r["event"], p["pass"], p["good_pass"], p["w"], p["h"],
                 p["draws"], p["good_draws"], dd, p["mean"], p["good_mean"],
                 ("%.2f" % ratio) if ratio != float("inf") else "inf",
                 "C" if tf.get("cleared") else ("L" if tf else "?"),
                 "C" if tg.get("cleared") else ("L" if tg else "?"),
                 tf.get("prev", -9), tg.get("prev", -9), p["nreads"], p["good_nreads"]))

print("\ndraw-count deltas = %s" % dict(draw_delta))
print("brightness ratio buckets = %s" % dict(ratio_buckets))
print("target clear state = %s" % dict(accum))

print("\n== PASSES WITH ONE SIDE EXACTLY ZERO ==")
for r in reports:
    for p in r["passes"]:
        if (p["mean"] == 0) != (p["good_mean"] == 0):
            print("F%d vs F%d (gap %+d, %s) pass %d(g%d) %dx%d draws %d/%d mean %.4f/%.4f"
                  % (r["frame"], r["good"], r["good"] - r["frame"], r["event"],
                     p["pass"], p["good_pass"], p["w"], p["h"], p["draws"], p["good_draws"],
                     p["mean"], p["good_mean"]))
            print("   flash target %s cleared=%s prev=%s clears=%s blend=%s"
                  % (p["tgt"].get("addr"), p["tgt"].get("cleared"), p["tgt"].get("prev"),
                     p["clears"], p["blend"]))
            print("   good  target %s cleared=%s prev=%s clears=%s blend=%s"
                  % (p["good_tgt"].get("addr"), p["good_tgt"].get("cleared"), p["good_tgt"].get("prev"),
                     p["good_clears"], p["good_blend"]))
            if r.get("event_text"):
                print("   event: %s" % r["event_text"])

print("\n== PASSES WITH ~2x OR ~0.5x BRIGHTNESS ==")
for r in reports:
    for p in r["passes"]:
        if not p["mean"] or not p["good_mean"]:
            continue
        ratio = p["mean"] / p["good_mean"]
        if 1.8 <= ratio <= 2.3 or 0.43 <= ratio <= 0.56:
            print("F%d vs F%d (gap %+d, %s) pass %d(g%d) draws %d/%d (%+d) mean %.4f/%.4f ratio %.3f reads %d/%d"
                  % (r["frame"], r["good"], r["good"] - r["frame"], r["event"],
                     p["pass"], p["good_pass"], p["draws"], p["good_draws"],
                     p["draws"] - p["good_draws"], p["mean"], p["good_mean"], ratio,
                     p["nreads"], p["good_nreads"]))