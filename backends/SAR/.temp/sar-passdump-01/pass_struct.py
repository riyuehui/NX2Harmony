"""Pass structure of the alternating frames, to spot the post/tonemap pass."""
import re
from pathlib import Path

IDX = Path(__file__).resolve().parent / "pd345buf" / "passdump" / "index.txt"
want = {272, 273, 274, 275}
frame = None
out = []
with IDX.open("r", encoding="utf-8", errors="replace") as fh:
    for line in fh:
        m = re.match(r"== frame (\d+)", line)
        if m:
            frame = int(m.group(1))
            continue
        if frame in want and line.startswith("p"):
            out.append((frame, line.rstrip()))

for f in sorted(want):
    rows = [l for fr, l in out if fr == f]
    print("== frame %d : %d passes" % (f, len(rows)))
    for l in rows:
        # compact: keep size, colour/depth fmt, draws, cleared, targets
        print("   " + l[:190])
    print()