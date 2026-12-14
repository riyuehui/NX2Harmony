"""Offline audit of the SAR shader seed against the HarmonyOS runtime.

The default pack is prepared/sar/seed-build/shaders/sar0/seed.vkpack. The
checker validates the NAPI GAME_DIR, translator environment, mandatory
zero-depth identity, pack index, SPIR-V/reflection pairs, variant selection,
inventory membership and classified failures. A missing inventory is a
finding. Run it explicitly after sar_seed.py --pack; the builder does not
invoke it automatically.

Usage: python -B native-harmonyos/sar/seed_check_sar.py [shader-folder]
Environment overrides match sar_seed.py: SAR_PREP, SAR_SEED_BUILD, SAR_XLATE,
SAR_VARIANTS and SAR_FAILURES_TSV. Exit status is 1 on any finding.
"""
import hashlib, json, mmap, os, re, struct, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PORT = HERE.parents[1]
MN = PORT / 'native-harmonyos'
sys.path.insert(0, str(MN))
from ohos_env import UPSTREAM   # noqa: E402
sys.path.insert(0, str(UPSTREAM / 'games' / 'totk' / 'android'))
sys.path.insert(0, str(UPSTREAM / 'games' / 'totk' / 'scripts'))
import vk_reflect   # noqa: E402
import prepare_shader_seed as pss   # noqa: E402
PREP = Path(os.environ['SAR_PREP']) if os.environ.get('SAR_PREP') else PORT / 'prepared' / 'sar'
BUILD = Path(os.environ['SAR_SEED_BUILD']).resolve() if os.environ.get('SAR_SEED_BUILD') else PREP / 'seed-build'
VERSION = 'sar0'
EXPECTED_KEYS = 751
EXPECTED_TITLE = '01008D7016438000'
DEFAULT_SUFFIX = 'b7530f698e76'
RB_LAST = max(vk_reflect.RB.values())
STAGES = dict(vs=0, ps=1, cs=5, gs=2)
KEY = re.compile(r'^[0-9a-f]{64}$')
VARIANT = re.compile(r'^([0-9a-f]{64})-([0-9a-f]{12})$')
NAMECH = re.compile(rb'^[A-Za-z0-9_.-]{1,83}$')
DEP = re.compile(r'^(tex|img|attr|fout):(\d+)=(.+)$')
SLOTS = dict(tex=128, img=32, attr=16, fout=8)
DEFAULT = dict(tex='2d', img='', attr='float', fout='float')
# SW5's two translator switches: a SAR seed built with either is not this game's (sar_seed.py never sets them)
SW5_SWITCHES = ('TOTK_XLATE_COMBINED_TEX', 'TOTK_XLATE_REG_OFFSET')
FAILURES_TSV = Path(os.environ.get('SAR_FAILURES_TSV') or HERE / f'{VERSION}-xlate-failures.tsv')


def translator():
    """the translator this PC would build with (sar_seed.py's SAR_XLATE), when it is here"""
    p = Path(os.environ['SAR_XLATE']) if os.environ.get('SAR_XLATE') else PORT / 'artifacts' / 'xlate-ohos' / 'totk_xlate'
    return p if p.is_file() else None


def game_dir():
    """totk_napi.c: the GAME_DIR of the TOTK_GAME_SAR block (None while it has none)"""
    s = (MN / 'ohos' / 'totk_napi.c').read_text(encoding='utf-8', errors='replace')
    m = re.search(r'#(?:el)?if defined\(TOTK_GAME_SAR\)\n(?:.*\n)*?#define GAME_DIR "([^"]+)"', s)
    return m.group(1) if m else None


def pack_index(d, bad):
    """vk_seed_pack_open's checks -> {name: (offset, length)} (d: the mmap of the pack)"""
    if len(d) < 32:
        bad.append('pack: shorter than its header'); return {}
    magic, version, rsize, count, total = struct.unpack_from('<8sIIQQ', d)
    if magic != b'TOTKVKP1' or version != 1 or rsize != 104 or total != len(d) or count > (len(d) - 32) // 104:
        bad.append(f'pack header: {magic!r} v{version} record {rsize} total {total} (file {len(d)}) count {count}')
        return {}
    end_index, prev, ranges, out = 32 + 104 * count, None, [], {}
    for i in range(count):
        rec = d[32 + 104 * i:32 + 104 * (i + 1)]
        raw = rec[:84]; name = raw.split(b'\0', 1)[0]
        reserved, off, length = struct.unpack_from('<IQQ', rec, 84)
        if not NAMECH.match(name) or raw[len(name):].strip(b'\0') or not name.endswith((b'.spv', b'.vk', b'.vv')) or name in (b'.spv', b'.vk', b'.vv'):
            bad.append(f'pack record {i}: name {raw[:90]!r}')
        if prev is not None and not prev < name:
            bad.append(f'pack record {i}: {name!r} not after {prev!r}')
        if reserved or off % 8 or off < end_index or off + length > len(d):
            bad.append(f'pack record {i} {name!r}: reserved {reserved} offset {off} length {length}')
        prev = name
        if length:
            ranges.append((off, off + length))
        out[name.decode('ascii', 'replace')] = (off, length)
    ranges.sort()
    for (a0, a1), (b0, b1) in zip(ranges, ranges[1:]):
        if b0 < a1:
            bad.append(f'pack: payloads overlap at {b0:#x}'); break
    return out


