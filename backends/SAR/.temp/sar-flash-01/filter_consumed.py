"""Classify every ordinal-paired uniform difference by whether the shader READS those bytes.

The probe dumps a fixed 96/192-byte window of each bound constant buffer, but a program
only reads part of it. ca1e8e4dc8ee46e8 (the sprite VS used by the bright pass 2) reads
vp_c3 bytes [0,64) and vp_c4 bytes [0,16); bytes 64..95 are never touched, so a difference
there cannot change that program's output. Reporting it as a lead was a mistake.

Grounding, all local and read-only:
  * reg -> binding comes from the seed's own .vk "b <bnd> <cnt> <dt> <kind> <reg> ..." lines,
    keeping kind == 2 (RB_CBUF, vk_int.h:673) which is what pass_buf_note reports (vk_draw.c:6479).
  * consumed byte ranges come from uniform_range.py, which uses the authoritative opcode and
    decoration numbers exported from the in-repo spirv.hpp.
  * the VS programs a pass uses are the ones the log names in its "draw N: vs <hash>" and
    "its first draw: vs <hash>" lines. Only those four draws are printed, so a pass may use
    more programs than we can see; such passes are marked PARTIAL, not cleared.

Usage: python filter_consumed.py LOG [--shaders DIR]
"""
import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from uniform_range import analyse

HERE = Path(__file__).resolve().parent

header_re = re.compile(
    r"pass probe, flash frame (\d+) \((\d+) passes probed\) vs the good frame (\d+) \((\d+)\)")
pass_re = re.compile(
    r"pass\s+(\d+) \(good\s+(\d+)\): (\d+)x(\d+) fmt (0x[0-9a-f]+), "
    r"(\d+) draws \(good (\d+)\): mean ([0-9.eE+-]+) bad (\d+), good ([0-9.eE+-]+) bad (\d+)")
buf_re = re.compile(r"\b(vs|fs) (uniform|storage) (\d+) \((0x[0-9a-f]+), (\d+) bytes\):(.*)$")
vs_re = re.compile(r"\bvs ([0-9a-f]{16})\b")
read_re = re.compile(r"\[(0x[0-9a-f]+) s(\d+) (\d+)x(\d+) (0x[0-9a-f]+) ([^\]]*)\]")
bline_re = re.compile(r"^b\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(-?\d+)\s+(-?\d+)")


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
        return True
    return x == y


def load_shaders(directory):
    """hash16 -> {reg: consumed byte ranges}, plus which regs the program binds at all."""
    info = {}
    for spv in sorted(Path(directory).glob('*.spv')):
        stem = spv.name[:-4]
        h16 = stem.split('-')[0][:16]
        vk = spv.with_suffix('.vk')
        if not vk.exists():
            continue
        reg2bnd = {}
        for line in vk.read_text(encoding='utf8', errors='replace').splitlines():
            m = bline_re.match(line.strip())
            if not m:
                continue
            bnd, cnt, dt, kind, reg = (int(m.group(i)) for i in range(1, 6))
            if kind == 2 and reg >= 0:          # RB_CBUF
                reg2bnd[reg] = bnd
        try:
            _, reads = analyse(spv)
        except Exception as exc:                # noqa: BLE001 - report and keep going
            print('  !! cannot analyse %s: %s' % (spv.name, exc))
            continue
        consumed = {}
        for reg, bnd in reg2bnd.items():
            r = reads.get(bnd)
            consumed[reg] = sorted(r['reads']) if r else []
        info[h16] = {'name': spv.name, 'regs': consumed,
                     'bindings': {b: i['name'] for b, i in reads.items()}}
    return info


