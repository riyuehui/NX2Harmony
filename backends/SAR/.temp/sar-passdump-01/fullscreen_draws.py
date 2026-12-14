# Extract the fullscreen 1-draw passes (VS e80556c3...) from an index and show
# their primitive topology, vertex stream and bindings, to test whether the
# artifact triangle belongs to a strip or a list.
import io
import re
import sys

PATH = sys.argv[1]
lines = io.open(PATH, 'r', encoding='utf-8', errors='replace').read().splitlines()

pass_re = re.compile(r'^p(\d+) (\d+)x(\d+) colour (\d+) depth fmt (\d+) draws (\d+) cleared (\S+) c0@(0x[0-9a-f]+)')
frame_re = re.compile(r'^== frame (\d+)')

frame = None
pending = []
out = []
for ln in lines:
    mf = frame_re.match(ln)
    if mf:
        frame = int(mf.group(1))
        continue
    mp = pass_re.match(ln)
    if mp:
        idx = int(mp.group(1))
        ndraw = int(mp.group(6))
        if ndraw == 1 and any('e80556c390d8' in d for d in pending):
            for d in pending:
                keep = []
                for pat in (r'prim \d+ count \d+', r'inst \d+', r'blend \S+',
                            r'vp [\d,]+ \d+x\d+', r'vs [0-9a-f]{16}', r'fs [0-9a-f]{16}',
                            r'a\d+=\S+', r'vertex[^ ]*', r'cull \d+', r'depth test \d+'):
                    m = re.search(pat, d)
                    if m:
                        keep.append(m.group(0))
                out.append((frame, idx, mp.group(2) + 'x' + mp.group(3), mp.group(8), keep, d))
        pending = []
        continue
    if ln.strip().startswith('draw '):
        pending.append(ln.strip())

print('fullscreen 1-draw passes with VS e80556c3: %d' % len(out))
for (frame, idx, size, c0, keep, d) in out:
    print('  frame %s p%04d %s c0@%s' % (frame, idx, size, c0))
    print('     ' + ' | '.join(keep))
print()
# also show the present draws for topology comparison
print('=== all distinct draw topologies in this index ===')
tops = {}
for ln in lines:
    if ln.strip().startswith('draw '):
        m = re.search(r'prim (\d+) count (\d+)', ln)
        mv = re.search(r'vs ([0-9a-f]{16})', ln)
        if m:
            k = (m.group(1), m.group(2), mv.group(1)[:12] if mv else '-')
            tops[k] = tops.get(k, 0) + 1
for k, v in sorted(tops.items(), key=lambda x: -x[1]):
    print('  prim %s count %-4s vs %s : %d draws' % (k[0], k[1], k[2], v))