def parse_deps(deps):
    out = {k: {} for k in SLOTS}
    for it in [x for x in deps.split(';') if x]:
        m = re.fullmatch(r'([a-z]+):(-?\d+)=(.*)', it)
        if not m:
            return None
        out.setdefault(m.group(1), {})[int(m.group(2))] = m.group(3)
    return out


def chosen(rows, answers):
    """vk_shader.c: the first row whose dependencies all match the answers (a missing answer is the default)"""
    for var, deps in rows:
        d = parse_deps(deps)
        if d is None:
            continue
        ok = True
        for kind, slots in d.items():
            for slot, want in slots.items():
                if kind not in SLOTS:
                    ok = False; break
                have = answers.get(kind, {}).get(slot, DEFAULT[kind]) if 0 <= slot < SLOTS[kind] else DEFAULT[kind]
                if kind == 'tex' and want in ('*', '*_depth'):
                    ok = have.endswith('_depth') == (want == '*_depth')
                else:
                    ok = have == want
                if not ok:
                    break
            if not ok:
                break
        if ok:
            return var
    return None


def tsv_variants(p):
    return {l.split('\t')[0]: l.split('\t') for l in p.read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')} if p.is_file() else {}


def main():
    folder = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BUILD / 'shaders' / VERSION
    build = folder.parents[1]
    bad, info = [], []
    gd = game_dir()
    if gd is None:
        bad.append(f'totk_napi.c has no TOTK_GAME_SAR GAME_DIR block; expected shaders/{VERSION}')
        gd = VERSION
    if folder.name != gd:
        bad.append(f'folder {folder.name}: totk_napi.c reads shaders/{gd}')
    info.append(f'folder shaders/{folder.name} (GAME_DIR for TOTK_GAME_SAR: {gd})')
    if pss.suffix(dict(attr={}, fout={}, img={}, tex={})) != DEFAULT_SUFFIX:
        bad.append(f'the empty answers hash to {pss.suffix(dict(attr={}, fout={}, img={}, tex={}))}, not {DEFAULT_SUFFIX}')
    # seed-report.json: the translator, its environment and the depth mode
    report = build / 'seed-report.json'
    want, rep = None, {}
    if report.is_file():
        rep = json.loads(report.read_text(encoding='utf-8'))
        if rep.get('title') != EXPECTED_TITLE or rep.get('version') != VERSION or rep.get('game_dir') != VERSION:
            bad.append(f'seed-report.json: not the SAR {VERSION} / {EXPECTED_TITLE} identity')
        idt = rep.get('identity') or {}
        env = idt.get('xlate_env') or {}
        want = env.get('TOTK_XLATE_SB_ALIGN')
        on = {k: env.get(k) for k in SW5_SWITCHES if k in env}
        if on:
            bad.append(f'seed-report.json: translated with SW5\'s switches {on} (sar_seed.py never sets them: not this game\'s seed)')
        if idt.get('depth_minus_w') is not False:
            bad.append(f'seed-report.json: depth_minus_w {idt.get("depth_minus_w")!r}; SAR depth_mode=zero requires false '
                       f'(near=0), so this pack cannot be used as a SAR seed')
        if (rep.get('plan') or {}).get('depth_minus_w') is not False:
            bad.append('seed-report.json: the plan does not record depth_minus_w=false')
        tr = translator()
        if tr is not None and idt.get('translator_sha256') != hashlib.sha256(tr.read_bytes()).hexdigest():
            bad.append(f'seed-report.json: translator sha256 {str(idt.get("translator_sha256"))[:16]}..., {tr} is '
                       f'{hashlib.sha256(tr.read_bytes()).hexdigest()[:16]}...')
        info.append(f'identity: xlate_env {env}, depth_minus_w {idt.get("depth_minus_w")}, translator '
                    f'{str(idt.get("translator_sha256"))[:16]}... ({tr if tr is not None else "not on this PC"})')
    else:
        bad.append(f'{report} is missing: the translator, its environment and the depth mode are not known')
    # sb-align.txt
    sb = folder / 'sb-align.txt'
    v = ''
    if sb.is_file():
        v = re.split(r'[\r\n ]', sb.read_bytes()[:31].decode('ascii', 'replace').split('\n', 1)[0], 1)[0]
    if not v.isdigit() or int(v) <= 0:
        bad.append(f'sb-align.txt: {v!r} (TOTK_VK_SB_ALIGN would be unset or 0)')
    elif want is not None and v != str(want):
        bad.append(f'sb-align.txt {v}, translated with TOTK_XLATE_SB_ALIGN {want}')
    info.append(f'sb-align.txt {v!r} (translated with TOTK_XLATE_SB_ALIGN {want})')
    # the pack
    pack = folder / 'seed.vkpack'
    if not pack.is_file():
        bad.append(f'{pack} is missing: nothing to check')
        for x in info:
            print(x)
        print(f'{len(bad)} finding(s)')
        for x in bad[:60]:
            print('  ' + x)
        return 1
    with open(pack, 'rb') as fh, mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as d:
        ents = pack_index(d, bad)
        digest = hashlib.sha256(d).hexdigest()
        info.append(f'pack {len(d)} bytes, {len(ents)} records, sha256 {digest}')
        if rep and rep.get('seed', {}).get('sha256') not in (None, digest):
            bad.append('pack sha256 differs from seed-report.json')

        def data(name):
            off, n = ents[name]
            return d[off:off + n]
        by_ext = defaultdict(set)
        for n in ents:
            stem, ext = n.rsplit('.', 1)
            by_ext[ext].add(stem)
        for stem in sorted(by_ext['spv'] | by_ext['vk']):
            if not VARIANT.match(stem):
                bad.append(f'{stem}: not <key>-<12 hex>')
        for stem in sorted(by_ext['vv']):
            if not KEY.match(stem):
                bad.append(f'{stem}.vv: not a 64-hex key')
        for stem in sorted(by_ext['spv'] ^ by_ext['vk']):
            bad.append(f'{stem}: {".spv" if stem in by_ext["spv"] else ".vk"} without its pair')
        # modules and reflections
        stage, kinds, k0 = {}, Counter(), Counter()
        for stem in sorted(by_ext['spv'] & by_ext['vk']):
            s = data(stem + '.spv')
            if len(s) < 20 or len(s) % 4 or s[:4] != b'\x03\x02\x23\x07':
                bad.append(f'{stem}.spv: not SPIR-V ({len(s)} bytes)')
            st = None
            for line in data(stem + '.vk').decode('ascii', 'replace').splitlines():
                if line.startswith('stage '):
                    st = int(line[6:])
                elif line.startswith(('mesh ', 'spill ')) or line in ('mesh', 'spill'):
                    bad.append(f'{stem}.vk: {line.split()[0]} line in an NVN1 seed')
                elif line.startswith('b '):
                    f = line[2:].split()
                    if len(f) < 10 or not all(re.match(r'^-?\d+$', x) for x in f):
                        bad.append(f'{stem}.vk: b line {line!r}')
                    else:
                        k = int(f[3])
                        kinds[k] += 1
                        if k > RB_LAST or k < 0:
                            bad.append(f'{stem}.vk: binding {f[0]} kind {k} (the NVN1 reflection writes 1..{RB_LAST})')
                        elif k == 0 and int(f[2]) == vk_reflect.STORAGE_BUFFER:
                            bad.append(f'{stem}.vk: binding {f[0]} a storage buffer of kind 0 (unclassified: the runtime binds zeros)')
                        elif k == 0:
                            k0[f'{stem}:{f[0]}:vk type {f[2]}'] += 1
            stage[stem] = st
            if st not in (0, 1, 5):
                bad.append(f'{stem}.vk: stage {st}')
        if k0:
            info.append(f'known: {sum(k0.values())} bindings of kind 0 that are not storage buffers (the runtime binds a dummy; '
                        f'audit.json kind0 counts them): ' + ', '.join(sorted(k0)[:12]) + (' ...' if len(k0) > 12 else ''))
        # variant lists
        rows_total, dead, shadowed, deps_kinds, listed, rows_of = 0, [], [], Counter(), set(), {}
        no_default = []
        for key in sorted(by_ext['vv']):
            rows = [r for r in data(key + '.vv').decode('ascii', 'replace').split('\n') if r]
            if not rows:
                bad.append(f'{key}.vv: empty')
            parsed = []
            for r in rows:
                rows_total += 1
                var, _, deps = r.partition('\t')
                listed.add(var)
                if var[:64] != key or not VARIANT.match(var) or var not in by_ext['spv'] or var not in by_ext['vk']:
                    bad.append(f'{key}.vv: row {var!r} is not one of its variants in the pack')
                ds = set()
                for it in [x for x in deps.split(';') if x] if deps else []:
                    m = DEP.match(it)
                    if not m or int(m.group(2)) >= SLOTS[m.group(1)]:
                        dead.append(f'{var}: {it!r}')
                    else:
                        deps_kinds[m.group(1)] += 1
                    ds.add(it)
                for pv, pd in parsed:
                    if pd <= ds:
                        shadowed.append(f'{var} after {pv}')
                parsed.append((var, ds))
            rows_of[key] = [(r.partition('\t')[0], r.partition('\t')[2]) for r in rows]
            if not any(var.endswith('-' + DEFAULT_SUFFIX) for var, _ in parsed):
                no_default.append(key)
        bad += [f'.vv dead row (kind or slot the runtime never matches): {x}' for x in dead]
        bad += [f'.vv row shadowed (an earlier row matches whenever it does): {x}' for x in shadowed]
        if no_default:
            info.append(f'{len(no_default)} keys without a default variant (-{DEFAULT_SUFFIX}), e.g. {no_default[0][:16]}')
        keys_spv = {s[:64] for s in by_ext['spv'] if VARIANT.match(s)}
        for k in sorted(keys_spv - by_ext['vv']):
            bad.append(f'{k}: variants in the pack but no .vv (the runtime never finds them)')
        for s in sorted(s for s in by_ext['spv'] if VARIANT.match(s) and s not in listed):
            bad.append(f'{s}: in the pack but in no .vv row')
        # the inventory: every key the game's, of its stage
        inv = build / 'inventory' / 'keys.tsv'
        if inv.is_file():
            game = {}
            for line in inv.read_text(encoding='utf-8').splitlines():
                if line and not line.startswith('#'):
                    f = line.split('\t')
                    game[f[0]] = STAGES.get(f[1])
            for k in sorted(keys_spv - set(game)):
                bad.append(f'{k}: not a shader of the inventory')
            wrong = sorted(s for s, st in stage.items() if s[:64] in game and st != game[s[:64]])
            for s in wrong[:20]:
                bad.append(f'{s}: stage {stage[s]}, the inventory says {game[s[:64]]}')
            if len(game) != EXPECTED_KEYS:
                bad.append(f'inventory has {len(game)} keys, expected {EXPECTED_KEYS}')
            lacking = sorted(k for k in game if f'{k}-{DEFAULT_SUFFIX}' not in by_ext['spv'])
            by_st = Counter({0: 'vs', 1: 'ps', 5: 'cs', 2: 'gs'}[game[k]] for k in lacking)
            info.append(f'inventory {len(game)} keys: {len(game) - len(lacking)} with their default variant in the pack, '
                        f'{len(lacking)} without ({dict(by_st)})')
            known = {l.split('\t')[0][:64] for l in FAILURES_TSV.read_text(encoding='utf-8').splitlines()
                     if l and not l.startswith('#')} if FAILURES_TSV.is_file() else set()
            unexplained = [k for k in lacking if k not in known and f'{k}-{DEFAULT_SUFFIX}' not in known]
            if unexplained and (rep.get('plan') or {}).get('sample', 0) == 0:
                bad.append(f'{len(unexplained)} keys without a default variant that {FAILURES_TSV.name} does not list, e.g. '
                           f'{unexplained[0][:16]}')
        else:
            bad.append(f'{inv} missing: the SAR inventory check is mandatory')
        # the variants list: the runtime's choice
        tsv = Path(os.environ.get('SAR_VARIANTS') or HERE / f'{VERSION}-variants.tsv')
        if tsv.is_file():
            n = ok = 0
            for var, f in tsv_variants(tsv).items():
                if var not in by_ext['spv']:
                    continue
                n += 1
                ans = parse_deps(f[2]) if len(f) > 2 else None
                rows = rows_of.get(var[:64], [])
                if ans is None or chosen(rows, ans) != var:
                    bad.append(f'{var}: the runtime would not pick it for {f[2] if len(f) > 2 else "?"} (it picks {chosen(rows, ans or {})})')
                elif f'{var[:64]}-{DEFAULT_SUFFIX}' in by_ext['spv'] and chosen(rows, {}) != f'{var[:64]}-{DEFAULT_SUFFIX}':
                    bad.append(f'{var}: with no answers the runtime would no longer pick the default variant')
                else:
                    ok += 1
            info.append(f'{tsv.name}: {len(tsv_variants(tsv))} rows, {n} of its variants in the pack, {ok} picked by the runtime for their answers')
        info.append(f'{len(by_ext["spv"])} .spv, {len(by_ext["vk"])} .vk, {len(by_ext["vv"])} .vv ({rows_total} rows; deps by kind '
                    f'{dict(deps_kinds)}); stages {dict(sorted(Counter(stage.values()).items(), key=lambda kv: (kv[0] is None, kv[0] or 0)))}; '
                    f'.vk b kinds {dict(sorted(kinds.items()))}')
    for x in info:
        print(x)
    print(f'{len(bad)} finding(s)')
    for x in bad[:60]:
        print('  ' + x)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
