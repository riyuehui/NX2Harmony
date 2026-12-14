"""Container half of native-harmonyos/dqxis/dqxis_seed.py (python:3.14). Kirby's ksa/ksa_seed_in_container.py (mounted at
/ksa, read-only) does everything it has, on the seed folder /work/seed/dqxis262144 (its KSA_SEED_DIR); this file adds what
this seed needs and nothing else. Mounts as Kirby's (/work the volume, /in/plan, /in/xlate, /in/sc, /tools, /android, /out)
and /dqxis (this folder). The fill script is tools/fill_xlate_nvn1_in_container.py (Kirby's NVN1 fill, at /tools), run
unchanged: SW5's separate fill script only added a count of the translator's notes for SW5's combined-handle gate, and this
game has no such gate, so Kirby's work / collect are the ones this seed uses.

Forked from UO's uo_seed_in_container.py; the only difference is the seed folder's name. S1's pak walk is a separate
script (dqxis_inventory_in_container.py, run in nativegames-tools:1 for unicorn/capstone), not a command here.

  work, collect, audit, capfix, prune-rows, check-variants, fill-begin, fill-finish, fill-rollback, fill-commit, stats:
        Kirby's, unchanged (ksa/ksa_seed_in_container.py), on /work/seed/dqxis262144
  intinputs <suffix>   every default vertex module's input locations used as an integer (ksa_seed.py spirv_int_inputs, all
                       locations) -> stdout JSON {scanned, keys: {key: [locations]}}   (S6b --attrint)
  pairs <suffix>       the single-stage pairing count: each default pixel module's input locations (Input variables with a
                       Location, no BuiltIn) against the default vertex modules' output locations -> /out/pairs.json, stdout
                       (S7 --pairs)

usage: python3 dqxis_seed_in_container.py <command> ...   (dqxis_seed.py starts it in python:3.14 with the volume mounted)
"""
import json, os, struct, sys
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault('KSA_SEED_DIR', '/work/seed/dqxis262144')
sys.dont_write_bytecode = True
sys.path.insert(0, '/ksa')
import ksa_seed_in_container as K   # noqa: E402

SEED, PLAN = K.SEED, K.PLAN
say = K.say


def default_modules(suffix):
    """(key, stage) of every default variant on the volume, with its .vv row's deps"""
    out = []
    for vv in sorted(SEED.glob('*.vv')):
        key = vv.stem
        if not K.KEY.match(key):
            continue
        rows = [r for r in vv.read_text().splitlines() if r]
        row = next((r for r in rows if r.split('\t', 1)[0] == f'{key}-{suffix}'), None)
        vk = SEED / f'{key}-{suffix}.vk'
        if row is None or not vk.is_file():
            continue
        stage = next((int(l[6:]) for l in vk.read_text().splitlines()[:4] if l.startswith('stage ')), None)
        out.append((key, stage, row.partition('\t')[2]))
    return out


def spirv_int_inputs(words):
    """ksa_seed.py spirv_int_inputs (Kirby's S6b), unchanged: the input locations whose loaded bits a module uses as an
    integer (OpBitcast to an integer type, or a float-to-int conversion)"""
    n, i = len(words), 5
    loc, builtin, var_sc, var_type, ptr, scalar, vec_of, insts = {}, set(), {}, {}, {}, {}, {}, []
    while i < n:
        wc, op = words[i] >> 16, words[i] & 0xffff
        if wc == 0:
            break
        a = words[i + 1:i + wc]
        if op == 71 and len(a) >= 2:
            if a[1] == 30 and len(a) >= 3:
                loc[a[0]] = a[2]
            elif a[1] == 11:
                builtin.add(a[0])
        elif op == 21:
            scalar[a[0]] = 'i'
        elif op == 22:
            scalar[a[0]] = 'f'
        elif op == 23:
            vec_of[a[0]] = a[1]
        elif op == 32:
            ptr[a[0]] = a[2]
        elif op == 59:
            var_sc[a[1]] = a[2]; var_type[a[1]] = a[0]
        else:
            insts.append((op, a))
        i += wc
    owner = {v: loc[v] for v, sc in var_sc.items() if sc == 1 and v in loc and v not in builtin}
    out = set()
    for op, a in insts:
        if len(a) < 3 or a[2] not in owner:
            continue
        if op in (65, 66, 61, 81, 79, 83):
            owner[a[1]] = owner[a[2]]
        elif op == 124 and scalar.get(vec_of.get(a[0], a[0])) == 'i':
            out.add(owner[a[2]])
        elif op in (109, 110):
            out.add(owner[a[2]])
    return out


