import re
import sys
from collections import Counter
from pathlib import Path

path = Path(sys.argv[1])
lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
header_re = re.compile(
    r"pass probe, flash frame (\d+) \((\d+) passes probed\) vs the good frame (\d+) \((\d+)\)"
)
pass_re = re.compile(
    r"pass\s+(\d+) \(good\s+(\d+)\): (\d+)x(\d+) fmt (0x[0-9a-f]+), "
    r"(\d+) draws \(good (\d+)\): mean ([0-9.eE+-]+) bad (\d+), good ([0-9.eE+-]+) bad (\d+)"
)
target_re = re.compile(r"colour target (0x[0-9a-f]+):")
fs_re = re.compile(r"\bfs ([0-9a-f?]+),")
reads_re = re.compile(r"; reads(.*)$")
read_item_re = re.compile(
    r"\[(0x[0-9a-f]+)(?: s(\d+))? (\d+)x(\d+) (0x[0-9a-f]+) ([^\]]*)\]"
)


def parse_reads(text):
    items = []
    for m in read_item_re.finditer(text or ""):
        items.append({
            "addr": m.group(1),
            "serial": int(m.group(2)) if m.group(2) else None,
            "size": "%sx%s" % (m.group(3), m.group(4)),
            "fmt": m.group(5),
            "origin": m.group(6).strip(),
        })
    return items


nbuf_re = re.compile(r"buffers probed: (\d+)")
buf_re = re.compile(
    r"\b(vs|fs) (uniform|storage) (\d+) \((0x[0-9a-f]+), (\d+) bytes\):(.*)$"
)


def parse_floats(text):
    out = []
    for tok in (text or "").split():
        try:
            out.append(float(tok))
        except ValueError:
            out.append(None)
    return out


def same_float(x, y):
    # NaN != NaN under IEEE, but both sides printing nan means the bytes matched.
    # Treat nan==nan and -0.0==0.0 as identical so the verdicts stay honest.
    if x is None or y is None:
        return x is None and y is None
    if x != x and y != y:
        return True
    return x == y


def floats_same(a, b):
    return len(a) == len(b) and all(same_float(x, y) for x, y in zip(a, b))


vstream_re = re.compile(
    r"vertex stream (0x[0-9a-f]+) stride (\d+), (\d+) attribute\(s\) read:(.*)$"
)
vloc_re = re.compile(r"loc(\d+)=\[([^\]]*)\]")


def parse_vstream(text):
    m = vstream_re.search(text)
    if not m:
        return None
    attrs = {}
    for lm in vloc_re.finditer(m.group(4)):
        attrs[int(lm.group(1))] = parse_floats(lm.group(2))
    return {"addr": m.group(1), "stride": int(m.group(2)),
            "n": int(m.group(3)), "attrs": attrs}
event_res = [
    ("bright", re.compile(r"bright flash at frame (\d+)")),
    ("dark", re.compile(r"dark flash at frame (\d+)")),
    ("blob", re.compile(r"white blob at frame (\d+)")),
    ("flicker", re.compile(r"flicker.*frame (\d+)", re.IGNORECASE)),
]
reports = []
for i, line in enumerate(lines):
    hm = header_re.search(line)
    if not hm:
        continue
    report = {
        "line": i + 1,
        "frame": int(hm.group(1)),
        "n": int(hm.group(2)),
        "good": int(hm.group(3)),
        "good_n": int(hm.group(4)),
        "passes": [],
        "event": "?",
        "event_text": "",
    }
    for j in range(i - 1, max(-1, i - 12), -1):
        for kind, event_re in event_res:
            em = event_re.search(lines[j])
            if em and int(em.group(1)) == report["frame"]:
                report["event"] = kind
                report["event_text"] = lines[j].strip()
                break
        if report["event"] != "?":
            break
    j = i + 1
    current = None
    side = None
    while j < len(lines):
        text = lines[j]
        if header_re.search(text):
            break
        pm = pass_re.search(text)
        if pm:
            current = {
                "pass": int(pm.group(1)),
                "good_pass": int(pm.group(2)),
                "size": "%sx%s" % (pm.group(3), pm.group(4)),
                "fmt": pm.group(5),
                "draws": int(pm.group(6)),
                "good_draws": int(pm.group(7)),
                "mean": float(pm.group(8)),
                "bad": int(pm.group(9)),
                "good_mean": float(pm.group(10)),
                "good_bad": int(pm.group(11)),
                "target": "?",
                "good_target": "?",
                "fs": "?",
                "good_fs": "?",
                "reads": "",
                "good_reads": "",
                "nbuf": None,
                "good_nbuf": None,
                "bufs": [],
                "good_bufs": [],
                "vstreams": [],
                "good_vstreams": [],
            }
            report["passes"].append(current)
            side = None
        elif current is not None:
            if "      flash: fs " in text:
                side = "flash"
                fm = fs_re.search(text)
                rm = reads_re.search(text)
                if fm:
                    current["fs"] = fm.group(1)
                if rm:
                    current["reads"] = rm.group(1).strip()
            elif "      good : fs " in text:
                side = "good"
                fm = fs_re.search(text)
                rm = reads_re.search(text)
                if fm:
                    current["good_fs"] = fm.group(1)
                if rm:
                    current["good_reads"] = rm.group(1).strip()
            elif side:
                tm = target_re.search(text)
                if tm:
                    current["target" if side == "flash" else "good_target"] = tm.group(1)
                nm = nbuf_re.search(text)
                if nm:
                    current["nbuf" if side == "flash" else "good_nbuf"] = int(nm.group(1))
                bm = buf_re.search(text)
                if bm:
                    current["bufs" if side == "flash" else "good_bufs"].append({
                        "stage": bm.group(1),
                        "kind": bm.group(2),
                        "reg": int(bm.group(3)),
                        "addr": bm.group(4),
                        "n": int(bm.group(5)),
                        "floats": parse_floats(bm.group(6)),
                    })
                vs = parse_vstream(text)
                if vs:
                    current["vstreams" if side == "flash" else "good_vstreams"].append(vs)
        paired = re.search(r"(\d+) passes paired, (\d+) differ", text)
        if paired:
            report["paired"] = int(paired.group(1))
            report["differ"] = int(paired.group(2))
            j += 1
            break
        j += 1
    report.setdefault("paired", 0)
    report.setdefault("differ", len(report["passes"]))
    reports.append(report)

