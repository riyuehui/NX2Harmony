# Print verbatim draw lines of the additive fullscreen quad (add1) and the
# preceding 3-draw additive pass, for a window of frames, to compare vertex
# stream addresses / uniform bindings between flicker and clean frames.
import re
import sys
import io

PATH = sys.argv[1] if len(sys.argv) > 1 else 'f345_index.txt'
LO = int(sys.argv[2]) if len(sys.argv) > 2 else 290
HI = int(sys.argv[3]) if len(sys.argv) > 3 else 305
FLICKER = {298, 299}

pass_re = re.compile(
    r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) '
    r'cleared (0x[0-9a-f]+|\d+) c0@(0x[0-9a-f]+)(?: d@(0x[0-9a-f]+))?')
draw_re = re.compile(r'^\s+draw prim (\d+) count (\d+)')
frame_re = re.compile(r'^== frame (\d+)')

frames, cur = [], None
for ln in io.open(PATH, 'r', encoding='utf-8', errors='replace'):
    ln = ln.rstrip('\n')
    m = frame_re.match(ln)
    if m:
        cur = (int(m.group(1)), [])
        frames.append(cur)
        continue
    if cur is None:
        cur = (-1, [])
        frames.append(cur)
    cur[1].append(ln)

for fno, lines in frames:
    if not (LO <= fno <= HI):
        continue
    passes, pending = [], []
    for ln in lines:
        m = pass_re.match(ln)
        if m:
            passes.append((m, pending))
            pending = []
            continue
        if draw_re.match(ln):
            pending.append(ln)
    print('=== frame %d%s : %d passes ===' % (
        fno, '  << FLICKER' if fno in FLICKER else '', len(passes)))
    for m, dl in passes:
        w, h, dr = int(m.group(2)), int(m.group(3)), int(m.group(6))
        if w != 1280 or h != 720:
            continue
        if dr > 3:
            continue
        print('  p%s %dx%d draws=%d cleared=%s c0@%s' % (
            m.group(1), w, h, dr, m.group(7), m.group(8)))
        for d in dl:
            print('    ' + d.strip())
    print()