def parse(path):
    lines = Path(path).read_text(encoding='utf-8', errors='replace').splitlines()
    reports = []
    for i, line in enumerate(lines):
        hm = header_re.search(line)
        if not hm:
            continue
        r = {'line': i + 1, 'frame': int(hm.group(1)), 'good': int(hm.group(3)), 'passes': []}
        j, cur, side = i + 1, None, None
        while j < len(lines):
            t = lines[j]
            if header_re.search(t):
                break
            pm = pass_re.search(t)
            if pm:
                cur = {'pass': int(pm.group(1)), 'good_pass': int(pm.group(2)),
                       'w': int(pm.group(3)), 'h': int(pm.group(4)),
                       'draws': int(pm.group(6)), 'good_draws': int(pm.group(7)),
                       'mean': float(pm.group(8)), 'good_mean': float(pm.group(10)),
                       'bufs': [], 'good_bufs': [], 'vs': set(), 'good_vs': set(),
                       'reads': set(), 'good_reads': set(), 'printed_draws': 0}
                r['passes'].append(cur)
                side = None
            elif cur is not None:
                if 'flash: fs ' in t:
                    side = 'flash'
                elif 'good : fs ' in t:
                    side = 'good'
                if side:
                    # the reads list lives on the same line as "flash: fs" / "good : fs"
                    for rm in read_re.finditer(t):
                        cur['reads' if side == 'flash' else 'good_reads'].add(
                            (rm.group(1), int(rm.group(2))))
                if side and 'flash: fs ' not in t and 'good : fs ' not in t:
                    bm = buf_re.search(t)
                    if bm:
                        cur['bufs' if side == 'flash' else 'good_bufs'].append({
                            'stage': bm.group(1), 'kind': bm.group(2), 'reg': int(bm.group(3)),
                            'addr': int(bm.group(4), 16), 'n': int(bm.group(5)),
                            'f': floats(bm.group(6))})
                    vm = vs_re.search(t)
                    if vm and ('draw ' in t or 'its first draw' in t):
                        cur['vs' if side == 'flash' else 'good_vs'].add(vm.group(1))
                        if re.search(r'draw \d+:', t):
                            cur['printed_draws'] += 1
            if re.search(r'\d+ passes paired, \d+ differ', t):
                break
            j += 1
        reports.append(r)
    return reports


def merge(ranges):
    out = []
    for b, e in sorted(ranges):
        if out and b <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((b, e))
    return out


