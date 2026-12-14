#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Which logged bindings / write events touch guest 0x2164c80280..0x2164c802b0?

The index logs storage bindings unconditionally (vk_draw.c pd_sbufs, "sN.M@addr+size"),
vertex streams per attribute ("@addr+size(pool ..)"), but uniform bindings ONLY when the
vertex stage has transform feedback ("u0.N@addr+size", gated by sh[0]->tf).
So absence of a uniform reference is NOT evidence of absence.

Write events outside the draw stream: vk_pd_write_note -> "inline update" (n<=64 only)
and "buffer copy to". Larger CPU writes to mapped memory are not logged at all.
"""
import re
import sys
from collections import Counter, defaultdict

IDX = sys.argv[1] if len(sys.argv) > 1 else r"D:\server\NX2Harmony\NX2Harmony\backends\SAR\.temp\sar-passdump-01\pd345buf\passdump\index.txt"

LO = 0x2164C80000
HI = LO + 0x10000          # the dumped window
T0 = 0x2164C80284          # float A (m[1][0] of the matrix at +0x280)
T1 = 0x2164C802AC          # float B (m[3][2])

re_bind = re.compile(r"@0x([0-9a-fA-F]+)\+0x([0-9a-fA-F]+)")
re_hex = re.compile(r"0x([0-9a-fA-F]{6,})")
re_frame = re.compile(r"^== frame (\d+)")
re_pass = re.compile(r"^p(\d+)\s")

kind_count = Counter()
win_refs = Counter()          # line-kind -> count of lines mentioning an addr inside the window
bind_cover = []               # bindings whose [addr, addr+size) covers T0 or T1
bind_in_win = Counter()       # base addr -> count, for bindings starting inside the window
write_events = []             # (frame, pass, kind, dst, n, tail)
mentions = Counter()          # exact hex token -> count, restricted to the window
frame = -1
pnum = -1
nlines = 0

with open(IDX, "r", encoding="utf-8", errors="replace") as f:
    for line in f:
        nlines += 1
        m = re_frame.match(line)
        if m:
            frame = int(m.group(1))
            continue
        m = re_pass.match(line)
        if m:
            pnum = int(m.group(1))
            kind_count["pass"] += 1
            continue
        s = line.strip()
        if not s:
            continue
        # classify
        if s.startswith("draw "):
            kind = "draw"
        elif s.startswith("inline update"):
            kind = "inline update"
        elif s.startswith("buffer copy to"):
            kind = "buffer copy to"
        elif s.startswith("report counter"):
            kind = "report counter"
        elif s.startswith("render cond"):
            kind = "render cond"
        elif s.startswith("clear"):
            kind = "clear"
        else:
            kind = s.split()[0]
        kind_count[kind] += 1

        # every hex token inside the dumped window
        hit = False
        for h in re_hex.findall(s):
            v = int(h, 16)
            if LO <= v < HI:
                mentions["0x%x" % v] += 1
                hit = True
        if hit:
            win_refs[kind] += 1

        # write events targeting the window
        if kind in ("inline update", "buffer copy to"):
            mm = re.match(r"(inline update|buffer copy to)\s+0x([0-9a-fA-F]+)\s*\+0x([0-9a-fA-F]+)", s)
            if mm:
                dst = int(mm.group(2), 16)
                n = int(mm.group(3), 16)
                if dst < HI and dst + n > LO:
                    write_events.append((frame, pnum, mm.group(1), dst, n, s[:180]))

        # binding coverage
        for mm in re_bind.finditer(s):
            a = int(mm.group(1), 16)
            n = int(mm.group(2), 16)
            if n == 0:
                continue
            if a < HI and a + n > LO:
                bind_in_win["0x%x" % a] += 1
            if a <= T0 < a + n or a <= T1 < a + n:
                pre = s[max(0, mm.start() - 14):mm.start()]
                bind_cover.append((frame, pnum, kind, a, n, pre, s[:200]))

out = []
out.append("index lines: %d" % nlines)
out.append("")
out.append("== line kinds ==")
for k, v in kind_count.most_common(30):
    out.append("  %-22s %d" % (k, v))
out.append("")
out.append("== lines mentioning an address inside [0x%x,0x%x) ==" % (LO, HI))
for k, v in win_refs.most_common():
    out.append("  %-22s %d" % (k, v))
out.append("")
out.append("== distinct hex tokens inside the window (top 40) ==")
for k, v in mentions.most_common(40):
    out.append("  %-16s %d" % (k, v))
out.append("")
out.append("== bindings STARTING inside the window (base -> count) ==")
if bind_in_win:
    for k, v in bind_in_win.most_common(40):
        out.append("  %-16s %d" % (k, v))
else:
    out.append("  (none)")
out.append("")
out.append("== bindings COVERING 0x%x or 0x%x : %d ==" % (T0, T1, len(bind_cover)))
for fr, pn, kind, a, n, pre, s in bind_cover[:40]:
    out.append("  frame %d pass %d [%s] base=0x%x size=0x%x pre=%r" % (fr, pn, kind, a, n, pre))
    out.append("      %s" % s)
out.append("")
out.append("== write events overlapping the window : %d ==" % len(write_events))
for fr, pn, kind, dst, n, s in write_events[:60]:
    out.append("  frame %d pass %d %s dst=0x%x n=0x%x" % (fr, pn, kind, dst, n))
    out.append("      %s" % s)

txt = "\n".join(out) + "\n"
sys.stdout.write(txt)
dst = r"D:\server\NX2Harmony\NX2Harmony\backends\SAR\.temp\sar-passdump-01\addr-refs.txt"
with open(dst, "w", encoding="utf-8", newline="\n") as f:
    f.write(txt)