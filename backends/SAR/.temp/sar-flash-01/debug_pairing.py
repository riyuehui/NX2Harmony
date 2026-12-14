"""Why does filter_consumed.py disagree with the raw log for F7388 pass 10?

The raw log shows 7 "differs from byte" lines for that pass, and the dumped buffer at
0x2164c93f00 clearly differs at float[0] and float[5], which ca1e8e4dc8ee46e8 reads
(vp_c3 bytes [0,64)). Yet the per-report table says CONSUMED 0 / DEAD 1 / total 2.

This dumps the ordinal pairing and the verdict inputs for one report so we can see
whether the parser, the shader range table, or the verdict logic is at fault.

Usage: python debug_pairing.py LOG FRAME [GOOD]
"""
import sys
from pathlib import Path

from filter_consumed import parse, load_shaders, merge, intersects, same, HERE


def main(argv):
    log, frame = argv[0], int(argv[1])
    good = int(argv[2]) if len(argv) > 2 else None
    shaders = load_shaders(str(HERE / 'final-pass'))
    print('loaded programs: %d' % len(shaders))
    for h, s in sorted(shaders.items()):
        print('  %s regs=%s' % (h, {r: merge(v) for r, v in s['regs'].items()}))

    reports = parse(log)
    print('\nparsed reports: %d' % len(reports))
    for r in reports:
        if r['frame'] != frame or (good is not None and r['good'] != good):
            continue
        print('\n=== F%d vs F%d (log line %d), %d passes parsed ==='
              % (r['frame'], r['good'], r['line'], len(r['passes'])))
        for p in r['passes']:
            print('\n-- pass %d (good %d) draws %d/%d mean %.4f/%.4f'
                  % (p['pass'], p['good_pass'], p['draws'], p['good_draws'],
                     p['mean'], p['good_mean']))
            print('   flash bufs=%d good bufs=%d  printed_draws=%d'
                  % (len(p['bufs']), len(p['good_bufs']), p['printed_draws']))
            print('   vs=%s good_vs=%s' % (sorted(p['vs']), sorted(p['good_vs'])))
            vset = p['vs'] | p['good_vs']
            known = [v for v in vset if v in shaders]
            unknown = [v for v in vset if v not in shaders]
            print('   known=%s unknown=%s' % (known, unknown))

            def keyed(bl):
                seen, out = {}, []
                for b in bl:
                    k = (b['stage'], b['kind'], b['reg'])
                    n = seen.get(k, 0)
                    out.append((k, n))
                    seen[k] = n + 1
                return out

            ma = {k: b for k, b in zip(keyed(p['bufs']), p['bufs'])}
            mb = {k: b for k, b in zip(keyed(p['good_bufs']), p['good_bufs'])}
            for k in sorted(set(ma) | set(mb)):
                a, b = ma.get(k), mb.get(k)
                if a is None or b is None:
                    print('   %s ONLY-ONE-SIDE' % (k,))
                    continue
                if a['kind'] != 'uniform' or a['stage'] != 'vs':
                    print('   %s SKIPPED (non-vs-uniform)' % (k,))
                    continue
                n = min(len(a['f']), len(b['f']))
                diffs = [q for q in range(n) if not same(a['f'][q], b['f'][q])]
                ranges = []
                for v in known:
                    ranges.extend(shaders[v]['regs'].get(a['reg'], []))
                ranges = merge(ranges)
                if not diffs:
                    verdict = 'identical'
                elif unknown:
                    verdict = 'UNKNOWN-VS'
                elif not ranges:
                    verdict = 'REG-NOT-BOUND'
                elif intersects([(q * 4, q * 4 + 4) for q in diffs], ranges):
                    verdict = 'CONSUMED'
                else:
                    verdict = 'DEAD-BYTES'
                print('   %s %s %d #%d addr %#x/%#x n=%d/%d floats=%d/%d ranges=%s -> %s'
                      % (k[0][0], k[0][1], k[0][2], k[1], a['addr'], b['addr'],
                         a['n'], b['n'], len(a['f']), len(b['f']), ranges, verdict))
                for q in diffs:
                    print('        float[%d] byte %d: %s / %s'
                          % (q, q * 4, a['f'][q], b['f'][q]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))