def words_of(p):
    b = p.read_bytes()
    return struct.unpack(f'<{len(b) // 4}I', b) if len(b) >= 20 and len(b) % 4 == 0 and b[:4] == b'\x03\x02\x23\x07' else None


def intinputs(suffix):
    scanned, keys = 0, {}
    for key, stage, _ in default_modules(suffix):
        if stage != 0:
            continue
        w = words_of(SEED / f'{key}-{suffix}.spv')
        if w is None:
            continue
        scanned += 1
        locs = spirv_int_inputs(w)
        if locs:
            keys[key] = sorted(locs)
    print(json.dumps(dict(scanned=scanned, keys=keys)))
    return 0


def io_locations(words):
    """(model, input locations, output locations) of a module: OpVariable Input (1) / Output (3) with a Location
    decoration and no BuiltIn, read up to the first function"""
    n, i, model = len(words), 5, None
    loc, builtin, var_sc = {}, set(), {}
    while i < n:
        wc, op = words[i] >> 16, words[i] & 0xffff
        if wc == 0 or i + wc > n:
            break
        a = words[i + 1:i + wc]
        if op == 15 and model is None:
            model = a[0]
        elif op == 71 and len(a) >= 2:
            if a[1] == 30 and len(a) >= 3:
                loc[a[0]] = a[2]
            elif a[1] == 11:
                builtin.add(a[0])
        elif op == 59 and len(a) >= 3:
            var_sc[a[1]] = a[2]
        elif op == 54:
            break
        i += wc
    ins = {loc[v] for v, sc in var_sc.items() if sc == 1 and v in loc and v not in builtin}
    outs = {loc[v] for v, sc in var_sc.items() if sc == 3 and v in loc and v not in builtin}
    return model, ins, outs


def pairs(suffix):
    vs_sets, ps_sets, ps_keys = Counter(), Counter(), defaultdict(list)
    out_count = Counter()
    for key, stage, _ in default_modules(suffix):
        if stage not in (0, 1):
            continue
        w = words_of(SEED / f'{key}-{suffix}.spv')
        if w is None:
            continue
        model, ins, outs = io_locations(w)
        if stage == 0:
            vs_sets[frozenset(outs)] += 1
            for l in outs:
                out_count[l] += 1
        else:
            ps_sets[frozenset(ins)] += 1; ps_keys[frozenset(ins)].append(key)
    written = set(out_count)
    never = Counter()
    reading_unwritten, no_cover, examples_unwritten, examples_cover = 0, 0, [], []
    cover_count = {}
    for s, n in ps_sets.items():
        miss = s - written
        for l in miss:
            never[l] += n
        if miss:
            reading_unwritten += n
            if len(examples_unwritten) < 12:
                examples_unwritten.append([ps_keys[s][0][:16], sorted(s), sorted(miss)])
        covers = sum(m for vset, m in vs_sets.items() if s <= vset)
        cover_count[','.join(map(str, sorted(s)))] = covers
        if not covers:
            no_cover += n
            if len(examples_cover) < 12:
                examples_cover.append([ps_keys[s][0][:16], sorted(s), n])
    res = dict(vs=sum(vs_sets.values()), ps=sum(ps_sets.values()), vs_output_sets=len(vs_sets), ps_input_sets=len(ps_sets),
               vs_outputs_by_location={str(k): v for k, v in sorted(out_count.items())},
               ps_inputs_by_location={str(k): v for k, v in sorted(Counter(l for s, n in ps_sets.items() for l in s for _ in range(n)).items())},
               locations_never_written=sorted(never), ps_reading_unwritten=reading_unwritten, ps_without_cover=no_cover,
               unwritten_by_location={str(k): v for k, v in sorted(never.items())},
               unwritten_examples=examples_unwritten, no_cover_examples=examples_cover,
               ps_input_sets_covered_by={k: v for k, v in sorted(cover_count.items(), key=lambda kv: kv[1])[:40]})
    Path('/out').mkdir(exist_ok=True)
    (Path('/out') / 'pairs.json').write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if not k.endswith('examples') and k != 'ps_input_sets_covered_by'}))
    return 0


def main(argv):
    if argv[:1] == ['intinputs'] and len(argv) == 2:
        return intinputs(argv[1])
    if argv[:1] == ['pairs'] and len(argv) == 2:
        return pairs(argv[1])
    return K.main(argv)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]) or 0)