print("file=%s" % path)
print("reports=%d unique_frames=%d" % (len(reports), len({r["frame"] for r in reports})))
counts = Counter()
for r in reports:
    final = r["n"] - 1
    nums = [p["pass"] for p in r["passes"]]
    if not nums:
        kind = "zero-diff"
    elif nums == [final]:
        kind = "final-only"
    elif final in nums:
        kind = "earlier+final"
    else:
        kind = "earlier-only"
    r["kind"] = kind
    counts[kind] += 1
print("classes=%s" % dict(counts))
print("duplicate_frames=%s" % dict(Counter(r["frame"] for r in reports) - Counter({f: 1 for f in {r["frame"] for r in reports}})))
print("\nUNIQUE REPORTS (first report for each frame)")
print("line frame event good kind differing_passes final_mean/good final_target/good_target")
seen = set()
for r in reports:
    if r["frame"] in seen:
        continue
    seen.add(r["frame"])
    final = next((p for p in r["passes"] if p["pass"] == r["n"] - 1), None)
    nums = ",".join(str(p["pass"]) for p in r["passes"]) or "-"
    if final:
        means = "%.4f/%.4f" % (final["mean"], final["good_mean"])
        targets = "%s/%s" % (final["target"], final["good_target"])
    else:
        means = "-"
        targets = "-"
    print("%5d %5d %-7s %5d %-13s %-24s %-15s %s" % (
        r["line"], r["frame"], r["event"], r["good"], r["kind"], nums, means, targets))

print("\nNON-FINAL-ONLY DETAILS")
for r in reports:
    if r["kind"] == "final-only":
        continue
    print("line %d frame %d event=%s good=%d class=%s" % (
        r["line"], r["frame"], r["event"], r["good"], r["kind"]))
    for p in r["passes"]:
        print("  pass %d(g%d) %s draws=%d/%d mean=%.4f/%.4f bad=%d/%d fs=%s/%s target=%s/%s reads=%s | good=%s" % (
            p["pass"], p["good_pass"], p["size"], p["draws"], p["good_draws"],
            p["mean"], p["good_mean"], p["bad"], p["good_bad"], p["fs"], p["good_fs"],
            p["target"], p["good_target"], p["reads"], p["good_reads"]))

print("\nFINAL-ONLY TARGET GROUPS")
groups = {}
for r in reports:
    if r["kind"] != "final-only":
        continue
    p = r["passes"][0]
    groups.setdefault((p["target"], p["good_target"]), []).append(r)
for (target, good_target), group in groups.items():
    print("target=%s good_target=%s" % (target, good_target))
    for r in group:
        p = r["passes"][0]
        print("  frame=%d event=%s good=%d mean=%.4f good=%.4f fs=%s reads=%s" % (
            r["frame"], r["event"], r["good"], p["mean"], p["good_mean"], p["fs"], p["reads"]))