def intersects(dbytes, ranges):
    # half-open intervals [s,e) and [b,e2) overlap iff b < e and s < e2
    return any(b < e and s < e2 for (s, e) in ranges for (b, e2) in dbytes)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('log')
    ap.add_argument('--shaders', default=str(HERE / 'final-pass'))
    args = ap.parse_args(argv)

    shaders = load_shaders(args.shaders)
    print('locally available programs: %d' % len(shaders))
    for h, s in sorted(shaders.items()):
        print('  %s  %s' % (h, {r: merge(v) for r, v in s['regs'].items()}))

    reports = parse(args.log)
    print('\nfile=%s reports=%d' % (args.log, len(reports)))

    stats = Counter()
    per_report = []
    missing = Counter()
    detail = []
    for r in reports:
        rep = {'frame': r['frame'], 'good': r['good'], 'consumed_diffs': 0,
               'dead_diffs': 0, 'unknown': 0, 'passes': 0, 'draw_delta': [], 'tex_delta': []}
        for p in r['passes']:
            rep['passes'] += 1
            vset = p['vs'] | p['good_vs']
            known = [v for v in vset if v in shaders]
            unknown = [v for v in vset if v not in shaders]
            for v in unknown:
                missing[v] += 1
            # a pass is only fully covered if every draw printed uses a known program
            full = (not unknown) and p['printed_draws'] > 0 and (
                p['printed_draws'] >= min(p['draws'], 4))
            rep['draw_delta'].append(p['draws'] - p['good_draws'])
            extra = p['reads'] - p['good_reads']
            gone = p['good_reads'] - p['reads']
            if extra or gone:
                rep['tex_delta'].append((p['pass'], sorted(extra), sorted(gone)))

            def keyed(bl):
                seen, out = Counter(), []
                for b in bl:
                    k = (b['stage'], b['kind'], b['reg'])
                    out.append((k, seen[k]))
                    seen[k] += 1
                return out
            ma = {k: b for k, b in zip(keyed(p['bufs']), p['bufs'])}
            mb = {k: b for k, b in zip(keyed(p['good_bufs']), p['good_bufs'])}
            for k in sorted(set(ma) | set(mb)):
                a, b = ma.get(k), mb.get(k)
                if a is None or b is None:
                    stats['only one side'] += 1
                    continue
                if a['kind'] != 'uniform' or a['stage'] != 'vs':
                    stats['non-vs-uniform skipped'] += 1
                    continue
                n = min(len(a['f']), len(b['f']))
                diffs = [q for q in range(n) if not same(a['f'][q], b['f'][q])]
                if not diffs:
                    stats['identical'] += 1
                    continue
                dbytes = [(q * 4, q * 4 + 4) for q in diffs]
                # union of consumed ranges for this reg over the programs the pass names
                ranges = []
                for v in known:
                    ranges.extend(shaders[v]['regs'].get(a['reg'], []))
                ranges = merge(ranges)
                if unknown:
                    verdict = 'UNKNOWN-VS'
                    rep['unknown'] += 1
                    stats['diff UNKNOWN-VS'] += 1
                elif not ranges:
                    verdict = 'REG-NOT-BOUND'
                    rep['dead_diffs'] += 1
                    stats['diff REG-NOT-BOUND'] += 1
                elif intersects(dbytes, ranges):
                    verdict = 'CONSUMED'
                    rep['consumed_diffs'] += 1
                    stats['diff CONSUMED'] += 1
                else:
                    verdict = 'DEAD-BYTES'
                    rep['dead_diffs'] += 1
                    stats['diff DEAD-BYTES'] += 1
                detail.append((r, p, k, a, b, diffs, verdict, ranges, full, unknown))
        per_report.append(rep)

    print('\n== uniform difference verdicts (ordinal-paired, vs uniform only) ==')
    for k, v in sorted(stats.items()):
        print('  %-28s %d' % (k, v))
    if missing:
        print('\nprograms named by the log but not extracted locally: %s' % dict(missing))

    print('\n== per report ==')
    print('frame(good)   passes  CONSUMED  DEAD  UNKNOWN  draw-deltas            texture-set-deltas')
    for rep in per_report:
        dd = ','.join('%+d' % x for x in rep['draw_delta'] if x) or 'none'
        td = ';'.join('p%d+%d/-%d' % (t[0], len(t[1]), len(t[2])) for t in rep['tex_delta']) or 'none'
        print('F%-5d(%-5d) %3d      %3d     %3d    %3d     %-22s %s'
              % (rep['frame'], rep['good'], rep['passes'], rep['consumed_diffs'],
                 rep['dead_diffs'], rep['unknown'], dd, td))

    n_c = sum(1 for x in per_report if x['consumed_diffs'])
    n_u = sum(1 for x in per_report if x['unknown'])
    print('\nreports with >=1 CONSUMED uniform difference: %d / %d' % (n_c, len(per_report)))
    print('reports with >=1 UNKNOWN-VS difference:       %d / %d' % (n_u, len(per_report)))

    print('\n== CONSUMED differences in detail ==')
    for r, p, k, a, b, diffs, verdict, ranges, full, unknown in detail:
        if verdict != 'CONSUMED':
            continue
        ratio = p['mean'] / p['good_mean'] if p['good_mean'] else float('inf')
        print('F%d vs F%d pass %d(g%d) draws %d/%d out x%.2f | vs uniform %d #%d addr %#x/%#x'
              % (r['frame'], r['good'], p['pass'], p['good_pass'], p['draws'], p['good_draws'],
                 ratio, k[0][2], k[1], a['addr'], b['addr']))
        print('   consumed ranges %s; differing bytes %s' % (ranges, [(q * 4, q * 4 + 4) for q in diffs]))
        for q in diffs:
            if any(s <= q * 4 < e for s, e in ranges):
                print('     float[%d] byte %d: flash=%s good=%s' % (q, q * 4, a['f'][q], b['f'][q]))
    return 0


if __name__ == '__main__':
    sys.exit(main())