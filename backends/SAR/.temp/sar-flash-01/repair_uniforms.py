"""Re-pair the uniform buffers by ORDINAL, offline, on the log we already have.

probe_report_inner pairs buffers by (stage, reg) only and takes the FIRST match
(vk_draw.c:1236). These passes bind six "vs uniform 0" buffers each, so five of the six
comparisons are against the wrong buffer: the printed "differs from byte N" lines are
pairing artifacts, and a real difference in the other five is invisible.

The log already carries the full inventory of both sides, in binding order. Pairing the
k-th "vs uniform 0" of the flash frame with the k-th of the good frame recovers the real
comparison without touching the device.

Also reports the address layout, because a constant address shift between frames (the
uniform ring buffer advancing) is itself normal and must not be read as a difference.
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
buf_re = re.compile(
    r"\b(vs|fs) (uniform|storage) (\d+) \((0x[0-9a-f]+), (\d+) bytes\):(.*)$")


def floats(text):
    out = []
    for tok in (text or "").split():
        try:
            out.append(float(tok))
        except ValueError:
            out.append(None)
    return out


def same(x, y):
    if x is None or y is None:
        return x is None and y is None
    if x != x and y != y:
        return True          # both printed nan: the bytes matched
    return x == y


reports = []
for i, line in enumerate(lines):
    hm = header_re.search(line)
    if not hm:
        continue
    r = {"line": i + 1, "frame": int(hm.group(1)), "good": int(hm.group(3)), "passes": []}
    j, cur, side = i + 1, None, None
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
                   "bufs": [], "good_bufs": []}
            r["passes"].append(cur)
            side = None
        elif cur is not None:
            if "flash: fs " in t:
                side = "flash"
            elif "good : fs " in t:
                side = "good"
            elif side:
                bm = buf_re.search(t)
                if bm:
                    cur["bufs" if side == "flash" else "good_bufs"].append({
                        "stage": bm.group(1), "kind": bm.group(2), "reg": int(bm.group(3)),
                        "addr": int(bm.group(4), 16), "n": int(bm.group(5)),
                        "f": floats(bm.group(6))})
        if re.search(r"\d+ passes paired, \d+ differ", t):
            break
        j += 1
    reports.append(r)

print("file=%s reports=%d" % (path, len(reports)))
stats = Counter()
real = []
for r in reports:
    for p in r["passes"]:
        # ordinal within (stage, kind, reg)
        def keyed(bl):
            seen = Counter()
            out = []
            for b in bl:
                k = (b["stage"], b["kind"], b["reg"])
                out.append((k, seen[k]))
                seen[k] += 1
            return out
        ka, kb = keyed(p["bufs"]), keyed(p["good_bufs"])
        ma = {k: b for k, b in zip(ka, p["bufs"])}
        mb = {k: b for k, b in zip(kb, p["good_bufs"])}
        for k in sorted(set(ma) | set(mb), key=lambda z: (z[0], z[1])):
            a, b = ma.get(k), mb.get(k)
            if a is None or b is None:
                stats["only one side"] += 1
                continue
            n = min(len(a["f"]), len(b["f"]))
            diffs = [q for q in range(n) if not same(a["f"][q], b["f"][q])]
            stats["ordinal-identical" if not diffs else "ordinal-DIFFERS"] += 1
            if diffs:
                real.append((r, p, k, a, b, diffs))

print("ordinal pairing verdicts = %s" % dict(stats))
print("\n== REAL UNIFORM DIFFERENCES (ordinal-paired) ==")
for r, p, k, a, b, diffs in real:
    ratio = p["mean"] / p["good_mean"] if p["good_mean"] else float("inf")
    print("F%d vs F%d pass %d(g%d) %dx%d draws %d/%d out %.4f/%.4f (x%.2f) | %s %s %d #%d"
          % (r["frame"], r["good"], p["pass"], p["good_pass"], p["w"], p["h"],
             p["draws"], p["good_draws"], p["mean"], p["good_mean"], ratio,
             k[0][0], k[0][1], k[0][2], k[1]))
    print("   addr %#x / %#x (shift %+d), %d/%d bytes, differing floats at %s"
          % (a["addr"], b["addr"], a["addr"] - b["addr"], a["n"], b["n"], diffs))
    lo = max(0, diffs[0] - 2)
    hi = min(len(a["f"]), diffs[-1] + 3)
    print("   flash[%d:%d] = %s" % (lo, hi, a["f"][lo:hi]))
    print("   good [%d:%d] = %s" % (lo, hi, b["f"][lo:hi]))

# How many of the OLD (stage,reg)-first-match verdicts were artifacts?
old = Counter()
for r in reports:
    for p in r["passes"]:
        for a in p["bufs"]:
            b = next((z for z in p["good_bufs"]
                      if z["stage"] == a["stage"] and z["kind"] == a["kind"] and z["reg"] == a["reg"]), None)
            if b is None:
                old["no match"] += 1
                continue
            n = min(len(a["f"]), len(b["f"]))
            d = any(not same(a["f"][q], b["f"][q]) for q in range(n))
            old["first-match DIFFERS" if d else "first-match identical"] += 1
print("\nOLD (stage,reg) first-match verdicts = %s" % dict(old))
print("=> the difference between the two verdict counts is the pairing artifact rate")