print("\nINPUT SERIAL COMPARISON (flash vs good, per differing pass)")
serial_stats = Counter()
for r in reports:
    for p in r["passes"]:
        fa = parse_reads(p["reads"])
        fb = parse_reads(p["good_reads"])
        if not fa and not fb:
            continue
        if any(i["serial"] is None for i in fa + fb):
            serial_stats["log without input serials"] += 1
            continue
        rows = []
        for k in range(max(len(fa), len(fb))):
            a = fa[k] if k < len(fa) else None
            b = fb[k] if k < len(fb) else None
            if a is None or b is None:
                rows.append("    in%d: only one side (%s / %s)" % (
                    k, a["addr"] if a else "-", b["addr"] if b else "-"))
                serial_stats["input count differs"] += 1
                continue
            same_addr = a["addr"] == b["addr"]
            same_serial = a["serial"] == b["serial"]
            if same_addr and same_serial:
                verdict = "same address, same serial"
                serial_stats["same address + same serial"] += 1
            elif same_addr:
                verdict = "SAME ADDRESS, DIFFERENT SERIAL"
                serial_stats["same address + different serial"] += 1
            else:
                verdict = "different address"
                serial_stats["different address"] += 1
            rows.append("    in%d: %s s%d %s %s [%s]  |  %s s%d %s %s [%s]  -> %s" % (
                k, a["addr"], a["serial"], a["size"], a["fmt"], a["origin"],
                b["addr"], b["serial"], b["size"], b["fmt"], b["origin"], verdict))
        print("  frame %d (%s) pass %d(g%d) %s mean=%.4f/%.4f" % (
            r["frame"], r["event"], p["pass"], p["good_pass"], p["size"],
            p["mean"], p["good_mean"]))
        for row in rows:
            print(row)
print("input serial verdicts=%s" % dict(serial_stats))

print("\nUNIFORM BUFFER INVENTORY AND VALUES")
buf_stats = Counter()
for r in reports:
    for p in r["passes"]:
        na, nb = p["nbuf"], p["good_nbuf"]
        if na is None and nb is None:
            buf_stats["log without buffer inventory"] += 1
            continue
        print("  frame %d (%s) pass %d(g%d) buffers probed flash=%s good=%s" % (
            r["frame"], r["event"], p["pass"], p["good_pass"], na, nb))
        if not na or not nb:
            buf_stats["a side captured no buffer"] += 1
            print("    BLIND: at least one side captured no uniform buffer")
        key = lambda b: (b["stage"], b["kind"], b["reg"])
        fa = {key(b): b for b in p["bufs"]}
        fb = {key(b): b for b in p["good_bufs"]}
        for k in sorted(set(fa) | set(fb)):
            a, b = fa.get(k), fb.get(k)
            if a is None or b is None:
                print("    %s %s %d: only one side" % k)
                buf_stats["buffer only on one side"] += 1
                continue
            diffs = [i for i in range(min(len(a["floats"]), len(b["floats"])))
                     if not same_float(a["floats"][i], b["floats"][i])]
            verdict = "DIFFERS at float %s" % diffs if diffs else "identical"
            buf_stats["buffer differs" if diffs else "buffer identical"] += 1
            print("    %s %s %d addr=%s/%s n=%d/%d -> %s" % (
                k[0], k[1], k[2], a["addr"], b["addr"], a["n"], b["n"], verdict))
            if k[0] == "vs" and k[1] == "uniform":
                for row in (4, 7):
                    lo, hi = row * 4, row * 4 + 4
                    if len(a["floats"]) >= hi and len(b["floats"]) >= hi:
                        print("      row %d (byte %d): flash %s | good %s%s" % (
                            row, lo * 4, a["floats"][lo:hi], b["floats"][lo:hi],
                            "" if floats_same(a["floats"][lo:hi], b["floats"][lo:hi]) else "  <-- DIFFERS"))
            if diffs:
                print("      flash: %s" % a["floats"][:32])
                print("      good : %s" % b["floats"][:32])
print("buffer verdicts=%s" % dict(buf_stats))

print("\nVERTEX ATTRIBUTE COMPARISON (first vertex of each attribute the VS reads)")
va_stats = Counter()
for r in reports:
    for p in r["passes"]:
        fa, fb = p["vstreams"], p["good_vstreams"]
        if not fa and not fb:
            va_stats["log without vertex attributes"] += 1
            continue
        print("  frame %d (%s) pass %d(g%d) draws logged flash=%d good=%d" % (
            r["frame"], r["event"], p["pass"], p["good_pass"], len(fa), len(fb)))
        for k in range(max(len(fa), len(fb))):
            a = fa[k] if k < len(fa) else None
            b = fb[k] if k < len(fb) else None
            if a is None or b is None:
                print("    draw %d: only one side" % k)
                va_stats["draw only on one side"] += 1
                continue
            print("    draw %d: stream %s/%s stride %d/%d" % (
                k, a["addr"], b["addr"], a["stride"], b["stride"]))
            if a["addr"] != b["addr"] or a["stride"] != b["stride"]:
                va_stats["stream binding differs"] += 1
                print("      STREAM BINDING DIFFERS")
            for loc in sorted(set(a["attrs"]) | set(b["attrs"])):
                av, bv = a["attrs"].get(loc), b["attrs"].get(loc)
                if av is None or bv is None:
                    print("      loc%d: only one side" % loc)
                    va_stats["attribute only on one side"] += 1
                    continue
                same = floats_same(av, bv)
                va_stats["attribute identical" if same else "attribute DIFFERS"] += 1
                print("      loc%d: flash %s | good %s%s" % (
                    loc, av, bv, "" if same else "   <-- DIFFERS"))
print("vertex attribute verdicts=%s" % dict(va_stats))
